"""Step 4 Part A1-A3 on the authors' 100 frames. LS decisions, E_erg inside; every row also scored frozen on E_auth and K20000.

usage: step4_a.py [--timing] [--v2v BEST]
--timing runs the 25 pre-registered frames in one process (the Part A method times).
--v2v BEST adds V2V (R=150, k=2, random) on top of BEST once Part A has picked it.
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step4_common as g4  # noqa: E402

c, s2, r3 = g4.c, g4.s2, g4.r3
TIMING_FRAMES = [0, 4, 8, 12, 16]
_cache = {}


def ld_rank(f, dec, start, kmax, chain):
    """Least-damage RB removal; chain='lp' is step 3's ranking, 'o3fast' ranks with O0 -> O3."""
    chosen = []
    for _ in range(kmax):
        best_key, best_r = None, None
        for r in range(s2.N_RB):
            if r in chosen:
                continue
            st = c.remove_rbs(start, chosen + [r])
            if chain == "lp":
                res = c.evaluate_v2v(f, st, dec, c.V2VContext(f, np.zeros((f.n, 2)), dec), [], [], "lp")
            else:
                ri, ru = c.compute_rates(f, st, dec)
                res = g4.o_stack(f, st, ri, ru, start_only_o0=True)
            key = (res["failed"], res["J"])
            if best_key is None or key < best_key:
                best_key, best_r = key, r
        chosen.append(best_r)
    return chosen


def run_m5o3(f, s0, r0, dec, budget, inside):
    """M5_B30 under LS with the offloading layer replaced. inside='o3': O chain for every candidate;
    inside='m2': step 3's M5 search, then the O chain once at the end. M0 stays a candidate at the end."""
    st = s0
    if inside == "o3":
        res = s2.evaluate(f, st, dec, "o3")
        st, res, info, _ = s2.verified_search(f, st, res, budget, dec, "o3")
    else:
        res = s2.evaluate(f, st, dec, "m2")
        st, res, info, _ = s2.verified_search(f, st, res, budget, dec, "m2")
        ri, ru = c.compute_rates(f, st, dec)
        res = g4.o_stack(f, st, ri, ru)
    r0f = dict(r0)
    if s2.better(r0f, res):
        st, res = s0, r0f
        info = dict(info, took_m0=1)
    assert s2.not_worse(res, r0f), "M5O3 ended worse than M0"
    return st, res, info


