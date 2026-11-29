"""Evaluate a real LLM as proposer (requires LLM_BASE_URL / LLM_API_KEY / LLM_MODEL).
Writes results/llm_<model>_<mode>_<scheme>.json with per-slot objective values, number of
LLM calls, call latencies and token counts, next to the DDPG and rule-based results."""
import os, sys, json, argparse, pickle, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc
from uavmec.evaluate import evaluate
from uavmec.ddpg import SharedDDPG, vehicle_features
from uavmec.refine import refine, HeuristicProposer
from uavmec.llm_proposer import LLMProposer

ROOT = os.path.join(os.path.dirname(__file__), "..")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="reuse", choices=["orthogonal", "reuse"])
    ap.add_argument("--load", type=int, default=45)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--slots", type=int, default=10)
    ap.add_argument("--scheme", default="greedy", choices=["unverified", "batch", "greedy"])
    ap.add_argument("--rounds", type=int, default=4)
    args = ap.parse_args()
    cfg = Config(spectrum=args.mode)
    ag = SharedDDPG(8, 4); ag.load(os.path.join(ROOT, "models", f"ddpg_{args.mode}.npz"))
    llm = LLMProposer()
    rows = []
    for seed in args.seeds:
        eps = pickle.load(open(os.path.join(ROOT, "data", f"ep_s{seed}_L{args.load}.pkl"), "rb"))
        for k, st in enumerate(eps[: args.slots]):
            a_d = action_to_alloc(ag.act(vehicle_features(st, cfg)), st, cfg)
            ev_d = evaluate(a_d, st, cfg)
            n_log = len(llm.log)
            _, ev_l, info_l = refine(a_d, st, cfg, llm, args.scheme, rounds=args.rounds, ev0=ev_d)
            _, ev_h, info_h = refine(a_d, st, cfg, HeuristicProposer(), args.scheme, ev0=ev_d)
            calls = llm.log[n_log:]
            rows.append(dict(seed=seed, slot=k, J_ddpg=ev_d["J"], succ_ddpg=ev_d["success"],
                             J_llm=ev_l["J"], succ_llm=ev_l["success"], J_rule=ev_h["J"], succ_rule=ev_h["success"],
                             llm_calls=len(calls), llm_latency=[c[0] for c in calls],
                             prompt_tokens=[c[1] for c in calls], completion_tokens=[c[2] for c in calls],
                             reasons=[c[3] for c in calls], n_eval=info_l["n_eval"]))
            print(seed, k, f"DDPG {ev_d['J']:.2f}  LLM {ev_l['J']:.2f}  rule {ev_h['J']:.2f}  calls {len(calls)}", flush=True)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    out = os.path.join(ROOT, "results", f"llm_{llm.model.replace('/', '_')}_{args.mode}_{args.scheme}.json")
    json.dump(rows, open(out, "w"), indent=1)
    lat = [x for r in rows for x in r["llm_latency"] if x is not None]
    print("mean J  DDPG %.3f  LLM %.3f  rule %.3f" % tuple(np.mean([r[k] for r in rows]) for k in ("J_ddpg", "J_llm", "J_rule")))
    if lat:
        print("LLM latency per call: median %.2fs, p95 %.2fs" % (np.median(lat), np.percentile(lat, 95)))
    print("saved", out)
