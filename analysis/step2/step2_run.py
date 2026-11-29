"""Step 2: every method on the authors' published frames, through one evaluator E.

E = rates (V2Ichannels / V2UChannel) -> offloading solve -> calculate_real_delay_energy, with no rounding.
The authors' classes and functions are imported unmodified. No LLM is called and sockets are disabled in every worker.

usage: step2_run.py [--pilot] [--workers N]
Rows go to step2_rows.jsonl as frames finish, so an interrupted run resumes.
"""
import argparse
import contextlib
import io
import json
import os
import socket
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = next((HERE.parent.parent / "paper_code").iterdir())
COPY = REPO / "simulated_data" / "simulated_data1 - 副本"
sys.path.insert(0, str(REPO))

with contextlib.redirect_stdout(io.StringIO()):
    from LLM_Optimization_Loop import CYCLES_PER_BIT, F_BS, F_LOCAL, F_UAV, N_TIMESLOTS, calculate_real_delay_energy
    from TaskAllocation import TaskAllocationOptimizer
    from test_channal import V2Ichannels, V2UChannel

LOADS = [30, 35, 40, 45, 50]
BUDGETS = [10, 30, 100]
N_FRAMES = 20
DEADLINE = 1.0
N_RB = 55
N_UAV = 5
P_MIN, P_MAX = 9.0, 23.0  # clamp of apply_actions, LLM_Optimization_Loop.py:567
RICH_DELAY = 0.7  # identify_issues, LLM_Optimization_Loop.py:264
POWER_STEP_DB = 3.0
BATCH = 5  # proposals evaluated per round
FP_ITERS = 5  # fixed-point updates in M2
C1_SEEDS = 5
J_TOL = 1e-9  # numerical noise floor of the acceptance rule
ROWS = HERE / "step2_rows.jsonl"


class Frame:
    def __init__(self, load, idx, raw, prev_raw):
        self.load, self.idx = load, idx
        self.d = np.array(raw["task_loads"], dtype=float)
        self.conn = np.array(raw["v2u_connection_matrix"])
        self.qi = np.array(raw["Qi"], dtype=float)
        self.qu = np.array(raw["Qu"], dtype=float)
        self.n = len(self.d)
        self.abs = np.array(raw["v2i_abs"], dtype=float)
        self.path = np.array(raw["v2u_pathloss"], dtype=float)
        self.true = (np.array(raw["v2i_fast_fading"], dtype=float), np.array(raw["v2u_fast_fading"], dtype=float))
        # "Stale": fast fading of the previous frame of the same vehicles. Path loss and shadowing stay current.
        self.stale = None
        if prev_raw is not None:
            self.stale = (np.array(prev_raw["v2i_fast_fading"], dtype=float), np.array(prev_raw["v2u_fast_fading"], dtype=float))
        self.uav_of = [int(np.where(self.conn[v] == 1)[0][0]) if self.conn[v].any() else None for v in range(self.n)]
        self.loaded = self.d > 0


class State:
    """alloc maps ('i', v) or ('u', v, u) to a list of (slot, rb)."""

    def __init__(self, alloc, p_i, p_u):
        self.alloc, self.p_i, self.p_u = alloc, p_i, p_u

    def copy(self):
        return State({k: list(s) for k, s in self.alloc.items()}, self.p_i.copy(), self.p_u.copy())

    def rb_count(self, v, uav):
        n = len(self.alloc.get(("i", v), []))
        if uav is not None:
            n += len(self.alloc.get(("u", v, uav), []))
        return n


def state_from_raw(raw):
    alloc = {}
    a = raw["detailed_allocation"]
    for v, s in a["v2i"].items():
        if s:
            alloc[("i", int(v))] = [tuple(x) for x in s]
    for v, d in a["v2u"].items():
        for u, s in d.items():
            if s:
                alloc[("u", int(v), int(u))] = [tuple(x) for x in s]
    return State(alloc, np.array(raw["power_matrix"]["V2I_power_dBm"], dtype=float),
                 np.array(raw["power_matrix"]["V2U_power_dBm"], dtype=float))


