"""Step 3 Part C: optimized version of the best method of Parts A/B (M5_B30+V2V, R=150, k=4, least-damage, LS + E_erg).

Three changes, reported separately:
  warm     : one HiGHS model per frame with only the changed entries updated, so each solve starts from the last basis
  vector   : FIFO arithmetic without Python loops over vehicles
  early    : stop the edit search when a round accepts nothing (this one can change the answer, by design)

usage: step3_fast.py check | run <tag>   Run alone: the times are the measurement.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import highspy  # noqa: E402
import numpy as np  # noqa: E402

import step3_common as c  # noqa: E402
import step3_run as r3  # noqa: E402

s2 = c.s2
R, K_SL = 150, 4
INF = highspy.kHighsInf


class FastLP:
    """ExtendedLP's model kept alive in HiGHS. Same rows and columns, so a solve differs only by which optimal vertex it lands on."""

    def __init__(self, f):
        self.f = f
        M, U = f.n, s2.N_UAV
        self.M, self.U = M, U
        self.D = f.d * 1e6
        self.alpha = f.conn
        self.fm, self.fi, self.fu, self.cyc, self.kappa = s2.F_LOCAL, s2.F_BS, s2.F_UAV, s2.CYCLES_PER_BIT, 1e-27
        self.w2, self.w3 = 0.001, 0.2
        self.p_s = 10 ** (c.P_V2V_DBM / 10) / 1000
        self.col_gl = M + np.arange(M) * (2 + U)
        self.col_gi = self.col_gl + 1
        self.col_gu = self.col_gl[:, None] + 2 + np.arange(U)
        self.col_x = M + M * (2 + U) + np.arange(M)
        self.col_h = self.col_x + M
        n_col = M + M * (2 + U) + 2 * M
        self.row_eq = np.arange(M)
        self.row_cap_u = M + np.arange(U)
        self.row_cap_i = M + U
        base = M + U + 1
        self.row_loc = base + 3 * np.arange(M)
        self.row_i = self.row_loc + 1
        self.row_u = self.row_loc + 2
        self.row_dl = base + 3 * M + np.arange(M)
        self.row_h = self.row_dl + M
        n_row = base + 5 * M

        # All rate-dependent entries start at 1 so the sparsity holds them; the first solve overwrites them.
        cols = [[] for _ in range(n_col)]

        def put(row, col, val):
            cols[col].append((row, val))

        for m in range(M):
            put(self.row_eq[m], self.col_gl[m], 1.0)
            put(self.row_eq[m], self.col_gi[m], 1.0)
            put(self.row_eq[m], self.col_h[m], 1.0)
            put(self.row_loc[m], m, -1.0)
            put(self.row_i[m], m, -1.0)
            put(self.row_u[m], m, -1.0)
            put(self.row_h[m], m, -1.0)
            put(self.row_dl[m], m, 1.0)
            put(self.row_dl[m], self.col_x[m], -self.w3)
            if self.D[m] > 0:
                put(self.row_loc[m], self.col_gl[m], self.D[m] * self.cyc / self.fm)
                put(self.row_i[m], self.col_gi[m], 1.0)
                put(self.row_h[m], self.col_h[m], 1.0)
            put(self.row_cap_i, self.col_gi[m], self.D[m])
            for u in range(U):
                if self.alpha[m, u] == 1:
                    put(self.row_eq[m], self.col_gu[m, u], 1.0)
                    put(self.row_cap_u[u], self.col_gu[m, u], self.D[m])
                    if self.D[m] > 0:
                        put(self.row_u[m], self.col_gu[m, u], 1.0)
        lp = highspy.HighsLp()
        lp.num_col_, lp.num_row_ = n_col, n_row
        cost = np.zeros(n_col)
        cost[:M] = 1.0
        cost[self.col_x] = 1.0
        cost[self.col_gl] = self.w2 * self.kappa * self.fm ** 2 * self.D * self.cyc
        lower = np.zeros(n_col)
        upper = np.full(n_col, INF)
        upper[M:M + M * (2 + U)] = 1.0
        upper[self.col_h] = 0.0
        for m in range(M):
            for u in range(U):
                if self.alpha[m, u] != 1:
                    upper[self.col_gu[m, u]] = 0.0
        row_lo = np.full(n_row, -INF)
        row_up = np.zeros(n_row)
        row_lo[self.row_eq] = 1.0
        row_up[self.row_eq] = 1.0
        row_up[self.row_cap_u] = self.fu / self.cyc
        row_up[self.row_cap_i] = self.fi / self.cyc
        row_up[self.row_dl] = 0.9
        lp.col_cost_, lp.col_lower_, lp.col_upper_, lp.row_lower_, lp.row_upper_ = cost, lower, upper, row_lo, row_up
        start = [0]
        index, value = [], []
        for col in cols:
            for row, val in sorted(col):
                index.append(row)
                value.append(val)
            start.append(len(index))
        lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
        lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = start, index, value
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("presolve", "off")
        h.setOptionValue("solver", "simplex")
        h.setOptionValue("threads", 1)
        h.passModel(lp)
        self.h = h
        self.last = dict(ci=np.full(M, np.nan), ti=np.full(M, np.nan), cu=np.full((M, U), np.nan), tu=np.full((M, U), np.nan),
                         ch=np.full(M, np.nan), th=np.full(M, np.nan), qi=np.full(M, np.nan), qu=np.full(M, np.nan),
                         ub_i=np.full(M, np.nan), ub_u=np.full((M, U), np.nan), ub_h=np.full(M, np.nan))

    def solve(self, st, ri, ru, rs, qi, qu):
        D, h, last = self.D, self.h, self.last
        w_i = 10 ** (st.p_i / 10) / 1000
        w_u = 10 ** (st.p_u / 10) / 1000
        rib, rub, rsb = ri * 1e6, ru * 1e6, rs * 1e6
        loaded = D > 0
        ok_i = rib > 0
        ok_u = (rub > 0) & (self.alpha == 1)
        ok_h = (rsb > 0) & loaded
        with np.errstate(divide="ignore", invalid="ignore"):
            d_i = np.where(ok_i, D / rib, 0.0)
            d_u = np.where(ok_u, D[:, None] / rub, 0.0)
            d_h = np.where(ok_h, D / rsb, 0.0)
        new_ti = np.where(loaded & ok_i, d_i + D * self.cyc / self.fi, 0.0)
        new_ci = np.where(ok_i, self.w2 * (w_i * d_i + self.kappa * self.fi ** 2 * D * self.cyc), 0.0)
        new_tu = np.where(loaded[:, None] & ok_u, d_u + D[:, None] * self.cyc / self.fu, 0.0)
        new_cu = np.where(ok_u, self.w2 * (w_u[:, None] * d_u + self.kappa * self.fu ** 2 * D[:, None] * self.cyc), 0.0)
        new_th = np.where(ok_h, d_h + D * self.cyc / self.fm, 0.0)
        new_ch = np.where(ok_h, self.w2 * (self.p_s * d_h + self.kappa * self.fm ** 2 * D * self.cyc), 0.0)
        new_qi = np.where(loaded, -qi, 0.0)
        new_qu = np.where(loaded, -qu, 0.0)
        ub_i = np.where(ok_i, 1.0, 0.0)
        ub_u = np.where(ok_u, 1.0, 0.0)
        ub_h = np.where(ok_h, 1.0, 0.0)
        for m in np.where(new_ti != last["ti"])[0]:
            if loaded[m]:
                h.changeCoeff(int(self.row_i[m]), int(self.col_gi[m]), float(new_ti[m]))
        for m in np.where(new_ci != last["ci"])[0]:
            h.changeColCost(int(self.col_gi[m]), float(new_ci[m]))
        for m, u in zip(*np.where(new_tu != last["tu"])):
            if loaded[m] and self.alpha[m, u] == 1:
                h.changeCoeff(int(self.row_u[m]), int(self.col_gu[m, u]), float(new_tu[m, u]))
        for m, u in zip(*np.where(new_cu != last["cu"])):
            h.changeColCost(int(self.col_gu[m, u]), float(new_cu[m, u]))
        for m in np.where(new_th != last["th"])[0]:
            if loaded[m]:
                h.changeCoeff(int(self.row_h[m]), int(self.col_h[m]), float(new_th[m]))
        for m in np.where(new_ch != last["ch"])[0]:
            h.changeColCost(int(self.col_h[m]), float(new_ch[m]))
        for m in np.where(new_qi != last["qi"])[0]:
            h.changeRowBounds(int(self.row_i[m]), -INF, float(new_qi[m]))
        for m in np.where(new_qu != last["qu"])[0]:
            h.changeRowBounds(int(self.row_u[m]), -INF, float(new_qu[m]))
        for m in np.where(ub_i != last["ub_i"])[0]:
            h.changeColBounds(int(self.col_gi[m]), 0.0, float(ub_i[m]))
        for m, u in zip(*np.where(ub_u != last["ub_u"])):
            h.changeColBounds(int(self.col_gu[m, u]), 0.0, float(ub_u[m, u]))
        for m in np.where(ub_h != last["ub_h"])[0]:
            h.changeColBounds(int(self.col_h[m]), 0.0, float(ub_h[m]))
        last.update(ti=new_ti, ci=new_ci, tu=new_tu, cu=new_cu, th=new_th, ch=new_ch, qi=new_qi, qu=new_qu, ub_i=ub_i, ub_u=ub_u, ub_h=ub_h)
        h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise ValueError("fast LP not optimal: " + h.modelStatusToString(h.getModelStatus()))
        x = np.array(h.getSolution().col_value)
        self.obj = h.getInfo().objective_function_value
        return x[self.col_gl], x[self.col_gi], x[self.col_gu], x[self.col_h]


