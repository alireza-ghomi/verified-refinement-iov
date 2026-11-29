"""Step 4 Part B: replication on our simulator (authors_like mode), 10 test seeds x 5 loads x 20 slots.

usage: step4_b.py --best NAME [--workers N]   (NAME = Part A's best method, fixed before this run)
Frames come from uavmec/data/al_ep_s{seed}_L{load}.pkl; the DDPG allocation from models/ddpg_authors_like.npz.
"""
import argparse
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "uavmec"))

import numpy as np  # noqa: E402

import step4_common as g4  # noqa: E402
import step4_a as A  # noqa: E402
from uavmec import authors_like as AL  # noqa: E402
from uavmec.config import Config  # noqa: E402
from uavmec.ddpg import SharedDDPG, vehicle_features  # noqa: E402

c, s2, r3 = g4.c, g4.s2, g4.r3
SEEDS = list(range(10))


# Part B uses the warm-started LP of step 3 (same model and optimum as the authors' LP; see step4_plan.md).
# One live HiGHS model per frame, reached through every LP call site of steps 2-4.
_cold_ext = c.solve_ext
FALLBACKS = [0]


def _fast_lp(f, st, ri, ru, rs, qi, qu):
    """Warm LP; if HiGHS returns a non-optimal status, the cold extended LP solves the same model instead."""
    try:
        return f.fast_lp.solve(st, ri, ru, rs, qi, qu)
    except ValueError:
        FALLBACKS[0] += 1
        f.fast_lp = g4.F.FastLP(f)   # the live model may be left in a bad state; start a fresh one
        return _cold_ext(f, st, ri, ru, rs, qi, qu)


s2.solve_lp = lambda f, st, ri, ru, qi, qu: _fast_lp(f, st, ri, ru, np.zeros(f.n), qi, qu)[:3]
c.solve_ext = _fast_lp
g4.lp_fractions = lambda f, st, ri, ru, rs, qi, qu: _fast_lp(f, st, ri, ru, rs, qi, qu)
ROWS = HERE / "step4_b_rows.jsonl"
_agent = {}


def allocate(raw, st):
    if "a" not in _agent:
        ag = SharedDDPG(8, 4, seed=0)
        ag.load(str(HERE / "uavmec" / "models" / "ddpg_authors_like.npz"))
        _agent["a"] = ag
    cfg = Config(spectrum="authors_like")
    alloc, power = AL.action_to_alloc(_agent["a"].act(vehicle_features(st, cfg)), raw, cfg)
    return dict(raw, detailed_allocation=alloc, power_matrix=power)


