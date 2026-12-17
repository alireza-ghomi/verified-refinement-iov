"""Writes step3_summary.md. Tables come from step3_results.json, step3_holdout.json, step3_fast.json and step3_audit.json."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "step3_results.json", encoding="utf-8"))
HO = json.load(open(HERE / "step3_holdout.json", encoding="utf-8"))
FAST = json.load(open(HERE / "step3_fast.json", encoding="utf-8"))
AUD = json.load(open(HERE / "step3_audit.json", encoding="utf-8"))
M, T, H = R["means"], R["timing"], R["hypotheses"]
LOADS = ["30", "35", "40", "45", "50"]
CMP = {(c["a"], c["b"], str(c["scope"]), c["metric"]): c for c in R["comparisons"]}
A_METHODS = ["M0", "M1", "M2", "M3_B10", "M3_B30", "C1_B10", "C1_B30", "C2_B10", "C2_B30", "M5_B10", "M5_B30", "M6_B10", "M6_B30"]
V2V_MAIN = ["M0+V2V|R150|k2|random", "M0+V2V|R150|k4|least-damage", "M5_B30+V2V|R150|k2|random", "M5_B30+V2V|R150|k4|least-damage"]


def table(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in body])


def pv(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}" if p < 0.1 else f"{p:.2f}"


def t_of(name, decision):
    t = T.get(f"{name}@{decision}")
    return f"{t['median']:.3f}" if t else "—"


def top_table(decision):
    body = []
    names = A_METHODS + (["M4"] if decision == "fresh" else []) + V2V_MAIN
    internal = "E_erg" if decision == "LS" else "E_auth"
    for n in names:
        if "|" in n:
            k = f"{n}@{decision}/{internal}"
            a = M[k]["all"]
            body.append([n, "—" if internal != "E_auth" else f"{a['success_loaded'] * 100:.2f}", "—" if internal != "E_erg" else f"{a['success_loaded'] * 100:.2f}", "—",
                         f"{a['success_50'] * 100:.2f}", f"{a['total_delay']:.2f}", f"{a['J']:.2f}", f"{a['energy']:.1f}", t_of(n, decision)])
            continue
        e = {ev: M[f"{n}@{decision}/{ev}"]["all"] for ev in ("E_auth", "E_erg", "E_erg_phys")}
        a = e[internal]
        body.append([n, f"{e['E_auth']['success_loaded'] * 100:.2f}", f"{e['E_erg']['success_loaded'] * 100:.2f}", f"{e['E_erg_phys']['success_loaded'] * 100:.2f}",
                     f"{a['success_50'] * 100:.2f}", f"{a['total_delay']:.2f}", f"{a['J']:.2f}", f"{a['energy']:.1f}", t_of(n, decision)])
    return table(["Method", "Success % E_auth", "Success % E_erg", "Success % E_erg_phys", f"Success % ÷50 ({internal})", f"Delay ({internal})",
                  f"J ({internal})", f"Energy ({internal})", "Median time s"], body)


def hyp_rows():
    A, B = H["A"], H["B"]
    fa = {"confirmed": "confirmed", "rejected": "rejected", "inconclusive": "inconclusive"}
    rows = []
    for key, label in (("A1", "H-A1: M5_B30 > M0"), ("A2", "H-A2: M1 is not better than M0"), ("A3_B10", "H-A3: C1_B10 > C2_B10"), ("A3_B30", "H-A3: C1_B30 > C2_B30")):
        h = A[key]
        rows.append([label, f"{h['mean_a']:.2f}", f"{h['mean_b']:.2f}", f"{h['mean_diff_pp']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]),
                     f"{h['better']}/{h['same']}/{h['worse']}", fa[h["verdict"]]])
    for key, label in (("B1", "H-B1: M0+V2V > M0"), ("B2", "H-B2: M5_B30+V2V > M5_B30")):
        h = B[key]
        rows.append([label, f"{h['mean_a']:.2f}", f"{h['mean_b']:.2f}", f"{h['mean_diff_pp']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]),
                     f"{h['better']}/{h['same']}/{h['worse']}", fa[h["verdict"]]])
    b3 = B["B3"]
    rows.append(["H-B3: G_LS ≥ 0.7·G_fresh", f"{b3['G_LS']:+.2f}", f"{b3['G_fresh']:+.2f}", f"{b3['diff_mean']:+.2f}", f"one-sided lower bound {b3['one_sided_lo']:+.2f}", "—",
                 f"ratio {b3['ratio']:.2f}", fa[b3["verdict"]]])
    return table(["Hypothesis", "A", "B", "Difference (pp)", "95% CI", "Holm", "Better/equal/worse", "Verdict"], rows)


def holdout_table():
    body = []
    for n in ["M5_B30", "M0+V2V|R150|k2|random", "M5_B30+V2V|R150|k2|random", "M0+removal-only|k2", "M0+removal-only|k4", "M0+V2V|R150|k2|least-damage",
              "M0+V2V|R150|k4|least-damage", "M5_B30+removal-only|k4", "M5_B30+V2V|R150|k4|least-damage"]:
        e = HO[n]
        body.append([n] + [f"{e[t]['diff_vs_base']:+.2f} [{e[t]['ci_lo']:+.2f}, {e[t]['ci_hi']:+.2f}]" for t in ("sample", "K20000", "E_auth")])
    return table(["Method (reference: M0 or M5_B30)", "Same K=200 samples", "Independent K=20000 samples", "E_auth"], body)


def v2v_grid():
    body = []
    for decision, ev in (("LS", "E_erg"), ("fresh", "E_auth")):
        for base in ("M0+V2V", "M5_B30+V2V"):
            ref = M[f"{'M0' if base == 'M0+V2V' else 'M5_B30'}@{decision}/{ev}"]["all"]
            for Rr in (100, 150):
                for k in (2, 4):
                    for rule in ("random", "least-damage"):
                        n = f"{base}|R{Rr}|k{k}|{rule}"
                        a = M[f"{n}@{decision}/{ev}"]["all"]
                        c = CMP[(f"{n}@{decision}/{ev}", f"{base.replace('+V2V', '')}@{decision}/{ev}", "all", "success_loaded")]
                        body.append([decision, base, Rr, k, rule, f"{a['success_loaded'] * 100:.2f}", f"{(a['success_loaded'] - ref['success_loaded']) * 100:+.2f} [{c['ci_lo'] * 100:+.2f}, {c['ci_hi'] * 100:+.2f}]",
                                     f"{a['n_pairs']:.2f}", f"{a['n_active']:.2f}", f"{a['v2v_used'] * 100:.0f}", f"{a['energy'] - ref['energy']:+.1f}",
                                     f"{a['bn_local']:.2f}/{a['bn_v2i']:.2f}/{a['bn_v2u']:.2f}/{a['bn_v2v']:.2f}", t_of(n, decision)])
    return table(["Decision", "Start", "R", "k", "RB removal", "Success %", "Gain (95% CI)", "Possible pairs", "Active pairs", "% frames with V2V", "Energy change",
                  "Bottleneck of failures local/V2I/UAV/V2V", "Median time s"], body)


def per_load():
    body = []
    for n, ref in (("M5_B30@LS/E_erg", "M0@LS/E_erg"), ("M1@LS/E_erg", "M0@LS/E_erg"), ("M0+V2V|R150|k2|random@LS/E_erg", "M0@LS/E_erg"),
                   ("M5_B30+V2V|R150|k2|random@LS/E_erg", "M5_B30@LS/E_erg"), ("M5_B30@fresh/E_auth", "M0@fresh/E_auth")):
        row = [n]
        for s in LOADS + ["all"]:
            c = CMP[(n, ref, s, "success_loaded")]
            row.append(f"{c['mean_diff'] * 100:+.2f} H={pv(c['p_holm'])}")
        body.append(row)
    return table(["Method vs reference"] + LOADS + ["All"], body)


def fresh_vs_ls():
    body = []
    for n in ("M3_B30", "C1_B30", "M5_B30", "M4"):
        row = [n]
        for dec, ev in (("fresh", "E_auth"), ("fresh", "E_erg"), ("LS", "E_erg"), ("LS", "E_auth")):
            k = (f"{n}@{dec}/{ev}", f"M0@{dec}/{ev}", "all", "success_loaded")
            row.append(f"{CMP[k]['mean_diff'] * 100:+.2f} [{CMP[k]['ci_lo'] * 100:+.2f}, {CMP[k]['ci_hi'] * 100:+.2f}]" if k in CMP else "—")
        body.append(row)
    return table(["Method (gain over M0)", "Decision fresh, evaluation E_auth", "Decision fresh, evaluation E_erg", "Decision LS, evaluation E_erg", "Decision LS, evaluation E_auth"], body)


def fast_table():
    lab = dict(slow="Original (not optimized)", warm="Optimized: warm LP + vectorized FIFO + capacity cache", warm_early="Optimized + early stop")
    body = []
    for k in ("slow", "warm", "warm_early"):
        v = FAST[k]
        body.append([lab[k], v["frames"], f"{v['median_s']:.2f}", f"{v['p95_s']:.2f}", f"{v['max_s']:.2f}", f"{v['share_le_1s'] * 100:.0f}",
                     f"{v['success']:.2f}", f"{v['orig_success_same_frames']:.2f}", f"{v['J']:.2f}", f"{v['orig_J_same_frames']:.2f}",
                     f"{v['frames_failed_identical']}/{v['frames']}"])
    return table(["Version", "Frames", "Median s", "95th percentile s", "Max s", "% frames ≤ 1 s", "Success %", "Original success %", "J", "Original J", "Frames with the same failure count"], body)


def guarantee_table():
    g = R["guarantee"]["worse_than_M0_on_each_evaluator"]
    body = []
    for m in ("M3", "C1", "M5", "M6"):
        row = [m]
        for dec in ("fresh", "LS"):
            for ev in ("E_auth", "E_erg", "E_erg_phys"):
                x = g[f"{m}@{dec}/{ev}"]
                row.append(f"{x['worse']}/{x['total']}")
        body.append(row)
    return table(["Method", "fresh: E_auth (internal)", "fresh: E_erg", "fresh: E_erg_phys", "LS: E_auth", "LS: E_erg (internal)", "LS: E_erg_phys"], body)


aud = AUD
idle = aud["idle_by_load"]
idle_rows = table(["Load", "Unloaded vehicles per frame (mean, min to max)", "Same direction within 50 m", "Same direction within 100 m", "Same direction within 150 m", "No helper at R=150 with the contact check"],
                  [[L, f"{idle[L]['idle_mean']:.1f} ({idle[L]['idle_min']} to {idle[L]['idle_max']})", f"{idle[L]['same_direction_idle_within']['50']:.2f}",
                    f"{idle[L]['same_direction_idle_within']['100']:.2f}", f"{idle[L]['same_direction_idle_within']['150']:.2f}",
                    f"{idle[L]['loaded_with_no_helper_share']['150'] * 100:.0f}%"] for L in LOADS])
mc = aud["erg_monte_carlo"]
k2 = M["M5_B30@LS/E_erg_K20000"]["all"]
g = R["guarantee"]
f_w, f_e = FAST["warm"], FAST["warm_early"]

text = f"""# Step 3 summary: real channel information and help from unloaded vehicles (V2V)

