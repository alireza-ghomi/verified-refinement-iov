"""Step 3 Parts A and B on the authors' saved frames. See step3_plan.md.

usage: step3_run.py [--pilot] [--timing] [--workers N]
Rows go to step3_rows.jsonl (or step3_timing.jsonl with --timing) as frames finish, so a stopped run resumes.
--timing runs the 25 pre-registered frames in this one process, and is the source of the Part C method times.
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

import step3_common as c  # noqa: E402

s2 = c.s2
BUDGETS = [10, 30]
C1_SEEDS = 5
V2V_SEEDS = 5
RADII = [100, 150]
KS = [2, 4]
TIMING_FRAMES = [0, 4, 8, 12, 16]
BIG_DRAWS = c.make_draws(20000, 3001)  # sensitivity only, for the K=200 Monte Carlo error found in Part 0
INTERNAL = dict(fresh="E_auth", LS="E_erg")


def run_m5(f, start, s0, r0, dec, budget, use_m4):
    """Step 2's M5/M6 plus the guarantee fix: M0's allocation is a candidate at the end."""
    st, res = start, s2.evaluate(f, start, dec, "m2")
    used = m4_acc = 0
    if use_m4:
        st, res, info4 = s2.run_m4(f, st, res, dec, "m2")
        used, m4_acc = 1, info4["m4_accepted"]
    st, res, info, _ = s2.verified_search(f, st, res, budget - used, dec, "m2")
    solver, took_m0 = "m2", 0
    if s2.better(r0, res):
        st, res, solver, took_m0 = s0, r0, "lp", 1
    assert s2.not_worse(res, r0), "M5/M6 ended worse than M0 on the internal evaluator"
    return st, res, solver, dict(info, n_eval=info["n_eval"] + used, m4_accepted=m4_acc, took_m0=took_m0)


def run_v2v(f, ctx, dec, start, start_res, solver, pairs, removed):
    """Spectrum is paid first, pairs join one by one if they help, and the whole thing must beat the start."""
    if not pairs:
        return start_res, dict(n_active=0, n_tried=0, v2v_used=0, n_lp=0)
    st = c.remove_rbs(start, removed)
    active = []
    cur = c.evaluate_v2v(f, st, dec, ctx, [], removed, solver)
    n_lp = cur["n_lp"]
    for v, h, _ in pairs:
        r = c.evaluate_v2v(f, st, dec, ctx, active + [(v, h)], removed, solver)
        n_lp += r["n_lp"]
        if s2.better(r, cur):
            cur, active = r, active + [(v, h)]
    if active and s2.better(cur, start_res):
        return cur, dict(n_active=len(active), n_tried=len(pairs), v2v_used=1, n_lp=n_lp, h_sum=float(cur["h"].sum()),
                         active_pairs=active, removed_rbs=list(removed))
    return start_res, dict(n_active=0, n_tried=len(pairs), v2v_used=0, n_lp=n_lp)


def least_damage(f, ctx, dec, start, k_max):
    """Greedy RB removal; the list for a smaller k is a prefix of the list for k_max."""
    chosen = []
    n_lp = 0
    for _ in range(k_max):
        best_key, best_r = None, None
        for r in range(s2.N_RB):
            if r in chosen:
                continue
            res = c.evaluate_v2v(f, c.remove_rbs(start, chosen + [r]), dec, ctx, [], [], "lp")
            n_lp += 1
            key = (res["failed"], res["J"])
            if best_key is None or key < best_key:
                best_key, best_r = key, r
        chosen.append(best_r)
    return chosen, n_lp


def process_frame(load, idx, before, after):
    f = s2.Frame(load, idx, before[idx], None)
    s0, s1 = s2.state_from_raw(before[idx]), s2.state_from_raw(after[idx])
    ev = c.channels(f)
    big = c.ErgChannel(f, +1, BIG_DRAWS)
    pos = np.array(before[idx]["veh_positions"], dtype=float)
    direction, speed = c.infer_mobility(before, idx)
    rows = []
    checks = 0

    def report(method, budget, decision, st, solver, dec_res, t, info=None, seed=None):
        base = dict(load=load, frame=idx, method=method, budget=budget, decision=decision, seed=seed, time_s=t, solver=solver,
                    n_loaded=int(f.loaded.sum()), part="A")
        base.update(info or {})
        for name, ch in ev.items():
            res = s2.evaluate(f, st, ch, solver)
            ri, ru = s2.compute_rates(f, st, ch)
            froz = s2.measure(f, st, ri, ru, *dec_res["g"])
            rows.append(dict(base, evaluator=name, **s2.metrics_row(res), **s2.diagnostics(f, res),
                             **{f"frozen_{k}": v for k, v in s2.metrics_row(froz).items()}))
        if method in ("M0", "M1") or (method == "M5" and budget == 30 and decision == "LS"):
            res = s2.evaluate(f, st, big, solver)
            rows.append(dict(base, evaluator="E_erg_K20000", **s2.metrics_row(res), **s2.diagnostics(f, res)))

    m5_states = {}
    m0_res = {}
    for decision, dec in (("fresh", ev["E_auth"]), ("LS", ev["E_erg"])):
        t = time.perf_counter()
        r0 = s2.evaluate(f, s0, dec)
        report("M0", None, decision, s0, "lp", r0, time.perf_counter() - t, dict(n_eval=1))
        m0_res[decision] = r0

        t = time.perf_counter()
        r1 = s2.evaluate(f, s1, dec)
        report("M1", None, decision, s1, "lp", r1, time.perf_counter() - t, dict(n_eval=1))

        t = time.perf_counter()
        r2 = s2.evaluate(f, s0, dec, "m2")
        report("M2", None, decision, s0, "m2", r2, time.perf_counter() - t,
               dict(n_eval=1, n_lp=r2["n_lp"], worse_than_M0_by_rule=not s2.not_worse(r2, r0)))

        if decision == "fresh":
            t = time.perf_counter()
            st, res, info = s2.run_m4(f, s0, r0, dec)
            report("M4", None, decision, st, "lp", res, time.perf_counter() - t, info)
            assert s2.not_worse(res, r0), "M4 ended worse than M0"
            checks += 1

        for b in BUDGETS:
            t = time.perf_counter()
            st, res, info, log = s2.verified_search(f, s0, r0, b, dec, "lp")
            report("M3", b, decision, st, "lp", res, time.perf_counter() - t, info)
            assert s2.not_worse(res, r0), "M3 ended worse than M0"
            checks += 1

            t = time.perf_counter()
            st = s0
            applied = 0
            for mv in log:
                new = s2.apply_move(st, mv)
                if new is not None:
                    st, applied = new, applied + 1
            res = s2.evaluate(f, st, dec)
            report("C2", b, decision, st, "lp", res, time.perf_counter() - t, dict(n_eval=1, n_applied=applied, n_proposed=len(log)))

            for seed in range(C1_SEEDS):
                rng = np.random.default_rng([load, idx, b, seed])
                t = time.perf_counter()
                st, res, info, _ = s2.verified_search(f, s0, r0, b, dec, "lp", rng)
                report("C1", b, decision, st, "lp", res, time.perf_counter() - t, info, seed=seed)
                assert s2.not_worse(res, r0), "C1 ended worse than M0"
                checks += 1

            t = time.perf_counter()
            st, res, solver, info = run_m5(f, s0, s0, r0, dec, b, decision == "fresh")
            report("M5", b, decision, st, solver, res, time.perf_counter() - t, info)
            checks += 1
            if b == 30:
                m5_states[decision] = (st, res, solver)

            t = time.perf_counter()
            st, res, solver, info = run_m5(f, s1, s0, r0, dec, b, decision == "fresh")
            report("M6", b, decision, st, solver, res, time.perf_counter() - t, info)
            checks += 1

    # Part B
    for decision, dec in (("LS", ev["E_erg"]), ("fresh", ev["E_auth"])):
        ctx = c.V2VContext(f, pos, dec)
        r0 = m0_res[decision]
        for base_name, st0, res0, solver in (("M0+V2V", s0, r0, "lp"), ("M5_B30+V2V", *m5_states[decision])):
            t = time.perf_counter()
            ld, ld_lp = least_damage(f, ctx, dec, st0, max(KS))
            ld_time = time.perf_counter() - t
            for R in RADII:
                pairs = c.match_helpers(f.d, pos, direction, speed, r0["delay"], R)
                for k in KS:
                    for rule, seeds in (("random", range(V2V_SEEDS)), ("least-damage", [None])):
                        for seed in seeds:
                            if rule == "random":
                                removed = np.random.default_rng([load, idx, k, seed]).choice(s2.N_RB, size=k, replace=False).tolist()
                            else:
                                removed = ld[:k]
                            t = time.perf_counter()
                            res, info = run_v2v(f, ctx, dec, st0, res0, solver, pairs, removed)
                            dt = time.perf_counter() - t
                            assert s2.not_worse(res, res0), "V2V ended worse than its start"
                            checks += 1
                            bn = c.v2v_diagnostics(f, res)
                            rows.append(dict(load=load, frame=idx, method=base_name, budget=None, decision=decision, seed=seed, part="B",
                                             evaluator=INTERNAL[decision], R=R, k=k, rule=rule, time_s=dt, ld_time_s=ld_time if rule != "random" else 0.0,
                                             ld_lp=ld_lp if rule != "random" else 0, n_loaded=int(f.loaded.sum()), n_pairs=len(pairs),
                                             **s2.metrics_row(res), **bn, **info))
    return rows, checks


_cache = {}


def work(task):
    load, idx = task
    s2._block_network()
    if _cache.get("load") != load:
        _cache.clear()
        _cache["load"] = load
        _cache["before"] = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{load}.json", encoding="utf-8"))
        _cache["after"] = json.load(open(s2.COPY / f"simulation_data_optimized_{load}.json", encoding="utf-8"))
    t = time.perf_counter()
    rows, checks = process_frame(load, idx, _cache["before"], _cache["after"])
    return load, idx, rows, checks, time.perf_counter() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    if args.pilot:
        for task in [(30, 1), (50, 5)]:
            load, idx, rows, checks, dt = work(task)
            print(f"L{load} f{idx}: {dt:.1f}s checks={checks} rows={len(rows)}")
            print("  fields ok; methods:", sorted({r["method"] for r in rows}))
            print("  mean V2V pairs:", np.mean([r["n_pairs"] for r in rows if r["part"] == "B"]))
        return

    path = HERE / ("step3_timing.jsonl" if args.timing else "step3_rows.jsonl")
    done = set()
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            done = {(json.loads(line)["load"], json.loads(line)["frame"]) for line in fh}
    frames = TIMING_FRAMES if args.timing else range(s2.N_FRAMES)
    tasks = [(L, i) for L in s2.LOADS for i in frames if (L, i) not in done]
    print(f"{len(done)} frames done, {len(tasks)} to go", flush=True)
    t0 = time.perf_counter()
    total = 0

    def store(out, res, n):
        nonlocal total
        load, idx, rows, checks, dt = res
        total += checks
        for r in rows:
            out.write(json.dumps(dict(r, guarantee_checks=checks), default=s2.default) + "\n")
        out.flush()
        print(f"[{n}/{len(tasks)}] L{load} f{idx} {dt:.0f}s checks={checks} elapsed={time.perf_counter() - t0:.0f}s", flush=True)

    with open(path, "a", encoding="utf-8") as out:
        if args.timing:
            for n, task in enumerate(tasks, start=1):
                store(out, work(task), n)
        else:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                futures = {pool.submit(work, t): t for t in tasks}
                for n, fut in enumerate(as_completed(futures), start=1):
                    store(out, fut.result(), n)  # a failed assert in a worker stops the run here
    print("guarantee checks passed in this run:", total)


if __name__ == "__main__":
    main()
