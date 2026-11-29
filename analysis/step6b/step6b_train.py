"""Step 6b, training seeds only: P0, step-6 B1 diagnosis, V grid for B1', and the RB-unit count m for the harder exact instances.
Also the step-6 B1 diagnosis on the authors' frames (diagnosis only; nothing is chosen there). Writes step6b_choice.json."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step6"))

import numpy as np  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_train as T  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
VS = (1e-4, 1e-3, 1e-2, 1e-1, 1.0, 10.0, 100.0)


def run_dpp(frames, V_eff, label, out):
    """frames: iterable of (group, raw); queues restart at each new group."""
    q, last, rows = None, None, []
    for grp, L, idx, raw in frames:
        f = k5.frame_of(L, idx, raw)
        st = s2.state_from_raw(raw)
        dec = c.ErgChannel(f, +1)
        if grp != last:
            q, last = k6.initial_queues(f), grp
        res, qb, qu, terms = b6.dpp_terms(f, st, dec, V_eff, *q)
        q = (qb, qu)
        rows.append(dict(label=label, V_eff=V_eff, group=str(grp), idx=idx, **g4.metrics(res), **terms))
    for r in rows:
        out.write(json.dumps(r) + "\n")
    return rows


def main():
    s2._block_network()
    train = [((seed, L), L, 1000 * seed + slot, raw) for seed, L, slot, raw in T.slots(range(100, 108))]
    authors = []
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        authors += [(L, L, i, before[i]) for i in range(s2.N_FRAMES)]
    P0, o0s = [], []
    for grp, L, idx, raw in train:
        f = k5.frame_of(L, idx, raw)
        st = s2.state_from_raw(raw)
        P0.append(b6.lp_objective_o0(f, st, c.ErgChannel(f, +1)))
        o0s.append(g4.o0(f, st, *c.compute_rates(f, st, c.ErgChannel(f, +1)), np.zeros(f.n))["success_loaded"])
    P0 = float(np.mean(P0))
    out = open(HERE / "step6b_train_rows.jsonl", "w", encoding="utf-8")
    diag = {}
    for name, frames in (("train", train), ("authors", authors)):
        rows = run_dpp(frames, 1.0, f"step6_B1_{name}", out)
        q, p = np.array([r["queue_term"] for r in rows]), np.array([r["penalty_term"] for r in rows])
        diag[name] = dict(slots=len(rows), queue_term_mean=float(q.mean()), penalty_term_mean=float(p.mean()),
                          ratio_median=float(np.median(q / p)), share_all_queues_zero=float(np.mean([r["all_queues_zero"] for r in rows])),
                          work_bs_mean=float(np.mean([r["work_bs"] for r in rows])), work_bs_max=float(np.max([r["work_bs"] for r in rows])),
                          work_uav_max=float(np.max([r["work_uav_max"] for r in rows])))
    grid = {}
    for V in VS:
        rows = run_dpp(train, V / P0, "B1prime_train", out)
        grid[V] = dict(success=float(np.mean([r["success_loaded"] for r in rows]) * 100), J=float(np.mean([r["J"] for r in rows])),
                       share_nonzero_queues=float(np.mean([not r["all_queues_zero"] for r in rows])),
                       queue_term_mean=float(np.mean([r["queue_term"] for r in rows])), penalty_term_mean=float(np.mean([r["penalty_term"] for r in rows])))
        print(V, grid[V], flush=True)
    top = max(g["success"] for g in grid.values())
    V = min((v for v in VS if grid[v]["success"] >= top - 0.05), key=lambda v: grid[v]["J"])
    o0_train = float(np.mean(o0s) * 100)
    # harder exact instances: the largest m in {4,3,2,1} with mean O0 failures >= 1 on 50 training instances
    m_choice, m_table = {}, {}
    for N in (6, 8):
        m_table[N] = {}
        for m in (4, 3, 2, 1):
            fails = []
            for j in range(50):
                raw = b6.hard_instance(N, 100 + j % 8, 1000 + j, m)
                f = k5.frame_of(40, 8000 + j, raw)
                st = s2.state_from_raw(raw)
                fails.append(g4.o0(f, st, *c.compute_rates(f, st, c.ErgChannel(f, +1)), np.zeros(f.n))["failed"])
            m_table[N][m] = float(np.mean(fails))
        m_choice[N] = next((m for m in (4, 3, 2, 1) if m_table[N][m] >= 1.0), 1)
    res = dict(P0=P0, diagnosis_step6_B1=diag, V_grid=grid, V=V, V_eff=V / P0, O0_train_success=o0_train,
               best_minus_O0_train=grid[V]["success"] - o0_train, within_0p2_of_O0=bool(abs(grid[V]["success"] - o0_train) < 0.2),
               m_table=m_table, m=m_choice)
    json.dump(res, open(HERE / "step6b_choice.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
