"""Step 6 statistics, figures, walkthrough, paper_numbers_v3 / paper_tables_v3 (rules of step6_plan.md)."""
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
METHODS = ["O0", "O3", "O3+", "B1", "B2", "M5O3@1s", "M5O3+@1s"]


def jl(name):
    p = HERE / name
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


def series(rows, m, ev="K20000"):
    return {(r["load"], r["frame"]): r[ev]["success_loaded"] for r in rows if r["method"] == m}


def paired(a, b, seed, alt="greater"):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    return dict(n=len(keys), mean=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)),
                lo1=float(np.percentile(bm, 5)), p=wp(d, alt))


def verdict(h):
    if h["p_holm"] < 0.05 and h["lo1"] > 0:
        return "confirmed"
    if h["mean"] <= 0 or (h["p_holm"] >= 0.05 and h["ci_hi"] < 0.2):
        return "rejected"
    return "inconclusive"


def summarise(rows, group=()):
    out = {}
    for m in METHODS:
        rs = [r for r in rows if r["method"] == m and all(r.get(k) == v for k, v in group)]
        if not rs:
            continue
        t = np.array([r["time_s"] for r in rs])
        out[m] = dict(n=len(rs), **{f"{ev}_{k}": float(np.mean([r[ev][k] for r in rs])) * (100 if k == "success_loaded" else 1)
                                    for ev in ("K20000", "E_erg") for k in ("success_loaded", "J", "energy", "total_delay")},
                      time_median=float(np.median(t)), time_p95=float(np.percentile(t, 95)), share_le_1s=float((t <= 1.0 + 1e-9).mean()))
    return out


# audit and choice
audit = json.load(open(HERE / "step6_audit.json", encoding="utf-8"))
lp_effect = json.load(open(HERE / "step6_audit_lp_effect.json", encoding="utf-8"))
choice = json.load(open(HERE / "step6_choice.json", encoding="utf-8"))

# authors' frames
RA = jl("step6_test_authors.jsonl")
meanA = summarise(RA)
HA = {}
if RA:
    b1, b2 = series(RA, "B1"), series(RA, "B2")
    bmax = {k: max(b1[k], b2[k]) for k in b1}
    HA["6A1"] = paired(series(RA, "O3"), b1, 1)
    HA["6A2"] = paired(series(RA, "O3"), b2, 2)
    HA["6A3"] = paired(series(RA, "M5O3@1s"), bmax, 3)
    holm(list(HA.values()))
    for h in HA.values():
        h["verdict"] = verdict(h)
    HB = dict(B1=paired(series(RA, "O3+"), series(RA, "O3"), 4))
    holm(list(HB.values()))
    HB["B1"]["verdict"] = verdict(HB["B1"])
    desc = {f"{a}-{b}": paired(series(RA, a), series(RA, b), 10 + i, "two-sided") for i, (a, b) in enumerate(
        [(m, "O0") for m in METHODS[1:]] + [("M5O3+@1s", "M5O3@1s"), ("B1", "O3+"), ("B2", "O3+")])}
    desc_erg = {f"{a}-{b}": paired(series(RA, a, "E_erg"), series(RA, b, "E_erg"), 40 + i, "two-sided") for i, (a, b) in enumerate(
        [("O3", "B1"), ("O3", "B2"), ("O3+", "O3"), ("M5O3@1s", "O0")])}
else:
    HB, desc, desc_erg = {}, {}, {}

# gap closure on step 5's Part-C subset (E_erg failures)
c5 = jl("../step5/step5_c_rows.jsonl")
closure = {}
if RA and c5:
    fa = {(r["load"], r["frame"], r["method"]): r["E_erg"]["failed"] for r in RA}
    o3 = np.array([fa[(r["load"], r["frame"], "O3")] for r in c5])
    o3p = np.array([fa[(r["load"], r["frame"], "O3+")] for r in c5])
    best = np.array([r["best_p2_failed"] for r in c5])
    bound = np.array([r["bound_m0_alloc"] for r in c5])
    closure = dict(frames=len(c5), O3_failed=float(o3.mean()), O3plus_failed=float(o3p.mean()), best_known=float(best.mean()), bound=float(bound.mean()),
                   gap_O3_best=float((o3 - best).mean()), gap_O3plus_best=float((o3p - best).mean()),
                   closure_of_remaining_gap=float((o3 - o3p).sum() / (o3 - best).sum()) if (o3 - best).sum() > 0 else None,
                   step5_O3_failed=float(np.mean([r["o3_failed"] for r in c5])), O3plus_beats_best=int((o3p < best).sum()))

