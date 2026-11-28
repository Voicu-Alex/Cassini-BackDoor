"""Extended Kalman filter for one drone, updated with one direction of arrival at a time.

    predict:  x = F x                    P = F P F' + Q
    update:   K = P H' (H P H' + R)^-1   x = x + K (z - h(x))   P = (I - K H) P

h is the direction of arrival in measure.py and H its Jacobian. The update is iterated
(h is linearised again at the corrected state), because one bearing constrains the
position along a line and the first linearisation is poor while the track is young.
"""
from __future__ import annotations

import numpy as np
from scipy.special import ndtr

from .measure import Measurement, angles, jacobian, wrap
from .motion import cv_F, cv_Q


class EKF:
    def __init__(self, x, P, t: float, q_h: float = 1.0, q_v: float = 0.3, use_delay: bool = True):
        self.x = np.asarray(x, dtype=float).copy()
        self.P = np.asarray(P, dtype=float).copy()
        self.t = float(t)
        self.q_h = q_h
        self.q_v = q_v
        self.use_delay = use_delay

    def copy(self) -> "EKF":
        return EKF(self.x, self.P, self.t, self.q_h, self.q_v, self.use_delay)

    def predicted(self, t: float):
        """(x, P, lag) for a measurement taken at time t, without changing the filter.

        For t after the state time the state is moved forward and lag is 0. For an
        older measurement the state stays where it is and lag = t - state time < 0:
        the measurement function then looks back along the velocity.
        """
        dt = t - self.t
        if dt <= 0.0:
            return self.x, self.P, dt
        F = cv_F(dt)
        return F @ self.x, F @ self.P @ F.T + cv_Q(dt, self.q_h, self.q_v), 0.0

    def predict(self, t: float) -> None:
        if t > self.t:
            self.x, self.P, _ = self.predicted(t)
            self.t = t

    def _linearise(self, x, m: Measurement, lag: float):
        zhat = angles(x, m.node, m.c, m.gamma, lag, self.use_delay)
        H = jacobian(x, m.node, m.c, m.gamma, lag, self.use_delay)
        return zhat, H

    def score(self, m: Measurement):
        """(d2, log det S): squared Mahalanobis distance of the innovation, and the
        size of its covariance. d2 is chi-square with 2 degrees of freedom when the
        measurement belongs to this track."""
        x, P, lag = self.predicted(m.t)
        zhat, H = self._linearise(x, m, lag)
        y = m.z - zhat
        y[0] = wrap(y[0])
        S = H @ P @ H.T + m.R
        return float(y @ np.linalg.solve(S, y)), float(np.log(np.linalg.det(S)))

    def update(self, m: Measurement, n_iter: int = 4) -> float:
        """Take in one measurement. Returns d2 of the innovation before the update."""
        x0, P0, lag = self.predicted(m.t)
        xi = x0.copy()
        d2 = 0.0
        for k in range(n_iter):
            zhat, H = self._linearise(xi, m, lag)
            y = m.z - zhat
            y[0] = wrap(y[0])
            S = H @ P0 @ H.T + m.R
            if k == 0:
                d2 = float(y @ np.linalg.solve(S, y))
            K = P0 @ H.T @ np.linalg.inv(S)
            x_new = x0 + K @ (y - H @ (x0 - xi))
            moved = np.linalg.norm(x_new[:3] - xi[:3]) + 10.0 * np.linalg.norm(x_new[3:] - xi[3:])
            xi = x_new
            if moved < 1.0:
                break
        _, H = self._linearise(xi, m, lag)
        S = H @ P0 @ H.T + m.R
        K = P0 @ H.T @ np.linalg.inv(S)
        A = np.eye(6) - K @ H
        P = A @ P0 @ A.T + K @ m.R @ K.T
        self.x = xi
        self.P = 0.5 * (P + P.T)
        self.t = max(self.t, m.t)
        return d2

    def sample(self, n: int, rng: np.random.Generator) -> np.ndarray:
        """n draws of [east, north, v_east, v_north, turn_rate, weaving] from the estimate.
        This filter flies straight, so the last two are 0."""
        idx = [0, 1, 3, 4]
        cov = self.P[np.ix_(idx, idx)]
        cov = 0.5 * (cov + cov.T) + 1e-6 * np.eye(4)
        draw = rng.multivariate_normal(self.x[idx], cov, size=n, method="eigh")
        return np.column_stack([draw, np.zeros(n), np.zeros(n)])

    # --- read-outs -------------------------------------------------------------
    @property
    def speed(self) -> float:
        return float(np.hypot(self.x[3], self.x[4]))

    @property
    def speed_sigma(self) -> float:
        """Standard deviation of the horizontal speed (first-order)."""
        v = self.x[3:5]
        s = np.hypot(v[0], v[1])
        Pv = self.P[3:5, 3:5]
        if s < 1e-6:
            return float(np.sqrt(np.trace(Pv) / 2.0))
        u = v / s
        return float(np.sqrt(max(u @ Pv @ u, 0.0)))

    @property
    def pos_sigma(self) -> float:
        """Largest standard deviation of the horizontal position, metres."""
        return float(np.sqrt(max(np.linalg.eigvalsh(self.P[:2, :2])[-1], 0.0)))

    def p_speed_in(self, lo: float, hi: float) -> float:
        """Probability that the horizontal speed lies between lo and hi (normal approximation)."""
        s, sigma = self.speed, max(self.speed_sigma, 1e-6)
        return float(ndtr((hi - s) / sigma) - ndtr((lo - s) / sigma))
