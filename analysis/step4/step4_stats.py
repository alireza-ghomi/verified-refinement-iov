"""Step 4 statistics and verdicts, with the rules of step4_plan.md. Writes step4_results.json and the per-frame CSVs."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import t as tdist
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
LOADS = [30, 35, 40, 45, 50]
EVS = ("E_erg", "K20000", "E_auth")
METRICS = ["success_loaded", "success_50", "total_delay", "energy", "J"]
HIGHER = {"success_loaded": True, "success_50": True, "total_delay": False, "energy": False, "J": False}
ALPHA = 0.05


def jl(name):
    p = HERE / name
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def wp(d, alt="greater"):
    d = np.asarray(d, float)
    if np.allclose(d, 0, atol=1e-12):
        return 1.0
    return float(wilcoxon(d, zero_method="wilcox", alternative=alt, method="auto").pvalue)


def holm(items, key="p", out="p_holm"):
    m = len(items)
    run = 0.0
    for i, it in enumerate(sorted(items, key=lambda x: x[key])):
        run = max(run, min(1.0, (m - i) * it[key]))
        it[out] = run


def boot(groups, seed, n=10000):
    """Circular block bootstrap of the mean; groups = list of 1-D series resampled separately (block 5)."""
    rng = np.random.default_rng(seed)
    tot, cnt = np.zeros(n), 0
    for arr in groups:
        arr = np.asarray(arr, float)
        nb = int(np.ceil(len(arr) / 5))
        st = rng.integers(0, len(arr), size=(n, nb))
        for off in range(5):
            tot += arr[(st + off) % len(arr)].sum(axis=1)
        cnt += nb * 5
    return tot / cnt


# Part A
A_rows = jl("step4_a_rows.jsonl") + jl("step4_a_v2v.jsonl")
fvA = defaultdict(dict)
for r in A_rows:
    key = (r["load"], r["frame"])
    cell = fvA[r["method"]].setdefault(key, defaultdict(list))
    for ev in EVS + ("E_auth_resolve", "K20000_resolve"):
        if ev in r:
            for m in METRICS + ["failed"]:
                cell[(ev, m)].append(r[ev][m])
    cell[("t", "time_s")].append(r["time_s"])
fvA = {n: {k: {kk: float(np.mean(v)) for kk, v in cell.items()} for k, cell in d.items()} for n, d in fvA.items()}


def series(name, ev, m, keys):
    return np.array([fvA[name][k][(ev, m)] for k in keys])


def a_diff(a, b, ev="E_erg", m="success_loaded", scope="all", scale=100.0):
    keys = sorted(k for k in set(fvA[a]) & set(fvA[b]) if scope == "all" or k[0] == scope)
    d = (series(a, ev, m, keys) - series(b, ev, m, keys)) * scale
    groups = [[d[i] for i, k in enumerate(keys) if k[0] == L] for L in LOADS if any(k[0] == L for k in keys)]
    bm = boot(groups, sum(map(ord, a + b + ev + m + str(scope))))
    return keys, d, dict(a=a, b=b, ev=ev, metric=m, scope=scope, n=len(keys), mean_a=float(series(a, ev, m, keys).mean() * scale),
                         mean_b=float(series(b, ev, m, keys).mean() * scale), mean_diff=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)),
                         ci_hi=float(np.percentile(bm, 97.5)), lo1=float(np.percentile(bm, 5)), hi1=float(np.percentile(bm, 95)))


def a_hypotheses(ev):
    H = {}
    _, d, h = a_diff("O3", "O0", ev)
    h["p"] = wp(d)
    H["4A1"] = h
    _, d, h = a_diff("O3", "M5_B30", ev)
    h["p"] = wp(d + 0.2)
    _, d0, g5 = a_diff("M5_B30", "O0", ev)
    _, d3, g3 = a_diff("O3", "O0", ev)
    h["ratio_gain_O3_over_M5"] = g3["mean_diff"] / g5["mean_diff"] if g5["mean_diff"] else None
    H["4A2"] = h
    for k in (2, 4):
        _, d, h = a_diff(f"O3+removal-only|k{k}", "O3", ev)
        h["p"] = wp(0.5 - d)
        H[f"4A3_k{k}"] = h
    _, d, h = a_diff("M5O3_B30", "O3", ev)
    h["p"] = wp(d - 0.5)
    H["4A4"] = h
    holm(list(H.values()))
    a1 = H["4A1"]
    a1["verdict"] = "confirmed" if a1["p_holm"] < ALPHA and a1["lo1"] > 0 else "rejected" if a1["mean_diff"] <= 0 or (a1["p_holm"] >= ALPHA and a1["ci_hi"] < 0.2) else "inconclusive"
    a2 = H["4A2"]
    a2["verdict"] = "confirmed" if a2["p_holm"] < ALPHA and a2["lo1"] > -0.2 else "rejected" if a2["hi1"] < -0.2 else "inconclusive"
    ks = [H["4A3_k2"], H["4A3_k4"]]
    v3 = "confirmed" if all(h["ci_hi"] < 0.5 and h["p_holm"] < ALPHA for h in ks) else "rejected" if any(h["ci_lo"] >= 0.5 for h in ks) else "inconclusive"
    for h in ks:
        h["verdict_family"] = v3
    a4 = H["4A4"]
    a4["verdict"] = "confirmed" if a4["p_holm"] < ALPHA and a4["lo1"] >= 0.5 else "rejected" if a4["ci_hi"] < 0.5 else "inconclusive"
    return H, v3


HA, v3_main = a_hypotheses("E_erg")
HA_held, v3_held = a_hypotheses("K20000")

A_compare = []
for n in fvA:
    for ref in ("O0", "M5_B30"):
        if n == ref or not set(fvA[n]) & set(fvA[ref]):
            continue
        for ev in EVS:
            for scope in LOADS + ["all"]:
                for m in METRICS:
                    try:
                        A_compare.append(a_diff(n, ref, ev, m, scope, 100.0 if m.startswith("success") else 1.0)[2])
                    except KeyError:
                        pass
fam = defaultdict(list)
for x in A_compare:
    keys = sorted(k for k in set(fvA[x["a"]]) & set(fvA[x["b"]]) if x["scope"] == "all" or k[0] == x["scope"])
    sc = 100.0 if x["metric"].startswith("success") else 1.0
    d = (series(x["a"], x["ev"], x["metric"], keys) - series(x["b"], x["ev"], x["metric"], keys)) * sc
    x["p"] = wp(d, "two-sided")
    fam[(x["b"], x["ev"], x["metric"], str(x["scope"]))].append(x)
for items in fam.values():
    holm(items)

A_means = {}
for n, d in fvA.items():
    A_means[n] = {}
    for scope in LOADS + ["all"]:
        ks = [k for k in d if scope == "all" or k[0] == scope]
        A_means[n][str(scope)] = {f"{ev}/{m}": float(np.mean([d[k][(ev, m)] for k in ks])) for ev in EVS for m in METRICS + ["failed"] if (ev, m) in d[ks[0]]}
        A_means[n][str(scope)]["time_parallel_median"] = float(np.median([d[k][("t", "time_s")] for k in ks]))

timing = {}
for r in jl("step4_a_timing.jsonl"):
    timing.setdefault(r["method"], []).append(r["time_s"])
timing = {k: dict(n=len(v), median=float(np.median(v)), p95=float(np.percentile(v, 95))) for k, v in timing.items()}
fast = json.load(open(HERE / "step4_fast.json", encoding="utf-8")) if (HERE / "step4_fast.json").exists() else None
a0 = json.load(open(HERE / "step4_a0.json", encoding="utf-8"))

with open(HERE / "step4_a_per_frame.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["load", "frame", "method", "seed", "time_s"] + [f"{ev}_{m}" for ev in EVS for m in METRICS + ["failed"]])
    for r in A_rows:
        w.writerow([r["load"], r["frame"], r["method"], r.get("seed"), r["time_s"]] + [r[ev][m] if ev in r else "" for ev in EVS for m in METRICS + ["failed"]])

# Part B
B_rows = jl("step4_b_rows.jsonl")
slot = defaultdict(lambda: defaultdict(list))
for r in B_rows:
    tag = f"{r['method']}@{r['decision']}"
    for ev in ("internal", "K20000", "E_auth"):
        if ev in r:
            for m in METRICS + ["failed"]:
                slot[(tag, ev, m)][(r["seed"], r["load"], r["slot"])].append(r[ev][m])
    slot[(tag, "t", "time_s")][(r["seed"], r["load"], r["slot"])].append(r["time_s"])
slot = {k: {kk: float(np.mean(v)) for kk, v in d.items()} for k, d in slot.items()}


def seed_values(tag, ev, m, load=None):
    d = slot[(tag, ev, m)]
    out = []
    for s in range(10):
        vals = [v for (ss, L, _), v in d.items() if ss == s and (load is None or L == load)]
        out.append(np.mean(vals) if vals else np.nan)
    return np.array(out)


def seed_test(x, y_=None, shift=0.0, scale=100.0):
    d = x * scale if y_ is None else (x - y_) * scale
    d = d + shift
    n = len(d)
    se = d.std(ddof=1) / np.sqrt(n)
    q = tdist.ppf(0.975, n - 1)
    return dict(mean=float(d.mean() - shift), ci_lo=float(d.mean() - q * se - shift), ci_hi=float(d.mean() + q * se - shift),
                p=wp(d, "greater"), per_seed=(d - shift).round(3).tolist())


def slot_boot(tag_a, tag_b, ev, m, scale=100.0):
    da, db = slot[(tag_a, ev, m)], slot[(tag_b, ev, m)]
    groups = []
    for s in range(10):
        for L in LOADS:
            ks = sorted(k for k in da if k[0] == s and k[1] == L and k in db)
            if ks:
                groups.append([(da[k] - db[k]) * scale for k in ks])
    bm = boot(groups, sum(map(ord, tag_a + tag_b + ev + m)))
    return float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))


def criteria(ev):
    out = {}
    if not B_rows:
        return out
    S = lambda tag, load=None: seed_values(tag, ev if "@LS" in tag else "internal", "success_loaded", load)  # noqa: E731
    out["R1"] = seed_test(S("C1_B30@LS"), S("C2_B30@LS"))
    out["R2"] = seed_test(S("C1_B30@LS"), S("M3_B30@LS"), shift=0.2)
    out["R3"] = seed_test(S("M5_B30@LS"), S("M0@LS"))
    fresh_gain = seed_values("M5_B30@fresh", "internal", "success_loaded") - seed_values("M0@fresh", "internal", "success_loaded")
    ls_gain = S("M5_B30@LS") - S("M0@LS")
    out["R4"] = seed_test(fresh_gain - ls_gain)
    out["R5a"] = seed_test(S("M0+removal-only|k2@LS"), S("M0@LS"))
    out["R5b"] = seed_test(S("O3+removal-only|k2@LS"), S("O3@LS"))
    out["R5b"]["p"] = wp(0.5 - (S("O3+removal-only|k2@LS") - S("O3@LS")) * 100)
    out["R6"] = seed_test(S("O3@LS"), S("M0@LS"))
    out["R7"] = seed_test(S("M0+V2V@LS"), S("M0@LS"))
    holm([out[k] for k in ("R1", "R2", "R3", "R4", "R5a", "R6", "R7")] + ([out["R5b"]] if v3_main == "confirmed" else []))
    for k, h in out.items():
        if k == "R5b":
            h["verdict"] = ("replicated" if h["ci_hi"] < 0.5 else "not replicated") if v3_main == "confirmed" else "not required (H-4A3 not confirmed)"
        elif k == "R2":
            h["verdict"] = "replicated" if h["ci_lo"] > -0.2 else "not replicated"
        else:
            h["verdict"] = "replicated" if h["ci_lo"] > 0 else "not replicated"
    if v3_main == "confirmed":
        both = out["R5a"]["verdict"] == "replicated" and out["R5b"]["verdict"] == "replicated"
        out["R5"] = dict(verdict="replicated" if both else "not replicated")
    else:
        out["R5"] = dict(verdict=out["R5a"]["verdict"])
    return out


RB = criteria("internal")
RB_held = criteria("K20000")
B_means, B_per_load, B1 = {}, {}, {}
if B_rows:
    tags = sorted({k[0] for k in slot})
    for tag in tags:
        for ev in ("internal", "K20000", "E_auth"):
            if (tag, ev, "success_loaded") not in slot:
                continue
            B_means[f"{tag}/{ev}"] = {m: float(np.nanmean(seed_values(tag, ev, m)) * (100 if m.startswith("success") else 1)) for m in METRICS + ["failed"]}
            B_per_load[f"{tag}/{ev}"] = {str(L): float(np.nanmean(seed_values(tag, ev, "success_loaded", L)) * 100) for L in LOADS}
        ts = list(slot[(tag, "t", "time_s")].values())
        B_means.setdefault(f"{tag}/time", {})
        B_means[f"{tag}/time"] = dict(median=float(np.median(ts)), p95=float(np.percentile(ts, 95)))
    # per-load replication of the criteria (seed level) and slot-level bootstrap, secondary
    secondary = {}
    for name, (a, b) in dict(R1=("C1_B30@LS", "C2_B30@LS"), R3=("M5_B30@LS", "M0@LS"), R5a=("M0+removal-only|k2@LS", "M0@LS"),
                             R5b=("O3+removal-only|k2@LS", "O3@LS"), R6=("O3@LS", "M0@LS"), R7=("M0+V2V@LS", "M0@LS"),
                             M5O3=("M5O3_B30@LS", "M0@LS"), M5O3_vs_O3=("M5O3_B30@LS", "O3@LS")).items():
        secondary[name] = dict(slot_boot=slot_boot(a, b, "internal", "success_loaded"),
                               per_load={str(L): seed_test(seed_values(a, "internal", "success_loaded", L), seed_values(b, "internal", "success_loaded", L)) for L in LOADS})
    # B1: M0 statistics, simulator vs authors
    m0 = [r for r in B_rows if r["method"] == "M0" and r["decision"] == "LS"]
    au = [r for r in json.load(open(HERE / "step4_a0_rows.json", encoding="utf-8")) if r["name"] == "M0"]
    for L in LOADS:
        def summ(rs, idle_of):
            terms = {t: sum(r["diag"]["terms"][t] for r in rs) for t in ("local", "tx", "queue", "server_compute")}
            nf = sum(terms.values()) or 1
            val = lambda r, m: r["internal"][m] if "internal" in r else r[m]  # noqa: E731  (sim rows / authors' A0 rows)
            return dict(success=float(np.mean([val(r, "success_loaded") for r in rs]) * 100),
                        failed=float(np.mean([val(r, "failed") for r in rs])),
                        idle=float(np.mean([idle_of(r) for r in rs])), bs_util=float(np.mean([r["diag"]["bs_util"] for r in rs])),
                        uav_util=float(np.mean([np.mean([r["diag"]["servers"][f"UAV{u}"]["util"] for u in range(5)]) for r in rs])),
                        **{f"term_{t}": v / nf for t, v in terms.items()})
        a_idle = json.load(open(HERE.parent / "step3" / "step3_audit.json", encoding="utf-8"))["idle_by_load"][str(L)]["idle_per_frame"]
        au_L = [r for r in au if r["load"] == L]
        B1[str(L)] = dict(sim=summ([r for r in m0 if r["load"] == L], lambda r: r["n_idle"]),
                          authors=summ(au_L, lambda r: a_idle[r["frame"]]))
else:
    secondary = {}

train_log = json.load(open(HERE / "uavmec" / "models" / "train_log_authors_like.json", encoding="utf-8"))
out = dict(a0=a0, A=dict(hypotheses=HA, A3_family=v3_main, hypotheses_heldout=HA_held, A3_family_heldout=v3_held, means=A_means, comparisons=A_compare,
                         timing=timing, fast=fast),
           B=dict(criteria=RB, criteria_heldout=RB_held, means=B_means, per_load=B_per_load, secondary=secondary, sanity=B1,
                  train=dict(log=train_log, seconds=train_log[-1]["t"]), n_rows=len(B_rows)))
with open(HERE / "step4_results.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1, default=float)
if B_rows:
    with open(HERE / "step4_b_per_slot.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "load", "slot", "method", "decision", "vseed", "time_s"] + [f"{ev}_{m}" for ev in ("internal", "K20000", "E_auth") for m in METRICS + ["failed"]])
        for r in B_rows:
            w.writerow([r["seed"], r["load"], r["slot"], r["method"], r["decision"], r.get("vseed"), r["time_s"]] +
                       [r[ev][m] if ev in r else "" for ev in ("internal", "K20000", "E_auth") for m in METRICS + ["failed"]])
print(json.dumps(dict(A=HA, A3=v3_main, A_held={k: v.get("verdict", v.get("verdict_family")) for k, v in HA_held.items()}, A3_held=v3_held,
                      B={k: (v.get("mean"), v.get("ci_lo"), v.get("ci_hi"), v["verdict"]) for k, v in RB.items()}), indent=1, default=float))
