"""Independent hand-check of the delay model. Plain loops, standard library only, no import from our evaluator.

Reads audit_inputs.json (allocation, powers, channels and the LP offloading fractions of 3 frames) and writes
audit_manual_out.json with every intermediate number per vehicle.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
B_RB = 180e3
SLOTS = 2
C = 1000.0                     # cycles per bit
F_LOCAL, F_UAV, F_BS = 0.5e9, 5e9, 9e9


def rate_mbps(p_dbm, gains_db, noise_psd_dbm, losses_db):
    """Sum of received power over the RBs of a link (full power on each RB), noise over all of them."""
    n = len(losses_db)
    if n == 0:
        return 0.0
    signal_mw = 0.0
    for loss in losses_db:
        signal_mw += 10 ** ((p_dbm + gains_db - loss) / 10)
    noise_mw = 10 ** ((noise_psd_dbm + 10 * math.log10(n * B_RB)) / 10)
    return n * B_RB * math.log2(1 + signal_mw / noise_mw) / 1e6 / SLOTS


def fifo(arrivals, comps):
    """Serve in arrival order: start = max(arrival, previous finish). Returns (start, finish) per entry."""
    order = sorted(range(len(arrivals)), key=lambda i: arrivals[i])
    start, finish = [0.0] * len(arrivals), [0.0] * len(arrivals)
    prev = None
    for i in order:
        s = arrivals[i] if prev is None else max(arrivals[i], prev)
        start[i], finish[i] = s, s + comps[i]
        prev = finish[i]
    return start, finish


def frame(fr):
    n, U = len(fr["task_loads"]), len(fr["v2u_connection_matrix"][0])
    d = fr["task_loads"]
    conn = fr["v2u_connection_matrix"]
    g_l, g_i, g_u = fr["g_l"], fr["g_i"], fr["g_u"]
    ri = [0.0] * n
    ru = [[0.0] * U for _ in range(n)]
    for v in range(n):
        rbs = [s[1] for s in fr["alloc"]["v2i"].get(str(v), [])]
        ri[v] = rate_mbps(fr["p_i"][v], 3 + 8, -174 + 5, [fr["v2i_abs"][v] + fr["v2i_ff"][v][r] for r in rbs])
        for u, slots in fr["alloc"]["v2u"].get(str(v), {}).items():
            u = int(u)
            rbs = [s[1] for s in slots]
            ru[v][u] = rate_mbps(fr["p_u"][v], 3 + 3, -174 + 9, [fr["v2u_pl"][v][u] + fr["v2u_ff"][v][u][r] for r in rbs])
    # BS: every vehicle is in the queue (zero-load vehicles arrive at t = 0 with zero work, as in the authors' code)
    load_i = [d[v] * g_i[v] for v in range(n)]
    tx_i = [load_i[v] / (ri[v] if ri[v] > 0 else 1e-10) for v in range(n)]
    comp_i = [load_i[v] * 1e6 * C / F_BS for v in range(n)]
    st_i, fin_i = fifo(tx_i, comp_i)
    out = [dict(veh=v, load_mb=d[v], g_local=g_l[v], g_bs=g_i[v], rbs_v2i=len(fr["alloc"]["v2i"].get(str(v), [])), rate_v2i_mbps=ri[v],
                tx_bs=tx_i[v], arrival_bs=tx_i[v], start_bs=st_i[v], wait_bs=st_i[v] - tx_i[v], comp_bs=comp_i[v], total_bs=fin_i[v])
           for v in range(n)]
    for v in range(n):
        out[v]["local"] = d[v] * g_l[v] * 1e6 * C / F_LOCAL
        out[v].update(uav=None, g_uav=0.0, rbs_v2u=0, rate_v2u_mbps=0.0, tx_uav=0.0, wait_uav=0.0, comp_uav=0.0, total_uav=0.0)
    for u in range(U):
        idx = [v for v in range(n) if conn[v][u] == 1]
        if not idx:
            continue
        load = [d[v] * g_u[v][u] for v in idx]
        tx = [load[k] / ru[v][u] if ru[v][u] > 0 else 0.0 for k, v in enumerate(idx)]
        comp = [load[k] * 1e6 * C / F_UAV for k in range(len(idx))]
        st, fin = fifo(tx, comp)
        for k, v in enumerate(idx):
            out[v].update(uav=u, g_uav=g_u[v][u], rbs_v2u=len(fr["alloc"]["v2u"].get(str(v), {}).get(str(u), [])), rate_v2u_mbps=ru[v][u],
                          tx_uav=tx[k], wait_uav=st[k] - tx[k], comp_uav=comp[k], total_uav=fin[k])
    for o in out:
        o["delay"] = max(o["local"], o["total_bs"], o["total_uav"])
        o["deadline_met"] = o["delay"] <= 1.0
    return out


if __name__ == "__main__":
    inp = json.load(open(HERE / "audit_inputs.json", encoding="utf-8"))
    json.dump({k: frame(fr) for k, fr in inp.items()}, open(HERE / "audit_manual_out.json", "w", encoding="utf-8"), indent=1)
    print("manual frames:", list(inp))
