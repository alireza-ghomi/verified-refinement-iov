"""Aggregate results (seed-level means, 95% t-intervals across seeds) and draw figures."""
import os, sys, json
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

ROOT = os.path.join(os.path.dirname(__file__), "..")
FIG = os.path.join(ROOT, "figures")
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150,
                     "axes.spines.top": False, "axes.spines.right": False})
COL = {"LoadProp": "#9e9e9e", "DDPG": "#4c72b0", "DDPG+H-unverified": "#dd8452",
       "DDPG+H-batch": "#937860", "DDPG+H-greedy": "#c44e52", "LoadProp+H-greedy": "#55a868",
       "unverified": "#dd8452", "batch": "#937860", "greedy": "#c44e52"}
LABEL = {"LoadProp": "LoadProp (no learning)", "DDPG": "DDPG only",
         "DDPG+H-unverified": "DDPG + proposer, unverified (paper)",
         "DDPG+H-batch": "DDPG + proposer, verified batch",
         "DDPG+H-greedy": "DDPG + proposer, verified greedy (ours)",
         "LoadProp+H-greedy": "LoadProp + proposer, verified greedy",
         "unverified": "unverified (paper)", "batch": "verified batch", "greedy": "verified greedy (ours)"}
MODE_T = {"orthogonal": "Orthogonal RBs (paper's model)", "reuse": "G2A RB reuse (interference)"}


def ci(x):
    x = np.asarray(x, float)
    if len(x) < 2:
        return float(x.mean()), 0.0
    return float(x.mean()), float(stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)))


def seed_means(rows, key_fields, method, metric):
    """{key: [mean over slots for each seed]}"""
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        k = tuple(r[f] for f in key_fields)
        acc[k][r["seed"]].append(r["res"][method][metric])
    return {k: [np.mean(v) for v in d.values()] for k, d in acc.items()}


def main_figs(rows, summary):
    methods = ["LoadProp", "DDPG", "DDPG+H-unverified", "DDPG+H-batch", "DDPG+H-greedy", "LoadProp+H-greedy"]
    loads = sorted({r["load"] for r in rows})
    for metric, ylab, fname in (("succ", "Task success rate", "fig_success.png"),
                                ("J", "Objective J (36a), lower is better", "fig_objective.png"),
                                ("delay", "Mean task completion time [s]", "fig_delay.png")):
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
        for ax, mode in zip(axes, ["orthogonal", "reuse"]):
            sub = [r for r in rows if r["mode"] == mode]
            for m in methods:
                sm = seed_means(sub, ["load"], m, metric)
                mu = [ci(sm[(L,)])[0] for L in loads]
                h = [ci(sm[(L,)])[1] for L in loads]
                ax.errorbar(loads, mu, yerr=h, marker="o", ms=4, capsize=3, color=COL[m], label=LABEL[m],
                            lw=2.2 if m == "DDPG+H-greedy" else 1.3)
            ax.set_title(MODE_T[mode]); ax.set_xlabel("Total load per slot [Mb]")
        axes[0].set_ylabel(ylab)
        axes[1].legend(fontsize=7.5, loc="best")
        fig.tight_layout(); fig.savefig(os.path.join(FIG, fname)); plt.close(fig)
    # summary table: all loads
    for mode in ["orthogonal", "reuse"]:
        sub = [r for r in rows if r["mode"] == mode]
        for L in loads:
            for m in methods:
                s = [r for r in sub if r["load"] == L]
                d = {}
                for metric in ("J", "succ", "delay", "E"):
                    d[metric] = ci(seed_means(s, ["load"], m, metric)[(L,)])
                if "n_eval" in s[0]["res"][m]:
                    d["n_eval"] = float(np.mean([r["res"][m]["n_eval"] for r in s]))
                    d["n_calls"] = float(np.mean([r["res"][m]["n_calls"] for r in s]))
                    d["t_ms"] = float(np.mean([r["res"][m]["t"] for r in s]) * 1e3)
                    d["worse_than_base"] = int(sum(r["res"][m]["J"] > r["res"][m]["J0"] + 1e-9 for r in s))
                d["n_slots"] = len(s)
                summary.setdefault("main", {}).setdefault(mode, {}).setdefault(str(L), {})[m] = d


