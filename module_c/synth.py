"""Physics-based synthesiser of what one ground microphone hears (plan §11.5, "Physics-Based Harmonic & Doppler
Synthesizer"). It exists because there is no public recording of a Shahed-class or Gerbera-class engine overhead,
and none of a loaded versus an empty multirotor (plan §20, decision 0014).

Every source is one or more harmonic families: a base frequency f (shaft or rotor rotation) with orders k and a
relative level per order, plus a broadband part. What is physical here:
- engine and propeller orders: 2-stroke fires once per revolution per cylinder, 4-stroke every second revolution
  (half orders), a 2-blade propeller passes twice per revolution;
- a loaded multirotor spins sqrt(1 + Mp/M0) faster and loads its blades harder (plan §11.3);
- a moving source: each received sample is emitted at tau with tau = t - r(tau)/c, so the Doppler shift and the
  pass-by S-curve come out of the geometry instead of being imposed;
- spherical spreading (1/r) and ISO 9613-1 air absorption per harmonic, from the event's temperature, humidity and
  pressure; c(T) = 331.3 + 0.606 T.
What is assumed (decision 0033): the relative order levels, the rpm ranges, the source levels and the background
mix. They come from engine and propeller physics and public descriptions, not from measurements of these airframes,
so a model trained on them is only as right as these assumptions.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import signal

from module_c.physics import iso9613_alpha_db_per_m, speed_of_sound

FS = 16_000
MAST_M = 3.0
SPL_AT_FULL_SCALE_DB = 120.0        # same placeholder calibration as edge.py: rms digital 1.0 <-> 120 dB SPL

KINDS = {   # kind -> (DroneClass, PayloadStatus or None)
    "shahed": ("drone_fixed_wing", "armed_or_loaded"),
    "gerbera": ("drone_fixed_wing", "unloaded_or_decoy"),
    "multirotor_loaded": ("drone_multirotor", "armed_or_loaded"),
    "multirotor_empty": ("drone_multirotor", "unloaded_or_decoy"),
    "helicopter": ("aircraft_helicopter", None),
    "light_aircraft": ("aircraft_helicopter", None),
    "car": ("vehicle_road", None),
    "moped": ("vehicle_road", None),
    "chainsaw": ("vehicle_road", None),
    "mower": ("vehicle_road", None),
    "outboard": ("vehicle_road", None),
    "background": ("background_wind", None),
}


@dataclass
class Family:
    f_hz: float                    # base frequency at the source (Hz)
    orders: np.ndarray             # multiples of f_hz
    levels_db: np.ndarray          # relative level of each order (dB)
    jitter_rel: float = 0.002      # std of the rpm fluctuation, relative (Ornstein-Uhlenbeck)
    jitter_tau_s: float = 2.0
    steps_per_min: float = 0.0     # throttle / gear / cutting-load steps per minute
    step_rel: float = 0.0          # std of a step, relative


@dataclass
class Source:
    kind: str
    families: list[Family]
    level_1m_db: float             # overall SPL at 1 m of the tonal part
    broadband_db: float = -10.0    # broadband part relative to the tonal part
    broadband_hz: tuple[float, float] = (500.0, 3000.0)
    meta: dict = field(default_factory=dict)


@dataclass
class Path:
    speed_mps: float
    heading_deg: float
    altitude_m: float
    cpa_east_m: float              # horizontal position of the closest point of approach (node at the origin)
    cpa_north_m: float
    t_cpa_s: float


def _orders(n: int, step: float = 1.0) -> np.ndarray:
    return np.arange(step, n + 1e-9, step)


def _levels(orders: np.ndarray, rolloff_db: float, emphasis: dict, rng, spread_db: float = 2.0) -> np.ndarray:
    lv = -rolloff_db * (orders - orders[0])
    for k, e in emphasis.items():
        lv[np.isclose(orders, k)] += e
    return lv + rng.normal(0, spread_db, len(orders))


def sample_source(kind: str, rng: np.random.Generator) -> Source:
    u = rng.uniform
    if kind == "shahed":        # 4-cyl 2-stroke boxer (MD-550 class), 2-blade prop: BPF = 2 f, firing = 4 f
        f = u(5200, 6300) / 60
        o = _orders(14)
        fam = Family(f, o, _levels(o, 1.8, {1: 0, 2: 8, 4: 12, 6: 4, 8: 7, 12: 3}, rng), 0.002, 3.0)
        return Source(kind, [fam], u(110, 118), -10, (800, 2500), {"rpm": f * 60})
    if kind == "gerbera":       # 2-cyl 2-stroke hobby engine (DLE-60 class): firing = BPF = 2 f, faster roll-off
        f = u(7000, 8500) / 60
        o = _orders(12)
        fam = Family(f, o, _levels(o, 2.8, {1: 2, 2: 12, 4: 5, 6: 2}, rng), 0.003, 2.0)
        return Source(kind, [fam], u(98, 106), -8, (1000, 3500), {"rpm": f * 60})
    if kind in ("multirotor_loaded", "multirotor_empty"):
        loaded = kind == "multirotor_loaded"
        base = u(3500, 9000) / 60                                 # hover rpm of the empty airframe
        m_ratio = u(0.3, 1.0) if loaded else 0.0
        f = base * np.sqrt(1 + m_ratio)                           # plan §11.3: RPM_loaded / RPM_empty = sqrt(1 + Mp/M0)
        o = np.array([1.0, 2, 3, 4, 5, 6, 8, 10, 12])             # shaft orders: imbalance and blade asymmetry (odd,
        emph = {1: -14, 2: 0, 3: -18, 4: (-2 + u(3, 6)) if loaded else -4,   # weak) + 2-blade BPF and its harmonics
                5: -22, 6: -6, 8: -9, 10: -12, 12: -15}
        lv = np.array([emph[k] for k in o]) + rng.normal(0, 1.5, len(o))
        spread = u(0.015, 0.04) if loaded else u(0.005, 0.02)     # rotors fight the load: wider rpm spread
        fams = [Family(f * (1 + rng.normal(0, spread)), o, lv + rng.normal(0, 1.0, len(o)),
                       0.008 if loaded else 0.004, 0.7) for _ in range(4)]
        return Source(kind, fams, u(78, 88) + (2 if loaded else 0), -6, (1500, 5000),
                      {"rpm": f * 60, "payload_ratio": m_ratio})
    if kind == "helicopter":    # main rotor blade passing (blade slap, many orders) + tail rotor + turbine whine
        fm = u(4.5, 6.5) * rng.integers(4, 6)
        om = _orders(40)
        ft = u(70, 120)
        ot = _orders(8)
        fams = [Family(fm, om, _levels(om, 0.6, {}, rng, 1.5), 0.002, 4.0),
                Family(ft, ot, _levels(ot, 3.0, {}, rng, 1.5) - 6, 0.003, 3.0),
                Family(u(3000, 6000), np.array([1.0]), np.array([-18.0]), 0.001, 5.0)]
        return Source(kind, fams, u(122, 132), -4, (300, 2000), {"main_bpf_hz": fm, "tail_bpf_hz": ft})
    if kind == "light_aircraft":    # 4-cyl 4-stroke piston + 2-blade prop: half orders present (WEAKNESSES W6)
        f = u(2200, 2700) / 60
        o = _orders(14, 0.5)
        lv = _levels(o, 1.5, {1: 0, 2: 10, 4: 4}, rng)
        lv[~np.isclose(o % 1, 0)] -= 12
        return Source(kind, [Family(f, o, lv, 0.002, 3.0)], u(115, 125), -10, (500, 2500), {"rpm": f * 60})
    if kind == "car":           # 4-cyl 4-stroke: firing = 2 f, half orders; tyre noise dominates at speed
        f = u(900, 3500) / 60
        o = _orders(16, 0.5)
        lv = _levels(o, 1.2, {2: 8}, rng)
        lv[~np.isclose(o % 1, 0)] -= 8
        return Source(kind, [Family(f, o, lv, 0.02, 1.0, 1.5, 0.12)], u(84, 92), 6, (600, 1500), {"rpm": f * 60})
    if kind == "moped":         # 1-cyl 2-stroke: firing = f; rider throttle
        f = u(4500, 9000) / 60
        o = _orders(16)
        return Source(kind, [Family(f, o, _levels(o, 1.5, {1: 6}, rng), 0.025, 1.0, 10.0, 0.08)], u(92, 100), -6,
                      (800, 3000), {"rpm": f * 60})
    if kind == "chainsaw":      # 1-cyl 2-stroke at high rpm, erratic cutting load
        f = u(9000, 13500) / 60
        o = _orders(12)
        return Source(kind, [Family(f, o, _levels(o, 1.2, {1: 4}, rng), 0.03, 1.0, 15.0, 0.10)], u(105, 112), -3,
                      (1000, 5000), {"rpm": f * 60})
    if kind == "mower":         # 1-cyl 4-stroke: fires every second revolution (order 0.5), blade at order 2
        f = u(2800, 3300) / 60
        o = _orders(16, 0.5)
        return Source(kind, [Family(f, o, _levels(o, 1.0, {0.5: 6, 2: 6}, rng), 0.01, 1.0, 3.0, 0.03)], u(92, 98), -2,
                      (500, 3000), {"rpm": f * 60})
    if kind == "outboard":      # 3-cyl 2-stroke outboard on the river: firing = 3 f
        f = u(3500, 5500) / 60
        o = _orders(15)
        return Source(kind, [Family(f, o, _levels(o, 1.5, {3: 8, 6: 3}, rng), 0.01, 1.0, 1.0, 0.04)], u(95, 103), -4,
                      (500, 2500), {"rpm": f * 60})
    raise ValueError(kind)


def sample_path(kind: str, rng: np.random.Generator, t0: float, t1: float) -> Path:
    """Speeds and heights from the plan (§12.4: Shahed-class 150-185 km/h); distances log-uniform, so near and far
    passes are equally represented."""
    u = rng.uniform
    lu = lambda lo, hi: float(np.exp(rng.uniform(np.log(lo), np.log(hi))))  # noqa: E731
    head = u(0, 360)
    t_cpa = u(t0 + 0.15 * (t1 - t0), t0 + 0.85 * (t1 - t0))
    if kind in ("shahed", "gerbera"):
        v, alt, cpa = (u(42, 52) if kind == "shahed" else u(33, 45)), lu(60, 1200), lu(30, 1500)
    elif kind.startswith("multirotor"):
        v, alt, cpa = u(3, 22), lu(5, 80), lu(3, 120)         # small drones are audible only nearby
    elif kind == "helicopter":
        v, alt, cpa = u(30, 70), lu(150, 900), lu(100, 2500)
    elif kind == "light_aircraft":
        v, alt, cpa = u(45, 70), lu(150, 1500), lu(100, 2500)
    elif kind == "car":
        v, alt, cpa = u(8, 30), 0.8, lu(10, 250)
    elif kind == "moped":
        v, alt, cpa = u(5, 15), 0.8, lu(8, 150)
    elif kind == "outboard":
        v, alt, cpa = u(5, 15), 0.5, lu(20, 300)
    elif kind == "mower":
        v, alt, cpa = u(0, 1.2), 0.5, lu(5, 120)
    else:                                   # chainsaw: stationary
        v, alt, cpa = 0.0, 1.0, lu(8, 150)
    # the closest point of approach lies perpendicular to the heading
    side = rng.choice([-1, 1])
    perp = np.radians(head + 90 * side)
    return Path(v, head, alt, cpa * np.sin(perp), cpa * np.cos(perp), t_cpa)


def _position(path: Path, t: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    h = np.radians(path.heading_deg)
    dt = t - path.t_cpa_s
    return (path.cpa_east_m + path.speed_mps * np.sin(h) * dt, path.cpa_north_m + path.speed_mps * np.cos(h) * dt,
            np.full_like(dt, path.altitude_m))


def _rate(fam: Family, n: int, rng: np.random.Generator) -> np.ndarray:
    """Instantaneous base frequency at the source, sampled at FS: OU jitter plus random steps."""
    nc = n // 160 + 2                                            # 100 Hz control rate
    dt = 0.01
    a = np.exp(-dt / fam.jitter_tau_s)
    x = np.zeros(nc)
    e = rng.normal(0, fam.jitter_rel * np.sqrt(1 - a * a), nc)
    for i in range(1, nc):
        x[i] = a * x[i - 1] + e[i]
    if fam.steps_per_min > 0:
        k = rng.poisson(fam.steps_per_min * nc * dt / 60)
        for s in rng.integers(0, nc, k):
            x[s:] += rng.normal(0, fam.step_rel)
    rate = fam.f_hz * (1 + x)
    return np.interp(np.arange(n) / 160.0, np.arange(nc), rate)


def _colored(n: int, beta: float, rng: np.random.Generator) -> np.ndarray:
    X = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / FS)
    f[0] = f[1]
    y = np.fft.irfft(X / f ** (beta / 2), n)
    return (y / (np.std(y) + 1e-12)).astype(np.float32)


def _band(n: int, lo: float, hi: float, rng: np.random.Generator) -> np.ndarray:
    sos = signal.butter(2, [lo, min(hi, FS / 2 - 100)], btype="band", fs=FS, output="sos")
    y = signal.sosfilt(sos, rng.standard_normal(n))
    return (y / (np.std(y) + 1e-12)).astype(np.float32)


def background(n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Coastal background (digital units) and the mast vibration per second (g). Not a sound class on its own."""
    amb_db = rng.uniform(35, 55)
    x = _colored(n, 1.0, rng) * 10 ** ((amb_db - SPL_AT_FULL_SCALE_DB) / 20)
    t = np.arange(n) / FS
    gust = np.zeros(n, dtype=np.float32)
    wind = rng.uniform(0, 1) ** 2                                # 0 calm .. 1 strong
    if wind > 0.05:
        env = np.clip(1 + 0.8 * _colored(n // 1600 + 2, 2.0, rng), 0, None)
        env = np.interp(np.arange(n) / 1600.0, np.arange(len(env)), env).astype(np.float32)
        lowpass = signal.butter(2, 150, btype="low", fs=FS, output="sos")
        buff = signal.sosfilt(lowpass, rng.standard_normal(n)).astype(np.float32)
        buff /= np.std(buff) + 1e-12
        gust = buff * env * 10 ** ((amb_db + 25 * wind - SPL_AT_FULL_SCALE_DB) / 20)
    x = x + gust
    if rng.uniform() < 0.4:                                      # waves: broadband surges every 6-12 s
        period = rng.uniform(6, 12)
        env = (0.5 + 0.5 * np.sin(2 * np.pi * t / period + rng.uniform(0, 6.3))) ** 3
        x = x + _band(n, 200, 3000, rng) * env.astype(np.float32) * 10 ** ((amb_db + rng.uniform(0, 8) - SPL_AT_FULL_SCALE_DB) / 20)
    if rng.uniform() < 0.3:                                      # stationary mains hum from port machinery
        hz = rng.choice([50.0, 100.0])
        hum = sum(10 ** (-6 * i / 20) * np.sin(2 * np.pi * hz * (i + 1) * t + rng.uniform(0, 6.3)) for i in range(4))
        x = x + hum.astype(np.float32) * 10 ** ((amb_db - rng.uniform(0, 10) - SPL_AT_FULL_SCALE_DB) / 20)
    if rng.uniform() < 0.25:                                     # birds: short chirps without harmonics
        for _ in range(rng.integers(3, 15)):
            s0 = rng.integers(0, max(1, n - FS // 4))
            m = int(FS * rng.uniform(0.05, 0.25))
            fc = rng.uniform(2000, 6000)
            tt = np.arange(m) / FS
            chirp = np.sin(2 * np.pi * (fc * tt + rng.uniform(-3000, 3000) * tt ** 2)) * np.hanning(m)
            x[s0:s0 + m] += (chirp * 10 ** ((amb_db + rng.uniform(5, 20) - SPL_AT_FULL_SCALE_DB) / 20)).astype(np.float32)
    vib = np.clip(wind * rng.uniform(0.1, 0.6) + rng.normal(0, 0.02, n // FS + 1), 0, None)
    return x.astype(np.float32), vib


@dataclass
class Event:
    kind: str
    drone_class: str
    payload: str | None
    audio: np.ndarray                # what the microphone records (digital units)
    windows: list[dict]              # per 1-s window of the event part: truth for evaluation and the node context
    env: dict
    source: Source
    path: Path | None
    pre_roll_s: float


def render(kind: str, rng: np.random.Generator, pre_roll_s: float = 6.0, event_s: float = 24.0,
           env: dict | None = None, source: Source | None = None, path: Path | None = None) -> Event:
    """One event: `pre_roll_s` of background (lets the node's background estimate settle), then the source."""
    cls, payload = KINDS[kind]
    env = env or {"temp_c": rng.uniform(-5, 30), "humidity_pct": rng.uniform(40, 95), "pressure_mbar": rng.uniform(995, 1030)}
    c = float(speed_of_sound(env["temp_c"]))
    n = int((pre_roll_s + event_s) * FS)
    t = np.arange(n) / FS
    bg, vib = background(n, rng)
    sig = np.zeros(n, dtype=np.float64)
    src = None
    if kind != "background":
        src = source or sample_source(kind, rng)
        path = path or sample_path(kind, rng, pre_roll_s, pre_roll_s + event_s)
        # emission time tau(t) = t - r(tau)/c, solved by fixed point on a 100 Hz grid
        tc = np.arange(0, pre_roll_s + event_s + 0.02, 0.01)
        tau = tc.copy()
        for _ in range(4):
            e, nn, z = _position(path, tau)
            r = np.sqrt(e ** 2 + nn ** 2 + (z - MAST_M) ** 2)
            tau = tc - r / c
        e, nn, z = _position(path, tau)
        r = np.maximum(np.sqrt(e ** 2 + nn ** 2 + (z - MAST_M) ** 2), 1.0)
        tau_s = np.interp(t, tc, tau)
        r_s = np.interp(t, tc, r)
        tonal_rms = 10 ** ((src.level_1m_db - SPL_AT_FULL_SCALE_DB) / 20)
        # level split: each order gets its share of the tonal rms at 1 m
        all_lv = np.concatenate([f.levels_db for f in src.families])
        share = 10 ** (all_lv / 20)
        share = share / np.sqrt(np.sum(share ** 2))
        idx = 0
        t_ext0 = -(np.max(r) / c) - 1.0                          # emission times reach back before t = 0
        n_ext = int((pre_roll_s + event_s - t_ext0) * FS) + 2
        for fam in src.families:
            rate = _rate(fam, n_ext, rng)
            phase = 2 * np.pi * np.cumsum(rate) / FS              # phase at emission time t_ext0 + i / FS
            ph = np.interp(tau_s, t_ext0 + np.arange(n_ext) / FS, phase)
            f_mean = fam.f_hz
            for k in fam.orders:
                fk = k * f_mean
                if fk >= FS / 2 - 200 or fk < 20:
                    idx += 1
                    continue
                alpha = float(iso9613_alpha_db_per_m(fk, env["temp_c"], env["humidity_pct"], env["pressure_mbar"]))
                amp = tonal_rms * np.sqrt(2) * share[idx] / r_s * 10 ** (-alpha * r_s / 20)
                sig += amp * np.cos(k * ph + rng.uniform(0, 2 * np.pi))
                idx += 1
        if src.broadband_db > -40:
            lo, hi = src.broadband_hz
            alpha_bb = float(iso9613_alpha_db_per_m(np.sqrt(lo * hi), env["temp_c"], env["humidity_pct"], env["pressure_mbar"]))
            sig += _band(n, lo, hi, rng) * tonal_rms * 10 ** (src.broadband_db / 20) / r_s * 10 ** (-alpha_bb * r_s / 20)
    # per-window truth over the event part
    windows = []
    band = signal.butter(4, [70, 4000], btype="band", fs=FS, output="sos")
    sig_b = signal.sosfilt(band, sig) if src is not None else np.zeros(n)
    bg_b = signal.sosfilt(band, bg)
    for w in range(int(event_s)):
        s0 = int((pre_roll_s + w) * FS)
        s1 = s0 + FS
        tm = pre_roll_s + w + 0.5
        ps, pb = float(np.mean(sig_b[s0:s1] ** 2)), float(np.mean(bg_b[s0:s1] ** 2))
        win = {"t_s": pre_roll_s + w, "snr_db": 10 * np.log10((ps + 1e-30) / (pb + 1e-30)) if src else -99.0,
               "vibration_g": float(vib[min(len(vib) - 1, int(pre_roll_s) + w)])}
        if src is not None:
            # where the sound received at tm was emitted from
            tau_m = float(np.interp(tm, tc, tau))
            e, nn, z = (float(v[0]) for v in _position(path, np.array([tau_m])))
            dist = float(np.sqrt(e ** 2 + nn ** 2 + (z - MAST_M) ** 2))
            h = np.radians(path.heading_deg)
            v_r = -(e * path.speed_mps * np.sin(h) + nn * path.speed_mps * np.cos(h)) / max(dist, 1.0)
            win.update(dist_m=dist, azimuth_deg=float(np.degrees(np.arctan2(e, nn)) % 360),
                       elevation_deg=float(np.degrees(np.arcsin(np.clip((z - MAST_M) / max(dist, 1.0), -1, 1)))),
                       v_radial_mps=float(v_r), src_en_m=(e, nn))
        windows.append(win)
    audio = (sig + bg).astype(np.float32)
    return Event(kind, cls, payload, audio, windows, env, src, path, pre_roll_s)
