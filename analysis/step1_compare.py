"""Step 1b: before-LLM vs after-LLM, frame by frame, using the authors' own evaluator.

before = simulation_data_cvx_drl_resource_{L}.json  (the input of LLM_Optimization_Loop.main)
after  = simulation_data_optimized_{L}.json         (the output of LLM_Optimization_Loop.main)

Both allocations go through the same pipeline, imported unmodified from the authors' code:
    rates (V2Ichannels / V2UChannel) -> LP (TaskAllocationOptimizer) -> calculate_real_delay_energy

Reads paper_code only; no bytecode is written there and no LLM is called.
"""
import csv
import io
import json
import contextlib
import os
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

sys.dont_write_bytecode = True
os.environ.setdefault("MPLBACKEND", "Agg")

HERE = Path(__file__).resolve().parent
REPO = next((HERE.parent / "paper_code").iterdir())
COPY = REPO / "simulated_data" / "simulated_data1 - 副本"
sys.path.insert(0, str(REPO))

from LLM_Optimization_Loop import N_TIMESLOTS, calculate_real_delay_energy  # noqa: E402
from TaskAllocation import TaskAllocationOptimizer  # noqa: E402
from test_channal import V2Ichannels, V2UChannel  # noqa: E402

LOADS = [30, 35, 40, 45, 50]
DEADLINE = 1.0
# ΔJ smaller than this counts as "unchanged".
TOL = 1e-6


def rates_from_alloc(frame):
    """Same steps as LLM_Optimization_Loop.main, lines 679-713."""
    n = len(frame["task_loads"])
    alloc = frame["detailed_allocation"]
    p_i = np.array(frame["power_matrix"]["V2I_power_dBm"])
    p_u = np.array(frame["power_matrix"]["V2U_power_dBm"])

    env_i = V2Ichannels(n, 55)
    env_i.set_power(p_i)
    env_i.V2I_channels_with_fastfading = np.array(frame["v2i_abs"])[:, np.newaxis] + np.array(frame["v2i_fast_fading"])
    env_i.sig2_dBm = -174 + 5
    i_list = [[] for _ in range(n)]
    for v, slots in alloc["v2i"].items():
        i_list[int(v)] = [s[1] for s in slots]
    ri = env_i.calculate_V2I_rate(i_list) / 1e6 / N_TIMESLOTS

    env_u = V2UChannel([(0, 0, 0)] * 5, [(0, 0)] * n, 55)
    env_u.set_power(p_u)
    env_u.PathLoss = np.array(frame["v2u_pathloss"])
    env_u.FastFading = np.array(frame["v2u_fast_fading"])
    u_list = [[[] for _ in range(5)] for _ in range(n)]
    for v, d in alloc["v2u"].items():
        for u, slots in d.items():
            u_list[int(v)][int(u)] = [s[1] for s in slots]
    ru = env_u.calculate_V2U_rate(u_list) / 1e6 / N_TIMESLOTS
    return ri, ru, p_i, p_u


def evaluate(frame, rates=None):
    """Same steps as LLM_Optimization_Loop.main, lines 736-768."""
    d = np.array(frame["task_loads"])
    conn = np.array(frame["v2u_connection_matrix"])
    ri, ru, p_i, p_u = rates_from_alloc(frame) if rates is None else rates
    w_u = 10 ** (p_u / 10) / 1000
    w_i = 10 ** (p_i / 10) / 1000
    with np.errstate(divide="ignore", invalid="ignore"):
        lp = TaskAllocationOptimizer(
            D=d, V2U=conn, Ru=ru, Ri=ri, Qi=np.array(frame["Qi"]), Qu=np.array(frame["Qu"]),
            Pv2u=w_u, Pv2i=w_i, delta_t=1.0,
        ).solve()
    m = calculate_real_delay_energy(
        task_loads=d, V2U_matrix=conn, V2I_rates=ri, V2U_rates=ru,
        gamma_l=lp["gamma_l"], gamma_i=lp["gamma_i"], gamma_u=lp["gamma_u"], P_v2i=w_i, P_v2u=w_u,
    )
    return dict(
        delay=m["per_vehicle_delay"], total_delay=float(m["total_delay"]), total_energy=float(m["total_energy"]),
        lp_obj=float(lp["objective_value"]), ri=ri, ru=ru,
    )


