"""Multi-UAV trajectory coordination.

Joint per-slot problem (relaxation of the paper's Eq. (44)-(48) for ALL UAVs at once,
each vehicle's coverage counted once):

    min_{p_u, s, N}  sum_u cost_u(p_u) + sum_{u,j} BETA2 N_uj - sum_j a_j min(1, sum_u s_uj)
    s.t.  ||p_j - p_u|| <= z_u tan(theta) + M (1 - s_uj) + N_uj     (j in sensing set S_u)
          per-UAV motion / box constraints,  pairwise collision half-planes.

* sequential(order)  : the paper's scheme -- UAVs solve one after another, vehicles covered
                       by earlier UAVs are masked (weight 0) for later ones.  Order-dependent.
* dual decomposition : dualise the coupling a_j min(1, .) with prices lambda_j in [0, a_j];
                       every UAV then solves the SAME local problem as in the paper with
                       weights lambda_j instead of a_j, in parallel; prices fall on vehicles
                       covered twice and rise on uncovered ones.  Collision constraints are
                       split at the midpoint of the previous positions so the subproblems
                       decouple.  Every iterate gives
                         - a primal value F(p)  (feasible, upper bound)
                         - a dual value  G(lambda) (lower bound, weak duality)
                       hence a per-slot optimality-gap certificate.
"""
import numpy as np
from .trajectory import _phi, _objective, BETA1, BETA2, BETA3, M_LIN, C_XY, C_UP, C_DOWN


# local solver
def _feasible_hp(X, Y, Z, prev, halfplanes, cfg):
    ok = (X - prev[0]) ** 2 + (Y - prev[1]) ** 2 <= cfg.lh_max ** 2 + 1e-9
    ok &= (X >= 0) & (X <= cfg.area) & (Y >= 0) & (Y <= cfg.area)
    ok &= (Z >= cfg.z_min) & (Z <= cfg.z_max) & (np.abs(Z - prev[2]) <= cfg.lv_max + 1e-9)
    for n, c in halfplanes:                      # p . n >= c
        ok &= X * n[0] + Y * n[1] >= c - 1e-9
    return ok


def solve_local(prev, halfplanes, veh_xy, a, cfg):
    """min over the UAV's feasible set of cost_u + sum_j phi(e_j; a_j).  Returns (p, value)."""
    tan_t = cfg.tan_theta
    best, val = None, None
    for step, span_h, span_v in ((1.0, cfg.lh_max, cfg.lv_max), (0.05, 1.0, 1.0)):
        c = prev if best is None else best
        xs = np.arange(c[0] - span_h, c[0] + span_h + 1e-9, step)
        ys = np.arange(c[1] - span_h, c[1] + span_h + 1e-9, step)
        zs = np.arange(c[2] - span_v, c[2] + span_v + 1e-9, step)
        X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
        feas = _feasible_hp(X, Y, Z, prev, halfplanes, cfg)
        if not feas.any():
            break
        obj = np.where(feas, _objective(X, Y, Z, veh_xy, a, prev, tan_t), np.inf)
        i = np.unravel_index(np.argmin(obj), obj.shape)
        best, val = np.array([X[i], Y[i], Z[i]]), float(obj[i])
    if best is None:   # cannot happen when the previous position is feasible; stay put
        best = prev.copy()
        val = float(_objective(*[np.array(v) for v in best], veh_xy, a, prev, tan_t))
    return best, val


def _cost(p, prev):
    dz = p[2] - prev[2]
    return BETA3 * p[2] + C_XY * ((p[0] - prev[0]) ** 2 + (p[1] - prev[1]) ** 2) + \
        C_UP * max(dz, 0) + C_DOWN * max(-dz, 0)


def sensing_sets(prev, veh_xy, D_mb, cfg):
    d = np.linalg.norm(veh_xy[None, :, :] - prev[:, None, :2], axis=2)
    return (d <= cfg.sense_range) & (D_mb[None, :] > 0)          # (U, M)


# objective / bounds
def primal_value(P, prev, veh_xy, D_mb, cfg):
    """Value F(P) of the relaxed joint problem at UAV positions P (optimal s, N for fixed P,
    each vehicle served by at most one UAV -- a feasible point, hence an upper bound)."""
    a = 4.0 * BETA1 * D_mb ** 2
    S = sensing_sets(prev, veh_xy, D_mb, cfg)
    F = sum(_cost(P[u], prev[u]) for u in range(len(P)))
    dh = np.linalg.norm(veh_xy[None, :, :] - P[:, None, :2], axis=2)
    e = dh - P[:, 2:3] * cfg.tan_theta                                # (U, M)
    for j in np.where(S.any(0))[0]:
        us = np.where(S[:, j])[0]
        h = BETA2 * np.maximum(e[us, j] - M_LIN, 0)                     # cost of NOT serving j from u
        serve = _phi(e[us, j], np.full(len(us), a[j])) - h
        F += h.sum() + min(0.0, serve.min())
    return F


