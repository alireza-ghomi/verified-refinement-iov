"""Step 6c statistics: L0 - O0 and L1 - C1 per repeat and pooled over the 3 repeats (rep 1 = step 5b), plus the between-repeat spread.
Uses the step-5b bootstrap and Wilcoxon (imported functions are re-implemented identically here to avoid running step5b_stats)."""
import json
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
S5B = HERE.parent / "step5b"
DIRS = {1: S5B, 2: HERE / "rep2", 3: HERE / "rep3"}


def jl(p):
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def fv(rows, method, ev, m="success_loaded"):
    out = {}
    for r in rows:
        if r["method"] == method:
            out.setdefault((r["load"], r["frame"]), []).append(r[ev][m])
    return {k: float(np.mean(v)) for k, v in out.items()}


def boot(keys, d, seed):  # identical to step5b_stats.boot
    rng = np.random.default_rng(seed)
    tot, cnt = np.zeros(10000), 0
    for L in sorted({k[0] for k in keys}):
        arr = np.array([x for k, x in sorted(zip(keys, d)) if k[0] == L])
        nb = int(np.ceil(len(arr) / 5))
        st = rng.integers(0, len(arr), size=(10000, nb))
        for off in range(5):
            tot += arr[(st + off) % len(arr)].sum(1)
        cnt += nb * 5
    return tot / cnt


def paired(a, b, seed):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    p = 1.0 if np.allclose(d, 0) else float(wilcoxon(d, zero_method="wilcox", alternative="two-sided").pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)), p=p)


rows_all = {r: jl(d / "step5b_rows.jsonl") + jl(d / "step5b_l0_rows.jsonl") for r, d in DIRS.items()}
raw3 = list(rows_all[3])  # repeat 3 as it stood before the six-frame completion (for the sensitivity rows)
# frames re-run after the key limit was raised (rep3/missing6) replace the "LLM error" rows of repeat 3
_m6 = jl(HERE / "rep3" / "missing6" / "step5b_l0_rows.jsonl")
if _m6:
    _k = {(x["load"], x["frame"]) for x in _m6}
    rows_all[3] = [x for x in rows_all[3] if not (x["method"] == "L0" and (x["load"], x["frame"]) in _k)] + _m6
# frames where the LLM call failed (key limit, step6c_deviations.md no. 7) are MISSING, not "DRL kept": drop them from L0
rows = {r: [x for x in v if not (x["method"] == "L0" and x.get("status") == "LLM error")] for r, v in rows_all.items()}
reps = [r for r in DIRS if any(x["method"] == "L1" for x in rows[r])]
calls = {r: {arm: jl(DIRS[r] / f) for arm, f in (("L1", "step5b_llm_calls.jsonl"), ("L0", "step5b_l0_calls.jsonl"))} for r in reps}

if _m6:
    calls[3]["L0"] += jl(HERE / "rep3" / "missing6" / "step5b_l0_calls.jsonl")

# deterministic arms must be identical to step 5b
det = {}
for r in reps[1:]:
    for m in ("O0", "O3", "C1", "M3"):
        a, b = fv(rows[1], m, "K20000", "J"), fv(rows[r], m, "K20000", "J")
        ks = set(a) & set(b)
        det[f"rep{r}_{m}"] = dict(frames=len(ks), max_abs_J_diff=float(max(abs(a[k] - b[k]) for k in ks)) if ks else None)

out = dict(repeats=reps, deterministic_max_abs_J_diff=det, per_repeat={}, pooled={}, spread={}, llm={})
for ev in ("K20000", "E_erg"):
    O0, C1 = fv(rows[1], "O0", ev), fv(rows[1], "C1", ev)
    per = {}
    for r in reps:
        per[r] = {"L0-O0": paired(fv(rows[r], "L0", ev), O0, 5), "L1-C1": paired(fv(rows[r], "L1", ev), C1, 3),
                  "L0": float(np.mean(list(fv(rows[r], "L0", ev).values()))) * 100, "L1": float(np.mean(list(fv(rows[r], "L1", ev).values()))) * 100}
    out["per_repeat"][ev] = per
    pool = {}
    for arm in ("L0", "L1"):
        per_rep = [fv(rows[r], arm, ev) for r in reps]
        keys = set.union(*[set(x) for x in per_rep])  # per-frame mean over the repeats that have the frame
        pool[arm] = {k: float(np.mean([x[k] for x in per_rep if k in x])) for k in keys}
    out["pooled"][ev] = {"L0-O0": paired(pool["L0"], O0, 5), "L1-C1": paired(pool["L1"], C1, 3),
                         "L0": float(np.mean(list(pool["L0"].values()))) * 100, "L1": float(np.mean(list(pool["L1"].values()))) * 100}
    sp = {}
    for key in ("L0-O0", "L1-C1"):
        m = np.array([per[r][key]["mean"] for r in reps])
        arm = key[:2]
        per_rep = [fv(rows[r], arm, ev) for r in reps]
        common = sorted(k for k in set.union(*[set(x) for x in per_rep]) if sum(k in x for x in per_rep) >= 2)
        fsd = np.array([np.std([x[k] for x in per_rep if k in x], ddof=1) for k in common]) * 100
        sp[key] = dict(means=m.tolist(), min=float(m.min()), max=float(m.max()), range=float(m.max() - m.min()), sd=float(m.std(ddof=1)),
                       mean_per_frame_sd_pp=float(fsd.mean()), share_frames_differ=float(np.mean(fsd > 1e-9)))
    out["spread"][ev] = sp
