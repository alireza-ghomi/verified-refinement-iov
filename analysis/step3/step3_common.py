"""Step 3 shared pieces: ergodic evaluators, inferred mobility, V2V model. Methods and E come from step2_run.py."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step2"))

import numpy as np  # noqa: E402
from scipy.optimize import linprog  # noqa: E402

import step2_run as s2  # noqa: E402

K_DRAWS = 200
DRAW_SEED = 3000
RB_HZ = 180e3
GAIN_V2I, NOISE_V2I = 3 + 8, -174 + 5
GAIN_V2U, NOISE_V2U = 3 + 3, -174 + 9
GAIN_V2V, NOISE_V2V = 3 + 3, -174 + 9
P_V2V_DBM = 23.0
FC_GHZ = 2.4  # f_v in test_channal.py
N_DB_180 = 10 * np.log10(RB_HZ)


def draw_rayleigh(k, rng):
    h = 1 / np.sqrt(2) * (rng.normal(size=k) + 1j * rng.normal(size=k))
    return 20 * np.log10(np.abs(h))


def draw_rician(k, rng, K=5.0):
    # Same construction as V2UChannel.update_fast_fading
    h_los = np.exp(1j * rng.uniform(0, 2 * np.pi, size=k))
    h_ray = 1 / np.sqrt(2) * (rng.normal(size=k) + 1j * rng.normal(size=k))
    return 20 * np.log10(np.abs(np.sqrt(K / (K + 1)) * h_los + np.sqrt(1 / (K + 1)) * h_ray))


def make_draws(k=K_DRAWS, seed=DRAW_SEED):
    rng = np.random.default_rng(seed)
    return draw_rayleigh(k, rng), draw_rician(k, rng)


FF_RAY, FF_RIC = make_draws()


def mean_capacity(snr_db, ff, sign):
    """mean_k log2(1 + SNR_k) per RB. sign=+1: authors' (loss + FF); sign=-1: physical (loss - FF)."""
    snr = 10 ** ((np.asarray(snr_db)[..., np.newaxis] - sign * ff) / 10)
    return np.log2(1 + snr).mean(axis=-1)


class ErgChannel(tuple):
    """Passes through step2's code as a 'channel' tuple. All-zero fading makes every RB look the same to the proposers."""

    def __new__(cls, f, sign, draws=None):
        obj = super().__new__(cls, (np.zeros((f.n, s2.N_RB)), np.zeros((f.n, s2.N_UAV, s2.N_RB))))
        obj.sign = sign
        obj.ray, obj.ric = draws if draws is not None else (FF_RAY, FF_RIC)
        return obj


def erg_rates(f, st, channel):
    ri = np.zeros(f.n)
    ru = np.zeros((f.n, s2.N_UAV))
    keys_i = [k for k, s in st.alloc.items() if k[0] == "i" and s]
    keys_u = [k for k, s in st.alloc.items() if k[0] == "u" and s]
    if keys_i:
        v = np.array([k[1] for k in keys_i])
        n = np.array([len(st.alloc[k]) for k in keys_i])
        snr = st.p_i[v] + GAIN_V2I - f.abs[v] - (NOISE_V2I + N_DB_180)
        ri[v] = n * RB_HZ * mean_capacity(snr, channel.ray, channel.sign) / 1e6 / s2.N_TIMESLOTS
    if keys_u:
        v = np.array([k[1] for k in keys_u])
        u = np.array([k[2] for k in keys_u])
        n = np.array([len(st.alloc[k]) for k in keys_u])
        snr = st.p_u[v] + GAIN_V2U - f.path[v, u] - (NOISE_V2U + N_DB_180)
        ru[v, u] = n * RB_HZ * mean_capacity(snr, channel.ric, channel.sign) / 1e6 / s2.N_TIMESLOTS
    return ri, ru


_authors_rates = s2.compute_rates


def compute_rates(f, st, channel):
    return erg_rates(f, st, channel) if isinstance(channel, ErgChannel) else _authors_rates(f, st, channel)


# step2's evaluate() looks this name up at call time, so its methods run unchanged on the ergodic channels.
s2.compute_rates = compute_rates


def channels(f):
    return dict(E_auth=f.true, E_erg=ErgChannel(f, +1), E_erg_phys=ErgChannel(f, -1))


def infer_mobility(frames, idx):
    """Direction (0:+x 1:-x 2:+y 3:-y, -1 unknown) and speed per vehicle, from the displacement into frame idx.

    Frame 0 has no earlier frame and uses its displacement to frame 1.
    """
    a, b = (idx - 1, idx) if idx > 0 else (0, 1)
    d = np.array(frames[b]["veh_positions"], dtype=float) - np.array(frames[a]["veh_positions"], dtype=float)
    n = len(d)
    direction = np.full(n, -1)
    speed = np.zeros(n)
    for v in range(n):
        dx, dy = d[v]
        if abs(dy) < 1e-9 and 5 <= abs(dx) <= 20:
            direction[v], speed[v] = (0 if dx > 0 else 1), abs(dx)
        elif abs(dx) < 1e-9 and 5 <= abs(dy) <= 20:
            direction[v], speed[v] = (2 if dy > 0 else 3), abs(dy)
    return direction, speed


