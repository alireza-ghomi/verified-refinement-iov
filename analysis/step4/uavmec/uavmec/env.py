"""Vehicular mobility, task generation, channel model and UAV association."""
from dataclasses import dataclass
import numpy as np
from .config import Config
from .trajectory import plan_all

DIRS = np.array([[1, 0], [-1, 0], [0, 1], [0, -1]], float)


@dataclass
class SlotState:
    veh: np.ndarray        # (M, 2) vehicle xy
    D: np.ndarray          # (M,) task size in bits
    uav: np.ndarray        # (U, 3) UAV xyz
    gI: np.ndarray         # (M, R) linear channel gain vehicle->BS per RB (incl. antennas)
    gU: np.ndarray         # (M, U, R) linear gain vehicle->UAV per RB
    assoc: np.ndarray      # (M,) associated UAV or -1
    pl_U: np.ndarray       # (M, U) average G2A path loss [dB] (for the state)
    pl_I: np.ndarray       # (M,) V2I large-scale loss [dB]
    E_flight: float        # UAV flight energy in this slot [J]


def _uav_flight_energy(prev, new, dt):
    """Rotary-wing power model, Eqs. (5)-(7)."""
    P_hover, v_ref, c_d, m, g, c_v, alpha, P_anc = 168.5, 10.0, 0.0092, 2.0, 9.8, 1.0, 0.3, 10.0
    vxy = np.linalg.norm(new[:, :2] - prev[:, :2], axis=1) / dt
    vz = (new[:, 2] - prev[:, 2]) / dt
    Ph = P_hover / (1 + (vxy / v_ref) ** 2) + c_d * vxy ** 3
    Pv = np.where(vz > 0, m * g * vz + c_v * vz ** 2, alpha * m * g * vz)
    return float(((Ph + Pv + P_anc) * dt).sum())