def fifo_block(arr_unsorted, comp):
    """Queue per entry of one FIFO server, with the same order as the authors' evaluator."""
    order = np.argsort(arr_unsorted)
    arr, cp = arr_unsorted[order], comp[order]
    cs = np.cumsum(cp)
    fin = np.maximum.accumulate(arr - np.concatenate(([0.0], cs[:-1]))) + cs
    q = fin - cp - arr
    q[0] = 0.0
    out = np.zeros(len(order))
    out[order] = q
    return out


def fast_measure(f, st, ri, ru, rs, g_l, g_i, g_u, h):
    d = f.d
    li, lu = d * g_i, d[:, None] * g_u * f.conn
    tr_i = li / np.where(ri > 0, ri, 1e-10)
    tr_u = np.divide(lu, ru, out=np.zeros_like(lu), where=(ru > 0) & (f.conn == 1))
    comp_i = li * 1e6 * s2.CYCLES_PER_BIT / s2.F_BS
    comp_u = lu * 1e6 * s2.CYCLES_PER_BIT / s2.F_UAV
    q_i = fifo_block(tr_i, comp_i)
    q_u_m = np.zeros((f.n, s2.N_UAV))
    for u in range(s2.N_UAV):
        idx = np.where(f.conn[:, u] == 1)[0]
        if len(idx):
            q_u_m[idx, u] = fifo_block(tr_u[idx, u], comp_u[idx, u])
    t_local = d * g_l * 1e6 * s2.CYCLES_PER_BIT / s2.F_LOCAL
    t_i = tr_i + q_i + comp_i
    t_u = (tr_u + q_u_m + comp_u).max(axis=1)
    t_tr_h = np.divide(d * h, rs, out=np.zeros(f.n), where=rs > 0)
    t_cp_h = d * h * 1e6 * s2.CYCLES_PER_BIT / s2.F_LOCAL
    t_h = t_tr_h + t_cp_h
    delay = np.maximum.reduce([t_local, t_i, t_u, t_h])
    w_i = 10 ** (st.p_i / 10) / 1000
    w_u = 10 ** (st.p_u / 10) / 1000
    p_s = 10 ** (c.P_V2V_DBM / 10) / 1000
    k = 1e-27
    energy = float((k * s2.F_LOCAL ** 3 * t_local + k * s2.F_UAV ** 3 * (comp_u.sum(axis=1)) + k * s2.F_BS ** 3 * comp_i
                    + w_i * tr_i + w_u * tr_u.sum(axis=1) + p_s * t_tr_h + k * s2.F_LOCAL ** 3 * t_cp_h).sum())
    viol = float(np.maximum(0.0, delay - s2.DEADLINE).sum())
    total_d = float(delay.sum())
    return dict(delay=delay, times=dict(t_local=t_local, t_i=t_i, t_u=t_u, q_i=q_i, q_u=q_u_m.max(axis=1), t_h=t_h),
                failed=int((delay[f.loaded] > s2.DEADLINE).sum()), success_loaded=float((delay[f.loaded] <= s2.DEADLINE).mean()),
                success_50=float((delay <= s2.DEADLINE).sum() / f.n), total_delay=total_d, energy=energy, violation=viol,
                J=total_d + 0.001 * energy + 5 * viol, g=(g_l, g_i, g_u), h=h)


