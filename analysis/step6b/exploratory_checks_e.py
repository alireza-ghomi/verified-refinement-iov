"""Exploratory checks (e), from the stored frames, simulator slots and rows; no LLM or network call.

  1. O0 on the simulator: success with the full and with the shortened deadline (1 - 0.0121 s), the share of loaded
     vehicles finishing in (0.988, 1.0], and what the vehicles that finish at exactly 1.0 s are (task size, branch).
  2. Reference LP with its delay bound raised from 0.9 s to 1.0 s: O0, O1 and O2 on the published frames and the
     simulator, against O0 with the bound 0.9; O3, M5O3@1s and B2' (0.1, 0.2) (stored rows) against the best of the
     six LP decisions, chosen per frame (a) by the decision evaluator (failures, then J) and (b) by the held-out score;
     and O3 with the LP completion model as acceptance evaluator (mechanism check) started from the LP decisions with
     the bound 1.0 (published frames).
  3. O3 decision time per scalability configuration (stored rows); uncapped M5O3@1s decision time on the 100
     published frames.
  4. Vehicle-level comparison of K20000 and E_auth for O0 and O3 on the published frames.
  5. Planned hypotheses (families 6b, 5b and 7) with p-values from a block sign-flip permutation test and from the
     block bootstrap (blocks of 5 consecutive frames within each load; seed sign flips on the simulator), with Holm's
     correction within each family.
  6. (--proposers) C1 - O0 and M3 - O0 on the published frames with block-bootstrap intervals (seeds 41 and 42),
     added to the existing output.
Run from any folder; needs paper_code/ and analysis/step4/uavmec/data. Writes exploratory_checks_e.json next to this file.
Usage: exploratory_checks_e.py [--limit k]
"""
import inspect
import json
import sys
import time
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parent
sys.dont_write_bytecode = True
for p in (HERE, A / "step6", A / "step4", A / "step4" / "uavmec"):
    sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402
import mechanism_check as MC  # noqa: E402

c, s2, g4, k5, k6, F = b6.c, b6.s2, b6.g4, b6.k5, b6.k6, b6.g4.F
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
SEED = iter(range(3000, 10000))
BOUND = [0.9]

# the warm LP with its delay bound taken from BOUND (the constant 0.9 of the reference LP otherwise)
_src = inspect.getsource(F.FastLP)
assert _src.count("row_up[self.row_dl] = 0.9") == 1
_ns = dict(vars(F))
_ns["BOUND"] = BOUND
exec(_src.replace("row_up[self.row_dl] = 0.9", "row_up[self.row_dl] = BOUND[0]"), _ns)
F.FastLP = _ns["FastLP"]
_build = s2.TaskAllocationOptimizer._build_constraints


def _build_bound(self):
    A_eq, b_eq, A_ub, b_ub = _build(self)
    b_ub = list(b_ub)
    for i in range(len(b_ub) - self.M, len(b_ub)):
        if b_ub[i] == 0.9:
            b_ub[i] = BOUND[0]
    return A_eq, b_eq, A_ub, np.array(b_ub)


s2.TaskAllocationOptimizer._build_constraints = _build_bound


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


def paired(a, b):
    seed = next(SEED)
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    return dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], seed=seed,
                frames_below=int((d < -1e-9).sum()))


def seed_interval(a, b):
    seeds = sorted({k[0] for k in a})
    d = np.array([np.mean([a[k] - b[k] for k in a if k[0] == sd]) for sd in seeds]) * 100
    se = d.std(ddof=1) / np.sqrt(len(d)) if len(d) > 1 else 0.0
    return dict(n_seeds=len(d), mean=float(d.mean()), ci95=[float(d.mean() - 2.262 * se), float(d.mean() + 2.262 * se)])


def mean(s):
    return 100 * float(np.mean(list(s.values())))


def frames():
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            yield (L, idx), L, idx, before[idx]


def sim_slots():
    import step6_train as TR
    for seed, L, slot, raw in TR.slots(range(10) if LIMIT is None else range(1)):
        if LIMIT is None or slot < LIMIT:
            yield (seed, L, slot), L, 1000 * seed + slot, raw


def fresh(L, idx, raw):
    t0 = time.perf_counter()
    f = k5.frame_of(L, idx, raw)
    f.t0 = t0
    return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)


def held(f, st, res, ch):
    saved = dict(k5.STATE)
    k5.STATE.update(track=None, cap=None, deadline=None)
    out = g4.frozen(f, st, res, ch)
    k5.STATE.update(saved)
    return out


def lp_methods(f, s0, dec):
    ri, ru = c.compute_rates(f, s0, dec)
    z = np.zeros(f.n)
    return {"O0": g4.o0(f, s0, ri, ru, z), "O1": g4.o1(f, s0, ri, ru, z), "O2": g4.o2(f, s0, ri, ru, z)}


