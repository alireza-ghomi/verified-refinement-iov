"""Resource-block / power allocation: data structure, SINR/rate computation, the DRL
action->allocation mapping of the paper, and the atomic edit actions used by proposers."""
from dataclasses import dataclass
import numpy as np


@dataclass
class Alloc:
    rbI: np.ndarray    # (R,) vehicle using RB r on its V2I link, -1 if none
    rbU: np.ndarray    # (U, R) vehicle using RB r on its G2A link to UAV u, -1 if none
    PI: np.ndarray     # (M,) total V2I transmit power [W]
    PU: np.ndarray     # (M,) total G2A transmit power [W]

    def copy(self):
        return Alloc(self.rbI.copy(), self.rbU.copy(), self.PI.copy(), self.PU.copy())

    def key(self):
        return (self.rbI.tobytes(), self.rbU.tobytes(),
                np.round(self.PI, 9).tobytes(), np.round(self.PU, 9).tobytes())


def dbm2w(x):
    return 10 ** ((np.asarray(x) - 30) / 10)


def w2dbm(x):
    return 10 * np.log10(np.maximum(x, 1e-15)) + 30


def pools(cfg):
    """RB index sets usable by V2I and by G2A links."""
    R = cfg.n_rb
    if cfg.spectrum == "orthogonal":
        return np.arange(R), np.arange(R)
    n = cfg.n_rb_v2i_reuse
    return np.arange(n), np.arange(n, R)


def rates(a: Alloc, st, cfg):
    """Per-vehicle V2I and G2A rates [bit/s] with exact SINR (incl. inter-cell interference)."""
    M, U, R = len(st.D), st.gU.shape[1], cfg.n_rb
    N0, B = cfg.noise_w, cfg.B_rb
    nI = np.bincount(a.rbI[a.rbI >= 0], minlength=M)
    nU = np.bincount(a.rbU[a.rbU >= 0], minlength=M)
    RI = np.zeros(M)
    r_idx = np.where(a.rbI >= 0)[0]
    if len(r_idx):
        m = a.rbI[r_idx]
        p = a.PI[m] / nI[m]
        np.add.at(RI, m, B * np.log2(1 + p * st.gI[m, r_idx] / N0))
    RU = np.zeros(M)
    used = a.rbU >= 0
    if used.any():
        # per-RB transmit power of the user of (u, r)
        prb = np.zeros((U, R))
        uu, rr = np.where(used)
        mm = a.rbU[uu, rr]
        prb[uu, rr] = a.PU[mm] / nU[mm]
        # received power at UAV v from the user of (u, r):  rx[u, v, r]
        rx = np.zeros((U, U, R))
        rx[uu, :, rr] = prb[uu, rr][:, None] * st.gU[mm, :, rr]
        total = rx.sum(0)                                     # (v, r) all signals at UAV v
        sig = rx[uu, uu, rr]
        interf = total[uu, rr] - sig
        sinr = sig / (N0 + interf)
        np.add.at(RU, mm, B * np.log2(1 + sinr))
    return RI, RU, nI, nU


# DRL action mapping
def _largest_remainder(w, total):
    if w.sum() <= 0 or total <= 0:
        return np.zeros(len(w), int)
    x = w / w.sum() * total
    q = np.floor(x).astype(int)
    rem = total - q.sum()
    q[np.argsort(-(x - q))[:rem]] += 1
    return q


def action_to_alloc(act, st, cfg):
    """act: (M, 4) in (0,1): [V2I power, G2A power, V2I priority, G2A priority].
    RB quotas follow the priority weights (largest remainder); specific RBs are then
    assigned greedily by channel gain, as described in Sec. III-B-1 of the paper."""
    M, U, R = len(st.D), st.gU.shape[1], cfg.n_rb
    span = cfg.p_max_dbm - cfg.p_min_dbm
    # deterministic tie-break by task size: equal priorities degrade gracefully instead of
    # starving one link type (ties would otherwise always favour V2I links)
    act = act.copy()
    act[:, 2:] = act[:, 2:] + 1e-4 * (st.D / max(st.D.max(), 1.0))[:, None]
    PI = dbm2w(cfg.p_min_dbm + span * act[:, 0])
    PU = dbm2w(cfg.p_min_dbm + span * act[:, 1])
    rbI, rbU = -np.ones(R, int), -np.ones((U, R), int)
    active = st.D > 0
    vI = np.where(active)[0]
    vU = np.where(active & (st.assoc >= 0))[0]
    poolI, poolU = pools(cfg)
    if cfg.spectrum == "orthogonal":
        links = [("I", m, act[m, 2] + 1e-3) for m in vI] + [("U", m, act[m, 3] + 1e-3) for m in vU]
        q = _largest_remainder(np.array([l[2] for l in links]), R)
        free = np.ones(R, bool)
        for k in np.argsort([-l[2] for l in links]):
            kind, m, _ = links[k]
            g = st.gI[m] if kind == "I" else st.gU[m, st.assoc[m]]
            cand = np.where(free)[0]
            pick = cand[np.argsort(-g[cand])[:q[k]]]
            free[pick] = False
            if kind == "I":
                rbI[pick] = m
            else:
                rbU[st.assoc[m], pick] = m
    else:
        q = _largest_remainder(act[vI, 2] + 1e-3, len(poolI))
        free = np.ones(R, bool)
        for k in np.argsort(-act[vI, 2]):
            m = vI[k]
            cand = poolI[free[poolI]]
            pick = cand[np.argsort(-st.gI[m, cand])[:q[k]]]
            free[pick] = False
            rbI[pick] = m
        for u in range(U):
            vu = vU[st.assoc[vU] == u]
            if not len(vu):
                continue
            q = _largest_remainder(act[vu, 3] + 1e-3, len(poolU))
            freeu = np.ones(R, bool)
            for k in np.argsort(-act[vu, 3]):
                m = vu[k]
                cand = poolU[freeu[poolU]]
                pick = cand[np.argsort(-st.gU[m, u, cand])[:q[k]]]
                freeu[pick] = False
                rbU[u, pick] = m
    return Alloc(rbI, rbU, PI, PU)


