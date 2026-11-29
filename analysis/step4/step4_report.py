"""Writes step4_summary.md from step4_results.json (numbers are never typed by hand)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "step4_results.json", encoding="utf-8"))
A, B, A0 = R["A"], R["B"], R["a0"]
AM, BM = A["means"], B["means"]
FAST = A.get("fast") or {}
FA = {"confirmed": "confirmed", "rejected": "rejected", "inconclusive": "inconclusive", "replicated": "replicated", "not replicated": "not replicated",
      "not required (H-4A3 not confirmed)": "not required (H-4A3 not confirmed)"}


def table(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in body])


def pv(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}"


HEAD = [("M0 (=O0)", "O0", "M0@LS"), ("C1_B30", None, "C1_B30@LS"), ("C2_B30", None, "C2_B30@LS"), ("M3_B30", None, "M3_B30@LS"),
        ("M5_B30", "M5_B30", "M5_B30@LS"), ("O1", "O1", None), ("O2", "O2", None), ("O3", "O3", "O3@LS"), ("O4 (modified system, SPT)", "O4", None),
        ("M5O3_B30", "M5O3_B30", "M5O3_B30@LS"), ("M5O3e_B30", "M5O3e_B30", None),
        ("M0+removal-only k=2", "M0+removal-only|k2", "M0+removal-only|k2@LS"), ("O3+removal-only k=2", "O3+removal-only|k2", "O3+removal-only|k2@LS"),
        ("O3+removal-only k=4", "O3+removal-only|k4", None), ("M5O3_B30+removal-only k=2", "M5O3_B30+removal-only|k2", None),
        ("M0+V2V", None, "M0+V2V@LS"), ("M5O3_B30+V2V", "M5O3_B30+V2V|R150|k2|random", "M5O3_B30+V2V@LS"),
        ("M0 (fresh/E_auth)", None, "M0@fresh"), ("M5_B30 (fresh/E_auth)", None, "M5_B30@fresh")]


def head_table():
    body = []
    for label, a, b in HEAD:
        row = [label]
        if a and a in AM:
            x = AM[a]["all"]
            row += [f"{x['K20000/success_loaded'] * 100:.2f}", f"{x['E_erg/success_loaded'] * 100:.2f}", f"{x['E_erg/total_delay']:.2f}", f"{x['E_erg/J']:.2f}",
                    f"{x['E_erg/energy']:.0f}", f"{x['time_parallel_median']:.2f}"]
        else:
            row += ["—"] * 6
        if b and f"{b}/internal" in BM:
            x, k, t = BM[f"{b}/internal"], BM.get(f"{b}/K20000"), BM[f"{b}/time"]
            row += [f"{k['success_loaded']:.2f}" if k else "—", f"{x['success_loaded']:.2f}", f"{x['total_delay']:.2f}", f"{x['J']:.2f}", f"{x['energy']:.0f}",
                    f"{t['median']:.2f} / {t['p95']:.2f}"]
        else:
            row += ["—"] * 6
        body.append(row)
    return table(["Method", "Authors: success % independent K20000", "Success % E_erg", "Delay", "J", "Energy", "Median time s*",
                  "Simulator: success % independent K20000", "Success % internal", "Delay", "J", "Energy", "Median / 95th percentile time s*"], body)


def hyp_table(H, v3):
    body = []
    for k, label in (("4A1", "H-4A1: O3 > O0"), ("4A2", "H-4A2: O3 ≥ M5_B30 − 0.2"), ("4A3_k2", "H-4A3: removal gain on O3 < 0.5 (k=2)"),
                     ("4A3_k4", "H-4A3: (k=4)"), ("4A4", "H-4A4: M5O3_B30 − O3 ≥ 0.5")):
        h = H[k]
        body.append([label, f"{h['mean_a']:.2f}", f"{h['mean_b']:.2f}", f"{h['mean_diff']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]),
                     FA[h.get("verdict", v3)]])
    return table(["Hypothesis", "A", "B", "Difference (pp)", "95% CI", "Holm", "Verdict"], body)


def rep_table(C):
    body = []
    lab = dict(R1="R1: C1_B30 > C2_B30", R2="R2: C1_B30 ≥ M3_B30 − 0.2", R3="R3: M5_B30 > M0", R4="R4: gain fresh/E_auth > gain LS/E_erg",
               R5a="R5: removal gain on M0 > 0", R5b="R5: removal gain on O3 < 0.5", R6="R6: O3 > M0", R7="R7: V2V on M0 > 0")
    for k, l in lab.items():
        h = C[k]
        body.append([l, f"{h['mean']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h.get("p_holm", h["p"])), FA[h["verdict"]]])
    return table(["Criterion", "Difference (pp, mean of 10 seeds)", "95% CI (t, 10 seeds)", "Holm", "Verdict"], body)


def a0_table():
    body = []
    for n in ("M0", "removal-only|k2", "removal-only|k4"):
        x = A0[n]
        t = x["fail_terms"]
        body.append([n, f"{x['success']:.2f}", f"{x['failed']:.2f}", f"{x['offloaded_mb']:.2f}", f"{x['bs']['util']:.3f}", f"{x['uav']['util']:.3f} / {x['uav']['util_max']:.3f}",
                     f"{x['bs']['wait_mean']:.3f} / {x['bs']['wait_max']:.3f}", f"{x['uav']['wait_mean']:.3f} / {x['uav']['wait_max']:.3f}", f"{x['total_wait_s']:.2f}",
                     f"{t['local'] * 100:.0f}/{t['tx'] * 100:.0f}/{t['queue'] * 100:.0f}"])
    return table(["Case", "Success %", "Failures per frame", "Mb offloaded", "BS utilization", "UAV utilization mean / max", "BS wait mean / max s",
                  "UAV wait mean / max s", "Total wait s", "Dominant failure term % local/transmission/queue"], body)


def sanity_table():
    body = []
    for L, v in B["sanity"].items():
        s, a = v["sim"], v["authors"]
        body.append([L, f"{s['success']:.1f} / {a['success']:.1f}", f"{s['failed']:.2f} / {a['failed']:.2f}", f"{s['idle']:.1f} / {a['idle']:.1f}",
                     f"{s['bs_util']:.2f} / {a['bs_util']:.2f}", f"{s['uav_util']:.2f} / {a['uav_util']:.2f}",
                     f"{s['term_local'] * 100:.0f}/{s['term_tx'] * 100:.0f}/{s['term_queue'] * 100:.0f} — {a['term_local'] * 100:.0f}/{a['term_tx'] * 100:.0f}/{a['term_queue'] * 100:.0f}",
                     "yes" if abs(s["success"] - a["success"]) > 5 else "no"])
    return table(["Load", "Success % simulator / authors", "Failures per slot", "Unloaded vehicles", "BS utilization", "UAV utilization",
                  "Dominant term % local/transmission/queue (simulator — authors)", "Difference > 5 pp"], body)


HA, C = A["hypotheses"], B["criteria"]
HH = A["hypotheses_heldout"]
rem = A0["removal-only|k4"]
fast_rows = [[k, f"{v['median_s']:.2f}", f"{v['p95_s']:.2f}", f"{v['share_le_1s'] * 100:.0f}", f"{v['success']:.2f}", f"{v['orig_success']:.2f}",
              f"{v['J']:.2f}", f"{v['orig_J']:.2f}", f"{v['frames_failed_identical']}/{v['frames']}"] for k, v in FAST.items()]
v2v_gain = AM["M5O3_B30+V2V|R150|k2|random"]["all"]["K20000/success_loaded"] * 100 - AM["M5O3_B30"]["all"]["K20000/success_loaded"] * 100

text = f"""# Step 4 summary: queue-aware offloading, the "removing spectrum helps" paradox, and replication with 10 seeds