# 1 ------------------------------------------------------------------------------------------------------------
def part_sim_o0():
    full, cut, band, at1 = {}, {}, {}, []
    for key, L, idx, raw in sim_slots():
        f, s0, dec, ho = fresh(L, idx, raw)
        r = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n))
        h = held(f, s0, r, ho)
        d = np.asarray(h["delay"], float)
        lo = f.loaded
        full[key], cut[key] = float((d[lo] <= 1.0).mean()), float((d[lo] <= 1.0 - 0.0121).mean())
        band[key] = float(((d[lo] > 0.988) & (d[lo] <= 1.0)).mean())
        g_l, g_i, g_u, _ = r["frac"]
        for v in np.where(lo & (np.abs(d - 1.0) < 1e-9))[0]:
            at1.append((float(f.d[v]), float(g_l[v])))
    stored = {(r["seed"], r["load"], r["slot"]): r["K20000"]["success_loaded"] for r in jl(HERE / "step6b_test_sim.jsonl") if r["method"] == "O0"}
    seeds = sorted({k[0] for k in full})
    by_seed = lambda s: float(np.mean([np.mean([v for k, v in s.items() if k[0] == sd]) for sd in seeds]) * 100)
    sizes = {}
    for dmb, gl in at1:
        sizes.setdefault(f"{dmb:g} Mb, local share {gl:.2f}", 0)
        sizes[f"{dmb:g} Mb, local share {gl:.2f}"] += 1
    return dict(success_full_deadline=by_seed(full), success_deadline_0p9879=by_seed(cut), share_finishing_0p988_to_1p0=by_seed(band),
                check_vs_step6b_sim_rows=float(max(abs(full[k] - stored[k]) for k in full)),
                vehicles_finishing_at_exactly_1s=len(at1), their_task_size_and_local_share=sizes)


# 2 ------------------------------------------------------------------------------------------------------------
def better_key(r):
    return (r["failed"], r["J"])


def part_bound(rows_auth, rows_sim):
    out = {}
    for name, slots, rows, interval in (("published", frames, rows_auth, paired), ("simulator", sim_slots, rows_sim, seed_interval)):
        sc = {f"{m} bound {b}": {} for m, b in product(("O0", "O1", "O2"), (0.9, 1.0))}
        best_dec, best_held = {}, {}
        for key, L, idx, raw in slots():
            dec_scores = []
            for b in (0.9, 1.0):
                BOUND[0] = b
                f, s0, dec, ho = fresh(L, idx, raw)
                for m, r in lp_methods(f, s0, dec).items():
                    v = float(held(f, s0, r, ho)["success_loaded"])
                    sc[f"{m} bound {b}"][key] = v
                    dec_scores.append((better_key(r), v))
            BOUND[0] = 0.9
            best_dec[key] = min(dec_scores, key=lambda x: x[0])[1]
            best_held[key] = max(v for _, v in dec_scores)
        k_of = (lambda r: (r["load"], r["frame"])) if name == "published" else (lambda r: (r["seed"], r["load"], r["slot"]))
        st = {m: {k_of(r): r["K20000"]["success_loaded"] for r in rows if r["method"] == m} for m in ("O0", "O3", "M5O3@1s", "B2'-0.2", "B2'")}
        e = dict(success={m: mean(v) for m, v in sc.items()},
                 check_O0_bound_0p9_vs_stored=float(max(abs(sc["O0 bound 0.9"][k] - st["O0"][k]) for k in sc["O0 bound 0.9"])))
        for m in ("O0", "O1", "O2"):
            e[f"{m} bound 1.0 - O0 bound 0.9"] = interval(sc[f"{m} bound 1.0"], sc["O0 bound 0.9"])
        e["best LP by decision evaluator"] = dict(success=mean(best_dec), minus_O0=interval(best_dec, sc["O0 bound 0.9"]))
        e["best LP by held-out score"] = dict(success=mean(best_held), minus_O0=interval(best_held, sc["O0 bound 0.9"]))
        for m in ("O3", "M5O3@1s", "B2'-0.2", "B2'"):
            a = {k: st[m][k] for k in best_dec}
            e[f"{m} - best LP (decision evaluator)"] = interval(a, best_dec)
            e[f"{m} - best LP (held-out score)"] = interval(a, best_held)
        out[name] = e
        print("part 2,", name, flush=True)
    res, base = {}, {}
    for key, L, idx, raw in frames():
        f, s0, dec, ho = fresh(L, idx, raw)
        base[key] = float(held(f, s0, g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n)), ho)["success_loaded"])
        for b in (0.9, 1.0):
            BOUND[0] = b
            f, s0, dec, ho = fresh(L, idx, raw)
            start = k6.o_start(f, s0, dec)
            fn = MC.surrogate("LP", False)
            with MC.Scoring(fn):
                r, _ = k6.local_search(f, s0, MC.rescore(fn, f, s0, start), k6.BUDGET)
            BOUND[0] = 0.9
            res.setdefault(b, {})[key] = float(held(f, s0, r, ho)["success_loaded"])
    out["mechanism O3 [LP own order], published"] = {f"start from LP bound {b}": dict(success=mean(v), minus_O0=paired(v, base)) for b, v in res.items()}
    return out