# simulator test seeds (unit = seed)
RS = jl("step6_test_sim.jsonl")
meanS = summarise(RS)
HS = {}
if RS:
    def sv(m, L=None):
        return np.array([np.mean([r["K20000"]["success_loaded"] for r in RS if r["method"] == m and r["seed"] == s and (L is None or r["load"] == L)])
                         for s in range(10)])

    def tt(a, b):
        d = (a - b) * 100
        se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
        return dict(mean=float(d.mean()), ci_lo=float(d.mean() - q * se), ci_hi=float(d.mean() + q * se), p=wp(d))
    bm = np.maximum(sv("B1"), sv("B2"))
    for name, (a, b) in dict(A1=("O3", "B1"), A2=("O3", "B2"), B1=("O3+", "O3"), O3_O0=("O3", "O0"), O3p_O0=("O3+", "O0"),
                             B1_O0=("B1", "O0"), B2_O0=("B2", "O0"), M5_O0=("M5O3@1s", "O0"), M5p_M5=("M5O3+@1s", "M5O3@1s")).items():
        HS[name] = tt(sv(a), sv(b))
    HS["A3"] = tt(sv("M5O3@1s"), bm)
    holm([HS["A1"], HS["A2"], HS["A3"]])
    for k in ("A1", "A2", "A3", "B1"):
        HS[k]["replicated"] = HS[k]["ci_lo"] > 0

# B3
R3 = jl("step6_b3_rows.jsonl")
b3 = {}
for N in (6, 8):
    rs = [r for r in R3 if r["N"] == N and "exact" in r]
    if not rs:
        continue
    e = {N: None}
    b3[N] = dict(instances=len([r for r in R3 if r["N"] == N]), solved=len(rs), optimal=int(sum(r["milp_status"] == 0 for r in rs)),
                 exact_failed=float(np.mean([r["exact"][0] for r in rs])), exact_J=float(np.mean([r["exact"][1] for r in rs])),
                 milp_vs_rescored_J_max=float(max(abs((r["milp_objective"] - 1000 * r["exact"][0]) - r["exact"][1]) for r in rs)),
                 methods={m: dict(failed=float(np.mean([r[m][0] for r in rs])), J=float(np.mean([r[m][1] for r in rs])),
                                  gap_failed=float(np.mean([r[m][0] - r["exact"][0] for r in rs])), gap_J=float(np.mean([r[m][1] - r["exact"][1] for r in rs])),
                                  share_at_least_as_good=float(np.mean([(r[m][0], r[m][1]) <= (r["exact"][0], r["exact"][1] + 1e-9) for r in rs])))
                          for m in ("O0", "O3", "O3+", "B1", "B2")})

# Part C
RC = jl("step6_c_rows.jsonl")
scal = {}
for r in RC:
    scal.setdefault(f"N{r['N']}_U{r['U']}_{r['start']}", None)
for key in list(scal):
    N, U, start = key.split("_")
    scal[key] = summarise(RC, (("N", int(N[1:])), ("U", int(U[1:])), ("start", start)))
if RC:
    for metric, fname, ylabel in (("K20000_success_loaded", "fig_success_vs_N", "success % (held-out)"), ("time_p95", "fig_time_vs_N", "decision time p95 (s)")):
        Us = sorted({r["U"] for r in RC})
        fig, axes = plt.subplots(1, len(Us), figsize=(3.2 * len(Us), 3), sharey=True)
        axes = np.atleast_1d(axes)
        styles = dict(zip(METHODS, [("o", "-", "0.0"), ("s", "-", "0.3"), ("^", "--", "0.3"), ("v", ":", "0.5"), ("x", ":", "0.6"), ("D", "-.", "0.15"), ("*", "-.", "0.45")]))
        for ax, U in zip(axes, Us):
            for m in METHODS:
                xs = sorted({r["N"] for r in RC if r["U"] == U and r["start"] == "heuristic" and r["method"] == m})
                ys = [scal[f"N{x}_U{U}_heuristic"][m][metric] for x in xs if m in scal[f"N{x}_U{U}_heuristic"]]
                if xs:
                    mk, ls, col = styles[m]
                    ax.plot(xs, ys, marker=mk, ls=ls, color=col, label=m)
            ax.set_title(f"U = {U}")
            ax.set_xlabel("vehicles N")
            if metric == "time_p95":
                ax.axhline(1.0, color="0.7", lw=0.8)
        axes[0].set_ylabel(ylabel)
        axes[-1].legend(fontsize=6)
        fig.tight_layout()
        for e in ("png", "pdf"):
            fig.savefig(FIG / f"{fname}.{e}", dpi=200)
        plt.close(fig)