def process(load, idx, before, v2v_best=None):
    f = s2.Frame(load, idx, before[idx], None)
    s0 = s2.state_from_raw(before[idx])
    dec = c.ErgChannel(f, +1)
    held = c.ErgChannel(f, +1, g4.BIG_DRAWS)
    rows = []
    checks = 0

    def add(name, st, res, t, resolve_solver=None, **extra):
        row = dict(load=load, frame=idx, method=name, time_s=t, **extra)
        row["E_erg"] = g4.metrics(res)
        row["E_auth"] = g4.metrics(g4.frozen(f, st, res, f.true))
        row["K20000"] = g4.metrics(g4.frozen(f, st, res, held))
        if resolve_solver:
            row["E_auth_resolve"] = g4.metrics(s2.evaluate(f, st, f.true, resolve_solver))
            row["K20000_resolve"] = g4.metrics(s2.evaluate(f, st, held, resolve_solver))
        rows.append(row)

    t = time.perf_counter()
    ri, ru = c.compute_rates(f, s0, dec)
    rs0 = np.zeros(f.n)
    o0 = g4.o0(f, s0, ri, ru, rs0)
    t_o0 = time.perf_counter() - t
    add("O0", s0, o0, t_o0, "lp")
    r0 = s2.evaluate(f, s0, dec)
    assert r0["failed"] == o0["failed"] and abs(r0["J"] - o0["J"]) < 1e-9, "O0 must equal step-3 M0"

    t = time.perf_counter()
    o1 = g4.o1(f, s0, ri, ru, rs0)
    add("O1", s0, o1, time.perf_counter() - t + t_o0, "m2")
    t = time.perf_counter()
    o2 = g4.o2(f, s0, ri, ru, rs0)
    add("O2", s0, o2, time.perf_counter() - t + t_o0)

    t = time.perf_counter()
    o3 = g4.o_stack(f, s0, ri, ru)
    t_o3 = time.perf_counter() - t
    add("O3", s0, o3, t_o3, o3_evals=o3["o3_evals"], o3_start=o3["start_of_o3"])
    assert s2.not_worse(o3, o0)
    checks += 1

    t = time.perf_counter()
    o4 = g4.o_stack(f, s0, ri, ru, policy="spt")
    best4 = o4 if s2.better(o4, o3) else o3
    add("O4", s0, best4, time.perf_counter() - t + t_o3, policy="spt" if best4 is o4 else "fifo")

    t = time.perf_counter()
    st5, r5, solver5, info5 = r3.run_m5(f, s0, s0, r0, dec, 30, False)
    add("M5_B30", st5, r5, time.perf_counter() - t, solver5, took_m0=info5["took_m0"])
    checks += 1

    t = time.perf_counter()
    st53, r53, info53 = run_m5o3(f, s0, r0, dec, 30, "o3")
    add("M5O3_B30", st53, r53, time.perf_counter() - t, n_eval=info53["n_eval"], n_applied=info53["n_applied"])
    checks += 1
    t = time.perf_counter()
    st5e, r5e, info5e = run_m5o3(f, s0, r0, dec, 30, "m2")
    add("M5O3e_B30", st5e, r5e, time.perf_counter() - t, n_eval=info5e["n_eval"], n_applied=info5e["n_applied"])
    checks += 1

    # A3: is removing spectrum still useful once offloading is queue-aware?
    for base, st_b, res_b in (("O3", s0, o3), ("M5O3_B30", st53, r53)):
        t = time.perf_counter()
        ld = ld_rank(f, dec, st_b, 4, "o3fast")
        t_ld = time.perf_counter() - t
        for k in (2, 4):
            st = c.remove_rbs(st_b, ld[:k])
            rr, uu = c.compute_rates(f, st, dec)
            res = g4.o_stack(f, st, rr, uu)
            add(f"{base}+removal-only|k{k}", st, res, t_ld, removed=ld[:k])
    ld_lp = ld_rank(f, dec, s0, 4, "lp")
    for k in (2, 4):
        st = c.remove_rbs(s0, ld_lp[:k])
        rr, uu = c.compute_rates(f, st, dec)
        add(f"O3+removal-only(step3 RBs)|k{k}", st, g4.o_stack(f, st, rr, uu), 0.0, removed=ld_lp[:k])
        res = c.evaluate_v2v(f, st, dec, c.V2VContext(f, np.zeros((f.n, 2)), dec), [], [], "lp")
        res["frac"] = (*res["g"], res["h"])
        add(f"M0+removal-only|k{k}", st, res, 0.0, removed=ld_lp[:k])

    if v2v_best:
        rows += v2v_rows(f, before, idx, s0, r0, dec, held, v2v_best, dict(O3=(s0, o3), M5O3_B30=(st53, r53), M5O3e_B30=(st5e, r5e), M5_B30=(st5, r5)))
    return rows, checks


def run_v2v_o3(f, ctx, dec, start, start_res, pairs, removed):
    """Step 3's V2V procedure, with each candidate scored by the extended LP and then O3 (helper branch included)."""
    if not pairs:
        return start_res, start, [], dict(v2v_used=0, n_active=0)
    st = c.remove_rbs(start, removed)
    cur = _v2v_eval(f, st, dec, ctx, [], removed)
    active = []
    for v, h, _ in pairs:
        r = _v2v_eval(f, st, dec, ctx, active + [(v, h)], removed)
        if s2.better(r, cur):
            cur, active = r, active + [(v, h)]
    if active and s2.better(cur, start_res):
        return cur, st, active, dict(v2v_used=1, n_active=len(active))
    return start_res, start, [], dict(v2v_used=0, n_active=0)


def _v2v_eval(f, st, dec, ctx, active, removed):
    ri, ru = c.compute_rates(f, st, dec)
    rs = np.zeros(f.n)
    if active:
        share = len(removed) / len(active)
        for v, h in active:
            rs[v] = ctx.rate(v, h, removed, share)
    return g4.o_stack(f, st, ri, ru, rs, start_only_o0=False)


