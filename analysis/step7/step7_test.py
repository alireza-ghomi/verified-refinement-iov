"""Step 7 test runs: O0, O3-from-O0, R-off and SA on the 100 published frames or the 10 simulator test seeds.

usage: step7_test.py authors | sim        (the SA schedule is frozen in step7_choice.json)

Single process, so the measured decision times are real. Five repeats of each stochastic method per slot.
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

import step7_common as k7  # noqa: E402

c, s2, g4, k5 = k7.c, k7.s2, k7.g4, k7.k5
CH = json.load(open(HERE / "step7_choice.json", encoding="utf-8"))
REPEATS = 5


def run_slot(L, idx, raw, rows, extra, key):
    def fresh():
        t0 = time.perf_counter()
        f = k5.frame_of(L, idx, raw)
        f.t0 = t0
        return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

    def add(name, f, st, res, held, rep=None):
        rows.append(dict(extra, method=name, repeat=rep, time_s=time.perf_counter() - f.t0, **k7.metrics(f, st, res, held)))

    f, st, dec, held = fresh()
    start = k7.start_o0(f, st, dec)
    add("O0", f, st, start, held)
    f, st, dec, held = fresh()
    add("O3-from-O0", f, st, k7.o3_from_o0(f, st, k7.start_o0(f, st, dec)), held)
    for rep in range(REPEATS):
        for name, fn in (("R-off", k7.random_search),
                         ("SA", lambda ff, ss, s0, rng: k7.anneal(ff, ss, s0, rng, CH["sa_t0"], CH["sa_ratio"]))):
            f, st, dec, held = fresh()
            rng = np.random.default_rng([*key, 700 + rep])
            add(name, f, st, fn(f, st, k7.start_o0(f, st, dec), rng), held, rep)


def main(which):
    s2._block_network()
    out = open(HERE / f"step7_test_{which}.jsonl", "w", encoding="utf-8")
    t0 = time.perf_counter()
    if which == "authors":
        for L in s2.LOADS:
            before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
            for idx in range(s2.N_FRAMES):
                rows = []
                run_slot(L, idx, before[idx], rows, dict(load=L, frame=idx), (L, idx))
                for r in rows:
                    out.write(json.dumps(r, default=s2.default) + "\n")
                out.flush()
            print(L, f"{time.perf_counter() - t0:.0f}s", flush=True)
    else:
        import step6_train as T
        for seed, L, slot, raw in T.slots(range(10)):
            rows = []
            run_slot(L, 1000 * seed + slot, raw, rows, dict(seed=seed, load=L, slot=slot), (seed, L, slot))
            for r in rows:
                out.write(json.dumps(r, default=s2.default) + "\n")
            out.flush()
            if slot == 19:
                print(seed, L, f"{time.perf_counter() - t0:.0f}s", flush=True)
    print("done", f"{time.perf_counter() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1])
