"""Step 5 Part A: budgets, single-process times and anytime curves on the authors' 100 frames. Run alone.

Also step 5 Part E (--sim): the same machinery on our simulator, 10 seeds x 5 loads x 20 slots.
usage: step5_a.py            (Part A)
       step5_a.py --sim BOFF (Part E with O3 budget BOFF = B* of H-5A1)
"""
import argparse
import json
import pickle
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step5_common as k5  # noqa: E402

c, s2, g4, A = k5.c, k5.s2, k5.g4, k5.A
TS = (0.1, 0.25, 0.5, 1.0, 2.0)


def anytime(f, s0, dec, held, run, Ts=TS):
    """Run `run` with tracking from a clock started before any work (LP model build included by the caller)."""
    t0 = f.t0
    tr = k5.start_tracking(t0)
    try:
        st, res = run()
    except k5.Deadline:
        st = res = None
    total = time.perf_counter() - t0
    k5.stop_tracking()
    cut = {}
    for T in Ts:
        snap = k5.at_time(tr["snaps"], T)
        if snap is None:      # nothing scored yet: M0 with its LP offloading
            snap = (s0, g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n)))
        assert s2.not_worse(snap[1], tr["snaps"][0][2]) if tr["snaps"] else True
        cut[str(T)] = k5.row_metrics(f, snap[0], snap[1], held)
    return st, res, total, cut


def part_a():
    s2._block_network()
    out = open(HERE / "step5_a_rows.jsonl", "w", encoding="utf-8")
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES):
            raw = before[idx]
            rows = []

            def fresh():
                t0 = time.perf_counter()
                f = k5.frame_of(L, idx, raw)
                f.t0 = t0
                s0 = s2.state_from_raw(raw)
                return f, s0, c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

            f, s0, dec, held = fresh()
            r0 = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n))
            t = time.perf_counter() - f.t0
            rows.append(dict(method="O0", time_s=t, **k5.row_metrics(f, s0, r0, held), diag=g4.diagnose(f, s0, r0)))
            for boff in (25, 50, 100, 200):
                f, s0, dec, held = fresh()
                if boff == 200:
                    st, res, t, cut = anytime(f, s0, dec, held, lambda: (s0, k5.o_chain(f, s0, dec, 200)))
                    rows.append(dict(method="O3_B200", time_s=t, anytime=cut, **k5.row_metrics(f, s0, res, held), diag=g4.diagnose(f, s0, res),
                                     frac_mean=[float(x[f.loaded].mean()) if x.ndim == 1 else float(x[f.loaded].sum(1).mean()) for x in res["frac"][:3]]))
                else:
                    res = k5.o_chain(f, s0, dec, boff)
                    rows.append(dict(method=f"O3_B{boff}", time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, s0, res, held)))
            for B in (5, 10, 30):
                for boff in (50, 200):
                    f, s0, dec, held = fresh()
                    r0f = s2.evaluate(f, s0, dec)
                    st, res = k5.m5o3e(f, s0, r0f, dec, B, boff)
                    rows.append(dict(method=f"M5O3e_B{B}_off{boff}", time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, st, res, held)))
            f, s0, dec, held = fresh()
            r0f = s2.evaluate(f, s0, dec)
            st, res, t, cut = anytime(f, s0, dec, held, lambda: A.run_m5o3(f, s0, r0f, dec, 30, "o3")[:2])
            rows.append(dict(method="M5O3_B30", time_s=t, anytime=cut, **k5.row_metrics(f, st, res, held), diag=g4.diagnose(f, st, res)))
            for r in rows:
                out.write(json.dumps(dict(load=L, frame=idx, **r), default=s2.default) + "\n")
            out.flush()
        print(L, flush=True)
    env = dict(cpu=platform.processor(), python=platform.python_version(), numpy=np.__version__, scipy=__import__("scipy").__version__,
               highs=__import__("highspy").Highs().version(), lp_fallbacks=k5.FALLBACKS[0])
    json.dump(env, open(HERE / "step5_env.json", "w"), indent=1)


def part_e(boff):
    """Replication: O0, O3_B*, M5O3_B30 cut at 1.0 s, O3 with eps = 0. Single process, so the 1-s cut is real."""
    s2._block_network()
    sys.path.insert(0, str(HERE.parent / "step4" / "uavmec"))
    sys.path.insert(0, str(HERE.parent / "step4"))
    import step4_b as Bm   # its LP patches match step5_common's (warm LP with cold fallback)
    out = open(HERE / "step5_e_rows.jsonl", "w", encoding="utf-8")
    for seed in range(10):
        for L in s2.LOADS:
            eps = pickle.load(open(HERE.parent / "step4" / "uavmec" / "data" / f"al_ep_s{seed}_L{L}.pkl", "rb"))
            for slot, (raw0, stt) in enumerate(eps):
                raw = Bm.allocate(raw0, stt)
                idx = 1000 * seed + slot
                rows = []

                def fresh():
                    t0 = time.perf_counter()
                    f = k5.frame_of(L, idx, raw)
                    f.t0 = t0
                    return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

                f, s0, dec, held = fresh()
                r0 = g4.o0(f, s0, *c.compute_rates(f, s0, dec), np.zeros(f.n))
                rows.append(dict(method="O0", time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, s0, r0, held)))
                f, s0, dec, held = fresh()
                res = k5.o_chain(f, s0, dec, boff)
                rows.append(dict(method=f"O3_B{boff}", time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, s0, res, held)))
                f, s0, dec, held = fresh()
                k5.STATE["deadline"] = 1.0
                r0f = s2.evaluate(f, s0, dec)
                _, _, t, cut = anytime(f, s0, dec, held, lambda: A.run_m5o3(f, s0, r0f, dec, 30, "o3")[:2], Ts=(1.0,))
                rows.append(dict(method="M5O3_B30@1s", time_s=min(t, 1.0), **cut["1.0"]))
                f, s0, dec, held = fresh()
                e0 = r0["energy"]
                k5.STATE["cap"] = e0
                res = k5.o_chain(f, s0, dec, 200)
                k5.STATE["cap"] = None
                rows.append(dict(method="O3_eps0", time_s=time.perf_counter() - f.t0, **k5.row_metrics(f, s0, res, held)))
                for r in rows:
                    out.write(json.dumps(dict(seed=seed, load=L, slot=slot, **r), default=s2.default) + "\n")
            out.flush()
            print(seed, L, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", type=int, default=None)
    a = ap.parse_args()
    part_e(a.sim) if a.sim else part_a()
