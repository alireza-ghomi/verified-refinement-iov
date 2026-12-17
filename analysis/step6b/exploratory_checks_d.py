"""Exploratory checks (d): decisions taken at the start of the slot, with the decision time taken from the deadline.

  A. Decomposition of the earlier recount (exploratory_checks_c.py, part 1) for O3: the decisions made for the full
     1-s deadline are rescored with 1 - t_dec (t_dec: stored decision time of the same frame); the loss equals the
     share of loaded vehicles whose completion time lies in (1 - t_dec, 1]. O0 with t_dec = 0 is also given.
  B. Deadline-aware decisions: each method gets a fixed decision-time budget tau, decides with the deadline 1 - tau in
     its own evaluator (K = 200) and is scored with K20000 against the same deadline 1 - tau. O0 (DDPG + reference LP,
     whose own bound of 0.9 s is unchanged) is scored against 1 - tau_O0. tau is the 95th percentile of the stored
     decision time of the method on the same data set; M5O3@T uses tau = T. A second set scales every tau by 0.25 (a
     hypothetical faster processor; not measured). For O3 and B2'(0.2) the decisions made for the full deadline are
     also scored against 1 - tau ("unaware"). Published frames (block bootstrap) and simulator test seeds (t interval
     over seeds).
  C. (--tcap) O3's local search started from O0 and stopped at T_cap in {0.02, ..., 0.10} s after the start of the
     frame set-up (O0's LP included; the time is checked at every scored decision), deciding and scored with the
     deadline 1 - T_cap; O0 scored with 1 - tau_O0 as in B. Also the cost of single steps (rates, LP, one scoring).
Run from any folder; needs paper_code/ and analysis/step4/uavmec/data. Writes exploratory_checks_d.json next to this
file. Usage: exploratory_checks_d.py [--limit k] [--frames-only]
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parent
sys.dont_write_bytecode = True
for p in (HERE, A / "step6", A / "step4", A / "step4" / "uavmec"):
    sys.path.insert(0, str(p))

import numpy as np  # noqa: E402
from scipy.stats import t as tdist  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
FRAMES_ONLY = "--frames-only" in sys.argv
SEED = iter(range(2000, 10000))
FULL = 1.0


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
    return dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], p_two_sided=p,
                seed=seed, frames_below_O0=int((d < -1e-9).sum()))


def by_seed_interval(a, b):
    seeds = sorted({k[0] for k in a})
    d = np.array([np.mean([a[k] - b[k] for k in a if k[0] == sd]) for sd in seeds]) * 100
    out = dict(n_seeds=len(d), mean=float(d.mean()), slots_below_O0=int(sum(a[k] < b[k] - 1e-9 for k in a)))
    if len(d) > 1:
        se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
        out["ci95"] = [float(d.mean() - q * se), float(d.mean() + q * se)]
    return out


class Deadline:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        s2.DEADLINE = self.value

    def __exit__(self, *a):
        s2.DEADLINE = FULL


def fresh(L, idx, raw):
    t0 = time.perf_counter()
    f = k5.frame_of(L, idx, raw)
    f.t0 = t0
    return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)


def o0_of(f, st, ch):
    ri, ru = c.compute_rates(f, st, ch)
    return g4.o0(f, st, ri, ru, np.zeros(f.n))


def held_delay(f, st, res, held):
    saved = dict(k5.STATE)
    k5.STATE.update(track=None, cap=None, deadline=None)
    out = np.asarray(g4.frozen(f, st, res, held)["delay"], float)[f.loaded]
    k5.STATE.update(saved)
    return out


def decide(name, f, s0, dec, held, T=None):
    if name == "O0":
        return s0, o0_of(f, s0, dec)
    if name == "O3":
        return s0, k6.o3plus(f, s0, dec, "O3")
    if name == "B2'-0.2":
        return s0, b6.greedy_exact(f, s0, dec, o0_of(f, s0, dec), 0.2)
    if name == "M5O3":
        return T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3", T=T)
    raise ValueError(name)


def tau_table(rows):
    p95 = lambda m: float(np.percentile([r["time_s"] for r in rows if r["method"] == m], 95))
    base = {"O0": p95("O0"), "O3": p95("O3"), "B2'-0.2": p95("B2'-0.2")}
    cfg = [("O3", "O3", base["O3"], None, base["O0"]), ("B2'(0.2)", "B2'-0.2", base["B2'-0.2"], None, base["O0"]),
           ("M5O3@0.3", "M5O3", 0.3, 0.3, base["O0"]), ("M5O3@0.5", "M5O3", 0.5, 0.5, base["O0"]),
           ("O3, tau x 0.25", "O3", 0.25 * base["O3"], None, 0.25 * base["O0"]),
           ("B2'(0.2), tau x 0.25", "B2'-0.2", 0.25 * base["B2'-0.2"], None, 0.25 * base["O0"])]
    return base, cfg


def run_slot(key, L, idx, raw, cfg, store):
    """One frame or slot: O0 delays once, then every configuration decided and scored with its own deadline."""
    f, s0, dec, held = fresh(L, idx, raw)
    d0 = held_delay(f, s0, o0_of(f, s0, dec), held)
    for tau0 in sorted({c_[4] for c_ in cfg}):
        store.setdefault(("O0", tau0), {})[key] = float((d0 <= FULL - tau0).mean())
    full_dec = {}
    for name, method, tau, T, tau0 in cfg:
        with Deadline(FULL - tau):
            f, s0, dec, held = fresh(L, idx, raw)
            st, res = decide(method, f, s0, dec, held, T)
            t = time.perf_counter() - f.t0
            d = held_delay(f, st, res, held)
        store.setdefault((name, "aware"), {})[key] = float((d <= FULL - tau).mean())
        store.setdefault((name, "time"), []).append(t)
        if method in ("O3", "B2'-0.2"):
            if method not in full_dec:
                f, s0, dec, held = fresh(L, idx, raw)
                st, res = decide(method, f, s0, dec, held)
                full_dec[method] = held_delay(f, st, res, held)
            store.setdefault((name, "unaware"), {})[key] = float((full_dec[method] <= FULL - tau).mean())


def summarize(store, cfg, pair):
    out = {}
    for name, method, tau, T, tau0 in cfg:
        o0 = store[("O0", tau0)]
        e = dict(tau_s=tau, tau_O0_s=tau0, O0_success=100 * float(np.mean(list(o0.values()))),
                 success=100 * float(np.mean(list(store[(name, "aware")].values()))),
                 minus_O0=pair(store[(name, "aware")], o0),
                 decision_time_p95_s=float(np.percentile(store[(name, "time")], 95)),
                 decision_time_median_s=float(np.median(store[(name, "time")])))
        if (name, "unaware") in store:
            e["unaware_success"] = 100 * float(np.mean(list(store[(name, "unaware")].values())))
            e["unaware_minus_O0"] = pair(store[(name, "unaware")], o0)
        out[name] = e
    return out


def part_a(s6b):
    t_dec = {(r["load"], r["frame"]): r["time_s"] for r in s6b if r["method"] == "O3"}
    full, cut, band, o0_full = {}, {}, {}, {}
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            f, s0, dec, held = fresh(L, idx, before[idx])
            d = held_delay(f, s0, k6.o3plus(f, s0, dec, "O3"), held)
            t = t_dec[(L, idx)]
            full[(L, idx)] = float((d <= FULL).mean())
            cut[(L, idx)] = float((d <= FULL - t).mean())
            band[(L, idx)] = float(((d > FULL - t) & (d <= FULL)).mean())
            f, s0, dec, held = fresh(L, idx, before[idx])
            o0_full[(L, idx)] = float((held_delay(f, s0, o0_of(f, s0, dec), held) <= FULL).mean())
    m = lambda s: 100 * float(np.mean(list(s.values())))
    return dict(O3_success_full_deadline=m(full), O3_success_deadline_minus_t_dec=m(cut),
                O3_share_in_band_1_minus_t_to_1=m(band), O3_loss=m(full) - m(cut),
                identity_max_abs_error=float(max(abs(full[k] - cut[k] - band[k]) for k in full)),
                O0_success_t_dec_0=m(o0_full),
                how_t_dec_was_applied="the deadline of every loaded vehicle, local processing included, is 1 - t_dec; "
                                      "t_dec is the stored decision time of the same frame")


CAPS = (0.02, 0.03, 0.04, 0.06, 0.08, 0.10)


class Counter:
    """Counts scored candidate decisions while active."""
    def __init__(self):
        self.n, self.inner = 0, None

    def __enter__(self):
        self.inner = k5.score
        def counted(*a, **kw):
            self.n += 1
            return self.inner(*a, **kw)
        k5.score = g4.score = counted
        return self

    def __exit__(self, *a):
        k5.score = g4.score = self.inner


def o3_from_o0_capped(f, s0, dec, cap):
    """O3's local search started from O0, stopped at `cap` seconds after f.t0 (O0's LP included); the time is
    checked at every scored decision, as in step6_test.m5_cut. Returns the best decision recorded by `cap`."""
    tr = k5.start_tracking(f.t0)
    k5.STATE["deadline"] = cap
    with Counter() as cnt:
        try:
            k5.o3_search(f, s0, o0_of(f, s0, dec), 200)
        except k5.Deadline:
            pass
    k5.stop_tracking()
    t = time.perf_counter() - f.t0
    snap = k5.at_time(tr["snaps"], cap)
    if snap is None:
        k5.STATE.update(track=None, deadline=None)
        snap = (s0, o0_of(f, s0, dec))
    return snap, t, max(cnt.n - 1, 0)


def part_c(rows, slots, pair):
    tau0 = float(np.percentile([r["time_s"] for r in rows if r["method"] == "O0"], 95))
    o0, succ, n_eval, times = {}, {cap: {} for cap in CAPS}, {cap: [] for cap in CAPS}, {cap: [] for cap in CAPS}
    for L, idx, raw, key in slots:
        f, s0, dec, held = fresh(L, idx, raw)
        o0[key] = float((held_delay(f, s0, o0_of(f, s0, dec), held) <= FULL - tau0).mean())
        for cap in CAPS:
            with Deadline(FULL - cap):
                f, s0, dec, held = fresh(L, idx, raw)
                (st, res), t, n = o3_from_o0_capped(f, s0, dec, cap)
                d = held_delay(f, st, res, held)
            succ[cap][key] = float((d <= FULL - cap).mean())
            n_eval[cap].append(n)
            times[cap].append(t)
    out = dict(tau_O0_s=tau0, O0_success=100 * float(np.mean(list(o0.values()))))
    for cap in CAPS:
        out[f"T_cap={cap}"] = dict(success=100 * float(np.mean(list(succ[cap].values()))), minus_O0=pair(succ[cap], o0),
                                   evaluations_median=float(np.median(n_eval[cap])), decision_time_p95_s=float(np.percentile(times[cap], 95)))
    return out


def timing_probe():
    """Cost of single steps on the published frames: rate estimation over K = 200 draws, O0's LP, and one scoring of a
    decision by the exact FIFO evaluator (the unit of O3's search, whose rates are fixed)."""
    import os
    t_rates, t_lp, t_score = [], [], []
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            f, s0, dec, held = fresh(L, idx, before[idx])
            t0 = time.perf_counter()
            ri, ru = c.compute_rates(f, s0, dec)
            t1 = time.perf_counter()
            r = g4.o0(f, s0, ri, ru, np.zeros(f.n))
            t2 = time.perf_counter()
            for _ in range(20):
                k5.score(f, s0, ri, ru, r["rs"], *r["frac"])
            t3 = time.perf_counter()
            t_rates.append(t1 - t0)
            t_lp.append(t2 - t1)
            t_score.append((t3 - t2) / 20)
    med = lambda v: float(np.median(v))
    threads = {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
    try:
        from threadpoolctl import threadpool_info
        pools = [dict(api=p.get("internal_api"), threads=p.get("num_threads")) for p in threadpool_info()]
    except ImportError:
        pools = None
    return dict(logical_cpus=os.cpu_count(), thread_env=threads, blas_pools=pools, process="one process, candidates scored one after another",
                rates_K200_median_s=med(t_rates), o0_lp_median_s=med(t_lp), one_fifo_scoring_median_s=med(t_score))


def main_tcap():
    s2._block_network()
    t_all = time.perf_counter()
    name = "exploratory_checks_d.json" if LIMIT is None else "exploratory_checks_d_probe.json"
    path = HERE / name
    out = json.load(open(path, encoding="utf-8")) if path.exists() else {}
    s6b, sim_rows = jl(HERE / "step6b_test_authors.jsonl"), jl(HERE / "step6b_test_sim.jsonl")
    out["C_timing_probe"] = timing_probe()

    def pub():
        for L in s2.LOADS:
            before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
            for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
                yield L, idx, before[idx], (L, idx)
    out["C_capped_O3_from_O0_published"] = part_c(s6b, pub(), paired)
    print("part C, frames", flush=True)
    if not FRAMES_ONLY:
        import step6_train as TR

        def sim():
            for seed, L, slot, raw in TR.slots(range(10) if LIMIT is None else range(1)):
                if LIMIT is None or slot < LIMIT:
                    yield L, 1000 * seed + slot, raw, (seed, L, slot)
        out["C_capped_O3_from_O0_simulator"] = part_c(sim_rows, sim(), by_seed_interval)
    out["C_run"] = dict(run=time.strftime("%Y-%m-%d %H:%M"), run_time_s=time.perf_counter() - t_all)
    json.dump(out, open(path, "w", encoding="utf-8"), indent=1)
    print("written", name, "%.0f s" % (time.perf_counter() - t_all))


def main():
    if "--tcap" in sys.argv:
        return main_tcap()
    s2._block_network()
    t_all = time.perf_counter()
    s6b, sim_rows = jl(HERE / "step6b_test_authors.jsonl"), jl(HERE / "step6b_test_sim.jsonl")
    out = dict(run=time.strftime("%Y-%m-%d %H:%M"), limit=LIMIT, unit="success over loaded vehicles in percent, differences in pp")
    out["A_decomposition"] = part_a(s6b)
    print("part A", flush=True)
    base, cfg = tau_table(s6b)
    store = {}
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            run_slot((L, idx), L, idx, before[idx], cfg, store)
        print("frames, load", L, flush=True)
    out["B_published_frames"] = dict(tau_p95_stored_s=base, results=summarize(store, cfg, paired))
    out["run_time_frames_s"] = time.perf_counter() - t_all
    if not FRAMES_ONLY:
        import step6_train as TR
        base_s, cfg_s = tau_table(sim_rows)
        store = {}
        for seed, L, slot, raw in TR.slots(range(10) if LIMIT is None else range(1)):
            if LIMIT is not None and slot >= LIMIT:
                continue
            run_slot((seed, L, slot), L, 1000 * seed + slot, raw, cfg_s, store)
            if slot == 19:
                print("simulator, seed", seed, "load", L, flush=True)
        out["B_simulator"] = dict(tau_p95_stored_s=base_s, results=summarize(store, cfg_s, by_seed_interval))
    out["run_time_s"] = time.perf_counter() - t_all
    name = "exploratory_checks_d.json" if LIMIT is None else "exploratory_checks_d_probe.json"
    json.dump(out, open(HERE / name, "w", encoding="utf-8"), indent=1)
    print("written", name, "%.0f s" % out["run_time_s"])


if __name__ == "__main__":
    main()
