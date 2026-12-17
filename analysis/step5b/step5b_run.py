"""Step 5b, arm D-large: real LLM proposer inside the verifier (plan: step5b_plan.md, deviations: step5b_deviations.md).

All work runs in this one (main) process, because only the main process may use the network.
The key, URL, model and provider are read from LLM_API_KEY / LLM_BASE_URL / LLM_MODEL / LLM_PROVIDER and never printed or saved.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step5"))

import numpy as np  # noqa: E402

import step5_common as k5  # noqa: E402

c, s2, g4 = k5.c, k5.s2, k5.g4
B = 10
MAX_CALLS_FRAME = 4
CAP_CALLS, CAP_USD, MAX_FAIL = 2000, 20.0, 0.05
SYSTEM = ("You refine the radio-resource allocation of a multi-UAV vehicular network. "
          "Every proposal is checked by an exact evaluator; only improvements are kept.")
INSTR = ("Return JSON {\"actions\": [...]} with at most 5 actions. Allowed actions:\n"
         "{\"type\":\"transfer_rb\",\"from_veh\":i,\"from_link\":\"v2i|v2u\",\"to_veh\":j,\"to_link\":\"v2i|v2u\"}   (the source keeps at least 1 RB)\n"
         "{\"type\":\"update_power\",\"veh\":i,\"link\":\"v2i|v2u\",\"delta_db\":3 or -3}   (power stays in [9, 23] dBm)")


def env(name):
    """Process environment first; else the Windows user-level store (the process started before setx). Never printed."""
    v = os.environ.get(name)
    if v:
        return v
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        return winreg.QueryValueEx(k, name)[0]


class LLM:
    def __init__(self, log_path):
        from openai import OpenAI
        self.client = OpenAI(api_key=env("LLM_API_KEY"), base_url=env("LLM_BASE_URL"), timeout=120)
        self.model, self.provider = env("LLM_MODEL"), env("LLM_PROVIDER")
        self.log = open(log_path, "a", encoding="utf-8")
        self.calls = self.fails = 0
        self.cost = 0.0
        self.no_thinking = False
        self.seen = dict(models=set(), providers=set())

    def _once(self, user, system=SYSTEM):
        extra = {"provider": {"order": [self.provider], "allow_fallbacks": False}, "usage": {"include": True}}
        if self.no_thinking:
            extra["enable_thinking"] = False
            extra["reasoning"] = {"enabled": False}
        return self.client.chat.completions.create(model=self.model, temperature=0.7, max_tokens=4096,
                                                   messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                                                   extra_body=extra)

    def ask(self, user, tag, system=SYSTEM):
        if self.calls >= CAP_CALLS or self.cost >= CAP_USD:
            raise RuntimeError("cap reached")
        for attempt in (1, 2):
            self.calls += 1
            t = time.perf_counter()
            try:
                r = self._once(user, system)
                dt = time.perf_counter() - t
                u = r.usage
                cost = float(getattr(u, "cost", 0.0) or (u.model_extra or {}).get("cost", 0.0) or 0.0)
                self.cost += cost
                prov = getattr(r, "provider", None) or (r.model_extra or {}).get("provider")
                self.seen["models"].add(r.model)
                self.seen["providers"].add(str(prov))
                text = r.choices[0].message.content or ""
                reasoning = getattr(r.choices[0].message, "reasoning", None) or (r.choices[0].message.model_extra or {}).get("reasoning")
                rec = dict(tag=tag, attempt=attempt, ok=True, latency_s=dt, prompt_tokens=u.prompt_tokens, completion_tokens=u.completion_tokens,
                           cost_usd=cost, model=r.model, provider=prov, finish=r.choices[0].finish_reason, had_reasoning=bool(reasoning),
                           no_thinking_flag=self.no_thinking, text=text[:4000])
                self.log.write(json.dumps(rec) + "\n")
                self.log.flush()
                return text, rec
            except Exception as e:  # noqa: BLE001
                dt = time.perf_counter() - t
                msg = type(e).__name__ + ": " + re.sub(r"(sk-|Bearer )\S+", r"\1<redacted>", str(e))[:300]
                if not self.no_thinking and "think" in str(e).lower():
                    self.no_thinking = True
                self.log.write(json.dumps(dict(tag=tag, attempt=attempt, ok=False, latency_s=dt, error=msg)) + "\n")
                self.log.flush()
                if attempt == 2:
                    self.fails += 1
                    return None, dict(ok=False, latency_s=dt, error=msg)
        return None, None


def dominant(f, res, v):
    tm = res["times"]
    ri, ru = res["rates"]
    g = res.get("frac") or (*res["g"], np.zeros(f.n))
    u = f.uav_of[v]
    br = [tm["t_local"][v], tm["t_i"][v], tm["t_u"][v]]
    b = int(np.argmax(br))
    if b == 0:
        return "local"
    load = f.d[v] * (g[1][v] if b == 1 else g[2][v, u])
    rate = ri[v] if b == 1 else ru[v, u]
    tx = load / rate if rate > 0 else 0.0
    q = tm["q_i"][v] if b == 1 else tm["q_u"][v]
    return "transmission" if tx >= q else "queue"


def summary(f, st, res):
    delay = res["delay"]

    def links(v):
        out = {"v2i": {"rbs": len(st.alloc.get(("i", v), [])), "power_dbm": round(float(st.p_i[v]), 1)}}
        u = f.uav_of[v]
        if u is not None:
            out["v2u"] = {"uav": int(u), "rbs": len(st.alloc.get(("u", v, u), [])), "power_dbm": round(float(st.p_u[v]), 1)}
        return out
    failed = sorted((v for v in range(f.n) if f.loaded[v] and delay[v] > s2.DEADLINE), key=lambda v: -delay[v])
    rich = [v for v in range(f.n) if f.loaded[v] and delay[v] < s2.RICH_DELAY and st.rb_count(v, f.uav_of[v]) >= 2]
    return json.dumps({"failed": [{"veh": int(v), "delay_s": round(float(delay[v]), 3), "dominant_term": dominant(f, res, v), "links": links(v)} for v in failed],
                       "rich": [{"veh": int(v), "delay_s": round(float(delay[v]), 3), "links": links(v)} for v in rich]})


def parse(text, f, st):
    """LLM JSON -> step-2 moves. Returns (valid moves, n_proposed, n_invalid)."""
    if text is None:
        return [], 0, 0
    m = re.search(r"\{.*\}", text, re.S)
    try:
        acts = json.loads(m.group(0))["actions"] if m else []
    except Exception:  # noqa: BLE001
        return [], 1, 1
    acts = acts[:5] if isinstance(acts, list) else []
    out, bad = [], 0
    for a in acts:
        try:
            if a["type"] == "transfer_rb":
                sv, dv = int(a["from_veh"]), int(a["to_veh"])
                src = ("i", sv) if a["from_link"] == "v2i" else ("u", sv, f.uav_of[sv])
                dst = ("i", dv) if a["to_link"] == "v2i" else ("u", dv, f.uav_of[dv])
                if None in src or None in dst or not f.loaded[dv] or src == dst or len(st.alloc.get(src, [])) < 2:
                    raise ValueError
                rb = min(st.alloc[src], key=lambda x: s2.loss(f, dst, x, c.ErgChannel(f, +1)))
                mv = ("rb", src, rb, dst)
            elif a["type"] == "update_power":
                v, link, dd = int(a["veh"]), a["link"], float(a["delta_db"])
                if dd not in (3.0, -3.0) or not f.loaded[v] or (link == "v2u" and f.uav_of[v] is None):
                    raise ValueError
                p = (st.p_i if link == "v2i" else st.p_u)[v]
                mv = ("power", "i" if link == "v2i" else "u", v, p + dd)
            else:
                raise ValueError
            if s2.apply_move(st, mv) is None:
                raise ValueError
            out.append(mv)
        except Exception:  # noqa: BLE001
            bad += 1
    return out, len(acts), bad


def search(f, s0, r0, dec, propose):
    """M5O3e pipeline: rounds of proposals scored with M2 (warm LP); best accepted applied; stop on budget,
    on a round with no acceptance, or (LLM) on the per-frame call cap. Then the O chain (B_off=200); M0 stays a candidate."""
    cur, cur_res, used, rounds = s0, s2.evaluate(f, s0, dec, "m2"), 0, 0
    stats = dict(proposed=0, invalid=0, evaluated=0, accepted=0, calls=0, errors=0, llm_s=0.0, moves=[])
    while used < B:
        moves, info = propose(cur, cur_res, rounds)
        rounds += 1
        stats["proposed"] += info.get("proposed", len(moves))
        stats["invalid"] += info.get("invalid", 0)
        stats["calls"] += info.get("calls", 0)
        stats["errors"] += info.get("errors", 0)
        stats["llm_s"] += info.get("llm_s", 0.0)
        stats["moves"] += moves
        if not moves:
            if info.get("calls") and rounds < MAX_CALLS_FRAME and not info.get("errors"):
                continue
            break
        best_st = best_res = None
        for mv in moves[:B - used]:
            new = s2.apply_move(cur, mv)
            if new is None:
                stats["invalid"] += 1
                continue
            used += 1
            stats["evaluated"] += 1
            r = s2.evaluate(f, new, dec, "m2")
            if s2.better(r, cur_res) and (best_res is None or s2.better(r, best_res)):
                best_st, best_res = new, r
        if best_st is None:
            break
        stats["accepted"] += 1
        cur, cur_res = best_st, best_res
        if info.get("calls") and rounds >= MAX_CALLS_FRAME:
            break
    res = k5.o_chain(f, cur, dec, 200)
    if s2.better(r0, res):
        cur, res = s0, r0
    assert s2.not_worse(res, r0)
    return cur, res, stats


def main():
    s2._block_network = lambda: None   # this process is the one allowed to call the network
    llm = LLM(HERE / "step5b_llm_calls.jsonl")
    rows_path = HERE / "step5b_rows.jsonl"
    done = {(json.loads(x)["load"], json.loads(x)["frame"]) for x in open(rows_path, encoding="utf-8")} if rows_path.exists() else set()
    out = open(rows_path, "a", encoding="utf-8")
    aborted = None
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES):
            if (L, idx) in done or aborted:
                continue
            raw = before[idx]
            rows = []

            def fresh():
                t0 = time.perf_counter()
                f = k5.frame_of(L, idx, raw)
                s0 = s2.state_from_raw(raw)
                dec, held = c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
                return t0, f, s0, dec, held, s2.evaluate(f, s0, dec)

            t0, f, s0, dec, held, r0 = fresh()
            rows.append(dict(method="O0", time_s=time.perf_counter() - t0, **k5.row_metrics(f, s0, r0, held)))
            t0, f, s0, dec, held, r0 = fresh()
            res = k5.o_chain(f, s0, dec, 200)
            rows.append(dict(method="O3", time_s=time.perf_counter() - t0, **k5.row_metrics(f, s0, res, held)))

            t0, f, s0, dec, held, r0 = fresh()

            def llm_propose(st, res, rnd):
                text, rec = llm.ask(f"Frame summary (JSON):\n{summary(f, st, res)}\n{INSTR}", f"L{L}f{idx}r{rnd}")
                mv, n, bad = parse(text, f, st)
                return mv, dict(proposed=n, invalid=bad, calls=1, errors=int(text is None), llm_s=rec.get("latency_s", 0.0) if rec else 0.0)
            try:
                st1, res1, info1 = search(f, s0, r0, dec, llm_propose)
            except RuntimeError:
                aborted = "cap reached"
                break
            t1 = time.perf_counter() - t0
            rows.append(dict(method="L1", time_s=t1, **{k: v for k, v in info1.items() if k != "moves"}, **k5.row_metrics(f, st1, res1, held)))
            # L2: the same LLM moves, applied without any check, then the O chain
            t0, f, s0, dec, held, r0 = fresh()
            st2, applied = s0, 0
            for mv in info1["moves"]:
                new = s2.apply_move(st2, mv)
                if new is not None:
                    st2, applied = new, applied + 1
            res2 = k5.o_chain(f, st2, dec, 200)
            rows.append(dict(method="L2", time_s=time.perf_counter() - t0 + info1["llm_s"], applied=applied, **k5.row_metrics(f, st2, res2, held)))
            for seed in range(5):
                t0, f, s0, dec, held, r0 = fresh()
                rng = np.random.default_rng([L, idx, B, seed])
                st, res, info = search(f, s0, r0, dec, lambda st, res, rnd: (s2.random_proposals(f, st, rng, s2.BATCH), {}))
                rows.append(dict(method="C1", seed=seed, time_s=time.perf_counter() - t0, **{k: v for k, v in info.items() if k != "moves"},
                                 **k5.row_metrics(f, st, res, held)))
            t0, f, s0, dec, held, r0 = fresh()
            tried = set()

            def rule(st, res, rnd):
                mv = [m for m in s2.m3_proposals(f, st, res, dec) if m not in tried][:s2.BATCH]
                tried.update(mv)
                return mv, {}
            st, res, info = search(f, s0, r0, dec, rule)
            rows.append(dict(method="M3", time_s=time.perf_counter() - t0, **{k: v for k, v in info.items() if k != "moves"}, **k5.row_metrics(f, st, res, held)))
            for r in rows:
                out.write(json.dumps(dict(load=L, frame=idx, **r), default=s2.default) + "\n")
            out.flush()
            print(f"L{L} f{idx} calls={llm.calls} fails={llm.fails} cost={llm.cost:.3f}", flush=True)
            if llm.calls >= 20 and llm.fails / llm.calls > MAX_FAIL:
                aborted = f"more than {MAX_FAIL:.0%} of calls failed"
                break
        if aborted:
            break
    meta = dict(calls=llm.calls, failed_calls=llm.fails, cost_usd=llm.cost, models_returned=sorted(llm.seen["models"]),
                providers_returned=sorted(llm.seen["providers"]), requested_provider_pinned=True, no_thinking_flag_used=llm.no_thinking, aborted=aborted)
    json.dump(meta, open(HERE / "step5b_meta.json", "w"), indent=1)
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
