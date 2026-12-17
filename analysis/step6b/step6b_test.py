"""Step 6b test runs, single process: O0, O1, O2, O3, M5O3@1s, B1', B2' (0.1 and 0.2 grid), naive greedy B2 of step 6.

usage: step6b_test.py authors | sim        (choices frozen in step6b_choice.json)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step6"))

import numpy as np  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
CH = json.load(open(HERE / "step6b_choice.json", encoding="utf-8"))


def run_slot(L, idx, raw, q, rows, extra):
    def fresh():
        t0 = time.perf_counter()
        f = k5.frame_of(L, idx, raw)
        f.t0 = t0
        return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

    def add(name, f, st, res, held, **kw):
        rows.append(dict(extra, method=name, time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, st, res, held), **kw))

    f, s0, dec, held = fresh()
    ri, ru = c.compute_rates(f, s0, dec)
    r0 = g4.o0(f, s0, ri, ru, np.zeros(f.n))
    add("O0", f, s0, r0, held)
    for name, fn in (("O1", g4.o1), ("O2", g4.o2)):
        f, s0, dec, held = fresh()
        ri, ru = c.compute_rates(f, s0, dec)
        add(name, f, s0, fn(f, s0, ri, ru, np.zeros(f.n)), held)
    f, s0, dec, held = fresh()
    add("O3", f, s0, k6.o3plus(f, s0, dec, "O3"), held)
    f, s0, dec, held = fresh()
    if q.get("q") is None:
        q["q"] = k6.initial_queues(f)
    res, qb, qu, terms = b6.dpp_terms(f, s0, dec, CH["V_eff"], *q["q"])
    q["q"] = (qb, qu)
    add("B1'", f, s0, res, held, queues_zero=terms["all_queues_zero"])
    for name, step in (("B2'", 0.1), ("B2'-0.2", 0.2)):
        f, s0, dec, held = fresh()
        ri, ru = c.compute_rates(f, s0, dec)
        o0 = g4.o0(f, s0, ri, ru, np.zeros(f.n))
        res = b6.greedy_exact(f, s0, dec, o0, step)
        add(name, f, s0, res, held, evals=res["b2_evals"])
    f, s0, dec, held = fresh()
    ri, ru = c.compute_rates(f, s0, dec)
    add("B2 (naive)", f, s0, k6.greedy_eft(f, s0, dec, g4.o0(f, s0, ri, ru, np.zeros(f.n))), held)
    f, s0, dec, held = fresh()
    st, res = T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
    rows.append(dict(extra, method="M5O3@1s", time_s=min(time.perf_counter() - f.t0, 1.0), **k5.row_metrics(f, st, res, held)))


def main(which):
    s2._block_network()
    out = open(HERE / f"step6b_test_{which}.jsonl", "w", encoding="utf-8")
    if which == "authors":
        for L in s2.LOADS:
            before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
            q = {}
            for idx in range(s2.N_FRAMES):
                rows = []
                run_slot(L, idx, before[idx], q, rows, dict(load=L, frame=idx))
                for r in rows:
                    out.write(json.dumps(r, default=s2.default) + "\n")
                out.flush()
            print(L, flush=True)
    else:
        import step6_train as T
        q, last = {}, None
        for seed, L, slot, raw in T.slots(range(10)):
            if (seed, L) != last:
                q, last = {}, (seed, L)
            rows = []
            run_slot(L, 1000 * seed + slot, raw, q, rows, dict(seed=seed, load=L, slot=slot))
            for r in rows:
                out.write(json.dumps(r, default=s2.default) + "\n")
            out.flush()
            if slot == 19:
                print(seed, L, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
