"""Additional paired comparisons reported in the paper that the step scripts do not write.

From stored rows only (no new runs):
  1. E_auth (stored fading realization, reference evaluation path): success of every step-6b method on the 100
     published frames, and the difference to O0 with a 95% CI.
  2. M5O3@1s - B2'(0.2) and M5O3@1s - B2'(0.1): published frames (K20000 and E_erg, block bootstrap) and
     simulator (K20000, unit = seed, t interval).
  3. L1 - C1 per LLM run and pooled over the three runs, with 95% and 90% intervals (the upper end of the 90%
     interval is the one-sided 95% bound), and the registered H-5D1 form (d + 0.2, one-sided Wilcoxon).
  4. L1 - M3 (run 1 and pooled) and C1 - M3.

Bootstrap: circular moving blocks of 5 frames within each load, 10000 resamples, identical to step6b_stats.boot and
step5b_stats.boot. Seeds: L1 - C1 uses 3 and the H-5D1 form 1, L1 - M3 and C1 - M3 use 4 (as in step5b_stats.py);
M5O3@1s - B2'(0.2) uses 20 and M5O3@1s - B2'(0.1) 21; the E_auth differences use 30 + index in E_AUTH_ORDER.
Run from any folder; paths are relative to analysis/. Writes additional_checks.json next to this file.
"""
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import t as tdist
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
A = HERE.parent
LLM_RUNS = {1: A / "step5b", 2: A / "step6c" / "rep2", 3: A / "step6c" / "rep3"}
METHODS = ["O0", "O1", "O2", "O3", "B1'", "B2'", "B2'-0.2", "B2 (naive)", "M5O3@1s"]
E_AUTH_ORDER = ["O3", "M5O3@1s", "B2'-0.2", "B2'", "O1", "O2", "B1'", "B2 (naive)"]


def jl(p):
    return [json.loads(x) for x in open(p, encoding="utf-8")]


def boot(keys, d, seed):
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


def per_frame(rows, method, ev, metric="success_loaded"):
    """Value per (load, frame); arms with several rows per frame (C1: five seeds) are averaged."""
    out = {}
    for r in rows:
        if r["method"] == method:
            out.setdefault((r["load"], r["frame"]), []).append(r[ev][metric])
    return {k: float(np.mean(v)) for k, v in out.items()}


def paired(a, b, seed, shift=0.0, alt="two-sided"):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    dd = d + shift
    p = 1.0 if np.allclose(dd, 0) else float(wilcoxon(dd, zero_method="wilcox", alternative=alt).pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])],
                ci90=[float(x) for x in np.percentile(bm, [5, 95])], wilcoxon=alt, shift=shift, p=p, seed=seed)


def t_interval(d):
    se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
    return dict(n_seeds=len(d), mean=float(d.mean()), ci95=[float(d.mean() - q * se), float(d.mean() + q * se)],
                seeds_ahead=int((d > 0).sum()))


def main():
    RA, RS = jl(A / "step6b" / "step6b_test_authors.jsonl"), jl(A / "step6b" / "step6b_test_sim.jsonl")
    out = dict(run=time.strftime("%Y-%m-%d %H:%M"), unit="percentage points of success over loaded vehicles")

    # 1. E_auth
    ea = {m: per_frame(RA, m, "E_auth") for m in METHODS}
    out["E_auth"] = dict(
        success={m: dict(loaded=100 * float(np.mean(list(ea[m].values()))),
                         all_vehicles=100 * float(np.mean(list(per_frame(RA, m, "E_auth", "success_50").values()))),
                         K20000=100 * float(np.mean(list(per_frame(RA, m, "K20000").values()))))
                 for m in METHODS},
        minus_O0={m: paired(ea[m], ea["O0"], 30 + i) for i, m in enumerate(E_AUTH_ORDER)})

    # 2. M5O3@1s against B2'
    pub = {}
    for ev in ("K20000", "E_erg"):
        for other, seed in (("B2'-0.2", 20), ("B2'", 21)):
            pub[f"M5O3@1s-{other}_{ev}"] = paired(per_frame(RA, "M5O3@1s", ev), per_frame(RA, other, ev), seed)
    seeds = sorted({r["seed"] for r in RS})

    def sv(m):
        return np.array([np.mean([r["K20000"]["success_loaded"] for r in RS if r["method"] == m and r["seed"] == s]) for s in seeds]) * 100
    sim = {f"M5O3@1s-{other}_K20000": t_interval(sv("M5O3@1s") - sv(other)) for other in ("B2'-0.2", "B2'")}
    out["M5O3@1s_vs_B2p"] = dict(published_frames=pub, simulator=sim)

    # 3-4. LLM proposer comparisons
    rows = {r: jl(d / "step5b_rows.jsonl") for r, d in LLM_RUNS.items()}
    llm = {}
    for ev in ("K20000", "E_erg"):
        C1, M3 = per_frame(rows[1], "C1", ev), per_frame(rows[1], "M3", ev)
        L1 = {r: per_frame(rows[r], "L1", ev) for r in rows}
        keys = set.union(*[set(x) for x in L1.values()])
        pooled = {k: float(np.mean([x[k] for x in L1.values() if k in x])) for k in keys}
        e = {f"L1-C1_run{r}": paired(L1[r], C1, 3) for r in rows}
        e["L1-C1_pooled"] = paired(pooled, C1, 3)
        e["H-5D1_run1"] = paired(L1[1], C1, 1, shift=0.2, alt="greater")
        e["L1-M3_run1"] = paired(L1[1], M3, 4)
        e["L1-M3_pooled"] = paired(pooled, M3, 4)
        e["C1-M3"] = paired(C1, M3, 4)
        llm[ev] = e
    out["LLM_proposer"] = dict(C1_seeds=sorted({r["seed"] for r in rows[1] if r["method"] == "C1"}), **llm)

    json.dump(out, open(HERE / "additional_checks.json", "w", encoding="utf-8"), indent=1)

    f = lambda h: "%+.2f [%+.2f, %+.2f]" % (h["mean"], *h["ci95"])
    for m in E_AUTH_ORDER[:4]:
        print(f"E_auth {m} - O0: {f(out['E_auth']['minus_O0'][m])}")
    print("M5O3@1s - B2'(0.2), published K20000:", f(pub["M5O3@1s-B2'-0.2_K20000"]))
    print("M5O3@1s - B2'(0.2), simulator K20000:", f(sim["M5O3@1s-B2'-0.2_K20000"]))
    for k in ("L1-C1_run1", "L1-C1_pooled"):
        h = llm["K20000"][k]
        print(f"{k} K20000: {f(h)}, 90% [{h['ci90'][0]:+.2f}, {h['ci90'][1]:+.2f}]")


if __name__ == "__main__":
    main()
