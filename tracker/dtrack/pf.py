"""Particle filter for one drone (plan section 12.3, steps 3 and 4).

Why not only the Kalman filter:

- One node gives a direction, not a distance. Until a second node hears the drone, the
  drone can be anywhere along a line, close and slow or far and fast. A Kalman filter
  must start from one guess with an ellipse around it; a line is not an ellipse.
- Drones do not only fly straight. A drone that circles has an average velocity of
  zero, and a constant-velocity filter then reports a slow target in the wrong place.

The particle filter keeps a few thousand guesses ("particles"). Each has a position, a
velocity and a turn rate, and is either flying straight or turning:

    predict:  move every particle along its straight line or its arc; now and then a
              particle starts a turn or ends one (the multiple-model part)
    update:   weight every particle by how well it explains the measured direction
    resample: copy the particles that explain it well, drop those that do not

What it knows before the first measurement (the prior) is what the acoustic ML tells
us: the class of the drone, which bounds its speed. That alone fixes the distance to
within the spread of the speed, because distance and speed scale together.

A particle is [east, north, up, v_east, v_north, v_up, turn_rate, agile]. The turn rate
is in rad/s, positive clockwise (to the right), 0 when flying straight. `agile` is 1
for a particle that believes the drone weaves and 0 for one that believes it cruises.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .measure import Measurement, angles_many, wrap
from .motion import cv_F, cv_Q


@dataclass
class Manoeuvre:
    """How a class of drone flies. Times are mean durations in seconds.

    Some drones cruise for minutes, others weave all the time. The filter does not
    know which kind it is following, so each particle is one or the other ("agile" or
    not), and the measurements decide which particles survive."""

    q_h: float = 0.3             # random horizontal acceleration, m^2/s^3
    q_v: float = 0.3
    straight_s: float = 1500.0   # mean length of a straight stretch, for a cruising drone
    agile_straight_s: float = 20.0   # the same for a weaving drone
    p_agile: float = 0.3         # share of particles that start as "weaving"
    style_s: float = 600.0       # mean time before a particle changes its mind about the style
    turn_s: float = 20.0         # mean length of a turn
    turn_rate_max: float = 0.12  # rad/s; 30 degrees of bank at 45 m/s
    p_turning_at_start: float = 0.05


class ParticleFilter:
    def __init__(self, X, t: float, rng: np.random.Generator, man: Manoeuvre | None = None,
                 use_delay: bool = True, w=None):
        self.X = np.asarray(X, dtype=float)
        self.n = len(self.X)
        self.w = np.full(self.n, 1.0 / self.n) if w is None else np.asarray(w, dtype=float)
        self.t = float(t)
        self.rng = rng
        self.man = man or Manoeuvre()
        self.use_delay = use_delay

    @classmethod
    def from_direction(cls, m: Measurement, rng: np.random.Generator, n: int, speed_mean: float,
                       speed_sigma: float, speed_range: tuple, range_m: tuple, max_height_m: float,
                       vspeed_sigma: float, man: Manoeuvre | None = None,
                       use_delay: bool = True) -> "ParticleFilter":
        """Start from one direction of arrival: particles along the line of sight."""
        man = man or Manoeuvre()
        bearing = m.z[0] - m.gamma + np.sqrt(m.R[0, 0]) * rng.standard_normal(n)
        elev = np.clip(m.z[1] + np.sqrt(m.R[1, 1]) * rng.standard_normal(n), np.radians(0.5), np.radians(89.0))
        # horizontal distance: anywhere a node can hear, as long as the height stays plausible
        far = np.minimum(range_m[1], (max_height_m - m.node[2]) / np.tan(elev))
        far = np.maximum(far, range_m[0] + 1.0)
        r = rng.uniform(range_m[0], far)
        pos = m.node + np.column_stack([r * np.sin(bearing), r * np.cos(bearing), r * np.tan(elev)])
        speed = np.clip(speed_mean + speed_sigma * rng.standard_normal(n), *speed_range)
        heading = rng.uniform(0.0, 2.0 * np.pi, n)
        V = np.column_stack([speed * np.sin(heading), speed * np.cos(heading),
                             vspeed_sigma * rng.standard_normal(n)])
        if use_delay:
            # the direction points to where the drone was when the sound left it
            pos = pos + V * (np.linalg.norm(pos - m.node, axis=1) / m.c)[:, None]
        turn = np.where(rng.random(n) < man.p_turning_at_start,
                        rng.uniform(-man.turn_rate_max, man.turn_rate_max, n), 0.0)
        agile = (rng.random(n) < man.p_agile).astype(float)
        return cls(np.column_stack([pos, V, turn, agile]), m.t, rng, man=man, use_delay=use_delay)

    def copy(self) -> "ParticleFilter":
        return ParticleFilter(self.X.copy(), self.t, self.rng, self.man, self.use_delay, self.w.copy())

    # --- moments -----------------------------------------------------------------
    @property
    def x(self) -> np.ndarray:
        """Mean of [east, north, up, v_east, v_north, v_up]."""
        return self.w @ self.X[:, :6]

    @property
    def P(self) -> np.ndarray:
        d = self.X[:, :6] - self.x
        return (d * self.w[:, None]).T @ d

    @property
    def turn_rate(self) -> float:
        return float(self.w @ self.X[:, 6])

    @property
    def p_turning(self) -> float:
        return float(self.w @ (self.X[:, 6] != 0.0))

    @property
    def p_agile(self) -> float:
        """How much the filter believes that this drone weaves rather than cruises."""
        return float(self.w @ self.X[:, 7])

    def predicted(self, t: float):
        """(mean, covariance, lag) at time t, without changing the filter. Used for
        gating and for comparing tracks; it moves the mean straight on."""
        dt = t - self.t
        if dt <= 0.0:
            return self.x, self.P, dt
        F = cv_F(dt)
        return F @ self.x, F @ self.P @ F.T + cv_Q(dt, 1.0, self.man.q_v), 0.0

    # --- filter ------------------------------------------------------------------
    def _move(self, dt: float) -> None:
        man, rng, n = self.man, self.rng, self.n
        X = self.X
        # now and then a particle changes its mind about the style of the drone
        flip = rng.random(n) < -np.expm1(-dt / man.style_s)
        X[flip, 7] = (rng.random(int(flip.sum())) < man.p_agile).astype(float)
        # start or end a turn
        turning = X[:, 6] != 0.0
        straight_s = np.where(X[:, 7] > 0.5, man.agile_straight_s, man.straight_s)
        start = ~turning & (rng.random(n) < -np.expm1(-dt / straight_s))
        stop = turning & (rng.random(n) < -np.expm1(-dt / man.turn_s))
        X[start, 6] = rng.uniform(-man.turn_rate_max, man.turn_rate_max, int(start.sum()))
        X[stop, 6] = 0.0
        # fly the arc (or the straight line)
        omega = X[:, 6]
        angle = omega * dt
        ve, vn = X[:, 3].copy(), X[:, 4].copy()
        cos, sin = np.cos(angle), np.sin(angle)
        ve2 = ve * cos + vn * sin
        vn2 = vn * cos - ve * sin
        curved = np.abs(omega) > 1e-6
        safe = np.where(curved, omega, 1.0)
        X[:, 0] += np.where(curved, (vn - vn2) / safe, ve * dt)
        X[:, 1] += np.where(curved, (ve2 - ve) / safe, vn * dt)
        X[:, 3], X[:, 4] = ve2, vn2
        X[:, 2] += X[:, 5] * dt
        # small random acceleration: gusts, throttle, what the two modes do not describe
        for q, cols in ((man.q_h, (0, 1)), (man.q_v, (2,))):
            for k in cols:
                dv = np.sqrt(q * dt) * rng.standard_normal(n)
                X[:, k] += 0.5 * dt * dv + np.sqrt(q * dt ** 3 / 12.0) * rng.standard_normal(n)
                X[:, k + 3] += dv
        np.maximum(X[:, 2], 0.0, out=X[:, 2])

    def predict(self, t: float) -> None:
        if t > self.t:
            self._move(t - self.t)
            self.t = t

    def _expected(self, m: Measurement):
        """Directions the particles would be heard from at the time of m."""
        return angles_many(self.X[:, :6], m.node, m.c, m.gamma, m.t - self.t, self.use_delay)

    def score(self, m: Measurement):
        """(d2, log det S) of the measurement against the cloud of particles."""
        Z = self._expected(m)
        mean_b = np.arctan2(self.w @ np.sin(Z[:, 0]), self.w @ np.cos(Z[:, 0]))
        mean_e = self.w @ Z[:, 1]
        d = np.column_stack([wrap(Z[:, 0] - mean_b), Z[:, 1] - mean_e])
        S = (d * self.w[:, None]).T @ d + m.R
        y = np.array([wrap(m.z[0] - mean_b), m.z[1] - mean_e])
        return float(y @ np.linalg.solve(S, y)), float(np.log(np.linalg.det(S)))

    def update(self, m: Measurement) -> float:
        """Take in one measurement. Returns the effective number of particles left
        before resampling (0 if no particle explains the measurement)."""
        self.predict(m.t)
        Z = self._expected(m)
        y = np.column_stack([wrap(m.z[0] - Z[:, 0]), m.z[1] - Z[:, 1]])
        Rinv = np.linalg.inv(m.R)
        logl = -0.5 * np.einsum("ij,jk,ik->i", y, Rinv, y)
        w = self.w * np.exp(logl - logl.max())
        total = w.sum()
        if not np.isfinite(total) or total <= 0.0:
            return 0.0
        self.w = w / total
        ess = 1.0 / float(self.w @ self.w)
        if ess < 0.5 * self.n:
            self._resample()
        return ess

    def _resample(self, bandwidth: float = 0.2) -> None:
        """Systematic resampling, then a small jitter shaped like the cloud itself so
        that copies of the same particle do not stay identical."""
        cov = self.P
        edges = np.cumsum(self.w)
        edges[-1] = 1.0
        picks = np.searchsorted(edges, (self.rng.random() + np.arange(self.n)) / self.n)
        self.X = self.X[picks]
        self.w = np.full(self.n, 1.0 / self.n)
        vals, vecs = np.linalg.eigh(0.5 * (cov + cov.T))
        root = vecs * np.sqrt(np.maximum(vals, 0.0))
        self.X[:, :6] += bandwidth * self.rng.standard_normal((self.n, 6)) @ root.T
        np.maximum(self.X[:, 2], 0.0, out=self.X[:, 2])

    def sample(self, n: int, rng: np.random.Generator) -> np.ndarray:
        """n draws of [east, north, v_east, v_north, turn_rate, agile] from the particles."""
        picks = rng.choice(self.n, size=n, p=self.w)
        return self.X[picks][:, [0, 1, 3, 4, 6, 7]]

    # --- read-outs -------------------------------------------------------------
    @property
    def speed(self) -> float:
        """Mean horizontal speed of the particles. (The speed of the mean velocity
        would be near zero for a drone that circles.)"""
        return float(self.w @ np.hypot(self.X[:, 3], self.X[:, 4]))

    @property
    def speed_sigma(self) -> float:
        s = np.hypot(self.X[:, 3], self.X[:, 4])
        mean = self.w @ s
        return float(np.sqrt(self.w @ (s - mean) ** 2))

    @property
    def pos_sigma(self) -> float:
        return float(np.sqrt(max(np.linalg.eigvalsh(self.P[:2, :2])[-1], 0.0)))

    def p_speed_in(self, lo: float, hi: float) -> float:
        """Probability that the horizontal speed lies between lo and hi."""
        s = np.hypot(self.X[:, 3], self.X[:, 4])
        return float(self.w @ ((s >= lo) & (s <= hi)))
