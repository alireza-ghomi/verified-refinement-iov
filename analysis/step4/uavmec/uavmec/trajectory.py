"""Sequential distributed UAV trajectory planning (Sec. III-A of the paper).

Problem (48) is a convex SOCP in (x, y, z, s, r, N). Because r_j = -4 D_j^2 s_j at the
optimum (with r_min = -16 and D_j <= 2 Mb), and because for fixed (x, y, z) the optimal
(s_j, N_j) of each vehicle solve a 2-variable LP, problem (48) is *equivalent* to

    min_{x,y,z}  sum_j phi_j( ||p_j - p|| - z tan(theta) ) + beta3 z + J_eng(x, y, z)

where phi_j is the (convex, non-decreasing, piecewise-linear) value function of that LP.
The composition is convex, so the 3-variable problem has no spurious local minima.  We
solve it on a dense grid over the (convex) feasible set followed by a local grid
refinement, which is exact up to the grid tolerance (0.05 m / 0.05 m in the refinement).
This avoids a dependency on an SOCP solver while solving the same problem.
"""
import numpy as np

BETA1, BETA2, BETA3 = 1.0, 0.05, 0.02
M_LIN, N_MAX = 40.0, 80.0
C_XY, C_UP, C_DOWN = 0.002, 0.02, 0.005


def _phi(e, a):
    """Value of min_{s,N} -a s + BETA2 N  s.t. e <= M_LIN (1-s) + N, s in [0,1], N in [0,N_MAX].
    Vectorised over e (..., n) and a (n,)."""
    e = np.maximum(e, 0.0)
    c1 = a / M_LIN               # cost per metre when lowering s
    c2 = BETA2                   # cost per metre when raising N
    cheap_first_s = c1 <= c2
    # cover e metres with the cheaper resource first
    cap1 = np.where(cheap_first_s, M_LIN, N_MAX)
    cost1 = np.where(cheap_first_s, c1, c2)
    cost2 = np.where(cheap_first_s, c2, c1)
    used1 = np.minimum(e, cap1)
    used2 = np.maximum(e - cap1, 0.0)        # bounded since M_LIN + N_MAX exceeds any gap here
    return -a + cost1 * used1 + cost2 * used2


def _objective(X, Y, Z, veh_xy, a, prev, tan_t):
    # X, Y, Z: broadcastable grids
    obj = BETA3 * Z + C_XY * ((X - prev[0]) ** 2 + (Y - prev[1]) ** 2)
    dz = Z - prev[2]
    obj = obj + C_UP * np.maximum(dz, 0) + C_DOWN * np.maximum(-dz, 0)
    if len(a):
        d = np.sqrt((X[..., None] - veh_xy[:, 0]) ** 2 + (Y[..., None] - veh_xy[:, 1]) ** 2)
        obj = obj + _phi(d - Z[..., None] * tan_t, a).sum(-1)
    return obj


def _feasible(X, Y, Z, prev, others, cfg):
    ok = (X - prev[0]) ** 2 + (Y - prev[1]) ** 2 <= cfg.lh_max ** 2 + 1e-9
    ok &= (X >= 0) & (X <= cfg.area) & (Y >= 0) & (Y <= cfg.area)
    ok &= (Z >= cfg.z_min) & (Z <= cfg.z_max) & (np.abs(Z - prev[2]) <= cfg.lv_max + 1e-9)
    for q in others:  # tangent (half-plane) collision-avoidance constraints, Fig. 2
        n = prev[:2] - q[:2]
        n = n / max(np.linalg.norm(n), 1e-9)
        ok &= (X - q[0]) * n[0] + (Y - q[1]) * n[1] >= cfg.d_min - 1e-9
    return ok


def plan_one(prev, others, veh_xy, D_mb, cfg):
    a = 4.0 * BETA1 * D_mb ** 2
    tan_t = cfg.tan_theta
    best = None
    for step_h, step_v, span_h, span_v, center in (
        (1.0, 1.0, cfg.lh_max, cfg.lv_max, prev),
        (0.05, 0.05, 1.0, 1.0, None),
    ):
        c = prev if center is not None else best
        xs = np.arange(c[0] - span_h, c[0] + span_h + 1e-9, step_h)
        ys = np.arange(c[1] - span_h, c[1] + span_h + 1e-9, step_h)
        zs = np.arange(c[2] - span_v, c[2] + span_v + 1e-9, step_v)
        X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
        feas = _feasible(X, Y, Z, prev, others, cfg)
        if not feas.any():
            if best is None:
                return prev.copy()
            break
        obj = np.where(feas, _objective(X, Y, Z, veh_xy, a, prev, tan_t), np.inf)
        i = np.unravel_index(np.argmin(obj), obj.shape)
        best = np.array([X[i], Y[i], Z[i]])
    return best


def plan_all(uav_pos, veh_xy, D_mb, cfg):
    """Sequential distributed planning with cooperative masking of covered vehicles."""
    new = uav_pos.copy()
    covered = np.zeros(len(veh_xy), bool)
    for u in range(len(uav_pos)):
        prev = uav_pos[u]
        others = [new[v] for v in range(len(uav_pos)) if v != u]
        d = np.linalg.norm(veh_xy - prev[:2], axis=1)
        local = (d <= cfg.sense_range) & (~covered) & (D_mb > 0)
        new[u] = plan_one(prev, others, veh_xy[local], D_mb[local], cfg)
        r = new[u][2] * cfg.tan_theta
        covered |= np.linalg.norm(veh_xy - new[u][:2], axis=1) <= r
    return new
