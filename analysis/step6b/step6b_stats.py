"""Step 6b statistics, figures, CSVs and paper_numbers_v4 / paper_tables_v4 (rules of step6b_plan.md)."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import t as tdist  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402

HERE = Path(__file__).resolve().parent
AN = HERE.parent
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)
METHODS = ["O0", "O1", "O2", "O3", "B1'", "B2'", "B2'-0.2", "B2 (naive)", "M5O3@1s"]


def jl(n):
    p = HERE / n
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def wp(d, alt="greater"):
    d = np.asarray(d, float)
    return 1.0 if np.allclose(d, 0, atol=1e-12) else float(wilcoxon(d, zero_method="wilcox", alternative=alt).pvalue)


def holm(items):
    run = 0.0
    for i, it in enumerate(sorted(items, key=lambda x: x["p"])):
        run = max(run, min(1.0, (len(items) - i) * it["p"]))
        it["p_holm"] = run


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


def ser(rows, m, ev="K20000"):
    return {(r["load"], r["frame"]): r[ev]["success_loaded"] for r in rows if r["method"] == m}


def paired(a, b, seed, alt="greater"):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    return dict(n=len(keys), mean=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)), lo1=float(np.percentile(bm, 5)), p=wp(d, alt))


def verdict(h):
    if h["p_holm"] < 0.05 and h["lo1"] > 0:
        return "confirmed"
    if h["mean"] <= 0 or (h["p_holm"] >= 0.05 and h["ci_hi"] < 0.2):
        return "rejected"
    return "inconclusive"


def summarise(rows):
    out = {}
    for m in METHODS:
        rs = [r for r in rows if r["method"] == m]
        if rs:
            t = np.array([r["time_s"] for r in rs])
            out[m] = dict(n=len(rs), **{f"{ev}_{k}": float(np.mean([r[ev][k] for r in rs])) * (100 if k == "success_loaded" else 1)
                                        for ev in ("K20000", "E_erg") for k in ("success_loaded", "J", "energy")},
                          time_median=float(np.median(t)), time_p95=float(np.percentile(t, 95)), share_le_1s=float((t <= 1 + 1e-9).mean()))
    return out


choice = json.load(open(HERE / "step6b_choice.json", encoding="utf-8"))
RA, RS = jl("step6b_test_authors.jsonl"), jl("step6b_test_sim.jsonl")
meanA, meanS = summarise(RA), summarise(RS)

H, desc = {}, {}
for ev, tag in (("K20000", ""), ("E_erg", "_E_erg")):
    s = {m: ser(RA, m, ev) for m in METHODS}
    mx_o = {k: max(s["O1"][k], s["O2"][k]) for k in s["O1"]}
    mx_all = {k: max(s["B1'"][k], s["B2'"][k], s["O1"][k], s["O2"][k]) for k in s["O1"]}
    fam = {"6bA": paired(s["O3"], s["B1'"], 1), "6bB": paired(s["O3"], s["B2'"], 2), "6bC": paired(s["O3"], mx_o, 3), "6bD": paired(s["M5O3@1s"], mx_all, 4)}
    holm(list(fam.values()))
    for h in fam.values():
        h["verdict"] = verdict(h)
    H["authors" + tag] = fam
    desc["authors" + tag] = {f"{m}-O0": paired(s[m], s["O0"], 10 + i, "two-sided") for i, m in enumerate(METHODS[1:])}

if RS:
    def sv(m, ev="K20000"):
        return np.array([np.mean([r[ev]["success_loaded"] for r in RS if r["method"] == m and r["seed"] == sd]) for sd in range(10)])

    def tt(d):
        d = d * 100
        se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
        return dict(mean=float(d.mean()), ci_lo=float(d.mean() - q * se), ci_hi=float(d.mean() + q * se), p=wp(d))
    sim = {"6bA": tt(sv("O3") - sv("B1'")), "6bB": tt(sv("O3") - sv("B2'")), "6bC": tt(sv("O3") - np.maximum(sv("O1"), sv("O2"))),
           "6bD": tt(sv("M5O3@1s") - np.maximum.reduce([sv("B1'"), sv("B2'"), sv("O1"), sv("O2")]))}
    holm(list(sim.values()))
    H["sim"] = sim
    desc["sim"] = {f"{m}-O0": tt(sv(m) - sv("O0")) for m in METHODS[1:]}

# B3'
R3 = jl("step6b_b3_rows.jsonl")
b3 = {}
for N in (6, 8):
    rs = [r for r in R3 if r["N"] == N and "exact" in r]
    if rs:
        b3[N] = dict(m=rs[0]["m"], instances=len([r for r in R3 if r["N"] == N]), solved=len(rs), optimal_share=float(np.mean([r["milp_status"] == 0 for r in rs])),
                     exact_failed=float(np.mean([r["exact"][0] for r in rs])), exact_J=float(np.mean([r["exact"][1] for r in rs])),
                     milp_check_max=float(max(abs((r["milp_objective"] - 1000 * r["exact"][0]) - r["exact"][1]) for r in rs)),
                     methods={m: dict(failed=float(np.mean([r[m][0] for r in rs])), gap_failed=float(np.mean([r[m][0] - r["exact"][0] for r in rs])),
                                      share_opt_failures=float(np.mean([r[m][0] <= r["exact"][0] for r in rs])),
                                      gap_J=float(np.mean([r[m][1] - r["exact"][1] for r in rs])))
                              for m in ("O0", "O3", "B1'", "B2'", "O1", "O2")})

# Part E
RE = jl("step6b_e_rows.jsonl")
partE = {}
for var in ("split", "cap"):
    rs = [r for r in RE if r["variant"] == var]
    if not rs:
        continue
    seeds = sorted({r["seed"] for r in rs})

    def sv(m):
        return np.array([np.mean([r["K20000"]["success_loaded"] for r in rs if r["method"] == m and r["seed"] == sd]) for sd in seeds])
    partE[var] = dict(seeds=len(seeds), means={m: float(sv(m).mean() * 100) for m in ("O0", "O3", "M5O3@1s", "B1'", "B2'")})
    for m in ("O3", "M5O3@1s", "B1'", "B2'"):
        d = (sv(m) - sv("O0")) * 100
        se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
        partE[var][f"{m}-O0"] = dict(mean=float(d.mean()), ci_lo=float(d.mean() - q * se), ci_hi=float(d.mean() + q * se))

# figure: main comparison on both datasets
fig, ax = plt.subplots(figsize=(5.2, 3))
ms = [m for m in METHODS if m in meanA]
x = np.arange(len(ms))
ax.bar(x - 0.2, [meanA[m]["K20000_success_loaded"] for m in ms], 0.4, color="0.35", edgecolor="k", label="authors' frames")
if meanS:
    ax.bar(x + 0.2, [meanS[m]["K20000_success_loaded"] for m in ms], 0.4, color="0.8", edgecolor="k", label="simulator")
ax.set_xticks(x)
ax.set_xticklabels(ms, rotation=30, ha="right", fontsize=7)
ax.set_ylim(50, 100)
ax.set_ylabel("success % (held-out)")
ax.legend(fontsize=7)
fig.tight_layout()
for e in ("png", "pdf"):
    fig.savefig(FIG / f"fig_baselines.{e}", dpi=200)
plt.close(fig)
if b3:
    fig, ax = plt.subplots(figsize=(4.6, 3))
    ms3 = ["O0", "O1", "O2", "B1'", "B2'", "O3"]
    for i, N in enumerate(sorted(b3)):
        ax.bar(np.arange(len(ms3)) + 0.38 * i, [b3[N]["methods"][m]["gap_failed"] for m in ms3], 0.38, color=["0.35", "0.75"][i], edgecolor="k", label=f"N = {N}")
    ax.set_xticks(np.arange(len(ms3)) + 0.19)
    ax.set_xticklabels(ms3)
    ax.set_ylabel("failures − exact optimum")
    ax.legend()
    fig.tight_layout()
    for e in ("png", "pdf"):
        fig.savefig(FIG / f"fig_gap_exact_hard.{e}", dpi=200)
    plt.close(fig)

for name, rows, keys in (("step6b_authors_per_frame.csv", RA, ["load", "frame"]), ("step6b_sim_per_slot.csv", RS, ["seed", "load", "slot"])):
    if rows:
        with open(HERE / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(keys + ["method", "time_s"] + [f"{ev}_{k}" for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "J", "energy", "failed")])
            for r in rows:
                w.writerow([r[k] for k in keys] + [r["method"], r["time_s"]] + [r[ev][k] for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "J", "energy", "failed")])

P = json.load(open(AN / "step6" / "paper_numbers_v3.json", encoding="utf-8"))
P = [x for x in P if x.get("step") != "step6b"]
for k, h in H["authors"].items():
    P.append(dict(id=f"s6b_{k}", step="step6b", method=k, reference="see step6b_plan", evaluator="K20000 (LS)", dataset="authors", scope="pooled", n=h["n"],
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h["p_holm"], verdict=h["verdict"], family="step6b"))
for k, h in desc["authors"].items():
    P.append(dict(id=f"s6b_{k}", step="step6b", method=k, reference="O0", evaluator="K20000 (LS)", dataset="authors", scope="pooled", n=h["n"],
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], family="step6b descriptive"))
for k, h in H.get("sim", {}).items():
    P.append(dict(id=f"s6b_sim_{k}", step="step6b", method=k, reference="", evaluator="K20000 (LS)", dataset="simulator, 10 seeds", scope="pooled", n=10,
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h["p_holm"], family="step6b sim"))
json.dump(P, open(HERE / "paper_numbers_v4.json", "w", encoding="utf-8"), indent=1, default=float)
base = (AN / "step6" / "paper_tables_v3.md").read_text(encoding="utf-8").rstrip()
tl = [base, "", "## Step 6b", "", "| id | Comparison | Data | n | Difference (pp) | 95% CI | Holm | Verdict |", "|---|---|---|---|---|---|---|---|"]
for x in P:
    if x["step"] == "step6b":
        ph = x.get("p_holm")
        tl.append(f"| {x['id']} | {x['method']} | {x['dataset']} | {x['n']} | {x['mean_diff_pp']:+.2f} | [{x['ci95'][0]:+.2f}, {x['ci95'][1]:+.2f}] | {'' if ph is None else f'{ph:.2g}'} | {x.get('verdict', '')} |")
(HERE / "paper_tables_v4.md").write_text("\n".join(tl) + "\n", encoding="utf-8")
res = dict(choice=choice, authors=meanA, sim=meanS, hypotheses=H, descriptive=desc, b3=b3, partE=partE)
json.dump(res, open(HERE / "step6b_results.json", "w", encoding="utf-8"), indent=1, default=float)
print(json.dumps(dict(H={k: {kk: (round(vv["mean"], 2), round(vv["ci_lo"], 2), round(vv["ci_hi"], 2), vv.get("verdict")) for kk, vv in v.items()} for k, v in H.items()},
                      A={m: (round(v["K20000_success_loaded"], 2), round(v["K20000_J"], 2), round(v["K20000_energy"]), round(v["time_median"], 3), round(v["time_p95"], 3)) for m, v in meanA.items()},
                      S={m: (round(v["K20000_success_loaded"], 2), round(v["K20000_J"], 2), round(v["K20000_energy"]), round(v["time_median"], 3), round(v["time_p95"], 3)) for m, v in meanS.items()},
                      descA={k: (round(v["mean"], 2), round(v["ci_lo"], 2), round(v["ci_hi"], 2)) for k, v in desc["authors"].items()},
                      descS={k: (round(v["mean"], 2), round(v["ci_lo"], 2), round(v["ci_hi"], 2)) for k, v in desc.get("sim", {}).items()},
                      b3=b3, E=partE), indent=0, default=float))
