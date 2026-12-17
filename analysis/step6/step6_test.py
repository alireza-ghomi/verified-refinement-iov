"""Step 6 test runs (single process): O0, O3, O3+, B1, B2, M5O3@1s, M5O3+@1s on the authors' frames or on the 10 test seeds.

usage: step6_test.py authors | sim       (choices frozen in step6_choice.json)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step6_common as k6  # noqa: E402

c, s2, g4, k5, A = k6.c, k6.s2, k6.g4, k6.k5, k6.A
CH = json.load(open(HERE / "step6_choice.json", encoding="utf-8"))
k6.CHOSEN["variant"] = CH["variant"]


def m5_cut(f, s0, r0, dec, held, solver, T=1.0):
    """M5O3_B30 search with `solver` inside every candidate, cut at T seconds (clock started at f.t0)."""
    tr = k5.start_tracking(f.t0)
    k5.STATE["deadline"] = T
    try:
        st, res, _, _ = s2.verified_search(f, s0, s2.evaluate(f, s0, dec, solver), 30, dec, solver)
    except k5.Deadline:
        pass
    k5.stop_tracking()
    snap = k5.at_time(tr["snaps"], T) or (s0, g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n)))
    assert s2.not_worse(snap[1], tr["snaps"][0][2]) if tr["snaps"] else True
    return snap


def run_slot(L, idx, raw, queues, out_rows, extra):
    def fresh():
        t0 = time.perf_counter()
        f = k5.frame_of(L, idx, raw)
        f.t0 = t0
        return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

    def add(name, f, st, res, held):
        out_rows.append(dict(extra, method=name, time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, st, res, held), terms=g4.diagnose(f, st, res)["terms"]))

    f, s0, dec, held = fresh()
    r0 = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n))
    add("O0", f, s0, r0, held)
    for name, var in (("O3", "O3"), ("O3+", CH["variant"])):
        f, s0, dec, held = fresh()
        add(name, f, s0, k6.o3plus(f, s0, dec, var, np.random.default_rng([L, idx, 7])), held)
    f, s0, dec, held = fresh()
    if queues.get("q") is None:
        queues["q"] = k6.initial_queues(f)
    res, qb, qu = k6.dpp_slot(f, s0, dec, CH["V"], *queues["q"])
    queues["q"] = (qb, qu)
    add("B1", f, s0, res, held)
    f, s0, dec, held = fresh()
    r0f = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n))
    add("B2", f, s0, k6.greedy_eft(f, s0, dec, r0f), held)
    for name, solver in (("M5O3@1s", "o3"), ("M5O3+@1s", "o3plus")):
        f, s0, dec, held = fresh()
        r0x = s2.evaluate(f, s0, dec)
        st, res = m5_cut(f, s0, r0x, dec, held, solver)
        out_rows.append(dict(extra, method=name, time_s=min(time.perf_counter() - f.t0, 1.0), **k5.row_metrics(f, st, res, held),
                             terms=g4.diagnose(f, st, res)["terms"]))


def main(which):
    s2._block_network()
    out = open(HERE / f"step6_test_{which}.jsonl", "w", encoding="utf-8")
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
