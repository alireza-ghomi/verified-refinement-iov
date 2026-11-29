"""Step 7 statistics and figure data (plan: step7_plan.md, sections 3-6, 8).

Reads only the stored rows. Writes step7_results.json, step7_figdata.json and step7_per_slot.csv. Writes no paper text.
"""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import t as tdist
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
EV = "K20000"
MARGIN = 0.2
METHODS = ["O0", "O3-from-O0", "R-off", "SA"]
BLOCK = 5


def jl(p):
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def per_unit(rows, method, key, field="success_loaded", ev=EV):
    """Mean over the repeats of each unit (frame for the published data, seed for the simulator)."""
    acc = {}
    for r in rows:
        if r["method"] == method:
            acc.setdefault(key(r), []).append(r[ev][field])
    return {k: float(np.mean(v)) for k, v in acc.items()}


def boot_frames(keys, d, seed, block=BLOCK):
    """Circular moving-block bootstrap within each load level, as in every earlier step."""
    rng = np.random.default_rng(seed)
    tot, cnt = np.zeros(10000), 0
    for L in sorted({k[0] for k in keys}):
        arr = np.array([x for k, x in sorted(zip(keys, d)) if k[0] == L])
        nb = int(np.ceil(len(arr) / block))
        st = rng.integers(0, len(arr), size=(10000, nb))
        for off in range(block):
            tot += arr[(st + off) % len(arr)].sum(1)
        cnt += nb * block
    return tot / cnt


def paired_frames(a, b, seed, shift=0.0, alt="greater", block=BLOCK):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot_frames(keys, d, seed, block)
    dd = d + shift
    p = 1.0 if np.allclose(dd, 0) else float(wilcoxon(dd, zero_method="wilcox", alternative=alt).pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)),
                ci_hi=float(np.percentile(bm, 97.5)), p=p)


def paired_seeds(a, b, shift=0.0, alt="greater"):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    m, se = float(d.mean()), float(d.std(ddof=1) / np.sqrt(len(d)))
    h = float(tdist.ppf(0.975, len(d) - 1)) * se
    dd = d + shift
    p = 1.0 if np.allclose(dd, 0) else float(wilcoxon(dd, zero_method="wilcox", alternative=alt).pvalue)
    return dict(n=len(d), mean=m, ci_lo=m - h, ci_hi=m + h, p=p)


def holm(items):
    run = 0.0
    for i, it in enumerate(sorted(items, key=lambda x: x["p"])):
        run = max(run, min(1.0, (len(items) - i) * it["p"]))
        it["p_holm"] = run


def verdict(h, kind):
    """Decision rule of the plan: superiority needs mean >= 0.2 and a CI above 0; non-inferiority a CI above -0.2."""
    if kind == "sup":
        if h["p_holm"] < 0.05 and h["ci_lo"] > 0 and h["mean"] >= MARGIN:
            return "confirmed"
        return "rejected" if h["ci_hi"] < MARGIN else "inconclusive"
    if h["p_holm"] < 0.05 and h["ci_lo"] > -MARGIN:
        return "confirmed"
    return "rejected" if h["ci_hi"] < -MARGIN else "inconclusive"


def family(rows, key, paired, tag):
    U = {m: per_unit(rows, m, key) for m in METHODS}
    H = {
        "7A": dict(paired(U["R-off"], U["O0"]), label="R-off > O0", kind="sup"),
        "7B": dict(paired(U["SA"], U["O0"]), label="SA > O0", kind="sup"),
        "7C": dict(paired(U["O3-from-O0"], U["R-off"], shift=MARGIN), label="O3-from-O0 >= R-off - 0.2", kind="ni"),
        "7D": dict(paired(U["O3-from-O0"], U["SA"], shift=MARGIN), label="O3-from-O0 >= SA - 0.2", kind="ni"),
        "7E": dict(paired(U["SA"], U["R-off"], shift=MARGIN), label="SA >= R-off - 0.2", kind="ni"),
    }
    holm(list(H.values()))
    for h in H.values():
        h["verdict"] = verdict(h, h.pop("kind"))
    # descriptive differences, two-sided, no Holm
    for a, b in (("O3-from-O0", "O0"), ("SA", "R-off"), ("O3-from-O0", "R-off"), ("O3-from-O0", "SA")):
        H[f"{a}-{b}"] = dict(paired(U[a], U[b], alt="two-sided"), label=f"{a} - {b}", verdict="descriptive")
    H["_means"] = {m: 100 * float(np.mean(list(U[m].values()))) for m in METHODS}
    H["_tag"] = tag
    return H


