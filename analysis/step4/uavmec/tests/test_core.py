"""Basic correctness tests: run with  python3 -m pytest tests  or  python3 tests/test_core.py"""
import os, sys, pickle
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.env import make_episode
from uavmec.alloc import equal_alloc, action_to_alloc, is_valid, apply_action, rates
from uavmec.evaluate import evaluate
from uavmec.refine import refine, HeuristicProposer, NoisyProposer
from uavmec.llm_proposer import parse_actions

EPS = make_episode(Config(), 7, 45, 4)


def test_alloc_valid_both_modes():
    for mode in ("orthogonal", "reuse"):
        cfg = Config(spectrum=mode)
        rng = np.random.default_rng(0)
        for st in EPS:
            for _ in range(5):
                a = action_to_alloc(rng.random((cfg.M, 4)), st, cfg)
                assert is_valid(a, st, cfg)


def test_interference_only_in_reuse():
    st = EPS[-1]
    cfg = Config(spectrum="reuse")
    a = equal_alloc(st, cfg)
    RI, RU, _, _ = rates(a, st, cfg)
    # raising one G2A user's power cannot increase the rate of users in other cells
    m = int(np.where((st.assoc >= 0) & (RU > 0))[0][0])
    b = apply_action(a, ("power", "U", m, cfg.p_max_dbm), st, cfg)
    b.PU[m] = cfg.p_max_w
    a.PU[m] = cfg.p_min_w
    _, RUa, _, _ = rates(a, st, cfg)
    _, RUb, _, _ = rates(b, st, cfg)
    other = (st.assoc >= 0) & (st.assoc != st.assoc[m]) & (RUa > 0)
    assert (RUb[other] <= RUa[other] + 1e-6).all()
    assert (RUb[other] < RUa[other] - 1e-9).any()


def test_verifier_never_worse_than_base():
    """Proposition 1, empirically: J(final) <= J(base) for batch and greedy, any proposer."""
    for mode in ("orthogonal", "reuse"):
        cfg = Config(spectrum=mode)
        for st in EPS:
            a0 = equal_alloc(st, cfg)
            ev0 = evaluate(a0, st, cfg)
            for eps in (0.0, 0.5, 1.0):
                P = NoisyProposer(HeuristicProposer(), eps, seed=3)
                for sch in ("batch", "greedy"):
                    _, ev, info = refine(a0, st, cfg, P, sch, ev0=ev0, budget=20)
                    assert ev["J"] <= ev0["J"] + 1e-9, (mode, eps, sch)


def test_evaluator_deterministic():
    cfg = Config()
    st = EPS[1]
    a = equal_alloc(st, cfg)
    assert evaluate(a, st, cfg)["J"] == evaluate(a.copy(), st, cfg)["J"]


def test_llm_parser():
    txt = '<think>blah</think>```json\n{"reason":"r","actions":[{"op":"reclaim","src_kind":"I","src":3,' \
          '"dst_kind":"U","dst":7},{"op":"power","kind":"U","veh":7,"dbm":23},{"op":"bogus"}]}```'
    acts, reason = parse_actions(txt)
    assert acts == [("reclaim", "I", 3, "U", 7), ("power", "U", 7, 23.0)] and reason == "r"


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
