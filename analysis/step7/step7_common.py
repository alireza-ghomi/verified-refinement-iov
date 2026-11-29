"""Step 7 proposers: R-off (random search) and SA (simulated annealing) on the offloading ratios (plan: step7_plan.md).

Both share one neighbourhood and one acceptance rule with O3, start from O0, and spend the same budget of 200 evaluations
per slot. Nothing here touches the authors' files; the evaluator and the acceptance rule are the ones of step 2.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step6"))
sys.path.insert(0, str(HERE.parent / "step5"))

import numpy as np  # noqa: E402

import step6_common as k6  # noqa: E402

c, s2, g4, k5 = k6.c, k6.s2, k6.g4, k6.k5
BUDGET = 200
DELTAS = (0.2, 0.1, 0.05)
BRANCHES = ("l", "i", "u")


def start_o0(f, st, ch):
    """The reference decision O0, the common starting point of every step-7 method."""
    ri, ru = c.compute_rates(f, st, ch)
    return g4.o0(f, st, ri, ru, np.zeros(f.n))


def moves_of(f, start):
    """Every (vehicle, source, destination) the neighbourhood allows: both branches must carry a rate."""
    ri, ru = start["rates"]
    out = []
    for v in np.where(f.loaded)[0]:
        u = f.uav_of[v]
        br = ["l"] + (["i"] if ri[v] > 0 else []) + (["u"] if u is not None and ru[v, u] > 0 else [])
        out += [(int(v), a, b) for a in br for b in br if a != b]
    return out


def _apply(f, g, v, a, b, delta):
    u = f.uav_of[v]
    amt = min(delta, g4._get(g, a, v, u))
    if amt <= 1e-12:
        return None
    new = [x.copy() for x in g]
    g4._add(new, a, v, u, -amt)
    g4._add(new, b, v, u, amt)
    return new


def random_search(f, st, start, rng, budget=BUDGET):
    """R-off: each evaluation draws one move uniformly (vehicle+pair, then delta). Only improvements are kept."""
    ri, ru = start["rates"]
    rs = start["rs"]
    g = [x.copy() for x in start["frac"]]
    cur, used = start, 0
    mv = moves_of(f, start)
    if not mv:
        return dict(cur, evals=0)
    while used < budget:
        v, a, b = mv[int(rng.integers(len(mv)))]
        new = _apply(f, g, v, a, b, DELTAS[int(rng.integers(len(DELTAS)))])
        if new is None:
            used += 1               # a wasted draw still costs one evaluation of the budget
            continue
        r = g4.score(f, st, ri, ru, rs, *new)
        used += 1
        if s2.better(r, cur):
            g, cur = new, r
    assert s2.not_worse(cur, start), "R-off ended worse than O0"
    return dict(cur, evals=used)


def anneal(f, st, start, rng, t0, ratio, budget=BUDGET):
    """SA: the same moves, energy 1000*failures + J, geometric cooling from t0 to t0*ratio over the budget.

    The incumbent may get worse; the returned decision is the best ever seen under the acceptance rule, so the
    non-degradation guarantee of the framework still holds.
    """
    ri, ru = start["rates"]
    rs = start["rs"]
    mv = moves_of(f, start)
    if not mv:
        return dict(start, evals=0)
    energy = lambda r: 1000.0 * r["failed"] + r["J"]
    g, cur = [x.copy() for x in start["frac"]], start
    best_g, best = g, start
    used = 0
    while used < budget:
        T = t0 * ratio ** (used / max(budget - 1, 1))
        v, a, b = mv[int(rng.integers(len(mv)))]
        new = _apply(f, g, v, a, b, DELTAS[int(rng.integers(len(DELTAS)))])
        if new is None:
            used += 1
            continue
        r = g4.score(f, st, ri, ru, rs, *new)
        used += 1
        d = energy(r) - energy(cur)
        if d <= 0 or rng.random() < np.exp(-d / max(T, 1e-12)):
            g, cur = new, r
        if s2.better(r, best):
            best_g, best = new, r
    assert s2.not_worse(best, start), "SA ended worse than O0"
    return dict(best, evals=used)


def o3_from_o0(f, st, start, budget=BUDGET):
    """O3's local search with O0 as the incumbent, so every method starts from the same decision."""
    res = k5.o3_search(f, st, start, budget)
    assert s2.not_worse(res, start), "O3-from-O0 ended worse than O0"
    return dict(res, evals=res.get("o3_evals", budget))


def metrics(f, st, res, held):
    """The three evaluators, decisions frozen, plus the per-vehicle delays of the loaded vehicles for the CDF."""
    out = k5.row_metrics(f, st, res, held)
    delay = g4.frozen(f, st, res, held)["delay"]
    out["delays_loaded"] = [round(float(x), 6) for x in np.asarray(delay)[f.loaded]]
    out["evals"] = int(res.get("evals", 0))
    return out
