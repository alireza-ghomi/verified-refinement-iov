"""Step 5 shared pieces: fast LP everywhere, anytime tracking, energy cap, generalised O3 search. See step5_plan.md."""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step4"))

import numpy as np  # noqa: E402

import step4_common as g4  # noqa: E402
import step4_a as A  # noqa: E402

c, s2, r3, F = g4.c, g4.s2, g4.r3, g4.F
_cold_ext = c.solve_ext
FALLBACKS = [0]


def _fast_lp(f, st, ri, ru, rs, qi, qu):
    """Warm LP (step 3), with the cold extended LP as fallback when HiGHS reports a non-optimal status (as in step4_b)."""
    try:
        return f.fast_lp.solve(st, ri, ru, rs, qi, qu)
    except ValueError:
        FALLBACKS[0] += 1
        f.fast_lp = F.FastLP(f)
        return _cold_ext(f, st, ri, ru, rs, qi, qu)


s2.solve_lp = lambda f, st, ri, ru, qi, qu: _fast_lp(f, st, ri, ru, np.zeros(f.n), qi, qu)[:3]
c.solve_ext = _fast_lp
g4.lp_fractions = lambda f, st, ri, ru, rs, qi, qu: _fast_lp(f, st, ri, ru, rs, qi, qu)

# anytime tracking and energy cap, on every scored state
_score = g4.score
STATE = dict(track=None, cap=None, deadline=None)


class Deadline(Exception):
    pass


def score(f, st, ri, ru, rs, g_l, g_i, g_u, h):
    res = _score(f, st, ri, ru, rs, g_l, g_i, g_u, h)
    cap = STATE["cap"]
    if cap is not None and res["energy"] > cap * (1 + 1e-12):
        res = dict(res, failed=10 ** 6, J=1e18, capped=True)
    tr = STATE["track"]
    if tr is not None:
        now = time.perf_counter() - tr["t0"]
        if tr["best"] is None or s2.better(res, tr["best"]):
            tr["best"] = res
            tr["snaps"].append((now, st, res))
        if STATE["deadline"] is not None and now > STATE["deadline"]:
            raise Deadline()
    return res


g4.score = score


def start_tracking(t0):
    STATE["track"] = dict(t0=t0, best=None, snaps=[])
    return STATE["track"]


def stop_tracking():
    tr, STATE["track"], STATE["deadline"] = STATE["track"], None, None
    return tr


def at_time(snaps, T):
    """Best state recorded no later than T seconds (None if nothing was scored by then)."""
    best = None
    for t, st, res in snaps:
        if t <= T:
            best = (st, res)
    return best


# O3 with options (same logic as step4_common.o3_search)
def o3_search(f, st, start, budget=200, deltas=g4.O3_DELTAS, local=True):
    ri, ru = start["rates"]
    rs = start["rs"]
    g = [x.copy() for x in start["frac"]]
    cur, used = start, 0
    while used < budget:
        delay = cur["delay"]
        loaded = np.where(f.loaded)[0]
        order = sorted((v for v in loaded if delay[v] > s2.DEADLINE), key=lambda v: -delay[v]) + \
            sorted((v for v in loaded if delay[v] <= s2.DEADLINE), key=lambda v: -delay[v])
        accepted = False
        for v in order:
            u = f.uav_of[v]
            br = (["l"] if local else []) + (["i"] if ri[v] > 0 else []) + (["u"] if u is not None and ru[v, u] > 0 else []) + (["h"] if rs[v] > 0 else [])
            for delta in deltas:
                for a in br:
                    for b in br:
                        if a == b or used >= budget:
                            continue
                        amt = min(delta, g4._get(g, a, v, u))
                        if amt <= 1e-12:
                            continue
                        new = [x.copy() for x in g]
                        g4._add(new, a, v, u, -amt)
                        g4._add(new, b, v, u, amt)
                        r = score(f, st, ri, ru, rs, *new)
                        used += 1
                        if s2.better(r, cur):
                            g, cur, accepted = new, r, True
            if used >= budget:
                break
        if not accepted:
            break
    assert s2.not_worse(cur, start)
    cur["o3_evals"] = used
    return cur


def o_chain(f, st, ch, budget=200, local=True, deltas=g4.O3_DELTAS):
    ri, ru = c.compute_rates(f, st, ch)
    rs = np.zeros(f.n)
    start = g4.o0(f, st, ri, ru, rs)
    for r in (g4.o1(f, st, ri, ru, rs), g4.o2(f, st, ri, ru, rs)):
        if s2.better(r, start):
            start = r
    return o3_search(f, st, start, budget, deltas, local)


def m5o3e(f, s0, r0, dec, B, boff):
    """M5O3e of step 4 (M2 with warm LP inside the RB/power search, O chain once at the end), with early stop."""
    cur, cur_res, used = s0, s2.evaluate(f, s0, dec, "m2"), 0
    while used < B:
        cands = s2.m3_proposals(f, cur, cur_res, dec)
        if not cands:
            break
        best_st = best_res = None
        for mv in cands[:min(s2.BATCH, B - used)]:
            used += 1
            new = s2.apply_move(cur, mv)
            if new is None:
                continue
            r = s2.evaluate(f, new, dec, "m2")
            if s2.better(r, cur_res) and (best_res is None or s2.better(r, best_res)):
                best_st, best_res = new, r
        if best_st is None:
            break
        cur, cur_res = best_st, best_res
    res = o_chain(f, cur, dec, boff)
    if s2.better(r0, res):
        cur, res = s0, r0
    assert s2.not_worse(res, r0)
    return cur, res


def frame_of(load, idx, raw):
    f = s2.Frame(load, idx, raw, None)
    f.fast_lp = F.FastLP(f)
    return f


def row_metrics(f, st, res, held):
    """Internal (E_erg), held-out K20000 and E_auth, both frozen. Tracking and the cap are off while scoring these."""
    saved = dict(STATE)
    STATE.update(track=None, cap=None, deadline=None)
    out = dict(E_erg=g4.metrics(res), K20000=g4.metrics(g4.frozen(f, st, res, held)), E_auth=g4.metrics(g4.frozen(f, st, res, f.true)))
    STATE.update(saved)
    return out
