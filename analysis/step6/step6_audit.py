"""Step 6 Part 0: evaluator and LP audit (cold LP, exactly the step-2 evaluator; nothing from step 5's warm-LP patches).

1. authors' evaluation path (copy, rounding removed) vs our E_auth on M0, 100 frames
2. inputs for audit_manual.py (3 pre-registered frames) and comparison with our evaluator
3. walkthrough (Persian) + CSV for 3 vehicles of the load-40 frame
4. LP: authors' TaskAllocationOptimizer vs our ExtendedLP and FastLP copies, 20 frames
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step3"))

import numpy as np  # noqa: E402

import step3_common as c  # noqa: E402  (imports step2_run; no LP patching)
import step3_fast as F  # noqa: E402

s2 = c.s2
from authors_eval_copy import authors_metrics  # noqa: E402

out = {}
# 1
diffs, disagree, rows1 = [], 0, []
for L in s2.LOADS:
    before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
    for i, fr in enumerate(before):
        a = np.array(authors_metrics(fr)["per_vehicle_delay"])
        f = s2.Frame(L, i, fr, None)
        r = s2.evaluate(f, s2.state_from_raw(fr), f.true)
        d = np.abs(a - r["delay"])
        diffs.append(d)
        dis = int(((a <= 1.0) != (r["delay"] <= 1.0)).sum())
        disagree += dis
        rows1.append(dict(load=L, frame=i, max_diff=float(d.max()), disagreements=dis))
allv = np.concatenate(diffs)
out["check1"] = dict(vehicles=int(allv.size), max_abs_diff=float(allv.max()), mean_abs_diff=float(allv.mean()), disagreements=disagree,
                     passed=bool(allv.max() < 1e-6 and disagree == 0))

# 2
picks = np.random.default_rng(6).integers(0, 20, 3).tolist()
frames2 = dict(zip(("30", "40", "50"), picks))
inputs, ours = {}, {}
for L, i in frames2.items():
    fr = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))[i]
    f = s2.Frame(int(L), i, fr, None)
    st = s2.state_from_raw(fr)
    r = s2.evaluate(f, st, f.true)
    g_l, g_i, g_u = r["g"]
    key = f"L{L}_f{i}"
    inputs[key] = dict(task_loads=fr["task_loads"], v2u_connection_matrix=fr["v2u_connection_matrix"], alloc=fr["detailed_allocation"],
                       p_i=fr["power_matrix"]["V2I_power_dBm"], p_u=fr["power_matrix"]["V2U_power_dBm"], v2i_abs=fr["v2i_abs"],
                       v2i_ff=fr["v2i_fast_fading"], v2u_pl=fr["v2u_pathloss"], v2u_ff=fr["v2u_fast_fading"],
                       g_l=g_l.tolist(), g_i=g_i.tolist(), g_u=g_u.tolist())
    ours[key] = dict(delay=r["delay"].tolist(), loaded=f.loaded.tolist(), times={k: np.asarray(v).tolist() for k, v in r["times"].items()},
                     ri=r["rates"][0].tolist(), ru=r["rates"][1].tolist())
json.dump(inputs, open(HERE / "audit_inputs.json", "w", encoding="utf-8"))
subprocess.run([sys.executable, str(HERE / "audit_manual.py")], check=True)
man = json.load(open(HERE / "audit_manual_out.json", encoding="utf-8"))
c2 = {}
for key in inputs:
    md = np.array([x["delay"] for x in man[key]])
    od = np.array(ours[key]["delay"])
    ld = np.array(ours[key]["loaded"])
    mr = np.array([x["rate_v2i_mbps"] for x in man[key]])
    c2[key] = dict(loaded=int(ld.sum()), max_abs_diff_delay=float(np.abs(md - od)[ld].max()),
                   max_abs_diff_rate_v2i=float(np.abs(mr - np.array(ours[key]["ri"]))[ld].max()))
out["check2"] = dict(frames=c2, passed=bool(max(v["max_abs_diff_delay"] for v in c2.values()) < 1e-6))

# 3
key = f"L40_f{frames2['40']}"
chosen = {}
for x in man[key]:
    if x["load_mb"] <= 0:
        continue
    branch = max(("local", x["local"]), ("bs", x["total_bs"]), ("uav", x["total_uav"]), key=lambda t: t[1])[0]
    if branch == "local":
        kind = "local"
    else:
        tx, wait, comp = (x["tx_bs"], x["wait_bs"], x["comp_bs"]) if branch == "bs" else (x["tx_uav"], x["wait_uav"], x["comp_uav"])
        kind = "queue" if wait >= max(tx, comp) else "transmission" if tx >= comp else "compute"
    if kind in ("local", "queue", "transmission") and kind not in chosen:
        chosen[kind] = dict(x, dominant=kind, branch=branch)
cols = ["dominant", "veh", "load_mb", "g_local", "g_bs", "g_uav", "uav", "rbs_v2i", "rate_v2i_mbps", "rbs_v2u", "rate_v2u_mbps", "local",
        "tx_bs", "arrival_bs", "start_bs", "wait_bs", "comp_bs", "total_bs", "tx_uav", "wait_uav", "comp_uav", "total_uav", "delay", "deadline_met"]
with open(HERE / "audit_walkthrough.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(cols)
    for k in ("local", "queue", "transmission"):
        if k in chosen:
            w.writerow([chosen[k].get(cc) for cc in cols])
out["walkthrough"] = dict(frame=key, vehicles={k: v["veh"] for k, v in chosen.items()}, missing=[k for k in ("local", "queue", "transmission") if k not in chosen])

# 4
lp = []
for L in s2.LOADS:
    before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
    for i in range(4):
        fr = before[i]
        f = s2.Frame(L, i, fr, None)
        st = s2.state_from_raw(fr)
        ri, ru = s2.compute_rates(f, st, f.true)
        w_i, w_u = 10 ** (st.p_i / 10) / 1000, 10 ** (st.p_u / 10) / 1000
        kw = dict(D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=f.qi, Qu=f.qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            a = s2.TaskAllocationOptimizer(**kw).solve()
            b = c.ExtendedLP(np.zeros(f.n), **kw).solve()
        fl = F.FastLP(f)
        g = fl.solve(st, ri, ru, np.zeros(f.n), f.qi, f.qu)
        ga = np.concatenate([a["gamma_l"], a["gamma_i"], a["gamma_u"].ravel()])
        gb = np.concatenate([b["gamma_l"], b["gamma_i"], b["gamma_u"].ravel()])
        gf = np.concatenate([g[0], g[1], g[2].ravel()])
        lp.append(dict(load=L, frame=i, obj_authors=float(a["objective_value"]), obj_diff_ext=abs(a["objective_value"] - b["objective_value"]),
                       obj_diff_fast=abs(a["objective_value"] - fl.obj), frac_diff_ext=float(np.abs(ga - gb).max()), frac_diff_fast=float(np.abs(ga - gf).max())))
out["check4"] = dict(frames=lp, max_obj_diff_ext=max(x["obj_diff_ext"] for x in lp), max_obj_diff_fast=max(x["obj_diff_fast"] for x in lp),
                     frames_frac_equal_ext=sum(x["frac_diff_ext"] < 1e-6 for x in lp), frames_frac_equal_fast=sum(x["frac_diff_fast"] < 1e-6 for x in lp),
                     max_frac_diff_ext=max(x["frac_diff_ext"] for x in lp), max_frac_diff_fast=max(x["frac_diff_fast"] for x in lp))
out["check4"]["passed_objective"] = bool(max(out["check4"]["max_obj_diff_ext"], out["check4"]["max_obj_diff_fast"]) < 1e-6 * max(1, max(x["obj_authors"] for x in lp)))
json.dump(dict(out, frames_check2=frames2, check1_frames=rows1), open(HERE / "step6_audit.json", "w", encoding="utf-8"), indent=1)
json.dump(chosen, open(HERE / "audit_walkthrough_rows.json", "w", encoding="utf-8"), indent=1)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "frames"} for k, v in out.items()}, indent=1))
