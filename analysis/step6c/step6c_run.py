"""Step 6c: repeats 2 and 3 of the step-5b arms L1 and L0 (plan: step6c_plan.md).
The step-5b code is imported and run unchanged; only each module's output folder (HERE) and the remaining call/USD caps are set.
Single (main) process; the key, URL, model and provider are read by step5b_run.LLM from the environment and never printed."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step5b"))

import step5b_run as R  # noqa: E402
import step5b_l0 as L0  # noqa: E402

CAP_CALLS, CAP_USD = 1000, 3.0
_orig_apply = L0.apply_actions


def guarded_apply(alloc, actions, p_i, p_u):
    """Deviation 4 (step6c_deviations.md): the authors' apply_actions can return an allocation that cannot be turned into a state
    (e.g. an action with to_uav = null creates a UAV-less key). Then this frame keeps the DRL allocation, as for an API error."""
    import copy
    a0, pi0, pu0 = copy.deepcopy(alloc), copy.deepcopy(p_i), copy.deepcopy(p_u)
    out = _orig_apply(alloc, actions, p_i, p_u)
    try:
        R.s2.state_from_raw(dict(detailed_allocation=out[0], power_matrix=dict(V2I_power_dBm=list(map(float, out[1])), V2U_power_dBm=[list(map(float, r)) if hasattr(r, "__iter__") else float(r) for r in out[2]])))
        return out
    except Exception as e:  # noqa: BLE001
        with open(L0.HERE / "step6c_l0_invalid.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(n_actions=len(actions), error=type(e).__name__)) + chr(10))
        return a0, pi0, pu0


L0.apply_actions = guarded_apply


def used():
    n, usd = 0, 0.0
    for p in HERE.glob("rep*/**/*calls.jsonl"):
        for x in open(p, encoding="utf-8"):
            r = json.loads(x)
            n += 1
            usd += r.get("cost_usd") or 0.0
    return n, usd


def set_caps():
    n, usd = used()
    R.CAP_CALLS, R.CAP_USD = CAP_CALLS - n, CAP_USD - usd
    print(f"budget used: calls={n} usd={usd:.3f}", flush=True)


def main():
    for rep in sys.argv[1:] or ("2", "3"):
        d = HERE / f"rep{rep}"
        d.mkdir(exist_ok=True)
        R.HERE = L0.HERE = d
        set_caps()
        m = d / "step5b_meta.json"
        if m.exists() and json.load(open(m))["aborted"] is None:
            print(f"== rep {rep} L1 already complete, skipped", flush=True)
        else:
            print(f"== rep {rep} L1", flush=True)
            R.main()
        set_caps()
        if (d / "step5b_l0_meta.json").exists():
            print(f"== rep {rep} L0 already complete, skipped", flush=True)
            continue
        print(f"== rep {rep} L0", flush=True)
        try:
            L0.main()
        except RuntimeError as e:
            print("L0 stopped:", e, flush=True)
    set_caps()


if __name__ == "__main__":
    main()
