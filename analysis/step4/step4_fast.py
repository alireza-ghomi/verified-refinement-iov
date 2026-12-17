"""Step 4 real-time version of Part A's best method (M5O3_B30, LS + E_erg), as in step 3 Part C.

warm      : step 3's live HiGHS model at every LP call site; FIFO already vectorized (step3_fast.fast_measure)
warm_early: also stop the RB/power search when a round accepts nothing
usage: step4_fast.py warm|warm_early   (run alone; the times are the measurement)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step4_common as g4  # noqa: E402
import step4_a as A  # noqa: E402

c, s2 = g4.c, g4.s2


def _fast_lp(f, st, ri, ru, rs, qi, qu):
    return f.fast_lp.solve(st, ri, ru, rs, qi, qu)


s2.solve_lp = lambda f, st, ri, ru, qi, qu: _fast_lp(f, st, ri, ru, np.zeros(f.n), qi, qu)[:3]
c.solve_ext = _fast_lp
g4.lp_fractions = lambda f, st, ri, ru, rs, qi, qu: _fast_lp(f, st, ri, ru, rs, qi, qu)


def early_m5o3(f, s0, r0, dec, budget):
    cur = s0
    cur_res = s2.evaluate(f, s0, dec, "o3")
    used = 0
    while used < budget:
        cands = s2.m3_proposals(f, cur, cur_res, dec)
        if not cands:
            break
        best_st = best_res = None
        for mv in cands[:min(s2.BATCH, budget - used)]:
            used += 1
            new = s2.apply_move(cur, mv)
            if new is None:
                continue
            r = s2.evaluate(f, new, dec, "o3")
            if s2.better(r, cur_res) and (best_res is None or s2.better(r, best_res)):
                best_st, best_res = new, r
        if best_st is None:
            break
        cur, cur_res = best_st, best_res
    if s2.better(r0, cur_res):
        cur, cur_res = s0, r0
    assert s2.not_worse(cur_res, r0)
    return cur, cur_res


def main(tag):
    s2._block_network()
    out = []
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES):
            f = s2.Frame(L, idx, before[idx], None)
            t = time.perf_counter()
            f.fast_lp = g4.F.FastLP(f)
            s0 = s2.state_from_raw(before[idx])
            dec = c.ErgChannel(f, +1)
            r0 = s2.evaluate(f, s0, dec)
            if tag == "warm":
                st, res, _ = A.run_m5o3(f, s0, r0, dec, 30, "o3")
            else:
                st, res = early_m5o3(f, s0, r0, dec, 30)
            out.append(dict(load=L, frame=idx, time_s=time.perf_counter() - t, **g4.metrics(res)))
        print(L, np.median([x["time_s"] for x in out]), flush=True)
    ref = {(json.loads(x)["load"], json.loads(x)["frame"]): json.loads(x) for x in open(HERE / "step4_a_rows.jsonl", encoding="utf-8")
           if json.loads(x)["method"] == "M5O3_B30"}
    ts = np.array([x["time_s"] for x in out])
    summary = dict(frames=len(out), median_s=float(np.median(ts)), p95_s=float(np.percentile(ts, 95)), max_s=float(ts.max()),
                   share_le_1s=float((ts <= 1).mean()), success=float(np.mean([x["success_loaded"] for x in out]) * 100),
                   J=float(np.mean([x["J"] for x in out])), orig_success=float(np.mean([ref[(x["load"], x["frame"])]["E_erg"]["success_loaded"] for x in out]) * 100),
                   orig_J=float(np.mean([ref[(x["load"], x["frame"])]["E_erg"]["J"] for x in out])),
                   frames_failed_identical=int(sum(x["failed"] == ref[(x["load"], x["frame"])]["E_erg"]["failed"] for x in out)))
    path = HERE / "step4_fast.json"
    allres = json.load(open(path, encoding="utf-8")) if path.exists() else {}
    allres[tag] = summary
    json.dump(allres, open(path, "w", encoding="utf-8"), indent=1)
    print(tag, summary)


if __name__ == "__main__":
    main(sys.argv[1])