for r in reps:
    out["llm"][r] = {}
    for arm, cs in calls[r].items():
        ok = [x for x in cs if x.get("ok")]
        out["llm"][r][arm] = dict(attempts=len(cs), failed_attempts=len(cs) - len(ok), finish_error_responses=sum(x.get("finish") == "error" for x in ok), cost_usd=float(sum(x.get("cost_usd") or 0 for x in ok)),
                                  models=sorted({x["model"] for x in ok}), providers=sorted({str(x["provider"]) for x in ok}),
                                  latency_median=float(np.median([x["latency_s"] for x in ok])) if ok else None)
    out["llm"][r]["L0_status"] = {s: sum(1 for x in rows[r] if x["method"] == "L0" and x["status"] == s) for s in {x.get("status") for x in rows[r] if x["method"] == "L0"}}
    out["llm"][r]["frames"] = {m: len({(x["load"], x["frame"]) for x in rows[r] if x["method"] == m}) for m in ("L0", "L1")}
for r in reps:
    out["llm"][r]["time_per_frame_s"] = {}
    for arm in ("L0", "L1"):
        t = np.array([x["time_s"] for x in rows[r] if x["method"] == arm])
        out["llm"][r]["time_per_frame_s"][arm] = dict(median=float(np.median(t)), p95=float(np.percentile(t, 95)), max=float(t.max()), share_le_1s=float(np.mean(t <= 1.0)))

# sensitivity (descriptive; the primary per-repeat and pooled numbers above do not depend on this block)
FINISH_ERR = {(30, 10), (30, 16)}   # repeat 3: HTTP 200 but finish_reason=error, parsed as zero actions (deviation 11)
GUARD = {2: {(30, 1)}, 3: {(50, 10)}}   # frames changed by the guard of deviation 4
raw_err = {(x["load"], x["frame"]) for x in raw3 if x["method"] == "L0" and x.get("status") == "LLM error"}


def drop(d, ks):
    return {k: v for k, v in d.items() if k not in ks}


def mean_avail(ds):
    return {k: float(np.mean([d[k] for d in ds if k in d])) for k in set.union(*[set(d) for d in ds])}


sens, discarded = {}, {}
for ev in ("K20000", "E_erg"):
    O0, C1 = fv(rows[1], "O0", ev), fv(rows[1], "C1", ev)
    a, b, e = [fv(rows[r], "L0", ev) for r in (1, 2, 3)]
    before = fv(raw3, "L0", ev)
    cases = {
        "reps12": mean_avail([a, b]),
        "rep3_errors_as_DRL": before,
        "pooled3_errors_as_DRL": mean_avail([a, b, before]),
        "rep3_before_completion_n94": drop(before, raw_err),
        "pooled3_before_completion": mean_avail([a, b, drop(before, raw_err)]),
        "rep3_without_finish_errors": drop(e, FINISH_ERR),
        "pooled3_without_finish_errors": mean_avail([a, b, drop(e, FINISH_ERR)]),
        "pooled3_without_finish_errors_and_guard": mean_avail([a, drop(b, GUARD[2]), drop(e, FINISH_ERR | GUARD[3])]),
    }
    sens[ev] = {f"L0-O0_{k}": paired(v, O0, 5) for k, v in cases.items()}
    sens[ev]["L1-C1_reps12_never_aborted"] = paired(mean_avail([fv(rows[r], "L1", ev) for r in (1, 2)]), C1, 3)
    discarded[ev] = {}
    for r, sub in ((2, "interrupted"), (2, "interrupted2"), (3, "interrupted2")):
        old = [x for x in jl(DIRS[r] / sub / "step5b_l0_rows.jsonl") if x.get("status") != "LLM error"]
        old, kept = fv(old, "L0", ev), fv(rows[r], "L0", ev)
        ks = sorted(set(old) & set(kept))
        discarded[ev][f"rep{r}/{sub}"] = dict(n=len(ks), discarded=100 * float(np.mean([old[k] - O0[k] for k in ks])),
                                              kept_same_frames=100 * float(np.mean([kept[k] - O0[k] for k in ks])))
out["sensitivity"] = sens
out["discarded_partial_runs_L0-O0"] = discarded
out["rep3_L0_missing_frames"] = sorted((x["load"], x["frame"]) for x in rows_all[3] if x["method"] == "L0" and x.get("status") == "LLM error")
json.dump(out, open(HERE / "step6c_results.json", "w", encoding="utf-8"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float)[:6000])
