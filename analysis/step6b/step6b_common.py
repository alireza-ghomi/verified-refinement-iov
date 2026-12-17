"""Step 6b shared pieces: B1' (normalised DPP, with term diagnostics), B2' (greedy with the exact evaluator), harder exact instances."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step6"))
sys.path.insert(0, str(HERE.parent / "step4"))
sys.path.insert(0, str(HERE.parent / "step4" / "uavmec"))

import numpy as np  # noqa: E402

import step6_common as k6  # noqa: E402

c, s2, g4, k5 = k6.c, k6.s2, k6.g4, k6.k5
CYC = s2.CYCLES_PER_BIT * 1e6


def dpp_terms(f, st, ch, V_eff, Q_bs, Q_uav):
    """One DPP slot (objective V_eff * authors' LP objective + sum_s Q_s * work_s). Returns result, next queues, term sizes."""
    ri, ru = c.compute_rates(f, st, ch)
    w_i, w_u = 10 ** (st.p_i / 10) / 1000, 10 ** (st.p_u / 10) / 1000
    with np.errstate(divide="ignore", invalid="ignore"):
        r = k6.DPPLP(V_eff, Q_bs, Q_uav, D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=f.qi, Qu=f.qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0).solve()
    res = g4.score(f, st, ri, ru, np.zeros(f.n), r["gamma_l"], r["gamma_i"], r["gamma_u"], np.zeros(f.n))
    work_bs = float((f.d * r["gamma_i"]).sum() * CYC / s2.F_BS)
    work_u = (f.d[:, None] * r["gamma_u"] * f.conn).sum(0) * CYC / s2.F_UAV
    queue_term = Q_bs * work_bs + float((np.asarray(Q_uav) * work_u).sum())
    terms = dict(queue_term=queue_term, penalty_term=float(r["objective_value"]) - queue_term,
                 all_queues_zero=bool(Q_bs == 0 and not np.any(np.asarray(Q_uav) > 0)), work_bs=work_bs, work_uav_max=float(work_u.max()))
    return res, max(Q_bs + work_bs - 1.0, 0.0), np.maximum(np.asarray(Q_uav) + work_u - 1.0, 0.0), terms


def lp_objective_o0(f, st, ch):
    """The authors' LP objective for O0 (cold class, as in their code)."""
    ri, ru = c.compute_rates(f, st, ch)
    w_i, w_u = 10 ** (st.p_i / 10) / 1000, 10 ** (st.p_u / 10) / 1000
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(s2.TaskAllocationOptimizer(D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=f.qi, Qu=f.qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0).solve()["objective_value"])


def greedy_exact(f, st, ch, o0_res, step=0.1):
    """B2': vehicles in order of smallest slack under O0; each tries every grid split with the exact FIFO evaluator on all vehicles."""
    ri, ru = o0_res["rates"]
    rs = np.zeros(f.n)
    g = [x.copy() for x in o0_res["frac"]]
    cur = o0_res
    k = int(round(1 / step))
    grid = [(a / k, b / k, (k - a - b) / k) for a in range(k + 1) for b in range(k + 1 - a)]
    evals = 0
    for v in sorted(np.where(f.loaded)[0], key=lambda v: (1.0 - o0_res["delay"][v], v)):
        u = f.uav_of[v]
        best_g, best = None, cur
        for gl, gb, gu in grid:
            if (gb > 0 and ri[v] <= 0) or (gu > 0 and (u is None or ru[v, u] <= 0)):
                continue
            new = [x.copy() for x in g]
            new[0][v], new[1][v] = gl, gb
            if u is not None:
                new[2][v, :] = 0.0
                new[2][v, u] = gu
            r = g4.score(f, st, ri, ru, rs, *new)
            evals += 1
            if s2.better(r, best):
                best_g, best = new, r
        if best_g is not None:
            g, cur = best_g, best
    assert s2.not_worse(cur, o0_res), "B2' ended worse than O0"
    cur["b2_evals"] = evals
    return cur


def hard_instance(N, ep_seed, sub_seed, m_units):
    """Step 6's small instance, with task sizes from {1, 2} Mbit and every link cut to its first m_units RB units."""
    import step4_b as Bm
    from uavmec import authors_like as AL
    from uavmec.config import Config
    raw0, stt = AL.make_episode(Config(spectrum="authors_like"), ep_seed, 40, 1)[0]
    full = Bm.allocate(raw0, stt)
    d = np.array(full["task_loads"])
    conn = np.array(full["v2u_connection_matrix"])
    u0 = int(np.argmax((conn * (d[:, None] > 0)).sum(0)))
    rng = np.random.default_rng(sub_seed)
    on = list(np.where((d > 0) & (conn[:, u0] == 1))[0])
    off = list(np.where((d > 0) & (conn[:, u0] == 0))[0])
    pick = [int(v) for v in list(rng.permutation(on)[:N]) + list(rng.permutation(off)[:max(0, N - len(on))])][:N]
    new = {old: k for k, old in enumerate(pick)}
    c2 = np.zeros((N, 5), int)
    for k, v in enumerate(pick):
        c2[k, 0] = int(conn[v, u0] == 1)
    a = full["detailed_allocation"]
    alloc = dict(v2i={str(new[int(v)]): s[:m_units] for v, s in a["v2i"].items() if int(v) in new},
                 v2u={str(new[int(v)]): {"0": dd[str(u0)][:m_units]} for v, dd in a["v2u"].items() if int(v) in new and str(u0) in dd})
    pl, ffu = np.array(full["v2u_pathloss"])[pick], np.array(full["v2u_fast_fading"])[pick]
    pl2, ffu2 = np.full((N, 5), 200.0), np.zeros((N, 5, 55))
    pl2[:, 0], ffu2[:, 0] = pl[:, u0], ffu[:, u0]
    tasks = np.random.default_rng([sub_seed, 1]).choice([1.0, 2.0], size=N)
    q = AL.q_table()
    qi = [q["Qi"]["40"][str(x)] for x in tasks]
    qu = [q["Qu"]["40"][str(x)] for x in tasks]
    pw = full["power_matrix"]
    return dict(task_loads=tasks.tolist(), v2u_connection_matrix=c2.tolist(), v2i_abs=np.array(full["v2i_abs"])[pick].tolist(),
                v2i_fast_fading=np.array(full["v2i_fast_fading"])[pick].tolist(), v2u_pathloss=pl2.tolist(), v2u_fast_fading=ffu2.tolist(),
                Qi=qi, Qu=qu, detailed_allocation=alloc, veh_positions=np.array(full["veh_positions"])[pick].tolist(),
                power_matrix=dict(V2I_power_dBm=np.array(pw["V2I_power_dBm"])[pick].tolist(), V2U_power_dBm=np.array(pw["V2U_power_dBm"])[pick].tolist()))
