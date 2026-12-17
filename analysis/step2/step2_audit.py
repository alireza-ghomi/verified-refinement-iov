"""Step 2 pre-flight: facts about the published frames that decide how the methods can be defined.

Reads paper_code only. No LLM, no network. Writes step2_audit.json next to this file.
"""
import contextlib
import io
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
os.environ.setdefault("MPLBACKEND", "Agg")

HERE = Path(__file__).resolve().parent
REPO = next((HERE.parent.parent / "paper_code").iterdir())
COPY = REPO / "simulated_data" / "simulated_data1 - 副本"
sys.path.insert(0, str(REPO))

with contextlib.redirect_stdout(io.StringIO()):
    from LLM_Optimization_Loop import N_TIMESLOTS, calculate_real_delay_energy
    from TaskAllocation import TaskAllocationOptimizer
    from test_channal import V2Ichannels, V2UChannel

LOADS = [30, 35, 40, 45, 50]
data = {
    L: dict(
        before=json.load(open(COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8")),
        after=json.load(open(COPY / f"simulation_data_optimized_{L}.json", encoding="utf-8")),
    )
    for L in LOADS
}


def link_items(a):
    for v, s in a["v2i"].items():
        yield "v2i", int(v), None, s
    for v, d in a["v2u"].items():
        for u, s in d.items():
            yield "v2u", int(v), int(u), s


def rates(f):
    n = len(f["task_loads"])
    env_i = V2Ichannels(n, 55)
    env_i.set_power(np.array(f["power_matrix"]["V2I_power_dBm"]))
    env_i.V2I_channels_with_fastfading = np.array(f["v2i_abs"])[:, None] + np.array(f["v2i_fast_fading"])
    env_i.sig2_dBm = -174 + 5
    il = [[] for _ in range(n)]
    for v, s in f["detailed_allocation"]["v2i"].items():
        il[int(v)] = [x[1] for x in s]
    ri = env_i.calculate_V2I_rate(il) / 1e6 / N_TIMESLOTS
    env_u = V2UChannel([(0, 0, 0)] * 5, [(0, 0)] * n, 55)
    env_u.set_power(np.array(f["power_matrix"]["V2U_power_dBm"]))
    env_u.PathLoss = np.array(f["v2u_pathloss"])
    env_u.FastFading = np.array(f["v2u_fast_fading"])
    ul = [[[] for _ in range(5)] for _ in range(n)]
    for v, d in f["detailed_allocation"]["v2u"].items():
        for u, s in d.items():
            ul[int(v)][int(u)] = [x[1] for x in s]
    ru = env_u.calculate_V2U_rate(ul) / 1e6 / N_TIMESLOTS
    return ri, ru


out = {}
for L in LOADS:
    for tag in ("before", "after"):
        c = dict(free_rb=[], dup_rb=[], rb_zero_load=0, rb_uncovered=0, loaded_no_v2i=0, covered_no_v2u=0,
                 multi_cover=0, free_ride_frac=[], gamma_u_zero_rate=0.0, gamma_i_zero_rate=0.0, lp_ms=[], eval_ms=[],
                 rate_ms=[], rb_v2i_mean_ff=[], rb_v2u_mean_ff=[], link_rb_counts={})
        for f in data[L][tag]:
            a = f["detailed_allocation"]
            d = np.array(f["task_loads"])
            conn = np.array(f["v2u_connection_matrix"])
            used = []
            for kind, v, u, s in link_items(a):
                used += [tuple(x) for x in s]
                if d[v] <= 0:
                    c["rb_zero_load"] += len(s)
                if kind == "v2u" and conn[v, u] != 1:
                    c["rb_uncovered"] += len(s)
                c["link_rb_counts"][str(len(s))] = c["link_rb_counts"].get(str(len(s)), 0) + 1
                if s:
                    ff = np.array(f["v2i_fast_fading"])[v] if kind == "v2i" else np.array(f["v2u_fast_fading"])[v, u]
                    picked = float(np.mean([ff[x[1]] for x in s]) - ff.mean())
                    c["rb_v2i_mean_ff" if kind == "v2i" else "rb_v2u_mean_ff"].append(picked)
            c["free_rb"].append(110 - len(set(used)))
            c["dup_rb"].append(len(used) - len(set(used)))
            c["multi_cover"] += int((conn.sum(axis=1) > 1).sum())
            t0 = time.perf_counter()
            ri, ru = rates(f)
            c["rate_ms"].append(1e3 * (time.perf_counter() - t0))
            c["loaded_no_v2i"] += int(((d > 0) & (ri <= 0)).sum())
            c["covered_no_v2u"] += int(((d[:, None] > 0) & (conn == 1) & (ru <= 0)).sum())
            pi = 10 ** (np.array(f["power_matrix"]["V2I_power_dBm"]) / 10) / 1000
            pu = 10 ** (np.array(f["power_matrix"]["V2U_power_dBm"]) / 10) / 1000
            t0 = time.perf_counter()
            with np.errstate(divide="ignore", invalid="ignore"):
                lp = TaskAllocationOptimizer(D=d, V2U=conn, Ru=ru, Ri=ri, Qi=np.array(f["Qi"]), Qu=np.array(f["Qu"]),
                                             Pv2u=pu, Pv2i=pi, delta_t=1.0).solve()
            c["lp_ms"].append(1e3 * (time.perf_counter() - t0))
            t0 = time.perf_counter()
            calculate_real_delay_energy(task_loads=d, V2U_matrix=conn, V2I_rates=ri, V2U_rates=ru, gamma_l=lp["gamma_l"],
                                        gamma_i=lp["gamma_i"], gamma_u=lp["gamma_u"], P_v2i=pi, P_v2u=pu)
            c["eval_ms"].append(1e3 * (time.perf_counter() - t0))
            c["gamma_u_zero_rate"] += float((lp["gamma_u"] * ((conn == 1) & (ru <= 0)) * (d[:, None] > 0)).sum())
            c["gamma_i_zero_rate"] += float((lp["gamma_i"] * (ri <= 0) * (d > 0)).sum())
        for k in ("free_rb", "dup_rb"):
            c[k] = dict(min=min(c[k]), max=max(c[k]), mean=float(np.mean(c[k])))
        for k in ("lp_ms", "eval_ms", "rate_ms"):
            c[k] = round(float(np.median(c[k])), 2)
        for k in ("rb_v2i_mean_ff", "rb_v2u_mean_ff"):
            c[k] = round(float(np.mean(c[k])), 3)
        c.pop("free_ride_frac")
        out[f"{L}_{tag}"] = c

# Do the frames of different loads share mobility or fading? That sets what can be resampled independently.
cross = {}
for key in ("veh_positions", "uav_positions", "v2i_abs", "v2i_fast_fading", "v2u_fast_fading", "v2u_pathloss", "v2u_connection_matrix"):
    cross[key] = int(sum(np.array_equal(x[key], y[key]) for x, y in zip(data[30]["before"], data[50]["before"])))
# Frame-to-frame persistence of the channel within one load: same-vehicle correlation.
persist = {}
b = data[40]["before"]
for key in ("v2i_fast_fading", "v2u_fast_fading", "v2i_abs", "v2u_pathloss"):
    persist[key] = round(float(np.mean([np.corrcoef(np.ravel(b[i][key]), np.ravel(b[i + 1][key]))[0, 1] for i in range(19)])), 4)
pos = np.array([np.linalg.norm(np.array(b[i]["veh_positions"]) - np.array(b[i + 1]["veh_positions"]), axis=1).max() for i in range(19)])
tl = np.array([np.mean(np.array(b[i]["task_loads"]) == np.array(b[i + 1]["task_loads"])) for i in range(19)])
result = dict(per_file=out, frames_equal_L30_vs_L50=cross, frame_to_frame_corr_L40=persist,
              max_vehicle_step_m=round(float(pos.max()), 2), share_same_task_load=round(float(tl.mean()), 3),
              J_series_autocorr_note="see step2_results.json")
with open(HERE / "step2_audit.json", "w", encoding="utf-8") as fh:
    json.dump(result, fh, indent=1)
print(json.dumps(result, indent=0))
