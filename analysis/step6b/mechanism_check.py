"""Mechanism check: the same searches with a different acceptance evaluator.

O3 (local search of step6_common, budget 200, started from the best of O0, O1 and O2 under the exact evaluator) and
B2' (0.2 grid, started from O0) are run unchanged; only the function that scores a candidate during the search is
replaced:
  (a) "LP":        completion time as in the LP of the reference work, with its fixed queue estimates (f.qi, f.qu):
                   T_m = max(g_l D c / f_loc, g_i (D / R_i + D c / f_BS) + Qi_m, sum_u g_u (D / R_u + D c / f_UAV) + Qu_m),
                   the queue terms entering for every vehicle with a task, as in the LP's constraints.
  (b) "no order":  every server finishes all work it receives before any result is returned:
                   T on branch s = a_m + (all work arriving at s) c / f_s, with a_m the transmission time of vehicle m.
  (c) "FIFO":      the exact FIFO evaluator (the published O3 and B2' (0.2); checked against the stored rows).
Failures and J are computed from these completion times with the usual rule (failures, then J); energy is unchanged.
The failed-first move order of both searches uses the delays of the same evaluator ("own order"); for (a) and (b) the
searches are also run with the move order taken from the exact evaluator ("exact order"), so that only the acceptance
decision differs. The final decision is scored with K20000 (and E_auth on the published frames).
Published frames: paired block bootstrap (blocks of 5 frames within each load, 10000 resamples); simulator: the 10
test seeds of step6b (t interval over seeds). Needs paper_code/ and analysis/step4/uavmec/data.
Usage: mechanism_check.py [--limit k] [--frames-only]   (k frames per load and slots per seed; writes *_probe.json)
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

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
FRAMES_ONLY = "--frames-only" in sys.argv
CYC = s2.CYCLES_PER_BIT * 1e6
EXACT = k5.score
VARIANTS = ("LP own order", "LP exact order", "no order own order", "no order exact order", "FIFO")
SEED = iter(range(700, 10000))


def completion(f, ri, ru, g_l, g_i, g_u, model):
    d = f.d
    t_loc = d * g_l * CYC / s2.F_LOCAL
    tr_i = np.where(g_i > 0, d * g_i / np.where(ri > 0, ri, 1e-10), 0.0)
    tr_u = np.where(g_u > 0, (d[:, None] * g_u) / np.where(ru > 0, ru, 1e-10), 0.0)
    if model == "LP":
        t_i = tr_i + d * g_i * CYC / s2.F_BS + np.where(d > 0, f.qi, 0.0)
        t_u = (tr_u + d[:, None] * g_u * CYC / s2.F_UAV).sum(1) + np.where(d > 0, f.qu, 0.0)
    else:
        w_bs = float((d * g_i).sum()) * CYC / s2.F_BS
        w_u = (d[:, None] * g_u).sum(0) * CYC / s2.F_UAV
        t_i = np.where(g_i > 0, tr_i + w_bs, 0.0)
        t_u = np.where(g_u > 0, tr_u + w_u[None, :], 0.0).max(1)
    return np.maximum.reduce([t_loc, t_i, t_u])


def surrogate(model, exact_order):
    def score(f, st, ri, ru, rs, g_l, g_i, g_u, h):
        r = EXACT(f, st, ri, ru, rs, g_l, g_i, g_u, h)
        if r.get("capped"):
            return r
        assert not np.any(np.asarray(rs) > 0) and not np.any(np.asarray(h) > 0)
        delay = completion(f, ri, ru, g_l, g_i, g_u, model)
        viol = float(np.maximum(0.0, delay - s2.DEADLINE).sum())
        out = dict(r, failed=int((delay[f.loaded] > s2.DEADLINE).sum()), success_loaded=float((delay[f.loaded] <= s2.DEADLINE).mean()),
                   total_delay=float(delay.sum()), violation=viol, J=float(delay.sum()) + 0.001 * r["energy"] + 5 * viol)
        if not exact_order:
            out["delay"] = delay
        return out
    return score


class Scoring:
    def __init__(self, fn):
        self.fn = fn

    def __enter__(self):
        k5.score, g4.score = self.fn, self.fn

    def __exit__(self, *a):
        k5.score, g4.score = EXACT, EXACT


def fresh(L, idx, raw):
    t0 = time.perf_counter()
    f = k5.frame_of(L, idx, raw)
    f.t0 = t0
    return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)


def rescore(fn, f, st, res):
    ri, ru = res["rates"]
    return fn(f, st, ri, ru, res["rs"], *res["frac"])


def run_slot(L, idx, raw, out, authors):
    def put(name, f, st, res):
        h = g4.frozen(f, st, res, held)
        out.setdefault(name, {})[key] = dict(K20000=float(h["success_loaded"]), time=time.perf_counter() - f.t0, energy=float(h["energy"]))
        if authors:
            out[name][key]["E_auth"] = float(g4.frozen(f, st, res, f.true)["success_loaded"])

    key = (L, idx)
    f, s0, dec, held = fresh(L, idx, raw)
    ri, ru = c.compute_rates(f, s0, dec)
    put("O0", f, s0, g4.o0(f, s0, ri, ru, np.zeros(f.n)))
    for v in VARIANTS:
        fn = EXACT if v == "FIFO" else surrogate(v.split(" own")[0].split(" exact")[0], "exact order" in v)
        f, s0, dec, held = fresh(L, idx, raw)
        start = k6.o_start(f, s0, dec)
        with Scoring(fn):
            res, _ = k6.local_search(f, s0, rescore(fn, f, s0, start), k6.BUDGET)
        put(f"O3 [{v}]", f, s0, res)
        f, s0, dec, held = fresh(L, idx, raw)
        ri, ru = c.compute_rates(f, s0, dec)
        o0 = g4.o0(f, s0, ri, ru, np.zeros(f.n))
        with Scoring(fn):
            res = b6.greedy_exact(f, s0, dec, rescore(fn, f, s0, o0), 0.2)
        put(f"B2'(0.2) [{v}]", f, s0, res)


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


def summarize_frames(out, s6b):
    res = {}
    for ev in ("K20000", "E_auth"):
        base = {k: v[ev] for k, v in out["O0"].items()}
        e = {"O0": 100 * float(np.mean(list(base.values())))}
        for m, rows in out.items():
            if m == "O0":
                continue
            a = {k: v[ev] for k, v in rows.items()}
            keys = sorted(a)
            d = np.array([a[k] - base[k] for k in keys]) * 100
            seed = next(SEED)
            bm = boot(keys, d, seed)
            p = 1.0 if np.allclose(d, 0) else float(wilcoxon(d).pvalue)
            e[m] = dict(success=100 * float(np.mean(list(a.values()))), minus_O0=float(d.mean()),
                        ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], p_two_sided=p, seed=seed,
                        frames_below_O0=int((d < -1e-9).sum()))
        res[ev] = e
    res["time_median_s"] = {m: float(np.median([v["time"] for v in rows.values()])) for m, rows in out.items()}
    res["energy_mean_K20000"] = {m: float(np.mean([v["energy"] for v in rows.values()])) for m, rows in out.items()}
    chk = {}
    for name, stored in (("O3 [FIFO]", "O3"), ("B2'(0.2) [FIFO]", "B2'-0.2"), ("O0", "O0")):
        st = {(r["load"], r["frame"]): r["K20000"]["success_loaded"] for r in s6b if r["method"] == stored}
        chk[name] = float(max(abs(out[name][k]["K20000"] - st[k]) for k in out[name]))
    res["check_vs_step6b_rows_max_abs_diff"] = chk
    return res


def summarize_sim(out, sim_rows):
    def by_seed(rows):
        seeds = sorted({k[0] for k in rows})
        return np.array([np.mean([v["K20000"] for k, v in rows.items() if k[0] == sd]) for sd in seeds]) * 100
    base = by_seed(out["O0"])
    res = {"O0": float(base.mean())}
    for m, rows in out.items():
        if m == "O0":
            continue
        d = by_seed(rows) - base
        e = dict(success=float(by_seed(rows).mean()), minus_O0=float(d.mean()))
        if len(d) > 1:
            se, q = d.std(ddof=1) / np.sqrt(len(d)), tdist.ppf(0.975, len(d) - 1)
            e["ci95"] = [float(d.mean() - q * se), float(d.mean() + q * se)]
        res[m] = e
    res["time_median_s"] = {m: float(np.median([v["time"] for v in rows.values()])) for m, rows in out.items()}
    chk = {}
    for name, stored in (("O3 [FIFO]", "O3"), ("B2'(0.2) [FIFO]", "B2'-0.2"), ("O0", "O0")):
        st = {(r["seed"], r["load"], r["slot"]): r["K20000"]["success_loaded"] for r in sim_rows if r["method"] == stored}
        chk[name] = float(max(abs(out[name][k]["K20000"] - st[k]) for k in out[name]))
    res["check_vs_step6b_sim_rows_max_abs_diff"] = chk
    return res


def main():
    s2._block_network()
    t_all = time.perf_counter()
    result = dict(run=time.strftime("%Y-%m-%d %H:%M"), limit=LIMIT, unit="success over loaded vehicles in percent, differences in pp")
    out = {}
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES if LIMIT is None else LIMIT):
            run_slot(L, idx, before[idx], out, True)
        print("frames, load", L, flush=True)
    result["published_frames"] = summarize_frames(out, [json.loads(x) for x in open(HERE / "step6b_test_authors.jsonl", encoding="utf-8")])
    result["run_time_frames_s"] = time.perf_counter() - t_all
    if not FRAMES_ONLY:
        import step6_train as TR
        t1 = time.perf_counter()
        sim = {}
        for seed, L, slot, raw in TR.slots(range(10) if LIMIT is None else range(1)):
            if LIMIT is not None and slot >= LIMIT:
                continue
            run_slot(L, 1000 * seed + slot, raw, sim, False)
            for name in sim:
                k = (L, 1000 * seed + slot)
                sim[name][(seed, L, slot)] = sim[name].pop(k)
            if slot == 19:
                print("simulator, seed", seed, "load", L, flush=True)
        result["simulator"] = summarize_sim(sim, [json.loads(x) for x in open(HERE / "step6b_test_sim.jsonl", encoding="utf-8")])
        result["run_time_simulator_s"] = time.perf_counter() - t1
    name = "mechanism_check.json" if LIMIT is None else "mechanism_check_probe.json"
    json.dump(result, open(HERE / name, "w", encoding="utf-8"), indent=1)
    print("written", name, "%.0f s" % (time.perf_counter() - t_all))


if __name__ == "__main__":
    main()