STATS = dict(lp=0)


def fast_rates(f, st, ch):
    """erg_rates with the per-RB capacity kept per vehicle. It depends only on power, so only changed powers are recomputed."""
    if not hasattr(f, "cap_i"):
        f.veh_u = np.array([v for v in range(f.n) if f.uav_of[v] is not None], dtype=int)
        f.uav_u = np.array([f.uav_of[v] for v in f.veh_u], dtype=int)
        f.cap_i, f.cap_u = np.zeros(f.n), np.zeros(f.n)
        f.p_i_seen, f.p_u_seen = np.full(f.n, np.nan), np.full(f.n, np.nan)
    ch_i = np.where(st.p_i != f.p_i_seen)[0]
    if len(ch_i):
        snr = st.p_i[ch_i] + c.GAIN_V2I - f.abs[ch_i] - (c.NOISE_V2I + c.N_DB_180)
        f.cap_i[ch_i] = c.mean_capacity(snr, ch.ray, ch.sign)
        f.p_i_seen[ch_i] = st.p_i[ch_i]
    mask = st.p_u[f.veh_u] != f.p_u_seen[f.veh_u]
    if mask.any():
        v, u = f.veh_u[mask], f.uav_u[mask]
        snr = st.p_u[v] + c.GAIN_V2U - f.path[v, u] - (c.NOISE_V2U + c.N_DB_180)
        f.cap_u[v] = c.mean_capacity(snr, ch.ric, ch.sign)
        f.p_u_seen[v] = st.p_u[v]
    n_i = np.zeros(f.n)
    n_u = np.zeros((f.n, s2.N_UAV))
    for k, s in st.alloc.items():
        if k[0] == "i":
            n_i[k[1]] = len(s)
        else:
            n_u[k[1], k[2]] = len(s)
    scale = c.RB_HZ / 1e6 / s2.N_TIMESLOTS
    return n_i * scale * f.cap_i, n_u * scale * f.cap_u[:, None]


