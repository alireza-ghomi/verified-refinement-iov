"""Pre-submission checks, from the stored frames and simulator episodes (no LLM or network call).

  1. Size K of the decision evaluator: O0, O3, B2'(0.2) and M5O3@1s on the 100 published frames with the decision
     evaluator built from K in {50, 100, 200, 500, 1000} fading draws (c.make_draws(K, DRAW_SEED); K = 200 is the
     evaluator used everywhere else; K20000 uses its own seed). K20000 success, difference to O0 decided with the same
     K, the gain seen by the decision evaluator and its excess over the K20000 gain (selection effect), median time.
  2. Evaluation budget of the search phase: C1 (seeds 0-4) and M3 with B in {5, 10, 20, 40}, pipeline of step5b_run
     (search scored with M2, then the O chain, M0 kept as candidate). K20000 success, differences to O0 and to O3
     (O3 of the same pipeline and O3 of the main table), median time, evaluations used.
  3. Completion times under K20000 of the loaded vehicles (pooled over the published frames) for the methods of the
     main table: mean, median, 95th and 99th percentile, share of successful vehicles with 0.9 s < T_m <= 1.0 s, and
     mean T_m - T_max over failed vehicles.
  4. E_auth for every method of the main table, copied from additional_checks.json.
  5. B2' (0.2 and 0.1 grid) with the energy cap E(x) <= E(x_0) under the decision evaluator (as the eps = 0 runs of
     step5_bc.py), on the published frames and on the simulator test seeds.
  6. Scalability: M5O3@1s - O0 and O3 - O0 per configuration with a t interval over the 5 seeds (stored rows), and
     B2'(0.2) for N in {30, 50, 100}, U = 5 (seeds 200-204, 20 slots, heuristic start, as step6_c.py).

Every rebuilt baseline is checked against its stored row. Paired intervals on the published frames: circular block
bootstrap (blocks of 5 frames within each load, 10000 resamples), seed given in each entry; simulator and scalability:
t interval over seeds. Needs paper_code/ and the simulator episodes in analysis/step4/uavmec/data (see README).
Usage: exploratory_checks_b.py [--limit k]   (k frames per load, slots and one seed, for a timing run; writes *_probe.json)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parent
sys.dont_write_bytecode = True
for p in (HERE, A / "step6", A / "step5b", A / "step4", A / "step4" / "uavmec"):
    sys.path.insert(0, str(p))

import numpy as np  # noqa: E402
from scipy.stats import t as tdist  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402
import step5b_run as R5  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
CH = json.load(open(HERE / "step6b_choice.json", encoding="utf-8"))
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
SEED = iter(range(400, 10000))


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
    p = 1.0 if np.allclose(d, 0) else float(wilcoxon(d, zero_method="wilcox", alternative="two-sided").pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], p_two_sided=p, seed=seed)


def t_interval(d):
    d = np.asarray(d, float)
    if len(d) < 2:
        return dict(n_seeds=len(d), mean=float(d.mean()))
    se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
    return dict(n_seeds=len(d), mean=float(d.mean()), ci95=[float(d.mean() - q * se), float(d.mean() + q * se)])


def mean(s):
    return 100 * float(np.mean(list(s.values())))


def frames():
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            yield L, idx, before[idx]


def fresh(L, idx, raw, draws=None):
    t0 = time.perf_counter()
    f = k5.frame_of(L, idx, raw)
    f.t0 = t0
    dec = c.ErgChannel(f, +1) if draws is None else c.ErgChannel(f, +1, draws)
    return f, s2.state_from_raw(raw), dec, c.ErgChannel(f, +1, g4.BIG_DRAWS)


def o0_of(f, st, ch):
    ri, ru = c.compute_rates(f, st, ch)
    return g4.o0(f, st, ri, ru, np.zeros(f.n))


def held_out(f, st, res, held):
    """K20000 score of a decision, with tracking and the energy cap off (as step5_common.row_metrics)."""
    saved = dict(k5.STATE)
    k5.STATE.update(track=None, cap=None, deadline=None)
    out = g4.frozen(f, st, res, held)
    k5.STATE.update(saved)
    return out


def max_diff(a, b):
    ks = set(a) & set(b)
    return dict(frames=len(ks), max_abs_diff=float(max(abs(a[k] - b[k]) for k in ks)) if ks else None)


def stored(rows, method, ev="K20000", **match):
    return {(r["load"], r["frame"]): r[ev]["success_loaded"] for r in rows
            if r["method"] == method and all(r.get(k) == v for k, v in match.items())}


# 1 ------------------------------------------------------------------------------------------------------------
def part_k():
    out = {}
    s6b = jl(HERE / "step6b_test_authors.jsonl")
    base = None
    for K in (50, 100, 200, 500, 1000):
        draws = c.make_draws(K, c.DRAW_SEED)
        if K == 200:
            assert np.array_equal(draws[0], c.FF_RAY) and np.array_equal(draws[1], c.FF_RIC)
        held_s, inner, times = ({m: {} for m in ("O0", "O3", "B2'-0.2", "M5O3@1s")} for _ in range(3))
        for L, idx, raw in frames():
            key = (L, idx)

            def put(m, f, st, res, held):
                held_s[m][key] = float(held_out(f, st, res, held)["success_loaded"])
                inner[m][key] = float(res["success_loaded"])
                times[m][key] = time.perf_counter() - f.t0

            f, s0, dec, held = fresh(L, idx, raw, draws)
            put("O0", f, s0, o0_of(f, s0, dec), held)
            f, s0, dec, held = fresh(L, idx, raw, draws)
            put("O3", f, s0, k6.o3plus(f, s0, dec, "O3"), held)
            f, s0, dec, held = fresh(L, idx, raw, draws)
            put("B2'-0.2", f, s0, b6.greedy_exact(f, s0, dec, o0_of(f, s0, dec), 0.2), held)
            f, s0, dec, held = fresh(L, idx, raw, draws)
            st, res = T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
            put("M5O3@1s", f, st, res, held)
        if K == 200:
            base = held_s["O0"]
        e = dict(success_K20000={m: mean(v) for m, v in held_s.items()})
        for m in ("O3", "B2'-0.2", "M5O3@1s"):
            g_held = paired(held_s[m], held_s["O0"])
            g_in = 100 * float(np.mean([inner[m][k] - inner["O0"][k] for k in inner[m]]))
            e[m] = dict(minus_O0_K20000=g_held, gain_decision_evaluator=g_in, selection_effect=g_in - g_held["mean"],
                        time_median_s=float(np.median(list(times[m].values()))))
        e["O0_time_median_s"] = float(np.median(list(times["O0"].values())))
        e["check_vs_step6b_rows"] = {m: max_diff(held_s[m], stored(s6b, m)) for m in ("O0", "O3", "B2'-0.2", "M5O3@1s")} if K == 200 else None
        out[f"K={K}"] = e
        out[f"K={K}"]["_O0_K20000"] = held_s["O0"]
        print("part 1, K =", K, flush=True)
    for K in (50, 100, 500, 1000):
        out[f"K={K}"]["O0_minus_O0_K200"] = paired(out[f"K={K}"]["_O0_K20000"], base)
    for v in out.values():
        v.pop("_O0_K20000")
    out["note"] = "M5O3@1s stops on wall-clock time, so its result at K = 200 can differ slightly from the stored run"
    return out


# 2 ------------------------------------------------------------------------------------------------------------
def part_budget():
    s5b = jl(A / "step5b" / "step5b_rows.jsonl")
    s6b = jl(HERE / "step6b_test_authors.jsonl")
    o3_main = stored(s6b, "O3")
    B0 = R5.B
    res, base = {}, {"O0": {}, "O3": {}}
    try:
        for B in (5, 10, 20, 40):
            R5.B = B
            arm = {"C1": {}, "M3": {}}
            per_seed = {sd: {} for sd in range(5)}
            tm = {"C1": [], "M3": []}
            ev = {"C1": [], "M3": []}
            for L, idx, raw in frames():
                key = (L, idx)
                if B == 5:
                    f, s0, dec, held = fresh(L, idx, raw)
                    base["O0"][key] = float(held_out(f, s0, s2.evaluate(f, s0, dec), held)["success_loaded"])
                    f, s0, dec, held = fresh(L, idx, raw)
                    s2.evaluate(f, s0, dec)  # step5b_run scores O0 on the same frame first (warm LP state)
                    base["O3"][key] = float(held_out(f, s0, k5.o_chain(f, s0, dec, 200), held)["success_loaded"])
                vals = []
                for sd in range(5):
                    f, s0, dec, held = fresh(L, idx, raw)
                    r0 = s2.evaluate(f, s0, dec)
                    rng = np.random.default_rng([L, idx, B, sd])
                    st, r, info = R5.search(f, s0, r0, dec, lambda st_, res_, rnd: (s2.random_proposals(f, st_, rng, s2.BATCH), {}))
                    tm["C1"].append(time.perf_counter() - f.t0)
                    ev["C1"].append(info["evaluated"])
                    v = float(held_out(f, st, r, held)["success_loaded"])
                    per_seed[sd][key] = v
                    vals.append(v)
                arm["C1"][key] = float(np.mean(vals))
                f, s0, dec, held = fresh(L, idx, raw)
                r0 = s2.evaluate(f, s0, dec)
                tried = set()

                def rule(st_, res_, rnd):
                    mv = [m for m in s2.m3_proposals(f, st_, res_, dec) if m not in tried][:s2.BATCH]
                    tried.update(mv)
                    return mv, {}
                st, r, info = R5.search(f, s0, r0, dec, rule)
                tm["M3"].append(time.perf_counter() - f.t0)
                ev["M3"].append(info["evaluated"])
                arm["M3"][key] = float(held_out(f, st, r, held)["success_loaded"])
            e = {}
            for m in ("C1", "M3"):
                e[m] = dict(success_K20000=mean(arm[m]), minus_O0=paired(arm[m], base["O0"]),
                            minus_O3_same_pipeline=paired(arm[m], base["O3"]), minus_O3_main_table=paired(arm[m], o3_main),
                            time_median_s=float(np.median(tm[m])), evaluations_mean=float(np.mean(ev[m])),
                            evaluations_median=float(np.median(ev[m])))
            if B == 10:
                e["check_vs_step5b_rows"] = dict(M3=max_diff(arm["M3"], stored(s5b, "M3")),
                                                 **{f"C1_seed{sd}": max_diff(per_seed[sd], stored(s5b, "C1", seed=sd)) for sd in range(5)})
            res[f"B={B}"] = e
            print("part 2, B =", B, flush=True)
    finally:
        R5.B = B0
    res["baselines"] = dict(O0=mean(base["O0"]), O3_same_pipeline=mean(base["O3"]), O3_main_table=mean(o3_main),
                            check=dict(O0=max_diff(base["O0"], stored(s5b, "O0")), O3=max_diff(base["O3"], stored(s5b, "O3"))))
    return res


# 3 ------------------------------------------------------------------------------------------------------------
def part_completion():
    s6b = jl(HERE / "step6b_test_authors.jsonl")
    names = ("O0", "O1", "O2", "B1'", "O3", "M5O3@1s", "B2'-0.2", "B2'")
    T = {m: [] for m in names}
    succ = {m: {} for m in names}
    for L in s2.LOADS:
        q = {}
        for L_, idx, raw in [x for x in frames() if x[0] == L]:
            def put(m, f, st, res, held):
                h = held_out(f, st, res, held)
                T[m].append(np.asarray(h["delay"], float)[f.loaded])
                succ[m][(L, idx)] = float(h["success_loaded"])

            f, s0, dec, held = fresh(L, idx, raw)
            ri, ru = c.compute_rates(f, s0, dec)
            put("O0", f, s0, g4.o0(f, s0, ri, ru, np.zeros(f.n)), held)
            for m, fn in (("O1", g4.o1), ("O2", g4.o2)):
                f, s0, dec, held = fresh(L, idx, raw)
                ri, ru = c.compute_rates(f, s0, dec)
                put(m, f, s0, fn(f, s0, ri, ru, np.zeros(f.n)), held)
            f, s0, dec, held = fresh(L, idx, raw)
            if q.get("q") is None:
                q["q"] = k6.initial_queues(f)
            r, qb, qu, _ = b6.dpp_terms(f, s0, dec, CH["V_eff"], *q["q"])
            q["q"] = (qb, qu)
            put("B1'", f, s0, r, held)
            f, s0, dec, held = fresh(L, idx, raw)
            put("O3", f, s0, k6.o3plus(f, s0, dec, "O3"), held)
            f, s0, dec, held = fresh(L, idx, raw)
            st, r = T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
            put("M5O3@1s", f, st, r, held)
            for m, step in (("B2'-0.2", 0.2), ("B2'", 0.1)):
                f, s0, dec, held = fresh(L, idx, raw)
                put(m, f, s0, b6.greedy_exact(f, s0, dec, o0_of(f, s0, dec), step), held)
        print("part 3, load", L, flush=True)
    out = {}
    D = s2.DEADLINE
    for m in names:
        t = np.concatenate(T[m])
        ok, bad = t[t <= D], t[t > D]
        out[m] = dict(vehicles=int(len(t)), mean_s=float(t.mean()), median_s=float(np.median(t)), p95_s=float(np.percentile(t, 95)),
                      p99_s=float(np.percentile(t, 99)), success=float(100 * len(ok) / len(t)),
                      near_deadline_share_of_successful=float(100 * np.mean((ok > 0.9) & (ok <= D))) if len(ok) else None,
                      failed=int(len(bad)), mean_overrun_of_failed_s=float((bad - D).mean()) if len(bad) else None,
                      median_overrun_of_failed_s=float(np.median(bad - D)) if len(bad) else None,
                      check_vs_step6b_rows=max_diff(succ[m], stored(s6b, m)))
    out["note"] = ("success here is pooled over vehicles; the paper's success is the mean over frames of the per-frame "
                   "share; M5O3@1s stops on wall-clock time")
    return out


# 4 ------------------------------------------------------------------------------------------------------------
def part_e_auth():
    ac = json.load(open(HERE / "additional_checks.json", encoding="utf-8"))
    return dict(source="additional_checks.json (run %s)" % ac["run"], success=ac["E_auth"]["success"], minus_O0=ac["E_auth"]["minus_O0"])


# 5 ------------------------------------------------------------------------------------------------------------
def b2_capped(f, s0, dec, step):
    o0 = o0_of(f, s0, dec)
    k5.STATE["cap"] = o0["energy"]
    try:
        r = b6.greedy_exact(f, s0, dec, o0, step)
    finally:
        k5.STATE["cap"] = None
    assert r["energy"] <= o0["energy"] * (1 + 1e-9) and not r.get("capped")
    return o0, r


def part_energy():
    s6b = jl(HERE / "step6b_test_authors.jsonl")
    pub = {m: {} for m in ("O0", "B2'-0.2 eps0", "B2' eps0")}
    energy = {m: {} for m in pub}
    tm = {m: [] for m in pub}
    for L, idx, raw in frames():
        for m, step in (("B2'-0.2 eps0", 0.2), ("B2' eps0", 0.1)):
            f, s0, dec, held = fresh(L, idx, raw)
            o0, r = b2_capped(f, s0, dec, step)
            tm[m].append(time.perf_counter() - f.t0)
            h = held_out(f, s0, r, held)
            pub[m][(L, idx)], energy[m][(L, idx)] = float(h["success_loaded"]), float(h["energy"])
            h0 = held_out(f, s0, o0, held)
            pub["O0"][(L, idx)], energy["O0"][(L, idx)] = float(h0["success_loaded"]), float(h0["energy"])
    out = dict(published=dict(success_K20000={m: mean(v) for m, v in pub.items()},
                              energy_K20000_mean={m: float(np.mean(list(v.values()))) for m, v in energy.items()},
                              check_O0_vs_step6b_rows=max_diff(pub["O0"], stored(s6b, "O0"))))
    for m, unc in (("B2'-0.2 eps0", "B2'-0.2"), ("B2' eps0", "B2'")):
        out["published"][m] = dict(minus_O0=paired(pub[m], pub["O0"]), minus_uncapped=paired(pub[m], stored(s6b, unc)),
                                   energy_change_vs_O0_pct=100 * float(np.mean([energy[m][k] / energy["O0"][k] - 1 for k in energy[m]])),
                                   time_median_s=float(np.median(tm[m])))
    print("part 5, published frames", flush=True)

    import step6_train as TR
    sim_rows = jl(HERE / "step6b_test_sim.jsonl")
    per = {m: {} for m in ("O0", "B2'-0.2 eps0", "B2' eps0")}
    en = {m: {} for m in per}
    tms = {m: [] for m in per}
    seeds = range(10) if LIMIT is None else range(1)
    for seed, L, slot, raw in TR.slots(seeds):
        if LIMIT is not None and slot >= LIMIT:
            continue
        idx = 1000 * seed + slot
        for m, step in (("B2'-0.2 eps0", 0.2), ("B2' eps0", 0.1)):
            f, s0, dec, held = fresh(L, idx, raw)
            o0, r = b2_capped(f, s0, dec, step)
            tms[m].append(time.perf_counter() - f.t0)
            h, h0 = held_out(f, s0, r, held), held_out(f, s0, o0, held)
            per[m][(seed, L, slot)], en[m][(seed, L, slot)] = float(h["success_loaded"]), float(h["energy"])
            per["O0"][(seed, L, slot)], en["O0"][(seed, L, slot)] = float(h0["success_loaded"]), float(h0["energy"])
    stored_sim = {m: {(r["seed"], r["load"], r["slot"]): r["K20000"]["success_loaded"] for r in sim_rows if r["method"] == m}
                  for m in ("O0", "B2'-0.2", "B2'")}

    def by_seed(d):
        return np.array([np.mean([v for k, v in d.items() if k[0] == sd]) for sd in sorted({k[0] for k in d})]) * 100

    keys = set(per["O0"])
    out["simulator"] = dict(success_K20000={m: float(by_seed(v).mean()) for m, v in per.items()},
                            check_O0_vs_step6b_sim_rows=max_diff(per["O0"], stored_sim["O0"]))
    for m, unc in (("B2'-0.2 eps0", "B2'-0.2"), ("B2' eps0", "B2'")):
        out["simulator"][m] = dict(minus_O0=t_interval(by_seed(per[m]) - by_seed(per["O0"])),
                                   minus_uncapped=t_interval(by_seed(per[m]) - by_seed({k: stored_sim[unc][k] for k in keys})),
                                   energy_change_vs_O0_pct=100 * float(np.mean([en[m][k] / en["O0"][k] - 1 for k in en[m]])),
                                   time_median_s=float(np.median(tms[m])))
    print("part 5, simulator", flush=True)
    return out


# 6 ------------------------------------------------------------------------------------------------------------
def part_scale():
    import step6_c as SC
    rows = jl(A / "step6" / "step6_c_rows.jsonl")
    out = {"stored": {}}
    for N, U, start in sorted({(r["N"], r["U"], r["start"]) for r in rows}):
        R = [r for r in rows if (r["N"], r["U"], r["start"]) == (N, U, start)]
        seeds = sorted({r["seed"] for r in R})
        sv = lambda m: np.array([np.mean([r["K20000"]["success_loaded"] for r in R if r["method"] == m and r["seed"] == sd]) for sd in seeds]) * 100
        out["stored"][f"N{N}_U{U}_{start}"] = {f"{m}-O0": t_interval(sv(m) - sv("O0")) for m in ("O3", "M5O3@1s")}
    out["B2'-0.2"] = {}
    seeds = SC.SEEDS if LIMIT is None else SC.SEEDS[:1]
    for N in (30, 50, 100):
        U = 5
        cfg, scale = SC.config(N, U)
        load = round(0.8 * N, 1)
        succ = {"O0": {}, "B2'-0.2": {}}
        tm = []
        for seed in seeds:
            ep = SC.ScaledEpisode(cfg, seed, load, scale)
            for slot in range(SC.SLOTS if LIMIT is None else LIMIT):
                raw0, _ = ep.frame()
                raw = SC.pad(SC.heuristic_alloc(raw0), U)
                idx = 1000 * seed + slot
                f, s0, dec, held = fresh(40, idx, raw)
                o0 = o0_of(f, s0, dec)
                succ["O0"][(seed, slot)] = float(held_out(f, s0, o0, held)["success_loaded"])
                f, s0, dec, held = fresh(40, idx, raw)
                r = b6.greedy_exact(f, s0, dec, o0_of(f, s0, dec), 0.2)
                tm.append(time.perf_counter() - f.t0)
                succ["B2'-0.2"][(seed, slot)] = float(held_out(f, s0, r, held)["success_loaded"])
        R = [r for r in rows if (r["N"], r["U"], r["start"]) == (N, U, "heuristic")]
        st_o0 = {(r["seed"], r["slot"]): r["K20000"]["success_loaded"] for r in R if r["method"] == "O0"}
        sv = lambda d: np.array([np.mean([v for k, v in d.items() if k[0] == sd]) for sd in sorted({k[0] for k in d})]) * 100
        st_m = {m: {(r["seed"], r["slot"]): r["K20000"]["success_loaded"] for r in R if r["method"] == m} for m in ("O3", "M5O3@1s")}
        ks = set(succ["O0"])
        out["B2'-0.2"][f"N{N}_U{U}"] = dict(
            success_K20000=dict(O0=float(sv(succ["O0"]).mean()), B2p02=float(sv(succ["B2'-0.2"]).mean()),
                                O3_stored=float(sv({k: st_m["O3"][k] for k in ks}).mean()), M5O3_1s_stored=float(sv({k: st_m["M5O3@1s"][k] for k in ks}).mean())),
            B2p02_minus_O0=t_interval(sv(succ["B2'-0.2"]) - sv(succ["O0"])),
            B2p02_minus_M5O3_1s=t_interval(sv(succ["B2'-0.2"]) - sv({k: st_m["M5O3@1s"][k] for k in ks})),
            time_median_s=float(np.median(tm)), time_p95_s=float(np.percentile(tm, 95)),
            check_O0_vs_step6_c_rows=max_diff(succ["O0"], st_o0))
        print("part 6, N =", N, "%.0f s" % sum(tm), flush=True)
    return out


def main():
    s2._block_network()
    t_all = time.perf_counter()
    out = dict(run=time.strftime("%Y-%m-%d %H:%M"), limit=LIMIT, unit="success over loaded vehicles in percent, differences in percentage points")
    timing = {}
    for name, fn in (("K_sensitivity", part_k), ("evaluation_budget", part_budget), ("completion_times", part_completion),
                     ("E_auth_main_table", part_e_auth), ("B2p_energy_cap", part_energy), ("scalability", part_scale)):
        t0 = time.perf_counter()
        out[name] = fn()
        timing[name] = time.perf_counter() - t0
        print(f"{name}: {timing[name]:.0f} s", flush=True)
    out["run_time_s"] = dict(timing, total=time.perf_counter() - t_all)
    name = "exploratory_checks_b.json" if LIMIT is None else "exploratory_checks_b_probe.json"
    json.dump(out, open(HERE / name, "w", encoding="utf-8"), indent=1)
    print("written", name)


if __name__ == "__main__":
    main()