def equal_alloc(st, cfg):
    """Non-learning baseline ("LoadProp"): RB priority proportional to task size on both
    links, maximum power.  (Identical priorities are avoided on purpose: with more links
    than RBs, ties would be broken in favour of V2I links and starve every G2A link.)"""
    w = 0.05 + 0.9 * st.D / max(st.D.max(), 1.0)
    act = np.stack([np.ones_like(w), np.ones_like(w), w, w], 1)
    return action_to_alloc(act, st, cfg)


# atomic edit actions
# ("transfer", src_kind, src_m, dst_kind, dst_m)  src_kind may be "free" (src_m = -1)
# ("reclaim",  src_kind, src_m, dst_kind, dst_m)  like transfer, source may become empty
# ("power", kind, m, dbm)
def link_rbs(a, kind, m, st):
    if kind == "I":
        return np.where(a.rbI == m)[0]
    return np.where(a.rbU[st.assoc[m]] == m)[0]


def apply_action(a: Alloc, act, st, cfg):
    """Return a new Alloc with the action applied, or None if the action is invalid
    (deterministic constraint checker: pools, association, >=1 RB kept, power bounds)."""
    poolI, poolU = pools(cfg)
    if act[0] == "power":
        _, kind, m, dbm = act
        if not (0 <= m < len(st.D)) or st.D[m] <= 0:
            return None
        if kind == "U" and st.assoc[m] < 0:
            return None
        dbm = float(np.clip(dbm, cfg.p_min_dbm, cfg.p_max_dbm))
        b = a.copy()
        (b.PI if kind == "I" else b.PU)[m] = dbm2w(dbm)
        return b
    if act[0] not in ("transfer", "reclaim"):
        return None
    # "reclaim" may take the last RB of the source link (meant for idle links that carry
    # no offloaded traffic); "transfer" keeps the paper's rule that the source keeps >= 1 RB.
    min_keep = 0 if act[0] == "reclaim" else 1
    _, sk, sm, dk, dm = act
    if not (0 <= dm < len(st.D)) or st.D[dm] <= 0:
        return None
    if dk == "U" and st.assoc[dm] < 0:
        return None
    dst_pool = poolI if dk == "I" else poolU
    # candidate RBs the source can give
    if sk == "free":
        if dk == "I" or cfg.spectrum == "orthogonal":
            busy = (a.rbI >= 0) | (a.rbU >= 0).any(0)
        else:
            busy = a.rbU[st.assoc[dm]] >= 0
        cand = np.array([r for r in dst_pool if not busy[r]], int)
    else:
        if not (0 <= sm < len(st.D)) or (sk == dk and sm == dm):
            return None
        if sk == "U" and st.assoc[sm] < 0:
            return None
        cand = link_rbs(a, sk, sm, st)
        if len(cand) <= min_keep:     # source must keep at least min_keep RBs
            return None
        cand = np.array([r for r in cand if r in set(dst_pool)], int)
        if cfg.spectrum == "reuse" and sk == "U" and dk == "U" and st.assoc[sm] != st.assoc[dm]:
            cand = np.array([r for r in cand if a.rbU[st.assoc[dm], r] < 0], int)
            # moving across cells: RB is freed in the source cell, taken in the target cell
    if not len(cand):
        return None
    g = st.gI[dm] if dk == "I" else st.gU[dm, st.assoc[dm]]
    r = cand[np.argmax(g[cand])]
    b = a.copy()
    if sk == "I":
        b.rbI[r] = -1
    elif sk == "U":
        b.rbU[st.assoc[sm], r] = -1
    if dk == "I":
        b.rbI[r] = dm
    else:
        b.rbU[st.assoc[dm], r] = dm
    if not is_valid(b, st, cfg):
        return None
    return b


def is_valid(a, st, cfg):
    poolI, poolU = pools(cfg)
    R = cfg.n_rb
    usedI = a.rbI >= 0
    usedU = a.rbU >= 0
    if usedI[np.setdiff1d(np.arange(R), poolI)].any():
        return False
    if usedU[:, np.setdiff1d(np.arange(R), poolU)].any():
        return False
    if cfg.spectrum == "orthogonal":
        if (usedI.astype(int) + usedU.sum(0) > 1).any():
            return False
    for u in range(a.rbU.shape[0]):
        ms = a.rbU[u][usedU[u]]
        if len(ms) and (st.assoc[ms] != u).any():
            return False
    if (a.PI < cfg.p_min_w * 0.999).any() or (a.PI > cfg.p_max_w * 1.001).any():
        return False
    if (a.PU < cfg.p_min_w * 0.999).any() or (a.PU > cfg.p_max_w * 1.001).any():
        return False
    return True