def v2v_rows(f, before, idx, s0, r0, dec, held, best, starts):
    pos = np.array(before[idx]["veh_positions"], dtype=float)
    direction, speed = c.infer_mobility(before, idx)
    ctx = c.V2VContext(f, pos, dec)
    pairs = c.match_helpers(f.d, pos, direction, speed, r0["delay"], 150)
    out = []
    st_b, res_b = starts[best]
    for seed in range(5):
        removed = np.random.default_rng([f.load, idx, 2, seed]).choice(s2.N_RB, size=2, replace=False).tolist()
        t = time.perf_counter()
        res, st, active, info = run_v2v_o3(f, ctx, dec, st_b, res_b, pairs, removed)
        dt = time.perf_counter() - t
        assert s2.not_worse(res, res_b)
        sl = removed if active else []
        row = dict(load=f.load, frame=idx, method=f"{best}+V2V|R150|k2|random", seed=seed, time_s=dt, n_pairs=len(pairs), **info)
        row["E_erg"] = g4.metrics(res)
        row["E_auth"] = g4.metrics(g4.frozen(f, st, res, f.true, c.V2VContext(f, pos, f.true), active, sl))
        row["K20000"] = g4.metrics(g4.frozen(f, st, res, held, c.V2VContext(f, pos, held), active, sl))
        out.append(row)
    return out


def process_v2v_only(load, idx, before, best):
    """Recomputes only what V2V on top of `best` needs (same functions as process())."""
    f = s2.Frame(load, idx, before[idx], None)
    s0 = s2.state_from_raw(before[idx])
    dec = c.ErgChannel(f, +1)
    held = c.ErgChannel(f, +1, g4.BIG_DRAWS)
    r0 = s2.evaluate(f, s0, dec)
    starts = {}
    if best in ("O3",):
        ri, ru = c.compute_rates(f, s0, dec)
        starts["O3"] = (s0, g4.o_stack(f, s0, ri, ru))
    elif best == "M5O3_B30":
        st, res, _ = run_m5o3(f, s0, r0, dec, 30, "o3")
        starts[best] = (st, res)
    elif best == "M5O3e_B30":
        st, res, _ = run_m5o3(f, s0, r0, dec, 30, "m2")
        starts[best] = (st, res)
    return v2v_rows(f, before, idx, s0, r0, dec, held, best, starts), 5


def work(task):
    load, idx, best = task
    s2._block_network()
    if _cache.get("load") != load:
        _cache.clear()
        _cache["load"] = load
        _cache["before"] = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{load}.json", encoding="utf-8"))
    t = time.perf_counter()
    if best:
        rows, checks = process_v2v_only(load, idx, _cache["before"], best)
        return load, idx, rows, checks, time.perf_counter() - t
    rows, checks = process(load, idx, _cache["before"], best)
    return load, idx, rows, checks, time.perf_counter() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--v2v", default=None)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    name = "step4_a_timing.jsonl" if args.timing else ("step4_a_v2v.jsonl" if args.v2v else "step4_a_rows.jsonl")
    path = HERE / name
    done = set()
    if path.exists():
        done = {(json.loads(x)["load"], json.loads(x)["frame"]) for x in open(path, encoding="utf-8")}
    frames = TIMING_FRAMES if args.timing else range(s2.N_FRAMES)
    tasks = [(L, i, args.v2v) for L in s2.LOADS for i in frames if (L, i) not in done]
    t0 = time.perf_counter()
    total = 0
    with open(path, "a", encoding="utf-8") as out:
        def store(res, n):
            nonlocal total
            load, idx, rows, checks, dt = res
            total += checks
            for r in rows:
                if args.v2v and "+V2V" not in r["method"]:
                    continue
                out.write(json.dumps(dict(r, checks=checks), default=s2.default) + "\n")
            out.flush()
            print(f"[{n}/{len(tasks)}] L{load} f{idx} {dt:.0f}s elapsed={time.perf_counter() - t0:.0f}s", flush=True)
        if args.timing:
            for n, t in enumerate(tasks, 1):
                store(work(t), n)
        else:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), 1):
                    store(fut.result(), n)
    print("guarantee checks passed:", total)


if __name__ == "__main__":
    main()
