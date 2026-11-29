"""Step 5b statistics, summary, per-frame CSV and paper_numbers_v2 / paper_tables_v2 (rules of step5b_plan.md + deviations)."""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
MODEL_NOTE = "qwen/qwen3-235b-a22b-2507 via OpenRouter (DeepInfra) — not the paper's qwen3-235b-a22b (deprecated on OpenRouter, 9 Oct 2026)"
METHODS = ["O0", "O3", "M3", "C1", "L1", "L2", "L0"]


def jl(p):
    p = HERE / p
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


rows = jl("step5b_rows.jsonl") + jl("step5b_l0_rows.jsonl")
calls = [dict(r, arm="L1") for r in jl("step5b_llm_calls.jsonl")] + [dict(r, arm="L0") for r in jl("step5b_l0_calls.jsonl")]
meta = {k: json.load(open(HERE / f, encoding="utf-8")) for k, f in (("L1", "step5b_meta.json"), ("L0", "step5b_l0_meta.json")) if (HERE / f).exists()}


def fv(method, ev, m="success_loaded"):
    out = {}
    for r in rows:
        if r["method"] == method:
            out.setdefault((r["load"], r["frame"]), []).append(r[ev][m])
    return {k: float(np.mean(v)) for k, v in out.items()}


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


def paired(a, b, seed, shift=0.0, alt="greater"):
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    dd = d + shift
    p = 1.0 if np.allclose(dd, 0) else float(wilcoxon(dd, zero_method="wilcox", alternative=alt).pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci_lo=float(np.percentile(bm, 2.5)), ci_hi=float(np.percentile(bm, 97.5)),
                lo1=float(np.percentile(bm, 5)), hi1=float(np.percentile(bm, 95)), p=p)


def holm(items):
    run = 0.0
    for i, it in enumerate(sorted(items, key=lambda x: x["p"])):
        run = max(run, min(1.0, (len(items) - i) * it["p"]))
        it["p_holm"] = run


def family(ev):
    H = dict(D1=paired(fv("L1", ev), fv("C1", ev), 1, shift=0.2), D2=paired(fv("L1", ev), fv("L2", ev), 2))
    holm(list(H.values()))
    H["D1"]["verdict"] = "confirmed" if H["D1"]["p_holm"] < 0.05 and H["D1"]["lo1"] > -0.2 else "rejected" if H["D1"]["hi1"] < -0.2 else "inconclusive"
    d2 = H["D2"]
    d2["verdict"] = "confirmed" if d2["p_holm"] < 0.05 and d2["lo1"] > 0 else "rejected" if d2["mean"] <= 0 or (d2["p_holm"] >= 0.05 and d2["ci_hi"] < 0.2) else "inconclusive"
    H["L1-C1"] = paired(fv("L1", ev), fv("C1", ev), 3, alt="two-sided")
    H["L1-M3"] = paired(fv("L1", ev), fv("M3", ev), 4, alt="two-sided")
    H["L0-O0"] = paired(fv("L0", ev), fv("O0", ev), 5, alt="two-sided")
    H["L1-O0"] = paired(fv("L1", ev), fv("O0", ev), 6, alt="two-sided")
    return H


present = [m for m in METHODS if any(r["method"] == m for r in rows)]
means = {m: {ev: {k: float(np.mean(list(fv(m, ev, k).values()))) for k in ("success_loaded", "total_delay", "J", "energy")} for ev in ("K20000", "E_erg")} for m in present}
times = {}
for m in present:
    t = [r["time_s"] for r in rows if r["method"] == m]
    times[m] = dict(median=float(np.median(t)), p95=float(np.percentile(t, 95)), share_le_1s=float(np.mean(np.array(t) <= 1.0)))
H = family("K20000") if {"L1", "C1", "L2"} <= set(present) else {}
He = family("E_erg") if H else {}


def rate(method, num, den):
    rs = [r for r in rows if r["method"] == method]
    a, b = sum(r.get(num, 0) or 0 for r in rs), sum(r.get(den, 0) or 0 for r in rs)
    return float(a / b) if b else None


acc = dict(L1_accept_per_eval=rate("L1", "accepted", "evaluated"), C1_accept_per_eval=rate("C1", "accepted", "evaluated"),
           M3_accept_per_eval=rate("M3", "accepted", "evaluated"), L1_invalid_rate=rate("L1", "invalid", "proposed"))