def compute_rates(f, st, channel):
    """Same steps as LLM_Optimization_Loop.main, lines 679-713, on the given fading."""
    ff_i, ff_u = channel
    env_i = V2Ichannels(f.n, N_RB)
    env_i.set_power(st.p_i)
    env_i.V2I_channels_with_fastfading = f.abs[:, np.newaxis] + ff_i
    env_i.sig2_dBm = -174 + 5
    i_list = [[] for _ in range(f.n)]
    u_list = [[[] for _ in range(N_UAV)] for _ in range(f.n)]
    for k, s in st.alloc.items():
        if k[0] == "i":
            i_list[k[1]] = [x[1] for x in s]
        else:
            u_list[k[1]][k[2]] = [x[1] for x in s]
    ri = env_i.calculate_V2I_rate(i_list) / 1e6 / N_TIMESLOTS
    env_u = V2UChannel([(0, 0, 0)] * N_UAV, [(0, 0)] * f.n, N_RB)
    env_u.set_power(st.p_u)
    env_u.PathLoss = f.path
    env_u.FastFading = ff_u
    ru = env_u.calculate_V2U_rate(u_list) / 1e6 / N_TIMESLOTS
    return ri, ru


def fifo_times(f, ri, ru, g_l, g_i, g_u):
    """The queue arithmetic of calculate_real_delay_energy (lines 55-128), exposed because that function only returns totals."""
    d = f.d
    v2i_load = d * g_i
    v2u_load = d[:, np.newaxis] * g_u
    v2i_trans = v2i_load / np.where(ri > 0, ri, 1e-10)
    v2u_trans = np.zeros((f.n, N_UAV))
    for i in range(f.n):
        for j in range(N_UAV):
            if f.conn[i, j] == 1 and ru[i, j] > 0:
                v2u_trans[i, j] = v2u_load[i, j] / ru[i, j]
    v2u_q = np.zeros((f.n, N_UAV))
    v2i_q = np.zeros(f.n)
    for uav in range(N_UAV):
        idx = np.where(f.conn[:, uav] == 1)[0]
        if len(idx) > 0:
            tr = v2u_trans[idx, uav]
            comp = v2u_load[idx, uav] * 1e6 * CYCLES_PER_BIT / F_UAV
            order = np.argsort(tr)
            veh, arr = idx[order], tr[order]
            fin = np.zeros(len(veh))
            for i, v in enumerate(veh):
                if i == 0:
                    fin[i] = arr[i] + comp[order[i]]
                else:
                    start = max(arr[i], fin[i - 1])
                    fin[i] = start + comp[order[i]]
                    v2u_q[v, uav] = start - arr[i]
    order = np.argsort(v2i_trans)
    arr = v2i_trans[order]
    fin = np.zeros(f.n)
    for i, v in enumerate(order):
        comp = v2i_load[v] * 1e6 * CYCLES_PER_BIT / F_BS
        if i == 0:
            fin[i] = arr[i] + comp
        else:
            start = max(arr[i], fin[i - 1])
            fin[i] = start + comp
            v2i_q[v] = start - arr[i]
    t_local = d * g_l * 1e6 * CYCLES_PER_BIT / F_LOCAL
    t_i = v2i_trans + v2i_q + v2i_load * 1e6 * CYCLES_PER_BIT / F_BS
    t_u = v2u_trans + v2u_q + v2u_load * 1e6 * CYCLES_PER_BIT / F_UAV * f.conn
    return dict(t_local=t_local, t_i=t_i, t_u=t_u.max(axis=1), q_i=v2i_q, q_u=v2u_q.max(axis=1))


