"""Step 5 statistics, verdicts, figures, paper_numbers.json and paper_tables.md (rules of step5_plan.md)."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import t as tdist  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402

HERE = Path(__file__).resolve().parent
AN = HERE.parent
LOADS = [30, 35, 40, 45, 50]
ALPHA = 0.05
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)


def jl(p):
    p = Path(p)
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def wp(d, alt="greater"):
    d = np.asarray(d, float)
    return 1.0 if np.allclose(d, 0, atol=1e-12) else float(wilcoxon(d, zero_method="wilcox", alternative=alt).pvalue)


def holm(items, key="p"):
    run = 0.0
    for i, it in enumerate(sorted(items, key=lambda x: x[key])):
        run = max(run, min(1.0, (len(items) - i) * it[key]))
        it["p_holm"] = run


def boot(keys, d, seed):
    """Circular block bootstrap of the mean, block 5, resampled within load (keys = (load, frame))."""
    rng = np.random.default_rng(seed)
    tot, cnt = np.zeros(10000), 0
    for L in sorted({k[0] for k in keys}):
        arr = np.array([x for k, x in sorted(zip(keys, d)) if k[0] == L], float)
        nb = int(np.ceil(len(arr) / 5))
        st = rng.integers(0, len(arr), size=(10000, nb))
        for off in range(5):
            tot += arr[(st + off) % len(arr)].sum(1)
        cnt += nb * 5
    return tot / cnt


def paired(a, b, seed=0, scale=100.0, alt="greater", shift=0.0):
    """a, b: dict key->value. Returns mean diff, CIs and Wilcoxon p of (a-b)+shift."""
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * scale
    bm = boot(keys, d, seed)
    return dict(n=len(keys), mean_a=float(np.mean([a[k] for k in keys]) * scale), mean_b=float(np.mean([b[k] for k in keys]) * scale),
                mean=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)),
                lo1=float(np.percentile(bm, 5)), hi1=float(np.percentile(bm, 95)), p=wp(d + shift, alt))


def series(rows, method, ev="K20000", m="success_loaded", sub=None):
    out = {}
    for r in rows:
        if r["method"] == method:
            src = r[sub][ev] if sub else r[ev]
            out[(r["load"], r["frame"])] = src[m]
    return out


def v_sup(h, thr=0.0):
    if h["p_holm"] < ALPHA and h["lo1"] > thr:
        return "confirmed"
    if h["mean"] <= thr or (h["p_holm"] >= ALPHA and h["ci_hi"] < max(thr, 0.2)):
        return "rejected"
    return "inconclusive"


# Part A
RA = jl(HERE / "step5_a_rows.jsonl")
methods = sorted({r["method"] for r in RA})
timeA = {m: dict(median=float(np.median(t)), p95=float(np.percentile(t, 95)), max=float(np.max(t)))
         for m in methods for t in [[r["time_s"] for r in RA if r["method"] == m]]}
meanA = {m: {ev: {k: float(np.mean([r[ev][k] for r in RA if r["method"] == m])) for k in ("success_loaded", "success_50", "total_delay", "energy", "J", "violation")}
             for ev in ("K20000", "E_erg", "E_auth")} for m in methods}
anyA = {m: {T: {ev: float(np.mean([r["anytime"][T][ev]["success_loaded"] for r in RA if r["method"] == m])) * 100 for ev in ("K20000", "E_erg")}
            for T in ("0.1", "0.25", "0.5", "1.0", "2.0")} for m in ("O3_B200", "M5O3_B30")}
B_STAR = min((b for b in (25, 50, 100, 200) if timeA[f"O3_B{b}"]["p95"] <= 1.0), default=None)


def hypA(ev):
    o0, o200 = series(RA, "O0", ev), series(RA, "O3_B200", ev)
    H = {}
    if B_STAR:
        ob = series(RA, f"O3_B{B_STAR}", ev)
        k = sorted(o0)
        d = {x: (ob[x] - o0[x]) - 0.8 * (o200[x] - o0[x]) for x in k}
        h = paired(d, {x: 0.0 for x in k}, 51)
        gb, g2 = np.array([ob[x] - o0[x] for x in k]), np.array([o200[x] - o0[x] for x in k])
        rng = np.random.default_rng(52)
        idx = rng.integers(0, len(k), size=(10000, len(k)))
        ratios = gb[idx].mean(1) / g2[idx].mean(1)
        h.update(B_star=B_STAR, ratio=float(gb.mean() / g2.mean()), ratio_ci=[float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))])
        H["5A1"] = h
    m1 = {x: r["anytime"]["1.0"][ev]["success_loaded"] for r in RA if r["method"] == "M5O3_B30" for x in [(r["load"], r["frame"])]}
    o1 = {x: r["anytime"]["1.0"][ev]["success_loaded"] for r in RA if r["method"] == "O3_B200" for x in [(r["load"], r["frame"])]}
    H["5A2"] = paired(m1, o1, 53)
    H["5A3"] = paired(m1, o0, 54)
    holm(list(H.values()))
    if "5A1" in H:
        h = H["5A1"]
        h["verdict"] = "confirmed" if h["p_holm"] < ALPHA and h["lo1"] > 0 else "rejected" if h["hi1"] < 0 else "inconclusive"
    H["5A2"]["verdict"] = v_sup(H["5A2"])
    h = H["5A3"]
    h["verdict"] = "confirmed" if h["p_holm"] < ALPHA and h["ci_lo"] > 0 and h["mean"] >= 0.5 else "rejected" if h["ci_hi"] < 0.5 else "inconclusive"
    return H


HA, HA_erg = hypA("K20000"), hypA("E_erg")

# Part B
RB = jl(HERE / "step5_b_rows.jsonl")
meanB, HB = {}, {}
if RB:
    for m in sorted({r["method"] for r in RB}):
        rs = [r for r in RB if r["method"] == m]
        meanB[m] = {ev: {k: float(np.mean([r[ev][k] for r in rs])) for k in ("success_loaded", "energy", "total_delay", "J")} for ev in ("K20000", "E_erg")}
        meanB[m]["frac"] = np.mean([r["frac"] for r in rs], 0).tolist()
        meanB[m]["per_load"] = {str(L): float(np.mean([r["K20000"]["success_loaded"] for r in rs if r["load"] == L]) * 100) for L in LOADS}
    o0 = series(RB, "O0")
    h = paired(series(RB, "O3_eps0.0"), o0, 61)
    k = sorted(o0)
    g0 = np.array([series(RB, "O3_eps0.0")[x] - o0[x] for x in k])
    gi = np.array([series(RB, "O3_epsinf")[x] - o0[x] for x in k])
    gn = np.array([series(RB, "O3_noLocal")[x] - o0[x] for x in k])
    rng = np.random.default_rng(62)
    idx = rng.integers(0, len(k), size=(10000, len(k)))
    h.update(share_survives=float(g0.mean() / gi.mean()), share_ci=[float(np.percentile(g0[idx].mean(1) / gi[idx].mean(1), q)) for q in (2.5, 97.5)],
             share_noLocal=float(gn.mean() / gi.mean()), share_noLocal_ci=[float(np.percentile(gn[idx].mean(1) / gi[idx].mean(1), q)) for q in (2.5, 97.5)])
    holm([h])
    h["verdict"] = v_sup(h)
    HB["5B1"] = h

# Part C
RC = jl(HERE / "step5_c_rows.jsonl")
gapC = {}
if RC:
    def ms(key):
        v = np.array([r[key] for r in RC], float)
        return dict(mean=float(v.mean()), share_zero=float((v == 0).mean()), max=float(v.max()))
    for r in RC:
        r["gap_o3_best"] = r["o3_failed"] - r["best_p2_failed"]
        r["gap_o3_bound"] = r["o3_failed"] - r["bound_m0_alloc"]
        r["gap_best_bound"] = r["best_p2_failed"] - r["bound_m0_alloc"]
        r["gap_m5o3_joint"] = r["m5o3_failed"] - r["best_joint_failed"]
        r["gap_m5o3_bound"] = r["m5o3_failed"] - r["bound_m5o3_alloc"]
        r["gap_o0_bound"] = r["o0_failed"] - r["bound_m0_alloc"]
    gapC = {k: ms(k) for k in ("gap_o3_best", "gap_o3_bound", "gap_best_bound", "gap_m5o3_joint", "gap_m5o3_bound", "gap_o0_bound",
                               "o0_failed", "o3_failed", "best_p2_failed", "bound_m0_alloc", "m5o3_failed", "best_joint_failed")}
    gapC["frames"] = len(RC)

# Part E (seed level)
RE = jl(HERE / "step5_e_rows.jsonl")
HE = {}
if RE:
    def seedv(m, ev="K20000", L=None):
        return np.array([np.mean([r[ev]["success_loaded"] for r in RE if r["method"] == m and r["seed"] == s and (L is None or r["load"] == L)]) for s in range(10)])

    def st_test(a, b):
        d = (a - b) * 100
        se, q = d.std(ddof=1) / np.sqrt(10), tdist.ppf(0.975, 9)
        return dict(mean=float(d.mean()), ci_lo=float(d.mean() - q * se), ci_hi=float(d.mean() + q * se), p=wp(d))
    names = [m for m in sorted({r["method"] for r in RE}) if m != "O0"]
    for m in names:
        h = st_test(seedv(m), seedv("O0"))
        h["per_load"] = {str(L): st_test(seedv(m, L=L), seedv("O0", L=L)) for L in LOADS}
        h["sign_authors"] = None
        HE[m] = h
    holm(list(HE.values()))
    ref = {f"O3_B{B_STAR}": paired(series(RA, f"O3_B{B_STAR}"), series(RA, "O0"))["mean"] if B_STAR else None,
           "M5O3_B30@1s": HA["5A3"]["mean"], "O3_eps0": HB["5B1"]["mean"] if HB else None}
    for m, h in HE.items():
        h["sign_authors"] = ref.get(m)
        h["verdict"] = "replicated" if h["ci_lo"] > 0 and (ref.get(m) or 0) > 0 else "not replicated"
    timeE = {m: dict(median=float(np.median([r["time_s"] for r in RE if r["method"] == m])), p95=float(np.percentile([r["time_s"] for r in RE if r["method"] == m], 95)))
             for m in {r["method"] for r in RE}}
    meanE = {m: {k: float(np.mean([r["K20000"][k] for r in RE if r["method"] == m])) for k in ("success_loaded", "total_delay", "J", "energy")} for m in {r["method"] for r in RE}}
else:
    timeE = meanE = {}

# reproduction checks
REF = jl(HERE / "step5_ref_rows.jsonl")
s4 = jl(AN / "step4" / "step4_a_rows.jsonl")
repro = {}
for m4, m5, src in (("O0", "O0", RA), ("O3", "O3_B200", RA), ("M5O3_B30", "M5O3_B30", RA), ("M5_B30", "M5_B30", None)):
    a = np.mean([r["E_erg"]["success_loaded"] for r in s4 if r["method"] == m4]) * 100
    b = np.mean([r["E_erg"]["success_loaded"] for r in src if r["method"] == m5]) * 100 if src else \
        (np.mean([r["success_loaded"] for r in REF if r["method"] == m5]) * 100 if REF else float("nan"))
    repro[m5] = dict(step4=float(a), step5=float(b), diff=float(b - a), ok=bool(abs(b - a) <= 0.1))

# omega3 = 20
w20 = {m: dict(J5=meanA[m]["K20000"]["J"], J20=meanA[m]["K20000"]["J"] + 15 * meanA[m]["K20000"]["violation"]) for m in methods}
for key in ("J5", "J20"):
    for rank, m in enumerate(sorted(methods, key=lambda x: w20[x][key]), 1):
        w20[m][f"rank_{key}"] = rank

# figures
plt.rcParams.update({"font.size": 9})
mk = dict(O3_B200=("o", "-", "0.0"), M5O3_B30=("s", "--", "0.45"))
Ts = [0.1, 0.25, 0.5, 1.0, 2.0]
fig, ax = plt.subplots(figsize=(4.2, 3))
for m, (marker, ls, col) in mk.items():
    ax.plot(Ts, [anyA[m][str(T) if T != 1.0 and T != 2.0 else str(T)]["K20000"] for T in Ts], marker=marker, ls=ls, color=col, label=m)
ax.axhline(meanA["O0"]["K20000"]["success_loaded"] * 100, color="0.6", ls=":", label="O0 (M0)")
ax.set_xscale("log"); ax.set_xlabel("deadline T (s)"); ax.set_ylabel("success % (held-out K=20000)"); ax.legend(); fig.tight_layout()
for e in ("png", "pdf"):
    fig.savefig(FIG / f"fig1_anytime.{e}", dpi=200)
plt.close(fig)

fig, ax = plt.subplots(figsize=(4.2, 3))
for name, xs, ys, mkr in (("O3", [25, 50, 100, 200], [meanA[f"O3_B{b}"]["K20000"]["success_loaded"] * 100 for b in (25, 50, 100, 200)], "o"),
                          ("M5O3e off200", [5, 10, 30], [meanA[f"M5O3e_B{b}_off200"]["K20000"]["success_loaded"] * 100 for b in (5, 10, 30)], "s"),
                          ("M5O3e off50", [5, 10, 30], [meanA[f"M5O3e_B{b}_off50"]["K20000"]["success_loaded"] * 100 for b in (5, 10, 30)], "^")):
    ax.plot(xs, ys, marker=mkr, color="0.2" if name == "O3" else "0.5", ls="-" if name == "O3" else "--", label=name)
ax.set_xscale("log"); ax.set_xlabel("budget (O3: B_off, M5O3e: B)"); ax.set_ylabel("success % (held-out)"); ax.legend(); fig.tight_layout()
for e in ("png", "pdf"):
    fig.savefig(FIG / f"fig2_budget.{e}", dpi=200)
plt.close(fig)

if meanB:
    fig, ax = plt.subplots(figsize=(4.2, 3))
    for m in meanB:
        x, y = meanB[m]["K20000"]["energy"], meanB[m]["K20000"]["success_loaded"] * 100
        ax.scatter(x, y, color="0.2", marker="o" if m.startswith("O3") else "s" if m.startswith("M5") else "x")
        ax.annotate(m, (x, y), fontsize=6, xytext=(3, 2), textcoords="offset points")
    ax.set_xlabel("total energy (held-out)"); ax.set_ylabel("success % (held-out)"); fig.tight_layout()
    for e in ("png", "pdf"):
        fig.savefig(FIG / f"fig3_energy.{e}", dpi=200)
    plt.close(fig)

fig, ax = plt.subplots(figsize=(4.2, 3))
terms = ("local", "tx", "queue")
for i, m in enumerate(("O0", "O3_B200", "M5O3_B30")):
    cnt = {t: np.mean([r["diag"]["terms"][t] for r in RA if r["method"] == m]) for t in terms}
    bottom = 0
    for t, hatch, col in zip(terms, ("", "//", ".."), ("0.85", "0.6", "0.3")):
        ax.bar(i, cnt[t], bottom=bottom, color=col, hatch=hatch, edgecolor="k", label=t if i == 0 else None)
        bottom += cnt[t]
ax.set_xticks(range(3)); ax.set_xticklabels(["O0", "O3", "M5O3_B30"]); ax.set_ylabel("failed vehicles per frame (E_erg)"); ax.legend(); fig.tight_layout()
for e in ("png", "pdf"):
    fig.savefig(FIG / f"fig4_terms.{e}", dpi=200)
plt.close(fig)

if RC:
    fig, ax = plt.subplots(figsize=(4.2, 3))
    labels = ["O3−best P2", "O3−bound", "best P2−bound", "M5O3−best joint", "M5O3−bound"]
    vals = [gapC[k]["mean"] for k in ("gap_o3_best", "gap_o3_bound", "gap_best_bound", "gap_m5o3_joint", "gap_m5o3_bound")]
    ax.bar(range(5), vals, color="0.5", edgecolor="k")
    ax.set_xticks(range(5)); ax.set_xticklabels(labels, rotation=25, ha="right", fontsize=7); ax.set_ylabel("failures per frame (E_erg)"); fig.tight_layout()
    for e in ("png", "pdf"):
        fig.savefig(FIG / f"fig5_gaps.{e}", dpi=200)
    plt.close(fig)

# paper numbers (recomputed from saved per-frame data)
P = []


def add(id_, step, method, ref, ev, dataset, h, prev=None, family=None):
    P.append(dict(id=id_, step=step, method=method, reference=ref, evaluator=ev, dataset=dataset, scope="pooled", n=h["n"],
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], family=family or step,
                  previous=prev, changed=(prev is not None and abs(h["mean"] - prev) > 0.1)))


s2r = jl(AN / "step2" / "step2_rows.jsonl")
S2 = lambda m, b=None, ch="fresh": {(r["load"], r["frame"]): r["success_loaded"] for r in s2r if r["method"] == m and r["budget"] == b and r["channel"] == ch and r["seed"] in (None, 0)}  # noqa: E731
p2 = json.load(open(AN / "step2" / "step2_results.json", encoding="utf-8"))
prev2 = {(c["method"], c["reference"]): c["mean_diff"] * 100 for c in p2["comparisons"] if c["scope"] == "all" and c["metric"] == "success_loaded"}
for m, b in (("M1", None), ("M5", 100), ("M3", 100)):
    add(f"s2_{m}{b or ''}", "step2", f"{m}" + (f"_B{b}" if b else ""), "M0", "E_auth (fresh)", "authors", paired(S2(m, b), S2("M0"), alt="two-sided"),
        prev2.get((f"{m}" + (f"_B{b}" if b else ""), "M0")))
add("s2_M5B100_stale", "step2", "M5_B100 stale", "M0", "E_auth (stale fading)", "authors", paired(S2("M5", 100, "stale"), S2("M0", None, "stale"), alt="two-sided"),
    prev2.get(("M5_B100_stale", "M0")))
s3 = jl(AN / "step3" / "step3_rows.jsonl")
S3 = lambda m, b, dec, ev: {(r["load"], r["frame"]): r["success_loaded"] for r in s3 if r["part"] == "A" and r["method"] == m and r["budget"] == b and r["decision"] == dec and r["evaluator"] == ev and r["seed"] in (None,)}  # noqa: E731
p3 = json.load(open(AN / "step3" / "step3_results.json", encoding="utf-8"))["hypotheses"]
add("s3_A1", "step3", "M5_B30", "M0", "E_erg (LS)", "authors", paired(S3("M5", 30, "LS", "E_erg"), S3("M0", None, "LS", "E_erg")), p3["A"]["A1"]["mean_diff_pp"])
add("s3_A1_K20000", "step3", "M5_B30", "M0", "K20000 (LS)", "authors", paired(S3("M5", 30, "LS", "E_erg_K20000"), S3("M0", None, "LS", "E_erg_K20000")))
add("s3_A2", "step3", "M1", "M0", "E_erg (LS)", "authors", paired(S3("M1", None, "LS", "E_erg"), S3("M0", None, "LS", "E_erg"), alt="two-sided"), p3["A"]["A2"]["mean_diff_pp"])
add("s3_fresh_M5", "step3", "M5_B30 fresh", "M0", "E_auth (fresh)", "authors", paired(S3("M5", 30, "fresh", "E_auth"), S3("M0", None, "fresh", "E_auth")))
add("s3_fresh_M5_on_erg", "step3", "M5_B30 fresh", "M0", "E_erg", "authors", paired(S3("M5", 30, "fresh", "E_erg"), S3("M0", None, "fresh", "E_erg"), alt="two-sided"))
s4r = jl(AN / "step4" / "step4_a_rows.jsonl")
S4 = lambda m, ev="K20000": {(r["load"], r["frame"]): r[ev]["success_loaded"] for r in s4r if r["method"] == m}  # noqa: E731
p4 = json.load(open(AN / "step4" / "step4_results.json", encoding="utf-8"))
for id_, a, b in (("s4_A1", "O3", "O0"), ("s4_A2", "O3", "M5_B30"), ("s4_A3k2", "O3+removal-only|k2", "O3"), ("s4_A3k4", "O3+removal-only|k4", "O3"),
                  ("s4_A4", "M5O3_B30", "O3"), ("s4_M0removal_k4", "M0+removal-only|k4", "O0"), ("s4_M5O3_vs_O0", "M5O3_B30", "O0")):
    prev = next((v["mean_diff"] for k, v in p4["A"]["hypotheses"].items() if v["a"] == a and v["b"] == b), None)
    add(id_ + "_E_erg", "step4", a, b, "E_erg (LS)", "authors", paired(S4(a, "E_erg"), S4(b, "E_erg"), alt="two-sided"), prev)
    add(id_ + "_K20000", "step4", a, b, "K20000 (LS)", "authors", paired(S4(a), S4(b), alt="two-sided"))
for k, v in p4["B"]["criteria"].items():
    if "mean" in v:
        P.append(dict(id=f"s4_{k}", step="step4", method=k, reference="see step4_summary", evaluator="E_erg (LS)", dataset="simulator, 10 seeds",
                      scope="pooled", n=10, mean_diff_pp=v["mean"], ci95=[v["ci_lo"], v["ci_hi"]], p=v.get("p"), p_holm=v.get("p_holm"),
                      family="step4 B", previous=v["mean"], changed=False, note="seed-level t CI, recomputed from step4_b_rows by step4_stats"))
for k, h in list(HA.items()):
    P.append(dict(id=f"s5_{k}", step="step5", method=k, reference="see plan", evaluator="K20000 (LS)", dataset="authors", scope="pooled", n=h["n"],
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h["p_holm"], family="step5 A", verdict=h["verdict"], previous=None, changed=False))
for k, h in HB.items():
    P.append(dict(id=f"s5_{k}", step="step5", method="O3_eps0", reference="O0", evaluator="K20000 (LS)", dataset="authors", scope="pooled", n=h["n"],
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h["p_holm"], family="step5 B", verdict=h["verdict"], previous=None, changed=False))
for k, h in HE.items():
    P.append(dict(id=f"s5_E_{k}", step="step5", method=k, reference="O0", evaluator="K20000 (LS)", dataset="simulator, 10 seeds", scope="pooled", n=10,
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h["p_holm"], family="step5 E", verdict=h["verdict"], previous=None, changed=False))
fams = defaultdict(list)
for x in P:
    if "p_holm" not in x and x["p"] is not None:
        fams[x["family"]].append(x)
for items in fams.values():
    holm(items)
json.dump(P, open(HERE / "paper_numbers.json", "w", encoding="utf-8"), indent=1, default=float)

lines = ["# Paper tables (recomputed from the stored per-frame data)", "",
         "| id | Method | Reference | Evaluator | Data | n | Difference (pp) | 95% CI | p (Holm) | Previous | Change > 0.1 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for x in P:
    prev = "" if x["previous"] is None else f"{x['previous']:+.2f}"
    ph = x.get("p_holm")
    lines.append(f"| {x['id']} | {x['method']} | {x['reference']} | {x['evaluator']} | {x['dataset']} | {x['n']} | {x['mean_diff_pp']:+.2f} | "
                 f"[{x['ci95'][0]:+.2f}, {x['ci95'][1]:+.2f}] | {'' if ph is None else f'{ph:.2g}'} | {prev} | {'**yes**' if x['changed'] else ''} |")
lines += ["", "## ω3 = 20 sensitivity (independent evaluator, step 5 Part A; success does not change)", "",
          "| Method | J (ω3=5) | Rank | J (ω3=20) | Rank |", "|---|---|---|---|---|"]
for m in sorted(methods, key=lambda x: w20[x]["rank_J5"]):
    lines.append(f"| {m} | {w20[m]['J5']:.2f} | {w20[m]['rank_J5']} | {w20[m]['J20']:.2f} | {w20[m]['rank_J20']} |")
open(HERE / "paper_tables.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")

with open(HERE / "step5_a_per_frame.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["load", "frame", "method", "time_s"] + [f"{ev}_{k}" for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "total_delay", "energy", "J", "failed")])
    for r in RA:
        w.writerow([r["load"], r["frame"], r["method"], r["time_s"]] + [r[ev][k] for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "total_delay", "energy", "J", "failed")])

res = dict(B_star=B_STAR, time=timeA, means=meanA, anytime=anyA, hyp_A=HA, hyp_A_E_erg=HA_erg, part_b=dict(means=meanB, hyp=HB), part_c=gapC,
           part_e=dict(hyp=HE, time=timeE, means=meanE), repro=repro, omega3_20=w20, env=json.load(open(HERE / "step5_env.json")),
           part_d="Part D skipped: no key", n_paper_numbers=len(P), n_changed=sum(x["changed"] for x in P))
json.dump(res, open(HERE / "step5_results.json", "w", encoding="utf-8"), indent=1, default=float)
print(json.dumps(dict(B_star=B_STAR, A={k: (round(v["mean"], 2), v["verdict"]) for k, v in HA.items()}, A_erg={k: v["verdict"] for k, v in HA_erg.items()},
                      ratio=HA.get("5A1", {}).get("ratio"), B={k: (round(v["mean"], 2), v["verdict"], round(v["share_survives"], 2), round(v["share_noLocal"], 2)) for k, v in HB.items()},
                      C=gapC, E={k: (round(v["mean"], 2), round(v["ci_lo"], 2), v["verdict"]) for k, v in HE.items()}, repro=repro,
                      changed=[x["id"] for x in P if x["changed"]]), indent=0, default=float))
