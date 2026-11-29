"""Post-hoc check, added after the first results (logged as such in step3_summary.md). Not part of the pre-registered verdicts.

In the main runs the verifier and the final evaluation share the same K=200 draws, so a gain can be partly fitted to them.
Here decisions stay on K=200 and the final states are scored on independent draws (K=20000, seed 3001) and on E_auth.
It also scores least-damage RB removal alone, with no helpers, to separate the removal search from the V2V gain.
"""
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step3_common as c  # noqa: E402
import step3_run as r3  # noqa: E402

s2 = c.s2
CELLS = [(150, 2, "random"), (150, 4, "least-damage"), (150, 2, "least-damage")]
_cache = {}


def score(f, st, solver, active, removed, pos):
    """The same final state on each scoring channel."""
    out = {}
    for name, ch in (("K20000", c.ErgChannel(f, +1, r3.BIG_DRAWS)), ("E_auth", f.true)):
        ctx = c.V2VContext(f, pos, ch)
        if removed:
            res = c.evaluate_v2v(f, c.remove_rbs(st, removed), ch, ctx, active, removed, solver)
        else:
            res = s2.evaluate(f, st, ch, solver)
        out[name] = {k: res[k] for k in ("success_loaded", "failed", "J", "total_delay", "energy")}
    return out


def process(load, idx, before):
    f = s2.Frame(load, idx, before[idx], None)
    s0 = s2.state_from_raw(before[idx])
    dec = c.ErgChannel(f, +1)
    pos = np.array(before[idx]["veh_positions"], dtype=float)
    direction, speed = c.infer_mobility(before, idx)
    ctx = c.V2VContext(f, pos, dec)
    r0 = s2.evaluate(f, s0, dec)
    st5, r5, solver5, _ = r3.run_m5(f, s0, s0, r0, dec, 30, False)
    rows = []

    def add(name, sample, st, solver, active, removed, seed=None, info=None):
        rows.append(dict(load=load, frame=idx, name=name, seed=seed, sample=sample, n_active=len(active),
                         **(info or {}), holdout=score(f, st, solver, active, removed, pos)))

    add("M0", {k: r0[k] for k in ("success_loaded", "failed", "J")}, s0, "lp", [], [])
    add("M5_B30", {k: r5[k] for k in ("success_loaded", "failed", "J")}, st5, solver5, [], [])
    for base, st0, res0, solver in (("M0+V2V", s0, r0, "lp"), ("M5_B30+V2V", st5, r5, solver5)):
        ld, _ = r3.least_damage(f, ctx, dec, st0, 4)
        for k in (2, 4):
            res = c.evaluate_v2v(f, c.remove_rbs(st0, ld[:k]), dec, ctx, [], [], "lp")
            add(f"{base.split('+')[0]}+removal-only|k{k}", {m: res[m] for m in ("success_loaded", "failed", "J")}, st0, "lp", [], ld[:k])
        pairs = c.match_helpers(f.d, pos, direction, speed, r0["delay"], 150)
        for R, k, rule in CELLS:
            seeds = range(r3.V2V_SEEDS) if rule == "random" else [None]
            for seed in seeds:
                removed = np.random.default_rng([load, idx, k, seed]).choice(s2.N_RB, size=k, replace=False).tolist() if rule == "random" else ld[:k]
                res, info = r3.run_v2v(f, ctx, dec, st0, res0, solver, pairs, removed)
                used = info["v2v_used"] == 1
                add(f"{base}|R{R}|k{k}|{rule}", {m: res[m] for m in ("success_loaded", "failed", "J")}, st0, solver,
                    info.get("active_pairs", []), removed if used else [], seed=seed, info=dict(v2v_used=info["v2v_used"]))
    return rows


def work(task):
    load, idx = task
    s2._block_network()
    if _cache.get("load") != load:
        _cache.clear()
        _cache["load"] = load
        _cache["before"] = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{load}.json", encoding="utf-8"))
    return process(load, idx, _cache["before"])


def main():
    out_path = HERE / "step3_holdout.jsonl"
    tasks = [(L, i) for L in s2.LOADS for i in range(s2.N_FRAMES)]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=6) as pool, open(out_path, "w", encoding="utf-8") as out:
        for n, fut in enumerate(as_completed([pool.submit(work, t) for t in tasks]), start=1):
            for r in fut.result():
                out.write(json.dumps(r, default=s2.default) + "\n")
            if n % 20 == 0:
                print(n, f"{time.perf_counter() - t0:.0f}s", flush=True)
    rows = [json.loads(line) for line in open(out_path, encoding="utf-8")]
    names = sorted({r["name"] for r in rows})
    per = {n: {} for n in names}
    for n in names:
        frames = {}
        for r in rows:
            if r["name"] == n:
                frames.setdefault((r["load"], r["frame"]), []).append(r)
        per[n] = frames

    def val(n, key, get):
        return np.mean([get(x) for x in per[n][key]])

    summary = {}
    for n in names:
        keys = sorted(per[n])
        base = "M5_B30" if n.startswith("M5_B30+") else "M0"
        entry = {}
        for tag, get in (("sample", lambda x: x["sample"]["success_loaded"]), ("K20000", lambda x: x["holdout"]["K20000"]["success_loaded"]),
                         ("E_auth", lambda x: x["holdout"]["E_auth"]["success_loaded"])):
            a = np.array([val(n, k, get) for k in keys]) * 100
            b = np.array([val(base, k, get) for k in keys]) * 100
            d = a - b
            rng = np.random.default_rng(sum(map(ord, n + tag)))
            means = np.zeros(10000)
            cnt = 0
            for L in s2.LOADS:
                arr = np.array([d[i] for i, k in enumerate(keys) if k[0] == L])
                starts = rng.integers(0, len(arr), size=(10000, 4))
                for off in range(5):
                    means += arr[(starts + off) % len(arr)].sum(axis=1)
                cnt += 20
            means /= cnt
            entry[tag] = dict(mean=float(a.mean()), diff_vs_base=float(d.mean()), ci_lo=float(np.percentile(means, 2.5)), ci_hi=float(np.percentile(means, 97.5)))
        entry["J_sample"] = float(np.mean([val(n, k, lambda x: x["sample"]["J"]) for k in keys]))
        entry["J_K20000"] = float(np.mean([val(n, k, lambda x: x["holdout"]["K20000"]["J"]) for k in keys]))
        entry["v2v_used"] = float(np.mean([val(n, k, lambda x: x.get("v2v_used", 0)) for k in keys]))
        summary[n] = entry
    with open(HERE / "step3_holdout.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
    for n, e in summary.items():
        print(f"{n:38} used={e['v2v_used']:.2f} J={e['J_sample']:.2f}/{e['J_K20000']:.2f} | " + " | ".join(
            f"{t}: {e[t]['mean']:.2f} ({e[t]['diff_vs_base']:+.2f} [{e[t]['ci_lo']:+.2f},{e[t]['ci_hi']:+.2f}])" for t in ("sample", "K20000", "E_auth")))


if __name__ == "__main__":
    main()
