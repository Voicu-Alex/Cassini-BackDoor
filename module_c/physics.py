"""Acoustic physics shared by the synthesiser (synth.py), the cloud gates (gates.py) and the features (features.py).

All formulas are the ones quoted in PROJECT_PLAN §10.6 and §11.3, plus ISO 9613-1 for air absorption.
"""
from __future__ import annotations

import numpy as np

R_DRY_AIR = 287.058          # J/(kg K)
RHO0 = 1.225                 # kg/m3, ISA sea level 15 degC


def speed_of_sound(temp_c: float | np.ndarray) -> float | np.ndarray:
    """c(T) = 331.3 + 0.606 T  (m/s), plan §10.6."""
    return 331.3 + 0.606 * np.asarray(temp_c, dtype=float)


def air_density(pressure_mbar: float, temp_c: float, humidity_pct: float = 0.0) -> float:
    """rho(P, T, H): moist-air density from the partial pressures of dry air and water vapour (kg/m3)."""
    t_k = temp_c + 273.15
    p_sat = 6.1078 * 10 ** (7.5 * temp_c / (temp_c + 237.3))          # hPa, Tetens
    p_v = humidity_pct / 100.0 * p_sat
    p_d = pressure_mbar - p_v
    return (p_d * 100) / (R_DRY_AIR * t_k) + (p_v * 100) / (461.495 * t_k)


def iso9613_alpha_db_per_m(f_hz: float | np.ndarray, temp_c: float, humidity_pct: float,
                           pressure_mbar: float = 1013.25) -> np.ndarray:
    """Atmospheric absorption coefficient (dB/m), ISO 9613-1:1993, eq. (3)-(6) and Annex B for the humidity."""
    f = np.asarray(f_hz, dtype=float)
    t = temp_c + 273.15
    t0, t01, pr = 293.15, 273.16, 101.325
    pa = pressure_mbar / 10.0                                          # kPa
    c_sat = -6.8346 * (t01 / t) ** 1.261 + 4.6151
    h = humidity_pct * 10 ** c_sat * (pr / pa)                         # molar concentration of water vapour, %
    fr_o = (pa / pr) * (24 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
    fr_n = (pa / pr) * (t / t0) ** -0.5 * (9 + 280 * h * np.exp(-4.170 * ((t / t0) ** (-1 / 3) - 1)))
    return 8.686 * f ** 2 * (1.84e-11 * (pr / pa) * (t / t0) ** 0.5
                             + (t / t0) ** -2.5 * (0.01275 * np.exp(-2239.1 / t) / (fr_o + f ** 2 / fr_o)
                                                  + 0.1068 * np.exp(-3352.0 / t) / (fr_n + f ** 2 / fr_n)))


def doppler_factor(v_radial_mps: float | np.ndarray, c: float) -> np.ndarray:
    """f_obs / f_source for a source approaching at v_radial (positive = approaching): c / (c - v_r)."""
    return c / (c - np.asarray(v_radial_mps, dtype=float))


def scurve_source_frequency(f_plus: float, f_minus: float, c: float) -> tuple[float, float]:
    """Pass-by S-curve (plan §11.3): rest-frame f = 2 f+ f- / (f+ + f-), speed v = c (f+ - f-) / (f+ + f-)."""
    return 2 * f_plus * f_minus / (f_plus + f_minus), c * (f_plus - f_minus) / (f_plus + f_minus)


def dedoppler_with_velocity(f_obs: float, v_radial_mps: float, c: float) -> float:
    """Velocity feedback (plan §11.3, hop 5): f_source = f_obs (1 - v_r / c), v_r positive when approaching."""
    return f_obs * (1 - v_radial_mps / c)


def enu_m(lat: float, lon: float, lat0: float, lon0: float) -> tuple[float, float]:
    """Local east/north metres from (lat0, lon0); fine at the few-km scale of one node's horizon."""
    east = np.radians(lon - lon0) * 6_371_000.0 * np.cos(np.radians(lat0))
    north = np.radians(lat - lat0) * 6_371_000.0
    return float(east), float(north)


def radial_speed_towards(node_lat: float, node_lon: float, src_lat: float, src_lon: float,
                         speed_mps: float, heading_deg: float) -> float:
    """Component of a source's horizontal velocity along the line towards the node (positive = approaching)."""
    e, n = enu_m(node_lat, node_lon, src_lat, src_lon)
    d = np.hypot(e, n)
    if d < 1.0:
        return 0.0
    ve, vn = speed_mps * np.sin(np.radians(heading_deg)), speed_mps * np.cos(np.radians(heading_deg))
    return float((ve * e + vn * n) / d)
