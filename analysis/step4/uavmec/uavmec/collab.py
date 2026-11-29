"""Collaborative computing extension (headroom test).

Extra offloading paths on top of the paper's model, for the SAME radio allocation:
  * A2A forwarding: data that reaches the associated UAV u can be forwarded over a
    dedicated air-to-air link to any other UAV v and processed there.
  * V2V helpers: an active vehicle may hand part of its task to one idle vehicle
    (no task this slot) within range over a sidelink and use its on-board CPU.

Per-vehicle variables: go, gI, gU[v] (v = 0..U-1), gV, T, X.  Linear delay model
(same style as LP (60)):
  T >= D c / f_veh * go
  T >= (D/R_I + D c/f_bs) gI + qI
  T >= D/R_U * sum_v gU[v] + 1[v!=u] D/R_A(u,v) gU[v] + D c/f_uav gU[v] + qU[v]     for every v
  T >= (D/R_V + D c/f_veh) gV
The true cost is again obtained by simulating the FIFO queues at every node.
With a2a=None and v2v=False the model reduces exactly to evaluate.evaluate.
[assumed] A2A: dedicated 2 MHz per link, 23 dBm, free-space LoS.  V2V: 2 RBs of
dedicated sidelink, 3GPP V2V LoS path loss, helpers within 100 m, one helper per vehicle.
"""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
from .alloc import rates
from .evaluate import _fifo

A2A_BW, A2A_P_DBM = 2e6, 23.0
V2V_BW, V2V_P_DBM, V2V_RANGE = 2 * 180e3, 23.0, 100.0


def _rate(bw, p_dbm, pl_db, g_db, cfg):
    noise_dbm = cfg.noise_psd_dbm + 10 * np.log10(bw) + cfg.noise_fig_db
    snr = 10 ** ((p_dbm + g_db - pl_db - noise_dbm) / 10)
    return bw * np.log2(1 + snr)


def a2a_rates(uav, cfg):
    d = np.linalg.norm(uav[:, None, :] - uav[None, :, :], axis=2) + np.eye(len(uav))
    pl = 20 * np.log10(4 * np.pi * d * cfg.fc / 3e8)
    return _rate(A2A_BW, A2A_P_DBM, pl, 2 * cfg.g_uav_db, cfg)


def v2v_helpers(st, cfg):
    """Greedy matching: largest tasks first get the nearest free idle vehicle within range."""
    M = len(st.D)
    helper, rate = -np.ones(M, int), np.zeros(M)
    idle = set(np.where(st.D <= 0)[0])
    for i in np.argsort(-st.D):
        if st.D[i] <= 0 or not idle:
            continue
        cand = list(idle)
        d = np.linalg.norm(st.veh[cand] - st.veh[i], axis=1)
        k = int(np.argmin(d))
        if d[k] <= V2V_RANGE:
            h = cand[k]
            idle.remove(h)
            pl = 38.77 + 16.7 * np.log10(max(d[k], 5.0)) + 18.2 * np.log10(cfg.fc / 1e9)
            helper[i], rate[i] = h, _rate(V2V_BW, V2V_P_DBM, pl, 2 * cfg.g_veh_db, cfg)
    return helper, rate


