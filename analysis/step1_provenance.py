"""Step 1c: does simulation_data_optimized_{L} really come from cvx_drl_resource_{L} through the LLM rules?

Without importing the authors' code: re-applies the failed/rich rule of identify_issues
(delay > 1.0 -> failed; delay < 0.7 and total_rbs > 2 -> rich), then checks the logged differences
against it, and compares the saved prompts with the baseline frames.
"""
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = next((HERE.parent / "paper_code").iterdir())
COPY = REPO / "simulated_data" / "simulated_data1 - 副本"
PROMPTS = REPO / "llm_prompts"
LOADS = [30, 35, 40, 45, 50]


def classify(frame):
    a = frame["detailed_allocation"]
    conn = np.array(frame["v2u_connection_matrix"])
    failed, rich = set(), set()
    for v, load in enumerate(frame["task_loads"]):
        if load <= 0:
            continue
        n = len(a["v2i"].get(str(v), []))
        c = np.where(conn[v] == 1)[0]
        if len(c):
            n += len(a["v2u"].get(str(v), {}).get(str(c[0]), []))
        d = frame["per_vehicle_delay"][v]
        if d > 1.0:
            failed.add(v)
        elif d < 0.7 and n > 2:
            rich.add(v)
    return failed, rich


def links(frame):
    a = frame["detailed_allocation"]
    out = {}
    for v, s in a["v2i"].items():
        out[(int(v), "v2i", None)] = {tuple(x) for x in s}
    for v, d in a["v2u"].items():
        for u, s in d.items():
            out[(int(v), "v2u", int(u))] = {tuple(x) for x in s}
    return out


res = {}
for L in LOADS:
    before = json.load(open(COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
    after = json.load(open(COPY / f"simulation_data_optimized_{L}.json", encoding="utf-8"))
    c = Counter()
    p_values = Counter()
    per_frame = []
    for i, (b, a) in enumerate(zip(before, after)):
        failed, rich = classify(b)
        lb, la = links(b), links(a)
        gain = {k: la.get(k, set()) - lb.get(k, set()) for k in set(la) | set(lb)}
        loss = {k: lb.get(k, set()) - la.get(k, set()) for k in set(la) | set(lb)}
        receivers = {k[0] for k, s in gain.items() if s}
        donors = {k[0] for k, s in loss.items() if s}
        moved = sum(len(s) for s in gain.values())
        pi_b, pi_a = np.array(b["power_matrix"]["V2I_power_dBm"]), np.array(a["power_matrix"]["V2I_power_dBm"])
        pu_b, pu_a = np.array(b["power_matrix"]["V2U_power_dBm"]), np.array(a["power_matrix"]["V2U_power_dBm"])
        pch_i = np.where(~np.isclose(pi_b, pi_a))[0]
        pch_u = np.where(~np.isclose(pu_b, pu_a))[0]
        pch = set(pch_i.tolist()) | set(pch_u.tolist())
        eligible = bool(failed and rich)
        acted = bool(moved or len(pch))
        c["frames"] += 1
        c["eligible"] += eligible
        c["acted"] += acted
        c["acted_not_eligible"] += acted and not eligible
        c["eligible_not_acted"] += eligible and not acted
        c["receivers_total"] += len(receivers)
        c["receivers_in_failed"] += len(receivers & failed)
        c["donors_total"] += len(donors)
        c["donors_in_rich"] += len(donors & rich)
        c["power_changed_veh"] += len(pch)
        c["power_changed_in_failed"] += len(pch & failed)
        c["power_up"] += int((pi_a[pch_i] > pi_b[pch_i]).sum() + (pu_a[pch_u] > pu_b[pch_u]).sum())
        c["power_down"] += int((pi_a[pch_i] < pi_b[pch_i]).sum() + (pu_a[pch_u] < pu_b[pch_u]).sum())
        # The rule-based fallback moves at most one RB and only touches the single worst failed vehicle.
        fallback_like = moved <= 1 and pch <= ({max(failed, key=lambda v: b["per_vehicle_delay"][v])} if failed else set())
        c["acted_and_fallback_like"] += acted and fallback_like
        c["donor_left_empty"] += sum(1 for k, s in lb.items() if s and not la.get(k))
        for v in pi_a[pch_i].tolist() + pu_a[pch_u].tolist():
            p_values[round(float(v), 1)] += 1
        per_frame.append(dict(frame=i, failed=len(failed), rich=len(rich), rb_moved=moved, power_changed=len(pch)))
    res[L] = dict(counts=dict(c), top_new_power=p_values.most_common(5), per_frame=per_frame)

prompt_rows = []
for p in sorted(PROMPTS.glob("prompt_load*_frame*.txt")):
    L, fr = map(int, re.match(r"prompt_load(\d+)_frame(\d+)", p.name).groups())
    txt = p.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)\n```", txt, flags=re.S)
    failed_p = json.loads(blocks[0])
    rich_p = json.loads(blocks[1])
    frame = json.load(open(COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))[fr]
    failed_b, rich_b = classify(frame)
    fp, rp = {t["veh"] for t in failed_p}, {t["veh"] for t in rich_p}
    delay_match = all(abs(t["delay"] - frame["per_vehicle_delay"][t["veh"]]) < 1e-9 for t in failed_p)
    prompt_rows.append(dict(
        file=p.name, failed_prompt=len(fp), failed_baseline=len(failed_b), rich_prompt=len(rp), rich_baseline=len(rich_b),
        failed_same=fp == failed_b, rich_same=rp == rich_b, delays_match=delay_match,
    ))

old = json.load(open(COPY / "simulation_data_optimized.json", encoding="utf-8"))
b50 = json.load(open(COPY / "simulation_data_cvx_drl_resource_50.json", encoding="utf-8"))
a50 = json.load(open(COPY / "simulation_data_optimized_50.json", encoding="utf-8"))
unsuffixed = dict(
    same_tl_as_cvx50=sum(x["task_loads"] == y["task_loads"] for x, y in zip(old, b50)),
    same_tl_as_opt50=sum(x["task_loads"] == y["task_loads"] for x, y in zip(old, a50)),
    keys=list(old[0].keys()),
)

with open(HERE / "step1_provenance.json", "w", encoding="utf-8") as fh:
    json.dump(dict(pairs=res, prompts=prompt_rows, unsuffixed_optimized=unsuffixed), fh, indent=1, ensure_ascii=False)
for L in LOADS:
    print(L, res[L]["counts"], res[L]["top_new_power"])
for r in prompt_rows:
    print(r)
print(unsuffixed)
print(res[30]["per_frame"])
