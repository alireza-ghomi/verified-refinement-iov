"""Pre-generate slot states (mobility, tasks, SOCP trajectories, channels) so that every
resource-allocation method is evaluated on exactly the same realisations."""
import os, sys, pickle, itertools
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.env import make_episode

OUT = os.path.join(os.path.dirname(__file__), "..", "data")
LOADS = [30, 35, 40, 45, 50]
TEST_SEEDS = list(range(10))
TRAIN_SEEDS = list(range(100, 108))
N_SLOTS = 20


def job(args):
    seed, load, mode = args
    if mode == "authors_like":
        # frames in the authors' JSON layout, plus the SlotState the DDPG features need
        from uavmec import authors_like
        path = os.path.join(OUT, f"al_ep_s{seed}_L{load}.pkl")
        if not os.path.exists(path):
            eps = authors_like.make_episode(Config(spectrum="authors_like"), seed, load, N_SLOTS)
            with open(path, "wb") as f:
                pickle.dump(eps, f)
        return path
    path = os.path.join(OUT, f"ep_s{seed}_L{load}.pkl")
    if not os.path.exists(path):
        eps = make_episode(Config(), seed, load, N_SLOTS)
        with open(path, "wb") as f:
            pickle.dump(eps, f)
    return path


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else "native"
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    jobs = [(s, L, mode) for s, L in itertools.product(TEST_SEEDS + TRAIN_SEEDS, LOADS)]
    with Pool(workers) as p:
        for i, _ in enumerate(p.imap_unordered(job, jobs)):
            pass
    print("generated", len(jobs), "episodes")