def process(seed, load, slot, raw, st, best):
    raw = allocate(raw, st)
    idx = 1000 * seed + slot
    f = s2.Frame(load, idx, raw, None)
    f.fast_lp = g4.F.FastLP(f)
    s0 = s2.state_from_raw(raw)
    dec = c.ErgChannel(f, +1)
    held = c.ErgChannel(f, +1, g4.BIG_DRAWS)
    pos = np.array(raw["veh_positions"], dtype=float)
    direction, speed = np.array(raw["veh_dir"]), np.array(raw["veh_speed"])
    rows = []

    def add(name, decision, st_, res, t, ctx_e=None, active=(), sl=(), **extra):
        row = dict(seed=seed, load=load, slot=slot, method=name, decision=decision, time_s=t, n_loaded=int(f.loaded.sum()),
                   n_idle=int((f.d <= 0).sum()), **extra)
        row["internal"] = g4.metrics(res)
        if decision == "LS":
            row["K20000"] = g4.metrics(g4.frozen(f, st_, res, held, c.V2VContext(f, pos, held) if active else None, active, sl))
            row["E_auth"] = g4.metrics(g4.frozen(f, st_, res, f.true, c.V2VContext(f, pos, f.true) if active else None, active, sl))
        rows.append(row)

    t = time.perf_counter()
    r0 = s2.evaluate(f, s0, dec)
    add("M0", "LS", s0, r0, time.perf_counter() - t, diag=g4.diagnose(f, s0, r0))

    t = time.perf_counter()
    st, res, info, log = s2.verified_search(f, s0, r0, 30, dec, "lp")
    add("M3_B30", "LS", st, res, time.perf_counter() - t)
    assert s2.not_worse(res, r0)
    t = time.perf_counter()
    stc = s0
    for mv in log:
        new = s2.apply_move(stc, mv)
        stc = new if new is not None else stc
    add("C2_B30", "LS", stc, s2.evaluate(f, stc, dec), time.perf_counter() - t)
    t = time.perf_counter()
    st, res, _, _ = s2.verified_search(f, s0, r0, 30, dec, "lp", np.random.default_rng([load, idx, 30, 0]))
    add("C1_B30", "LS", st, res, time.perf_counter() - t)
    assert s2.not_worse(res, r0)

    t = time.perf_counter()
    st5, r5, solver5, _ = r3.run_m5(f, s0, s0, r0, dec, 30, False)
    add("M5_B30", "LS", st5, r5, time.perf_counter() - t)

    t = time.perf_counter()
    ri, ru = c.compute_rates(f, s0, dec)
    o3 = g4.o_stack(f, s0, ri, ru)
    add("O3", "LS", s0, o3, time.perf_counter() - t)

    t = time.perf_counter()
    st53, r53, _ = A.run_m5o3(f, s0, r0, dec, 30, "o3")
    add("M5O3_B30", "LS", st53, r53, time.perf_counter() - t)

    ctx = c.V2VContext(f, pos, dec)
    t = time.perf_counter()
    ld, _ = r3.least_damage(f, ctx, dec, s0, 2)
    st = c.remove_rbs(s0, ld)
    res = c.evaluate_v2v(f, st, dec, ctx, [], [], "lp")
    res["frac"] = (*res["g"], res["h"])
    add("M0+removal-only|k2", "LS", st, res, time.perf_counter() - t)
    t = time.perf_counter()
    ld = A.ld_rank(f, dec, s0, 2, "o3fast")
    st = c.remove_rbs(s0, ld)
    rr, uu = c.compute_rates(f, st, dec)
    add("O3+removal-only|k2", "LS", st, g4.o_stack(f, st, rr, uu), time.perf_counter() - t)

    pairs = c.match_helpers(f.d, pos, direction, speed, r0["delay"], 150)
    starts = dict(O3=(s0, o3), M5O3_B30=(st53, r53), M5_B30=(st5, r5))
    for vseed in range(5):
        removed = np.random.default_rng([load, idx, 2, vseed]).choice(s2.N_RB, size=2, replace=False).tolist()
        t = time.perf_counter()
        res, info = r3.run_v2v(f, ctx, dec, s0, r0, "lp", pairs, removed)
        used = info["v2v_used"] == 1
        st = c.remove_rbs(s0, removed) if used else s0
        res["frac"] = (*res["g"], res.get("h", np.zeros(f.n)))
        add("M0+V2V", "LS", st, res, time.perf_counter() - t, active=info.get("active_pairs", []) if used else (),
            sl=removed if used else (), vseed=vseed, n_pairs=len(pairs), v2v_used=int(used))
        st_b, res_b = starts[best]
        t = time.perf_counter()
        if best == "M5_B30":
            res, info = r3.run_v2v(f, ctx, dec, st_b, res_b, solver5, pairs, removed)
            used = info["v2v_used"] == 1
            active = info.get("active_pairs", []) if used else []
            st = c.remove_rbs(st_b, removed) if used else st_b
            res["frac"] = (*res["g"], res.get("h", np.zeros(f.n)))
        else:
            res, st, active, info = A.run_v2v_o3(f, ctx, dec, st_b, res_b, pairs, removed)
            used = bool(active)
        add(f"{best}+V2V", "LS", st, res, time.perf_counter() - t, active=active, sl=removed if used else (), vseed=vseed,
            n_pairs=len(pairs), v2v_used=int(used))

    r0f = s2.evaluate(f, s0, f.true)
    add("M0", "fresh", s0, r0f, 0.0)
    t = time.perf_counter()
    st, res, solver, _ = r3.run_m5(f, s0, s0, r0f, f.true, 30, True)
    add("M5_B30", "fresh", st, res, time.perf_counter() - t)
    return rows


_cache = {}


def work(task):
    seed, load, best = task
    s2._block_network()
    eps = pickle.load(open(HERE / "uavmec" / "data" / f"al_ep_s{seed}_L{load}.pkl", "rb"))
    t = time.perf_counter()
    rows = []
    for slot, (raw, st) in enumerate(eps):
        rows += process(seed, load, slot, raw, st, best)
    return seed, load, rows, time.perf_counter() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--best", required=True)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    done = set()
    if ROWS.exists():
        done = {(json.loads(x)["seed"], json.loads(x)["load"]) for x in open(ROWS, encoding="utf-8")}
    tasks = [(s, L, args.best) for s in SEEDS for L in s2.LOADS if (s, L) not in done]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool, open(ROWS, "a", encoding="utf-8") as out:
        for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), 1):
            seed, load, rows, dt = fut.result()
            for r in rows:
                out.write(json.dumps(r, default=s2.default) + "\n")
            out.flush()
            print(f"[{n}/{len(tasks)}] s{seed} L{load} {dt:.0f}s elapsed={time.perf_counter() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
