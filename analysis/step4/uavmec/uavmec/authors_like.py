"""'authors_like' mode: this simulator's mobility, tasks, UAV planning, shadowing and association, with the
radio model and data layout of the authors' code (arXiv:2605.04436), so their evaluator runs unchanged.

Each slot becomes a frame in the authors' JSON layout (task_loads, v2u_connection_matrix, v2i_abs,
v2i_fast_fading, v2u_pathloss, v2u_fast_fading, Qi, Qu, detailed_allocation, power_matrix, ...).
Differences from the authors' code that remain are listed in analysis/step4/step4_summary.md.
"""
import json
import math
import os
import numpy as np
from .config import Config
from .env import Episode, SlotState

N_RB = 55
N_SLOTS_RB = 2               # the authors' two timeslots: 110 (slot, RB) units
P_MIN_DBM, P_MAX_DBM = 9.0, 23.0   # range of the powers in the authors' saved frames
A_LOS, B_LOS, ETA_LOS, ETA_NLOS, F_V, V_C = 9.61, 0.16, 1.0, 20.0, 2.4e9, 3e8   # test_channal.py
Q_TABLE = os.path.join(os.path.dirname(__file__), "..", "models", "authors_like_q.json")


def rayleigh_db(rng, shape):
    h = 1 / np.sqrt(2) * (rng.normal(size=shape) + 1j * rng.normal(size=shape))
    return 20 * np.log10(np.abs(h))


def rician_db(rng, shape, K=5.0):
    h_los = np.exp(1j * rng.uniform(0, 2 * np.pi, size=shape))
    h_ray = 1 / np.sqrt(2) * (rng.normal(size=shape) + 1j * rng.normal(size=shape))
    return 20 * np.log10(np.abs(np.sqrt(K / (K + 1)) * h_los + np.sqrt(1 / (K + 1)) * h_ray))


def v2u_pathloss(veh, uav):
    """V2UChannel.update_pathloss of the authors (elevation from z / 3-D distance)."""
    M, U = len(veh), len(uav)
    out = np.zeros((M, U))
    for v in range(M):
        for u in range(U):
            dx, dy, dz = uav[u, 0] - veh[v, 0], uav[u, 1] - veh[v, 1], uav[u, 2] - 1.5
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            ratio = max(min(uav[u, 2] / (d + 1e-7), 1.0), -1.0)
            ang = np.degrees(math.asin(ratio))
            p_los = 1 / (1 + A_LOS * np.exp(-B_LOS * (ang - A_LOS)))
            fspl = 20 * np.log10(4 * np.pi * d * F_V / V_C)
            out[v, u] = fspl + p_los * (ETA_LOS - ETA_NLOS) + ETA_NLOS
    return out


class AuthorsLikeEpisode(Episode):
    def _channels(self, D):
        c, rng = self.cfg, self.rng
        bs = np.array(c.bs_pos)
        dI = np.sqrt(((self.pos - bs[:2]) ** 2).sum(1) + (bs[2] - c.veh_ant_h) ** 2)
        abs_i = 128.1 + 37.6 * np.log10(dI / 1000) + self.shadow       # authors: PathLoss + Shadow
        ff_i = rayleigh_db(rng, (c.M, N_RB))
        pl_u = v2u_pathloss(self.pos, self.uav)
        ff_u = rician_db(rng, (c.M, c.U, N_RB))
        dh = np.linalg.norm(self.pos[:, None, :] - self.uav[None, :, :2], axis=2)
        covered = dh <= self.uav[None, :, 2] * c.tan_theta
        load_u = np.array([(D * covered[:, u]).sum() for u in range(c.U)])
        ln = load_u / max(load_u.max(), 1)
        pn = (pl_u - pl_u.min()) / max(np.ptp(pl_u), 1e-9)
        cost = np.where(covered, c.lam_load * ln[None, :] + c.lam_pl * pn, np.inf)
        assoc = np.where(covered.any(1), cost.argmin(1), -1)
        self._radio = (abs_i, ff_i, pl_u, ff_u)
        return np.zeros((c.M, 1)), np.zeros((c.M, c.U, 1)), assoc, pl_u, abs_i

    def frame(self):
        st = self.step()
        abs_i, ff_i, pl_u, ff_u = self._radio
        load = int(round(self.load))
        q = q_table()
        d_mb = st.D / 1e6
        qi = np.array([q["Qi"][str(load)].get(str(x), 0.0) if x > 0 else 0.0 for x in d_mb])
        qu = np.array([q["Qu"][str(load)].get(str(x), 0.0) if x > 0 else 0.0 for x in d_mb])
        conn = np.zeros((self.cfg.M, self.cfg.U), int)
        conn[st.assoc >= 0, st.assoc[st.assoc >= 0]] = 1
        dir_idx = np.array([{(1, 0): 0, (-1, 0): 1, (0, 1): 2, (0, -1): 3}[tuple(int(x) for x in d)] for d in self.dir])
        raw = dict(task_loads=d_mb.tolist(), v2u_connection_matrix=conn.tolist(), v2i_abs=abs_i.tolist(), v2i_fast_fading=ff_i.tolist(),
                   v2u_pathloss=pl_u.tolist(), v2u_fast_fading=ff_u.tolist(), Qi=qi.tolist(), Qu=qu.tolist(),
                   veh_positions=st.veh.tolist(), uav_positions=st.uav.tolist(), veh_dir=dir_idx.tolist(), veh_speed=self.speed.tolist(),
                   total_uav_flight_energy=st.E_flight)
        return raw, st


