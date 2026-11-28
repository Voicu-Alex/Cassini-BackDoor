"""Constant-velocity motion of the state [east, north, up, v_east, v_north, v_up]."""
from __future__ import annotations

import numpy as np


def cv_F(dt: float) -> np.ndarray:
    """State transition over dt seconds."""
    F = np.eye(6)
    F[0, 3] = F[1, 4] = F[2, 5] = dt
    return F


def cv_Q(dt: float, q_h: float, q_v: float) -> np.ndarray:
    """Process noise over dt seconds for white-noise acceleration.

    q_h and q_v are the power spectral densities of the horizontal and vertical
    acceleration, in m^2/s^3. After T seconds the velocity has drifted by about
    sqrt(q T) and the position by about sqrt(q T^3 / 3).
    """
    dt = abs(dt)
    q = np.array([q_h, q_h, q_v])
    Q = np.zeros((6, 6))
    Q[:3, :3] = np.diag(q * dt ** 3 / 3.0)
    Q[:3, 3:] = Q[3:, :3] = np.diag(q * dt ** 2 / 2.0)
    Q[3:, 3:] = np.diag(q * dt)
    return Q
