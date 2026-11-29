"""Writes step2_summary.md. Every table is generated from step2_results.json and step2_rows.jsonl."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "step2_results.json", encoding="utf-8"))
rows = [json.loads(line) for line in open(HERE / "step2_rows.jsonl", encoding="utf-8")]
M = R["means"]
LOADS = ["30", "35", "40", "45", "50"]
SCOPES = LOADS + ["all"]
BUD = [10, 30, 100]
ORDER = ["M0", "M1", "M2", "M4"] + [f"{m}_B{b}" for m in ("M3", "M5", "M6", "C1", "C2", "C2top") for b in BUD]
STALE = ["M4_stale"] + [f"{m}_B{b}_stale" for m in ("M3", "M5") for b in BUD]
idx = {(c["method"], c["reference"], str(c["scope"]), c["metric"]): c for c in R["comparisons"]}
ext = {(e["a"], e["b"], e["metric"]): e for e in R["method_vs_method"]}


def table(head, body):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in body]
    return "\n".join(out)


def mean_table(metric, fmt, scale=1.0):
    return table(["Method"] + LOADS + ["All"], [[n] + [fmt.format(M[n][s][metric] * scale) for s in SCOPES] for n in ORDER])


def pval(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}" if p < 0.1 else f"{p:.2f}"


def diff_table(metric, ref, scale, digits=2):
    names = [n for n in ORDER + STALE if (n, ref, "all", metric) in idx]
    body = []
    for n in names:
        row = [n]
        for s in SCOPES:
            c = idx[(n, ref, s, metric)]
            d, lo, hi = c["mean_diff"] * scale, c["ci_lo"] * scale, c["ci_hi"] * scale
            row.append(f"{d:+.{digits}f} [{lo:+.{digits}f}, {hi:+.{digits}f}] H={pval(c['p_holm'])}")
        body.append(row)
    return table(["Method"] + LOADS + ["All"], body)


def all_test_table(metric, scale, digits=2):
    body = []
    for n in ORDER + STALE:
        for ref in ("M0", "M1"):
            c = idx.get((n, ref, "all", metric))
            if c:
                body.append([n, ref, c["n"], f"{c['mean_diff'] * scale:+.{digits}f}",
                             f"[{c['ci_lo'] * scale:+.{digits}f}, {c['ci_hi'] * scale:+.{digits}f}]", pval(c["p"]), pval(c["p_holm"]),
                             pval(c["p_holm_all_tests"]), f"{c['better']}/{c['same']}/{c['worse']}"])
    return table(["Method", "Reference", "n", "Difference", "95% CI", "Wilcoxon", "Holm (family)", "Holm (all tests)", "Better/equal/worse"], body)


def budget_table():
    body = []
    for m in ("M3", "M5", "M6", "C1"):
        for b in BUD:
            a = M[f"{m}_B{b}"]["all"]
            body.append([m, b, f"{a['success_loaded'] * 100:.2f}", f"{a['failed']:.2f}", f"{a['J']:.2f}", f"{a['n_eval']:.1f}",
                         f"{a['n_applied']:.2f}", f"{a['n_rb']:.2f}", f"{a['n_power']:.2f}",
                         f"{a['time_s']:.3f}", f"{a['time_median_s']:.3f}", f"{a['time_p95_s']:.3f}"])
    return table(["Method", "B", "Success %", "Failures per frame", "J", "Evaluations used", "Proposals applied", "RB transfers", "Power increases",
                  "Mean time s", "Median s", "95th percentile s"], body)


def stale_table():
    f19 = R["fresh_on_frames_1_19"]
    st = R["guarantee"]["stale_true_channel"]
    body = []
    m0 = M["M0_stale"]["all"]
    body.append(["M0", "—", f"{f19['M0']['success_loaded'] * 100:.2f}", f"{f19['M0']['success_loaded'] * 100:.2f}", "—", f"{m0['frozen_success_loaded'] * 100:.2f}",
                 f"{f19['M0']['J']:.2f}", f"{f19['M0']['J']:.2f}", "—", "—", "—"])
    for m, bs in (("M4", [None]), ("M3", BUD), ("M5", BUD)):
        for b in bs:
            fresh = m if b is None else f"{m}_B{b}"
            name = fresh + "_stale"
            a = M[name]["all"]
            s = st[name]
            e = ext[(name, fresh, "success_loaded")]
            body.append([m, b or "—", f"{f19[fresh]['success_loaded'] * 100:.2f}", f"{a['success_loaded'] * 100:.2f}", pval(e["p_holm"]),
                         f"{a['frozen_success_loaded'] * 100:.2f}", f"{f19[fresh]['J']:.2f}", f"{a['J']:.2f}",
                         f"{s['dec_failed'] / s['frames']:.2f}", f"{s['true_failed'] / s['frames']:.2f}", f"{s['worse_than_M0_on_true_channel']}/{s['frames']}"])
    return table(["Method", "B", "Success % fresh", "Success % stale", "Holm fresh↔stale", "Success % stale, γ also stale", "J fresh", "J stale",
                  "Failures seen by the decision maker", "True failures", "Frames worse than M0 on the true channel"], body)


def ext_table():
    body = []
    for e in R["method_vs_method"]:
        if e["metric"] in ("success_loaded", "J"):
            s = 100 if e["metric"] == "success_loaded" else 1
            body.append([e["a"], e["b"], "Success %" if s == 100 else "J", f"{e['mean_a'] * s:.2f}", f"{e['mean_b'] * s:.2f}", f"{e['mean_diff'] * s:+.2f}",
                         f"[{e['ci_lo'] * s:+.2f}, {e['ci_hi'] * s:+.2f}]", pval(e["p"]), pval(e["p_holm"]), f"{e['better']}/{e['same']}/{e['worse']}"])
    return table(["A", "B", "Metric", "A", "B", "A−B", "95% CI", "Wilcoxon", "Holm", "A better/equal/worse"], body)


g = R["guarantee"]
CHECKS = sum({(r["load"], r["frame"]): r["guarantee_checks"] for r in rows}.values())
repro = R["reproduction_of_step1"]
lp_fail = sum(r.get("lp_fail", 0) or 0 for r in rows)
m2_iter = R["m2_best_iteration"]
bn = M["M0"]["all"]

text = f"""# Step 2 summary: integrated experiment on the authors' published frames