if b3:
    fig, ax = plt.subplots(figsize=(4.2, 3))
    ms = ["O0", "O3", "O3+", "B1", "B2"]
    for i, N in enumerate(sorted(b3)):
        ax.bar(np.arange(len(ms)) + 0.38 * i, [b3[N]["methods"][m]["gap_J"] for m in ms], 0.38, color=["0.35", "0.75"][i], edgecolor="k", label=f"N = {N}")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(np.arange(len(ms)) + 0.19)
    ax.set_xticklabels(ms)
    ax.set_ylabel("J − J(exact grid optimum)")
    ax.legend()
    fig.tight_layout()
    for e in ("png", "pdf"):
        fig.savefig(FIG / f"fig_gap_exact.{e}", dpi=200)
    plt.close(fig)
if closure:
    fig, ax = plt.subplots(figsize=(4.2, 3))
    vals = [closure["O3_failed"], closure["O3plus_failed"], closure["best_known"], closure["bound"]]
    ax.bar(range(4), vals, color=["0.3", "0.5", "0.7", "0.9"], edgecolor="k")
    ax.set_xticks(range(4))
    ax.set_xticklabels(["O3", "O3+", "best known", "queue-free bound"], fontsize=8)
    ax.set_ylabel("failures per frame (E_erg, 50 frames)")
    fig.tight_layout()
    for e in ("png", "pdf"):
        fig.savefig(FIG / f"fig_o3plus_closure.{e}", dpi=200)
    plt.close(fig)

# per-frame CSVs
for name, rows, keys in (("step6_authors_per_frame.csv", RA, ["load", "frame"]), ("step6_sim_per_slot.csv", RS, ["seed", "load", "slot"]),
                         ("step6_scal_per_slot.csv", RC, ["N", "U", "start", "seed", "slot"])):
    if rows:
        with open(HERE / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(keys + ["method", "time_s"] + [f"{ev}_{k}" for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "J", "energy", "failed")])
            for r in rows:
                w.writerow([r[k] for k in keys] + [r["method"], r["time_s"]] + [r[ev][k] for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "J", "energy", "failed")])

# walkthrough
wt = json.load(open(HERE / "audit_walkthrough_rows.json", encoding="utf-8"))
lab = {"local": "local computation dominates", "queue": "queue dominates", "transmission": "transmission dominates"}
lines = ["# Step-by-step evaluator for three vehicles", "",
         f"Frame {audit['walkthrough']['frame']} of the authors' data, with the M0 allocation, the fading of the same frame (E_auth) and the offloading fractions from the authors' LP. "
         "All numbers were computed by `audit_manual.py`, a separate implementation with plain loops. They agree with our evaluator to 1e-15.", "",
         "**Rules:**",
         "- Rate of each link: `n·180kHz·log2(1+S/N)/2`.",
         "  - S is the sum of the received power over the link's RBs, with full power on each RB.",
         "  - N is the noise over all those RBs.",
         "  - The division by 2 is because of the two slots.",
         "- Transmission time = load ÷ rate.",
         "- **Arrival** at the server = end of transmission.",
         "- **Start** = max(arrival, end of the previous job in the FIFO queue).",
         "- **Wait** = start − arrival.",
         "- **Computation** = load × 1000 cycles ÷ frequency. The local frequency is 0.5 GHz, the UAV 5 GHz and the BS 9 GHz.",
         "- **Delay** = maximum of the three branches. The **deadline** is 1 s.", ""]