llm = {}
for arm in ("L1", "L0"):
    cs = [x for x in calls if x["arm"] == arm]
    ok = [x for x in cs if x.get("ok")]
    if cs:
        lat = [x["latency_s"] for x in ok]
        llm[arm] = dict(attempts=len(cs), ok=len(ok), failed_attempts=len(cs) - len(ok), prompt_tokens=int(sum(x["prompt_tokens"] for x in ok)),
                        completion_tokens=int(sum(x["completion_tokens"] for x in ok)), cost_usd=float(sum(x.get("cost_usd") or 0 for x in ok)),
                        latency_median=float(np.median(lat)), latency_p95=float(np.percentile(lat, 95)),
                        models=sorted({x["model"] for x in ok}), providers=sorted({str(x["provider"]) for x in ok}),
                        any_reasoning=any(x.get("had_reasoning") for x in ok), no_thinking_flag_used=any(x.get("no_thinking_flag") for x in ok),
                        finish_reasons=sorted({x["finish"] for x in ok}), errors_counted=meta.get(arm, {}).get("failed_calls"))
l0_status = {s: sum(1 for r in rows if r["method"] == "L0" and r["status"] == s) for s in {r.get("status") for r in rows if r["method"] == "L0"}}
res = dict(model_note=MODEL_NOTE, means=means, times=times, hyp_K20000=H, hyp_E_erg=He, acceptance=acc, llm=llm, meta=meta, l0_status=l0_status,
           m1_reference=dict(E_erg=-0.88, K20000=-0.82, source="step 3 (authors' saved simulation_data_optimized, M1 - M0, LS)"),
           frames={m: len({(r["load"], r["frame"]) for r in rows if r["method"] == m}) for m in present})
json.dump(res, open(HERE / "step5b_results.json", "w", encoding="utf-8"), indent=1, default=float)

with open(HERE / "step5b_per_frame.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    keys = ["load", "frame", "method", "seed", "time_s", "status", "proposed", "invalid", "evaluated", "accepted", "calls", "errors", "llm_s"]
    w.writerow(keys + [f"{ev}_{k}" for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "total_delay", "J", "energy", "failed")])
    for r in rows:
        w.writerow([r.get(k) for k in keys] + [r[ev][k] for ev in ("K20000", "E_erg", "E_auth") for k in ("success_loaded", "total_delay", "J", "energy", "failed")])

# paper numbers v2: step-5 entries plus the new ones
P = json.load(open(HERE / "paper_numbers_v2.json", encoding="utf-8"))
P = [x for x in P if x.get("step") != "step5b"]
for ev, HH in (("K20000 (LS)", H), ("E_erg (LS)", He)):
    for k, h in HH.items():
        P.append(dict(id=f"s5b_{k}_{ev.split()[0]}", step="step5b", method=k, reference="", evaluator=ev, dataset="authors", scope="pooled", n=h["n"],
                      mean_diff_pp=h["mean"], ci95=[h["ci_lo"], h["ci_hi"]], p=h["p"], p_holm=h.get("p_holm"), verdict=h.get("verdict"),
                      family="step5 D" if k in ("D1", "D2") else "step5b descriptive", model=MODEL_NOTE, previous=None, changed=False))
json.dump(P, open(HERE / "paper_numbers_v2.json", "w", encoding="utf-8"), indent=1, default=float)
base = (HERE.parent / "step5" / "paper_tables.md").read_text(encoding="utf-8")
lines = [base.rstrip(), "", f"## Step 5b — real LLM (model: {MODEL_NOTE})", "",
         "| id | Comparison | Evaluator | n | Difference (pp) | 95% CI | p (Holm for D1/D2) | Verdict |", "|---|---|---|---|---|---|---|---|"]
for x in P:
    if x["step"] == "step5b":
        ph = x.get("p_holm")
        lines.append(f"| {x['id']} | {x['method']} | {x['evaluator']} | {x['n']} | {x['mean_diff_pp']:+.2f} | [{x['ci95'][0]:+.2f}, {x['ci95'][1]:+.2f}] | "
                     f"{'' if ph is None else f'{ph:.2g}'} | {x.get('verdict') or ''} |")
(HERE / "paper_tables_v2.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps(dict(H={k: (round(v["mean"], 2), round(v["ci_lo"], 2), round(v["ci_hi"], 2), v.get("verdict")) for k, v in H.items()},
                      He={k: v.get("verdict") for k, v in He.items() if "verdict" in v}, acc=acc, llm=llm, times=times, l0=l0_status,
                      means={m: round(v["K20000"]["success_loaded"] * 100, 2) for m, v in means.items()}), indent=0, default=float))
