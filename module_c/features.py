"""From decoded frames to the inputs of heads 1 and 2 (plan §11.3, decision 0034).

Unpacked per frame (the 19 physical measurements; proposal for open point 8): f0, df0/dt, H1..H4, the 3 band
energies, -3 dB width, crest factor, azimuth, elevation, SPL, bearing sigma, mast vibration, T, humidity, P.

The heads read 16 features derived from them that do not depend on how loud the source is or on where it is:
absolute levels (SPL, H1, band energies) depend on distance and on the microphone, and geometry (azimuth, elevation)
is absent from the public recordings, so a model allowed to see them would learn the dataset instead of the engine.
Geometry, vibration and the history of an event feed the gates (gates.py) instead.

Doppler (plan §11.3) is handled three ways, all causal, so training and live inference see the same thing:
  1. ratios between harmonics do not move with Doppler (all harmonics shift by the same factor);
  2. once an event has passed its closest point of approach, the pass-by Doppler curve of a straight flight is fitted
     to the f0 track, which gives the source frequency and the speed (EventState._scurve);
  3. a velocity from the tracker (hop 5) gives f_source = f_obs (1 - v_r / c).
Gate 4a (ISO 9613-1 compensation of H2..H4) is applied only when the distance is known (WEAKNESSES W4 stays open).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares

from module_c.frame import Frame
from module_c.physics import RHO0, air_density, iso9613_alpha_db_per_m, speed_of_sound

FEATURES = ["f0_obs_hz", "f0_src_hz", "f0_src_norm_hz", "doppler_slope_hz_s", "rel_doppler_slope",
            "hr21_db", "hr31_db", "hr41_db", "hr42_db", "thd_log", "harm_slope_db",
            "e_low_mid_db", "e_high_mid_db", "tonality_db", "bw_hz", "crest_db"]


@dataclass
class EventState:
    """History of one acoustic event at one node (frames with the same node and tdoa_ref, gaps under 10 s)."""
    t: list = field(default_factory=list)
    f0: list = field(default_factory=list)
    slope: list = field(default_factory=list)
    az: list = field(default_factory=list)
    el: list = field(default_factory=list)
    temp_c: float = 15.0
    f_src: float | None = None          # source frequency from the S-curve, once the pass is past its CPA
    speed_mps: float | None = None

    def update(self, t_s: float, fr: Frame, has_doa: bool) -> None:
        self.t.append(t_s)
        self.f0.append(fr.f0_hz)
        self.slope.append(fr.doppler_slope_hz_s)
        self.az.append(fr.azimuth_deg if has_doa else np.nan)
        self.el.append(fr.elevation_deg if has_doa else np.nan)
        self.temp_c = fr.temp_c
        self._scurve()

    def track(self) -> tuple[np.ndarray, np.ndarray]:
        """f0 and df0/dt on one harmonic: the HPS sometimes locks on half or twice the frequency of the event's tone.
        A value more than 0.65 octave from the event's median is moved by one octave when that brings it within 0.35
        octave (Doppler spans under 0.2 octave), so the majority of the frames sets the harmonic."""
        f0, sl = np.asarray(self.f0, dtype=float), np.asarray(self.slope, dtype=float)
        if len(f0) < 3:
            return f0, sl
        ref = float(np.median(f0))
        k = np.ones_like(f0)
        off = np.abs(np.log2(np.maximum(f0, 1e-6) / ref))
        for m in (2.0, 0.5):
            move = (off > 0.65) & (np.abs(np.log2(np.maximum(f0 * m, 1e-6) / ref)) < 0.35)
            k[move] = m
        return f0 * k, sl * k

    def _scurve(self) -> None:
        """Fit the pass-by Doppler curve of a straight, constant-speed flight to the f0 track:
        f_obs(t) = f_src c / (c - v_r(t)),  v_r(t) = -v^2 (t - t_cpa) / sqrt(d^2 + v^2 (t - t_cpa)^2).
        Three starting points; accepted when the closest approach lies inside the track with >= 4 s after it, the
        track falls by >= 1 %, and both the residual and the standard error of f_src are under 1 % of f_src. Gives the rest-frame f_src and the speed v."""
        n = len(self.f0)
        if n < 8:
            return
        f, slope = self.track()
        if np.max(f) / max(np.min(f), 1e-6) > 1.45:                # an octave jump: not one continuous tone
            return
        third = max(2, n // 3)
        if (np.median(f[:third]) - np.median(f[-third:])) / np.median(f[:third]) < 0.01:
            return
        t = np.asarray(self.t) - self.t[0]
        c = float(speed_of_sound(self.temp_c))

        def resid(p):
            fs, v, d, tc = p
            x = v * (t - tc)
            vr = -v * x / np.sqrt(d * d + x * x)
            return fs * c / (c - vr) - f

        if n < 8:
            return
        tc0 = float(t[int(np.argmin(slope))])
        lo, hi = [0.6 * float(f.min()), 1.0, 10.0, float(t[0]) - 60], [1.4 * float(f.max()), 120.0, 8000.0, float(t[-1]) + 60]
        best = None
        for p0 in ([float(np.median(f)), 30.0, 300.0, tc0], [float(np.median(f)), 45.0, 700.0, float(t.mean())],
                   [float(np.median(f)), 12.0, 80.0, float(t.mean())]):
            p0 = [min(max(a, l + 1e-6), h - 1e-6) for a, l, h in zip(p0, lo, hi)]
            sol = least_squares(resid, p0, bounds=(lo, hi))
            if best is None or sol.cost < best.cost:
                best = sol
        fs, v, d, tc = best.x
        res = best.fun
        rms = float(np.sqrt(np.mean(res ** 2)))
        dof = max(len(res) - 4, 1)
        try:
            cov = np.linalg.inv(best.jac.T @ best.jac) * float(res @ res) / dof
            sd_fs = float(np.sqrt(max(cov[0, 0], 0.0)))
        except np.linalg.LinAlgError:
            return
        # accept only a well-determined fit whose closest approach lies inside the track, with >= 4 s after it
        if rms > 0.01 * fs or sd_fs > 0.01 * fs or not (t[0] + 1.0 <= tc <= t[-1] - 4.0):
            return
        self.f_src, self.speed_mps = float(fs), float(v)

    # ---- statistics for gates 3a, 3b and 4b ----
    def jitter_hz_s2(self, last: int = 8) -> float:
        """Std of the change of df0/dt per second over the recent frames (plan §10.4 gate 3a). NaN if < 4 frames."""
        t, s = np.asarray(self.t[-last:]), self.track()[1][-last:]
        if len(t) < 4:
            return float("nan")
        dt = np.diff(t)
        ok = dt <= 3.0
        if ok.sum() < 3:
            return float("nan")
        return float(np.std(np.diff(s)[ok] / dt[ok]))

    def is_stationary(self) -> bool:
        """Gate 3b: >= 5 s of a steady tone with no Doppler change and (with direction finding) no bearing sweep."""
        if len(self.t) < 5 or self.t[-1] - self.t[0] < 5:
            return False
        f0, sl = self.track()
        steady = abs(float(np.median(sl))) < 0.1 and (np.ptp(f0) / np.median(f0)) < 0.005
        az = np.asarray(self.az)
        if np.isfinite(az).sum() >= 5:
            rate = np.abs(np.diff(np.unwrap(np.radians(az[np.isfinite(az)])))) / np.maximum(np.diff(np.asarray(self.t)[np.isfinite(az)]), 1e-3)
            steady = steady and float(np.degrees(np.median(rate))) < 0.2
        return bool(steady)

    def low_elevation(self) -> bool:
        """Gate 4b: every frame of the event so far (>= 3) arrived below 5 degrees."""
        el = np.asarray(self.el)
        el = el[np.isfinite(el)]
        return len(el) >= 3 and bool(np.all(el < 5.0))


def frame_features(fr: Frame, ev: EventState | None = None, v_radial_mps: float | None = None,
                   dist_m: float | None = None) -> tuple[np.ndarray, dict]:
    """16 head inputs plus the physical values the `detection` message reports (f0_dedoppler, est_rpm, c, thd)."""
    c = float(speed_of_sound(fr.temp_c))
    f0 = fr.f0_hz
    if v_radial_mps is not None:
        f_src, method = f0 * (1 - v_radial_mps / c), "velocity_feedback"
    elif ev is not None and ev.f_src is not None:
        f_src, method = ev.f_src, "scurve"
    else:
        f_src, method = f0, "none"
    rho = air_density(fr.pressure_mbar, fr.temp_c, fr.humidity_pct)
    h = np.asarray(fr.harmonics_dbfs, dtype=float)
    if dist_m is not None:                                    # gate 4a: undo the extra air absorption of H2..H4
        alpha = iso9613_alpha_db_per_m(f0 * np.arange(1, 5), fr.temp_c, fr.humidity_pct, fr.pressure_mbar)
        h = h + (alpha - alpha[0]) * dist_m
    amp = 10 ** (h / 20)
    thd = float(np.sqrt(np.sum(amp[1:] ** 2)) / max(amp[0], 1e-9))
    e = np.asarray(fr.band_dbfs, dtype=float)
    harm_pow = np.sum(amp ** 2 / 2)
    band_pow = np.sum(10 ** (e / 10) * 0.5)
    x = np.array([
        f0, f_src, f_src * np.sqrt(rho / RHO0), fr.doppler_slope_hz_s, fr.doppler_slope_hz_s / max(f0, 1e-6),
        h[1] - h[0], h[2] - h[0], h[3] - h[0], h[3] - h[1], np.log10(thd + 1e-6), float(np.polyfit([1, 2, 3, 4], h, 1)[0]),
        e[0] - e[1], e[2] - e[1], float(np.clip(10 * np.log10(harm_pow / max(band_pow, 1e-30)), -60, 6)),
        fr.bw_hz, fr.crest_db], dtype=float)
    info = {"f0_obs_hz": f0, "f0_dedoppler_hz": f_src, "dedoppler_method": method, "c_sound_mps": c,
            "thd_ratio": thd, "rho": rho}
    return x, info


def est_rpm(cls: str, f_src_hz: float) -> float:
    """Engine or motor speed from the source fundamental. Assumption (decision 0034): a multirotor's f0 is the
    blade-passing frequency of 2-blade propellers (rpm = 30 f0); a fixed-wing engine of 4,000-10,000 rpm turns at
    67-167 Hz, so a fixed-wing f0 under 160 Hz is the shaft rate (rpm = 60 f0) and above it the blade rate."""
    if cls == "drone_fixed_wing" and f_src_hz < 160.0:
        return 60.0 * f_src_hz
    return 30.0 * f_src_hz
