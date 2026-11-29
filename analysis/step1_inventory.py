"""Step 1a: what does each result file actually store? Reads paper_code only; writes under analysis/."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = next((HERE.parent / "paper_code").iterdir())
COPY = REPO / "simulated_data" / "simulated_data1 - 副本"
TOP = REPO / "simulated_data"
SD1 = REPO / "simulated_data1"
FIRST = REPO / "simulated_data_llm_first"
LOADS = [30, 35, 40, 45, 50]


def md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest()[:8]


def describe(p):
    d = json.load(open(p, encoding="utf-8"))
    f = d[0]
    has_power = "power_matrix" in f
    pm_i = np.array([x["power_matrix"]["V2I_power_dBm"] for x in d]) if has_power else np.full(1, np.nan)
    pm_u = np.array([x["power_matrix"]["V2U_power_dBm"] for x in d]) if has_power else np.full(1, np.nan)
    delays = np.array([x["per_vehicle_delay"] for x in d])
    return dict(
        has_power=has_power,
        file=p.relative_to(REPO).as_posix(),
        md5=md5(p),
        mb=round(p.stat().st_size / 1e6, 2),
        frames=len(d),
        n_keys=len(f),
        has_alloc=f.get("detailed_allocation") is not None,
        has_channels="v2i_fast_fading" in f,
        has_Q="Qi" in f,
        extra=[k for k in ("total_delay_optimized", "lp_gamma_l") if k in f],
        load_sum=float(np.sum(f["task_loads"])),
        mean_total_delay=round(float(np.mean([x["total_delay"] for x in d])), 3),
        mean_total_energy=round(float(np.mean([x["total_energy"] for x in d])), 2),
        mean_failed=round(float(np.mean((delays > 1).sum(axis=1))), 3),
        delay_decimals_1=bool(np.allclose(delays, np.round(delays, 1))),
        p_v2i_range=[round(float(pm_i.min()), 2), round(float(pm_i.max()), 2)],
        p_v2u_range=[round(float(pm_u.min()), 2), round(float(pm_u.max()), 2)],
        p_equal_links=bool(np.allclose(pm_i, pm_u)),
    )


def state(p):
    d = json.load(open(p, encoding="utf-8"))
    return [
        dict(
            tl=np.array(x["task_loads"]),
            veh=np.array(x["veh_positions"]),
            uav=np.array(x["uav_positions"]),
            conn=np.array(x["v2u_connection_matrix"]),
        )
        for x in d
    ]


def n_same(a, b):
    out = dict(tl=0, veh=0, uav=0, conn=0)
    for x, y in zip(a, b):
        for k in out:
            out[k] += int(x[k].shape == y[k].shape and np.array_equal(x[k], y[k]))
    return out


rows = []
for folder in (TOP, COPY, SD1, FIRST):
    for p in sorted(folder.glob("simulation_data*.json")):
        rows.append(describe(p))

pairs = {}
for L in LOADS:
    base = state(COPY / f"simulation_data_cvx_drl_resource_{L}.json")
    others = {
        "optimized(copy)": COPY / f"simulation_data_optimized_{L}.json",
        "simulation_data(copy)": COPY / f"simulation_data_{L}.json",
        "simulation_data(top)": TOP / f"simulation_data_{L}.json",
        "simulation_data(sd1)": SD1 / f"simulation_data_{L}.json",
        "with_LAM(copy)": COPY / f"simulation_data_with_LAM_{L}.json",
        "with_LAM(top)": TOP / f"simulation_data_with_LAM_{L}.json",
        "llm_first": FIRST / f"simulation_data_llm_first_{L}.json",
    }
    pairs[L] = {k: n_same(base, state(p)) for k, p in others.items()}
    pairs[L]["simulation_data(top) vs with_LAM(top)"] = n_same(
        state(TOP / f"simulation_data_{L}.json"), state(TOP / f"simulation_data_with_LAM_{L}.json")
    )
    pairs[L]["simulation_data(sd1) vs with_LAM(sd1)"] = n_same(
        state(SD1 / f"simulation_data_{L}.json"), state(SD1 / f"simulation_data_with_LAM_{L}.json")
    )
    # Which baseline, if any, was llm_first built on?
    pairs[L]["llm_first vs optimized(copy)"] = n_same(
        state(FIRST / f"simulation_data_llm_first_{L}.json"), state(COPY / f"simulation_data_optimized_{L}.json")
    )

opt_results = {}
for p in sorted(COPY.glob("optimization_results*.json")):
    d = json.load(open(p, encoding="utf-8"))
    v = d["vehicles"]
    first = v[0] if isinstance(v, list) else next(iter(v.values()))
    opt_results[p.name] = dict(
        top_keys=list(d.keys()),
        overall=d["overall_objective_value"],
        n_vehicles=len(v),
        vehicle_keys=list(first.keys()) if isinstance(first, dict) else str(type(first)),
    )

out = dict(files=rows, state_match_vs_cvx_drl_resource=pairs, optimization_results=opt_results)
with open(HERE / "step1_inventory.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)

for r in rows:
    if any(f"_{L}.json" in r["file"] for L in (30, 50)) or r["file"].endswith("optimized.json"):
        if any(k in r["file"] for k in ("MADQN", "MADRL", "maddpg", "lvm", "cvx2", "height")):
            continue
        print(r)
print(json.dumps(pairs[30], indent=0))
print(json.dumps(pairs[50], indent=0))
print(json.dumps(opt_results["optimization_results_30.json"]))
