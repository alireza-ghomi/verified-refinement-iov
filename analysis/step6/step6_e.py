"""Step 6 Part E: why R4 flipped on our simulator. Diagnosis only (no method is run, no tuning).

Compares channel statistics of the authors' frames with the authors_like test episodes (seeds 0-9), and splits the
step-3/step-4 gains of M5_B30 under fresh/E_auth vs LS/E_erg by load.
"""
import json
import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "step3"))
import numpy as np  # noqa: E402

import step3_common as c  # noqa: E402

s2 = c.s2
AN = HERE.parent
DATA = AN / "step4" / "uavmec" / "data"


def stats(frames):
    """frames: list of consecutive frame dicts (one episode)."""
    corr_ff, corr_abs, n_rb_i, n_rb_u, ff_spread, links = [], [], [], [], [], []
    for a, b in zip(frames[:-1], frames[1:]):
        corr_ff.append(np.corrcoef(np.ravel(a["v2i_fast_fading"]), np.ravel(b["v2i_fast_fading"]))[0, 1])
        corr_abs.append(np.corrcoef(a["v2i_abs"], b["v2i_abs"])[0, 1])
    for fr in frames:
        al = fr.get("detailed_allocation") or {"v2i": {}, "v2u": {}}
        n_rb_i += [len(s) for s in al["v2i"].values()]
        n_rb_u += [len(s) for d in al["v2u"].values() for s in d.values()]
        ff = np.array(fr["v2i_fast_fading"])
        ff_spread.append(float((ff.max(1) - ff.min(1)).mean()))
        d = np.array(fr["task_loads"])
        links.append(int((d > 0).sum() + ((d > 0) & (np.array(fr["v2u_connection_matrix"]).sum(1) > 0)).sum()))
    return dict(ff_corr=float(np.mean(corr_ff)), abs_corr=float(np.mean(corr_abs)),
                v2i_abs_mean=float(np.mean([np.mean(f["v2i_abs"]) for f in frames])), v2i_abs_sd=float(np.mean([np.std(f["v2i_abs"]) for f in frames])),
                v2u_pl_conn_mean=float(np.mean([np.mean(np.array(f["v2u_pathloss"])[np.array(f["v2u_connection_matrix"]) == 1]) for f in frames])),
                rbs_per_v2i_link=float(np.mean(n_rb_i)) if n_rb_i else None, rbs_per_v2u_link=float(np.mean(n_rb_u)) if n_rb_u else None,
                ff_spread_db=float(np.mean(ff_spread)), loaded_links=float(np.mean(links)))


sys.path.insert(0, str(AN / "step4"))
sys.path.insert(0, str(AN / "step4" / "uavmec"))
import step4_b as Bm  # noqa: E402

out = dict(authors={}, sim={}, gains={})
for L in s2.LOADS:
    out["authors"][L] = stats(json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8")))
    sims = []
    for seed in range(10):
        eps = pickle.load(open(DATA / f"al_ep_s{seed}_L{L}.pkl", "rb"))
        sims.append(stats([Bm.allocate(r, st) for r, st in eps]))
    out["sim"][L] = {k: float(np.mean([s[k] for s in sims])) for k in sims[0]}

s3 = [json.loads(x) for x in open(AN / "step3" / "step3_rows.jsonl", encoding="utf-8")]
s4 = [json.loads(x) for x in open(AN / "step4" / "step4_b_rows.jsonl", encoding="utf-8")]


def mean3(m, b, dec, ev, L):
    v = [r["success_loaded"] for r in s3 if r["part"] == "A" and r["method"] == m and r["budget"] == b and r["decision"] == dec
         and r["evaluator"] == ev and r["load"] == L and r["seed"] is None]
    return float(np.mean(v)) * 100


def mean4(m, dec, L):
    return float(np.mean([r["internal"]["success_loaded"] for r in s4 if r["method"] == m and r["decision"] == dec and r["load"] == L])) * 100


for L in s2.LOADS:
    out["gains"][L] = dict(
        authors_fresh=mean3("M5", 30, "fresh", "E_auth", L) - mean3("M0", None, "fresh", "E_auth", L),
        authors_LS=mean3("M5", 30, "LS", "E_erg", L) - mean3("M0", None, "LS", "E_erg", L),
        sim_fresh=mean4("M5_B30", "fresh", L) - mean4("M0", "fresh", L),
        sim_LS=mean4("M5_B30", "LS", L) - mean4("M0", "LS", L),
        sim_M0_fresh=mean4("M0", "fresh", L), sim_M0_LS=mean4("M0", "LS", L))
json.dump(out, open(HERE / "step6_e.json", "w"), indent=1)
print(json.dumps(out, indent=0))