# 3 ------------------------------------------------------------------------------------------------------------
def part_times():
    rows = jl(A / "step6" / "step6_c_rows.jsonl")
    scal = {}
    for N, U, start in sorted({(r["N"], r["U"], r["start"]) for r in rows}):
        t = [r["time_s"] for r in rows if (r["N"], r["U"], r["start"]) == (N, U, start) and r["method"] == "O3"]
        scal[f"N{N}_U{U}_{start}"] = dict(median_s=float(np.median(t)), p95_s=float(np.percentile(t, 95)), max_s=float(np.max(t)))
    tm = []
    for key, L, idx, raw in frames():
        f, s0, dec, ho = fresh(L, idx, raw)
        T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, ho, "o3")
        tm.append(time.perf_counter() - f.t0)
    tm = np.array(tm)
    return dict(O3_scalability=scal, M5O3_1s_uncapped_published=dict(frames=len(tm), median_s=float(np.median(tm)), p95_s=float(np.percentile(tm, 95)),
                                                                     max_s=float(tm.max()), over_1s=int((tm > 1.0).sum())))


# 4 ------------------------------------------------------------------------------------------------------------
def part_eauth():
    out = {}
    for m in ("O0", "O3"):
        flips = dict(ok_both=0, ok_K20000_only=0, ok_E_auth_only=0, fail_both=0)
        near = dict(ok_K20000_only_near_deadline=0)
        tk_all, ta_all = [], []
        for key, L, idx, raw in frames():
            f, s0, dec, ho = fresh(L, idx, raw)
            r = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n)) if m == "O0" else k6.o3plus(f, s0, dec, "O3")
            tk = np.asarray(held(f, s0, r, ho)["delay"], float)[f.loaded]
            ta = np.asarray(held(f, s0, r, f.true)["delay"], float)[f.loaded]
            okk, oka = tk <= 1.0, ta <= 1.0
            flips["ok_both"] += int((okk & oka).sum())
            flips["ok_K20000_only"] += int((okk & ~oka).sum())
            flips["ok_E_auth_only"] += int((~okk & oka).sum())
            flips["fail_both"] += int((~okk & ~oka).sum())
            near["ok_K20000_only_near_deadline"] += int((okk & ~oka & (tk > 0.9)).sum())
            tk_all.append(tk)
            ta_all.append(ta)
        tk, ta = np.concatenate(tk_all), np.concatenate(ta_all)
        out[m] = dict(vehicles=int(len(tk)), **flips, **near, share_K20000_in_0p9_1=float(100 * ((tk > 0.9) & (tk <= 1.0)).mean()),
                      median_abs_delay_change_s=float(np.median(np.abs(ta - tk))))
    return out


