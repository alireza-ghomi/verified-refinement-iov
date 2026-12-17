"""Cross-slot queues (extension): work not finished at the end of a slot stays in the node's
queue and delays the next slot.  Node capacities are no longer hard per-slot limits.

Per-slot decision rules compared:
  myopic : minimise the slot cost J_t (backlog only enters through the queueing delay)
  dpp    : minimise the drift-plus-penalty  J_t + (1/V) * sum_k Q_k(t) * w_k(t),
           w_k = new work (seconds of CPU time) sent to node k, Q_k = its backlog [s].
Both are linear in the offloading fractions, so the slot problem stays an LP."""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
from .alloc import rates


def _fifo_from(arr, work, f, t0):
    order = np.argsort(arr, kind="stable")
    start, finish = np.zeros_like(arr), np.zeros_like(arr)
    t = t0
    for i in order:
        s = max(t, arr[i]); start[i] = s; t = s + work[i] / f; finish[i] = t
    return start, finish, t


def evaluate_q(a, st, cfg, Qbs, Qu, V=None, iters=3):
    """Returns dict with true slot cost J, per-task T, success, DPP value and next backlogs.
    V=None -> myopic rule; otherwise drift-plus-penalty with parameter V."""
    RI_all, RU_all, _, _ = rates(a, st, cfg)
    act = np.where(st.D > 0)[0]
    D, RI, RU = st.D[act], RI_all[act], RU_all[act]
    assoc = np.where(RU > 0, st.assoc[act], -1)
    PI, PU = a.PI[act], a.PU[act]
    c = cfg.cycles_per_bit
    A = len(act)
    wI = D * c / cfg.f_bs                    # seconds of BS work per unit fraction
    wU = D * c / cfg.f_uav
    qI = np.full(A, Qbs)                     # initial queue estimate = current backlog
    qU = np.array([Qu[u] if u >= 0 else 0.0 for u in assoc])
    best = None
    for _ in range(iters):
        io, iI, iU, iT, iX = (np.arange(A) * 5 + k for k in range(5))
        cost = np.zeros(5 * A)
        with np.errstate(divide="ignore", invalid="ignore"):
            eI = np.where(RI > 0, PI * D / RI, 0) + cfg.kappa * cfg.f_bs ** 2 * c * D
            eU = np.where(RU > 0, PU * D / RU, 0) + cfg.kappa * cfg.f_uav ** 2 * c * D
            aI = np.where(RI > 0, D / RI, 0) + wI
            aU = np.where(RU > 0, D / RU, 0) + wU
        cost[io] = cfg.w_energy * cfg.kappa * cfg.f_veh ** 2 * c * D
        cost[iI] = cfg.w_energy * eI
        cost[iU] = cfg.w_energy * eU
        if V is not None:
            cost[iI] += Qbs * wI / V
            cost[iU] += np.array([Qu[u] if u >= 0 else 0.0 for u in assoc]) * wU / V
        cost[iT] = cfg.w_delay / cfg.t_max
        cost[iX] = cfg.w_penalty
        rows, cols, vals, b = [], [], [], []
        r = 0
        for i in range(A):
            rows += [r, r]; cols += [io[i], iT[i]]; vals += [D[i] * c / cfg.f_veh, -1]; b.append(0.0); r += 1
            if RI[i] > 0:
                rows += [r, r]; cols += [iI[i], iT[i]]; vals += [aI[i], -1]; b.append(-qI[i]); r += 1
            if RU[i] > 0:
                rows += [r, r]; cols += [iU[i], iT[i]]; vals += [aU[i], -1]; b.append(-qU[i]); r += 1
            rows += [r, r]; cols += [iT[i], iX[i]]; vals += [1, -1]; b.append(cfg.t_max); r += 1
        Aub = csr_matrix((vals, (rows, cols)), shape=(r, 5 * A))
        Aeq = csr_matrix((np.ones(3 * A), (np.repeat(np.arange(A), 3), np.stack([io, iI, iU], 1).ravel())),
                         shape=(A, 5 * A))
        bounds = []
        for i in range(A):
            bounds += [(0, 1), (0, 1 if RI[i] > 0 else 0), (0, 1 if RU[i] > 0 else 0), (0, None), (0, None)]
        res = linprog(cost, A_ub=Aub, b_ub=b, A_eq=Aeq, b_eq=np.ones(A), bounds=bounds, method="highs")
        go, gI, gU = (np.clip(res.x[k], 0, 1) for k in (io, iI, iU))
        # true slot simulation with backlog
        T_loc = go * D * c / cfg.f_veh
        finI, finU = np.zeros(A), np.zeros(A)
        nqI, nqU = np.zeros(A), np.zeros(A)
        use = gI > 1e-7
        endI = Qbs
        if use.any():
            arr = gI[use] * D[use] / RI[use]
            s, f, endI = _fifo_from(arr, gI[use] * D[use] * c, cfg.f_bs, Qbs)
            finI[use], nqI[use] = f, s - arr
        endU = np.array(Qu, float)
        for u in range(len(Qu)):
            idx = (gU > 1e-7) & (assoc == u)
            if idx.any():
                arr = gU[idx] * D[idx] / RU[idx]
                s, f, endU[u] = _fifo_from(arr, gU[idx] * D[idx] * c, cfg.f_uav, Qu[u])
                finU[idx], nqU[idx] = f, s - arr
        T = np.maximum.reduce([T_loc, finI, finU])
        with np.errstate(divide="ignore", invalid="ignore"):
            E = (cfg.kappa * c * D * (cfg.f_veh ** 2 * go + cfg.f_bs ** 2 * gI + cfg.f_uav ** 2 * gU)).sum() + \
                np.where(use, PI * gI * D / RI, 0).sum() + np.where(gU > 1e-7, PU * gU * D / RU, 0).sum() + st.E_flight
        J = cfg.w_delay * (T / cfg.t_max).sum() + cfg.w_energy * E + cfg.w_penalty * np.maximum(T - cfg.t_max, 0).sum()
        drift = Qbs * (gI * wI).sum() + sum(Qu[u] * (gU * wU)[assoc == u].sum() for u in range(len(Qu)))
        dpp = J + (drift / V if V is not None else 0.0)
        cand = dict(J=J, T=T, dpp=dpp, success=float((T <= cfg.t_max + 1e-9).mean()), n_fail=int((T > cfg.t_max + 1e-9).sum()),
                    Qbs_next=max(0.0, endI - cfg.dt), Qu_next=np.maximum(endU - cfg.dt, 0.0))
        key = "dpp" if V is not None else "J"
        if best is None or cand[key] < best[key]:
            best = cand
        qI = np.where(use, nqI, Qbs)
        qU = np.where(gU > 1e-7, nqU, np.array([Qu[u] if u >= 0 else 0.0 for u in assoc]))
    return best