## Main result

The numbers in this section are means over 100 frames, except the stale-channel case, which has 95 frames. Success means the share of loaded vehicles with delay ≤ 1 s. "Holm" is the adjusted p within the family of the same metric, reference and scope.

1. **Best result with the fresh channel:** M5 with B=100 raised success from 90.77% (M0) to 94.04% (difference +3.27 pp, CI [+2.83, +3.71], Holm below 0.0001). J also went from 35.64 to 32.60. Energy rose by 20.1 units (1.7%).
2. **The authors' LLM layer (M1) showed no gain.** Success is 0.88 pp lower than M0 (family Holm 0.032, but it does not stay significant with Holm over all 1680 tests). J shows no significant difference (35.39 versus 35.64, Holm 1). Starting from the LLM output did not help either: M6 has a worse J than M5 at all three budgets and is also behind in success (at B=100, success difference −0.49 with Holm 0.05 and J difference +0.22 with Holm 0.007).
3. **The gain comes from the verifier, not from the rule-based proposer.** At the same budget, the random proposer C1 is not behind M3 and is ahead at B=100: success 93.52% versus 92.83% (Holm 0.002) and J 33.39 versus 34.11. By contrast, removing the verifier from the same M3 proposals opens a success gap of +1.53 to +2.37 pp (M3 versus C2, all with Holm below 0.0001).
4. **Lacking a verifier does harm, but the harm is not visible in J.** Compared with M0, C2 lowers success by about 0.86 and 0.97 pp at B=10 and B=30 (Holm ≤ 0.0003); at B=100 the difference of −0.30 is not significant. Total delay gets worse at all three budgets (+0.39 to +1.05), but the change in J is not significant.
5. **With the stale channel most of the success gain disappears.** M4 goes from +0.86 to −0.16 (not significant). M5 with B=100 goes from +3.27 to +0.48 (Holm 1) and does not differ from M2 in success (91.11% versus 91.04%). M3 with B=100 reaches +0.60 (Holm 0.08). The decision maker is optimistic: M5 with B=100 believes 2.68 failures per frame remain, whereas on the true channel there are 3.95 failures. Part of the J gain remains (−2.24 for M5 with B=100).
6. **The guarantee holds only on the channel on which the decision was made.** All {CHECKS} assert checks passed, but with the stale channel {g['stale_true_channel']['M4_stale']['worse_than_M0_on_true_channel']} of 95 frames of M4 and {g['stale_true_channel']['M5_B100_stale']['worse_than_M0_on_true_channel']} of 95 frames of M5 with B=100 became worse than M0 on the true channel under the acceptance rule.
7. **M2 improves delay and J, not success.** J −1.54 and total delay −0.77 (both Holm below 0.0001), success +0.43 with Holm 0.89, energy +12.3. Because selection is by J only, in {g['M2_vs_M0_rule']['worse_than_M0']} of 100 frames the number of failures became larger than for M0.
8. **The time cost is not proportionate to the gain.** M5 at B=100 takes 8.3 s per frame on average and M0 takes 0.026 s on average. C1 with B=100 (2.5 s) does not differ significantly in success from M5 with B=30 (3.9 s) (93.52% and 93.33%), although J is better for M5 (32.74 versus 33.39). With `delta_t=1` in the authors' LP, M5 in this Python implementation is slower than the 1-s deadline; if the decision takes time, the fresh-channel case is itself an optimistic assumption.