# 5 ------------------------------------------------------------------------------------------------------------
def perm_p(keys, d, rng, n=100000):
    """One-sided block sign-flip p-value for mean(d) > 0 (blocks of 5 consecutive frames within each load)."""
    blocks = {}
    for k, x in zip(keys, d):
        blocks.setdefault((k[0], k[1] // 5), []).append(x)
    sums = np.array([sum(v) for v in blocks.values()])
    obs = sums.sum()
    flips = rng.choice([-1.0, 1.0], size=(n, len(sums)))
    return float(((flips * sums).sum(1) >= obs - 1e-12).mean())


def boot_p(keys, d, seed):
    bm = boot(keys, d - d.mean(), seed)
    return float((bm >= d.mean() - 1e-12).mean())


def holm(ps):
    order = np.argsort(ps)
    adj, run = np.empty(len(ps)), 0.0
    for i, j in enumerate(order):
        run = max(run, min(1.0, (len(ps) - i) * ps[j]))
        adj[j] = run
    return adj.tolist()


def part_pvalues():
    s6b, s5b, s7 = jl(HERE / "step6b_test_authors.jsonl"), jl(A / "step5b" / "step5b_rows.jsonl"), jl(A / "step7" / "step7_test_authors.jsonl")

    def per_frame(rows, m):
        out = {}
        for r in rows:
            if r["method"] == m:
                out.setdefault((r["load"], r["frame"]), []).append(r["K20000"]["success_loaded"])
        return {k: float(np.mean(v)) for k, v in out.items()}

    S = {m: per_frame(s6b, m) for m in ("O0", "O1", "O2", "O3", "B1'", "B2'", "M5O3@1s")}
    mx = lambda *ms: {k: max(S[m][k] for m in ms) for k in S["O0"]}
    fam = {"6b": [("6bA O3 > B1'", S["O3"], S["B1'"], 0.0), ("6bB O3 > B2'(0.1)", S["O3"], S["B2'"], 0.0),
                  ("6bC O3 > max(O1, O2)", S["O3"], mx("O1", "O2"), 0.0), ("6bD M5O3@1s > max(B1', B2', O1, O2)", S["M5O3@1s"], mx("B1'", "B2'", "O1", "O2"), 0.0)],
           "5b": [("5D1 L1 >= C1 - 0.2", per_frame(s5b, "L1"), per_frame(s5b, "C1"), 0.2), ("5D2 L1 > L2", per_frame(s5b, "L1"), per_frame(s5b, "L2"), 0.0)]}
    P7 = {m: per_frame(s7, m) for m in ("O0", "O3-from-O0", "R-off", "SA")}
    fam["7"] = [("7A R-off > O0", P7["R-off"], P7["O0"], 0.0), ("7B SA > O0", P7["SA"], P7["O0"], 0.0),
                ("7C O3-from-O0 >= R-off - 0.2", P7["O3-from-O0"], P7["R-off"], 0.2), ("7D O3-from-O0 >= SA - 0.2", P7["O3-from-O0"], P7["SA"], 0.2),
                ("7E SA >= R-off - 0.2", P7["SA"], P7["R-off"], 0.2)]
    rng = np.random.default_rng(4000)
    out = {}
    for name, hs in fam.items():
        rows = []
        for lab, a, b, margin in hs:
            keys = sorted(set(a) & set(b))
            d = np.array([a[k] - b[k] for k in keys]) * 100 + margin
            rows.append(dict(hypothesis=lab, mean_plus_margin=float(d.mean()), p_permutation=perm_p(keys, d, rng), p_bootstrap=boot_p(keys, d, next(SEED))))
        for key in ("p_permutation", "p_bootstrap"):
            for r, h in zip(rows, holm([r[key] for r in rows])):
                r[key + "_holm"] = h
        out[name] = rows
    out["note"] = ("one-sided; block sign-flip: 100000 random sign patterns over blocks of 5 consecutive frames within each "
                   "load; bootstrap: share of block-bootstrap means of the centred differences at or above the observed mean")
    return out


def part_proposer_intervals():
    """C1 - O0 and M3 - O0 on the published frames (step5b rows, K20000; C1 averaged over its five seeds per frame),
    block bootstrap with fixed seeds 41 (C1) and 42 (M3)."""
    rows = jl(A / "step5b" / "step5b_rows.jsonl")

    def per_frame(m):
        out = {}
        for r in rows:
            if r["method"] == m:
                out.setdefault((r["load"], r["frame"]), []).append(r["K20000"]["success_loaded"])
        return {k: float(np.mean(v)) for k, v in out.items()}

    o0 = per_frame("O0")
    out = {}
    for m, seed in (("C1", 41), ("M3", 42)):
        a = per_frame(m)
        keys = sorted(set(a) & set(o0))
        d = np.array([a[k] - o0[k] for k in keys]) * 100
        bm = boot(keys, d, seed)
        out[f"{m} - O0"] = dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], seed=seed)
    return out


def main():
    if "--proposers" in sys.argv:
        path = HERE / "exploratory_checks_e.json"
        out = json.load(open(path, encoding="utf-8"))
        out["proposer_intervals_published"] = part_proposer_intervals()
        json.dump(out, open(path, "w", encoding="utf-8"), indent=1)
        print(json.dumps(out["proposer_intervals_published"]))
        return
    s2._block_network()
    t0 = time.perf_counter()
    out = dict(run=time.strftime("%Y-%m-%d %H:%M"), limit=LIMIT, unit="success over loaded vehicles in percent, differences in pp")
    out["simulator_O0_deadline"] = part_sim_o0()
    print("part 1", flush=True)
    out["LP_bound_1p0"] = part_bound(jl(HERE / "step6b_test_authors.jsonl"), jl(HERE / "step6b_test_sim.jsonl"))
    out["times"] = part_times()
    print("part 3", flush=True)
    out["E_auth_vs_K20000_vehicles"] = part_eauth()
    print("part 4", flush=True)
    out["pvalues_block_tests"] = part_pvalues()
    out["run_time_s"] = time.perf_counter() - t0
    name = "exploratory_checks_e.json" if LIMIT is None else "exploratory_checks_e_probe.json"
    json.dump(out, open(HERE / name, "w", encoding="utf-8"), indent=1)
    print("written", name, "%.0f s" % out["run_time_s"])


if __name__ == "__main__":
    main()
