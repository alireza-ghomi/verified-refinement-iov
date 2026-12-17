"""Step 4 shared pieces: offloading methods O0-O4, queue diagnostics, frozen evaluation. See step4_plan.md.

Everything else (E, M3/M5, ergodic channels, V2V, removal) is imported from steps 2 and 3.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step3"))

import numpy as np  # noqa: E402

import step3_common as c  # noqa: E402
import step3_fast as F  # noqa: E402
import step3_run as r3  # noqa: E402

s2 = c.s2
BIG_DRAWS = r3.BIG_DRAWS
O2_ALPHA, O2_ITERS, O2_TOL = 0.5, 20, 1e-6
O3_DELTAS = (0.2, 0.1, 0.05)
O3_BUDGET = 200
BRANCHES = ("l", "i", "u", "h")


def zero_rate_link(f, ri, ru):
    """A loaded vehicle whose link holds no rate. The authors' LP would offload to it for free."""
    bad_i = (f.d > 0) & (ri <= 0)
    bad_u = (f.d[:, None] > 0) & (f.conn == 1) & (ru <= 0)
    return bool(bad_i.any() or bad_u.any())


def lp_fractions(f, st, ri, ru, rs, qi, qu):
    """Authors' LP; the extended LP (same model plus gamma = 0 on rate-less links, plus a helper branch) when needed."""
    if (rs > 0).any() or zero_rate_link(f, ri, ru):
        return c.solve_ext(f, st, ri, ru, rs, qi, qu)
    g_l, g_i, g_u = s2.solve_lp(f, st, ri, ru, qi, qu)
    return g_l, g_i, g_u, np.zeros(f.n)


def score(f, st, ri, ru, rs, g_l, g_i, g_u, h):
    res = F.fast_measure(f, st, ri, ru, rs, g_l, g_i, g_u, h)
    res["frac"] = (g_l, g_i, g_u, h)
    res["rates"] = (ri, ru)
    res["rs"] = rs
    return res


def o0(f, st, ri, ru, rs):
    return score(f, st, ri, ru, rs, *lp_fractions(f, st, ri, ru, rs, f.qi, f.qu))


def o1(f, st, ri, ru, rs):
    """M2 of step 2: undamped fixed point, best iterate by J."""
    best = cur = o0(f, st, ri, ru, rs)
    qi, qu = f.qi, f.qu
    for _ in range(s2.FP_ITERS):
        nqi, nqu = cur["times"]["q_i"], cur["times"]["q_u"]
        if np.array_equal(nqi, qi) and np.array_equal(nqu, qu):
            break
        qi, qu = nqi, nqu
        try:
            cur = score(f, st, ri, ru, rs, *lp_fractions(f, st, ri, ru, rs, qi, qu))
        except ValueError:
            break
        if cur["J"] < best["J"] - s2.J_TOL:
            best = cur
    return best


def o2(f, st, ri, ru, rs):
    """Damped fixed point, best iterate by the acceptance rule."""
    best = cur = o0(f, st, ri, ru, rs)
    qi, qu = np.array(f.qi, float), np.array(f.qu, float)
    for _ in range(O2_ITERS):
        nqi = (1 - O2_ALPHA) * qi + O2_ALPHA * cur["times"]["q_i"]
        nqu = (1 - O2_ALPHA) * qu + O2_ALPHA * cur["times"]["q_u"]
        if max(np.abs(nqi - qi).max(), np.abs(nqu - qu).max()) < O2_TOL:
            break
        qi, qu = nqi, nqu
        try:
            cur = score(f, st, ri, ru, rs, *lp_fractions(f, st, ri, ru, rs, qi, qu))
        except ValueError:
            break
        if s2.better(cur, best):
            best = cur
    return best