def metrics(delay, total_delay, total_energy, flight):
    delay = np.asarray(delay, dtype=float)
    viol = float(np.maximum(0, delay - DEADLINE).sum())
    return dict(
        failed=int((delay > DEADLINE).sum()),
        violation=viol,
        total_delay=float(total_delay),
        total_energy=float(total_energy),
        # 绘图.py lines 247, 297-300 (Fig. 10): w1=1, w2=0.001, 1/w3=20, w4=0.001
        J_fig10=float(total_delay + 0.001 * total_energy + 20 * viol + 0.001 * flight),
        # Paper Table I and Eq. (36a): w1=1, w2=0.001, w3=5
        J_paper=float(total_delay + 0.001 * total_energy + 5 * viol),
    )


def alloc_sets(frame):
    a = frame["detailed_allocation"]
    links = {}
    for v, slots in a["v2i"].items():
        if slots:
            links[("v2i", int(v), None)] = {tuple(s) for s in slots}
    for v, d in a["v2u"].items():
        for u, slots in d.items():
            if slots:
                links[("v2u", int(v), int(u))] = {tuple(s) for s in slots}
    return links


def alloc_diff(b, a):
    lb, la = alloc_sets(b), alloc_sets(a)
    moved = sum(len(la.get(k, set()) - lb.get(k, set())) for k in set(la) | set(lb))
    n = len(b["task_loads"])
    conn = np.array(a["v2u_connection_matrix"])
    wasted = sum(len(s) for k, s in la.items() if k[0] == "v2u" and conn[k[1], k[2]] != 1)
    all_a = [x for s in la.values() for x in s]
    return dict(
        rb_moved=moved,
        rb_total_before=sum(len(s) for s in lb.values()),
        rb_total_after=len(all_a),
        rb_dup_after=len(all_a) - len(set(all_a)),
        rb_on_uncovered_link=wasted,
        p_v2i_changed=int((~np.isclose(b["power_matrix"]["V2I_power_dBm"], a["power_matrix"]["V2I_power_dBm"])).sum()),
        p_v2u_changed=int((~np.isclose(b["power_matrix"]["V2U_power_dBm"], a["power_matrix"]["V2U_power_dBm"])).sum()),
        n_vehicles=n,
    )


def classify(delta, tol=TOL):
    return "better" if delta < -tol else "worse" if delta > tol else "same"


def summarize(rows, key, tol=TOL):
    n = len(rows)
    c = {"better": 0, "same": 0, "worse": 0}
    for r in rows:
        c[classify(r[key], tol)] += 1
    return {k: dict(n=v, pct=round(100 * v / n, 1)) for k, v in c.items()}