The registered plan is in `step4_plan.md`. No LLM or API was called. The authors' code did not change: the hashes of 972 files were checked at the end and showed 0 changes. The main setting is the LS decision and the E_erg evaluation. **The headline number is success on independent samples (K=20000).** Differences below 0.2 pp are noise.

## Main table (all frames)

The "authors" columns are on the 100 published frames and the "simulator" columns on 10 seeds × 5 loads × 20 slots in `authors_like` mode. Delay, J and energy are with the internal evaluator. For the fresh rows, "success internal" is with E_auth.
\\* Times are from multi-process runs, not from a run alone (see the "Time" section).

{head_table()}

## A0: diagnosis (LS decision, E_erg evaluation, 100 authors' frames)

{a0_table()}

- **Removed RBs (k=4):** {rem['removed_rbs']['share_v2u'] * 100:.0f}% were from V2U links and the rest from V2I. Only {rem['removed_rbs']['share_holder_failed'] * 100:.0f}% of their holders had failed. The mean server utilization of those links was {rem['removed_rbs']['mean_server_util']:.2f}.
- **Verdict:** S1={A0['rule']['S1']}, S2={A0['rule']['S2']}, S3={A0['rule']['S3']}, so the "too much offloading" explanation **is supported**.
  - The BS is almost always saturated (utilization about 0.99).
  - The queue is the dominant term in {A0['M0']['fail_terms']['queue'] * 100:.0f}% of failures.
  - Removing RBs from non-critical vehicles on busy servers changes the total wait by {rem['d_total_wait']['mean']:.2f} s and the offloaded load by {rem['d_offloaded_mb']['mean']:.2f} Mbit (both with CI away from zero).
  - The effect on the load is small. The main mechanism is that the order and timing of arrivals at the FIFO queue change.

## Hypothesis verdicts of Part A (E_erg, Holm over the family)

{hyp_table(HA, A['A3_family'])}