def o3_search(f, st, start, budget=O3_BUDGET, policy="fifo"):
    """Verified local search on the offloading fractions with the FIFO evaluator. Never worse than start."""
    ri, ru = start["rates"]
    rs = start["rs"]
    g = [x.copy() for x in start["frac"]]
    cur = start
    used = 0
    measure = (lambda *a: score(f, st, ri, ru, rs, *a)) if policy == "fifo" else (lambda *a: score_policy(f, st, ri, ru, rs, *a, policy=policy))
    while used < budget:
        delay = cur["delay"]
        loaded = np.where(f.loaded)[0]
        failed = sorted((v for v in loaded if delay[v] > s2.DEADLINE), key=lambda v: -delay[v])
        rest = sorted((v for v in loaded if delay[v] <= s2.DEADLINE), key=lambda v: -delay[v])
        accepted = False
        for v in failed + rest:
            u = f.uav_of[v]
            br = ["l"] + (["i"] if ri[v] > 0 else []) + (["u"] if u is not None and ru[v, u] > 0 else []) + (["h"] if rs[v] > 0 else [])
            for delta in O3_DELTAS:
                for a in br:
                    for b in br:
                        if a == b or used >= budget:
                            continue
                        amt = min(delta, _get(g, a, v, u))
                        if amt <= 1e-12:
                            continue
                        new = [x.copy() for x in g]
                        _add(new, a, v, u, -amt)
                        _add(new, b, v, u, amt)
                        r = measure(*new)
                        used += 1
                        if s2.better(r, cur):
                            g, cur, accepted = new, r, True
            if used >= budget:
                break
        if not accepted:
            break
    assert s2.not_worse(cur, start), "O3 ended worse than its start"
    cur["o3_evals"] = used
    return cur


def _get(g, a, v, u):
    return g[0][v] if a == "l" else g[1][v] if a == "i" else g[2][v, u] if a == "u" else g[3][v]


def _add(g, a, v, u, x):
    if a == "l":
        g[0][v] = max(0.0, g[0][v] + x)
    elif a == "i":
        g[1][v] = max(0.0, g[1][v] + x)
    elif a == "u":
        g[2][v, u] = max(0.0, g[2][v, u] + x)
    else:
        g[3][v] = max(0.0, g[3][v] + x)


def o_stack(f, st, ri, ru, rs=None, policy="fifo", budget=O3_BUDGET, start_only_o0=False):
    """O0/O1/O2 -> best by the acceptance rule -> O3. start_only_o0 is the cheaper chain used to rank RB removals."""
    rs = np.zeros(f.n) if rs is None else rs
    cands = [o0(f, st, ri, ru, rs)] if start_only_o0 else [o0(f, st, ri, ru, rs), o1(f, st, ri, ru, rs), o2(f, st, ri, ru, rs)]
    start = cands[0]
    for r in cands[1:]:
        if s2.better(r, start):
            start = r
    out = o3_search(f, st, start, budget, policy)
    out["start_of_o3"] = ["O0", "O1", "O2"][[id(x) for x in cands].index(id(start))] if not start_only_o0 else "O0"
    return out


# SPT service order (O4, modified system)
def _spt_block(arr, work_s):
    """Non-preemptive shortest-processing-time among arrived tasks. Returns the waiting time of each task."""
    n = len(arr)
    left = list(range(n))
    q = np.zeros(n)
    t = 0.0
    while left:
        ready = [i for i in left if arr[i] <= t + 1e-12]
        if not ready:
            t = min(arr[i] for i in left)
            continue
        i = min(ready, key=lambda j: (work_s[j], arr[j]))
        q[i] = t - arr[i]
        t += work_s[i]
        left.remove(i)
    return q


def score_policy(f, st, ri, ru, rs, g_l, g_i, g_u, h, policy="spt"):
    """fast_measure with SPT order at the BS and every UAV. Same delay/energy formulas otherwise."""
    base = F.fast_measure(f, st, ri, ru, rs, g_l, g_i, g_u, h)
    if policy == "fifo":
        out = base
    else:
        d = f.d
        li, lu = d * g_i, d[:, None] * g_u * f.conn
        tr_i = li / np.where(ri > 0, ri, 1e-10)
        tr_u = np.divide(lu, ru, out=np.zeros_like(lu), where=(ru > 0) & (f.conn == 1))
        ci = li * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS
        cu = lu * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV
        q_i = _spt_block(tr_i, ci)
        q_u = np.zeros((f.n, s2.N_UAV))
        for u in range(s2.N_UAV):
            idx = np.where(f.conn[:, u] == 1)[0]
            if len(idx):
                q_u[idx, u] = _spt_block(tr_u[idx, u], cu[idx, u])
        t_i = tr_i + q_i + ci
        t_u = (tr_u + q_u + cu).max(axis=1)
        tm = base["times"]
        delay = np.maximum.reduce([tm["t_local"], t_i, t_u, tm["t_h"]])
        viol = float(np.maximum(0.0, delay - s2.DEADLINE).sum())
        total_d = float(delay.sum())
        out = dict(base, delay=delay, total_delay=total_d, violation=viol, J=total_d + 0.001 * base["energy"] + 5 * viol,
                   failed=int((delay[f.loaded] > s2.DEADLINE).sum()), success_loaded=float((delay[f.loaded] <= s2.DEADLINE).mean()),
                   success_50=float((delay <= s2.DEADLINE).sum() / f.n),
                   times=dict(tm, t_i=t_i, t_u=t_u, q_i=q_i, q_u=q_u.max(axis=1)))
    out["frac"] = (g_l, g_i, g_u, h)
    out["rates"] = (ri, ru)
    out["rs"] = rs
    return out