def measure(f, st, ri, ru, g_l, g_i, g_u):
    w_i = 10 ** (st.p_i / 10) / 1000
    w_u = 10 ** (st.p_u / 10) / 1000
    m = calculate_real_delay_energy(task_loads=f.d, V2U_matrix=f.conn, V2I_rates=ri, V2U_rates=ru,
                                    gamma_l=g_l, gamma_i=g_i, gamma_u=g_u, P_v2i=w_i, P_v2u=w_u)
    delay = m["per_vehicle_delay"]
    times = fifo_times(f, ri, ru, g_l, g_i, g_u)
    # My exposed queue arithmetic must agree with the authors' evaluator to the last bit that matters.
    rebuilt = np.maximum.reduce([times["t_local"], times["t_u"], times["t_i"]])
    assert np.abs(rebuilt - delay).max() < 1e-9, "fifo_times disagrees with calculate_real_delay_energy"
    viol = float(np.maximum(0.0, delay - DEADLINE).sum())
    total_d, total_e = float(m["total_delay"]), float(m["total_energy"])
    return dict(
        delay=delay, times=times, failed=int((delay[f.loaded] > DEADLINE).sum()),
        success_loaded=float((delay[f.loaded] <= DEADLINE).mean()),
        success_50=float((delay <= DEADLINE).sum() / f.n),
        total_delay=total_d, energy=total_e, violation=viol, J=total_d + 0.001 * total_e + 5 * viol,
        g=(g_l, g_i, g_u),
    )


def solve_lp(f, st, ri, ru, qi, qu):
    w_i = 10 ** (st.p_i / 10) / 1000
    w_u = 10 ** (st.p_u / 10) / 1000
    with np.errstate(divide="ignore", invalid="ignore"):
        r = TaskAllocationOptimizer(D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=qi, Qu=qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0).solve()
    return r["gamma_l"], r["gamma_i"], r["gamma_u"]


def evaluate(f, st, channel, solver="lp"):
    """E. solver='lp' is the authors' LP with the logged Qi/Qu; solver='m2' adds the FIFO fixed point."""
    ri, ru = compute_rates(f, st, channel)
    res = measure(f, st, ri, ru, *solve_lp(f, st, ri, ru, f.qi, f.qu))
    res["n_lp"], res["best_iter"] = 1, 0
    if solver == "m2":
        best = res
        qi, qu = f.qi, f.qu
        cur = res
        for it in range(1, FP_ITERS + 1):
            new_qi, new_qu = cur["times"]["q_i"], cur["times"]["q_u"]
            if np.array_equal(new_qi, qi) and np.array_equal(new_qu, qu):
                break
            qi, qu = new_qi, new_qu
            try:
                cur = measure(f, st, ri, ru, *solve_lp(f, st, ri, ru, qi, qu))
            except ValueError:  # infeasible Q: keep what we have
                res["n_lp"] += 1
                break
            res["n_lp"] += 1
            cur["n_lp"], cur["best_iter"] = res["n_lp"], it
            if cur["J"] < best["J"] - J_TOL:
                best = cur
        best["n_lp"] = res["n_lp"]
        res = best
    res["rates"] = (ri, ru)
    return res


def better(a, b):
    """The acceptance rule: fewer failures, or as many failures and a lower J."""
    return a["failed"] < b["failed"] or (a["failed"] == b["failed"] and a["J"] < b["J"] - J_TOL)


def not_worse(a, b):
    return a["failed"] < b["failed"] or (a["failed"] == b["failed"] and a["J"] <= b["J"] + 1e-7)


def apply_move(st, mv):
    """Returns a new state, or None if the move is no longer valid."""
    new = st.copy()
    if mv[0] == "rb":
        _, src, rb, dst = mv
        s = new.alloc.get(src, [])
        if rb not in s or len(s) < 2:  # the source keeps at least one RB, as apply_actions does (line 482)
            return None
        s.remove(rb)
        new.alloc.setdefault(dst, []).append(rb)
    else:
        _, link, v, p = mv
        p = min(max(p, P_MIN), P_MAX)
        arr = new.p_i if link == "i" else new.p_u
        if abs(arr[v] - p) < 1e-9:
            return None
        arr[v] = p
    return new


def loss(f, key, rb, channel):
    return channel[0][key[1], rb[1]] if key[0] == "i" else channel[1][key[1], key[2], rb[1]]