records = []
checks = {}
for L in LOADS:
    before = json.load(open(COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
    after = json.load(open(COPY / f"simulation_data_optimized_{L}.json", encoding="utf-8"))
    assert len(before) == len(after)
    chk = dict(frames=len(before), state_equal=0, rate_err_before=0.0, delay_err_before=0.0, energy_err_before=0.0,
               delay_err_after=0.0, energy_err_after=0.0, rate_err_after=0.0, lpobj_err_after=0.0,
               delay_err_before_recalc=0.0, energy_err_before_recalc=0.0, delay_gap_before_vs_after=0.0,
               loaded_zero_rate_before=0, loaded_zero_rate_after=0)
    for i, (b, a) in enumerate(zip(before, after)):
        same_state = all(np.array_equal(b[k], a[k]) for k in (
            "task_loads", "veh_positions", "uav_positions", "v2u_connection_matrix",
            "v2i_abs", "v2i_fast_fading", "v2u_pathloss", "v2u_fast_fading", "Qi", "Qu"))
        chk["state_equal"] += int(same_state)
        flight = float(b["total_uav_flight_energy"])

        with contextlib.redirect_stdout(io.StringIO()):
            e_b = evaluate(b)
            e_a = evaluate(a)
            # Logged rates: reproduces main.py's own LP input for the "before" allocation.
            r_log = (np.array(b["V2I_rates"]), np.array(b["V2U_rates"]),
                     np.array(b["power_matrix"]["V2I_power_dBm"]), np.array(b["power_matrix"]["V2U_power_dBm"]))
            e_b_log = evaluate(b, r_log)

        conn = np.array(b["v2u_connection_matrix"]).astype(bool)
        chk["rate_err_before"] = max(chk["rate_err_before"], float(np.abs(e_b["ri"] - np.array(b["V2I_rates"]))[np.array(b["task_loads"]) > 0].max()),
                                     float(np.abs(e_b["ru"] - np.array(b["V2U_rates"]))[conn].max()) if conn.any() else 0.0)
        chk["rate_err_after"] = max(chk["rate_err_after"], float(np.abs(e_a["ri"] - np.array(a["V2I_rates"])).max()),
                                    float(np.abs(e_a["ru"] - np.array(a["V2U_rates"])).max()))
        chk["delay_err_before"] = max(chk["delay_err_before"], float(np.abs(e_b_log["delay"] - np.array(b["per_vehicle_delay"])).max()))
        chk["energy_err_before"] = max(chk["energy_err_before"], abs(e_b_log["total_energy"] - b["total_energy"]))
        chk["delay_err_after"] = max(chk["delay_err_after"], float(np.abs(np.round(e_a["delay"], 1) - np.array(a["per_vehicle_delay"])).max()))
        chk["energy_err_after"] = max(chk["energy_err_after"], abs(e_a["total_energy"] - a["total_energy"]))
        chk["lpobj_err_after"] = max(chk["lpobj_err_after"], abs(round(e_a["lp_obj"], 1) - a["total_delay_optimized"]))
        chk["delay_err_before_recalc"] = max(chk["delay_err_before_recalc"], float(np.abs(e_b["delay"] - np.array(b["per_vehicle_delay"])).max()))
        chk["energy_err_before_recalc"] = max(chk["energy_err_before_recalc"], abs(e_b["total_energy"] - b["total_energy"]))
        # Shows the reproduction check can fail: the two allocations do give different delays.
        chk["delay_gap_before_vs_after"] = max(chk["delay_gap_before_vs_after"], float(np.abs(e_b["delay"] - e_a["delay"]).max()))
        loaded = np.array(b["task_loads"]) > 0
        for tag, e in (("before", e_b), ("after", e_a)):
            chk[f"loaded_zero_rate_{tag}"] += int((e["ri"][loaded] <= 0).sum() + (e["ru"][loaded] * conn[loaded] == 0)[conn[loaded]].sum())

        m_b = metrics(e_b["delay"], e_b["total_delay"], e_b["total_energy"], flight)
        m_a = metrics(e_a["delay"], e_a["total_delay"], e_a["total_energy"], flight)
        m_b_log = metrics(b["per_vehicle_delay"], b["total_delay"], b["total_energy"], flight)
        m_a_log = metrics(a["per_vehicle_delay"], a["total_delay"], a["total_energy"], float(a["total_uav_flight_energy"]))
        ad = alloc_diff(b, a)
        rec = dict(load=L, frame=i, state_equal=same_state, **ad)
        for tag, m in (("before", m_b), ("after", m_a), ("before_logged", m_b_log), ("after_logged", m_a_log)):
            for k, v in m.items():
                rec[f"{tag}_{k}"] = v
        # Line 774 of LLM_Optimization_Loop.py rounds "after" delays only. Control: round both sides, or neither.
        rec["before_rounded_failed"] = int((np.round(e_b["delay"], 1) > DEADLINE).sum())
        rec["after_rounded_failed"] = int((np.round(e_a["delay"], 1) > DEADLINE).sum())
        rec["after_failed_hidden_by_rounding"] = int(((e_a["delay"] > DEADLINE) & (np.round(e_a["delay"], 1) <= DEADLINE)).sum())
        rec["before_max_delay"] = float(e_b["delay"].max())
        rec["after_max_delay"] = float(e_a["delay"].max())
        rec["before_lp_obj"] = e_b["lp_obj"]
        rec["after_lp_obj"] = e_a["lp_obj"]
        rec["llm_acted"] = bool(ad["rb_moved"] or ad["p_v2i_changed"] or ad["p_v2u_changed"])
        for k in ("J_fig10", "J_paper", "failed", "total_delay", "total_energy", "violation"):
            rec[f"d_{k}"] = rec[f"after_{k}"] - rec[f"before_{k}"]
            rec[f"d_logged_{k}"] = rec[f"after_logged_{k}"] - rec[f"before_logged_{k}"]
        rec["d_lp_obj"] = e_a["lp_obj"] - e_b["lp_obj"]
        records.append(rec)
    checks[L] = chk

summary = {}
for L in LOADS + ["all"]:
    rows = [r for r in records if L == "all" or r["load"] == L]
    acted = [r for r in rows if r["llm_acted"]]
    summary[L] = dict(
        median_d_J_fig10=np.median([r["d_J_fig10"] for r in rows]),
        median_d_J_paper=np.median([r["d_J_paper"] for r in rows]),
        mean_violation=dict(before=np.mean([r["before_violation"] for r in rows]), after=np.mean([r["after_violation"] for r in rows])),
        mean_lp_obj=dict(before=np.mean([r["before_lp_obj"] for r in rows]), after=np.mean([r["after_lp_obj"] for r in rows])),
        mean_rounded_both_failed=dict(before=np.mean([r["before_rounded_failed"] for r in rows]), after=np.mean([r["after_rounded_failed"] for r in rows])),
        failed_hidden_by_rounding=sum(r["after_failed_hidden_by_rounding"] for r in rows),
        mean_max_delay=dict(before=np.mean([r["before_max_delay"] for r in rows]), after=np.mean([r["after_max_delay"] for r in rows])),
        sign_test_p=dict(
            J_fig10=binomtest(sum(r["d_J_fig10"] < -TOL for r in rows), sum(abs(r["d_J_fig10"]) > TOL for r in rows)).pvalue,
            J_paper=binomtest(sum(r["d_J_paper"] < -TOL for r in rows), sum(abs(r["d_J_paper"]) > TOL for r in rows)).pvalue,
            failed=binomtest(sum(r["d_failed"] < 0 for r in rows), sum(r["d_failed"] != 0 for r in rows)).pvalue,
        ),
        frames=len(rows),
        frames_llm_acted=len(acted),
        J_fig10=summarize(rows, "d_J_fig10"),
        J_paper=summarize(rows, "d_J_paper"),
        J_lp=summarize(rows, "d_lp_obj"),
        failed=summarize(rows, "d_failed", 0.5),
        J_fig10_relaxed_0p1pct={
            k: round(100 * sum(classify(r["d_J_fig10"] / r["before_J_fig10"], 1e-3) == k for r in rows) / len(rows), 1)
            for k in ("better", "same", "worse")
        },
        logged_J_fig10=summarize(rows, "d_logged_J_fig10"),
        logged_failed=summarize(rows, "d_logged_failed", 0.5),
        mean_before=dict(
            J_fig10=np.mean([r["before_J_fig10"] for r in rows]),
            J_paper=np.mean([r["before_J_paper"] for r in rows]),
            failed=np.mean([r["before_failed"] for r in rows]),
            delay=np.mean([r["before_total_delay"] for r in rows]),
            energy=np.mean([r["before_total_energy"] for r in rows]),
        ),
        mean_after=dict(
            J_fig10=np.mean([r["after_J_fig10"] for r in rows]),
            J_paper=np.mean([r["after_J_paper"] for r in rows]),
            failed=np.mean([r["after_failed"] for r in rows]),
            delay=np.mean([r["after_total_delay"] for r in rows]),
            energy=np.mean([r["after_total_energy"] for r in rows]),
        ),
        mean_logged_failed=dict(
            before=np.mean([r["before_logged_failed"] for r in rows]),
            after=np.mean([r["after_logged_failed"] for r in rows]),
        ),
        mean_rb_moved=np.mean([r["rb_moved"] for r in rows]),
        mean_p_changed=np.mean([r["p_v2i_changed"] + r["p_v2u_changed"] for r in rows]),
        max_rb_dup_after=max(r["rb_dup_after"] for r in rows),
        rb_on_uncovered_link=sum(r["rb_on_uncovered_link"] for r in rows),
    )


def default(o):
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(type(o))


with open(HERE / "step1_results.json", "w", encoding="utf-8") as fh:
    json.dump(dict(checks=checks, summary=summary), fh, indent=1, default=default)
with open(HERE / "step1_per_frame.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
    w.writeheader()
    w.writerows(records)

print(json.dumps(checks, indent=0))
print(json.dumps(summary, indent=0, default=default))
