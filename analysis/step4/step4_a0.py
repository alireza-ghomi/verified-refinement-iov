"""Step 4 A0: why does removing RBs (least-damage, no helpers) raise success? Diagnosis on the authors' 100 frames.

M0 and M0+removal-only (k=2, 4) are computed exactly as in step 3 (LS decision, E_erg, LP ranking of removals).
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step4_common as g4  # noqa: E402

c, s2, r3 = g4.c, g4.s2, g4.r3
_cache = {}


def process(load, idx, before):
    f = s2.Frame(load, idx, before[idx], None)
    s0 = s2.state_from_raw(before[idx])
    dec = c.ErgChannel(f, +1)
    pos = np.array(before[idx]["veh_positions"], dtype=float)
    ctx = c.V2VContext(f, pos, dec)
    r0 = s2.evaluate(f, s0, dec)
    d0 = g4.diagnose(f, s0, r0)
    rows = [dict(load=load, frame=idx, name="M0", **g4.metrics(r0), diag=d0)]
    ld, _ = r3.least_damage(f, ctx, dec, s0, 4)
    rbs_info = []
    for r in ld:
        holders = [k for k, s in s0.alloc.items() if any(x[1] == r for x in s)]
        for k in holders:
            server = "BS" if k[0] == "i" else f"UAV{k[2]}"
            rbs_info.append(dict(rb=r, link="V2I" if k[0] == "i" else "V2U", veh=k[1], server=server,
                                 server_util=d0["servers"][server]["util"], veh_failed=bool(r0["delay"][k[1]] > s2.DEADLINE),
                                 veh_delay=float(r0["delay"][k[1]]), link_rbs=len(s0.alloc[k])))
    for k in (2, 4):
        st = c.remove_rbs(s0, ld[:k])
        res = c.evaluate_v2v(f, st, dec, ctx, [], [], "lp")
        res["frac"] = (*res["g"], res["h"])
        rows.append(dict(load=load, frame=idx, name=f"removal-only|k{k}", **g4.metrics(res), diag=g4.diagnose(f, st, res),
                         removed=ld[:k], removed_info=[x for x in rbs_info if x["rb"] in ld[:k]]))
    return rows


def work(task):
    load, idx = task
    s2._block_network()
    if _cache.get("load") != load:
        _cache.clear()
        _cache["load"] = load
        _cache["before"] = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{load}.json", encoding="utf-8"))
    return process(load, idx, _cache["before"])


def boot_ci(per_load):
    """Circular block bootstrap (block 5) within load, as in steps 2-3."""
    rng = np.random.default_rng(4000)
    totals, cnt = np.zeros(10000), 0
    for arr in per_load:
        arr = np.asarray(arr)
        starts = rng.integers(0, len(arr), size=(10000, 4))
        for off in range(5):
            totals += arr[(starts + off) % len(arr)].sum(axis=1)
        cnt += 20
    m = totals / cnt
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    tasks = [(L, i) for L in s2.LOADS for i in range(s2.N_FRAMES)]
    rows = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for fut in as_completed([pool.submit(work, t) for t in tasks]):
            rows += fut.result()
    rows.sort(key=lambda r: (r["load"], r["frame"], r["name"]))
    with open(HERE / "step4_a0_rows.json", "w", encoding="utf-8") as fh:
        json.dump(rows, fh, default=s2.default)

    by = {}
    for r in rows:
        by.setdefault(r["name"], {})[(r["load"], r["frame"])] = r
    keys = sorted(by["M0"])
    out = {}
    for name in by:
        rs = [by[name][k] for k in keys]
        terms = {t: sum(r["diag"]["terms"][t] for r in rs) for t in ("local", "tx", "queue", "server_compute")}
        n_fail = sum(terms.values())
        out[name] = dict(
            success=float(np.mean([r["success_loaded"] for r in rs]) * 100), failed=float(np.mean([r["failed"] for r in rs])),
            offloaded_mb=float(np.mean([r["diag"]["offloaded_mb"] for r in rs])), total_wait_s=float(np.mean([r["diag"]["total_wait"] for r in rs])),
            bs=dict(bits_mb=float(np.mean([r["diag"]["servers"]["BS"]["bits_mb"] for r in rs])), util=float(np.mean([r["diag"]["servers"]["BS"]["util"] for r in rs])),
                    wait_mean=float(np.mean([r["diag"]["servers"]["BS"]["wait_mean"] for r in rs])), wait_max=float(np.mean([r["diag"]["servers"]["BS"]["wait_max"] for r in rs]))),
            uav=dict(bits_mb=float(np.mean([np.mean([r["diag"]["servers"][f"UAV{u}"]["bits_mb"] for u in range(5)]) for r in rs])),
                     util=float(np.mean([np.mean([r["diag"]["servers"][f"UAV{u}"]["util"] for u in range(5)]) for r in rs])),
                     util_max=float(np.mean([r["diag"]["uav_util_max"] for r in rs])),
                     wait_mean=float(np.mean([np.mean([r["diag"]["servers"][f"UAV{u}"]["wait_mean"] for u in range(5)]) for r in rs])),
                     wait_max=float(np.mean([max(r["diag"]["servers"][f"UAV{u}"]["wait_max"] for u in range(5)) for r in rs]))),
            fail_terms={t: v / n_fail if n_fail else 0.0 for t, v in terms.items()}, fail_terms_count=terms,
        )
        if name != "M0":
            for metric, get in (("success_pp", lambda r: r["success_loaded"] * 100), ("total_wait", lambda r: r["diag"]["total_wait"]),
                                ("offloaded_mb", lambda r: r["diag"]["offloaded_mb"]), ("bs_util", lambda r: r["diag"]["bs_util"]),
                                ("uav_util_max", lambda r: r["diag"]["uav_util_max"])):
                d = [[get(by[name][(L, i)]) - get(by["M0"][(L, i)]) for i in range(20)] for L in s2.LOADS]
                lo, hi = boot_ci(d)
                out[name][f"d_{metric}"] = dict(mean=float(np.mean(d)), ci_lo=lo, ci_hi=hi)
            infos = [x for r in rs for x in r["removed_info"]]
            out[name]["removed_rbs"] = dict(
                holders=len(infos), share_v2u=float(np.mean([x["link"] == "V2U" for x in infos])),
                share_holder_failed=float(np.mean([x["veh_failed"] for x in infos])),
                mean_server_util=float(np.mean([x["server_util"] for x in infos])),
                mean_holder_delay=float(np.mean([x["veh_delay"] for x in infos])), mean_link_rbs=float(np.mean([x["link_rbs"] for x in infos])),
                unused_rb_share=float(np.mean([len([x for x in r["removed_info"]]) == 0 for r in rs])))
    rem = out["removal-only|k4"]
    s1 = out["M0"]["fail_terms"]["queue"] >= 0.25
    s2_ok = rem["d_total_wait"]["ci_hi"] < 0
    s3_ok = rem["d_offloaded_mb"]["ci_hi"] < 0
    out["rule"] = dict(S1=s1, S2=s2_ok, S3=s3_ok, verdict="supported" if s2_ok and s3_ok else "partly" if s2_ok else "not supported")
    with open(HERE / "step4_a0.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