def m3_proposals(f, st, res, channel):
    """Rule-based proposer, ordered: every failed vehicle's power step, then its best donor, then its second donor..."""
    delay = res["delay"]
    failed = sorted((v for v in range(f.n) if f.loaded[v] and delay[v] > DEADLINE), key=lambda v: -delay[v])
    if not failed:
        return []
    rich = sorted((v for v in range(f.n) if f.loaded[v] and delay[v] < RICH_DELAY and st.rb_count(v, f.uav_of[v]) >= 2),
                  key=lambda v: delay[v])
    t_i, t_u = res["times"]["t_i"], res["times"]["t_u"]
    donors = []
    for v in rich:
        links = [("i", v)]
        if f.uav_of[v] is not None:
            links.append(("u", v, f.uav_of[v]))
        links = [k for k in links if len(st.alloc.get(k, [])) >= 2]
        donors += sorted(links, key=lambda k: t_i[k[1]] if k[0] == "i" else t_u[k[1]])
    ranked = []
    for rank, v in enumerate(failed):
        u = f.uav_of[v]
        # The bottleneck offloading link. A vehicle stuck on local computing also gains only through its slower link.
        target = ("u", v, u) if u is not None and t_u[v] >= t_i[v] else ("i", v)
        p = st.p_i[v] if target[0] == "i" else st.p_u[v]
        if p < P_MAX - 1e-6:
            ranked.append(((0, rank), ("power", target[0], v, min(p + POWER_STEP_DB, P_MAX))))
        for tier, src in enumerate(donors, start=1):
            rb = min(st.alloc[src], key=lambda x: loss(f, target, x, channel))
            ranked.append(((tier, rank), ("rb", src, rb, target)))
    return [m for _, m in sorted(ranked, key=lambda x: x[0])]


def valid_links(f):
    out = []
    for v in range(f.n):
        if f.loaded[v]:
            out.append(("i", v))
            if f.uav_of[v] is not None:
                out.append(("u", v, f.uav_of[v]))
    return out


def random_proposals(f, st, rng, k):
    links = valid_links(f)
    sources = sorted(key for key, s in st.alloc.items() if len(s) >= 2)
    out = []
    while len(out) < k:
        if sources and rng.random() < 0.5:
            src = sources[int(rng.integers(len(sources)))]
            rb = st.alloc[src][int(rng.integers(len(st.alloc[src])))]
            dst = links[int(rng.integers(len(links)))]
            if dst != src:
                out.append(("rb", src, rb, dst))
        else:
            key = links[int(rng.integers(len(links)))]
            out.append(("power", key[0], key[1], float(rng.uniform(P_MIN, P_MAX))))
    return out


def verified_search(f, start, start_res, budget, channel, solver, rng=None):
    """Rounds of BATCH proposals, each scored with E. The best accepted proposal of a round is applied."""
    cur, cur_res = start, start_res
    used = lp_fail = n_rb = n_pow = n_applied = 0
    tried = set()
    log = []
    while used < budget:
        if rng is None:
            cands = [m for m in m3_proposals(f, cur, cur_res, channel) if m not in tried]
            if not cands:
                break
            batch = cands[:min(BATCH, budget - used)]
        else:
            batch = random_proposals(f, cur, rng, min(BATCH, budget - used))
        best_st = best_res = best_mv = None
        for mv in batch:
            used += 1
            log.append(mv)
            tried.add(mv)
            new = apply_move(cur, mv)
            if new is None:
                continue
            try:
                r = evaluate(f, new, channel, solver)
            except ValueError:
                lp_fail += 1
                continue
            if better(r, cur_res) and (best_res is None or better(r, best_res)):
                best_st, best_res, best_mv = new, r, mv
        if best_st is not None:
            cur, cur_res = best_st, best_res
            tried = set()
            n_applied += 1
            n_rb += best_mv[0] == "rb"
            n_pow += best_mv[0] == "power"
    return cur, cur_res, dict(n_eval=used, n_applied=n_applied, n_rb=n_rb, n_power=n_pow, lp_fail=lp_fail), log


