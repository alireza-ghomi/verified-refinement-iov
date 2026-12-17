"""Step 5 Parts B (energy cap) and C (distance to best known / queue-free bound), and the cold reproduction of step 4.

usage: step5_bc.py b | c | ref     (parallel; times are not measured here)
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step4"))

import numpy as np  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else "b"
if MODE == "ref":
    import step4_common as g4   # cold LP, exactly the step-4 code
    import step4_a as A
else:
    import step5_common as k5
    g4, A = k5.g4, k5.A
c, s2, r3 = g4.c, g4.s2, g4.r3
DELTAS_C = (0.2, 0.1, 0.05, 0.025)
_cache = {}


def frac_means(f, res):
    g_l, g_i, g_u, _ = res["frac"]
    return [float(g_l[f.loaded].mean()), float(g_i[f.loaded].mean()), float(g_u[f.loaded].sum(1).mean())]


def part_b(L, idx, raw):
    rows = []
    for eps in (0.0, 0.05):
        for name in ("O3", "M5O3_B30"):
            f = k5.frame_of(L, idx, raw)
            s0, dec, held = s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
            r0 = s2.evaluate(f, s0, dec)
            k5.STATE["cap"] = (1 + eps) * r0["energy"]
            if name == "O3":
                st, res = s0, k5.o_chain(f, s0, dec, 200)
            else:
                st, res, _ = A.run_m5o3(f, s0, r0, dec, 30, "o3")
            k5.STATE["cap"] = None
            assert res["energy"] <= (1 + eps) * r0["energy"] * (1 + 1e-9) and not res.get("capped")
            rows.append(dict(method=f"{name}_eps{eps}", **k5.row_metrics(f, st, res, held), frac=frac_means(f, res)))
    f = k5.frame_of(L, idx, raw)
    s0, dec, held = s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
    res = k5.o_chain(f, s0, dec, 200, local=False)
    rows.append(dict(method="O3_noLocal", **k5.row_metrics(f, s0, res, held), frac=frac_means(f, res)))
    r0 = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n))
    rows.append(dict(method="O0", frac=frac_means(f, r0), **k5.row_metrics(f, s0, r0, held)))
    f = k5.frame_of(L, idx, raw)
    o3 = k5.o_chain(f, s0, dec, 200)
    rows.append(dict(method="O3_epsinf", frac=frac_means(f, o3), **k5.row_metrics(f, s0, o3, held)))
    return rows


def queue_free_bound(f, st, ch):
    """Vehicles that miss the deadline even with zero queueing (and no capacity limit): sum_b 1/a_b < 1."""
    ri, ru = c.compute_rates(f, st, ch)
    n = 0
    for v in np.where(f.loaded)[0]:
        d = f.d[v]
        inv = 1 / (d * s2.CYCLES_PER_BIT * 1e6 / s2.F_LOCAL)
        if ri[v] > 0:
            inv += 1 / (d / ri[v] + d * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS)
        u = f.uav_of[v]
        if u is not None and ru[v, u] > 0:
            inv += 1 / (d / ru[v, u] + d * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV)
        n += inv < 1
    return int(n)


def part_c(L, idx, raw):
    f = k5.frame_of(L, idx, raw)
    s0, dec = s2.state_from_raw(raw), c.ErgChannel(f, +1)
    ri, ru = c.compute_rates(f, s0, dec)
    rs = np.zeros(f.n)
    start = g4.o0(f, s0, ri, ru, rs)
    for r in (g4.o1(f, s0, ri, ru, rs), g4.o2(f, s0, ri, ru, rs)):
        if s2.better(r, start):
            start = r
    o3 = k5.o3_search(f, s0, start, 200)
    best = k5.o3_search(f, s0, start, 5000, DELTAS_C)
    for j in range(20):
        rng = np.random.default_rng([L, idx, j])
        g_l, g_i, g_u, h = (x.copy() for x in start["frac"])
        for v in np.where(f.loaded)[0]:
            u = f.uav_of[v]
            ok = [True, ri[v] > 0, u is not None and ru[v, u] > 0]
            w = rng.dirichlet(np.ones(sum(ok)))
            vals = iter(w)
            g_l[v] = next(vals)
            g_i[v] = next(vals) if ok[1] else 0.0
            if u is not None:
                g_u[v, :] = 0.0
                if ok[2]:
                    g_u[v, u] = next(vals)
        r = k5.o3_search(f, s0, g4.score(f, s0, ri, ru, rs, g_l, g_i, g_u, h), 5000, DELTAS_C)
        if s2.better(r, best):
            best = r
    if s2.better(o3, best):
        best = o3
    bound = queue_free_bound(f, s0, dec)
    # joint P1
    f = k5.frame_of(L, idx, raw)
    r0 = s2.evaluate(f, s0, dec)
    st53, r53, _ = A.run_m5o3(f, s0, r0, dec, 30, "o3")
    joint = r53
    runs = []
    for j in range(6):
        f = k5.frame_of(L, idx, raw)
        p = s0
        if j > 0:
            rng = np.random.default_rng([L, idx, 77, j])
            for mv in s2.random_proposals(f, s0, rng, 10):
                q = s2.apply_move(p, mv)
                p = q if q is not None else p
        st, res, _, _ = s2.verified_search(f, p, s2.evaluate(f, p, dec, "o3"), 300, dec, "o3")
        runs.append(res["failed"])
        if s2.better(res, joint):
            joint = res
    return [dict(o3_failed=o3["failed"], best_p2_failed=best["failed"], bound_m0_alloc=bound, o3_J=o3["J"], best_p2_J=best["J"],
                 m5o3_failed=r53["failed"], best_joint_failed=joint["failed"], bound_m5o3_alloc=queue_free_bound(f, st53, dec),
                 joint_runs_failed=runs, n_loaded=int(f.loaded.sum()), o0_failed=int(r0["failed"]))]


def part_ref(L, idx, raw):
    f = s2.Frame(L, idx, raw, None)
    s0, dec = s2.state_from_raw(raw), c.ErgChannel(f, +1)
    r0 = s2.evaluate(f, s0, dec)
    _, r5, _, _ = r3.run_m5(f, s0, s0, r0, dec, 30, False)
    return [dict(method="O0", **g4.metrics(r0)), dict(method="M5_B30", **g4.metrics(r5))]


def work(task):
    L, idx = task
    s2._block_network()
    if _cache.get("L") != L:
        _cache.clear()
        _cache.update(L=L, before=json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8")))
    fn = dict(b=part_b, c=part_c, ref=part_ref)[MODE]
    return L, idx, fn(L, idx, _cache["before"][idx])


def main():
    frames = range(0, 20, 2) if MODE == "c" else range(20)
    tasks = [(L, i) for L in s2.LOADS for i in frames]
    with ProcessPoolExecutor(max_workers=7) as pool, open(HERE / f"step5_{MODE}_rows.jsonl", "w", encoding="utf-8") as out:
        for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), 1):
            L, idx, rows = fut.result()
            for r in rows:
                out.write(json.dumps(dict(load=L, frame=idx, **r), default=s2.default) + "\n")
            out.flush()
            if n % 10 == 0:
                print(MODE, n, len(tasks), flush=True)


if __name__ == "__main__":
    main()
