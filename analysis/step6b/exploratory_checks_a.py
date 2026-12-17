"""Further checks on the 100 published frames, from stored data only (no LLM or network call).

  1. LLM allocations completed with the O chain. The RB and power allocation after the reference LLM layer is taken
     (a) from the reference work's saved outputs (simulation_data_optimized_<load>.json, "M1") and (b) from our re-run
     of that layer (L0, run 1; rebuilt from the stored responses in step5b_l0_calls.jsonl with the reference functions
     identify_issues, parse_llm_response and apply_actions). Each is completed with the reference LP (as stored) and
     with the O chain (best of O0, O1, O2, then O3, as O3 in step6b_test.py). L1 (run 1) is replayed from the stored
     responses in step5b_llm_calls.jsonl; its allocation before the final O chain is also completed with the
     reference LP only. Every rebuilt arm is checked against its stored row.
  2. Contribution of phase 2: L1 - O3, C1 - O3 and M3 - O3 (step5b rows, O3 = the O chain from O0).
  3. Frame-level comparison with O0: share of frames with lower, equal and higher K20000 success.
  4. Rates behind O0: success of O0 under E_auth, E_erg and K20000, and of the reference LP decided on the stored
     fading of the same frame.
  5. B2' (0.1 and 0.2 grid) minus O0 under E_erg and K20000.
  6. Decisions with rate errors: every link rate seen by the decision is multiplied by a factor drawn uniformly from
     [1 - a, 1 + a] (a = 0, 0.1, 0.2; one draw per link and frame, seed [100 a, load, frame], shared by all methods);
     the decision is scored with K20000 on the unperturbed rates. O0 is also reported unperturbed.

Success is over loaded vehicles, in percent; differences in percentage points. Paired intervals: circular block
bootstrap (blocks of 5 frames within each load, 10000 resamples, as step6b_stats.boot), seed given in each entry.
Needs the reference code in paper_code/ (get_authors_code.md). Run from any folder; paths are relative to analysis/.
Writes exploratory_checks_a.json next to this file. Run time about 15 minutes, most of it in part 6.
"""
import copy
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(A / "step6"))
sys.path.insert(0, str(A / "step5b"))

import numpy as np  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402
import step5b_run as R5  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
from LLM_Optimization_Loop import apply_actions, identify_issues  # noqa: E402  (reference code, unchanged)
from llm_optimizer_prompt import parse_llm_response  # noqa: E402  (reference code, unchanged)

SEED = iter(range(100, 1000))


def jl(p):
    return [json.loads(x) for x in open(p, encoding="utf-8")]


def boot(keys, d, seed):
    rng = np.random.default_rng(seed)
    tot, cnt = np.zeros(10000), 0
    for L in sorted({k[0] for k in keys}):
        arr = np.array([x for k, x in sorted(zip(keys, d)) if k[0] == L])
        nb = int(np.ceil(len(arr) / 5))
        st = rng.integers(0, len(arr), size=(10000, nb))
        for off in range(5):
            tot += arr[(st + off) % len(arr)].sum(1)
        cnt += nb * 5
    return tot / cnt


def paired(a, b):
    seed = next(SEED)
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys]) * 100
    bm = boot(keys, d, seed)
    p = 1.0 if np.allclose(d, 0) else float(wilcoxon(d, zero_method="wilcox", alternative="two-sided").pvalue)
    return dict(n=len(keys), mean=float(d.mean()), ci95=[float(x) for x in np.percentile(bm, [2.5, 97.5])], p_two_sided=p, seed=seed)


def per_frame(rows, method, ev="K20000", metric="success_loaded"):
    out = {}
    for r in rows:
        if r["method"] == method:
            out.setdefault((r["load"], r["frame"]), []).append(r[ev][metric])
    return {k: float(np.mean(v)) for k, v in out.items()}


def mean(s):
    return 100 * float(np.mean(list(s.values())))


