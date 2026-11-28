"""Multi-node TDOA position solver (plan §10.6; C_TDOA, Flavius & Ciobo, in ARCHITECTURE_FLOW.md).

For nodes i at positions p_i hearing the same sound at times t_i:  c(T) (t_i - t_ref) = |x - p_i| - |x - p_ref|.
Solved by non-linear least squares (scipy `least_squares`), with c(T) = 331.3 + 0.606 T. Bearings (DOA) can be added
as extra residuals. Returns the position and its 2x2 covariance from the Jacobian.

Not wired into `detection` yet: the message has no position field (CONTRACTS open point 2), and matching "the same
sound" across nodes from 23-byte frames is WEAKNESSES W3. This is the building block for whichever answer the team
picks, with a test in selftest.py.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares

from module_c.physics import speed_of_sound


def solve(nodes_en_m: np.ndarray, toa_s: np.ndarray, temp_c: float = 15.0, bearings_deg: np.ndarray | None = None,
          bearing_sigma_deg: float = 5.0, toa_sigma_s: float = 1e-3, x0: np.ndarray | None = None
          ) -> tuple[np.ndarray, np.ndarray, float]:
    """nodes_en_m: (N, 2) east/north metres; toa_s: (N,) arrival times; bearings_deg: (N,) or None (true north,
    clockwise, from node to source: an assumption, CONTRACTS open point 3). Returns (xy, cov_2x2, rms residual m)."""
    p = np.asarray(nodes_en_m, dtype=float)
    t = np.asarray(toa_s, dtype=float)
    if len(p) < 3 and bearings_deg is None:
        raise ValueError("TDOA needs >= 3 nodes, or bearings")
    c = float(speed_of_sound(temp_c))
    ref = int(np.argmin(t))
    sig_r = c * toa_sigma_s

    def resid(x):
        d = np.hypot(*(x - p).T)
        r = [((d - d[ref]) - c * (t - t[ref]))[np.arange(len(p)) != ref] / sig_r]
        if bearings_deg is not None:
            az = np.degrees(np.arctan2(x[0] - p[:, 0], x[1] - p[:, 1]))
            err = (az - np.asarray(bearings_deg) + 180) % 360 - 180
            r.append(err / bearing_sigma_deg)
        return np.concatenate(r)

    start = p.mean(axis=0) + 50.0 if x0 is None else np.asarray(x0, float)
    sol = least_squares(resid, start, method="lm" if len(resid(start)) >= 2 else "trf")
    j = sol.jac
    cov = np.linalg.pinv(j.T @ j)
    d = np.hypot(*(sol.x - p).T)
    rms = float(np.sqrt(np.mean(((d - d[ref]) - c * (t - t[ref])) ** 2)))
    return sol.x, cov, rms
