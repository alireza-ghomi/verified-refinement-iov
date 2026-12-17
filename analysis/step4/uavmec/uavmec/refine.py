"""Proposer-verifier refinement of a resource allocation.

A *proposer* (rule-based stand-in, noisy proposer emulating an unreliable LLM, or a real
LLM, see llm_proposer.py) suggests atomic edits (RB transfers, power updates).  Three
ways of using the proposals are implemented:

  unverified : apply the proposer's batch after the constraint check and keep it
               unconditionally (the scheme of the original paper);
  batch      : apply the batch, keep it only if J decreases, otherwise fall back to
               the DRL allocation  (1 extra evaluation per slot);
  greedy     : rounds of  propose -> evaluate every candidate -> accept the best
               candidate if it decreases J by more than delta  (accept-if-improve).

For batch and greedy, J(final) <= J(DRL) holds for every slot by construction
(Proposition 1 of our paper)."""
import time
import numpy as np
from .alloc import apply_action, link_rbs, w2dbm
from .evaluate import evaluate

POWER_LEVELS = (0.0, 5.0, 10.0, 15.0, 20.0, 23.0)


# proposers
class HeuristicProposer:
    """Rule-based macro-scheduler encoding the decision rules the paper gives the LLM:
    move RBs from surplus links (early finishers, or links carrying no traffic) to the
    bottleneck link of failed tasks, and boost the power of critical links."""
    name = "heuristic"

    def __init__(self, k=12, surplus_frac=0.6):
        self.k, self.surplus_frac = k, surplus_frac

    def summarize(self, a, ev, st, cfg):
        """Structured view of the slot -- the same information the LLM prompt receives."""
        act, T, g, D = ev["act"], ev["T"], ev["gamma"], st.D[ev["act"]]
        failed = [(int(act[i]), float(T[i])) for i in np.argsort(-T) if T[i] > cfg.t_max + 1e-9]
        donors = []  # (op, kind, m, slack, n_rb)
        for i, m in enumerate(act):
            for kind, frac, n in (("I", g[1][i], ev["nI"][i]), ("U", g[2][i], ev["nU"][i])):
                if n >= 1 and frac < 1e-6:                     # idle link: reclaim its RBs
                    donors.append(("reclaim", kind, int(m), 2.0 + cfg.t_max - T[i], int(n)))
                elif n >= 2 and T[i] < self.surplus_frac * cfg.t_max:   # surplus link
                    donors.append(("transfer", kind, int(m), cfg.t_max - T[i], int(n)))
        donors.sort(key=lambda d: -d[3])
        # UAVs with spare computing capacity
        spare = {}
        for u in range(st.gU.shape[1]):
            idx = st.assoc[act] == u
            spare[u] = cfg.cap_uav_bits - float((g[2][idx] * D[idx]).sum())
        bs_spare = cfg.cap_bs_bits - float((g[1] * D).sum())
        return failed, donors, spare, bs_spare

    def propose(self, a, ev, st, cfg, history=()):
        failed, donors, spare, bs_spare = self.summarize(a, ev, st, cfg)
        act, T = ev["act"], ev["T"]
        act_idx = {int(m): i for i, m in enumerate(act)}
        cands = []

        def give(kind, m):
            for d in donors[:4]:
                if (d[1], d[2]) != (kind, m):
                    cands.append((d[0], d[1], d[2], kind, int(m)))
            cands.append(("transfer", "free", -1, kind, int(m)))

        # rule 1: failed tasks -- feed the path that can still absorb load, bottleneck first
        for m, Tm in failed:
            i = act_idx[m]
            order = ["I", "U"] if ev["finI"][i] >= ev["finU"][i] else ["U", "I"]
            for kind in order:
                if kind == "U" and (st.assoc[m] < 0 or spare[st.assoc[m]] <= 1e4):
                    continue
                if kind == "I" and bs_spare <= 1e4 and ev["nI"][i] > 0:
                    continue
                give(kind, m)
                P = a.PI[m] if kind == "I" else a.PU[m]
                if w2dbm(P) < cfg.p_max_dbm - 0.5:
                    cands.append(("power", kind, int(m), cfg.p_max_dbm))
        # rule 2: capacity unlock -- covered vehicles without a G2A RB whose UAV has spare
        # capacity; moving them to the UAV frees BS capacity for uncovered failed tasks
        if failed:
            unlock = [(st.D[m], int(m)) for i, m in enumerate(act)
                      if st.assoc[m] >= 0 and ev["nU"][i] == 0 and spare[st.assoc[m]] > 2.5e5]
            for _, m in sorted(unlock, reverse=True)[:3]:
                give("U", m)
        # in the reuse mode lowering the power of strong surplus G2A users reduces interference
        if cfg.spectrum == "reuse" and failed:
            for d in donors[:6]:
                if d[1] == "U" and d[0] == "transfer":
                    cands.append(("power", "U", d[2], max(cfg.p_min_dbm, w2dbm(a.PU[d[2]]) - 6)))
        seen, out = set(), []
        for c in cands:
            if c not in seen:
                seen.add(c); out.append(c)
        return out[: self.k]


