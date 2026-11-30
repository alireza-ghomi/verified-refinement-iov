"""Exploratory checks (c), from the stored frames and simulator rows; no LLM or network call.

  1. Decision time taken from the deadline: on the 100 published frames, O0, O3, B2'(0.2), B2'(0.1) and M5O3@1s are
     recomputed (checked against the stored rows) and a vehicle succeeds if T_m <= 1 - t_dec under K20000, with t_dec
     the stored decision time of that method in that frame (for O0 the LP time). Differences to O0 with its own t_dec
     and to O0 with t_dec = 0.
  2. C1 (seeds 0-4) and M3 with every candidate scored by the full O3 chain, budget 30 (M3 is M5O3_B30 of
     step5_a.py; C1 uses random proposals in the same search). K20000 success, differences to O0, O3 and C1 - M3.
  3. Results per load (published frames and simulator), from the stored rows.
  4. Frames below O0 under E_auth for the methods of the main table, and the largest drop.
  5. Rate perturbation (+-10%, +-20%; one uniform factor per link and frame, as exploratory_checks_a.py): O3, B2'(0.2)
     and M5O3@1s against O0 decided with the same perturbed rates, and against unperturbed O0.
  6. Decision time per K of the verifier (O0, O3, B2'(0.2), M5O3@1s), measured up to the decision and excluding the
     held-out scoring.
  7. Completion times of O0 and B1' on the published frames: shares of vehicles per delay band and mean offloading
     shares.
Paired intervals on the published frames: circular block bootstrap (blocks of 5 frames within each load, 10000
resamples), seed given in each entry; simulator: per-seed means. Needs paper_code/ and analysis/step4/uavmec/data.
Usage: exploratory_checks_c.py [--limit k]   (k frames per load; writes exploratory_checks_c_probe.json)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parent
sys.dont_write_bytecode = True
for p in (HERE, A / "step6", A / "step5", A / "step4", A / "step4" / "uavmec"):
    sys.path.insert(0, str(p))

import numpy as np  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402
import step4_a as S4A  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
CH = json.load(open(HERE / "step6b_choice.json", encoding="utf-8"))
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
SEED = iter(range(1000, 10000))
MAIN = ["O0", "O1", "O2", "B1'", "B2 (naive)", "O3", "M5O3@1s", "B2'-0.2", "B2'"]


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
    p = 1.0 if np.allclose(d, 0) else float(wilcoxon(d).pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], p_two_sided=p, seed=seed)


def mean(s):
    return 100 * float(np.mean(list(s.values())))


def frames():
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            yield L, idx, before[idx]


def fresh(L, idx, raw, draws=None, factors=None):
    t0 = time.perf_counter()
    f = k5.frame_of(L, idx, raw)
    f.t0 = t0
    dec = c.ErgChannel(f, +1) if draws is None else c.ErgChannel(f, +1, draws)
    if factors is not None:
        dec.factors = factors(f)
    return f, s2.state_from_raw(raw), dec, c.ErgChannel(f, +1, g4.BIG_DRAWS)


def o0_of(f, st, ch):
    ri, ru = c.compute_rates(f, st, ch)
    return g4.o0(f, st, ri, ru, np.zeros(f.n))


def held_out(f, st, res, held):
    saved = dict(k5.STATE)
    k5.STATE.update(track=None, cap=None, deadline=None)
    out = g4.frozen(f, st, res, held)
    k5.STATE.update(saved)
    return out


def stored(rows, method, ev="K20000", field="success_loaded"):
    return {(r["load"], r["frame"]): (r[ev][field] if ev else r[field]) for r in rows if r["method"] == method}


def max_diff(a, b):
    ks = set(a) & set(b)
    return float(max(abs(a[k] - b[k]) for k in ks)) if ks else None


def decide(name, f, s0, dec, held):
    if name == "O0":
        return s0, o0_of(f, s0, dec)
    if name == "O3":
        return s0, k6.o3plus(f, s0, dec, "O3")
    if name in ("B2'-0.2", "B2'"):
        return s0, b6.greedy_exact(f, s0, dec, o0_of(f, s0, dec), 0.2 if name == "B2'-0.2" else 0.1)
    if name == "M5O3@1s":
        return T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
    raise ValueError(name)


# 1 ------------------------------------------------------------------------------------------------------------
def part_deadline(s6b):
    names = ("O0", "O3", "B2'-0.2", "B2'", "M5O3@1s")
    t_dec = {m: stored(s6b, m, ev=None, field="time_s") for m in names}
    succ, base, check = {m: {} for m in names}, {}, {m: {} for m in names}
    for L, idx, raw in frames():
        for m in names:
            f, s0, dec, held = fresh(L, idx, raw)
            st, res = decide(m, f, s0, dec, held)
            h = held_out(f, st, res, held)
            delay = np.asarray(h["delay"], float)[f.loaded]
            check[m][(L, idx)] = float(h["success_loaded"])
            succ[m][(L, idx)] = float((delay <= s2.DEADLINE - t_dec[m][(L, idx)]).mean())
            if m == "O0":
                base[(L, idx)] = float((delay <= s2.DEADLINE).mean())
    out = dict(success={m: mean(v) for m, v in succ.items()}, O0_with_zero_time=mean(base),
               t_dec_median_s={m: float(np.median(list(v.values()))) for m, v in t_dec.items()},
               check_vs_step6b_rows={m: max_diff(check[m], stored(s6b, m)) for m in names})
    for m in names[1:]:
        out[m] = dict(minus_O0_own_time=paired(succ[m], succ["O0"]), minus_O0_zero_time=paired(succ[m], base))
    print("part 1", flush=True)
    return out


# 2 ------------------------------------------------------------------------------------------------------------
def c1_full_chain(f, s0, r0, dec, seed):
    res = s2.evaluate(f, s0, dec, "o3")
    rng = np.random.default_rng([f.load, f.idx, 30, seed])
    st, res, info, _ = s2.verified_search(f, s0, res, 30, dec, "o3", rng)
    if s2.better(r0, res):
        st, res = s0, dict(r0)
    return st, res


def part_full_chain(s6b):
    s5a = jl(A / "step5" / "step5_a_rows.jsonl")
    arms = {"M3 (= M5O3_B30)": {}, "C1": {}}
    per_seed = {sd: {} for sd in range(5)}
    tm = {"M3 (= M5O3_B30)": [], "C1": []}
    for L, idx, raw in frames():
        key = (L, idx)
        f, s0, dec, held = fresh(L, idx, raw)
        r0 = s2.evaluate(f, s0, dec)
        st, res, _ = S4A.run_m5o3(f, s0, r0, dec, 30, "o3")
        tm["M3 (= M5O3_B30)"].append(time.perf_counter() - f.t0)
        arms["M3 (= M5O3_B30)"][key] = float(held_out(f, st, res, held)["success_loaded"])
        vals = []
        for sd in range(5):
            f, s0, dec, held = fresh(L, idx, raw)
            r0 = s2.evaluate(f, s0, dec)
            st, res = c1_full_chain(f, s0, r0, dec, sd)
            tm["C1"].append(time.perf_counter() - f.t0)
            v = float(held_out(f, st, res, held)["success_loaded"])
            per_seed[sd][key] = v
            vals.append(v)
        arms["C1"][key] = float(np.mean(vals))
        if idx == (s2.N_FRAMES if LIMIT is None else LIMIT) - 1:
            print("part 2, load", L, flush=True)
    o0, o3 = stored(s6b, "O0"), stored(s6b, "O3")
    out = dict(check_M3_vs_step5_a_M5O3_B30=max_diff(arms["M3 (= M5O3_B30)"], stored(s5a, "M5O3_B30")),
               C1_per_seed_success={sd: mean(v) for sd, v in per_seed.items()})
    for m, v in arms.items():
        out[m] = dict(success=mean(v), minus_O0=paired(v, o0), minus_O3=paired(v, o3), time_median_s=float(np.median(tm[m])))
    out["C1 - M3"] = paired(arms["C1"], arms["M3 (= M5O3_B30)"])
    return out


# 3, 4 ---------------------------------------------------------------------------------------------------------
def part_stored(s6b, sim):
    names = ("O0", "O3", "M5O3@1s", "B2'-0.2", "B2'")
    per_load = {"published": {}, "simulator": {}}
    for L in s2.LOADS:
        o0 = {k: v for k, v in stored(s6b, "O0").items() if k[0] == L}
        e = {"O0": mean(o0)}
        for m in names[1:]:
            v = {k: x for k, x in stored(s6b, m).items() if k[0] == L}
            e[m] = dict(success=mean(v), minus_O0=mean(v) - mean(o0))
        per_load["published"][L] = e
        seeds = sorted({r["seed"] for r in sim})
        sv = lambda m: np.array([np.mean([r["K20000"]["success_loaded"] for r in sim if r["method"] == m and r["seed"] == sd and r["load"] == L])
                                 for sd in seeds]) * 100
        e = {"O0": float(sv("O0").mean())}
        for m in names[1:]:
            d = sv(m) - sv("O0")
            se = d.std(ddof=1) / np.sqrt(len(d))
            e[m] = dict(success=float(sv(m).mean()), minus_O0=float(d.mean()), ci95=[float(d.mean() - 2.262 * se), float(d.mean() + 2.262 * se)])
        per_load["simulator"][L] = e
    below = {}
    ea0 = stored(s6b, "O0", "E_auth")
    for m in MAIN[1:]:
        ea = stored(s6b, m, "E_auth")
        d = np.array([ea[k] - ea0[k] for k in sorted(ea)]) * 100
        below[m] = dict(frames_below_O0=int((d < -1e-9).sum()), frames_equal=int((np.abs(d) <= 1e-9).sum()),
                        largest_drop_pp=float(d.min()), mean_drop_when_below_pp=float(d[d < -1e-9].mean()) if (d < -1e-9).any() else 0.0)
    return per_load, below


# 5 ------------------------------------------------------------------------------------------------------------
def part_rate_errors():
    _erg = c.erg_rates

    def erg_rates(f, st, channel):
        ri, ru = _erg(f, st, channel)
        fac = getattr(channel, "factors", None)
        return (ri, ru) if fac is None else (ri * fac[0], ru * fac[1])

    c.erg_rates = erg_rates
    out = {}
    try:
        for a in (0.1, 0.2):
            def factors(f, a=a):
                rng = np.random.default_rng([int(round(100 * a)), f.load, f.idx])
                return rng.uniform(1 - a, 1 + a, f.n), rng.uniform(1 - a, 1 + a, (f.n, s2.N_UAV))
            rows = {m: {} for m in ("O0 unperturbed", "O0 perturbed", "O3", "B2'-0.2", "M5O3@1s")}
            for L, idx, raw in frames():
                f, s0, dec, held = fresh(L, idx, raw, factors=factors)
                rows["O0 unperturbed"][(L, idx)] = float(held_out(f, s0, o0_of(f, s0, c.ErgChannel(f, +1)), held)["success_loaded"])
                rows["O0 perturbed"][(L, idx)] = float(held_out(f, s0, o0_of(f, s0, dec), held)["success_loaded"])
                for m in ("O3", "B2'-0.2", "M5O3@1s"):
                    f, s0, dec, held = fresh(L, idx, raw, factors=factors)
                    st, res = decide(m, f, s0, dec, held)
                    rows[m][(L, idx)] = float(held_out(f, st, res, held)["success_loaded"])
            e = dict(success={m: mean(v) for m, v in rows.items()})
            for m in ("O3", "B2'-0.2", "M5O3@1s"):
                e[m] = dict(minus_O0_perturbed=paired(rows[m], rows["O0 perturbed"]), minus_O0_unperturbed=paired(rows[m], rows["O0 unperturbed"]))
            out[f"a={a}"] = e
            print("part 5, a =", a, flush=True)
    finally:
        c.erg_rates = _erg
    out["perturbation"] = ("one factor per V2I link (vehicle) and per V2U link (vehicle, UAV), drawn independently and "
                           "uniformly from [1 - a, 1 + a] for each frame, seed [100 a, load, frame], the same for all methods")
    return out


# 6 ------------------------------------------------------------------------------------------------------------
def part_k_times():
    out = {}
    for K in (50, 100, 200, 500, 1000):
        draws = c.make_draws(K, c.DRAW_SEED)
        tm = {m: [] for m in ("O0", "O3", "B2'-0.2", "M5O3@1s")}
        for L, idx, raw in frames():
            for m in tm:
                f, s0, dec, held = fresh(L, idx, raw, draws=draws)
                decide(m, f, s0, dec, held)
                tm[m].append(time.perf_counter() - f.t0)
        out[f"K={K}"] = {m: dict(median_s=float(np.median(v)), p95_s=float(np.percentile(v, 95))) for m, v in tm.items()}
        print("part 6, K =", K, flush=True)
    out["note"] = "time from the start of the frame set-up to the decision, excluding the held-out scoring"
    return out


# 7 ------------------------------------------------------------------------------------------------------------
def part_b1(s6b):
    T, shares, succ = {"O0": [], "B1'": []}, {"O0": [], "B1'": []}, {"O0": {}, "B1'": {}}
    for L in s2.LOADS:
        q = {}
        for L_, idx, raw in [x for x in frames() if x[0] == L]:
            f, s0, dec, held = fresh(L, idx, raw)
            r = o0_of(f, s0, dec)
            f2, s02, dec2, held2 = fresh(L, idx, raw)
            if q.get("q") is None:
                q["q"] = k6.initial_queues(f2)
            rb, qb, qu, _ = b6.dpp_terms(f2, s02, dec2, CH["V_eff"], *q["q"])
            q["q"] = (qb, qu)
            for m, ff, st, res, hh in (("O0", f, s0, r, held), ("B1'", f2, s02, rb, held2)):
                h = held_out(ff, st, res, hh)
                T[m].append(np.asarray(h["delay"], float)[ff.loaded])
                g_l, g_i, g_u, _ = res["frac"]
                shares[m].append([float(g_l[ff.loaded].mean()), float(g_i[ff.loaded].mean()), float(g_u[ff.loaded].sum(1).mean())])
                succ[m][(L, idx)] = float(h["success_loaded"])
    bands = [(0, 0.5), (0.5, 0.8), (0.8, 0.9), (0.9, 1.0), (1.0, np.inf)]
    out = {}
    for m in T:
        t = np.concatenate(T[m])
        out[m] = dict(vehicles=int(len(t)), share_by_band_pct={f"{lo}-{hi}": float(100 * ((t > lo) & (t <= hi)).mean()) for lo, hi in bands},
                      near_deadline_share_of_successful=float(100 * ((t > 0.9) & (t <= 1.0)).sum() / (t <= 1.0).sum()),
                      mean_shares_local_bs_uav=[float(x) for x in np.mean(shares[m], axis=0)],
                      check_vs_step6b_rows=max_diff(succ[m], stored(s6b, m)))
    d = np.concatenate([b - a for a, b in zip(T["O0"], T["B1'"])])
    out["B1' - O0 per vehicle"] = dict(mean_s=float(d.mean()), share_changed=float(100 * (np.abs(d) > 1e-9).mean()),
                                       share_earlier=float(100 * (d < -1e-9).mean()), share_later=float(100 * (d > 1e-9).mean()))
    return out


def main():
    s2._block_network()
    t_all = time.perf_counter()
    s6b, sim = jl(HERE / "step6b_test_authors.jsonl"), jl(HERE / "step6b_test_sim.jsonl")
    out = dict(run=time.strftime("%Y-%m-%d %H:%M"), limit=LIMIT, unit="success over loaded vehicles in percent, differences in pp")
    timing = {}
    for name, fn in (("deadline_minus_decision_time", lambda: part_deadline(s6b)), ("full_chain_scoring_B30", lambda: part_full_chain(s6b)),
                     ("per_load_and_E_auth", lambda: part_stored(s6b, sim)), ("rate_perturbation", part_rate_errors),
                     ("decision_time_per_K", part_k_times), ("B1p_completion_times", lambda: part_b1(s6b))):
        t0 = time.perf_counter()
        r = fn()
        if name == "per_load_and_E_auth":
            out["per_load"], out["E_auth_frames_below_O0"] = r
        else:
            out[name] = r
        timing[name] = time.perf_counter() - t0
        print(f"{name}: {timing[name]:.0f} s", flush=True)
    out["run_time_s"] = dict(timing, total=time.perf_counter() - t_all)
    name = "exploratory_checks_c.json" if LIMIT is None else "exploratory_checks_c_probe.json"
    json.dump(out, open(HERE / name, "w", encoding="utf-8"), indent=1)
    print("written", name)


if __name__ == "__main__":
    main()