Everything is on the same 100 frames stored by the authors. No LLM or API was called. The authors' code did not change: at the end 972 files were checked, with 0 changed, 0 removed and 0 added. The registered plan is in `step3_plan.md`.

## Main table: method × evaluator (LS decision, i.e. large-scale channel only)

Success means the share of loaded vehicles with delay ≤ 1 s. The delay, J and energy columns are with the internal evaluator (E_erg). Time is the median decision time in a single process over 25 frames. For the V2V rows only the internal evaluator was run.

{top_table('LS')}

## The same table with the fresh decision (fading of the same frame, as in step 2)

{top_table('fresh')}

## Hypothesis verdicts (LS decision, E_erg evaluation, 100 frames)

{hyp_rows()}

- **H-A1 was confirmed**, but the figure 2.05 is somewhat optimistic. The verifier and the final evaluator use the same 200 fading samples. With independent samples (K=20000) the gain becomes {HO['M5_B30']['K20000']['diff_vs_base']:+.2f} and with E_auth {HO['M5_B30']['E_auth']['diff_vs_base']:+.2f} pp. Both are still above the 0.5 boundary.
- **H-A2 was confirmed:** the authors' LLM layer (M1) is not only not better, it is 0.88 pp worse.
- **H-A3 was confirmed,** but C2 is the M3 proposals without verification, not C1 without verification. Again, as in step 2, the verified random proposer (C1_B30) is better than M3_B30 (gain 1.56 versus 0.98 pp).
- **H-B1 and H-B2 were confirmed and also hold with independent samples** ({HO['M0+V2V|R150|k2|random']['K20000']['diff_vs_base']:+.2f} and {HO['M5_B30+V2V|R150|k2|random']['K20000']['diff_vs_base']:+.2f}). The gain on M5 is about {H['additivity']['ratio'] * 100:.0f}% of the gain on M0, so the two gains do not fully add up. Because V2V is verified, getting worse is impossible and the small p is partly obtained by construction; the size of the effect matters more.
- **H-B3 was confirmed** (ratio {H['B']['B3']['ratio']:.2f}). This was expected: the V2V help does not rely on fast fading.

