"""Deterministic evaluator J(A): given a resource allocation A, solve the task-offloading
LP (60) with queue-delay estimates, simulate the actual FIFO queues, and return the true
objective (36a).  A fixed-point loop updates the queue estimates from the simulated
queues; the best (lowest true J) iterate is returned.  The map A -> J(A) is a
deterministic function of (A, slot state), which is what the verifier relies on."""
import numpy as np
from scipy.optimize import linprog
from .alloc import rates


def _fifo(arr, work, f, policy="fifo"):
    """arr: arrival times, work: cycles; returns start and finish times.
    policy 'fifo' (the paper): serve in arrival order.  'spt': non-preemptive shortest
    processing time first among the tasks that have already arrived."""
    start, finish = np.zeros_like(arr), np.zeros_like(arr)
    t = 0.0
    if policy == "fifo":
        for i in np.argsort(arr, kind="stable"):
            s = max(t, arr[i]); start[i] = s; t = s + work[i] / f; finish[i] = t
        return start, finish
    left = list(range(len(arr)))
    while left:
        ready = [i for i in left if arr[i] <= t + 1e-12]
        if not ready:
            t = min(arr[i] for i in left)
            continue
        i = min(ready, key=lambda j: (work[j], arr[j]))
        start[i] = t; t = t + work[i] / f; finish[i] = t
        left.remove(i)
    return start, finish


def _true_cost(g, D, RI, RU, a, st, cfg):
    """Simulate the slot for offloading fractions g = (go, gI, gU) (each (A,))."""
    go, gI, gU = g
    c = cfg.cycles_per_bit
    T_loc = go * D * c / cfg.f_veh
    finI, finU = np.zeros_like(D), np.zeros_like(D)
    qI, qU = np.zeros_like(D), np.zeros_like(D)
    useI = gI > 1e-7
    if useI.any():
        arr = gI[useI] * D[useI] / RI[useI]
        s, f = _fifo(arr, gI[useI] * D[useI] * c, cfg.f_bs, cfg.node_policy)
        finI[useI], qI[useI] = f, s - arr
    useU = gU > 1e-7
    for u in np.unique(a.assoc_[useU]) if useU.any() else []:
        idx = useU & (a.assoc_ == u)
        arr = gU[idx] * D[idx] / RU[idx]
        s, f = _fifo(arr, gU[idx] * D[idx] * c, cfg.f_uav, cfg.node_policy)
        finU[idx], qU[idx] = f, s - arr
    T = np.maximum.reduce([T_loc, finI, finU])
    E_comp = cfg.kappa * c * D * (cfg.f_veh ** 2 * go + cfg.f_bs ** 2 * gI + cfg.f_uav ** 2 * gU)
    with np.errstate(divide="ignore", invalid="ignore"):
        E_tx = np.where(useI, a.PI_ * gI * D / RI, 0) + np.where(useU, a.PU_ * gU * D / RU, 0)
    E = E_comp.sum() + E_tx.sum() + st.E_flight
    viol = np.maximum(T - cfg.t_max, 0)
    J = cfg.w_delay * (T / cfg.t_max).sum() + cfg.w_energy * E + cfg.w_penalty * viol.sum()
    return J, T, E, qI, qU, finI, finU, T_loc


