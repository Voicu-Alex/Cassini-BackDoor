"""Reference implementation, in Python, of the node DSP of Module B (gates 1-2 + feature extraction, plan §10.3-10.4).

Module C needs frames to train on before Ciobo's firmware streams real ones, and the cloud model must see exactly
what a node would send. This file turns audio into `Frame` objects the way plan §10.4 describes the node:

  gate 1a  2nd-order Butterworth high-pass at 70 Hz            (wind buffeting)
  gate 1b  accelerometer veto when the mast shakes without a harmonic comb
  gate 2a  EMA background spectrum (tau 60 s) subtracted        (stationary hum)
  gate 2b  spectral flatness <= 0.78 (whitened) over 70-2000 Hz (broadband gusts, rain, waves)
  gate 2c  harmonic product spectrum over 4 harmonics, >= 2 present (clanks, bangs, birds)
  then     f0 (lowest fundamental of the comb), doppler slope, H1..H4, 3 band energies, -3 dB width, crest
           factor, SPL -> Frame

It is a reference, not the firmware: Ciobo's fixed-point code decides what nodes really send (decision 0032).
Choices that go beyond the plan text are recorded in decision 0032: gates 2b and 2c read a spectrum from which the
EMA background is subtracted and which is then whitened across frequency (otherwise the spectral tilt of wind passes
gate 2b); the HPS threshold and the two-harmonic rule are calibrated on noise, not values from the plan.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import gcd

import numpy as np
from scipy import ndimage, signal

from module_c.frame import Frame

FS = 16_000
WIN_S = 1.0
F0_MIN, F0_MAX = 50.0, 1000.0
SFM_MAX = 0.78                 # on the whitened spectrum below, where pure noise reads 0.83-0.87. The plan's 0.40 is
                               # for a raw spectrum (noise 0.5-1.0). Calibrated on training recordings only: the
                               # largest value letting through <= 3 % of pure-background windows (decision 0032)
HPS_MIN_DB = 30.0              # HPS peak over its median, 4 harmonics summed; noise tops out near 27 dB (decision 0032)
MIN_HARMONICS = 2              # gate 2c also needs >= 2 of H1..H4 at least 6 dB over the local floor (a lone whistle is no engine)
VIB_VETO_G = 0.30              # gate 1b: mast shake above this without a harmonic comb vetoes the frame
SPL_AT_FULL_SCALE_DB = 120.0   # PLACEHOLDER microphone calibration: a full-scale sine reads 120 dB SPL (decision 0031)


def to_fs(x: np.ndarray, fs_in: int, fs: int = FS) -> np.ndarray:
    """Mono float32 at `fs` (stereo is averaged)."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 2:
        x = x.mean(axis=1)
    if fs_in != fs:
        g = gcd(int(fs_in), int(fs))
        x = signal.resample_poly(x, fs // g, fs_in // g).astype(np.float32)
    return x


@dataclass
class WindowContext:
    """What the node knows besides the audio: environment, geometry from its mic array, time, ids."""
    t_s: float = 0.0                       # window start on the PPS time base
    temp_c: float = 15.0
    humidity_pct: float = 70.0
    pressure_mbar: float = 1013.0
    azimuth_deg: float | None = None       # None: the node has no direction finding (or the source is unknown)
    elevation_deg: float | None = None
    bearing_sigma_deg: float = 15.0
    vibration_g: float = 0.0
    node_id: int = 3
    osnma_status: str = "authenticated"
    gnss_health: str = "ok"
    tdoa_ref: int = 0
    mode: str = "Snapshot"


@dataclass
class WindowResult:
    frame: Frame | None                    # None when gates 1-2 stopped the window (the node sends nothing)
    sfm: float
    hps_db: float
    gate: str                              # "sent" | "gate1b" | "gate2b" | "gate2c" | "silent"
    diag: dict = field(default_factory=dict)


def _parabolic(y: np.ndarray, i: int) -> float:
    """Sub-bin offset of a peak at index i from a parabola through its neighbours (log values)."""
    if i <= 0 or i >= len(y) - 1:
        return 0.0
    a, b, c = y[i - 1], y[i], y[i + 1]
    d = a - 2 * b + c
    return 0.0 if d == 0 else 0.5 * (a - c) / d


class NodeDSP:
    """Streaming node DSP: feed consecutive windows of one microphone; keeps the HPF state and the EMA background."""

    def __init__(self, fs: int = FS, ema_tau_s: float = 60.0, beta: float = 1.0):
        self.fs = fs
        self.n = int(round(WIN_S * fs))
        self.sos = signal.butter(2, 70.0, btype="highpass", fs=fs, output="sos")
        self.zi = signal.sosfilt_zi(self.sos) * 0.0
        self.win = signal.windows.hann(self.n, sym=False)
        self.amp_scale = 2.0 / self.win.sum()                 # |X| -> sine amplitude
        self.psd_scale = 2.0 / (fs * (self.win ** 2).sum())   # |X|^2 -> one-sided PSD (FS^2/Hz)
        self.freqs = np.fft.rfftfreq(self.n, 1.0 / fs)
        self.alpha = 1.0 - np.exp(-WIN_S / ema_tau_s)
        self.beta = beta
        self.bg: np.ndarray | None = None
        band = (self.freqs >= 70) & (self.freqs <= 2000)
        self.sfm_band = band
        cand = np.arange(int(F0_MIN), int(F0_MAX) + 1)
        self.hps_cand = cand.astype(float)
        self.hps_idx = np.stack([np.clip(np.round(cand * r).astype(int), 0, len(self.freqs) - 2) for r in (1, 2, 3, 4)])
        sub_n = self.n // 2
        self.sub_n = sub_n
        self.sub_win = signal.windows.hann(sub_n, sym=False)
        self.sub_freqs = np.fft.rfftfreq(sub_n, 1.0 / fs)

    def reset(self) -> None:
        self.zi = signal.sosfilt_zi(self.sos) * 0.0
        self.bg = None

    def window(self, x: np.ndarray, ctx: WindowContext) -> WindowResult:
        """One 1-second window of raw samples (len == fs) -> WindowResult."""
        y, self.zi = signal.sosfilt(self.sos, x.astype(np.float64), zi=self.zi)        # gate 1a
        rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12)
        if rms < 10 ** (-100 / 20):
            return WindowResult(None, 1.0, 0.0, "silent")
        spec = np.fft.rfft(y * self.win)
        mag = np.abs(spec) * self.amp_scale                     # amplitude spectrum (sine amplitude units)
        power = mag ** 2
        # gate 2a: background subtraction and whitening. The slow background (EMA of the power, tau 60 s) is
        # subtracted (plan §10.4), and what is left is expressed against the local level across frequency (median
        # over 41 Hz): novelty = 1 + max(0, P - max(floor, bg)) / floor. Broadband noise of any colour reads ~1 per
        # bin, stationary hum cancels, and a new tone keeps (1 - alpha) of its strength for as long as it lasts.
        floor = ndimage.median_filter(power, size=41, mode="nearest") + 1e-20
        ref = floor if self.bg is None else np.maximum(floor, self.beta * self.bg)
        self.bg = power.copy() if self.bg is None else (1 - self.alpha) * self.bg + self.alpha * power
        novelty = 1.0 + np.maximum(0.0, power - ref) / floor
        # gate 2b: spectral flatness of the whitened spectrum over 70-2000 Hz (noise ~0.56, tonal << 0.4)
        wb = novelty[self.sfm_band]
        sfm = float(np.exp(np.mean(np.log(wb + 1e-12))) / (np.mean(wb) + 1e-12))
        # gate 2c: harmonic product spectrum on the whitened spectrum (log domain, +-1 bin tolerance)
        cw = np.maximum(novelty, 1e-3)
        cw_max = np.maximum(np.maximum(cw[:-2], cw[1:-1]), cw[2:])
        cw_max = np.concatenate([[cw[0]], cw_max, [cw[-1]]])
        log_hps = np.log10(cw_max[self.hps_idx]).sum(axis=0) * 10.0                    # dB
        k = int(np.argmax(log_hps))
        hps_db = float(log_hps[k] - np.median(log_hps))
        f0_coarse = float(self.hps_cand[k])
        n_harm = int((cw_max[self.hps_idx[:, k]] > 4.0).sum())
        if ctx.vibration_g > VIB_VETO_G and hps_db < HPS_MIN_DB + 6:                  # gate 1b
            return WindowResult(None, sfm, hps_db, "gate1b")
        if sfm > SFM_MAX:
            return WindowResult(None, sfm, hps_db, "gate2b")
        if hps_db < HPS_MIN_DB or n_harm < MIN_HARMONICS:
            return WindowResult(None, sfm, hps_db, "gate2c")
        # Lowest-fundamental rule (decision 0035): the HPS prefers the strongest comb, which is often the blade rate,
        # not the weaker shaft rate below it. If the comb also has energy at f/2 and 3f/2, the fundamental is f/2.
        # Two bin look-ups, so firmware can do the same; it makes H1..H4 the same engine orders for every frame.
        for _ in range(2):
            half = f0_coarse / 2
            if half < F0_MIN:
                break
            a = float(cw_max[int(round(half))])
            b = float(cw_max[int(round(1.5 * f0_coarse))])
            if (a >= 4.0 and b >= 4.0) or max(a, b) >= 10.0:
                f0_coarse = half
            else:
                break

        # f0 refined on the strongest of the first four harmonics
        logp = np.log(power + 1e-20)
        best_r, best_i, best_v = 1, 0, -np.inf
        for r in (1, 2, 3, 4):
            lo, hi = int(np.floor(r * f0_coarse * 0.985)) - 1, int(np.ceil(r * f0_coarse * 1.015)) + 2
            seg = logp[lo:hi]
            if not len(seg):
                continue
            i = lo + int(np.argmax(seg))
            if logp[i] > best_v:
                best_r, best_i, best_v = r, i, logp[i]
        f_peak = (best_i + _parabolic(logp, best_i)) * self.fs / self.n
        f0 = f_peak / best_r
        harm = []
        for r in (1, 2, 3, 4):
            lo, hi = int(np.floor(r * f0 * 0.985)) - 1, int(np.ceil(r * f0 * 1.015)) + 2
            a = float(mag[max(lo, 0):hi].max()) if hi > lo else 0.0
            harm.append(20 * np.log10(a + 1e-9))
        # -3 dB width (Hz) of the strongest harmonic peak, with linear interpolation of the half-power crossings
        half = power[best_i] / 2
        left = best_i
        while left > 0 and power[left - 1] >= half:
            left -= 1
        right = best_i
        while right < len(power) - 1 and power[right + 1] >= half:
            right += 1
        x_left = left - (power[left] - half) / max(power[left] - power[left - 1], 1e-30) if left > 0 else float(left)
        x_right = right + (power[right] - half) / max(power[right] - power[right + 1], 1e-30) if right < len(power) - 1 else float(right)
        bw = (x_right - x_left) * self.fs / self.n
        # band energies (dBFS: a full-scale sine in the band reads 0)
        psd = (np.abs(spec) ** 2) * self.psd_scale
        df = self.fs / self.n

        def band(lo, hi):
            m = (self.freqs >= lo) & (self.freqs < hi)
            return float(10 * np.log10(psd[m].sum() * df / 0.5 + 1e-15))
        bands = (band(50, 250), band(250, 1000), band(1000, 4000))
        crest = float(20 * np.log10(np.max(np.abs(y)) / rms))
        slope = self._doppler_slope(y, f0, best_r)
        spl = 20 * np.log10(rms * np.sqrt(2)) + SPL_AT_FULL_SCALE_DB
        frame = Frame(node_id=ctx.node_id, osnma_status=ctx.osnma_status, gnss_health=ctx.gnss_health,
                      toa_ms_offset=int(round(ctx.t_s * 1000)) % 65536, temp_c=ctx.temp_c,
                      humidity_pct=ctx.humidity_pct, pressure_mbar=ctx.pressure_mbar, f0_hz=f0,
                      doppler_slope_hz_s=slope, harmonics_dbfs=tuple(harm), band_dbfs=bands, bw_hz=bw,
                      crest_db=crest,
                      azimuth_deg=0.0 if ctx.azimuth_deg is None else ctx.azimuth_deg,
                      elevation_deg=0.0 if ctx.elevation_deg is None else max(0.0, ctx.elevation_deg),
                      spl_db=spl, bearing_sigma_deg=ctx.bearing_sigma_deg, vibration_g=ctx.vibration_g,
                      mode=ctx.mode, tdoa_ref=ctx.tdoa_ref)
        return WindowResult(frame, sfm, hps_db, "sent", {"f0_coarse": f0_coarse, "strongest_harmonic": best_r})

    def _doppler_slope(self, y: np.ndarray, f0: float, r: int) -> float:
        """df0/dt from five half-second sub-windows (hop 125 ms), tracked on harmonic r."""
        ts, fs_ = [], []
        hop = self.sub_n // 4
        for s in range(0, self.n - self.sub_n + 1, hop):
            seg = y[s:s + self.sub_n] * self.sub_win
            p = np.log(np.abs(np.fft.rfft(seg)) ** 2 + 1e-20)
            lo, hi = int(np.floor(r * f0 * 0.97 * self.sub_n / self.fs)), int(np.ceil(r * f0 * 1.03 * self.sub_n / self.fs)) + 1
            if hi <= lo + 1:
                continue
            i = lo + int(np.argmax(p[lo:hi]))
            ts.append((s + self.sub_n / 2) / self.fs)
            fs_.append((i + _parabolic(p, i)) * self.fs / self.sub_n / r)
        if len(ts) < 3:
            return 0.0
        return float(np.polyfit(ts, fs_, 1)[0])


def frames_from_audio(x: np.ndarray, contexts: list[WindowContext] | WindowContext, dsp: NodeDSP | None = None
                      ) -> list[WindowResult]:
    """Run consecutive 1-second windows of one recording through the node DSP."""
    dsp = dsp or NodeDSP()
    n = dsp.n
    out = []
    for i in range(len(x) // n):
        ctx = contexts[i] if isinstance(contexts, list) else WindowContext(**{**contexts.__dict__, "t_s": contexts.t_s + i * WIN_S})
        out.append(dsp.window(x[i * n:(i + 1) * n], ctx))
    return out