def main():
    A = jl(HERE / "step7_test_authors.jsonl")
    S = jl(HERE / "step7_test_sim.jsonl")
    out = {"evaluator": EV, "margin_pp": MARGIN, "repeats": 5,
           "choice": json.load(open(HERE / "step7_choice.json", encoding="utf-8"))}
    kf = lambda r: (r["load"], r["frame"])
    ks = lambda r: r["seed"]
    if A:
        out["F7_authors"] = family(A, kf, lambda a, b, **kw: paired_frames(a, b, 7, **kw), "published frames")
    if S:
        out["S7_sim"] = family(S, ks, paired_seeds, "simulator, 10 seeds")

    def table(rows, key, name):
        g = {}
        for r in rows:
            g.setdefault((r["method"], r.get("load")), []).append(r)
        t = {}
        for m in METHODS:
            sel = [r for r in rows if r["method"] == m]
            if not sel:
                continue
            tm = [r["time_s"] for r in sel]
            t[m] = dict(success=100 * float(np.mean([r[EV]["success_loaded"] for r in sel])),
                        J=float(np.mean([r[EV]["J"] for r in sel])),
                        energy=float(np.mean([r[EV]["energy"] for r in sel])),
                        evals=float(np.mean([r["evals"] for r in sel])),
                        t_median=float(np.median(tm)), t_p95=float(np.percentile(tm, 95)),
                        share_le_1s=float(np.mean(np.array(tm) <= 1.0)),
                        by_load={str(L): 100 * float(np.mean([r[EV]["success_loaded"] for r in g[(m, L)]]))
                                 for L in sorted({r.get("load") for r in sel})})
        out[name] = t
        return t

    if A:
        table(A, kf, "table_authors")
    if S:
        table(S, ks, "table_sim")

    # block-size sensitivity of the bootstrap, on the stored rows only (plan section 8)
    if A:
        U = {m: per_unit(A, m, kf) for m in METHODS}
        out["block_sensitivity"] = {
            str(b): {k: {q: round(v, 4) for q, v in paired_frames(U[a], U[c], 7, block=b).items()}
                     for k, (a, c) in (("R-off-O0", ("R-off", "O0")), ("SA-O0", ("SA", "O0")),
                                       ("O3-R-off", ("O3-from-O0", "R-off")))}
            for b in (3, 5, 10)}

    # figure data: success by load, delay CDF, per-slot gain histogram, decision times
    fig = {}
    for name, rows, key in (("authors", A, kf), ("sim", S, ks)):
        if not rows:
            continue
        d = {}
        for m in METHODS:
            sel = [r for r in rows if r["method"] == m]
            delays = [x for r in sel for x in r["delays_loaded"]]
            d[m] = dict(by_load=out[f"table_{name}"][m]["by_load"],
                        delay_cdf_x=[round(float(np.percentile(delays, q)), 4) for q in range(0, 101)],
                        times=dict(median=out[f"table_{name}"][m]["t_median"], p95=out[f"table_{name}"][m]["t_p95"]))
        U0 = per_unit(rows, "O0", key)
        for m in ("O3-from-O0", "R-off", "SA"):
            U = per_unit(rows, m, key)
            g = sorted(100 * (U[k] - U0[k]) for k in U0)
            d[m]["gain_over_O0_per_unit"] = [round(x, 4) for x in g]
        fig[name] = d
    json.dump(fig, open(HERE / "step7_figdata.json", "w", encoding="utf-8"), indent=1, default=float)
    json.dump(out, open(HERE / "step7_results.json", "w", encoding="utf-8"), indent=1, default=float)

    with open(HERE / "step7_per_slot.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        cols = ["dataset", "seed", "load", "frame", "slot", "method", "repeat", "time_s", "evals"]
        w.writerow(cols + [f"{e}_{k}" for e in ("K20000", "E_erg") for k in ("success_loaded", "failed", "J", "energy")])
        for name, rows in (("authors", A), ("sim", S)):
            for r in rows:
                w.writerow([name] + [r.get(c) for c in cols[1:]]
                           + [r[e][k] for e in ("K20000", "E_erg") for k in ("success_loaded", "failed", "J", "energy")])

    for tag in ("F7_authors", "S7_sim"):
        if tag not in out:
            continue
        print("##", tag, out[tag]["_tag"])
        print("  means", {k: round(v, 2) for k, v in out[tag]["_means"].items()})
        for k, h in out[tag].items():
            if k.startswith("_"):
                continue
            print(f"  {k:16} {h['label']:28} {h['mean']:+.2f} [{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}] "
                  f"p={h.get('p_holm', h['p']):.3g} {h['verdict']}")
    for name in ("table_authors", "table_sim"):
        if name in out:
            print("##", name)
            for m, v in out[name].items():
                print(f"  {m:12} S {v['success']:.2f}  J {v['J']:.2f}  evals {v['evals']:.0f}  "
                      f"t {v['t_median']:.3f}/{v['t_p95']:.3f}s  <=1s {v['share_le_1s']:.2f}")


if __name__ == "__main__":
    main()