def _solve_lp(D, RI, RU, assoc, PI, PU, qI, qU, cfg):
    A = len(D)
    c = cfg.cycles_per_bit
    nv = 5 * A
    io, iI, iU, iT, iX = (np.arange(A) * 5 + k for k in range(5))
    cost = np.zeros(nv)
    with np.errstate(divide="ignore", invalid="ignore"):
        eI = np.where(RI > 0, PI * D / RI, 0) + cfg.kappa * cfg.f_bs ** 2 * c * D
        eU = np.where(RU > 0, PU * D / RU, 0) + cfg.kappa * cfg.f_uav ** 2 * c * D
        aI = np.where(RI > 0, D / RI, 0) + D * c / cfg.f_bs
        aU = np.where(RU > 0, D / RU, 0) + D * c / cfg.f_uav
    cost[io] = cfg.w_energy * cfg.kappa * cfg.f_veh ** 2 * c * D
    cost[iI] = cfg.w_energy * eI
    cost[iU] = cfg.w_energy * eU
    cost[iT] = cfg.w_delay / cfg.t_max
    cost[iX] = cfg.w_penalty
    rows, cols, vals, b = [], [], [], []
    r = 0

    def add(cs, vs, rhs):
        nonlocal r
        rows.extend([r] * len(cs)); cols.extend(cs); vals.extend(vs); b.append(rhs); r += 1

    for i in range(A):
        add([io[i], iT[i]], [D[i] * c / cfg.f_veh, -1], 0.0)
        if RI[i] > 0:
            add([iI[i], iT[i]], [aI[i], -1], -qI[i])
        if RU[i] > 0:
            add([iU[i], iT[i]], [aU[i], -1], -qU[i])
        add([iT[i], iX[i]], [1, -1], cfg.t_max)
    add(list(iI), list(D), cfg.cap_bs_bits)
    for u in np.unique(assoc[assoc >= 0]):
        idx = np.where(assoc == u)[0]
        add(list(iU[idx]), list(D[idx]), cfg.cap_uav_bits)
    from scipy.sparse import csr_matrix
    Aub = csr_matrix((vals, (rows, cols)), shape=(r, nv))
    Aeq = csr_matrix((np.ones(3 * A), (np.repeat(np.arange(A), 3),
                                       np.stack([io, iI, iU], 1).ravel())), shape=(A, nv))
    bounds = []
    for i in range(A):
        bounds += [(0, 1), (0, 1 if RI[i] > 0 else 0), (0, 1 if (RU[i] > 0 and assoc[i] >= 0) else 0),
                   (0, None), (0, None)]
    res = linprog(cost, A_ub=Aub, b_ub=b, A_eq=Aeq, b_eq=np.ones(A), bounds=bounds, method="highs")
    if res.status != 0:
        return None
    x = res.x
    return np.clip(x[io], 0, 1), np.clip(x[iI], 0, 1), np.clip(x[iU], 0, 1)


class _View:  # lightweight per-active-vehicle view used by _true_cost
    pass


def evaluate(a, st, cfg, iters=None):
    iters = iters or cfg.lp_fixed_point_iters
    RI_all, RU_all, nI, nU = rates(a, st, cfg)
    act = np.where(st.D > 0)[0]
    D = st.D[act]
    RI, RU = RI_all[act], RU_all[act]
    assoc = np.where(RU > 0, st.assoc[act], -1)
    v = _View(); v.assoc_, v.PI_, v.PU_ = assoc, a.PI[act], a.PU[act]
    qI, qU = np.zeros(len(act)), np.zeros(len(act))
    best = None
    for it in range(iters):
        g = _solve_lp(D, RI, RU, assoc, v.PI_, v.PU_, qI, qU, cfg)
        if g is None:
            break
        J, T, E, sqI, sqU, finI, finU, Tl = _true_cost(g, D, RI, RU, v, st, cfg)
        if best is None or J < best["J"] - 1e-12:
            best = dict(J=J, T=T, E=E, g=g, finI=finI, finU=finU, T_loc=Tl)
        # queue estimates for the next LP: actual queueing delays of nodes in use
        qI = np.where(g[1] > 1e-7, sqI, 0.0)
        qU = np.where(g[2] > 1e-7, sqU, 0.0)
    T = best["T"]
    return dict(J=best["J"], T=T, E=best["E"], gamma=best["g"], act=act,
                success=float((T <= cfg.t_max + 1e-9).mean()),
                n_fail=int((T > cfg.t_max + 1e-9).sum()),
                mean_delay=float(T.mean()), RI=RI, RU=RU, nI=nI[act], nU=nU[act],
                finI=best["finI"], finU=best["finU"], T_loc=best["T_loc"])