## Key points

1. **The step-2 gain came mostly from fast fading and does not survive in the realistic case.** M5_B30, which decides with the fading of the same frame, has a 2.63 pp gain under E_auth, but only 0.55 under E_erg (Holm 0.085). M4 under E_erg is exactly M0. See the table below.
2. **With large-scale information there is still a real gain, but smaller:** M5_B30 with the LS decision has a gain of about 1.5 pp on independent samples. This gain comes mostly from the verified search over power and RB count.
3. **V2V has a small but stable gain:** about 1.4 pp on M0 and 0.7 on M5_B30, with the random-RB-removal variant. Energy also decreases, because with the authors' formula computing on the helper's CPU (0.5 GHz) is cheaper than on the BS and UAV. At load 30 the V2V gain is not significant, even though there are more unloaded vehicles, because there are fewer failures to fix. At load 50, 76% of the loaded vehicles have no helper.
4. **Warning about "least-damage":** RB removal with this rule raises the success of M0 by {HO['M0+removal-only|k4']['K20000']['diff_vs_base']:+.2f} pp **even without any helper** (k=4, independent samples). That is, throwing spectrum away "helps", which is physically meaningless. The cause is that the authors' LP does not see the FIFO queue and the 214-case removal search pushes the LP towards a better answer for the evaluator. So most of the gain in the least-damage cells is not due to V2V. The real share of V2V in those cells (k=4, independent samples) is about {HO['M0+V2V|R150|k4|least-damage']['K20000']['diff_vs_base'] - HO['M0+removal-only|k4']['K20000']['diff_vs_base']:.2f} on M0 and only {HO['M5_B30+V2V|R150|k4|least-damage']['K20000']['diff_vs_base'] - HO['M5_B30+removal-only|k4']['K20000']['diff_vs_base']:.2f} pp on M5_B30. The best method under the registered rule (M5_B30+V2V, R=150, k=4, least-damage) is the best for this reason.
5. **Real time:** the original version of the best method takes {FAST['slow']['median_s']:.1f} s per frame. The optimized version has a median of {f_w['median_s']:.2f} and a 95th percentile of {f_w['p95_s']:.2f} s ({f_w['share_le_1s'] * 100:.0f}% of frames ≤ 1 s). With early stopping the median is {f_e['median_s']:.2f} and the 95th percentile {f_e['p95_s']:.2f} s ({f_e['share_le_1s'] * 100:.0f}% of frames ≤ 1 s). So the 1-s target is reached only with early stopping, and only approximately.