def fast_solve(f, st, ch, rs, solver):
    lp = f.fast_lp
    ri, ru = fast_rates(f, st, ch)
    res = fast_measure(f, st, ri, ru, rs, *lp.solve(st, ri, ru, rs, f.qi, f.qu))
    STATS["lp"] += 1
    n_lp = 1
    if solver == "m2":
        best, cur = res, res
        qi, qu = f.qi, f.qu
        for _ in range(s2.FP_ITERS):
            new_qi, new_qu = cur["times"]["q_i"], cur["times"]["q_u"]
            if np.array_equal(new_qi, qi) and np.array_equal(new_qu, qu):
                break
            qi, qu = new_qi, new_qu
            n_lp += 1
            STATS["lp"] += 1
            try:
                cur = fast_measure(f, st, ri, ru, rs, *lp.solve(st, ri, ru, rs, qi, qu))
            except ValueError:
                break
            if cur["J"] < best["J"] - s2.J_TOL:
                best = cur
        res = best
    res["rates"], res["n_lp"] = (ri, ru), n_lp
    return res


def fast_evaluate(f, st, channel, solver="lp"):
    res = fast_solve(f, st, channel, np.zeros(f.n), solver)
    res["best_iter"] = 0
    return res


def fast_evaluate_v2v(f, st, channel, ctx, active, sl_rbs, solver):
    rs = np.zeros(f.n)
    if active:
        share = len(sl_rbs) / len(active)
        for v, h in active:
            rs[v] = ctx.rate(v, h, sl_rbs, share)
    return fast_solve(f, st, channel, rs, solver)


def early_search(f, start, start_res, budget, channel, solver):
    """verified_search that stops as soon as a round accepts nothing."""
    cur, cur_res = start, start_res
    used = 0
    while used < budget:
        cands = s2.m3_proposals(f, cur, cur_res, channel)
        if not cands:
            break
        batch = cands[:min(s2.BATCH, budget - used)]
        best_st = best_res = None
        for mv in batch:
            used += 1
            new = s2.apply_move(cur, mv)
            if new is None:
                continue
            r = fast_evaluate(f, new, channel, solver)
            if s2.better(r, cur_res) and (best_res is None or s2.better(r, best_res)):
                best_st, best_res = new, r
        if best_st is None:
            break
        cur, cur_res = best_st, best_res
    return cur, cur_res, used


