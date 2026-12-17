"""Step 6b B3': harder exact instances (tasks {1, 2} Mbit, links cut to m RB units, m chosen on training instances).
Exact method of step 6 (step6_b3.exact). Parallel (no times are measured)."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step6"))

import numpy as np  # noqa: E402

import step6b_common as b6  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
CH = json.load(open(HERE / "step6b_choice.json", encoding="utf-8"))


def work(task):
    import step6_b3 as B
    N, seed = task
    s2._block_network()
    raw = b6.hard_instance(N, seed, seed, CH["m"][str(N)])
    out = dict(N=N, seed=seed, m=CH["m"][str(N)])

    def fresh():
        f = k5.frame_of(40, 9000 + seed, raw)
        st = s2.state_from_raw(raw)
        dec = c.ErgChannel(f, +1)
        ri, ru = c.compute_rates(f, st, dec)
        return f, st, dec, ri, ru

    f, st, dec, ri, ru = fresh()
    zero = np.zeros(f.n)
    r0 = g4.o0(f, st, ri, ru, zero)
    out["O0"] = (r0["failed"], r0["J"])
    out["O1"] = tuple(g4.o1(f, st, ri, ru, zero)[k] for k in ("failed", "J"))
    out["O2"] = tuple(g4.o2(f, st, ri, ru, zero)[k] for k in ("failed", "J"))
    f, st, dec, ri, ru = fresh()
    r = k6.o3plus(f, st, dec, "O3")
    out["O3"] = (r["failed"], r["J"])
    f, st, dec, ri, ru = fresh()
    r, _, _, _ = b6.dpp_terms(f, st, dec, CH["V_eff"], *k6.initial_queues(f))
    out["B1'"] = (r["failed"], r["J"])
    f, st, dec, ri, ru = fresh()
    r = b6.greedy_exact(f, st, dec, g4.o0(f, st, ri, ru, zero), 0.1)
    out["B2'"] = (r["failed"], r["J"])
    g, status, fun = B.exact(f, st, ri, ru)
    out["milp_status"], out["milp_objective"] = int(status), fun
    if g is not None:
        r = g4.score(f, st, ri, ru, zero, *g, zero)
        out["exact"] = (r["failed"], r["J"])
    return out


def main():
    tasks = [(N, s) for N in (6, 8) for s in range(300, 350)]
    with ProcessPoolExecutor(max_workers=7) as pool, open(HERE / "step6b_b3_rows.jsonl", "w", encoding="utf-8") as fh:
        for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), 1):
            fh.write(json.dumps(fut.result(), default=s2.default) + "\n")
            fh.flush()
            if n % 10 == 0:
                print(n, flush=True)


if __name__ == "__main__":
    main()
