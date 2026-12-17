"""Episodes with the predictive (2-step, constant-velocity) trajectory planner. Mobility,
tasks and channel draws are identical to data/ep_s*_L*.pkl (common random numbers)."""
import os, sys, pickle, itertools
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.env import Episode
from uavmec.coord import predictive_planner

OUT = os.path.join(os.path.dirname(__file__), "..", "data")


def job(args):
    seed, load = args
    path = os.path.join(OUT, f"epP_s{seed}_L{load}.pkl")
    if not os.path.exists(path):
        ep = Episode(Config(), seed, load, planner=predictive_planner)
        pickle.dump([ep.step() for _ in range(20)], open(path, "wb"))
    return path


if __name__ == "__main__":
    jobs = list(itertools.product(range(10), [30, 40, 50]))
    with Pool(2) as p:
        for i, _ in enumerate(p.imap_unordered(job, jobs)):
            print(i + 1, "/", len(jobs), flush=True)