## Gain with the fresh versus the LS decision (success, difference to M0 on the same evaluator)

{fresh_vs_ls()}

## Success difference per load (pp, H = Holm)

{per_load()}

## Check of over-fitting and RB removal (added after seeing the results)

Decisions were made on 200 samples and the same final state was re-scored with independent samples and with E_auth. The "removal-only" row means RB removal with least-damage without any helper.

{holdout_table()}

## Full V2V table

{v2v_grid()}

In the table above the V2V bottleneck is almost never decisive for the failed vehicles; the largest reduction is seen in the UAV and V2I terms. The time of the least-damage cells includes the removal search (about 214 LP solves).

## Part C: real time

The time of all methods is given in the main tables: a single process, 25 preselected frames. The method optimized under the registered rule is the non-control method with the highest success under LS and E_erg: M5_B30+V2V, R=150, k=4, least-damage.

{fast_table()}

- **The optimized version** has the same method and the same rules. Changes: one live HiGHS model per frame that changes only the modified entries and starts from the previous basis, FIFO without loops, and a per-vehicle capacity cache.
- **Equivalence check:** the LP objective differs from the original LP by at most 2e-9, and delay and energy differ from the original evaluator by at most 4e-16 and 2e-13.
- **Why the answer differs slightly:** the LP has no unique optimal solution (several vertices with the same objective). The warm start can reach another vertex, which FIFO sees slightly differently. The warm version has the same failure count in {f_w['frames_failed_identical']} of 100 frames; the difference in mean success is {f_w['success'] - f_w['orig_success_same_frames']:+.2f} pp. Even a 1e-15 difference in rates moved the result of the early version by 0.14 pp. So differences below about 0.2 pp in this model are numerical noise.
- **Early stopping** changes the answer on purpose, because the search stops earlier: success {f_e['success']:.2f}% versus {f_e['orig_success_same_frames']:.2f}%.

