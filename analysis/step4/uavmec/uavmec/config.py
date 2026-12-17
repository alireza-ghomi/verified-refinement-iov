"""System parameters. Values follow Table I of Ji et al. (arXiv:2605.04436) where given;
the remaining physical constants are standard 3GPP / UAV-literature values and are
marked [assumed]."""
from dataclasses import dataclass, field
import numpy as np


@dataclass
class Config:
    # scenario (Table I)
    area: float = 300.0
    roads: tuple = (50.0, 150.0, 250.0)        # [assumed] 3x3 road grid
    M: int = 50                                 # vehicles
    U: int = 5                                  # UAVs
    dt: float = 1.0                             # slot duration [s]
    v_min: float = 10.0
    v_max: float = 15.0
    turn_prob: float = 0.5                      # [assumed] prob. of turning at an intersection

    # UAV kinematics (Table I)
    lh_max: float = 15.0                        # max horizontal move per slot [m]
    lv_max: float = 10.0                        # max vertical move per slot [m]
    z_min: float = 50.0
    z_max: float = 100.0
    los_angle_deg: float = 42.44                # coverage radius R = z * tan(theta)
    sense_range: float = 70.0
    d_min: float = 20.0                         # [assumed] min horizontal UAV separation

    # radio
    fc: float = 2.4e9                           # carrier frequency
    B_total: float = 10e6
    B_rb: float = 180e3
    a_los: float = 9.61                         # Al-Hourani urban params
    b_los: float = 0.16
    eta_los_db: float = 1.0
    eta_nlos_db: float = 20.0
    rician_K: float = 5.0                       # [assumed] linear K-factor, G2A
    shadow_std_db: float = 8.0                  # [assumed] 3GPP V2I
    shadow_decorr: float = 50.0                 # [assumed]
    bs_pos: tuple = (150.0, 150.0, 25.0)        # [assumed] BS height 25 m
    veh_ant_h: float = 1.5
    g_veh_db: float = 3.0                       # [assumed] antenna gains
    g_bs_db: float = 8.0
    g_uav_db: float = 3.0
    noise_psd_dbm: float = -174.0
    noise_fig_db: float = 9.0
    p_min_dbm: float = 0.0
    p_max_dbm: float = 23.0

    # computing (Table I)
    f_veh: float = 0.5e9
    f_uav: float = 5e9
    f_bs: float = 9e9
    cycles_per_bit: float = 1000.0
    kappa: float = 1e-27
    t_max: float = 1.0                          # task deadline [s]
    task_levels: tuple = (0.0, 0.5, 1.0, 2.0)   # Mb

    # objective weights (Table I)
    w_delay: float = 1.0
    w_energy: float = 0.001
    w_penalty: float = 5.0

    # association cost weights
    lam_load: float = 0.5
    lam_pl: float = 0.5

    # spectrum model
    # 'orthogonal': all links share one pool of RBs, every RB used by at most one link
    #               (the model of the original paper).
    # 'reuse'     : V2I links get an exclusive pool; the G2A pool is spatially reused
    #               by every UAV cell -> co-channel interference between UAV cells.
    spectrum: str = "orthogonal"
    n_rb_v2i_reuse: int = 25                    # V2I pool size in 'reuse' mode

    # evaluator
    lp_fixed_point_iters: int = 3
    node_policy: str = "fifo"                   # queue discipline at BS/UAV: 'fifo' (paper) or 'spt'

    @property
    def n_rb(self):
        return int(self.B_total // self.B_rb)   # 55

    @property
    def noise_w(self):
        dbm = self.noise_psd_dbm + 10 * np.log10(self.B_rb) + self.noise_fig_db
        return 10 ** ((dbm - 30) / 10)

    @property
    def p_min_w(self):
        return 10 ** ((self.p_min_dbm - 30) / 10)

    @property
    def p_max_w(self):
        return 10 ** ((self.p_max_dbm - 30) / 10)

    @property
    def tan_theta(self):
        return float(np.tan(np.deg2rad(self.los_angle_deg)))

    @property
    def cap_uav_bits(self):
        return self.f_uav * self.dt / self.cycles_per_bit

    @property
    def cap_bs_bits(self):
        return self.f_bs * self.dt / self.cycles_per_bit
