"""LLM proposer: same interface as HeuristicProposer, backed by any OpenAI-compatible
chat-completions endpoint (DashScope/Qwen, DeepSeek, vLLM, Ollama, ...).

    export LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
    export LLM_API_KEY=...
    export LLM_MODEL=qwen3-235b-a22b          # or qwen2.5-7b-instruct, deepseek-chat, ...

The prompt is ordered static-first (system rules + few-shot examples), dynamic-last
(slot data as JSON), so servers with prefix/KV caching reuse the static part.
The tests in tests/ cover only the offline parsing; no endpoint is called there."""
import json, os, re, time, urllib.request
import numpy as np
from .refine import HeuristicProposer
from .alloc import w2dbm

SYSTEM = """You are a radio-resource macro-scheduler for a multi-UAV-assisted vehicular edge network.
Each vehicle offloads a task over a V2I link (to the base station, kind "I") and/or a G2A link
(to its associated UAV, kind "U"). Links hold resource blocks (RBs) and a transmit power.
A task FAILS if its completion time exceeds the deadline. Your goal: propose edits that reduce
failures and the objective  J = sum(normalized delay) + 0.001*energy + 5*sum(deadline violation).

Allowed actions (JSON objects):
  {"op":"transfer","src_kind":"I|U","src":<veh>,"dst_kind":"I|U","dst":<veh>}  move one RB; source keeps >=1 RB
  {"op":"reclaim","src_kind":"I|U","src":<veh>,"dst_kind":"I|U","dst":<veh>}   move one RB from an IDLE link (may empty it)
  {"op":"transfer","src_kind":"free","src":-1,"dst_kind":"I|U","dst":<veh>}     use an unassigned RB
  {"op":"power","kind":"I|U","veh":<veh>,"dbm":<0..23>}
Rules of thumb: feed the bottleneck path of failed tasks; prefer the node (BS or UAV) that still has
spare computing capacity; G2A links need the vehicle to be associated with a UAV; moving covered
vehicles onto an under-loaded UAV frees base-station capacity for uncovered vehicles; with RB reuse,
lowering the power of strong G2A users can reduce interference in other UAV cells.
Every proposal is checked by an exact evaluator; only improving edits are kept. Propose up to K
DISTINCT candidate actions, best first. Answer ONLY with JSON:
{"reason":"<one or two sentences>","actions":[...]}"""

FEW_SHOT = [
    {"role": "user", "content": json.dumps({
        "K": 3, "deadline_s": 1.0, "bs_spare_Mb": 0.0, "uav_spare_Mb": {"0": 2.1, "1": 0.0},
        "failed": [{"veh": 7, "task_Mb": 2.0, "T_s": 1.4, "uav": 0, "rb_I": 1, "rb_U": 0,
                    "rate_I_Mbps": 2.9, "rate_U_Mbps": 0.0, "p_I_dBm": 23, "p_U_dBm": 23}],
        "donors": [{"op": "reclaim", "kind": "I", "veh": 12, "rb": 1, "slack_s": 0.6}],
        "history": []})},
    {"role": "assistant", "content": json.dumps({
        "reason": "Vehicle 7 has no G2A RB although UAV 0 has spare capacity and the BS is full; "
                  "give it an RB from the idle V2I link of vehicle 12.",
        "actions": [{"op": "reclaim", "src_kind": "I", "src": 12, "dst_kind": "U", "dst": 7},
                    {"op": "transfer", "src_kind": "free", "src": -1, "dst_kind": "U", "dst": 7}]})},
]


class LLMProposer:
    name = "llm"

    def __init__(self, k=8, base_url=None, api_key=None, model=None, temperature=0.2, timeout=60):
        self.k = k
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "")
        self.model = model or os.environ.get("LLM_MODEL", "qwen3-235b-a22b")
        self.temperature, self.timeout = temperature, timeout
        self._summ = HeuristicProposer()
        self.log = []          # (latency_s, prompt_tokens, completion_tokens, reason)

    # prompt
    def build_data(self, a, ev, st, cfg, history=()):
        failed, donors, spare, bs_spare = self._summ.summarize(a, ev, st, cfg)
        idx = {int(m): i for i, m in enumerate(ev["act"])}
        F = []
        for m, Tm in failed[:12]:
            i = idx[m]
            F.append(dict(veh=m, task_Mb=round(st.D[m] / 1e6, 2), T_s=round(Tm, 3), uav=int(st.assoc[m]),
                          rb_I=int(ev["nI"][i]), rb_U=int(ev["nU"][i]),
                          rate_I_Mbps=round(ev["RI"][i] / 1e6, 2), rate_U_Mbps=round(ev["RU"][i] / 1e6, 2),
                          p_I_dBm=round(float(w2dbm(a.PI[m])), 1), p_U_dBm=round(float(w2dbm(a.PU[m])), 1)))
        Dn = [dict(op=d[0], kind=d[1], veh=d[2], rb=d[4], slack_s=round(d[3], 2)) for d in donors[:10]]
        H = [dict(action=_to_json(c), dJ=(r if isinstance(r, str) else round(float(r), 3)))
             for c, r in list(history)[-10:]]
        return dict(K=self.k, deadline_s=cfg.t_max, bs_spare_Mb=round(bs_spare / 1e6, 2),
                    uav_spare_Mb={str(u): round(s / 1e6, 2) for u, s in spare.items()},
                    failed=F, donors=Dn, history=H)

    def messages(self, data):
        return [{"role": "system", "content": SYSTEM}] + FEW_SHOT + \
               [{"role": "user", "content": json.dumps(data)}]

    # call
    def _chat(self, msgs):
        body = json.dumps(dict(model=self.model, messages=msgs, temperature=self.temperature,
                               response_format={"type": "json_object"})).encode()
        req = urllib.request.Request(self.base_url + "/chat/completions", data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})
        t = time.time()
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            out = json.loads(r.read())
        lat = time.time() - t
        u = out.get("usage", {})
        return out["choices"][0]["message"]["content"], lat, u.get("prompt_tokens"), u.get("completion_tokens")

    def propose(self, a, ev, st, cfg, history=()):
        msgs = self.messages(self.build_data(a, ev, st, cfg, history))
        try:
            text, lat, pt, ct = self._chat(msgs)
        except Exception as e:                       # network/API failure -> no proposals
            self.log.append((None, None, None, f"error: {e}"))
            return []
        actions, reason = parse_actions(text)
        self.log.append((lat, pt, ct, reason))
        return actions[: self.k]


def _to_json(c):
    if c[0] == "power":
        return dict(op="power", kind=c[1], veh=int(c[2]), dbm=float(c[3]))
    return dict(op=c[0], src_kind=c[1], src=int(c[2]), dst_kind=c[3], dst=int(c[4]))


def parse_actions(text):
    """Robust parser: strips <think> blocks / code fences, keeps only well-formed actions."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        return [], ""
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return [], ""
    out = []
    for x in obj.get("actions", []):
        try:
            op = x["op"]
            if op == "power":
                if x["kind"] in ("I", "U"):
                    out.append(("power", x["kind"], int(x["veh"]), float(x["dbm"])))
            elif op in ("transfer", "reclaim"):
                if x["src_kind"] in ("I", "U", "free") and x["dst_kind"] in ("I", "U"):
                    out.append((op, x["src_kind"], int(x["src"]), x["dst_kind"], int(x["dst"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out, str(obj.get("reason", ""))