def coverage_metrics(P, veh_xy, D_mb, cfg):
    dh = np.linalg.norm(veh_xy[None, :, :] - P[:, None, :2], axis=2)
    cov = dh <= P[:, 2:3] * cfg.tan_theta
    any_cov = cov.any(0) & (D_mb > 0)
    return dict(n_cov=int(any_cov.sum()), load_cov=float(D_mb[any_cov].sum()),
                double=int(((cov.sum(0) > 1) & (D_mb > 0)).sum()),
                mean_alt=float(P[:, 2].mean()))


# planners
def plan_sequential(prev, veh_xy, D_mb, cfg, order=None):
    U = len(prev)
    order = list(range(U)) if order is None else list(order)
    new = prev.copy()
    covered = np.zeros(len(veh_xy), bool)
    S = sensing_sets(prev, veh_xy, D_mb, cfg)
    for u in order:
        hp = []
        for v in range(U):
            if v == u:
                continue
            q = new[v]
            n = prev[u, :2] - q[:2]
            n = n / max(np.linalg.norm(n), 1e-9)
            hp.append((n, cfg.d_min + q[:2] @ n))
        local = S[u] & ~covered
        new[u], _ = solve_local(prev[u], hp, veh_xy[local], 4 * BETA1 * D_mb[local] ** 2, cfg)
        covered |= np.linalg.norm(veh_xy - new[u][:2], axis=1) <= new[u][2] * cfg.tan_theta
    return new


def midpoint_halfplanes(prev, cfg):
    U = len(prev)
    hp = [[] for _ in range(U)]
    for u in range(U):
        for v in range(u + 1, U):
            n = prev[u, :2] - prev[v, :2]
            n = n / max(np.linalg.norm(n), 1e-9)
            m = (prev[u, :2] + prev[v, :2]) / 2
            hp[u].append((n, m @ n + cfg.d_min / 2))
            hp[v].append((-n, -(m @ n) + cfg.d_min / 2))
    return hp


def s_star(e, a):
    """Optimal relaxed coverage s of the inner LP behind _phi (a subgradient of -phi in a)."""
    from .trajectory import N_MAX
    e = np.maximum(e, 0.0)
    s_cheap = 1 - np.minimum(e, M_LIN) / M_LIN
    n_cheap = 1 - np.clip(e - N_MAX, 0, M_LIN) / M_LIN
    return np.where(a / M_LIN <= BETA2, s_cheap, n_cheap)


def dual_bound(prev, veh_xy, D_mb, cfg, iters=80, alpha0=0.3):
    """Tightest lower bound found by projected subgradient ASCENT on the dual function G."""
    U = len(prev)
    a = 4.0 * BETA1 * D_mb ** 2
    S = sensing_sets(prev, veh_xy, D_mb, cfg)
    hp = midpoint_halfplanes(prev, cfg)
    lam, best_G = a.copy(), -np.inf
    for k in range(1, iters + 1):
        V, ssum = 0.0, np.zeros(len(a))
        for u in range(U):
            idx = np.where(S[u])[0]
            p, v = solve_local(prev[u], hp[u], veh_xy[idx], lam[idx], cfg)
            V += v
            e = np.linalg.norm(veh_xy[idx] - p[:2], axis=1) - p[2] * cfg.tan_theta
            ssum[idx] += s_star(e, lam[idx])
        G = V + float((lam - a)[S.any(0)].sum())
        best_G = max(best_G, G)
        lam = np.clip(lam + (alpha0 / np.sqrt(k)) * np.maximum(a, 1.0) * (1 - ssum), 0, a)
    return best_G


def plan_dual(prev, veh_xy, D_mb, cfg, iters=25, alpha0=0.5, return_info=False):
    """Price-based (dual decomposition) coordination; all UAVs solve in parallel each round."""
    U, M = len(prev), len(veh_xy)
    a = 4.0 * BETA1 * D_mb ** 2
    S = sensing_sets(prev, veh_xy, D_mb, cfg)
    hp = midpoint_halfplanes(prev, cfg)
    lam = a.copy()
    best_F, best_P, best_G = np.inf, prev.copy(), -np.inf
    hist = []
    for k in range(1, iters + 1):
        P = prev.copy()
        V = 0.0
        for u in range(U):                      # parallel in a real deployment
            P[u], v = solve_local(prev[u], hp[u], veh_xy[S[u]], lam[S[u]], cfg)
            V += v
        G = V + float((lam - a)[S.any(0)].sum())        # dual value: lower bound
        F = primal_value(P, prev, veh_xy, D_mb, cfg)    # primal value: upper bound
        best_G = max(best_G, G)
        if F < best_F:
            best_F, best_P = F, P.copy()
        hist.append((F, G))
        # price update from actual (binary) coverage counts
        dh = np.linalg.norm(veh_xy[None, :, :] - P[:, None, :2], axis=2)
        cnt = ((dh <= P[:, 2:3] * cfg.tan_theta) & S).sum(0)
        g = cnt - 1.0
        lam = np.clip(lam - (alpha0 / np.sqrt(k)) * a * g, 0.0, a)
        lam[~S.any(0)] = a[~S.any(0)]
    info = dict(F=best_F, G=best_G, gap=(best_F - best_G) / max(abs(best_G), 1e-9), hist=hist)
    return (best_P, info) if return_info else best_P


