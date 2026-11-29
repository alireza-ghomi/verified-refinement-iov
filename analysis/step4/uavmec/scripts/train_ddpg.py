"""Train the DDPG resource-allocation agent (the paper's initial scheduler) for one spectrum
mode. Reward = -J(A_drl): computed from the DRL action only (reward decoupling).
Each slot is an independent decision (tasks do not carry over), so the critic regresses
the immediate reward (discount 0)."""
import os, sys, glob, pickle, time, json
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc, equal_alloc
from uavmec.evaluate import evaluate
from uavmec.ddpg import SharedDDPG, vehicle_features

ROOT = os.path.join(os.path.dirname(__file__), "..")


def load_states(seeds):
    S = []
    for s in seeds:
        for f in sorted(glob.glob(os.path.join(ROOT, "data", f"ep_s{s}_L*.pkl"))):
            S += pickle.load(open(f, "rb"))
    return S


def main_authors_like(steps=10000, seed=0):
    """Same training loop for the 'authors_like' mode. The reward uses the authors' own pipeline
    (rates -> their LP -> their FIFO evaluator, fresh fading), loaded from analysis/step2."""
    from uavmec import authors_like as AL
    sys.path.insert(0, os.path.join(ROOT, "..", "..", "step2"))
    import step2_run as s2
    s2._block_network()
    cfg = Config(spectrum="authors_like")

    def load_al(seeds):
        S = []
        for s in seeds:
            for f in sorted(glob.glob(os.path.join(ROOT, "data", f"al_ep_s{s}_L*.pkl"))):
                L = int(f.split("_L")[1].split(".")[0])
                S += [(L, i, raw, st) for i, (raw, st) in enumerate(pickle.load(open(f, "rb")))]
        return S

    def J_of(a, item):
        L, i, raw, st = item
        alloc, power = AL.action_to_alloc(a, raw, cfg)
        fr = s2.Frame(L, i, dict(raw, detailed_allocation=alloc, power_matrix=power), None)
        return s2.evaluate(fr, s2.state_from_raw(dict(raw, detailed_allocation=alloc, power_matrix=power)), fr.true)["J"]

    train = load_al(range(100, 106))
    val = load_al([106, 107])[::4]
    rng = np.random.default_rng(seed)
    agent = SharedDDPG(8, 4, seed=seed)
    base = np.mean([J_of(np.full((cfg.M, 4), 0.5), v) for v in val])
    log, best = [], np.inf
    t0 = time.time()
    path = os.path.join(ROOT, "models", "ddpg_authors_like.npz")
    for k in range(steps + 1):
        item = train[rng.integers(len(train))]
        F = vehicle_features(item[3], cfg)
        noise = max(0.05, 0.3 * (1 - k / (0.7 * steps)))
        a = agent.act(F, noise)
        agent.store(F, a, -J_of(a, item) / 50.0)
        agent.update()
        if k % 500 == 0:
            Jv = np.mean([J_of(agent.act(vehicle_features(v[3], cfg)), v) for v in val])
            log.append(dict(step=k, J_val=float(Jv), J_half=float(base), t=time.time() - t0))
            print("authors_like", log[-1], flush=True)
            if Jv < best:
                best = Jv
                agent.save(path)
    json.dump(log, open(os.path.join(ROOT, "models", "train_log_authors_like.json"), "w"), indent=1)


def main(mode, steps=10000, seed=0):
    if mode == "authors_like":
        return main_authors_like(steps, seed)
    cfg = Config(spectrum=mode)
    train = load_states(range(100, 106))
    val = load_states([106, 107])[::4]
    rng = np.random.default_rng(seed)
    agent = SharedDDPG(8, 4, seed=seed)
    base = np.mean([evaluate(equal_alloc(st, cfg), st, cfg)["J"] for st in val])
    log, best = [], np.inf
    t0 = time.time()
    path = os.path.join(ROOT, "models", f"ddpg_{mode}.npz")
    for k in range(steps + 1):
        st = train[rng.integers(len(train))]
        F = vehicle_features(st, cfg)
        noise = max(0.05, 0.3 * (1 - k / (0.7 * steps)))
        a = agent.act(F, noise)
        J = evaluate(action_to_alloc(a, st, cfg), st, cfg)["J"]
        agent.store(F, a, -J / 50.0)
        agent.update()
        if k % 500 == 0:
            Jv = np.mean([evaluate(action_to_alloc(agent.act(vehicle_features(v, cfg)), v, cfg), v, cfg)["J"]
                          for v in val])
            log.append(dict(step=k, J_val=float(Jv), J_equal=float(base), t=time.time() - t0))
            print(mode, log[-1], flush=True)
            if Jv < best:          # keep the best validation checkpoint
                best = Jv
                agent.save(path)
    json.dump(log, open(os.path.join(ROOT, "models", f"train_log_{mode}.json"), "w"), indent=1)


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10000)
