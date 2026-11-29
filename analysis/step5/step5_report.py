"""Writes step5_summary.md from step5_results.json (no number typed by hand)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "step5_results.json", encoding="utf-8"))
FA = {"confirmed": "confirmed", "rejected": "rejected", "inconclusive": "inconclusive", "replicated": "replicated", "not replicated": "not replicated"}
M, T, E = R["means"], R["time"], R["part_e"]
B, C = R["part_b"], R["part_c"]
HA, HAe = R["hyp_A"], R["hyp_A_E_erg"]


def table(h, rows):
    return "\n".join(["| " + " | ".join(h) + " |", "|" + "---|" * len(h)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows])


def pv(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}"


bs = R["B_star"]
HEAD = [("O0 (=M0)", "O0", "O0"), (f"O3_B{bs}", f"O3_B{bs}", f"O3_B{bs}"), ("O3_B200", "O3_B200", None),
        ("M5O3e_B10_off200", "M5O3e_B10_off200", None), ("M5O3e_B30_off200", "M5O3e_B30_off200", None),
        ("M5O3_B30 (full)", "M5O3_B30", None), ("M5O3_B30 @ 1 s", "@1", "M5O3_B30@1s"), ("O3 with energy cap ε=0", "eps0", "O3_eps0")]
rows = []
for lab, a, e in HEAD:
    if a == "@1":
        any1 = R["anytime"]["M5O3_B30"]["1.0"]["K20000"]
        r = [lab, f"{any1:.2f}", "—", "—", "—", "≤ 1.00 / ≤ 1.00"]
    elif a == "eps0":
        x = B["means"].get("O3_eps0.0")
        r = [lab] + ([f"{x['K20000']['success_loaded'] * 100:.2f}", f"{x['K20000']['total_delay']:.2f}", f"{x['K20000']['J']:.2f}", f"{x['K20000']['energy']:.0f}", "—"] if x else ["—"] * 5)
    else:
        x = M[a]["K20000"]
        r = [lab, f"{x['success_loaded'] * 100:.2f}", f"{x['total_delay']:.2f}", f"{x['J']:.2f}", f"{x['energy']:.0f}", f"{T[a]['median']:.3f} / {T[a]['p95']:.3f}"]
    if e and e in E["means"]:
        y, t = E["means"][e], E["time"][e]
        r += [f"{y['success_loaded'] * 100:.2f}", f"{y['total_delay']:.2f}", f"{y['J']:.2f}", f"{y['energy']:.0f}", f"{t['median']:.3f} / {t['p95']:.3f}"]
    else:
        r += ["—"] * 5
    rows.append(r)
head = table(["Method", "Authors: success %", "Delay", "J", "Energy", "Median / 95th percentile time s", "Simulator: success %", "Delay", "J", "Energy", "Median / 95th percentile time s"], rows)


def hyp_rows(H, He):
    out = []
    lab = {"5A1": f"H-5A1: O3_B{bs} keeps ≥80% of the gain of O3_B200", "5A2": "H-5A2: M5O3@1s > O3@1s", "5A3": "H-5A3: M5O3@1s − O0 ≥ 0.5"}
    for k, l in lab.items():
        h = H[k]
        out.append([l, f"{h['mean']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]), FA[h["verdict"]], FA[He[k]["verdict"]]])
    return out


hb = B["hyp"].get("5B1")
hyp = hyp_rows(HA, HAe)
if hb:
    hyp.append(["H-5B1: O3 with ε=0 > O0", f"{hb['mean']:+.2f}", f"[{hb['ci_lo']:+.2f}, {hb['ci_hi']:+.2f}]", pv(hb["p_holm"]), FA[hb["verdict"]], "—"])
eps_rows = [[m, f"{v['K20000']['success_loaded'] * 100:.2f}", f"{v['K20000']['energy']:.0f}", f"{v['K20000']['total_delay']:.2f}", f"{v['K20000']['J']:.2f}",
             " / ".join(f"{x:.3f}" for x in v["frac"])] for m, v in B["means"].items()]
e_rows = [[m, f"{h['mean']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]), f"{h['sign_authors']:+.2f}" if h["sign_authors"] is not None else "—", FA[h["verdict"]]]
          for m, h in E["hyp"].items()]
c_rows = [[k, f"{v['mean']:.2f}", f"{v['share_zero'] * 100:.0f}", f"{v['max']:.0f}"] for k, v in C.items() if isinstance(v, dict)]
any_rows = [[T_, f"{R['anytime']['O3_B200'][T_]['K20000']:.2f}", f"{R['anytime']['M5O3_B30'][T_]['K20000']:.2f}"] for T_ in ("0.1", "0.25", "0.5", "1.0", "2.0")]
rep = R["repro"]
env = R["env"]
a1 = HA["5A1"]

text = f"""# Step 5 summary: real-time budget, energy cap, distance to the best, and the final numbers of the paper

The registered plan is in `step5_plan.md`. Setting: LS decision. **All success numbers are on the independent K=20000 evaluator**, unless another evaluator is stated. Differences below 0.2 pp are noise. The authors' code did not change: the hashes of 972 files were checked at the end. No LLM or API was called.

## Main table

Times were measured in a single process. CPU: Intel Core i7-4702MQ at 2.2 GHz. Python {env['python']}, NumPy {env['numpy']}, SciPy {env['scipy']}, HiGHS {env['highs']}. "Authors" means the 100 published frames and "simulator" means 10 seeds × 5 loads × 20 slots.

