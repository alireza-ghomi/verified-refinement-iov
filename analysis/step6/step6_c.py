"""Step 6 Part C: scalability on our simulator (authors_like), single process. Seeds 200-204 x 20 slots per configuration.

N in {30, 50, 75, 100}, U in {3, 5, 8}; area, roads, BS and UAV ring scaled by sqrt(N/50); total load 0.8 N Mb; Qi/Qu of load 40.
All arrays padded to 8 UAV columns (s2.N_UAV = 8 in this process). Start allocation: heuristic for every configuration
(RBs by task size, max power); for N=50, U=5 also the DDPG start. Configurations run small to large.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step4"))
sys.path.insert(0, str(HERE.parent / "step4" / "uavmec"))

import numpy as np  # noqa: E402

import step6_test as T  # noqa: E402
from uavmec import authors_like as AL  # noqa: E402
from uavmec.config import Config  # noqa: E402

s2, k6 = T.s2, T.k6
U_MAX = 8
s2.N_UAV = U_MAX
CONFIGS = [(N, U) for N in (30, 50, 75, 100) for U in (3, 5, 8)]
SEEDS = range(200, 205)
SLOTS = 20


class _Q(dict):
    def __missing__(self, key):
        return self["40"]


class ScaledEpisode(AL.AuthorsLikeEpisode):
    def __init__(self, cfg, seed, load_mb, scale):
        super().__init__(cfg, seed, load_mb)
        ang = np.linspace(0, 2 * np.pi, cfg.U, endpoint=False)
        self.uav = np.stack([150 * scale + 80 * scale * np.cos(ang), 150 * scale + 80 * scale * np.sin(ang), np.full(cfg.U, cfg.z_min)], 1)


def config(N, U):
    s = float(np.sqrt(N / 50))
    return Config(spectrum="authors_like", M=N, U=U, area=300 * s, roads=tuple(r * s for r in (50.0, 150.0, 250.0)), bs_pos=(150 * s, 150 * s, 25.0)), s


def pad(raw, U):
    """Pad UAV columns to U_MAX (no connection, very large loss)."""
    out = dict(raw)
    conn = np.array(raw["v2u_connection_matrix"])
    n = conn.shape[0]
    c2 = np.zeros((n, U_MAX), int)
    c2[:, :U] = conn
    pl = np.full((n, U_MAX), 300.0)
    pl[:, :U] = np.array(raw["v2u_pathloss"])
    ff = np.zeros((n, U_MAX, 55))
    ff[:, :U] = np.array(raw["v2u_fast_fading"])
    out.update(v2u_connection_matrix=c2.tolist(), v2u_pathloss=pl.tolist(), v2u_fast_fading=ff.tolist())
    return out


def heuristic_alloc(raw):
    """RBs proportional to task size, max power (action_to_alloc with [1, 1, w, w]). If there are more links than the 110 units:
    one V2I unit per loaded vehicle (largest task first), the rest one V2U unit each to the largest tasks."""
    d = np.array(raw["task_loads"])
    conn = np.array(raw["v2u_connection_matrix"])
    n_links = int((d > 0).sum() + ((d > 0) & (conn.sum(1) > 0)).sum())
    cfg = Config(spectrum="authors_like")
    if n_links <= 110:
        w = 0.05 + 0.9 * d / max(d.max(), 1.0)
        alloc, power = AL.action_to_alloc(np.stack([np.ones_like(w), np.ones_like(w), w, w], 1), raw, cfg)
        return dict(raw, detailed_allocation=alloc, power_matrix=power)
    abs_i, ff_i = np.array(raw["v2i_abs"]), np.array(raw["v2i_fast_fading"])
    pl_u, ff_u = np.array(raw["v2u_pathloss"]), np.array(raw["v2u_fast_fading"])
    free = {(t, r) for t in range(2) for r in range(55)}
    v2i, v2u = {}, {}
    order = sorted(np.where(d > 0)[0], key=lambda v: (-d[v], v))
    links = [("i", v) for v in order] + [("u", v) for v in order if conn[v].sum() > 0]
    for kind, v in links:
        if not free:
            break
        if kind == "i":
            tr = min(free, key=lambda x: (abs_i[v] + ff_i[v, x[1]], x))
            v2i[str(v)] = [list(tr)]
        else:
            u = int(np.where(conn[v] == 1)[0][0])
            tr = min(free, key=lambda x: (pl_u[v, u] + ff_u[v, u, x[1]], x))
            v2u.setdefault(str(v), {})[str(u)] = [list(tr)]
        free.remove(tr)
    n = len(d)
    return dict(raw, detailed_allocation=dict(v2i=v2i, v2u=v2u), power_matrix=dict(V2I_power_dBm=[23.0] * n, V2U_power_dBm=[23.0] * n))


def main():
    s2._block_network()
    import step4_b as Bm
    path = HERE / "step6_c_rows.jsonl"
    done = {(json.loads(x)["N"], json.loads(x)["U"], json.loads(x)["start"]) for x in open(path, encoding="utf-8")} if path.exists() else set()
    out = open(path, "a", encoding="utf-8")
    runs = [(N, U, "heuristic") for N, U in CONFIGS]
    runs.insert(runs.index((50, 5, "heuristic")) + 1, (50, 5, "ddpg"))
    for N, U, start in runs:
        if (N, U, start) in done:
            continue
        cfg, scale = config(N, U)
        load = round(0.8 * N, 1)
        t_cfg = time.perf_counter()
        for seed in SEEDS:
            ep = ScaledEpisode(cfg, seed, load, scale)
            q = {}
            for slot in range(SLOTS):
                raw0, stt = ep.frame()
                raw = Bm.allocate(raw0, stt) if start == "ddpg" else heuristic_alloc(raw0)
                raw = pad(raw, U)
                rows = []
                T.run_slot(40, 1000 * seed + slot, raw, q, rows, dict(N=N, U=U, start=start, seed=seed, slot=slot, load_mb=load))
                for r in rows:
                    out.write(json.dumps(r, default=s2.default) + "\n")
                out.flush()
        print(N, U, start, f"{time.perf_counter() - t_cfg:.0f}s", flush=True)


_TABLE = json.load(open(AL.Q_TABLE, encoding="utf-8"))
_SCALED_Q = {"Qi": _Q(_TABLE["Qi"]), "Qu": _Q(_TABLE["Qu"])}   # loads other than 30..50 use the load-40 row
AL.q_table = lambda: _SCALED_Q

if __name__ == "__main__":
    main()