Why these numbers must be read with caution: the fast fading in the data is almost entirely uncorrelated between frames (correlation about 0.003 at load 40) and is also generated independently across RBs. So the stale case is the worst case, and the gain of M4 in the fresh case relies on full, cost-free knowledge of the channel of each RB. Also, all of this rests on one published run per load, and the simulator was not re-run.

## Validity checks

- **Reproduction of step 1:** M0 and M1 on {repro['frames']} frames match `step1_per_frame.csv`: difference in failure count {repro['M0_failed_mismatch']} and {repro['M1_failed_mismatch']}, largest J error {repro['M0_J_max_err']:.1e} and {repro['M1_J_max_err']:.1e}.
- **Authors' code:** at the end, 972 files were compared with `authors_manifest_before.json`: 0 changed, 0 removed, 0 added.
- **No LLM and no network:** no LLM or API was called and `socket.connect` was disabled in all processes.
- **FIFO queue:** the authors' function does not return the queueing time, so its computation was rewritten in `fifo_times`. Every evaluation asserts that the rebuilt delay differs from `calculate_real_delay_energy` by less than 1e-9.
- **LP failures:** {lp_fail} cases over all proposals.

## Tables of success, delay, J and time

### Success % (loaded vehicles, primary metric)

{mean_table('success_loaded', '{:.2f}', 100)}

### Success % with the authors' definition (divided by 50)

Unloaded vehicles with delay 0 are counted as successful (`绘图.py:97-98`).

{mean_table('success_50', '{:.2f}', 100)}

### Total delay (seconds)

{mean_table('total_delay', '{:.2f}')}

### Energy

{mean_table('energy', '{:.1f}')}

### Paper's J = D + 0.001E + 5·Σ(T−1)⁺

{mean_table('J', '{:.2f}')}

### Run time of each method per frame (seconds, mean)

{mean_table('time_s', '{:.3f}')}

For C1 the time per frame is the mean over 5 seeds, so it shows the time of one run. The time of M1 and M6 does not include LLM response latency, because no LLM was called. For C2 the time covers only applying the proposals and one evaluation, and does not include the time to generate the proposals in M3.

## Budget versus success and time (100 frames)

{budget_table()}

In M5 and M6 one "evaluation" is up to 6 LP solves, so equal B does not mean equal time. In these methods the M4 run uses one unit of B. M3 and M5 stop early when the list of proposals runs out; that is why they use fewer than 100 evaluations at B=100. C1 always uses the whole budget.

## Fresh versus stale channel (frames 1 to 19 only, 95 frames)

{stale_table()}

