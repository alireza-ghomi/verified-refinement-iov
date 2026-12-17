"""Step 6 shared pieces: O3+ variants (V1-V4), Lyapunov DPP offloading (B1), greedy earliest-finish-time (B2). See step6_plan.md."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step5"))

import numpy as np  # noqa: E402

import step5_common as k5  # noqa: E402  (warm LP with cold fallback, anytime tracking)

c, s2, g4, A = k5.c, k5.s2, k5.g4, k5.A
DELTAS = g4.O3_DELTAS
VARIANTS = ("V1", "V2", "V3", "V4")
BUDGET = 200


def _branches(f, ri, ru, rs, v):
    u = f.uav_of[v]
    return ["l"] + (["i"] if ri[v] > 0 else []) + (["u"] if u is not None and ru[v, u] > 0 else []) + (["h"] if rs[v] > 0 else [])


def _pairs(br, bs_uav_first):
    pairs = [(a, b) for a in br for b in br if a != b]
    if bs_uav_first:
        first = [p for p in pairs if set(p) == {"i", "u"}]
        pairs = first + [p for p in pairs if p not in first]
    return pairs


def _order(f, cur):
    delay = cur["delay"]
    loaded = np.where(f.loaded)[0]
    return sorted((v for v in loaded if delay[v] > s2.DEADLINE), key=lambda v: -delay[v]) + \
        sorted((v for v in loaded if delay[v] <= s2.DEADLINE), key=lambda v: -delay[v])


def local_search(f, st, start, budget, bs_uav_first=False, best_improvement=False):
    """O3 generalised: move order (V1) and best-improvement per vehicle (V2). Same budget accounting as O3."""
    ri, ru = start["rates"]
    rs = start["rs"]
    g = [x.copy() for x in start["frac"]]
    cur, used = start, 0
    while used < budget:
        accepted = False
        for v in _order(f, cur):
            u = f.uav_of[v]
            pairs = _pairs(_branches(f, ri, ru, rs, v), bs_uav_first)
            best = None
            for delta in DELTAS:
                for a, b in pairs:
                    if used >= budget:
                        break
                    amt = min(delta, g4._get(g, a, v, u))
                    if amt <= 1e-12:
                        continue
                    new = [x.copy() for x in g]
                    g4._add(new, a, v, u, -amt)
                    g4._add(new, b, v, u, amt)
                    r = k5.score(f, st, ri, ru, rs, *new)
                    used += 1
                    if best_improvement:
                        if s2.better(r, cur) and (best is None or s2.better(r, best[1])):
                            best = (new, r)
                    elif s2.better(r, cur):
                        g, cur, accepted = new, r, True
            if best_improvement and best is not None:
                g, cur, accepted = best[0], best[1], True
            if used >= budget:
                break
        if not accepted:
            break
    assert s2.not_worse(cur, start)
    return cur, used


def ils(f, st, start, rng, budget=BUDGET):
    """V3: O3 (50 evaluations), then 3 rounds of perturb (2-3 vehicles, delta 0.2) + O3 (49 evaluations); keep the best."""
    best, _ = local_search(f, st, start, 50)
    for _ in range(3):
        ri, ru = best["rates"]
        rs = best["rs"]
        g = [x.copy() for x in best["frac"]]
        loaded = np.where(f.loaded)[0]
        for v in rng.choice(loaded, size=min(len(loaded), int(rng.integers(2, 4))), replace=False):
            br = _branches(f, ri, ru, rs, v)
            if len(br) < 2:
                continue
            a, b = rng.choice(br, size=2, replace=False)
            amt = min(0.2, g4._get(g, a, v, f.uav_of[v]))
            g4._add(g, a, v, f.uav_of[v], -amt)
            g4._add(g, b, v, f.uav_of[v], amt)
        pert = k5.score(f, st, ri, ru, rs, *g)
        cand, _ = local_search(f, st, pert, 49)
        if s2.better(cand, best):
            best = cand
    return best


def o_start(f, st, ch, rs=None):
    ri, ru = c.compute_rates(f, st, ch)
    rs = np.zeros(f.n) if rs is None else rs
    start = g4.o0(f, st, ri, ru, rs)
    for r in (g4.o1(f, st, ri, ru, rs), g4.o2(f, st, ri, ru, rs)):
        if s2.better(r, start):
            start = r
    return start


def o3plus(f, st, ch, variant, rng=None, start=None):
    start = start or o_start(f, st, ch)
    if variant == "O3":
        return local_search(f, st, start, BUDGET)[0]
    if variant == "V1":
        return local_search(f, st, start, BUDGET, bs_uav_first=True)[0]
    if variant == "V2":
        return local_search(f, st, start, BUDGET, best_improvement=True)[0]
    if variant == "V4":
        return local_search(f, st, start, BUDGET, bs_uav_first=True, best_improvement=True)[0]
    if variant == "V3":
        return ils(f, st, start, rng if rng is not None else np.random.default_rng(0))
    raise ValueError(variant)


CHOSEN = {"variant": None}
_eval = s2.evaluate


def evaluate(f, st, channel, solver="lp"):
    """Adds solver 'o3plus' (the chosen variant) so step 4's M5O3 search can use it."""
    if solver == "o3plus":
        res = o3plus(f, st, channel, CHOSEN["variant"], np.random.default_rng([f.load, f.idx, 7]))
        res["n_lp"] = 0
        return res
    return _eval(f, st, channel, solver)


