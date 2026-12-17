"""Step 6 B3: exact grid optimum on small instances (N in {6, 8} loaded vehicles, 1 BS + 1 UAV, fractions on a 0.25 grid).

15^6 > 2e6 combinations, so both N use a MILP (scipy.optimize.milp = HiGHS, 60 s limit): one binary per grid split and vehicle,
FIFO order binaries with big-M (order forced to follow arrival times), objective 1000 * failures + J. The MILP answer is
re-scored with the exact FIFO evaluator. Parallel (no times are measured here).
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step4"))
sys.path.insert(0, str(HERE.parent / "step4" / "uavmec"))

import numpy as np  # noqa: E402
from scipy.optimize import Bounds, LinearConstraint, milp  # noqa: E402

import step6_common as k6  # noqa: E402

c, s2, g4, k5 = k6.c, k6.s2, k6.g4, k6.k5
GRID = [(a / 4, b / 4, (4 - a - b) / 4) for a in range(5) for b in range(5 - a)]   # (local, bs, uav), 15 splits
CYC = s2.CYCLES_PER_BIT * 1e6


def instance(N, seed):
    """Slot 0 of an authors_like episode (load 40), reduced to N loaded vehicles around the busiest UAV."""
    import step4_b as Bm
    from uavmec import authors_like as AL
    from uavmec.config import Config
    raw0, st = AL.make_episode(Config(spectrum="authors_like"), seed, 40, 1)[0]
    raw = Bm.allocate(raw0, st)
    d = np.array(raw["task_loads"])
    conn = np.array(raw["v2u_connection_matrix"])
    u0 = int(np.argmax((conn * (d[:, None] > 0)).sum(0)))
    rng = np.random.default_rng(seed)
    on = [v for v in np.where((d > 0) & (conn[:, u0] == 1))[0]]
    off = [v for v in np.where((d > 0) & (conn[:, u0] == 0))[0]]
    pick = list(rng.permutation(on)[:N])
    pick += list(rng.permutation(off)[:N - len(pick)])
    pick = [int(v) for v in pick]
    new = {old: k for k, old in enumerate(pick)}
    c2 = np.zeros((N, 5), int)
    for k, v in enumerate(pick):
        c2[k, 0] = int(conn[v, u0] == 1)
    a = raw["detailed_allocation"]
    alloc = dict(v2i={str(new[int(v)]): s for v, s in a["v2i"].items() if int(v) in new},
                 v2u={str(new[int(v)]): {"0": dd[str(u0)]} for v, dd in a["v2u"].items() if int(v) in new and str(u0) in dd})
    pl = np.array(raw["v2u_pathloss"])[pick]
    ffu = np.array(raw["v2u_fast_fading"])[pick]
    pl2, ffu2 = np.full((N, 5), 200.0), np.zeros((N, 5, 55))
    pl2[:, 0], ffu2[:, 0] = pl[:, u0], ffu[:, u0]
    pw = raw["power_matrix"]
    return dict(task_loads=d[pick].tolist(), v2u_connection_matrix=c2.tolist(), v2i_abs=np.array(raw["v2i_abs"])[pick].tolist(),
                v2i_fast_fading=np.array(raw["v2i_fast_fading"])[pick].tolist(), v2u_pathloss=pl2.tolist(), v2u_fast_fading=ffu2.tolist(),
                Qi=np.array(raw["Qi"])[pick].tolist(), Qu=np.array(raw["Qu"])[pick].tolist(), detailed_allocation=alloc,
                power_matrix=dict(V2I_power_dBm=np.array(pw["V2I_power_dBm"])[pick].tolist(), V2U_power_dBm=np.array(pw["V2U_power_dBm"])[pick].tolist()),
                veh_positions=np.array(raw["veh_positions"])[pick].tolist())


def exact(f, st, ri, ru):
    N = f.n
    w_i, w_u = 10 ** (st.p_i / 10) / 1000, 10 ** (st.p_u / 10) / 1000
    k = 1e-27
    opts = []
    for v in range(N):
        ok_u = f.conn[v, 0] == 1 and ru[v, 0] > 0
        lst = []
        for gl, gb, gu in GRID:
            if (gb > 0 and ri[v] <= 0) or (gu > 0 and not ok_u):
                continue
            d = f.d[v]
            tl = gl * d * CYC / s2.F_LOCAL
            ai, pi = (gb * d / ri[v], gb * d * CYC / s2.F_BS) if gb > 0 else (0.0, 0.0)
            au, pu = (gu * d / ru[v, 0], gu * d * CYC / s2.F_UAV) if gu > 0 else (0.0, 0.0)
            e = k * s2.F_LOCAL ** 3 * tl + k * s2.F_BS ** 3 * pi + k * s2.F_UAV ** 3 * pu + w_i[v] * ai + w_u[v] * au
            lst.append((gl, gb, gu, tl, ai, pi, au, pu, e))
        opts.append(lst)
    nY = sum(len(o) for o in opts)
    yoff = np.cumsum([0] + [len(o) for o in opts])
    # variables: y (nY) | T (N) | viol (N) | z (N) | sI, sU (N each) | oI, oU (pairs)
    pairs = [(v, w) for v in range(N) for w in range(v + 1, N)]
    iT, iV, iZ, iSI, iSU = (nY + N * j for j in range(5))
    iOI = nY + 5 * N
    iOU = iOI + len(pairs)
    nv = iOU + len(pairs)
    M = 2 * sum(max(o[3] + o[4] + o[5] + o[6] + o[7] for o in opts[v]) for v in range(N)) + 2
    cost = np.zeros(nv)
    for v in range(N):
        for j, o in enumerate(opts[v]):
            cost[yoff[v] + j] = 0.001 * o[8]
        cost[iT + v], cost[iV + v], cost[iZ + v] = 1.0, 5.0, 1000.0
    rows, lo, hi = [], [], []

    def row(coefs, l, h):
        r = np.zeros(nv)
        for i, x in coefs:
            r[i] += x
        rows.append(r)
        lo.append(l)
        hi.append(h)

    def lin(v, field):
        return [(yoff[v] + j, o[field]) for j, o in enumerate(opts[v])]
    for v in range(N):
        row([(yoff[v] + j, 1.0) for j in range(len(opts[v]))], 1, 1)
        row([(iT + v, 1.0)] + [(i, -x) for i, x in lin(v, 3)], 0, np.inf)                     # T >= local
        row([(iSI + v, 1.0)] + [(i, -x) for i, x in lin(v, 4)], 0, np.inf)                    # sI >= arrival
        row([(iSU + v, 1.0)] + [(i, -x) for i, x in lin(v, 6)], 0, np.inf)
        row([(iT + v, 1.0), (iSI + v, -1.0)] + [(i, -x) for i, x in lin(v, 5)], 0, np.inf)    # T >= sI + pI
        row([(iT + v, 1.0), (iSU + v, -1.0)] + [(i, -x) for i, x in lin(v, 7)], 0, np.inf)
        row([(iV + v, 1.0), (iT + v, -1.0)], -1.0, np.inf)                                     # viol >= T - 1
        row([(iT + v, 1.0), (iZ + v, -M)], -np.inf, 1.0)                                        # T <= 1 + M z
    for p, (v, w) in enumerate(pairs):
        for oi, si, fa, fp in ((iOI + p, iSI, 4, 5), (iOU + p, iSU, 6, 7)):
            # o = 1  <=>  v served before w; forced to follow arrival order (ties free)
            row(lin(v, fa) + [(i, -x) for i, x in lin(w, fa)] + [(oi, M)], -np.inf, M)          # a_v - a_w <= M (1 - o)
            row(lin(w, fa) + [(i, -x) for i, x in lin(v, fa)] + [(oi, -M)], -np.inf, 0)         # a_w - a_v <= M o
            row([(si + w, 1.0), (si + v, -1.0)] + [(i, -x) for i, x in lin(v, fp)] + [(oi, -M)], -M, np.inf)   # s_w >= s_v + p_v - M(1-o)
            row([(si + v, 1.0), (si + w, -1.0)] + [(i, -x) for i, x in lin(w, fp)] + [(oi, M)], 0, np.inf)     # s_v >= s_w + p_w - M o
    integ = np.zeros(nv)
    integ[:nY] = 1
    integ[iZ:iZ + N] = 1
    integ[iOI:] = 1
    lb = np.zeros(nv)
    ub = np.full(nv, np.inf)
    ub[:nY] = 1
    ub[iZ:iZ + N] = 1
    ub[iOI:] = 1
    r = milp(cost, constraints=LinearConstraint(np.array(rows), lo, hi), integrality=integ, bounds=Bounds(lb, ub),
             options=dict(time_limit=60, disp=False))
    if r.x is None:
        return None, r.status, None
    g_l, g_i, g_u = np.zeros(N), np.zeros(N), np.zeros((N, 5))
    for v in range(N):
        j = int(np.argmax(r.x[yoff[v]:yoff[v + 1]]))
        g_l[v], g_i[v], g_u[v, 0] = opts[v][j][:3]
    return (g_l, g_i, g_u), r.status, float(r.fun)


def work(task):
    N, seed = task
    s2._block_network()
    raw = instance(N, seed)
    out = dict(N=N, seed=seed)
    f = k5.frame_of(40, 9000 + seed, raw)
    st = s2.state_from_raw(raw)
    dec = c.ErgChannel(f, +1)
    ri, ru = c.compute_rates(f, st, dec)
    zero = np.zeros(f.n)
    r0 = g4.o0(f, st, ri, ru, zero)
    out["O0"] = (r0["failed"], r0["J"])
    for name, var in (("O3", "O3"), ("O3+", json.load(open(HERE / "step6_choice.json"))["variant"])):
        f = k5.frame_of(40, 9000 + seed, raw)
        r = k6.o3plus(f, st, dec, var, np.random.default_rng([seed, 7]))
        out[name] = (r["failed"], r["J"])
    f = k5.frame_of(40, 9000 + seed, raw)
    r, _, _ = k6.dpp_slot(f, st, dec, json.load(open(HERE / "step6_choice.json"))["V"], *k6.initial_queues(f))
    out["B1"] = (r["failed"], r["J"])
    r = k6.greedy_eft(f, st, dec, r0)
    out["B2"] = (r["failed"], r["J"])
    g, status, fun = exact(f, st, ri, ru)
    out["milp_status"] = int(status)
    out["milp_objective"] = fun
    if g is not None:
        r = g4.score(f, st, ri, ru, zero, *g, zero)
        out["exact"] = (r["failed"], r["J"])
    return out


def main():
    tasks = [(N, s) for N in (6, 8) for s in range(300, 350)]
    with ProcessPoolExecutor(max_workers=7) as pool, open(HERE / "step6_b3_rows.jsonl", "w", encoding="utf-8") as fh:
        for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), 1):
            fh.write(json.dumps(fut.result(), default=s2.default) + "\n")
            fh.flush()
            if n % 10 == 0:
                print(n, flush=True)


if __name__ == "__main__":
    main()