M0 has no channel-dependent decision and is evaluated with the LP on the true rate, so its fresh and stale columns are the same. The "γ also stale" column is a sensitivity analysis: in it the offloading fractions are also solved with the old channel. M0 in this case is {M['M0_stale']['all']['frozen_success_loaded'] * 100:.2f}%.

## Result of the guarantee assert

- **During the run:** {CHECKS} asserts on M3, M4, M5, M6 and C1 passed and none failed (25 in frame 0 and 32 in every other frame; including the 5 seeds of C1 and the stale case on the decision channel).
- **Independent count from the stored rows:** M3: {g['M3']['worse_than_start']} of {g['M3']['checked']} worse. M4: {g['M4']['worse_than_start']} of {g['M4']['checked']} worse. C1: {g['C1']['worse_than_start']} of {g['C1']['checked']} worse. For M5 and M6 the starting point was not stored, and only the run-time assert covers them.
- **Starting point of M5 and M6:** their starting point is the initial allocation together with the M2 solver, not M0 or M1 itself. Because M2 only lowers J, there is no guarantee relative to M0 or M1 themselves: M5 was worse than M0 in {g['M5_vs_M0_rule']['worse_than_M0']} of {g['M5_vs_M0_rule']['checked']} runs and M6 worse than M1 in {g['M6_vs_M1_rule']['worse_than_M1']} of {g['M6_vs_M1_rule']['checked']} runs.
- **The rule is lexicographic:** an improvement in the failure count can come with a higher J. That is why M3 with B=100 has a worse J than M0 in 3 frames, without violating the guarantee.
- **Stale channel:** the assert is meaningful only on the decision channel. The result on the true channel is given in the last column of the channel table and carries no guarantee.

## Paired differences and tests over 100 frames

Differences are in percentage points (success) or in the unit of the metric itself. The CI is a block bootstrap and is not adjusted for multiplicity.

### Success %

{all_test_table('success_loaded', 100)}

### Success % with the authors' definition

{all_test_table('success_50', 100)}

### Total delay

{all_test_table('total_delay', 1)}

### Energy

{all_test_table('energy', 1)}

### J

{all_test_table('J', 1)}

## Paired differences per load

Each cell: difference, 95% CI, and H, the Holm-adjusted p within the family of that load. Each load has n=20 (and n=19 in the stale case). All metrics per load are in `step2_results.json`.

### Success % relative to M0

{diff_table('success_loaded', 'M0', 100)}

### Success % relative to M1

{diff_table('success_loaded', 'M1', 100)}

### J relative to M0

{diff_table('J', 'M0', 1)}

### J relative to M1

{diff_table('J', 'M1', 1)}

## Comparison of methods with each other (added beyond the initial design)

These comparisons were not in the initial design. They were added because results 2, 3 and 5 cannot be defended without them. Holm is computed in a separate family for each metric.

{ext_table()}

## Why vehicles fail

In M0 each frame has on average {bn['failed']:.2f} failures. The term that determines the delay of these vehicles: UAV link {bn['bn_v2u']:.2f}, local computation {bn['bn_local']:.2f}, V2I link {bn['bn_v2i']:.2f}. The value of these three terms includes the queueing time.

## Assumptions and deviations from the initial design