# predictive (2-step) planning
def solve_local_lookahead(prev, halfplanes, veh_now, a_now, veh_next, a_next, cfg, gamma=1.0):
    """argmin_{p1 feasible} f_now(p1) + gamma * min_{p2 reachable from p1} f_next(p2).
    f_next is evaluated on a 1 m grid over the two-step reach and the inner minimum is a
    cylindrical minimum filter (exact on the grid)."""
    from scipy.ndimage import minimum_filter
    tan_t = cfg.tan_theta
    H, V = int(cfg.lh_max), int(cfg.lv_max)
    xs = np.arange(prev[0] - 2 * H, prev[0] + 2 * H + 1e-9, 1.0)
    ys = np.arange(prev[1] - 2 * H, prev[1] + 2 * H + 1e-9, 1.0)
    zs = np.arange(prev[2] - 2 * V, prev[2] + 2 * V + 1e-9, 1.0)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    box = (X >= 0) & (X <= cfg.area) & (Y >= 0) & (Y <= cfg.area) & (Z >= cfg.z_min) & (Z <= cfg.z_max)
    fz = BETA3 * Z
    if len(a_next):
        d = np.sqrt((X[..., None] - veh_next[:, 0]) ** 2 + (Y[..., None] - veh_next[:, 1]) ** 2)
        fz = fz + _phi(d - Z[..., None] * tan_t, a_next).sum(-1)
    fz = np.where(box, fz, 1e9)
    r = np.arange(-H, H + 1)
    disk = (r[:, None] ** 2 + r[None, :] ** 2) <= H * H
    # cylinder = disk x interval -> separable: 1-D min along z, then 2-D disk min per slice
    g = minimum_filter(fz, size=(1, 1, 2 * V + 1), mode="constant", cval=1e9)
    g = minimum_filter(g, footprint=disk[:, :, None], mode="constant", cval=1e9)
    # restrict to one-step feasible p1 (the inner part of the grid)
    sl = (slice(H, 3 * H + 1), slice(H, 3 * H + 1), slice(V, 3 * V + 1))
    X1, Y1, Z1, g1 = X[sl], Y[sl], Z[sl], g[sl]
    feas = _feasible_hp(X1, Y1, Z1, prev, halfplanes, cfg)
    if not feas.any():
        return prev.copy()
    obj = _objective(X1, Y1, Z1, veh_now, a_now, prev, tan_t) + gamma * g1
    obj = np.where(feas, obj, np.inf)
    i = np.unravel_index(np.argmin(obj), obj.shape)
    return np.array([X1[i], Y1[i], Z1[i]])


def plan_lookahead(prev, veh_xy, D_mb, cfg, veh_next, D_next, order=None, gamma=1.0):
    """Sequential scheme of the paper with a 2-step objective. veh_next / D_next are the
    (predicted or oracle) vehicle positions and task sizes in the next slot."""
    U = len(prev)
    order = list(range(U)) if order is None else list(order)
    new = prev.copy()
    covered = np.zeros(len(veh_xy), bool)
    S = sensing_sets(prev, veh_xy, D_mb, cfg)
    Sn = sensing_sets(prev, veh_next, np.ones(len(veh_next)), cfg) | S
    for u in order:
        hp = []
        for v in range(U):
            if v == u:
                continue
            q = new[v]
            n = prev[u, :2] - q[:2]
            n = n / max(np.linalg.norm(n), 1e-9)
            hp.append((n, cfg.d_min + q[:2] @ n))
        loc = S[u] & ~covered
        locn = Sn[u] & ~covered & (D_next > 0)
        new[u] = solve_local_lookahead(prev[u], hp, veh_xy[loc], 4 * BETA1 * D_mb[loc] ** 2,
                                       veh_next[locn], 4 * BETA1 * D_next[locn] ** 2, cfg, gamma)
        covered |= np.linalg.norm(veh_xy - new[u][:2], axis=1) <= new[u][2] * cfg.tan_theta
    return new


def predictive_planner(prev, veh_xy, D_mb, cfg, ep):
    """Realistic 2-step planner: next vehicle positions by constant-velocity extrapolation,
    next task sizes unknown (replaced by the current mean task size)."""
    vel = ep.dir * ep.speed[:, None]
    veh_next = np.mod(veh_xy + vel * cfg.dt, cfg.area)
    D_next = np.full(len(D_mb), D_mb[D_mb > 0].mean() if (D_mb > 0).any() else 0.0)
    return plan_lookahead(prev, veh_xy, D_mb, cfg, veh_next, D_next)


predictive_planner.needs_episode = True