## Part 0: data audit

- **Stored in each frame:** positions of vehicles and UAVs, load, association, `v2i_abs`, `v2u_pathloss`, fast fading, allocation and power.
- **Not stored:** direction, speed and lane. Direction was inferred from the displacement between frames; for {aud['mobility']['share_unknown_direction'] * 100:.0f}% of vehicles it stayed unknown (turn or leaving the scene) and they were left out. The largest step is {aud['mobility']['max_step_m']:.1f} m, so the frames are consecutive and 1 s apart.
- **Constants:** CPU cycles per bit ({aud['fields']['constants']['cycles_per_bit']}) and the local frequency (0.5 GHz) are code constants and are not stored per vehicle. Loads are only 0, 0.5, 1 and 2 Mbit.
- **Channel:**
  - `v2u_pathloss` was rebuilt from the positions with an error of {aud['channel_separation']['v2u_pathloss_recompute_max_err_dB']} dB. In the code, V2U has no shadowing.
  - `v2i_abs` is the sum of path loss and shadowing. Its residual after subtracting the rebuilt path loss has mean {aud['channel_separation']['v2i_shadow_residual']['mean']:.2f} and standard deviation {aud['channel_separation']['v2i_shadow_residual']['std']:.2f} dB (authors: 8), and its frame-to-frame correlation is {aud['channel_separation']['v2i_shadow_frame_to_frame_corr']:.2f}. So the shadowing is the correlated shadowing of the code.
  - The stored rates were reproduced from "rebuilt + stored fading" with an error of at most {aud['channel_separation']['saved_rate_reproduction_max_err_Mbps']['v2u']:.0e} Mbit/s.

