"""Step 2 statistics: step2_rows.jsonl -> step2_per_frame.csv, step2_results.json.

Paired difference of each method against M0 and against M1, per load and over all 100 frames:
moving-block bootstrap CI (blocks of 5 consecutive frames), Wilcoxon signed-rank, Holm.
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOADS = [30, 35, 40, 45, 50]
N_BOOT = 10000
BLOCK = 5
BUDGETS_ = [10, 30, 100]
METRICS = ["success_loaded", "success_50", "total_delay", "energy", "J"]
# Which direction is an improvement, for the win/tie/loss counts.
HIGHER_BETTER = {"success_loaded": True, "success_50": True, "total_delay": False, "energy": False, "J": False}

rows = [json.loads(line) for line in open(HERE / "step2_rows.jsonl", encoding="utf-8")]
rows.sort(key=lambda r: (r["load"], r["frame"], r["method"], r["budget"] or 0, r["channel"], r["seed"] if r["seed"] is not None else -1))

fields = []
for r in rows:
    for k in r:
        if k not in fields:
            fields.append(k)
with open(HERE / "step2_per_frame.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)


def tag(r):
    b = f"_B{r['budget']}" if r["budget"] is not None else ""
    return f"{r['method']}{b}" + ("_stale" if r["channel"] == "stale" else "")


# C1 has several seeds per frame: its frame value is the mean over seeds, so frames stay the unit of analysis.
by = defaultdict(lambda: defaultdict(list))
for r in rows:
    by[tag(r)][(r["load"], r["frame"])].append(r)
NUM = METRICS + ["failed", "time_s", "n_eval", "n_applied", "n_rb", "n_power", "m4_accepted", "bn_local", "bn_v2i", "bn_v2u",
                 "mean_ri", "mean_ru", "share_local", "share_v2i", "share_v2u", "frozen_success_loaded", "frozen_success_50",
                 "frozen_total_delay", "frozen_energy", "frozen_J", "frozen_failed", "dec_failed", "dec_J", "n_lp", "best_iter"]
frame_val = {}
for name, d in by.items():
    frame_val[name] = {}
    for key, rs in d.items():
        frame_val[name][key] = {m: float(np.mean([x[m] for x in rs])) for m in NUM if rs[0].get(m) is not None}


def keys_for(a, b, scope):
    common = sorted(set(frame_val[a]) & set(frame_val[b]))
    return [k for k in common if scope == "all" or k[0] == scope]


def boot_starts(rng, n_frames):
    """Circular moving blocks, so edge frames are not under-weighted and the resampling is centred on the sample mean."""
    n_blocks = int(np.ceil(n_frames / BLOCK))
    return rng.integers(0, n_frames, size=(N_BOOT, n_blocks))


def block_ci(keys, diff, rng):
    """Resamples within each load: loads are separate simulator runs with no shared channel (step2_audit.json)."""
    by_load = defaultdict(dict)
    for k, v in zip(keys, diff):
        by_load[k[0]][k[1]] = v
    totals, counts = np.zeros(N_BOOT), np.zeros(N_BOOT)
    for vals in by_load.values():
        frames = sorted(vals)
        arr = np.array([vals[i] for i in frames])
        starts = boot_starts(rng, len(arr))
        for offset in range(BLOCK):
            totals += arr[(starts + offset) % len(arr)].sum(axis=1)
        counts += starts.shape[1] * BLOCK
    means = totals / counts
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def wilcoxon_p(diff):
    d = np.asarray(diff)
    if np.allclose(d, 0, atol=1e-12):
        return 1.0
    return float(wilcoxon(d, zero_method="wilcox", alternative="two-sided", method="auto").pvalue)


def holm(items):
    """items: list of dicts with 'p'. Writes 'p_holm' in family order."""
    ordered = sorted(items, key=lambda x: x["p"])
    m = len(ordered)
    running = 0.0
    for i, it in enumerate(ordered):
        running = max(running, min(1.0, (m - i) * it["p"]))
        it["p_holm"] = running


methods = sorted(frame_val)
comparisons = []
for ref in ("M0", "M1"):
    for name in methods:
        if name in (ref, "M0_stale"):
            continue
        for scope in LOADS + ["all"]:
            keys = keys_for(name, ref, scope)
            if not keys:
                continue
            for metric in METRICS:
                x = np.array([frame_val[name][k][metric] for k in keys])
                y = np.array([frame_val[ref][k][metric] for k in keys])
                d = x - y
                rng = np.random.default_rng([LOADS.index(scope) if scope != "all" else 9, METRICS.index(metric), ord(ref[1]), sum(map(ord, name))])
                lo, hi = block_ci(keys, d, rng)
                sign = 1 if HIGHER_BETTER[metric] else -1
                comparisons.append(dict(
                    method=name, reference=ref, scope=scope, metric=metric, n=len(keys), mean=float(x.mean()), ref_mean=float(y.mean()),
                    mean_diff=float(d.mean()), ci_lo=lo, ci_hi=hi, p=wilcoxon_p(d),
                    better=int((sign * d > 1e-9).sum()), same=int((np.abs(d) <= 1e-9).sum()), worse=int((sign * d < -1e-9).sum()),
                ))

# Holm families. Narrow: one metric, one reference, one scope. Wide: every test of the run.
families = defaultdict(list)
for c in comparisons:
    families[(c["metric"], c["reference"], str(c["scope"]))].append(c)
for fam in families.values():
    holm(fam)
wide = [dict(ref=c, p=c["p"]) for c in comparisons]
holm(wide)
for w_ in wide:
    w_["ref"]["p_holm_all_tests"] = w_["p_holm"]

# Questions the M0/M1 tables cannot answer: is the proposer or the verifier doing the work, does the LLM start help,
# what does the verifier add, what does staleness cost. A separate Holm family per metric.
PAIRS = [(f"M3_B{b}", f"C1_B{b}") for b in BUDGETS_] + [(f"M3_B{b}", f"C2_B{b}") for b in BUDGETS_] + \
        [(f"M3_B{b}", f"C2top_B{b}") for b in BUDGETS_] + [(f"M6_B{b}", f"M5_B{b}") for b in BUDGETS_] + \
        [(f"M5_B{b}", f"C1_B{b}") for b in BUDGETS_] + [("M5_B10", "C1_B100"), ("M5_B30", "C1_B100"), ("M5_B100", "C1_B100")] + \
        [(f"M3_B{b}_stale", f"M3_B{b}") for b in BUDGETS_] + [(f"M5_B{b}_stale", f"M5_B{b}") for b in BUDGETS_] + \
        [("M4_stale", "M4"), ("M5_B100_stale", "M2"), ("M5_B100", "M2")]
extra = []
for a, b in PAIRS:
    keys = keys_for(a, b, "all")
    for metric in METRICS:
        x = np.array([frame_val[a][k][metric] for k in keys])
        y = np.array([frame_val[b][k][metric] for k in keys])
        d = x - y
        lo, hi = block_ci(keys, d, np.random.default_rng([METRICS.index(metric), sum(map(ord, a)), sum(map(ord, b))]))
        sign = 1 if HIGHER_BETTER[metric] else -1
        extra.append(dict(a=a, b=b, metric=metric, n=len(keys), mean_a=float(x.mean()), mean_b=float(y.mean()), mean_diff=float(d.mean()),
                          ci_lo=lo, ci_hi=hi, p=wilcoxon_p(d), better=int((sign * d > 1e-9).sum()),
                          same=int((np.abs(d) <= 1e-9).sum()), worse=int((sign * d < -1e-9).sum())))
for metric in METRICS:
    holm([e for e in extra if e["metric"] == metric])

means = {}
for name in methods:
    means[name] = {}
    for scope in LOADS + ["all"]:
        keys = [k for k in frame_val[name] if scope == "all" or k[0] == scope]
        if keys:
            means[name][str(scope)] = {
                m: float(np.mean([frame_val[name][k][m] for k in keys])) for m in NUM if m in frame_val[name][keys[0]]
            }
            ts = [frame_val[name][k]["time_s"] for k in keys]
            means[name][str(scope)].update(n=len(keys), time_median_s=float(np.median(ts)), time_p95_s=float(np.percentile(ts, 95)))

# Same-frames view for the channel table: fresh on frames 1-19 only.
frames_1_19 = {}
for name in methods:
    if name.endswith("_stale"):
        continue
    keys = [k for k in frame_val[name] if k[1] >= 1]
    frames_1_19[name] = {m: float(np.mean([frame_val[name][k][m] for k in keys])) for m in METRICS + ["failed"]}

# Guarantee audit. The asserts are in step2_run.py; this recounts them independently from the stored rows.
guarantee = {}
start_of = {"M3": "M0", "M4": "M0", "C1": "M0"}
r_index = {(r["load"], r["frame"], r["method"], r["budget"], r["channel"], r["seed"]): r for r in rows}


def rule_worse(a, b):
    return a["failed"] > b["failed"] or (a["failed"] == b["failed"] and a["J"] > b["J"] + 1e-7)


for name in ("M3", "M4", "C1"):
    rs = [r for r in rows if r["method"] == name and r["channel"] == "fresh"]
    bad = sum(rule_worse(r, r_index[(r["load"], r["frame"], "M0", None, "fresh", None)]) for r in rs)
    guarantee[name] = dict(checked=len(rs), worse_than_start=bad)
guarantee["M5_vs_M0_rule"] = dict(checked=sum(r["method"] == "M5" and r["channel"] == "fresh" for r in rows),
                                  worse_than_M0=sum(bool(r.get("worse_than_M0_by_rule")) for r in rows if r["method"] == "M5" and r["channel"] == "fresh"))
guarantee["M6_vs_M1_rule"] = dict(checked=sum(r["method"] == "M6" for r in rows),
                                  worse_than_M1=sum(bool(r.get("worse_than_M1_by_rule")) for r in rows if r["method"] == "M6"))
guarantee["M2_vs_M0_rule"] = dict(checked=sum(r["method"] == "M2" for r in rows),
                                  worse_than_M0=sum(bool(r.get("worse_than_M0_by_rule")) for r in rows if r["method"] == "M2"))
stale_truth = {}
for r in rows:
    if r["channel"] == "stale" and r["method"] != "M0":
        s = stale_truth.setdefault(tag(r), dict(frames=0, worse_than_M0_on_true_channel=0, dec_failed=0.0, true_failed=0.0))
        s["frames"] += 1
        s["worse_than_M0_on_true_channel"] += bool(r.get("true_worse_than_M0_by_rule"))
        s["dec_failed"] += r["dec_failed"]
        s["true_failed"] += r["failed"]
guarantee["stale_true_channel"] = stale_truth
guarantee["run_time_asserts_per_frame"] = sorted({r["guarantee_checks"] for r in rows})

# Reproduction against step 1: same frames, same numbers?
s1 = {(int(r["load"]), int(r["frame"])): r for r in csv.DictReader(open(ROOT / "step1_per_frame.csv", encoding="utf-8"))}
repro = dict(frames=len(s1), M0_failed_mismatch=0, M1_failed_mismatch=0, M0_J_max_err=0.0, M1_J_max_err=0.0)
for key, r in s1.items():
    m0 = r_index[(key[0], key[1], "M0", None, "fresh", None)]
    m1 = r_index[(key[0], key[1], "M1", None, "fresh", None)]
    repro["M0_failed_mismatch"] += m0["failed"] != int(r["before_failed"])
    repro["M1_failed_mismatch"] += m1["failed"] != int(r["after_failed"])
    repro["M0_J_max_err"] = max(repro["M0_J_max_err"], abs(m0["J"] - float(r["before_J_paper"])))
    repro["M1_J_max_err"] = max(repro["M1_J_max_err"], abs(m1["J"] - float(r["after_J_paper"])))

# Serial dependence of the metric, the reason for block resampling.
acf = {}
for L in LOADS:
    x = np.array([frame_val["M0"][(L, i)]["J"] for i in range(20)])
    acf[L] = float(np.corrcoef(x[:-1], x[1:])[0, 1])

m2_iters = defaultdict(int)
for r in rows:
    if r["method"] == "M2":
        m2_iters[r["best_iter"]] += 1
m4_accept = {k: float(np.mean([r["m4_accepted"] for r in rows if r["method"] == "M4" and r["channel"] == k])) for k in ("fresh", "stale")}

out = dict(n_rows=len(rows), means=means, comparisons=comparisons, method_vs_method=extra, fresh_on_frames_1_19=frames_1_19, guarantee=guarantee,
           reproduction_of_step1=repro, lag1_autocorr_J_M0=acf, m2_best_iteration=dict(m2_iters), m4_acceptance_rate=m4_accept,
           n_tests=len(comparisons))
with open(HERE / "step2_results.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print("rows", len(rows), "methods", len(methods), "tests", len(comparisons))
print(json.dumps(dict(guarantee=guarantee, repro=repro, acf=acf, m2=dict(m2_iters), m4=m4_accept), indent=0))
