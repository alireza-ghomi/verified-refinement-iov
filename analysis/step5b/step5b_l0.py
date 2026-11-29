"""Step 5b arm L0: the authors' LLM layer re-run with the updated model (deviation added after the plan; see step5b_deviations.md).

Exactly LLM_Optimization_Loop.main's steps for one frame: identify_issues on the logged delays, build_llm_prompt (their system
prompt, few-shot examples and input format), parse_llm_response, apply_actions (their validity rules), then their LP.
Their functions are imported unchanged from the authors' folder; only the model call goes through our OpenRouter client
(same temperature and max_tokens as theirs). No fallback_optimizer: an API error (after one retry) keeps the DRL allocation.
"""
import copy
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step5b_run as R  # noqa: E402

k5, c, s2, g4 = R.k5, R.c, R.s2, R.g4
from LLM_Optimization_Loop import apply_actions, identify_issues  # noqa: E402  (authors, unchanged)
from llm_optimizer_prompt import build_llm_prompt, parse_llm_response  # noqa: E402  (authors, unchanged)


def main():
    llm = R.LLM(HERE / "step5b_l0_calls.jsonl")
    out = open(HERE / "step5b_l0_rows.jsonl", "w", encoding="utf-8")
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(s2.N_FRAMES):
            fr = copy.deepcopy(before[idx])
            t0 = time.perf_counter()
            d = np.array(fr["task_loads"])
            alloc = fr["detailed_allocation"]
            p_i = np.array(fr["power_matrix"]["V2I_power_dBm"], dtype=float)
            p_u = np.array(fr["power_matrix"]["V2U_power_dBm"], dtype=float)
            failed, rich = identify_issues(d, fr["per_vehicle_delay"], alloc, v2i_rates=np.array(fr["V2I_rates"]), v2u_rates=np.array(fr["V2U_rates"]),
                                           P_V2I=p_i, P_V2U=p_u, v2u_connection=np.array(fr["v2u_connection_matrix"]))
            status, n_act, text = "no call (no failed or no rich task)", 0, None
            if failed and rich:
                prompts = build_llm_prompt(failed, rich)
                text, rec = llm.ask(prompts["user_prompt"], f"L0 L{L}f{idx}", system=prompts["system_prompt"])
                if text is None:
                    status = "LLM error"
                else:
                    actions = parse_llm_response(text)
                    n_act = len(actions)
                    alloc, p_i, p_u = apply_actions(alloc, actions, p_i, p_u)
                    status = "applied"
            raw = dict(fr, detailed_allocation=alloc, power_matrix=dict(V2I_power_dBm=p_i.tolist(), V2U_power_dBm=p_u.tolist()))
            f = k5.frame_of(L, idx, raw)
            st = s2.state_from_raw(raw)
            dec, held = c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
            res = s2.evaluate(f, st, dec)
            row = dict(load=L, frame=idx, method="L0", status=status, n_actions=n_act, n_failed_in=len(failed), n_rich_in=len(rich),
                       time_s=time.perf_counter() - t0, **k5.row_metrics(f, st, res, held))
            out.write(json.dumps(row, default=s2.default) + "\n")
            out.flush()
            print(f"L{L} f{idx} {status} actions={n_act} calls={llm.calls} fails={llm.fails} cost={llm.cost:.3f}", flush=True)
            if llm.calls >= 20 and llm.fails / llm.calls > R.MAX_FAIL:
                print("aborted: too many failed calls")
                return
    json.dump(dict(calls=llm.calls, failed_calls=llm.fails, cost_usd=llm.cost, models_returned=sorted(llm.seen["models"]),
                   providers_returned=sorted(llm.seen["providers"])), open(HERE / "step5b_l0_meta.json", "w"), indent=1)


if __name__ == "__main__":
    main()