def noise_figs(rows, summary):
    eps_l = sorted({r["eps"] for r in rows})
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, mode in zip(axes, ["orthogonal", "reuse"]):
        sub = [r for r in rows if r["mode"] == mode]
        base = seed_means(sub, ["eps"], "DDPG", "J")
        for sch in ("unverified", "batch", "greedy"):
            sm = seed_means(sub, ["eps"], sch, "J")
            rel = {e: [100 * (a - b) / b for a, b in zip(sm[(e,)], base[(e,)])] for e in eps_l}
            mu = [ci(rel[e])[0] for e in eps_l]; h = [ci(rel[e])[1] for e in eps_l]
            ax.errorbar(eps_l, mu, yerr=h, marker="o", ms=4, capsize=3, color=COL[sch], label=LABEL[sch])
            for e in eps_l:
                s = [r for r in sub if r["eps"] == e]
                summary.setdefault("noise", {}).setdefault(mode, {}).setdefault(str(e), {})[sch] = dict(
                    rel_J_pct=ci(rel[e]),
                    succ=ci(seed_means(s, ["eps"], sch, "succ")[(e,)]),
                    succ_ddpg=ci(seed_means(s, ["eps"], "DDPG", "succ")[(e,)]),
                    frac_worse=float(np.mean([r["res"][sch]["J"] > r["res"]["DDPG"]["J"] + 1e-9 for r in s])),
                    n_eval=float(np.mean([r["res"][sch]["n_eval"] for r in s])))
        ax.axhline(0, color="k", lw=0.8)
        ax.set_title(MODE_T[mode] + ", load 45 Mb")
        ax.set_xlabel("Proposer error rate $\\varepsilon$ (fraction of random actions)")
    axes[0].set_ylabel("Change of J vs. DDPG only [%]")
    axes[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_noise.png")); plt.close(fig)


def budget_figs(rows, summary):
    B = sorted({r["budget"] for r in rows})
    fig, ax = plt.subplots(figsize=(5, 3.6))
    for mode, mk in (("orthogonal", "o"), ("reuse", "s")):
        sub = [r for r in rows if r["mode"] == mode]
        base = seed_means(sub, ["budget"], "DDPG", "J")
        sm = seed_means(sub, ["budget"], "greedy", "J")
        rel = {b: [100 * (a - c) / c for a, c in zip(sm[(b,)], base[(b,)])] for b in B}
        mu = [ci(rel[b])[0] for b in B]; h = [ci(rel[b])[1] for b in B]
        ax.errorbar(B, mu, yerr=h, marker=mk, capsize=3, label=MODE_T[mode])
        for b in B:
            s = [r for r in sub if r["budget"] == b]
            summary.setdefault("budget", {}).setdefault(mode, {})[str(b)] = dict(
                rel_J_pct=ci(rel[b]), used=float(np.mean([r["res"]["greedy"]["n_eval"] for r in s])),
                t_ms=float(np.mean([r["res"]["greedy"]["t"] for r in s]) * 1e3))
    ax.set_xscale("log", base=2); ax.set_xlabel("Evaluation budget per slot")
    ax.set_ylabel("Change of J vs. DDPG only [%]"); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_budget.png")); plt.close(fig)


def train_fig():
    fig, ax = plt.subplots(figsize=(5, 3.4))
    for mode in ("orthogonal", "reuse"):
        p = os.path.join(ROOT, "models", f"train_log_{mode}.json")
        if os.path.exists(p):
            log = json.load(open(p))
            ax.plot([l["step"] for l in log], [l["J_val"] for l in log], label=f"DDPG ({mode})")
            ax.axhline(log[0]["J_equal"], ls="--", lw=0.8, color=ax.lines[-1].get_color())
    ax.set_xlabel("Training step"); ax.set_ylabel("Validation J"); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_training.png")); plt.close(fig)


if __name__ == "__main__":
    summary = {}
    for name, fn in (("main", main_figs), ("noise", noise_figs), ("budget", budget_figs)):
        p = os.path.join(ROOT, "results", f"{name}.json")
        if os.path.exists(p):
            fn(json.load(open(p)), summary)
    train_fig()
    json.dump(summary, open(os.path.join(ROOT, "results", "summary.json"), "w"), indent=1)
    print("figures written to", FIG)
