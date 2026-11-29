"""Step 3 statistics: step3_rows.jsonl -> step3_per_frame.csv, step3_results.json. Verdict rules are those of step3_plan.md."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
LOADS = [30, 35, 40, 45, 50]
N_BOOT = 10000
BLOCK = 5
METRICS = ["success_loaded", "success_50", "total_delay", "energy", "J"]
HIGHER_BETTER = {"success_loaded": True, "success_50": True, "total_delay": False, "energy": False, "J": False}
NEGLIGIBLE_PP = 0.5
ALPHA = 0.05

rows = [json.loads(line) for line in open(HERE / "step3_rows.jsonl", encoding="utf-8")]
rows.sort(key=lambda r: (r["load"], r["frame"], r["part"], r["method"], r["budget"] or 0, r["decision"], r["evaluator"],
                         r.get("R") or 0, r.get("k") or 0, r.get("rule") or "", r["seed"] if r["seed"] is not None else -1))
fields = []
for r in rows:
    for k in r:
        if k not in fields:
            fields.append(k)
with open(HERE / "step3_per_frame.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)


def tag(r):
    t = r["method"] + (f"_B{r['budget']}" if r["budget"] is not None else "")
    if r["part"] == "B":
        t += f"|R{r['R']}|k{r['k']}|{r['rule']}"
    return f"{t}@{r['decision']}/{r['evaluator']}"


NUM = METRICS + ["failed", "time_s", "n_eval", "n_applied", "n_rb", "n_power", "m4_accepted", "took_m0", "bn_local", "bn_v2i", "bn_v2u", "bn_v2v",
                 "mean_ri", "mean_ru", "share_local", "share_v2i", "share_v2u", "frozen_success_loaded", "frozen_success_50", "frozen_total_delay",
                 "frozen_energy", "frozen_J", "frozen_failed", "n_lp", "n_pairs", "n_active", "n_tried", "v2v_used", "ld_time_s", "ld_lp", "h_sum"]
by = defaultdict(lambda: defaultdict(list))
for r in rows:
    by[tag(r)][(r["load"], r["frame"])].append(r)
fv = {}
for name, d in by.items():
    fv[name] = {key: {m: float(np.mean([x.get(m) or 0.0 for x in rs])) for m in NUM if any(x.get(m) is not None for x in rs)} for key, rs in d.items()}


def boot_means(keys, diff, rng):
    """Circular moving blocks of 5, resampled inside each load, as in step 2."""
    per_load = defaultdict(dict)
    for k, v in zip(keys, diff):
        per_load[k[0]][k[1]] = v
    totals, counts = np.zeros(N_BOOT), np.zeros(N_BOOT)
    for vals in per_load.values():
        arr = np.array([vals[i] for i in sorted(vals)])
        n_blocks = int(np.ceil(len(arr) / BLOCK))
        starts = rng.integers(0, len(arr), size=(N_BOOT, n_blocks))
        for offset in range(BLOCK):
            totals += arr[(starts + offset) % len(arr)].sum(axis=1)
        counts += n_blocks * BLOCK
    return totals / counts


def wilcoxon_p(d, alternative="two-sided"):
    d = np.asarray(d)
    if np.allclose(d, 0, atol=1e-12):
        return 1.0
    return float(wilcoxon(d, zero_method="wilcox", alternative=alternative, method="auto").pvalue)


def holm(items, key="p", out="p_holm"):
    ordered = sorted(items, key=lambda x: x[key])
    m = len(ordered)
    running = 0.0
    for i, it in enumerate(ordered):
        running = max(running, min(1.0, (m - i) * it[key]))
        it[out] = running


def seed_of(*parts):
    return [sum(map(ord, str(p))) for p in parts]


def compare(a, b, scope, metric):
    keys = sorted(k for k in set(fv[a]) & set(fv[b]) if scope == "all" or k[0] == scope)
    x = np.array([fv[a][k][metric] for k in keys])
    y = np.array([fv[b][k][metric] for k in keys])
    d = x - y
    bm = boot_means(keys, d, np.random.default_rng(seed_of(a, b, scope, metric)))
    sign = 1 if HIGHER_BETTER[metric] else -1
    return dict(a=a, b=b, scope=scope, metric=metric, n=len(keys), mean_a=float(x.mean()), mean_b=float(y.mean()), mean_diff=float(d.mean()),
                ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)), p=wilcoxon_p(d),
                better=int((sign * d > 1e-9).sum()), same=int((np.abs(d) <= 1e-9).sum()), worse=int((sign * d < -1e-9).sum()))


# Descriptive: every method against M0 and M1 under the same decision and evaluator, and V2V cells against their start.
comparisons = []
for name in sorted(fv):
    head, ctx = name.split("@")
    if "|" in head:
        base = head.split("|")[0].replace("+V2V", "")
        refs = [f"{base}@{ctx}"]
        if base != "M0":
            refs.append(f"M0@{ctx}")
    else:
        refs = [f"M0@{ctx}", f"M1@{ctx}"]
    for ref in refs:
        if ref == name or ref not in fv:
            continue
        for scope in LOADS + ["all"]:
            for metric in METRICS:
                comparisons.append(compare(name, ref, scope, metric))
fam = defaultdict(list)
for c in comparisons:
    fam[(c["metric"], c["b"], str(c["scope"]))].append(c)
for items in fam.values():
    holm(items)


def hypothesis_test(a, b):
    keys = sorted(set(fv[a]) & set(fv[b]))
    x = np.array([fv[a][k]["success_loaded"] for k in keys]) * 100
    y = np.array([fv[b][k]["success_loaded"] for k in keys]) * 100
    d = x - y
    bm = boot_means(keys, d, np.random.default_rng(seed_of("H", a, b)))
    return dict(a=a, b=b, n=len(keys), mean_a=float(x.mean()), mean_b=float(y.mean()), mean_diff_pp=float(d.mean()),
                ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)), one_sided_lo=float(np.percentile(bm, 5)),
                one_sided_hi=float(np.percentile(bm, 95)), p_one_sided=wilcoxon_p(d, "greater"), better=int((d > 1e-9).sum()),
                same=int((np.abs(d) <= 1e-9).sum()), worse=int((d < -1e-9).sum()))


def verdict_superior(h):
    """The H-A1 rule."""
    if h["p_holm"] < ALPHA and h["one_sided_lo"] > 0:
        return "confirmed"
    if h["mean_diff_pp"] <= 0 or (h["p_holm"] >= ALPHA and h["ci_hi"] < NEGLIGIBLE_PP):
        return "rejected"
    return "inconclusive"


def verdict_not_better(h):
    """The H-A2 rule."""
    if h["p_holm"] >= ALPHA and h["ci_hi"] < NEGLIGIBLE_PP:
        return "confirmed"
    if h["p_holm"] < ALPHA and h["one_sided_lo"] > 0:
        return "rejected"
    return "inconclusive"


LS = "LS/E_erg"
A = dict(A1=hypothesis_test(f"M5_B30@{LS}", f"M0@{LS}"), A2=hypothesis_test(f"M1@{LS}", f"M0@{LS}"),
         A3_B10=hypothesis_test(f"C1_B10@{LS}", f"C2_B10@{LS}"), A3_B30=hypothesis_test(f"C1_B30@{LS}", f"C2_B30@{LS}"))
holm(list(A.values()), key="p_one_sided")
A["A1"]["verdict"] = verdict_superior(A["A1"])
A["A2"]["verdict"] = verdict_not_better(A["A2"])
A["A3_B10"]["verdict"] = verdict_superior(A["A3_B10"])
A["A3_B30"]["verdict"] = verdict_superior(A["A3_B30"])
v3 = {A["A3_B10"]["verdict"], A["A3_B30"]["verdict"]}
A3_overall = v3.pop() if len(v3) == 1 and next(iter(v3)) in ("confirmed", "rejected") else "inconclusive"

CELL = "|R150|k2|random"
B = dict(B1=hypothesis_test(f"M0+V2V{CELL}@{LS}", f"M0@{LS}"), B2=hypothesis_test(f"M5_B30+V2V{CELL}@{LS}", f"M5_B30@{LS}"))
holm(list(B.values()), key="p_one_sided")
for h in B.values():
    h["verdict"] = verdict_superior(h)
FR = "fresh/E_auth"
keys = sorted(fv[f"M0+V2V{CELL}@{LS}"])
g_ls = np.array([fv[f"M0+V2V{CELL}@{LS}"][k]["success_loaded"] - fv[f"M0@{LS}"][k]["success_loaded"] for k in keys]) * 100
g_fr = np.array([fv[f"M0+V2V{CELL}@{FR}"][k]["success_loaded"] - fv[f"M0@{FR}"][k]["success_loaded"] for k in keys]) * 100
bm = boot_means(keys, g_ls - 0.7 * g_fr, np.random.default_rng(seed_of("B3")))
lo, hi = float(np.percentile(bm, 5)), float(np.percentile(bm, 95))
b3 = dict(G_LS=float(g_ls.mean()), G_fresh=float(g_fr.mean()), ratio=float(g_ls.mean() / g_fr.mean()) if g_fr.mean() != 0 else None,
          diff_mean=float((g_ls - 0.7 * g_fr).mean()), one_sided_lo=lo, one_sided_hi=hi)
b3["verdict"] = "inconclusive" if g_fr.mean() <= 0 else "confirmed" if lo > 0 else "rejected" if hi < 0 else "inconclusive"
B["B3"] = b3
g_m5 = B["B2"]["mean_diff_pp"]
additivity = dict(gain_on_M0=B["B1"]["mean_diff_pp"], gain_on_M5=g_m5, ratio=g_m5 / B["B1"]["mean_diff_pp"] if B["B1"]["mean_diff_pp"] else None)

means = {}
for name in fv:
    means[name] = {}
    for scope in LOADS + ["all"]:
        ks = [k for k in fv[name] if scope == "all" or k[0] == scope]
        if ks:
            means[name][str(scope)] = {m: float(np.mean([fv[name][k].get(m, 0.0) for k in ks])) for m in NUM if m in fv[name][ks[0]]}
            means[name][str(scope)]["n"] = len(ks)

checks = {(r["load"], r["frame"]): r["guarantee_checks"] for r in rows}
guarantee = dict(asserts_passed=sum(checks.values()), frames=len(checks), per_frame=sorted(set(checks.values())))
idx = {(r["load"], r["frame"], r["method"], r["budget"], r["decision"], r["evaluator"]): r for r in rows if r["part"] == "A" and r["seed"] is None}
worse = defaultdict(lambda: [0, 0])
for r in rows:
    if r["part"] == "A" and r["method"] in ("M3", "M4", "M5", "M6", "C1") and r["evaluator"] != "E_erg_K20000":
        m0 = idx[(r["load"], r["frame"], "M0", None, r["decision"], r["evaluator"])]
        w_ = r["failed"] > m0["failed"] or (r["failed"] == m0["failed"] and r["J"] > m0["J"] + 1e-7)
        t = f"{r['method']}@{r['decision']}/{r['evaluator']}"
        worse[t][0] += int(w_)
        worse[t][1] += 1
guarantee["worse_than_M0_on_each_evaluator"] = {k: dict(worse=v[0], total=v[1]) for k, v in sorted(worse.items())}
guarantee["lp_fail_part_A"] = sum(r.get("lp_fail") or 0 for r in rows)

timing = {}
tp = HERE / "step3_timing.jsonl"
if tp.exists():
    t_rows = defaultdict(lambda: defaultdict(list))
    for line in open(tp, encoding="utf-8"):
        r = json.loads(line)
        if r["evaluator"] in ("E_auth", "E_erg") and r["evaluator"] == dict(fresh="E_auth", LS="E_erg")[r["decision"]]:
            t = r["method"] + (f"_B{r['budget']}" if r["budget"] is not None else "") + (f"|R{r['R']}|k{r['k']}|{r['rule']}" if r["part"] == "B" else "") + "@" + r["decision"]
            t_rows[t][(r["load"], r["frame"])].append(r["time_s"] + (r.get("ld_time_s") or 0.0))
    for t, d in t_rows.items():
        v = np.array([np.mean(x) for x in d.values()])
        timing[t] = dict(frames=len(v), mean=float(v.mean()), median=float(np.median(v)), p95=float(np.percentile(v, 95)))

out = dict(n_rows=len(rows), means=means, hypotheses=dict(A=A, A3_overall=A3_overall, B=B, additivity=additivity), comparisons=comparisons,
           guarantee=guarantee, timing=timing, n_tests=len(comparisons))
fast = HERE / "step3_fast.json"
if fast.exists():
    out["part_c"] = json.load(open(fast, encoding="utf-8"))
with open(HERE / "step3_results.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps(out["hypotheses"], indent=0))
print(json.dumps(guarantee)[:1500])