def evaluate_collab(a, st, cfg, a2a=None, v2v=False, iters=3):
    """a2a: None (off), 'link' (finite A2A rates) or 'ideal' (infinite A2A rate)."""
    RI_all, RU_all, _, _ = rates(a, st, cfg)
    act = np.where(st.D > 0)[0]
    A, U = len(act), st.gU.shape[1]
    D, RI, RU = st.D[act], RI_all[act], RU_all[act]
    own = np.where(RU > 0, st.assoc[act], -1)
    PI, PU = a.PI[act], a.PU[act]
    c = cfg.cycles_per_bit
    RA = a2a_rates(st.uav, cfg) if a2a == "link" else np.full((U, U), np.inf)
    if v2v:
        hlp, RV_all = v2v_helpers(st, cfg)
        RV = RV_all[act]
    else:
        RV = np.zeros(A)
    PA = 10 ** ((A2A_P_DBM - 30) / 10)
    PV = 10 ** ((V2V_P_DBM - 30) / 10)

    # variable layout per vehicle: go, gI, gU[0..U-1], gV, T, X
    nv_i = 3 + U + 2
    io = np.arange(A) * nv_i
    iI, iU0, iV, iT, iX = io + 1, io + 2, io + 2 + U, io + 3 + U, io + 4 + U
    cap_U = cfg.cap_uav_bits
    qI, qU = np.zeros(A), np.zeros((A, U))
    best = None
    for _ in range(iters):
        cost = np.zeros(A * nv_i)
        with np.errstate(divide="ignore", invalid="ignore"):
            cost[io] = cfg.w_energy * cfg.kappa * cfg.f_veh ** 2 * c * D
            cost[iI] = cfg.w_energy * (np.where(RI > 0, PI * D / RI, 0) + cfg.kappa * cfg.f_bs ** 2 * c * D)
            for v in range(U):
                fwd = np.where((own >= 0) & (own != v) & np.isfinite(RA[np.maximum(own, 0), v]),
                               PA * D / RA[np.maximum(own, 0), v], 0)
                cost[iU0 + v] = cfg.w_energy * (np.where(RU > 0, PU * D / RU, 0) +
                                                cfg.kappa * cfg.f_uav ** 2 * c * D + fwd)
            cost[iV] = cfg.w_energy * (np.where(RV > 0, PV * D / RV, 0) + cfg.kappa * cfg.f_veh ** 2 * c * D)
        cost[iT] = cfg.w_delay / cfg.t_max
        cost[iX] = cfg.w_penalty
        rows, cols, vals, b = [], [], [], []
        r = 0

        def add(cs, vs, rhs):
            nonlocal r
            rows.extend([r] * len(cs)); cols.extend(cs); vals.extend(vs); b.append(rhs); r += 1

        bounds = []
        for i in range(A):
            u = own[i]
            add([io[i], iT[i]], [D[i] * c / cfg.f_veh, -1], 0.0)
            if RI[i] > 0:
                add([iI[i], iT[i]], [D[i] / RI[i] + D[i] * c / cfg.f_bs, -1], -qI[i])
            allowed = []
            if u >= 0:
                allowed = [u] if a2a is None else list(range(U))
            for v in allowed:
                cs = [iU0[i] + w for w in allowed] + [iT[i]]
                vs = [D[i] / RU[i]] * len(allowed) + [-1]
                k = allowed.index(v)
                extra = D[i] * c / cfg.f_uav
                if v != u and np.isfinite(RA[u, v]):
                    extra += D[i] / RA[u, v]
                vs[k] += extra
                add(cs, vs, -qU[i, v])
            if RV[i] > 0:
                add([iV[i], iT[i]], [D[i] / RV[i] + D[i] * c / cfg.f_veh, -1], 0.0)
                add([iV[i]], [D[i]], cfg.f_veh * cfg.dt / c)
            add([iT[i], iX[i]], [1, -1], cfg.t_max)
            bi = [(0, 1), (0, 1 if RI[i] > 0 else 0)]
            bi += [(0, 1 if v in allowed else 0) for v in range(U)]
            bi += [(0, 1 if RV[i] > 0 else 0), (0, None), (0, None)]
            bounds += bi
        add(list(iI), list(D), cfg.cap_bs_bits)
        for v in range(U):
            add(list(iU0 + v), list(D), cap_U)
        n = A * nv_i
        Aub = csr_matrix((vals, (rows, cols)), shape=(r, n))
        eq_cols = np.concatenate([np.stack([io, iI, iV], 1), np.stack([iU0 + v for v in range(U)], 1)], 1)
        Aeq = csr_matrix((np.ones(eq_cols.size), (np.repeat(np.arange(A), eq_cols.shape[1]), eq_cols.ravel())),
                         shape=(A, n))
        res = linprog(cost, A_ub=Aub, b_ub=b, A_eq=Aeq, b_eq=np.ones(A), bounds=bounds, method="highs")
        if res.status != 0:
            break
        x = np.clip(res.x, 0, None)
        go, gI, gV = x[io], x[iI], x[iV]
        gU = np.stack([x[iU0 + v] for v in range(U)], 1)                  # (A, U)

        # true simulation
        T_loc = go * D * c / cfg.f_veh
        finI, nqI = np.zeros(A), np.zeros(A)
        use = gI > 1e-7
        if use.any():
            arr = gI[use] * D[use] / RI[use]
            s, f = _fifo(arr, gI[use] * D[use] * c, cfg.f_bs, cfg.node_policy)
            finI[use], nqI[use] = f, s - arr
        finU, nqU = np.zeros((A, U)), np.zeros((A, U))
        up = np.where(RU > 0, D * gU.sum(1) / np.where(RU > 0, RU, 1), 0)
        for v in range(U):
            idx = np.where(gU[:, v] > 1e-7)[0]
            if not len(idx):
                continue
            arr = up[idx].copy()
            for j, i in enumerate(idx):
                if own[i] != v and np.isfinite(RA[own[i], v]):
                    arr[j] += D[i] * gU[i, v] / RA[own[i], v]
            s, f = _fifo(arr, gU[idx, v] * D[idx] * c, cfg.f_uav, cfg.node_policy)
            finU[idx, v], nqU[idx, v] = f, s - arr
        with np.errstate(divide="ignore", invalid="ignore"):
            finV = np.where(gV > 1e-7, D * gV / np.where(RV > 0, RV, 1) + D * gV * c / cfg.f_veh, 0)
        T = np.maximum.reduce([T_loc, finI, finU.max(1), finV])
        with np.errstate(divide="ignore", invalid="ignore"):
            E = (cfg.kappa * c * D * (cfg.f_veh ** 2 * (go + gV) + cfg.f_bs ** 2 * gI + cfg.f_uav ** 2 * gU.sum(1))).sum()
            E += np.where(use, PI * gI * D / RI, 0).sum() + np.where(gU.sum(1) > 1e-7, PU * up, 0).sum()
            E += np.where(gV > 1e-7, PV * D * gV / np.where(RV > 0, RV, 1), 0).sum() + st.E_flight
        J = cfg.w_delay * (T / cfg.t_max).sum() + cfg.w_energy * E + cfg.w_penalty * np.maximum(T - cfg.t_max, 0).sum()
        cand = dict(J=float(J), success=float((T <= cfg.t_max + 1e-9).mean()),
                    n_fail=int((T > cfg.t_max + 1e-9).sum()),
                    fwd_share=float(sum(gU[i, v] * D[i] for i in range(A) for v in range(U) if v != own[i])
                                    / max(D.sum(), 1)),
                    v2v_share=float((gV * D).sum() / max(D.sum(), 1)))
        if best is None or cand["J"] < best["J"]:
            best = cand
        qI = np.where(use, nqI, 0.0)
        qU = np.where(gU > 1e-7, nqU, 0.0)
    return best
