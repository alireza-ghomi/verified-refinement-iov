"""Step 6b Part E (optional): rate-model sensitivity on the 10 test seeds. Two variants of the ergodic rate (decision and held-out):
split = transmit power split equally over the link's RBs; cap = spectral efficiency capped at 7.4 bit/s/Hz per RB.
The DDPG start was trained under the original rate model and is not retrained. Parallel: the 1-s cut of M5O3 is approximate here."""
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step6"))

import numpy as np  # noqa: E402

import step6b_common as b6  # noqa: E402

c, s2, g4, k5, k6 = b6.c, b6.s2, b6.g4, b6.k5, b6.k6
CH = json.load(open(HERE / "step6b_choice.json", encoding="utf-8"))
CAP = 7.4
MODE = {"m": None}


def capacity(snr_db, ff, sign, n):
    snr = np.asarray(snr_db)
    if MODE["m"] == "split":
        snr = snr - 10 * np.log10(np.maximum(n, 1))
    lin = 10 ** ((snr[..., None] - sign * ff) / 10)
    cap = np.log2(1 + lin)
    if MODE["m"] == "cap":
        cap = np.minimum(cap, CAP)
    return cap.mean(axis=-1)


def erg_rates(f, st, channel):
    ri, ru = np.zeros(f.n), np.zeros((f.n, s2.N_UAV))
    ki = [k for k, s in st.alloc.items() if k[0] == "i" and s]
    ku = [k for k, s in st.alloc.items() if k[0] == "u" and s]
    if ki:
        v = np.array([k[1] for k in ki])
        n = np.array([len(st.alloc[k]) for k in ki])
        snr = st.p_i[v] + c.GAIN_V2I - f.abs[v] - (c.NOISE_V2I + c.N_DB_180)
        ri[v] = n * c.RB_HZ * capacity(snr, channel.ray, channel.sign, n) / 1e6 / s2.N_TIMESLOTS
    if ku:
        v = np.array([k[1] for k in ku])
        u = np.array([k[2] for k in ku])
        n = np.array([len(st.alloc[k]) for k in ku])
        snr = st.p_u[v] + c.GAIN_V2U - f.path[v, u] - (c.NOISE_V2U + c.N_DB_180)
        ru[v, u] = n * c.RB_HZ * capacity(snr, channel.ric, channel.sign, n) / 1e6 / s2.N_TIMESLOTS
    return ri, ru


c.erg_rates = erg_rates


def work(task):
    import step6_test as T6
    import step6_train as T
    import pickle
    seed, L, mode = task
    s2._block_network()
    MODE["m"] = mode
    eps = pickle.load(open(T.DATA / f"al_ep_s{seed}_L{L}.pkl", "rb"))
    rows, q = [], None
    for slot, (raw0, stt) in enumerate(eps):
        raw = T.Bm.allocate(raw0, stt)
        idx = 1000 * seed + slot

        def fresh():
            t0 = time.perf_counter()
            f = k5.frame_of(L, idx, raw)
            f.t0 = t0
            return f, s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)

        def add(name, f, st, res, held):
            rows.append(dict(seed=seed, load=L, slot=slot, variant=mode, method=name, **k5.row_metrics(f, st, res, held)))
        f, s0, dec, held = fresh()
        ri, ru = c.compute_rates(f, s0, dec)
        r0 = g4.o0(f, s0, ri, ru, np.zeros(f.n))
        add("O0", f, s0, r0, held)
        f, s0, dec, held = fresh()
        add("O3", f, s0, k6.o3plus(f, s0, dec, "O3"), held)
        f, s0, dec, held = fresh()
        if q is None:
            q = k6.initial_queues(f)
        res, qb, qu, _ = b6.dpp_terms(f, s0, dec, CH["V_eff"], *q)
        q = (qb, qu)
        add("B1'", f, s0, res, held)
        f, s0, dec, held = fresh()
        ri, ru = c.compute_rates(f, s0, dec)
        add("B2'", f, s0, b6.greedy_exact(f, s0, dec, g4.o0(f, s0, ri, ru, np.zeros(f.n)), 0.1), held)
        f, s0, dec, held = fresh()
        st, res = T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
        add("M5O3@1s", f, st, res, held)
    return rows


def main():
    tasks = [(s, L, m) for m in ("split", "cap") for s in range(10) for L in s2.LOADS]
    with ProcessPoolExecutor(max_workers=7) as pool, open(HERE / "step6b_e_rows.jsonl", "w", encoding="utf-8") as fh:
        for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), 1):
            for r in fut.result():
                fh.write(json.dumps(r, default=s2.default) + "\n")
            fh.flush()
            if n % 10 == 0:
                print(n, len(tasks), flush=True)


if __name__ == "__main__":
    main()