UNIT = np.array([[1, 0], [-1, 0], [0, 1], [0, -1]], dtype=float)


def helpers_of(f_d, pos, direction, speed, v, R):
    """Idle same-direction vehicles within R now and, at constant velocity, still within R after the 1-s frame."""
    if direction[v] < 0:
        return []
    out = []
    for h in range(len(f_d)):
        if h == v or f_d[h] > 0 or direction[h] != direction[v]:
            continue
        gap = pos[h] - pos[v]
        d0 = float(np.hypot(*gap))
        d1 = float(np.hypot(*(gap + UNIT[direction[v]] * (speed[h] - speed[v]))))
        if d0 <= R and d1 <= R:
            out.append((d0, h))
    return sorted(out)


def match_helpers(f_d, pos, direction, speed, m0_delay, R):
    """Worst M0 delay first; each loaded vehicle takes its nearest free helper."""
    free = set(np.where(np.asarray(f_d) <= 0)[0].tolist())
    pairs = []
    for v in sorted(np.where(np.asarray(f_d) > 0)[0].tolist(), key=lambda x: (-m0_delay[x], x)):
        for d0, h in helpers_of(f_d, pos, direction, speed, v, R):
            if h in free:
                free.remove(h)
                pairs.append((v, h, d0))
                break
    return pairs