# solver hook for step 2/3 searches
_orig_evaluate = s2.evaluate


def evaluate(f, st, channel, solver="lp"):
    """Adds solver 'o3' (full O chain) and 'o3fast' (O0 -> O3) to step 2's E, so M3/M5 searches can use them."""
    if solver in ("o3", "o3fast"):
        ri, ru = c.compute_rates(f, st, channel)
        res = o_stack(f, st, ri, ru, start_only_o0=solver == "o3fast")
        res["n_lp"] = 0
        return res
    return _orig_evaluate(f, st, channel, solver)


s2.evaluate = evaluate


def frozen(f, st, res, channel, ctx=None, active=(), sl_rbs=()):
    """The decision (allocation and offloading fractions) scored on another channel. Only the rates change."""
    ri, ru = c.compute_rates(f, st, channel)
    rs = np.zeros(f.n)
    if active:
        share = len(sl_rbs) / len(active)
        for v, h in active:
            rs[v] = ctx.rate(v, h, sl_rbs, share)
    frac = res.get("frac")
    if frac is None:
        frac = (*res["g"], res.get("h", np.zeros(f.n)))
    return score(f, st, ri, ru, rs, *frac)


METRIC_KEYS = ("failed", "success_loaded", "success_50", "total_delay", "energy", "J", "violation")


def metrics(res):
    return {k: float(res[k]) for k in METRIC_KEYS}


def diagnose(f, st, res):
    """A0: per-server load, utilisation and FIFO waits; dominant delay term of each failed vehicle."""
    g_l, g_i, g_u, h = res.get("frac") or (*res["g"], res.get("h", np.zeros(f.n)))
    ri, ru = res["rates"]
    d = f.d
    li, lu = d * g_i, d[:, None] * g_u * f.conn
    tr_i = li / np.where(ri > 0, ri, 1e-10)
    tr_u = np.divide(lu, ru, out=np.zeros_like(lu), where=(ru > 0) & (f.conn == 1))
    ci = li * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS
    cu = lu * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV
    tm = res["times"]
    q_i = tm["q_i"]
    q_u_full = np.zeros((f.n, s2.N_UAV))
    for u in range(s2.N_UAV):
        idx = np.where(f.conn[:, u] == 1)[0]
        if len(idx):
            q_u_full[idx, u] = F.fifo_block(tr_u[idx, u], cu[idx, u])
    servers = {}
    use_i = li > 1e-9
    servers["BS"] = dict(bits_mb=float(li.sum()), util=float(ci.sum()), wait_mean=float(q_i[use_i].mean()) if use_i.any() else 0.0,
                         wait_max=float(q_i[use_i].max()) if use_i.any() else 0.0, users=int(use_i.sum()))
    for u in range(s2.N_UAV):
        use = lu[:, u] > 1e-9
        servers[f"UAV{u}"] = dict(bits_mb=float(lu[:, u].sum()), util=float(cu[:, u].sum()), wait_mean=float(q_u_full[use, u].mean()) if use.any() else 0.0,
                                  wait_max=float(q_u_full[use, u].max()) if use.any() else 0.0, users=int(use.sum()))
    terms = dict(local=0, tx=0, queue=0, server_compute=0)
    for v in np.where(f.loaded & (res["delay"] > s2.DEADLINE))[0]:
        u = f.uav_of[v]
        branch = [tm["t_local"][v], tr_i[v] + q_i[v] + ci[v], (tr_u[v, u] + q_u_full[v, u] + cu[v, u]) if u is not None else 0.0]
        b = int(np.argmax(branch))
        if b == 0:
            terms["local"] += 1
        else:
            parts = (tr_i[v], q_i[v], ci[v]) if b == 1 else (tr_u[v, u], q_u_full[v, u], cu[v, u])
            terms[("tx", "queue", "server_compute")[int(np.argmax(parts))]] += 1
    total_wait = float(q_i[use_i].sum() + sum(q_u_full[lu[:, u] > 1e-9, u].sum() for u in range(s2.N_UAV)))
    return dict(servers=servers, terms=terms, total_wait=total_wait, offloaded_mb=float(li.sum() + lu.sum()),
                bs_util=servers["BS"]["util"], uav_util_max=max(servers[f"UAV{u}"]["util"] for u in range(s2.N_UAV)))