def run_best(f, before, idx, early, evaluate_fn, v2v_fn):
    """M5_B30 under LS, then V2V with least-damage removal. Timed as a whole."""
    s0 = s2.state_from_raw(before[idx])
    dec = c.ErgChannel(f, +1)
    pos = np.array(before[idx]["veh_positions"], dtype=float)
    direction, speed = c.infer_mobility(before, idx)
    ctx = c.V2VContext(f, pos, dec)
    r0 = evaluate_fn(f, s0, dec)
    st, res = s0, evaluate_fn(f, s0, dec, "m2")
    if early:
        st, res, _ = early_search(f, st, res, 30, dec, "m2")
    else:
        st, res, _, _ = s2.verified_search(f, st, res, 30, dec, "m2")
    solver = "m2"
    if s2.better(r0, res):
        st, res, solver = s0, r0, "lp"
    assert s2.not_worse(res, r0)
    m5 = {k: res[k] for k in ("success_loaded", "J", "failed")}
    pairs = c.match_helpers(f.d, pos, direction, speed, r0["delay"], R)
    ld, _ = r3.least_damage(f, ctx, dec, st, K_SL)
    final, info = r3.run_v2v(f, ctx, dec, st, res, solver, pairs, ld[:K_SL])
    assert s2.not_worse(final, res)
    return dict(m5, final={k: final[k] for k in ("success_loaded", "success_50", "J", "failed", "total_delay", "energy")}, used=info["v2v_used"])


def check():
    """Fast pieces must agree with the originals before any timing means anything."""
    worst = dict(lp_obj=0.0, delay=0.0, energy=0.0)
    before = json.load(open(s2.COPY / "simulation_data_cvx_drl_resource_40.json", encoding="utf-8"))
    rng = np.random.default_rng(0)
    for idx in (2, 9, 15):
        f = s2.Frame(40, idx, before[idx], None)
        f.fast_lp = FastLP(f)
        st = s2.state_from_raw(before[idx])
        dec = c.ErgChannel(f, +1)
        for _ in range(25):
            props = s2.random_proposals(f, st, rng, 1)
            new = s2.apply_move(st, props[0])
            st = new if new is not None else st
            ri, ru = c.compute_rates(f, st, dec)
            fi, fu = fast_rates(f, st, dec)
            worst["rate"] = max(worst.get("rate", 0.0), float(np.abs(ri - fi).max()), float(np.abs(ru - fu).max()))
            rs = np.zeros(f.n)
            idle = np.where(f.d <= 0)[0]
            if len(idle) and rng.random() < 0.5:
                rs[np.where(f.d > 0)[0][:len(idle)]] = 0.3
            kw = dict(D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=f.qi, Qu=f.qu, Pv2u=10 ** (st.p_u / 10) / 1000, Pv2i=10 ** (st.p_i / 10) / 1000, delta_t=1.0)
            with np.errstate(divide="ignore", invalid="ignore"):
                slow = c.ExtendedLP(rs, **kw).solve()
            g = f.fast_lp.solve(st, ri, ru, rs, f.qi, f.qu)
            worst["lp_obj"] = max(worst["lp_obj"], abs(f.fast_lp.obj - slow["objective_value"]))
            a = c.measure_v2v(f, st, ri, ru, rs, *g)
            b = fast_measure(f, st, ri, ru, rs, *g)
            worst["delay"] = max(worst["delay"], float(np.abs(a["delay"] - b["delay"]).max()))
            worst["energy"] = max(worst["energy"], abs(a["energy"] - b["energy"]))
    print(worst)
    assert worst["lp_obj"] < 1e-6 and worst["delay"] < 1e-9 and worst["energy"] < 1e-6


def run(tag):
    """tag: slow = the original code; warm = fast LP and FIFO, same search; warm_early = also stops early."""
    s2._block_network()
    slow_eval, slow_v2v = s2.evaluate, c.evaluate_v2v
    if tag != "slow":
        s2.evaluate = fast_evaluate
        c.evaluate_v2v = fast_evaluate_v2v
    frames = r3.TIMING_FRAMES if tag == "slow" else range(s2.N_FRAMES)
    out = []
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in frames:
            f = s2.Frame(L, idx, before[idx], None)
            t = time.perf_counter()
            if tag != "slow":
                f.fast_lp = FastLP(f)
                r = run_best(f, before, idx, tag == "warm_early", fast_evaluate, fast_evaluate_v2v)
            else:
                r = run_best(f, before, idx, False, slow_eval, slow_v2v)
            out.append(dict(load=L, frame=idx, time_s=time.perf_counter() - t, **r))
        print(L, np.median([x["time_s"] for x in out]), flush=True)
    with open(HERE / f"step3_fast_{tag}.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, default=s2.default)
    ts = np.array([x["time_s"] for x in out])
    print(tag, "median", np.median(ts), "p95", np.percentile(ts, 95), "max", ts.max(), "lp", STATS["lp"],
          "success", np.mean([x["final"]["success_loaded"] for x in out]) * 100, "J", np.mean([x["final"]["J"] for x in out]))


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check()
    else:
        run(sys.argv[2])
