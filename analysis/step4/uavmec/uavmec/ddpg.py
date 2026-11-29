"""DDPG in pure numpy, so no deep-learning framework is needed.
Actor: MLP with ReLU hidden layers and sigmoid output (bounded in (0,1), as in the paper).
Critic: MLP on [state, action]. Adam optimiser, replay buffer, Gaussian exploration noise,
soft target updates (Eqs. (51)-(55))."""
import numpy as np


class Adam:
    def __init__(self, params, lr):
        self.p, self.lr = params, lr
        self.m = [np.zeros_like(x) for x in params]
        self.v = [np.zeros_like(x) for x in params]
        self.t = 0

    def step(self, grads, b1=0.9, b2=0.999, eps=1e-8):
        self.t += 1
        for i, g in enumerate(grads):
            self.m[i] = b1 * self.m[i] + (1 - b1) * g
            self.v[i] = b2 * self.v[i] + (1 - b2) * g * g
            mh = self.m[i] / (1 - b1 ** self.t)
            vh = self.v[i] / (1 - b2 ** self.t)
            self.p[i] -= self.lr * mh / (np.sqrt(vh) + eps)


class MLP:
    def __init__(self, sizes, rng, out="linear"):
        self.W, self.b = [], []
        for i, (a, b) in enumerate(zip(sizes[:-1], sizes[1:])):
            scale = np.sqrt(2.0 / a) if i < len(sizes) - 2 else 3e-3
            self.W.append(rng.normal(0, scale, (a, b)))
            self.b.append(np.zeros(b))
        self.out = out

    @property
    def params(self):
        return self.W + self.b

    def forward(self, x):
        self.cache = [x]
        h = x
        for i in range(len(self.W)):
            z = h @ self.W[i] + self.b[i]
            if i < len(self.W) - 1:
                h = np.maximum(z, 0)
            else:
                h = 1 / (1 + np.exp(-z)) if self.out == "sigmoid" else z
            self.cache.append(h)
        return h

    def backward(self, gout, logit_l2=0.0):
        """gout: dL/d(output). Returns (param grads in self.params order, dL/d(input)).
        logit_l2 adds the gradient of logit_l2/2 * z^2 on the sigmoid pre-activation z,
        which keeps the actor out of the saturated regime."""
        n = len(self.W)
        gW, gb = [None] * n, [None] * n
        g = gout
        if self.out == "sigmoid":
            y = np.clip(self.cache[-1], 1e-12, 1 - 1e-12)
            g = g * y * (1 - y)
            if logit_l2 > 0:
                g = g + logit_l2 * np.log(y / (1 - y)) / len(y)
        for i in reversed(range(n)):
            h_in = self.cache[i]
            gW[i] = h_in.T @ g
            gb[i] = g.sum(0)
            g = g @ self.W[i].T
            if i > 0:
                g = g * (self.cache[i] > 0)
        return gW + gb, g

    def copy_from(self, other, tau=1.0):
        for dst, src in zip(self.params, other.params):
            dst *= (1 - tau)
            dst += tau * src


class DDPG:
    def __init__(self, s_dim, a_dim, seed=0, hidden=256, lr_a=1e-4, lr_c=1e-3,
                 gamma=0.0, tau=0.01, buf=50000, batch=64):
        rng = np.random.default_rng(seed)
        self.rng = rng
        self.actor = MLP([s_dim, hidden, hidden, a_dim], rng, "sigmoid")
        self.critic = MLP([s_dim + a_dim, hidden, hidden, 1], rng)
        self.actor_t = MLP([s_dim, hidden, hidden, a_dim], rng, "sigmoid")
        self.critic_t = MLP([s_dim + a_dim, hidden, hidden, 1], rng)
        self.actor_t.copy_from(self.actor); self.critic_t.copy_from(self.critic)
        self.oa, self.oc = Adam(self.actor.params, lr_a), Adam(self.critic.params, lr_c)
        self.gamma, self.tau, self.batch = gamma, tau, batch
        self.S = np.zeros((buf, s_dim)); self.A = np.zeros((buf, a_dim))
        self.R = np.zeros(buf); self.S2 = np.zeros((buf, s_dim))
        self.n, self.cap, self.i = 0, buf, 0
        self.s_dim, self.a_dim = s_dim, a_dim

    def act(self, s, noise=0.0):
        a = self.actor.forward(s[None])[0]
        if noise > 0:
            a = a + self.rng.normal(0, noise, a.shape)
        return np.clip(a, 1e-3, 1 - 1e-3)

    def store(self, s, a, r, s2):
        self.S[self.i], self.A[self.i], self.R[self.i], self.S2[self.i] = s, a, r, s2
        self.i = (self.i + 1) % self.cap
        self.n = min(self.n + 1, self.cap)

    def update(self):
        if self.n < self.batch:
            return None
        idx = self.rng.integers(0, self.n, self.batch)
        s, a, r, s2 = self.S[idx], self.A[idx], self.R[idx], self.S2[idx]
        # critic
        y = r[:, None]
        if self.gamma > 0:
            a2 = self.actor_t.forward(s2)
            y = y + self.gamma * self.critic_t.forward(np.hstack([s2, a2]))
        q = self.critic.forward(np.hstack([s, a]))
        g = 2 * (q - y) / self.batch
        grads, _ = self.critic.backward(g)
        self.oc.step(grads)
        # actor: maximise Q(s, mu(s))
        mu = self.actor.forward(s)
        self.critic.forward(np.hstack([s, mu]))
        _, gin = self.critic.backward(-np.ones((self.batch, 1)) / self.batch)
        ga, _ = self.actor.backward(gin[:, self.s_dim:])
        self.oa.step(ga)
        self.actor_t.copy_from(self.actor, self.tau)
        self.critic_t.copy_from(self.critic, self.tau)
        return float(((q - y) ** 2).mean())

    def save(self, path):
        np.savez(path, *[p for p in self.actor.params])

    def load(self, path):
        d = np.load(path)
        for i, p in enumerate(self.actor.params):
            p[...] = d[f"arr_{i}"]