class Episode:
    """Generates a sequence of SlotStates for one random seed and a target load (Mb/slot)."""

    def __init__(self, cfg: Config, seed: int, load_mb: float, planner=None):
        """planner(prev_uav, veh_xy, D_mb, cfg) -> new UAV positions (default: the paper's
        sequential scheme).  The planner draws no random numbers, so mobility, tasks and
        channels are identical across planners (common random numbers)."""
        self.planner = planner or plan_all
        self.cfg, self.rng, self.load = cfg, np.random.default_rng(seed), load_mb
        c, rng = cfg, self.rng
        roads = np.array(c.roads)
        # vehicles start on random roads, random direction
        horiz = rng.random(c.M) < 0.5
        self.dir = np.zeros((c.M, 2))
        self.pos = np.zeros((c.M, 2))
        for m in range(c.M):
            r = rng.choice(roads)
            t = rng.uniform(0, c.area)
            sgn = rng.choice([-1, 1])
            if horiz[m]:
                self.pos[m] = (t, r); self.dir[m] = (sgn, 0)
            else:
                self.pos[m] = (r, t); self.dir[m] = (0, sgn)
        mu, sd = (c.v_min + c.v_max) / 2, (c.v_max - c.v_min) / 4
        self.speed = np.clip(rng.normal(mu, sd, c.M), c.v_min, c.v_max)
        self.shadow = rng.normal(0, c.shadow_std_db, c.M)
        # UAVs start on a ring around the centre, at the minimum altitude
        ang = np.linspace(0, 2 * np.pi, c.U, endpoint=False)
        self.uav = np.stack([150 + 80 * np.cos(ang), 150 + 80 * np.sin(ang),
                             np.full(c.U, c.z_min)], 1)

    # mobility
    def _move(self):
        c, rng, roads = self.cfg, self.rng, np.array(self.cfg.roads)
        for m in range(c.M):
            step = self.speed[m] * c.dt
            p, d = self.pos[m], self.dir[m]
            axis = 0 if d[0] != 0 else 1
            cur = p[axis]
            new = cur + d[axis] * step
            lo, hi = min(cur, new), max(cur, new)
            crossing = [r for r in roads if lo < r <= hi] if d[axis] > 0 else \
                       [r for r in roads if lo <= r < hi]
            turned = False
            if crossing and rng.random() < c.turn_prob:
                r = crossing[0] if d[axis] > 0 else crossing[-1]
                rem = step - abs(r - cur)
                p[axis] = r
                other = 1 - axis
                sgn = rng.choice([-1, 1])
                nd = np.zeros(2); nd[other] = sgn
                p[other] += sgn * rem
                self.dir[m] = nd
                turned = True
            if not turned:
                p[axis] = new
            self.pos[m] = np.mod(p, c.area)    # re-enter at the opposite boundary
            # shadowing AR(1) update
            rho = np.exp(-step / c.shadow_decorr)
            self.shadow[m] = rho * self.shadow[m] + np.sqrt(1 - rho ** 2) * rng.normal(0, c.shadow_std_db)

    # tasks
    def _tasks(self):
        c, rng = self.cfg, self.rng
        lv = np.array(c.task_levels)
        target = self.load
        probs = np.array([0.25, 0.25, 0.25, 0.25])
        idx = rng.choice(len(lv), c.M, p=probs)
        # adjust single vehicles up/down one level until the total hits the target load
        for _ in range(10000):
            s = lv[idx].sum()
            if abs(s - target) < 1e-9:
                break
            m = rng.integers(c.M)
            if s < target and idx[m] < len(lv) - 1 and lv[idx[m] + 1] - lv[idx[m]] <= target - s + 1e-9:
                idx[m] += 1
            elif s > target and idx[m] > 0 and lv[idx[m]] - lv[idx[m] - 1] <= s - target + 1e-9:
                idx[m] -= 1
        return lv[idx] * 1e6

    # channels
    def _channels(self, D):
        c, rng = self.cfg, self.rng
        R = c.n_rb
        bs = np.array(c.bs_pos)
        dI = np.sqrt(((self.pos - bs[:2]) ** 2).sum(1) + (bs[2] - c.veh_ant_h) ** 2)
        plI = 128.1 + 37.6 * np.log10(dI / 1000) - self.shadow
        ray = (rng.normal(size=(c.M, R)) ** 2 + rng.normal(size=(c.M, R)) ** 2) / 2
        gI = 10 ** ((-plI + c.g_veh_db + c.g_bs_db) / 10)[:, None] * ray

        dh = np.linalg.norm(self.pos[:, None, :] - self.uav[None, :, :2], axis=2)
        dz = self.uav[None, :, 2] - c.veh_ant_h
        d3 = np.sqrt(dh ** 2 + dz ** 2)
        elev = np.degrees(np.arcsin(dz / d3))
        p_los = 1 / (1 + c.a_los * np.exp(-c.b_los * (elev - c.a_los)))
        fspl = 20 * np.log10(4 * np.pi * d3 * c.fc / 3e8)
        plU = fspl + p_los * c.eta_los_db + (1 - p_los) * c.eta_nlos_db      # Eq. (17)
        K = c.rician_K
        h = np.sqrt(K / (K + 1)) + np.sqrt(1 / (K + 1)) * (
            rng.normal(size=(c.M, c.U, R)) + 1j * rng.normal(size=(c.M, c.U, R))) / np.sqrt(2)
        # NOTE: the received power uses the path loss (the paper's Eq. (20) writes the
        # transmit power in the SNR, which drops the G2A path loss -- corrected here).
        gU = 10 ** ((-plU + c.g_veh_db + c.g_uav_db) / 10)[..., None] * np.abs(h) ** 2

        # coverage and joint load/channel-aware association (Sec. II-C)
        covered = dh <= self.uav[None, :, 2] * c.tan_theta
        load_u = np.array([(D * covered[:, u]).sum() for u in range(c.U)])
        ln = load_u / max(load_u.max(), 1)
        pn = (plU - plU.min()) / max(np.ptp(plU), 1e-9)
        cost = c.lam_load * ln[None, :] + c.lam_pl * pn
        cost = np.where(covered, cost, np.inf)
        assoc = np.where(covered.any(1), cost.argmin(1), -1)
        return gI, gU, assoc, plU, plI

    def step(self) -> SlotState:
        c = self.cfg
        self._move()
        D = self._tasks()
        prev = self.uav.copy()
        if getattr(self.planner, "needs_episode", False):     # predictive planners read velocities
            self.uav = self.planner(self.uav, self.pos, D / 1e6, c, ep=self)
        else:
            self.uav = self.planner(self.uav, self.pos, D / 1e6, c)
        E_fl = _uav_flight_energy(prev, self.uav, c.dt)
        gI, gU, assoc, plU, plI = self._channels(D)
        return SlotState(self.pos.copy(), D, self.uav.copy(), gI, gU, assoc, plU, plI, E_fl)


def make_episode(cfg, seed, load_mb, n_slots):
    ep = Episode(cfg, seed, load_mb)
    return [ep.step() for _ in range(n_slots)]
