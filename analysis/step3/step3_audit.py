"""Step 3 Part 0: what the saved frames hold, channel separation, idle-vehicle counts. Also checks of the new evaluators."""
import json
import math as mt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import step3_common as c  # noqa: E402

s2 = c.s2
sys.path.insert(0, str(s2.REPO))
from test_channal import V2UChannel  # noqa: E402

LOADS = s2.LOADS
BS = (150, 150)
data = {L: json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8")) for L in LOADS}

first = data[30][0]
fields = dict(
    keys=list(first.keys()),
    has_direction=any(k in first for k in ("direction", "veh_direction", "veh_directions", "lane")),
    has_velocity=any("veloc" in k or "speed" in k for k in first),
    has_per_vehicle_cycles=any("cycle" in k for k in first),
    constants=dict(cycles_per_bit=s2.CYCLES_PER_BIT, f_local=s2.F_LOCAL, f_uav=s2.F_UAV, f_bs=s2.F_BS, fc_hz=2.4e9),
    task_values=sorted({float(x) for L in LOADS for fr in data[L] for x in fr["task_loads"]}),
)

v2u_err = 0.0
residual = []
rate_err_i = rate_err_u = 0.0
shadow_by_frame = {}
for L in LOADS:
    frames = data[L]
    for i, fr in enumerate(frames):
        pos = np.array(fr["veh_positions"], dtype=float)
        uav = [tuple(x) for x in fr["uav_positions"]]
        env = V2UChannel(uav, [tuple(p) for p in pos], 55)
        env.update_pathloss()
        v2u_err = max(v2u_err, float(np.abs(env.PathLoss - np.array(fr["v2u_pathloss"])).max()))
        pl = np.array([128.1 + 37.6 * np.log10(mt.sqrt(mt.hypot(p[0] - BS[0], p[1] - BS[1]) ** 2 + (25 - 1.5) ** 2) / 1000) for p in pos])
        res = np.array(fr["v2i_abs"]) - pl
        residual.append(res)
        shadow_by_frame[(L, i)] = res
        # recomputed V2U path loss + saved fading must give the saved V2U rate
        f = s2.Frame(L, i, fr, None)
        st = s2.state_from_raw(fr)
        f.path = env.PathLoss
        ri, ru = s2.compute_rates(f, st, f.true)
        loaded = np.array(fr["task_loads"]) > 0
        rate_err_i = max(rate_err_i, float(np.abs(ri - np.array(fr["V2I_rates"]))[loaded].max()))
        conn = np.array(fr["v2u_connection_matrix"]) == 1
        if conn.any():
            rate_err_u = max(rate_err_u, float(np.abs(ru - np.array(fr["V2U_rates"]))[conn].max()))
residual = np.concatenate(residual)
ar = [np.corrcoef(shadow_by_frame[(L, i)], shadow_by_frame[(L, i + 1)])[0, 1] for L in LOADS for i in range(19)]
separation = dict(
    v2u_pathloss_recompute_max_err_dB=v2u_err,
    v2u_has_shadowing_in_code=False,
    v2i_abs_is="PathLoss + Shadow; Shadow is not saved separately",
    v2i_shadow_residual=dict(mean=float(residual.mean()), std=float(residual.std()), authors_std=8),
    v2i_shadow_frame_to_frame_corr=float(np.mean(ar)),
    saved_rate_reproduction_max_err_Mbps=dict(v2i=rate_err_i, v2u=rate_err_u),
)

idle = {}
unknown = []
steps = []
for L in LOADS:
    frames = data[L]
    n_idle = []
    near = {50: [], 100: [], 150: []}
    near_contact = {100: [], 150: []}
    without = {100: 0, 150: 0}
    loaded_total = 0
    for i, fr in enumerate(frames):
        d = np.array(fr["task_loads"], dtype=float)
        pos = np.array(fr["veh_positions"], dtype=float)
        direction, speed = c.infer_mobility(frames, i)
        unknown.append(float((direction < 0).mean()))
        if i > 0:
            steps.append(float(np.linalg.norm(pos - np.array(frames[i - 1]["veh_positions"]), axis=1).max()))
        n_idle.append(int((d <= 0).sum()))
        for v in np.where(d > 0)[0]:
            loaded_total += 1
            for R in near:
                cnt = 0
                if direction[v] >= 0:
                    for h in np.where(d <= 0)[0]:
                        if direction[h] == direction[v] and np.hypot(*(pos[h] - pos[v])) <= R:
                            cnt += 1
                near[R].append(cnt)
            for R in near_contact:
                got = len(c.helpers_of(d, pos, direction, speed, v, R))
                near_contact[R].append(got)
                without[R] += got == 0
    idle[L] = dict(
        idle_per_frame=n_idle, idle_mean=float(np.mean(n_idle)), idle_min=min(n_idle), idle_max=max(n_idle),
        same_direction_idle_within=dict({str(R): float(np.mean(near[R])) for R in near}),
        with_contact_check={str(R): float(np.mean(near_contact[R])) for R in near_contact},
        loaded_with_no_helper_share={str(R): without[R] / loaded_total for R in without},
    )

mobility = dict(share_unknown_direction=float(np.mean(unknown)), max_step_m=max(steps),
                frames_are_consecutive_1s="step 10-15 m/s from main code; see max_step_m and share_unknown_direction")

# New evaluator checks. Do not depend on any method result.
big_ray, big_ric = c.make_draws(20000, 3001)
snrs = np.arange(-20, 41, 5.0)
mc = {}
for name, small, big in (("rayleigh", c.FF_RAY, big_ray), ("rician", c.FF_RIC, big_ric)):
    for sign, tag in ((1, "authors_sign"), (-1, "physical_sign")):
        a = c.mean_capacity(snrs, small, sign)
        b = c.mean_capacity(snrs, big, sign)
        mc[f"{name}_{tag}"] = dict(max_rel_err=float(np.max(np.abs(a - b) / b)), mean_rel_err=float(np.mean(np.abs(a - b) / b)))

# The extended LP with no helper and no empty link must reproduce the authors' LP.
lp_err = 0.0
for L, i in [(30, 3), (40, 7), (50, 11)]:
    fr = data[L][i]
    f = s2.Frame(L, i, fr, None)
    st = s2.state_from_raw(fr)
    ri, ru = s2.compute_rates(f, st, f.true)
    w_i, w_u = 10 ** (st.p_i / 10) / 1000, 10 ** (st.p_u / 10) / 1000
    kw = dict(D=f.d, V2U=f.conn, Ru=ru, Ri=ri, Qi=f.qi, Qu=f.qu, Pv2u=w_u, Pv2i=w_i, delta_t=1.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        a = s2.TaskAllocationOptimizer(**kw).solve()["objective_value"]
        b = c.ExtendedLP(np.zeros(f.n), **kw).solve()["objective_value"]
    lp_err = max(lp_err, abs(a - b))

out = dict(fields=fields, channel_separation=separation, mobility=mobility, idle_by_load=idle, erg_monte_carlo=mc, extended_lp_max_err=lp_err)
with open(HERE / "step3_audit.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "idle_by_load"}, indent=0))
for L in LOADS:
    print(L, {k: v for k, v in idle[L].items() if k != "idle_per_frame"})