class ExtendedLP(s2.TaskAllocationOptimizer):
    """The authors' LP plus a helper branch per vehicle, and gamma = 0 on links with no rate."""

    def __init__(self, Rs, **kw):
        super().__init__(**kw)
        self.Rs = np.asarray(Rs, dtype=float) * 1e6  # Mbps -> bps, 0 = no helper
        self.P_s = 10 ** (P_V2V_DBM / 10) / 1000

    def solve(self):
        c = self._build_objective()
        A_eq, b_eq, A_ub, b_ub = self._build_constraints()
        M, U = self.M, self.U
        n0 = len(c)
        bounds = [(0, None)] * M + [(0, 1)] * (M * (2 + U)) + [(0, None)] * M
        for m in range(M):
            base = M + m * (2 + U)
            if self.Ri[m] <= 0:
                bounds[base + 1] = (0, 0)
            for u in range(U):
                if self.alpha[m, u] != 1 or self.Ru[m, u] <= 0:
                    bounds[base + 2 + u] = (0, 0)
        c_h = np.zeros(M)
        rows = np.zeros((M, n0 + M))
        for m in range(M):
            if self.Rs[m] > 0 and self.D[m] > 0:
                rows[m, m] = -1
                rows[m, n0 + m] = self.D[m] / self.Rs[m] + self.D[m] * self.c / self.fm
                c_h[m] = self.w2 * (self.P_s * self.D[m] / self.Rs[m] + self.kappa * self.fm ** 2 * self.D[m] * self.c)
                bounds.append((0, 1))
            else:
                bounds.append((0, 0))
        c = np.nan_to_num(np.concatenate([c, c_h]), nan=0.0, posinf=0.0, neginf=0.0)
        A_eq = np.hstack([np.nan_to_num(A_eq, nan=0.0, posinf=0.0, neginf=0.0), np.zeros((M, M))])
        A_eq[np.arange(M), n0 + np.arange(M)] = 1.0
        A_ub = np.vstack([np.hstack([np.nan_to_num(A_ub, nan=0.0, posinf=0.0, neginf=0.0), np.zeros((A_ub.shape[0], M))]), rows])
        b_ub = np.concatenate([np.nan_to_num(b_ub, nan=0.0, posinf=0.0, neginf=0.0), np.zeros(M)])
        res = linprog(c, A_eq=A_eq, b_eq=b_eq, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
        if not res.success:
            raise ValueError("Optimization failed: " + res.message)
        gamma = res.x[M:M + M * (2 + U)].reshape(M, 2 + U)
        return dict(gamma_l=gamma[:, 0], gamma_i=gamma[:, 1], gamma_u=gamma[:, 2:], h=res.x[n0:n0 + M], objective_value=res.fun)


class V2VContext:
    """Per-frame, per-evaluator sidelink data. Draws depend only on (load, frame), so every method sees the same ones."""

    def __init__(self, f, pos, channel):
        self.channel = channel
        rng_s = np.random.default_rng([f.load, f.idx, 98])
        s = rng_s.normal(0, 3.0, size=(f.n, f.n))
        self.shadow = np.triu(s, 1) + np.triu(s, 1).T
        self.ff_auth = draw_rayleigh((f.n, s2.N_RB), np.random.default_rng([f.load, f.idx, 99]))
        self.pos = pos

    def rate(self, v, h, rbs, share):
        """Mbps for a pair holding share RBs of the sidelink RBs in rbs, across both slots."""
        d = max(float(np.hypot(*(self.pos[h] - self.pos[v]))), 3.0)
        pl = 22.7 * np.log10(d) + 27 + 20 * np.log10(FC_GHZ) + self.shadow[v, h]
        snr = P_V2V_DBM + GAIN_V2V - pl - (NOISE_V2V + N_DB_180)
        if isinstance(self.channel, ErgChannel):
            cap = float(mean_capacity(snr, self.channel.ray, self.channel.sign))
        else:
            cap = float(np.log2(1 + np.mean(10 ** ((snr - self.ff_auth[v, list(rbs)]) / 10))))
        return share * RB_HZ * cap / 1e6


def remove_rbs(st, rbs):
    """Takes frequency RBs out of every link, in both slots. A link can end up with none."""
    drop = set(rbs)
    new = st.copy()
    for k in list(new.alloc):
        new.alloc[k] = [x for x in new.alloc[k] if x[1] not in drop]
        if not new.alloc[k]:
            del new.alloc[k]
    return new


def solve_ext(f, st, ri, ru, rs, qi, qu):
    w_i = 10 ** (st.p_i / 10) / 1000
    w_u = 10 ** (st.p_u / 10) / 1000
    with np.errstate(divide="ignore", invalid="ignore"):
        r = ExtendedLP(rs, D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=qi, Qu=qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0).solve()
    return r["gamma_l"], r["gamma_i"], r["gamma_u"], r["h"]


def measure_v2v(f, st, ri, ru, rs, g_l, g_i, g_u, h):
    """Authors' evaluator plus the helper branch. Each helper has one requester, so its FIFO queue is always empty."""
    base = s2.measure(f, st, ri, ru, g_l, g_i, g_u)
    bits = f.d * h * 1e6
    t_trans = np.divide(f.d * h, rs, out=np.zeros(f.n), where=rs > 0)
    t_comp = bits * s2.CYCLES_PER_BIT / s2.F_LOCAL
    t_h = t_trans + t_comp
    p_s = 10 ** (P_V2V_DBM / 10) / 1000
    energy = base["energy"] + float((p_s * t_trans + 1e-27 * s2.F_LOCAL ** 3 * t_comp).sum())
    delay = np.maximum(base["delay"], t_h)
    viol = float(np.maximum(0.0, delay - s2.DEADLINE).sum())
    total_d = float(delay.sum())
    base.update(delay=delay, energy=energy, total_delay=total_d, violation=viol, J=total_d + 0.001 * energy + 5 * viol,
                failed=int((delay[f.loaded] > s2.DEADLINE).sum()), success_loaded=float((delay[f.loaded] <= s2.DEADLINE).mean()),
                success_50=float((delay <= s2.DEADLINE).sum() / f.n), h=h, t_h=t_h)
    base["times"]["t_h"] = t_h
    return base


def evaluate_v2v(f, st, channel, ctx, active, sl_rbs, solver):
    """E with helper branches. active: list of (v, h). Rates, then the extended LP (solver='lp') or its FIFO fixed point ('m2')."""
    ri, ru = compute_rates(f, st, channel)
    rs = np.zeros(f.n)
    if active:
        share = len(sl_rbs) / len(active)
        for v, h in active:
            rs[v] = ctx.rate(v, h, sl_rbs, share)
    res = measure_v2v(f, st, ri, ru, rs, *solve_ext(f, st, ri, ru, rs, f.qi, f.qu))
    n_lp = 1
    if solver == "m2":
        best = res
        qi, qu = f.qi, f.qu
        cur = res
        for _ in range(s2.FP_ITERS):
            new_qi, new_qu = cur["times"]["q_i"], cur["times"]["q_u"]
            if np.array_equal(new_qi, qi) and np.array_equal(new_qu, qu):
                break
            qi, qu = new_qi, new_qu
            n_lp += 1
            try:
                cur = measure_v2v(f, st, ri, ru, rs, *solve_ext(f, st, ri, ru, rs, qi, qu))
            except ValueError:
                break
            if cur["J"] < best["J"] - s2.J_TOL:
                best = cur
        res = best
    res["rates"] = (ri, ru)
    res["n_lp"] = n_lp
    return res


def v2v_diagnostics(f, res):
    tm = res["times"]
    bad = np.where(f.loaded & (res["delay"] > s2.DEADLINE))[0]
    stack = np.vstack([tm["t_local"][bad], tm["t_i"][bad], tm["t_u"][bad], tm.get("t_h", np.zeros(f.n))[bad]])
    who = stack.argmax(axis=0) if len(bad) else np.array([], dtype=int)
    return dict(bn_local=int((who == 0).sum()), bn_v2i=int((who == 1).sum()), bn_v2u=int((who == 2).sum()), bn_v2v=int((who == 3).sum()))
