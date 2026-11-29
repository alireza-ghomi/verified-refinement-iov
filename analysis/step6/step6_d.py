"""Step 6 Part D (optional): LLM sensitivity, 50 even frames, budget B = 30. Arms: L1 (our prompt), L1-fewshot (our prompt +
the authors' few-shot examples from llm_prompts/decision_sample.json), and C1 (random, 5 seeds) with the same pipeline.
Same OpenRouter settings and secrets handling as step 5b (step5b_run.LLM). Cap: 1,000 calls or 5 USD. Main process only."""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step5b"))

import numpy as np  # noqa: E402

import step5b_run as R  # noqa: E402

k5, c, s2, g4 = R.k5, R.c, R.s2, R.g4
R.B = 30
R.MAX_CALLS_FRAME = 8
R.CAP_CALLS, R.CAP_USD = 1000, 5.0
EX = json.load(open(s2.REPO / "llm_prompts" / "decision_sample.json", encoding="utf-8"))
FEWSHOT = "\n\nExamples of decisions (from the authors' prompt; their format, for illustration only):\n" + "\n".join(
    f"- {e.get('description', '')}\n  input: {json.dumps(e.get('input', {}), ensure_ascii=False)}\n  output: {json.dumps(e.get('output', {}), ensure_ascii=False)}" for e in EX)


def main():
    llm = R.LLM(HERE / "step6_d_calls.jsonl")
    out = open(HERE / "step6_d_rows.jsonl", "w", encoding="utf-8")
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in range(0, 20, 2):
            raw = before[idx]
            rows = []
            for arm, extra in (("L1", ""), ("L1-fewshot", FEWSHOT)):
                t0 = time.perf_counter()
                f = k5.frame_of(L, idx, raw)
                s0 = s2.state_from_raw(raw)
                dec, held = c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
                r0 = s2.evaluate(f, s0, dec)

                def prop(st, res, rnd, arm=arm, extra=extra, f=f):
                    text, rec = llm.ask(f"Frame summary (JSON):\n{R.summary(f, st, res)}\n{R.INSTR}{extra}", f"{arm} L{L}f{idx}r{rnd}")
                    mv, n, bad = R.parse(text, f, st)
                    return mv, dict(proposed=n, invalid=bad, calls=1, errors=int(text is None), llm_s=rec.get("latency_s", 0.0) if rec else 0.0)
                try:
                    st, res, info = R.search(f, s0, r0, dec, prop)
                except RuntimeError:
                    print("cap reached")
                    return
                rows.append(dict(method=arm, time_s=time.perf_counter() - t0, **{k: v for k, v in info.items() if k != "moves"}, **k5.row_metrics(f, st, res, held)))
            for seed in range(5):
                t0 = time.perf_counter()
                f = k5.frame_of(L, idx, raw)
                s0 = s2.state_from_raw(raw)
                dec, held = c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
                r0 = s2.evaluate(f, s0, dec)
                rng = np.random.default_rng([L, idx, 30, seed])
                st, res, info = R.search(f, s0, r0, dec, lambda st, res, rnd: (s2.random_proposals(f, st, rng, s2.BATCH), {}))
                rows.append(dict(method="C1", seed=seed, time_s=time.perf_counter() - t0, **{k: v for k, v in info.items() if k != "moves"}, **k5.row_metrics(f, st, res, held)))
            for r in rows:
                out.write(json.dumps(dict(load=L, frame=idx, **r), default=s2.default) + "\n")
            out.flush()
            print(f"L{L} f{idx} calls={llm.calls} fails={llm.fails} cost={llm.cost:.3f}", flush=True)
            if llm.calls >= 20 and llm.fails / llm.calls > R.MAX_FAIL:
                print("aborted: too many failed calls")
                return
    json.dump(dict(calls=llm.calls, failed_calls=llm.fails, cost_usd=llm.cost, models=sorted(llm.seen["models"]), providers=sorted(llm.seen["providers"])),
              open(HERE / "step6_d_meta.json", "w"), indent=1)


if __name__ == "__main__":
    main()