class NoisyProposer:
    """Wraps a proposer; each action is replaced by a uniformly random (syntactically
    valid) action with probability eps.  Emulates hallucinated / unreliable LLM output."""

    def __init__(self, base, eps, seed=0):
        self.base, self.eps = base, eps
        self.rng = np.random.default_rng(seed)
        self.name = f"noisy{eps:.2f}"

    def _random_action(self, st, cfg):
        act = np.where(st.D > 0)[0]
        r = self.rng
        if r.random() < 0.5:
            m = int(r.choice(act))
            kind = "U" if (st.assoc[m] >= 0 and r.random() < 0.5) else "I"
            return ("power", kind, m, float(r.choice(POWER_LEVELS)))
        sm, dm = int(r.choice(act)), int(r.choice(act))
        sk = "U" if (st.assoc[sm] >= 0 and r.random() < 0.5) else "I"
        dk = "U" if (st.assoc[dm] >= 0 and r.random() < 0.5) else "I"
        return (("transfer", "reclaim")[int(r.random() < 0.5)], sk, sm, dk, dm)

    def propose(self, a, ev, st, cfg, history=()):
        out = []
        for c in self.base.propose(a, ev, st, cfg, history):
            out.append(self._random_action(st, cfg) if self.rng.random() < self.eps else c)
        return out


# refinement schemes
def _apply_batch(a, actions, st, cfg):
    """Apply actions sequentially, skipping those rejected by the constraint checker.
    One action per (target link) as an LLM would output one decision per failed task."""
    b, n_ok = a, 0
    for c in actions:
        nb = apply_action(b, c, st, cfg)
        if nb is not None:
            b, n_ok = nb, n_ok + 1
    return b, n_ok


def _batch_from_candidates(cands, max_actions=8):
    """Turn a ranked candidate list into the single decision list an LLM would emit:
    at most one transfer and one power update per target vehicle."""
    used, out = set(), []
    for c in cands:
        is_tr = c[0] in ("transfer", "reclaim")
        key = ("tr" if is_tr else "pw", c[3] if is_tr else c[1], c[4] if is_tr else c[2])
        if key in used:
            continue
        used.add(key); out.append(c)
        if len(out) >= max_actions:
            break
    return out


def _better(new, cur, delta, order):
    """Acceptance test. order='J': J decreases by more than delta.
    order='lex': fewer failed tasks, or equal failures and J decreases by more than delta
    (a well-founded order, so Propositions 1-2 carry over)."""
    if order == "lex":
        if new["n_fail"] != cur["n_fail"]:
            return new["n_fail"] < cur["n_fail"]
    return new["J"] < cur["J"] - delta


def refine(a0, st, cfg, proposer, scheme="greedy", rounds=6, budget=60, delta=1e-6, ev0=None,
           order="J"):
    t0 = time.time()
    ev = ev0 or evaluate(a0, st, cfg)
    J0 = ev["J"]
    n_eval, n_prop_calls, accepted = 0, 0, 0
    if scheme == "none" or ev["n_fail"] == 0:
        return a0, ev, dict(J0=J0, n_eval=0, n_calls=0, accepted=0, t=time.time() - t0)

    if scheme in ("unverified", "batch"):
        cands = proposer.propose(a0, ev, st, cfg)
        n_prop_calls = 1
        b, n_ok = _apply_batch(a0, _batch_from_candidates(cands), st, cfg)
        evb = evaluate(b, st, cfg); n_eval = 1
        if scheme == "unverified" or _better(evb, ev, delta, order):
            a, ev, accepted = b, evb, n_ok
        else:
            a = a0
        return a, ev, dict(J0=J0, n_eval=n_eval, n_calls=n_prop_calls, accepted=accepted,
                           t=time.time() - t0)

    # greedy accept-if-improve
    a, history = a0, []
    for _ in range(rounds):
        if ev["n_fail"] == 0 or n_eval >= budget:
            break
        cands = proposer.propose(a, ev, st, cfg, history)
        n_prop_calls += 1
        best = None
        for c in cands:
            if n_eval >= budget:
                break
            b = apply_action(a, c, st, cfg)
            if b is None:
                history.append((c, "invalid")); continue
            evb = evaluate(b, st, cfg); n_eval += 1
            history.append((c, evb["J"] - ev["J"]))
            if _better(evb, ev, delta, order) and (best is None or _better(evb, best[1], 0.0, order)):
                best = (b, evb)
        if best is None:
            break
        a, ev = best
        accepted += 1
    return a, ev, dict(J0=J0, n_eval=n_eval, n_calls=n_prop_calls, accepted=accepted,
                       t=time.time() - t0)