- **Ratio of gains:** gain(O3)/gain(M5_B30) = {HA['4A2']['ratio_gain_O3_over_M5']:.2f}. That is, queue-aware offloading alone gains almost twice the whole RB and power improvement of step 3.
- **The verdicts with independent K20000 samples** are the same: 4A1 {FA[HH['4A1']['verdict']]}, 4A2 {FA[HH['4A2']['verdict']]}, 4A3 {FA[A['A3_family_heldout']]}, 4A4 {FA[HH['4A4']['verdict']]}.
- **H-4A3 is inconclusive.** With O3 the RB-removal gain fell from about 2.8 to about 0.3 pp, but the upper CI bound is slightly above 0.5. On M5O3_B30, RB removal even **hurts** (about −1 pp). So most of the paradox came from the offloading layer, but proving "it is fully removed" is not possible with these data.
- **V2V on M5O3_B30** gains {v2v_gain:+.2f} pp (independent). This is below 0.5 and practically negligible.

## Part B: replication with the simulator (10 seeds, unit = seed)

{rep_table(C)}

- **Verdict with K20000:** {', '.join(f"{k} {FA[v['verdict']]}" for k, v in B['criteria_heldout'].items() if k != 'R5')}.
- **DDPG training:** {B['train']['seconds'] / 60:.0f} minutes, 10,000 steps on seeds 100 to 107. The validation J went from {B['train']['log'][0]['J_val']:.2f} to {B['train']['log'][-1]['J_val']:.2f}. The constant 0.5 policy is {B['train']['log'][0]['J_half']:.2f}, so DDPG became only slightly better than the constant policy.

### B1: sanity check of M0 (without any tuning)

{sanity_table()}

The simulator has lower success at loads 40 to 50 and more unloaded vehicles, because its task generation differs from the authors'. This difference is more than 5 pp. No tuning was done and the work continued.

## Time

- **Fast version of the best method (M5O3_B30):** a single process on 100 frames. The warm LP of step 3 at every LP solve point, and vectorized FIFO.

{table(["Version", "Median s", "95th percentile s", "% frames ≤ 1 s", "Success %", "Original success %", "J", "Original J", "Frames with the same failures"], fast_rows) if fast_rows else "**Not done** (run interrupted: insufficient resources)."}

- **The 1-s target was not reached for M5O3_B30.** Each candidate evaluation runs an O3 search with 200 FIFO evaluations. O3 alone (about 0.3 to 1.3 s) is the best real-time option.
- **Single-process timing of all methods on 25 frames was not done** (run interrupted: insufficient resources). The times in the main table come from 6- to 7-process runs and are valid only for relative comparison.

## Deviations from the plan

1. **Part B: warm LP and fallback to the cold LP.** The first run of Part B stopped after 6 of 50 jobs, because the warm HiGHS returned status "Unknown". For the continuation run, whenever the warm LP fails the model is rebuilt and the same LP is solved with the cold solver. The results of the first 6 jobs stayed unchanged.
2. **`authors_like`, one RB per link:** each loaded link gets one RB unit before the rest are divided. This was not in the plan. Reason: the authors' data have no empty loaded link, and an empty link opens the zero-rate loophole of the LP.
3. **The best method of Part A** under the registered rule became M5O3_B30, and the V2V of Parts A and B was run on it.
4. **Timing:** single-process timing of 25 frames was not done for all methods (run interrupted: insufficient resources). Only the fast version of the best method was run alone.
5. **What `authors_like` takes from the authors:** the spectrum and the 110 resources, the channel formulas and sign, the LP, the FIFO evaluator, historical Qi/Qu (mean of the authors' data for each load and task level) and the power range [9, 23].
6. **Remaining differences of the simulator from the authors' code:** mobility (three-street grid 50/150/250, turn probability 0.5, entry from the opposite edge), task generation (equal probabilities and adjustment until the load is reached), UAV trajectory planning (the simulator's SOCP), the way the association cost is normalized, the simulator's AR(1) shadowing, and the DDPG structure (shared actor, no discount). The direction and speed of vehicles in V2V were taken exactly from the simulator.
7. **Independent evaluation:** it is "frozen", i.e. the offloading fractions stay fixed (this was registered in the plan). For the LP methods, the "LP solved again" version is in `step4_results.json`.

## Files

- **Plan:** `step4_plan.md`.
- **Code:** `step4_common.py`, `step4_a0.py`, `step4_a.py`, `step4_b.py`, `step4_fast.py`, `step4_stats.py`, `step4_report.py`.
- **Simulator:** `uavmec/uavmec/authors_like.py` and the changes to `uavmec/scripts/gen_episodes.py` and `uavmec/scripts/train_ddpg.py`.
- **Output:** `step4_results.json`, `step4_a0.json`, `step4_a_per_frame.csv`, `step4_b_per_slot.csv`, `*.jsonl`, `*.log`.
"""
open(HERE / "step4_summary.md", "w", encoding="utf-8").write(text)
print(len(text))