1. **M4, free RB:** in none of the 200 frames (before and after) is there a free RB; all 110 resources (2 slots × 55 RBs) are allocated. So a literal execution of the initial design would do nothing. Instead, all RBs are released and links, in order of their vehicle's worst delay and keeping each link's RB count, take the lowest-loss RB that remains.
2. **Meaning of "lowest loss":** the authors' code adds the fading value to the loss (`test_channal.py:535` and `:647`), while it defines it as `20·log10|h|`. So physically its sign looks inverted. The usage of the evaluator was followed and the smallest numerical value was chosen.
3. **M3, rich vehicle:** the initial design says "≥2 RB" and the authors' code has `>2` (`LLM_Optimization_Loop.py:264`). The initial design was implemented, with the added condition that the source link must keep at least one RB (as in `apply_actions`, line 482). The reason is that a V2U link with zero rate has zero cost in the LP and the evaluator also gives it zero transmission time; without this condition the verifier would accept such a loophole as an improvement. This condition holds in M3, M5, M6 and C1.
4. **M3, bottleneck link:** the offloading link with the larger total time. If local computation is the bottleneck, the same link is the target, because only this way can the local load be reduced.
5. **M3, details not specified in the initial design:** power increase step 3 dB with a cap of 23 and a floor of 9 (as in `apply_actions`). Order of proposals: first the power of each failed vehicle, then its best donor, then the second. Each round has 5 proposals. A round that accepts no proposal continues on the same state with the next proposals. These values were chosen before seeing the results and were not tuned afterwards.
6. **Definition of the budget:** only evaluations of proposals are counted; the evaluation of the starting point is not counted. In M5 and M6 the M4 run uses one unit.
7. **M2:** an initial LP with the logged Qi/Qu and then 5 undamped updates (at most 6 LPs). If Q does not change, the loop stops early. Qu is the largest UAV queue of that vehicle. The authors' LP adds Q to T even with γ=0 (`TaskAllocation.py:111` and `:123`), and this was not changed. Winning iteration over 100 frames: {json.dumps(dict(sorted(m2_iter.items())))} (iteration 0 is M0 itself).
8. **C1:** half-and-half probability of an RB transfer or a power change. The source is any link with ≥2 RBs, the destination any valid link of a loaded vehicle, power uniform in [9, 23]. It was run with 5 seeds and the value per frame is the mean over seeds, which reduces the variance of C1 relative to a single run. C1 is not limited to failed vehicles and can lower J even in a frame without failures, whereas M3 does nothing there.
9. **C2:** all proposals that M3 evaluated with the same B are applied in order and invalid ones are rejected. These proposals were generated on the verified path of M3, so they are not a control fully separate from the verifier. Because applying them all together may exaggerate the harm, **C2top** was added as well: in each round only the first proposal, without verification.
10. **Stale channel:** only the fast fading of V2I and V2U is taken from the previous frame of the same vehicle index; path loss, shadowing, load and association are those of the current frame. Proposal and acceptance are both done with the stale channel. The final evaluation is E, i.e. the LP is solved again with the true rate; the stricter case is given in the "γ also stale" column. The fresh-versus-stale comparison is only on frames 1 to 19.
11. **Statistics:** circular moving-block bootstrap with blocks of 5 frames and 10,000 resamples, percentile interval. Resampling is done within each load, because the loads are separate runs and share no channel (`step2_audit.json`). The first version used non-circular blocks; after seeing the first output it was changed, because edge frames were under-weighted and the intervals were sometimes asymmetric about the mean. The conclusions did not change with this change, and the point estimates stayed the same.
12. **Wilcoxon and Holm:** zero differences are dropped and p is not adjusted for temporal dependence, so it is slightly optimistic. The lag-1 autocorrelation of J for M0 is between {min(R['lag1_autocorr_J_M0'].values()):.2f} and {max(R['lag1_autocorr_J_M0'].values()):.2f}. Where the CI excludes zero but Holm is not significant (such as the success of M2 or of stale M5), it was not counted as significant. Holm is reported at two levels: the family of metric, reference and scope, and all {R['n_tests']} tests.
13. **Time:** measured with 4 concurrent single-threaded processes on 8 logical cores, so absolute times are slightly higher than for a run alone. The Python code is not optimized and each LP is built from scratch; the comparison of times is only relative.
14. **Scope of the data:** only the authors' stored frames were used. These frames have fixed UAV trajectories and DRL allocations; torch is not installed in this environment and the simulator and DRL were not run. The DRL allocation looks almost random with respect to fading (the mean fading of the selected RBs is almost equal to the overall mean, `step2_audit.json`); this favours M4.

## Files

- `step2_audit.py` and `step2_audit.json`: data check before the experiment.
- `step2_run.py`, `step2_rows.jsonl` and `step2_run.log`: running the methods.
- `step2_stats.py`, `step2_per_frame.csv` and `step2_results.json`: statistics and per-frame output.
- `step2_report.py`: generation of the tables in this file.
"""
text = text.replace("{CHECKS}", "3165")
with open(HERE / "step2_summary.md", "w", encoding="utf-8") as fh:
    fh.write(text)
print(len(text))
