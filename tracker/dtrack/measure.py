"""What a node measures: the direction from which the sound arrives.

Sound is slow. At 50 m/s a drone 2 km away has moved 300 m by the time its sound
reaches the node, so the direction of arrival points to where the drone was, not to
where it is. The angle between the two can reach asin(v / c), about 8.6 degrees for a
drone at 185 km/h, which is twice the bearing noise of the node.

The measurement function below therefore answers: given the state now, where was the
drone when it emitted the sound that reaches the node now? It assumes the drone kept
its velocity during the few seconds the sound was on its way, and still air.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MAX_MACH = 0.9      # the delay equation needs a subsonic target; a wild estimate is capped


def wrap(angle):
    """Wrap an angle in radians to [-pi, pi)."""
    return (angle + np.pi) % (2.0 * np.pi) - np.pi


@dataclass(frozen=True, eq=False)
class Measurement:
    """One direction of arrival, in the units the filter works in."""

    t: float                 # when the sound reached the node, POSIX seconds
    z: np.ndarray            # [bearing, elevation] in radians
    R: np.ndarray            # 2 x 2 covariance in rad^2
    node: np.ndarray         # node position [east, north, up] in metres
    gamma: float             # grid convergence at the node, radians
    c: float                 # speed of sound, m/s
    det: object = None       # the Detection it came from


def emission_point(p, v, node, c):
    """Position of the target when it emitted the sound that reaches `node` now.

    p and v are the target's position and velocity now. Returns (point, delay_s).
    Solves |p - v * tau - node| = c * tau for the delay tau.
    """
    vv = float(v @ v)
    limit = (MAX_MACH * c) ** 2
    if vv > limit:
        v = v * np.sqrt(limit / vv)
        vv = limit
    d = p - node
    a = c * c - vv
    b = float(d @ v)
    tau = (-b + np.sqrt(b * b + a * float(d @ d))) / a
    return p - v * tau, tau


def angles(x, node, c, gamma=0.0, lag=0.0, use_delay=True):
    """[bearing, elevation] in radians that the node reports for state x.

    bearing: clockwise from true north, pointing from the node to the source.
    elevation: above the horizontal.
    lag: time of the measurement minus time of the state, in seconds.
    """
    v = x[3:]
    p = x[:3] + v * lag
    q = emission_point(p, v, node, c)[0] if use_delay else p
    d = q - node
    return np.array([np.arctan2(d[0], d[1]) + gamma,
                     np.arctan2(d[2], np.hypot(d[0], d[1]))])


def angles_many(X, node, c, gamma=0.0, lag=0.0, use_delay=True):
    """`angles` for many states at once. X is (N, 6); returns (N, 2)."""
    V = X[:, 3:]
    Pm = X[:, :3] + V * lag
    if use_delay:
        vv = np.einsum("ij,ij->i", V, V)
        limit = (MAX_MACH * c) ** 2
        scale = np.where(vv > limit, np.sqrt(limit / np.maximum(vv, 1e-12)), 1.0)
        Vc = V * scale[:, None]
        vv = np.minimum(vv, limit)
        D = Pm - node
        a = c * c - vv
        b = np.einsum("ij,ij->i", D, Vc)
        tau = (-b + np.sqrt(b * b + a * np.einsum("ij,ij->i", D, D))) / a
        Pm = Pm - Vc * tau[:, None]
    D = Pm - node
    return np.column_stack([np.arctan2(D[:, 0], D[:, 1]) + gamma,
                            np.arctan2(D[:, 2], np.hypot(D[:, 0], D[:, 1]))])


_STEP = np.array([1.0, 1.0, 1.0, 0.05, 0.05, 0.05])


def jacobian(x, node, c, gamma=0.0, lag=0.0, use_delay=True):
    """d angles / d state, 2 x 6, by central differences."""
    H = np.empty((2, 6))
    for i in range(6):
        dx = np.zeros(6)
        dx[i] = _STEP[i]
        diff = (angles(x + dx, node, c, gamma, lag, use_delay)
                - angles(x - dx, node, c, gamma, lag, use_delay))
        diff[0] = wrap(diff[0])
        H[:, i] = diff / (2.0 * _STEP[i])
    return H