for k in ("local", "queue", "transmission"):
    x = wt.get(k)
    if not x:
        continue
    lines += [f"## Vehicle {x['veh']} — {lab[k]}", "",
              f"- **Load:** {x['load_mb']} Mbit. Local share {x['g_local']:.3f}, BS share {x['g_bs']:.3f}, UAV share {x['g_uav']:.3f} (UAV number {x['uav']}).",
              f"- **Local:** {x['load_mb'] * x['g_local']:.3f} Mbit × 1000 ÷ 0.5 GHz = **{x['local']:.4f} s**.",
              f"- **BS:**",
              f"  - {x['rbs_v2i']} RB, rate {x['rate_v2i_mbps']:.4f} Mb/s.",
              f"  - Transmission {x['tx_bs']:.4f} s. Arrival {x['arrival_bs']:.4f}, start {x['start_bs']:.4f}, wait {x['wait_bs']:.4f}.",
              f"  - Computation {x['comp_bs']:.4f} s. Total **{x['total_bs']:.4f} s**.",
              f"- **UAV:**",
              f"  - {x['rbs_v2u']} RB, rate {x['rate_v2u_mbps']:.4f} Mb/s.",
              f"  - Transmission {x['tx_uav']:.4f}, wait {x['wait_uav']:.4f}, computation {x['comp_uav']:.4f}. Total **{x['total_uav']:.4f} s**.",
              f"- **Delay** = maximum = **{x['delay']:.4f} s**. Deadline 1 s: {'met' if x['deadline_met'] else '**not met**'}.", ""]
lines.append("The same numbers are in `audit_walkthrough.csv`.")
(HERE / "audit_walkthrough.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

# paper numbers v3
P = json.load(open(AN / "step5b" / "paper_numbers_v2.json", encoding="utf-8"))
P = [x for x in P if x.get("step") != "step6"]
for fam, H in (("step6 A", HA), ("step6 B", HB)):
    for k, h in H.items():
        P.append(dict(id=f"s6_{k}", step="step6", method=k, reference="see step6_plan", evaluator="K20000 (LS)", dataset="authors", scope="pooled",
                      n=h["n"], mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h["p_holm"], verdict=h["verdict"], family=fam))
for k, h in desc.items():
    P.append(dict(id=f"s6_{k}", step="step6", method=k, reference="", evaluator="K20000 (LS)", dataset="authors", scope="pooled", n=h["n"],
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], family="step6 descriptive"))
for k, h in HS.items():
    P.append(dict(id=f"s6_sim_{k}", step="step6", method=k, reference="", evaluator="K20000 (LS)", dataset="simulator, 10 seeds", scope="pooled", n=10,
                  mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h.get("p_holm"), family="step6 sim"))
json.dump(P, open(HERE / "paper_numbers_v3.json", "w", encoding="utf-8"), indent=1, default=float)
base = (AN / "step5b" / "paper_tables_v2.md").read_text(encoding="utf-8").rstrip()
tl = [base, "", "## Step 6", "", "| id | Comparison | Data | n | Difference (pp) | 95% CI | Holm | Verdict |", "|---|---|---|---|---|---|---|---|"]
for x in P:
    if x["step"] == "step6":
        ph = x.get("p_holm")
        tl.append(f"| {x['id']} | {x['method']} | {x['dataset']} | {x['n']} | {x['mean_diff_pp']:+.2f} | [{x['ci95'][0]:+.2f}, {x['ci95'][1]:+.2f}] | "
                  f"{'' if ph is None else f'{ph:.2g}'} | {x.get('verdict', '')} |")
(HERE / "paper_tables_v3.md").write_text("\n".join(tl) + "\n", encoding="utf-8")

E = json.load(open(HERE / "step6_e.json")) if (HERE / "step6_e.json").exists() else None
res = dict(audit=audit, lp_effect=lp_effect, choice=choice, authors=dict(means=meanA, famA=HA, famB=HB, desc=desc, desc_E_erg=desc_erg, closure=closure),
           sim=dict(means=meanS, tests=HS), b3=b3, scalability=scal, part_e=E)
json.dump(res, open(HERE / "step6_results.json", "w", encoding="utf-8"), indent=1, default=float)
print(json.dumps(dict(choice={k: choice[k] for k in ("variant", "V")}, A={k: (round(v["mean"], 2), v["verdict"]) for k, v in HA.items()},
                      B={k: (round(v["mean"], 2), v["verdict"]) for k, v in HB.items()}, closure=closure, b3=b3,
                      sim={k: (round(v["mean"], 2), round(v["ci_lo"], 2), round(v["ci_hi"], 2)) for k, v in HS.items()},
                      meansA={m: (round(v["K20000_success_loaded"], 2), round(v["time_median"], 3), round(v["time_p95"], 3)) for m, v in meanA.items()}), indent=0, default=float))