_Q = None


def q_table():
    global _Q
    if _Q is None:
        _Q = json.load(open(Q_TABLE, encoding="utf-8"))
    return _Q


def make_episode(cfg, seed, load_mb, n_slots):
    ep = AuthorsLikeEpisode(cfg, seed, load_mb)
    return [ep.frame() for _ in range(n_slots)]


def _largest_remainder(w, total):
    x = w / w.sum() * total
    q = np.floor(x).astype(int)
    q[np.argsort(-(x - q))[:total - q.sum()]] += 1
    return q


def action_to_alloc(act, raw, cfg):
    """Same scheme as alloc.action_to_alloc, on the authors' 110 units. Every link gets one unit first
    (the authors' saved allocations never leave a loaded link empty), the rest follow the priorities;
    each link takes its lowest-loss free units (loss = large-scale loss + fast fading, authors' sign)."""
    d = np.array(raw["task_loads"])
    conn = np.array(raw["v2u_connection_matrix"])
    abs_i, ff_i = np.array(raw["v2i_abs"]), np.array(raw["v2i_fast_fading"])
    pl_u, ff_u = np.array(raw["v2u_pathloss"]), np.array(raw["v2u_fast_fading"])
    act = act.copy()
    act[:, 2:] = act[:, 2:] + 1e-4 * (d / max(d.max(), 1.0))[:, None]
    p_i = P_MIN_DBM + (P_MAX_DBM - P_MIN_DBM) * act[:, 0]
    p_u = P_MIN_DBM + (P_MAX_DBM - P_MIN_DBM) * act[:, 1]
    links = [("i", v, None, act[v, 2] + 1e-3) for v in np.where(d > 0)[0]]
    links += [("u", v, int(np.where(conn[v] == 1)[0][0]), act[v, 3] + 1e-3) for v in np.where((d > 0) & (conn.sum(1) > 0))[0]]
    total = N_RB * N_SLOTS_RB
    q = 1 + _largest_remainder(np.array([x[3] for x in links]), total - len(links))
    free = {(t, r) for t in range(N_SLOTS_RB) for r in range(N_RB)}
    v2i, v2u = {}, {}
    for k in np.argsort([-x[3] for x in links], kind="stable"):
        kind, v, u, _ = links[k]
        loss = (lambda tr: abs_i[v] + ff_i[v, tr[1]]) if kind == "i" else (lambda tr: pl_u[v, u] + ff_u[v, u, tr[1]])
        pick = sorted(free, key=lambda tr: (loss(tr), tr))[:q[k]]
        free -= set(pick)
        if kind == "i":
            v2i[str(v)] = [list(x) for x in pick]
        else:
            v2u.setdefault(str(v), {})[str(u)] = [list(x) for x in pick]
    return dict(v2i=v2i, v2u=v2u), dict(V2I_power_dBm=p_i.tolist(), V2U_power_dBm=p_u.tolist())