def channel_aware(f, st, res, channel):
    """Keeps every link's RB count. All RBs are released, then links pick the lowest-loss RB left, worst vehicle first.

    The frames have no unallocated RB (step2_audit.json), so a literal 'free RB only' version would never move anything.
    """
    pool = [(t, r) for t in range(N_TIMESLOTS) for r in range(N_RB)]
    delay = res["delay"]
    order = sorted(st.alloc, key=lambda k: (-delay[k[1]], k))
    taken = set(x for s in st.alloc.values() for x in s)
    free_before = len(pool) - len(taken)
    avail = set(pool)
    new = st.copy()
    for k in order:
        chosen = []
        for _ in range(len(st.alloc[k])):
            rb = min(sorted(avail), key=lambda x: loss(f, k, x, channel))
            avail.remove(rb)
            chosen.append(rb)
        new.alloc[k] = chosen
    return new, free_before


def run_m4(f, st, res, channel, solver="lp"):
    cand, free_before = channel_aware(f, st, res, channel)
    r = evaluate(f, cand, channel, solver)
    if better(r, res):
        return cand, r, dict(n_eval=1, m4_accepted=1, free_rb=free_before)
    return st, res, dict(n_eval=1, m4_accepted=0, free_rb=free_before)


def run_m5(f, start, channel, budget):
    start_res = evaluate(f, start, channel, "m2")
    st, res, info4 = run_m4(f, start, start_res, channel, "m2")
    st, res, info3, _ = verified_search(f, st, res, budget - info4["n_eval"], channel, "m2")
    assert not_worse(res, start_res), "M5/M6 ended worse than its start"
    return st, res, dict(info3, n_eval=info3["n_eval"] + 1, m4_accepted=info4["m4_accepted"]), start_res


def metrics_row(res):
    return {k: res[k] for k in ("failed", "success_loaded", "success_50", "total_delay", "energy", "J", "violation")}


def diagnostics(f, res):
    """Which term sets each failed vehicle's delay, and the rates it got. Explains why a method does or does not help."""
    tm = res["times"]
    bad = np.where(f.loaded & (res["delay"] > DEADLINE))[0]
    stack = np.vstack([tm["t_local"][bad], tm["t_i"][bad], tm["t_u"][bad]])
    who = stack.argmax(axis=0) if len(bad) else np.array([], dtype=int)
    ri, ru = res["rates"]
    return dict(bn_local=int((who == 0).sum()), bn_v2i=int((who == 1).sum()), bn_v2u=int((who == 2).sum()),
                mean_ri=float(ri[f.loaded].mean()), mean_ru=float(ru[(f.conn == 1) & f.loaded[:, None]].mean()) if ((f.conn == 1) & f.loaded[:, None]).any() else 0.0,
                failed_no_uav=int(sum(f.uav_of[v] is None for v in bad)),
                share_local=float(res["g"][0][f.loaded].mean()), share_v2i=float(res["g"][1][f.loaded].mean()), share_v2u=float(res["g"][2][f.loaded].sum(axis=1).mean()))


def frozen_row(f, st, dec_res):
    """Sensitivity for stale mode: offloading fractions are also decided on the old fading, then meet the true rates."""
    ri, ru = compute_rates(f, st, f.true)
    m = measure(f, st, ri, ru, *dec_res["g"])
    return {f"frozen_{k}": v for k, v in metrics_row(m).items()}


def links_emptied(start, st):
    return sum(1 for k, s in start.alloc.items() if s and not st.alloc.get(k))