s2.evaluate = evaluate


# B1: Lyapunov drift-plus-penalty
class DPPLP(c.ExtendedLP):
    """The authors' LP (via ExtendedLP: same rows, gamma = 0 on rate-less links) with objective V*original + sum_s Q_s * work_s."""

    def __init__(self, V, Q_bs, Q_uav, **kw):
        super().__init__(np.zeros(len(kw["D"])), **kw)
        self.V, self.Q_bs, self.Q_uav = V, Q_bs, np.asarray(Q_uav, float)

    def _build_objective(self):
        cost = super()._build_objective() * self.V
        for m in range(self.M):
            base = self.M + m * (2 + self.U)
            cost[base + 1] += self.Q_bs * self.D[m] * self.c / self.fi
            for u in range(self.U):
                if self.alpha[m, u] == 1:
                    cost[base + 2 + u] += self.Q_uav[u] * self.D[m] * self.c / self.fu
        return cost


def dpp_slot(f, st, ch, V, Q_bs, Q_uav):
    ri, ru = c.compute_rates(f, st, ch)
    w_i, w_u = 10 ** (st.p_i / 10) / 1000, 10 ** (st.p_u / 10) / 1000
    with np.errstate(divide="ignore", invalid="ignore"):
        r = DPPLP(V, Q_bs, Q_uav, D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=f.qi, Qu=f.qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0).solve()
    res = g4.score(f, st, ri, ru, np.zeros(f.n), r["gamma_l"], r["gamma_i"], r["gamma_u"], np.zeros(f.n))
    work_bs = float((f.d * r["gamma_i"]).sum() * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS)
    work_u = (f.d[:, None] * r["gamma_u"] * f.conn).sum(0) * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV
    return res, max(Q_bs + work_bs - 1.0, 0.0), np.maximum(Q_uav + work_u - 1.0, 0.0)


def initial_queues(f):
    ld = f.loaded
    q_bs = float(f.qi[ld].mean()) if ld.any() else 0.0
    q_u = np.array([float(f.qu[ld & (f.conn[:, u] == 1)].mean()) if (ld & (f.conn[:, u] == 1)).any() else 0.0 for u in range(s2.N_UAV)])
    return q_bs, q_u


# B2: greedy earliest-finish-time
GRID = [(a / 10, b / 10, (10 - a - b) / 10) for a in range(11) for b in range(11 - a)]   # (local, bs, uav), 66 splits


def _finish(arr, comp, existing):
    """Finish time of a new task at a FIFO server already holding `existing` [(arrival, comp)]."""
    tasks = sorted(existing + [(arr, comp, True)], key=lambda x: x[0])
    t = 0.0
    for a, w, new in tasks:
        t = max(t, a) + w
        if new:
            return t
    return t


def greedy_eft(f, st, ch, o0_res):
    ri, ru = c.compute_rates(f, st, ch)
    slack = 1.0 - o0_res["delay"]
    order = sorted(np.where(f.loaded)[0], key=lambda v: (slack[v], v))
    placed_bs, placed_u = [], {u: [] for u in range(s2.N_UAV)}
    g_l, g_i, g_u = np.zeros(f.n), np.zeros(f.n), np.zeros((f.n, s2.N_UAV))
    g_l[~f.loaded] = 1.0
    for v in order:
        d, u = f.d[v], f.uav_of[v]
        best = None
        for gl, gb, gu in GRID:
            if gb > 0 and ri[v] <= 0:
                continue
            if gu > 0 and (u is None or ru[v, u] <= 0):
                continue
            t = gl * d * 1e6 * s2.CYCLES_PER_BIT / s2.F_LOCAL
            if gb > 0:
                t = max(t, _finish(gb * d / ri[v], gb * d * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS, placed_bs))
            if gu > 0:
                t = max(t, _finish(gu * d / ru[v, u], gu * d * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV, placed_u[u]))
            key = (t, gb + gu)
            if best is None or key < best[0]:
                best = (key, gl, gb, gu)
        _, gl, gb, gu = best
        g_l[v], g_i[v] = gl, gb
        if gb > 0:
            placed_bs.append((gb * d / ri[v], gb * d * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS, False))
        if gu > 0:
            g_u[v, u] = gu
            placed_u[u].append((gu * d / ru[v, u], gu * d * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV, False))
    return g4.score(f, st, ri, ru, np.zeros(f.n), g_l, g_i, g_u, np.zeros(f.n))