{idle_rows}

## Result of the guarantee assert

- **All asserts passed:** {g['asserts_passed']} in the main run (129 per frame) and 3225 in the timing run.
- **Coverage:** M3, M4, M5, M6, C1 and all V2V runs. With the guarantee fix, M5 and M6 are now never worse than M0 under the internal evaluator; in step 2 this was violated in 8 of 300 runs. M5 returned M0 itself in about 5% of frames.
- **The guarantee is only on the internal evaluator.** On the other evaluators, the number of frames that became worse than M0 under the acceptance rule:

{guarantee_table()}

## Deviations and assumptions

1. **Fading samples in E_erg:** one set of 200 is shared by all vehicles and RBs (this was registered in the plan). With K=200 and the authors' sign, the Monte Carlo error at low SNR is up to {mc['rayleigh_authors_sign']['max_rel_err'] * 100:.0f}% (mean {mc['rayleigh_authors_sign']['mean_rel_err'] * 100:.1f}%), because `1/|h|²` has a heavy tail. K was not changed.
2. **K=20000 evaluator (added):** it was added after the Part 0 audit and before the main run, for M0, M1 and M5_B30 only. M5_B30 under it is {k2['success_loaded'] * 100:.2f}%.
3. **Check with independent samples and "removal-only" (after seeing the results):** they were added because the gain of M5_B30 under K=20000 was smaller and least-damage with k=4 came out better than with k=2. The hypothesis verdicts were given with the registered rules on the main data, and these checks did not change them.
4. **M6 added:** M6 was run because the guarantee fix mentioned it, but it is not in the hypotheses. Under LS it is almost equal to M5.
5. **M5 under LS:** it has no M4 step, because RB selection without fading is meaningless.
6. **Statistics:** the statistics functions were not imported from `step2_stats.py`, because that file rewrites the step-2 outputs when imported. The same definitions were repeated in `step3_stats.py`. The evaluator and the methods were imported from `step2_run.py`, and its `compute_rates` was attached to a dispatcher in memory only.
7. **Direction and contact:** for frame 0 the displacement to frame 1 was used, which is future information. Contact was checked assuming constant velocity, and turning within the frame was not modelled. Distance is Euclidean, so a parallel street within radius R also counts.
8. **Sidelink:**
   - Each sidelink RB is one frequency RB in both slots. Noise figure 9 dB.
   - Power is not split between RBs, as in the authors' convention.
   - Under E_auth one Rayleigh fading sample with a fixed seed was generated per frame, because the data have no V2V fading.
9. **least-damage:** ranked with the LP only (without M2) and without helpers. This was in the plan; its side effect is given in point 4.
10. **Timing:** done on 25 preselected frames, not 100, because a full single-process run would take several hours. The optimized version was timed on all 100 frames. The `time_s` column in `step3_per_frame.csv` comes from the 6-process run and is only a control.
11. **Warm start:** HiGHS was used through `highspy`, which was in the environment. Warm start means a live model and a retained basis, not an explicit transfer of the basis. The per-vehicle capacity cache was added after profiling. None of these changes any parameter of the method.
12. **frozen column:** (offloading fractions from the decision, rates from the evaluator) is in `step3_per_frame.csv`, but the verdicts are based on the main evaluation with the LP solved again, as in step 2.

## Files

- **Plan:** `step3_plan.md`.
- **Code:** `step3_common.py`, `step3_audit.py`, `step3_run.py`, `step3_stats.py`, `step3_holdout.py`, `step3_fast.py`, `step3_report.py`.
- **Output:** `step3_audit.json`, `step3_rows.jsonl`, `step3_per_frame.csv`, `step3_results.json`, `step3_holdout.json`, `step3_timing.jsonl`, `step3_fast*.json`.
- **Logs:** `*.log`.
"""
with open(HERE / "step3_summary.md", "w", encoding="utf-8") as fh:
    fh.write(text)
print(len(text))