def sign_share(a, b):
    d = np.array([a[k] - b[k] for k in sorted(set(a) & set(b))])
    return dict(frames=len(d), lower=float((d < -1e-12).mean() * 100), equal=float((np.abs(d) <= 1e-12).mean() * 100),
                higher=float((d > 1e-12).mean() * 100))


def last_ok_text(path):
    texts = {}
    for r in jl(path):
        if r.get("ok"):
            texts[r["tag"]] = r["text"]
    return texts


def o0_of(f, st, ch):
    ri, ru = c.compute_rates(f, st, ch)
    return g4.o0(f, st, ri, ru, np.zeros(f.n))


def rebuild(stored, keys):
    """Max |rebuilt - stored| of K20000 and E_erg success over the frames."""
    return {ev: float(max(abs(keys[k][ev] - stored[k][ev]) for k in keys)) for ev in ("K20000", "E_erg")}


def part_llm_with_o_chain():
    l0_text = last_ok_text(A / "step5b" / "step5b_l0_calls.jsonl")
    l1_text = last_ok_text(A / "step5b" / "step5b_llm_calls.jsonl")
    s5b = jl(A / "step5b" / "step5b_rows.jsonl")
    l0_rows = {(r["load"], r["frame"]): r for r in jl(A / "step5b" / "step5b_l0_rows.jsonl")}
    l1_rows = {(r["load"], r["frame"]): r for r in s5b if r["method"] == "L1"}
    arms = {m: {} for m in ("O0", "O3", "M1+LP", "M1+O3", "L0+LP", "L0+O3", "L1", "L1 LP only", "O0 decided on stored fading")}
    extra = dict(O0_E_auth={}, O0_E_erg={}, O0_fresh_E_auth={})
    check = {"L0": {}, "L1": {}}
    captured = {}
    o_chain = k5.o_chain

    def o_chain_capture(f, st, ch, budget=200, **kw):
        captured["st"] = st
        return o_chain(f, st, ch, budget, **kw)

    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        after = json.load(open(s2.COPY / f"simulation_data_optimized_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES):
            key = (L, idx)

            def frame(raw):
                f = k5.frame_of(L, idx, raw)
                return f, c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

            def put(name, f, st, res, held):
                m = k5.row_metrics(f, st, res, held)
                arms[name][key] = m["K20000"]["success_loaded"]
                return m

            f, dec, held = frame(before[idx])
            s0 = s2.state_from_raw(before[idx])
            m = put("O0", f, s0, o0_of(f, s0, dec), held)
            extra["O0_E_auth"][key], extra["O0_E_erg"][key] = m["E_auth"]["success_loaded"], m["E_erg"]["success_loaded"]
            put("O3", f, s0, k6.o3plus(f, s0, dec, "O3"), held)
            fresh = o0_of(f, s0, f.true)
            arms["O0 decided on stored fading"][key] = g4.metrics(g4.frozen(f, s0, fresh, held))["success_loaded"]
            extra["O0_fresh_E_auth"][key] = g4.metrics(g4.frozen(f, s0, fresh, f.true))["success_loaded"]

            # (a) the reference work's saved LLM outputs
            s1 = s2.state_from_raw(after[idx])
            put("M1+LP", f, s1, o0_of(f, s1, dec), held)
            put("M1+O3", f, s1, k6.o3plus(f, s1, dec, "O3"), held)

            # (b) our re-run of the reference LLM layer (run 1), rebuilt from the stored responses
            fr = copy.deepcopy(before[idx])
            alloc = fr["detailed_allocation"]
            p_i = np.array(fr["power_matrix"]["V2I_power_dBm"], dtype=float)
            p_u = np.array(fr["power_matrix"]["V2U_power_dBm"], dtype=float)
            failed, rich = identify_issues(np.array(fr["task_loads"]), fr["per_vehicle_delay"], alloc, v2i_rates=np.array(fr["V2I_rates"]),
                                           v2u_rates=np.array(fr["V2U_rates"]), P_V2I=p_i, P_V2U=p_u,
                                           v2u_connection=np.array(fr["v2u_connection_matrix"]))
            text = l0_text.get(f"L0 L{L}f{idx}") if failed and rich else None
            if text is not None:
                alloc, p_i, p_u = apply_actions(alloc, parse_llm_response(text), p_i, p_u)
            raw = dict(fr, detailed_allocation=alloc, power_matrix=dict(V2I_power_dBm=p_i.tolist(), V2U_power_dBm=p_u.tolist()))
            f, dec, held = frame(raw)
            st = s2.state_from_raw(raw)
            m = put("L0+LP", f, st, s2.evaluate(f, st, dec), held)
            check["L0"][key] = dict(K20000=m["K20000"]["success_loaded"], E_erg=m["E_erg"]["success_loaded"])
            put("L0+O3", f, st, k6.o3plus(f, st, dec, "O3"), held)

            # L1 (run 1) replayed from the stored responses
            f, dec, held = frame(before[idx])
            r0 = s2.evaluate(f, s0, dec)

            def propose(st_, res_, rnd):
                t = l1_text.get(f"L{L}f{idx}r{rnd}")
                if t is None:
                    return [], dict(calls=1, errors=1)
                mv, n, bad = R5.parse(t, f, st_)
                return mv, dict(proposed=n, invalid=bad, calls=1, errors=0)

            k5.o_chain = o_chain_capture
            try:
                st1, res1, _ = R5.search(f, s0, r0, dec, propose)
            finally:
                k5.o_chain = o_chain
            m = put("L1", f, st1, res1, held)
            check["L1"][key] = dict(K20000=m["K20000"]["success_loaded"], E_erg=m["E_erg"]["success_loaded"])
            put("L1 LP only", f, captured["st"], o0_of(f, captured["st"], dec), held)
        print("part 1, load", L, flush=True)

    stored_l0 = {k: dict(K20000=r["K20000"]["success_loaded"], E_erg=r["E_erg"]["success_loaded"]) for k, r in l0_rows.items()}
    stored_l1 = {k: dict(K20000=r["K20000"]["success_loaded"], E_erg=r["E_erg"]["success_loaded"]) for k, r in l1_rows.items()}
    out = dict(rebuild_check_max_abs_diff=dict(L0_vs_step5b_l0_rows=rebuild(stored_l0, check["L0"]),
                                               L1_vs_step5b_rows=rebuild(stored_l1, check["L1"])),
               success_K20000={k: mean(v) for k, v in arms.items()})
    cmp = [("M1+LP", "O0"), ("M1+O3", "O0"), ("M1+O3", "O3"), ("M1+O3", "L1"),
           ("L0+LP", "O0"), ("L0+O3", "O0"), ("L0+O3", "O3"), ("L0+O3", "L1"),
           ("L1", "O0"), ("L1", "O3"), ("L1 LP only", "O0"), ("L1 LP only", "L1"), ("O0 decided on stored fading", "O0")]
    out["paired_K20000"] = {f"{a} - {b}": paired(arms[a], arms[b]) for a, b in cmp}
    o0_rates = dict(O0_E_auth=mean(extra["O0_E_auth"]), O0_E_erg=mean(extra["O0_E_erg"]), O0_K20000=mean(arms["O0"]),
                    O0_decided_on_stored_fading_E_auth=mean(extra["O0_fresh_E_auth"]),
                    O0_decided_on_stored_fading_K20000=mean(arms["O0 decided on stored fading"]))
    return out, o0_rates


def part_stored_rows():
    s5b = jl(A / "step5b" / "step5b_rows.jsonl")
    s6b = jl(A / "step6b" / "step6b_test_authors.jsonl")
    phase2 = {f"{m} - O3": paired(per_frame(s5b, m), per_frame(s5b, "O3")) for m in ("L1", "C1", "M3")}
    o0_6b, o0_5b = per_frame(s6b, "O0"), per_frame(s5b, "O0")
    frames = {m: sign_share(per_frame(s6b, m), o0_6b) for m in ("O3", "M5O3@1s", "B2'-0.2", "B2'")}
    frames["L1 (run 1)"] = sign_share(per_frame(s5b, "L1"), o0_5b)
    frames["note"] = "C1 is averaged over its five seeds per frame and not listed; O0 of step5b equals O0 of step6b"
    o0_same = float(max(abs(o0_6b[k] - o0_5b[k]) for k in o0_6b))
    b2 = {}
    for m in ("B2'", "B2'-0.2"):
        for ev in ("E_erg", "K20000", "E_auth"):
            b2[f"{m} - O0 ({ev})"] = paired(per_frame(s6b, m, ev), per_frame(s6b, "O0", ev))
    return phase2, frames, o0_same, b2


def part_rate_errors():
    _erg = c.erg_rates

    def erg_rates(f, st, channel):
        ri, ru = _erg(f, st, channel)
        fac = getattr(channel, "factors", None)
        return (ri, ru) if fac is None else (ri * fac[0], ru * fac[1])

    c.erg_rates = erg_rates
    res = {}
    try:
        for a in (0.0, 0.1, 0.2):
            rows = {m: {} for m in ("O0 unperturbed", "O0", "O3", "B2'-0.2", "M5O3@1s")}
            for L in s2.LOADS:
                before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
                for idx in range(s2.N_FRAMES):
                    raw = before[idx]

                    def fresh():
                        t0 = time.perf_counter()
                        f = k5.frame_of(L, idx, raw)
                        f.t0 = t0
                        dec = c.ErgChannel(f, +1)
                        rng = np.random.default_rng([int(round(100 * a)), L, idx])
                        dec.factors = (rng.uniform(1 - a, 1 + a, f.n), rng.uniform(1 - a, 1 + a, (f.n, s2.N_UAV)))
                        return f, s2.state_from_raw(raw), dec, c.ErgChannel(f, +1, g4.BIG_DRAWS)

                    def put(name, f, st, r, held):
                        rows[name][(L, idx)] = k5.row_metrics(f, st, r, held)["K20000"]["success_loaded"]

                    f, s0, dec, held = fresh()
                    put("O0 unperturbed", f, s0, o0_of(f, s0, c.ErgChannel(f, +1)), held)
                    o0 = o0_of(f, s0, dec)
                    put("O0", f, s0, o0, held)
                    f, s0, dec, held = fresh()
                    put("O3", f, s0, k6.o3plus(f, s0, dec, "O3"), held)
                    f, s0, dec, held = fresh()
                    put("B2'-0.2", f, s0, b6.greedy_exact(f, s0, dec, o0_of(f, s0, dec), 0.2), held)
                    f, s0, dec, held = fresh()
                    st, r = T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
                    put("M5O3@1s", f, st, r, held)
                print("part 6, a =", a, "load", L, flush=True)
            base = rows["O0 unperturbed"]
            res[f"a={a}"] = dict(success_K20000={m: mean(v) for m, v in rows.items()},
                                 minus_O0_unperturbed={m: paired(v, base) for m, v in rows.items() if m != "O0 unperturbed"})
    finally:
        c.erg_rates = _erg
    return res


def main():
    s2._block_network()
    t0 = time.perf_counter()
    out = dict(run=time.strftime("%Y-%m-%d %H:%M"), unit="success over loaded vehicles in percent, differences in percentage points")
    out["llm_allocations_with_o_chain"], out["O0_rates"] = part_llm_with_o_chain()
    out["phase2_contribution"], out["frames_vs_O0"], o0_same, out["B2p_selection"] = part_stored_rows()
    out["frames_vs_O0"]["max_abs_diff_O0_step5b_vs_step6b"] = o0_same
    out["rate_errors"] = part_rate_errors()
    out["run_time_s"] = time.perf_counter() - t0
    json.dump(out, open(HERE / "exploratory_checks_a.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(out["llm_allocations_with_o_chain"]["rebuild_check_max_abs_diff"]))
    print("run time %.0f s" % out["run_time_s"])


if __name__ == "__main__":
    main()