def process_frame(load, idx, before, after):
    f = Frame(load, idx, before[idx], before[idx - 1] if idx > 0 else None)
    rows = []
    checks = 0

    def add(method, budget, channel, res, t, info=None, seed=None, extra=None):
        row = dict(load=load, frame=idx, method=method, budget=budget, channel=channel, seed=seed,
                   time_s=t, n_loaded=int(f.loaded.sum()), **metrics_row(res), **diagnostics(f, res))
        row.update(info or {})
        row.update(extra or {})
        rows.append(row)

    s0 = state_from_raw(before[idx])
    s1 = state_from_raw(after[idx])

    t = time.perf_counter()
    r0 = evaluate(f, s0, f.true)
    add("M0", None, "fresh", r0, time.perf_counter() - t, dict(n_eval=1, n_lp=1))

    t = time.perf_counter()
    r1 = evaluate(f, s1, f.true)
    add("M1", None, "fresh", r1, time.perf_counter() - t, dict(n_eval=1, n_lp=1, links_emptied=links_emptied(s0, s1)))

    t = time.perf_counter()
    r2 = evaluate(f, s0, f.true, "m2")
    add("M2", None, "fresh", r2, time.perf_counter() - t,
        dict(n_eval=1, n_lp=r2["n_lp"], best_iter=r2["best_iter"], worse_than_M0_by_rule=not not_worse(r2, r0)))

    t = time.perf_counter()
    s4, r4, info = run_m4(f, s0, r0, f.true)
    add("M4", None, "fresh", r4, time.perf_counter() - t, info)
    assert not_worse(r4, r0), "M4 ended worse than its start"
    checks += 1

    for b in BUDGETS:
        t = time.perf_counter()
        s3, r3, info, log = verified_search(f, s0, r0, b, f.true, "lp")
        add("M3", b, "fresh", r3, time.perf_counter() - t, info)
        assert not_worse(r3, r0), "M3 ended worse than its start"
        checks += 1
        assert links_emptied(s0, s3) == 0

        # C2: replay what M3 proposed, with no check at all.
        t = time.perf_counter()
        st = s0
        applied = 0
        for mv in log:
            new = apply_move(st, mv)
            if new is not None:
                st, applied = new, applied + 1
        rc = evaluate(f, st, f.true)
        add("C2", b, "fresh", rc, time.perf_counter() - t, dict(n_eval=1, n_applied=applied, n_proposed=len(log)))

        # C2top: the milder reading. Only the proposer's first choice each round, still unchecked.
        t = time.perf_counter()
        st, rt = s0, r0
        applied = 0
        for _ in range(b // BATCH):
            props = m3_proposals(f, st, rt, f.true)
            new = next((n for n in (apply_move(st, m) for m in props) if n is not None), None)
            if new is None:
                break
            st, rt, applied = new, evaluate(f, new, f.true), applied + 1
        add("C2top", b, "fresh", rt, time.perf_counter() - t, dict(n_eval=applied, n_applied=applied))

        for seed in range(C1_SEEDS):
            rng = np.random.default_rng([load, idx, b, seed])
            t = time.perf_counter()
            sc, rc, info, _ = verified_search(f, s0, r0, b, f.true, "lp", rng)
            add("C1", b, "fresh", rc, time.perf_counter() - t, info, seed=seed)
            assert not_worse(rc, r0), "C1 ended worse than its start"
            checks += 1

        t = time.perf_counter()
        s5, r5, info, start5 = run_m5(f, s0, f.true, b)
        add("M5", b, "fresh", r5, time.perf_counter() - t, info,
            extra=dict(worse_than_M0_by_rule=not not_worse(r5, r0)))
        checks += 1
        assert links_emptied(s0, s5) == 0

        t = time.perf_counter()
        s6, r6, info, start6 = run_m5(f, s1, f.true, b)
        add("M6", b, "fresh", r6, time.perf_counter() - t, info,
            extra=dict(worse_than_M1_by_rule=not not_worse(r6, r1)))
        checks += 1

    if f.stale is not None:
        dec0 = evaluate(f, s0, f.stale)
        t = time.perf_counter()
        r = evaluate(f, s0, f.true)
        add("M0", None, "stale", r, time.perf_counter() - t, dict(n_eval=1), extra=frozen_row(f, s0, dec0))

        t = time.perf_counter()
        st, dec, info = run_m4(f, s0, dec0, f.stale)
        assert not_worse(dec, dec0), "M4 stale ended worse than its start on the decision channel"
        checks += 1
        r = evaluate(f, st, f.true)
        add("M4", None, "stale", r, time.perf_counter() - t, info,
            extra=dict(frozen_row(f, st, dec), true_worse_than_M0_by_rule=not not_worse(r, r0), dec_failed=dec["failed"], dec_J=dec["J"]))

        for b in BUDGETS:
            t = time.perf_counter()
            st, dec, info, _ = verified_search(f, s0, dec0, b, f.stale, "lp")
            assert not_worse(dec, dec0), "M3 stale ended worse than its start on the decision channel"
            checks += 1
            r = evaluate(f, st, f.true)
            add("M3", b, "stale", r, time.perf_counter() - t, info,
                extra=dict(frozen_row(f, st, dec), true_worse_than_M0_by_rule=not not_worse(r, r0), dec_failed=dec["failed"], dec_J=dec["J"]))

            t = time.perf_counter()
            st, dec, info, _ = run_m5(f, s0, f.stale, b)
            checks += 1
            r = evaluate(f, st, f.true, "m2")
            add("M5", b, "stale", r, time.perf_counter() - t, info,
                extra=dict(frozen_row(f, st, dec), true_worse_than_M0_by_rule=not not_worse(r, r0), dec_failed=dec["failed"], dec_J=dec["J"]))
    return rows, checks


_cache = {}


def _block_network():
    def refuse(*a, **k):
        raise RuntimeError("network is disabled in step 2")
    socket.socket.connect = refuse
    socket.create_connection = refuse


def work(task):
    load, idx = task
    _block_network()
    if _cache.get("load") != load:
        _cache.clear()
        _cache["load"] = load
        _cache["before"] = json.load(open(COPY / f"simulation_data_cvx_drl_resource_{load}.json", encoding="utf-8"))
        _cache["after"] = json.load(open(COPY / f"simulation_data_optimized_{load}.json", encoding="utf-8"))
    t = time.perf_counter()
    rows, checks = process_frame(load, idx, _cache["before"], _cache["after"])
    return load, idx, rows, checks, time.perf_counter() - t


def default(o):
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(type(o))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if args.pilot:
        for task in [(30, 1), (50, 5)]:
            load, idx, rows, checks, dt = work(task)
            print(f"L{load} f{idx}: {dt:.1f}s, {checks} guarantee checks, {len(rows)} rows")
            seen = set()
            for r in rows:
                key = (r["method"], r["budget"], r["channel"])
                if key in seen:
                    continue
                seen.add(key)
                print(f"  {r['method']:6} B={str(r['budget']):5} {r['channel']:5} failed={r['failed']:3d} "
                      f"succ={r['success_loaded']:.3f} D={r['total_delay']:.2f} E={r['energy']:.2f} J={r['J']:.3f} "
                      f"t={r['time_s']:.3f}s eval={r.get('n_eval')} rb={r.get('n_rb')} pow={r.get('n_power')} m4={r.get('m4_accepted')}")
        return

    done = set()
    if ROWS.exists():
        with open(ROWS, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                done.add((r["load"], r["frame"]))
    tasks = [(L, i) for L in LOADS for i in range(N_FRAMES) if (L, i) not in done]
    print(f"{len(done)} frames already done, {len(tasks)} to go, {args.workers} workers", flush=True)
    total_checks = 0
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool, open(ROWS, "a", encoding="utf-8") as out:
        futures = {pool.submit(work, t): t for t in tasks}
        for n, fut in enumerate(as_completed(futures), start=1):
            load, idx, rows, checks, dt = fut.result()  # a failed assert in a worker stops the run here
            total_checks += checks
            for r in rows:
                out.write(json.dumps(dict(r, guarantee_checks=checks), default=default) + "\n")
            out.flush()
            print(f"[{n}/{len(tasks)}] L{load} f{idx} {dt:.0f}s checks={checks} elapsed={time.perf_counter() - t0:.0f}s", flush=True)
    print("guarantee checks passed in this run:", total_checks)


if __name__ == "__main__":
    main()