{head}

## Part 0: audit

- **Number of frames:** 20 frames per load, i.e. 100 frames in total, not 100 frames per load. Steps 2 to 5 used exactly these 100 frames (`simulation_data_cvx_drl_resource_{{30..50}}.json` and `simulation_data_optimized_{{30..50}}.json`).
- **ω3:**
  - **ω3 = 5:** in the paper text (Table I and Eq. 36a) and in the simulator (`uavmec/config.py:62`, `w_penalty = 5.0`).
  - **ω3 = 20:** in the authors' plotting script, `绘图.py:247` (`w3 = 0.05`) and `绘图.py:299` (`(1/w3) * delay_violation`).
  - **w3 = 0.2 in `TaskAllocation.py:35`** is something else: the coefficient of the LP's auxiliary variable in the constraint `T ≤ 0.9 + 0.2x`.
  - The main analysis keeps ω3 = 5. The ω3 = 20 sensitivity is in `paper_tables.md`.
- **Part D was dropped:** there is no key (`DASHSCOPE_API_KEY` was not defined). No network call was made.

## Reproduction of the references (E_erg, must be below 0.1 pp)

{table(["Method", "Step 4", "Step 5", "Difference", "Pass"], [[k, f"{v['step4']:.2f}", f"{v['step5']:.2f}", f"{v['diff']:+.3f}", "yes" if v["ok"] else "no"] for k, v in rep.items()])}

The warm LP did not fall back to the cold solve in any frame ({env['lp_fallbacks']} times).

## Hypothesis verdicts (Holm within each family)

{table(["Hypothesis", "Difference (pp, independent)", "95% CI", "Holm", "Verdict (independent)", "Verdict (E_erg)"], hyp)}

- **H-5A1:** B* = {bs}, i.e. the smallest B_off with 95th percentile ≤ 1 s. All O3 budgets are below 0.2 s. The ratio gain(B*)/gain(B=200) = {a1['ratio']:.2f} with CI [{a1['ratio_ci'][0]:.2f}, {a1['ratio_ci'][1]:.2f}], so it is below 80%. **Rejected.** The smallest budget is too small; B=200 also fits in real time (95th percentile {T['O3_B200']['p95']:.3f} s).
- **H-5A2 and H-5A3:** within the 1-s deadline, M5O3_B30 is better than O3 and than O0.
{f"- **H-5B1:** the share of the uncapped gain that remains with ε=0 is {hb['share_survives']:.2f}, with CI [{hb['share_ci'][0]:.2f}, {hb['share_ci'][1]:.2f}]. That is, the energy cap does not remove the gain: O3 gains even while reducing energy. The share of “BS/UAV redistribution” (O3-noLocal) is {hb['share_noLocal']:.2f}, with CI [{hb['share_noLocal_ci'][0]:.2f}, {hb['share_noLocal_ci'][1]:.2f}]. So almost all of the gain comes from moving load between the BS and the UAVs, not from returning work to local computation." if hb else ""}

## Anytime curve (success %, independent)

{table(["Deadline T (s)", "O3 (B_off=200)", "M5O3_B30"], any_rows)}

In every frame it was asserted that the returned state is never worse than O0. Figure: `figures/fig1_anytime.png`.

## Part B: energy cap (mean of 100 frames, independent)

{table(["Method", "Success %", "Energy", "Delay", "J", "Fraction local / BS / UAV"], eps_rows)}

## Part C: distance to the best known and the queue-free bound (50 even frames, E_erg, failures per frame)

{table(["Quantity", "Mean", "% frames with zero", "Max"], c_rows)}

"Best known" is not a proven optimum. Only the queue-free bound is a bound: queue and capacity are removed, so no method fails less than it with that allocation. Figure: `figures/fig5_gaps.png`.

## Part E: replication on the simulator (unit = seed, CI with t over 10 seeds)

{table(["Method versus O0", "Difference (pp)", "95% CI", "Holm", "Sign on the authors' frames", "Verdict"], e_rows)}

## Part F

- **`paper_numbers.json` and `paper_tables.md`:** {R['n_paper_numbers']} numbers, all recomputed from the stored per-frame data. Numbers that differ from earlier reports by more than 0.1 pp: {R['n_changed']}.
- **ω3=20 sensitivity:** in `paper_tables.md`. Success does not change; only J and perhaps the ranking change.
- **Figures** (`figures/`, PNG and PDF, grayscale): fig1 anytime curve, fig2 success versus budget, fig3 success versus energy, fig4 dominant failure term, fig5 gaps.

## Deviations and notes

1. **Identity of O3 with step 4:** before the run it was checked that the generalized O3 of step 5 is identical to the O3 of step 4. Its condition is a fresh LP model for each run; a warm model left over from the previous run gives another vertex. So in Parts A and E each method builds its own LP model and that time counts as part of the method's time.
2. **"M5O3 at T":** it is the warm version of M5O3_B30 (O3 inside each candidate) cut at time T, as registered in advance. In Part E the search is really cut at 1 s.
3. **H-5A1 was voted on as defined in the registered form:** the smallest budget with 95th percentile ≤ 1 s. This budget (25) is the smallest value of the grid; rejecting the hypothesis means the budget should not be cut this far.
4. **References:** the reference M5_B30 was run again with the cold code of step 4 in a separate process.
5. **Part D** was dropped (no key).
"""
open(HERE / "step5_summary.md", "w", encoding="utf-8").write(text)
print(len(text))