class SharedDDPG:
    """DDPG with a per-vehicle shared actor and a permutation-invariant critic
    Q(s, a) = head( mean_i phi([f_i, a_i]) ).  Much more sample-efficient than a flat
    4M-dimensional actor while keeping the paper's MDP (state Eq. 49, action, reward Eq. 50)."""

    def __init__(self, f_dim, a_dim=4, seed=0, lr_a=5e-5, lr_c=1e-3, tau=0.01, buf=30000, batch=32,
                 logit_l2=1e-2):
        self.logit_l2 = logit_l2
        rng = np.random.default_rng(seed)
        self.rng = rng
        self.actor = MLP([f_dim, 64, 64, a_dim], rng, "sigmoid")
        self.phi = MLP([f_dim + a_dim, 128, 128], rng)
        self.phi.W[-1] = rng.normal(0, np.sqrt(2 / 128), (128, 128))
        self.head = MLP([128, 128, 1], rng)
        self.oa = Adam(self.actor.params, lr_a)
        self.oc = Adam(self.phi.params + self.head.params, lr_c)
        self.tau, self.batch, self.cap = tau, batch, buf
        self.F, self.A, self.R = None, None, np.zeros(buf)
        self.n = self.i = 0
        self.f_dim, self.a_dim = f_dim, a_dim

    def act(self, F, noise=0.0):
        a = self.actor.forward(F)
        if noise > 0:
            a = a + self.rng.normal(0, noise, a.shape)
        return np.clip(a, 1e-3, 1 - 1e-3)

    def store(self, F, a, r):
        if self.F is None:
            self.F = np.zeros((self.cap,) + F.shape); self.A = np.zeros((self.cap,) + a.shape)
        self.F[self.i], self.A[self.i], self.R[self.i] = F, a, r
        self.i = (self.i + 1) % self.cap
        self.n = min(self.n + 1, self.cap)

    def _q(self, F, A):
        B, M, _ = F.shape
        h = self.phi.forward(np.concatenate([F, A], -1).reshape(B * M, -1))
        pooled = h.reshape(B, M, -1).mean(1)
        return self.head.forward(pooled), (B, M)

    def _q_backward(self, gq, shape):
        B, M = shape
        gh_params, gpool = self.head.backward(gq)
        grow = np.repeat(gpool[:, None, :] / M, M, 1).reshape(B * M, -1)
        gphi_params, gin = self.phi.backward(grow)
        return gphi_params + gh_params, gin.reshape(B, M, -1)

    def update(self):
        if self.n < self.batch:
            return None
        idx = self.rng.integers(0, self.n, self.batch)
        F, A, r = self.F[idx], self.A[idx], self.R[idx][:, None]
        q, shp = self._q(F, A)
        grads, _ = self._q_backward(2 * (q - r) / self.batch, shp)
        self.oc.step(grads)
        B, M, _ = F.shape
        mu = self.actor.forward(F.reshape(B * M, -1))
        self._q(F, mu.reshape(B, M, -1))
        _, gin = self._q_backward(-np.ones((B, 1)) / B, shp)
        ga, _ = self.actor.backward(gin[:, :, self.f_dim:].reshape(B * M, -1), logit_l2=self.logit_l2)
        self.oa.step(ga)
        return float(((q - r) ** 2).mean())

    def save(self, path):
        np.savez(path, *self.actor.params)

    def load(self, path):
        d = np.load(path)
        for i, p in enumerate(self.actor.params):
            p[...] = d[f"arr_{i}"]


def vehicle_features(st, cfg):
    """(M, 8): local state of Eq. (49) plus cell-level context (own-cell load and
    association count, total load, active flag) so the shared actor can tell cells apart."""
    M, U = len(st.D), st.gU.shape[1]
    loc = state_vec(st, cfg).reshape(M, 4)
    cell_load = np.array([st.D[st.assoc == u].sum() for u in range(U)])
    cell_cnt = np.array([(st.assoc == u).sum() for u in range(U)])
    own_load = np.where(st.assoc >= 0, cell_load[np.maximum(st.assoc, 0)], 0) / cfg.cap_uav_bits
    own_cnt = np.where(st.assoc >= 0, cell_cnt[np.maximum(st.assoc, 0)], 0) / 10.0
    tot = np.full(M, st.D.sum() / 50e6)
    active = (st.D > 0).astype(float)
    return np.concatenate([loc, np.stack([own_load, own_cnt, tot, active], 1)], 1)


def state_vec(st, cfg):
    """Per-vehicle normalised [task load, V2I quality, G2A quality, UAV-connected] (Eq. 49)."""
    D = st.D / 2e6
    qI = np.clip((140 - st.pl_I) / 60, -1, 2)
    plu = np.where(st.assoc >= 0, st.pl_U[np.arange(len(st.D)), np.maximum(st.assoc, 0)], 140)
    qU = np.clip((140 - plu) / 60, -1, 2)
    z = (st.assoc >= 0).astype(float)
    return np.stack([D, qI, qU, z], 1).ravel()
