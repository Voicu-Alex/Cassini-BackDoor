"""What the nodes report for a set of simulated flights: `detection` messages.

The physics that matters to the tracker is here:

- A node hears the drone where it was when the sound left it. The direction reported
  at time t is the direction to the drone's position at t - r / c.
- A node hears a drone only up to a limited range, less reliably near the limit.
- The direction is noisy, more so far away, and the frame stores it in whole degrees
  (9 bits of azimuth and 7 bits of elevation, docs/CONTRACTS.md).

There are two sets of numbers (SensorModel.profile):

- "assumed": the numbers written in SensorModel. The reliable range of 2 km is the
  upper value in WEAKNESSES.md W2 (1.5 to 2.0 km); the 4 degree bearing sigma is the
  value in the `detection` example. The frame period, the range for a small multirotor
  and the shape of the fall-off with range are not written anywhere in the plan.
- "module_c": what Module C's own pipeline does (SensorModel.module_c()). The numbers
  are in data/module_c_sensor.json, measured by tools/module_c_curves.py on Module C's
  synthesiser, node DSP and service: one frame a second, a signal-to-noise ratio that
  falls with distance and differs from node to node, detection and bearing sigma that
  follow from it. They are only as right as that synthesiser.
"""
from __future__ import annotations

import json
import os
import weakref
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from scipy.signal import lfilter

from ..contracts import Detection
from .targets import Trajectory
from .world import World

MODULE_C_FILE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data",
                                              "module_c_sensor.json"))
MODULE_C_KIND = {"shahed": "shahed", "decoy": "gerbera", "multirotor": "multirotor"}


# detections that no drone made; the tracker must not know, the evaluation must
_FALSE = weakref.WeakSet()


def is_false_alarm(det: Detection) -> bool:
    return det in _FALSE


@lru_cache(maxsize=1)
def module_c_numbers() -> dict:
    with open(MODULE_C_FILE, encoding="utf-8") as handle:
        return json.load(handle)


@dataclass
class SensorModel:
    profile: str = "assumed"               # "assumed" or "module_c"
    frame_period_s: float = 2.0
    range_m: dict = field(default_factory=lambda: {"shahed": 2000.0, "decoy": 2000.0, "multirotor": 600.0})
    sigma_near_deg: float = 3.0            # bearing sigma close to the node
    sigma_far_deg: float = 6.0             # bearing sigma at the nominal range
    sigma_report_factor: float = 1.0       # reported sigma / true sigma (1 = the node is honest)
    min_elevation_deg: float = 0.0         # noise gate 4b drops directions below this (plan: 5)
    c_sound: float = 340.4
    p_class_correct: float = 0.92
    payload_accuracy: float = 0.85         # share of (node, drone) pairs with the right payload call
    false_alarms_per_node_day: float = 1.0
    gnss_health: str = "ok"

    # --- profile "module_c" only -----------------------------------------------------
    stamp_offset_s: float = 0.0            # t_utc minus the time the reported direction was received
    source_level_sd_db: float = 2.3        # a louder or quieter engine: the same at every node
    # nothing was detected beyond these distances in the measurement, so nothing is simulated beyond them
    max_range_m: dict = field(default_factory=lambda: {"shahed": 5500.0, "decoy": 5500.0, "multirotor": 750.0})
    false_bursts_per_node_hour: float = 0.0   # non-drone sounds called a drone, per node
    false_burst_sizes: tuple = ((1, 49), (2, 9), (3, 1), (4, 1), (5, 1))   # frames in a burst, relative frequency
    false_p_multirotor: float = 0.73       # share of false drone frames called a multirotor

    @classmethod
    def module_c(cls, false_alarms: float = 1.0, **changes) -> "SensorModel":
        """Module C as measured. `false_alarms` scales its false-alarm rate: 1.0 is the
        rate it measured on ESC-50 clips (28.4 false drone frames per hour of non-drone
        sounds, in 21.9 bursts), which it calls pessimistic, because a node does not
        hear a confusable sound every second of the night."""
        fa = module_c_numbers()["false_alarms"]
        return cls(profile="module_c", frame_period_s=1.0, stamp_offset_s=-0.5, c_sound=336.8,
                   false_alarms_per_node_day=0.0,
                   false_bursts_per_node_hour=false_alarms * fa["clips_with_a_drone_frame"] / fa["audio_hours"],
                   **changes)


def _p_detect(r, nominal):
    """0.95 up to half the nominal range, 0.5 at the nominal range, 0 beyond 1.25 x."""
    x = np.asarray(r) / nominal
    return np.interp(x, [0.0, 0.5, 1.0, 1.25], [0.95, 0.95, 0.5, 0.0])


def detect(world: World, flights: list[Trajectory], sensor: SensorModel, rng: np.random.Generator,
           t_start: float | None = None, t_end: float | None = None, epoch: float = 0.0) -> list[Detection]:
    """All detections of `flights` by the nodes of `world`, sorted by time.

    Simulation time is in seconds; `epoch` is added to make POSIX timestamps.
    """
    t_start = min(f.t0 for f in flights) if t_start is None else t_start
    t_end = max(f.t_end for f in flights) if t_end is None else t_end
    if sensor.profile == "module_c":
        return _detect_module_c(world, flights, sensor, rng, t_start, t_end, epoch)
    c = sensor.c_sound
    out: list[Detection] = []
    for node in world.nodes:
        phase = rng.uniform(0.0, sensor.frame_period_s)
        frames = np.arange(t_start + phase, t_end, sensor.frame_period_s)
        if frames.size == 0:
            continue
        s = node.pos
        for flight in flights:
            nominal = sensor.range_m[flight.kind] * node.range_factor
            if np.linalg.norm(flight.pos - s, axis=1).min() > 1.25 * nominal:
                continue
            # time at which the sound heard at each frame left the drone
            te = frames.copy()
            for _ in range(8):
                te = frames - np.linalg.norm(flight.position(te) - s, axis=1) / c
            d = flight.position(te) - s
            r = np.linalg.norm(d, axis=1)
            r_h = np.hypot(d[:, 0], d[:, 1])
            elev = np.degrees(np.arctan2(d[:, 2], r_h))
            heard = (flight.flying(te) & (rng.random(frames.size) < _p_detect(r, nominal))
                     & (elev >= sensor.min_elevation_deg))
            if not heard.any():
                continue
            bearing = np.degrees(np.arctan2(d[:, 0], d[:, 1]) + node.gamma)
            sigma = sensor.sigma_near_deg + (sensor.sigma_far_deg - sensor.sigma_near_deg) * np.minimum(r / nominal, 1.25) ** 2
            payload_right = rng.random() < sensor.payload_accuracy
            for i in np.flatnonzero(heard):
                spread = sigma[i] / np.cos(np.radians(min(elev[i], 80.0)))
                b = round(bearing[i] + rng.normal(0.0, spread)) % 360
                e = int(np.clip(round(elev[i] + rng.normal(0.0, sigma[i])), 0, 90))
                closeness = 1.0 - min(r[i] / nominal, 1.25) / 1.25
                if rng.random() < sensor.p_class_correct:
                    cls, conf = flight.cls, float(np.clip(0.60 + 0.35 * closeness + rng.normal(0.0, 0.04), 0.35, 0.99))
                else:
                    cls, conf = "aircraft_helicopter", float(rng.uniform(0.4, 0.6))
                armed = flight.armed if payload_right else not flight.armed
                out.append(Detection(
                    node_id=node.node_id, t=epoch + float(frames[i]), lat=node.lat, lon=node.lon,
                    alt_m=node.alt_m, hpe_m=1.5, bearing_deg=float(b),
                    bearing_sigma_deg=float(np.clip(round(sigma[i] * sensor.sigma_report_factor), 1, 16)),
                    elevation_deg=float(e), cls=cls, class_conf=round(conf, 3), health=sensor.gnss_health,
                    payload_status="armed_or_loaded" if armed else "unloaded_or_decoy",
                    payload_conf=round(float(np.clip(0.6 + 0.3 * closeness, 0.5, 0.95)), 3),
                    c_sound_mps=c))
        # false alarms: something the gates let through
        n_false = rng.poisson(sensor.false_alarms_per_node_day * (t_end - t_start) / 86400.0)
        for _ in range(n_false):
            out.append(Detection(
                node_id=node.node_id, t=epoch + float(rng.uniform(t_start, t_end)), lat=node.lat, lon=node.lon,
                alt_m=node.alt_m, hpe_m=1.5, bearing_deg=float(rng.integers(360)), bearing_sigma_deg=6.0,
                elevation_deg=float(rng.integers(5, 30)), cls="drone_fixed_wing",
                class_conf=round(float(rng.uniform(0.4, 0.7)), 3), health=sensor.gnss_health, c_sound_mps=c))
            _FALSE.add(out[-1])
    out.sort(key=lambda det: det.t)
    return out


def _by_distance(table: dict, key: str, r: np.ndarray, default: float) -> np.ndarray:
    """A measured value per distance bin of data/module_c_sensor.json, at distances r.
    Bins without enough windows take the nearest bin that has a value."""
    edges = np.asarray(module_c_numbers()["edges_m"], dtype=float)
    values = np.array([np.nan if v is None else v for v in table[key]], dtype=float)
    known = np.flatnonzero(~np.isnan(values))
    if known.size == 0:
        return np.full(len(r), default)
    which = np.clip(np.searchsorted(edges, r) - 1, 0, len(values) - 1)
    nearest = known[np.abs(known[None, :] - which[:, None]).argmin(axis=1)]
    return values[nearest]


def _detect_module_c(world: World, flights: list[Trajectory], sensor: SensorModel, rng: np.random.Generator,
                     t_start: float, t_end: float, epoch: float) -> list[Detection]:
    """Detections as Module C's pipeline produces them (see the module docstring)."""
    numbers = module_c_numbers()
    c = sensor.c_sound
    period = sensor.frame_period_s
    out: list[Detection] = []
    loudness = [rng.normal(0.0, sensor.source_level_sd_db) for _ in flights]
    for node in world.nodes:
        starts = np.arange(t_start + rng.uniform(0.0, period), t_end, period)       # window starts
        if starts.size == 0:
            continue
        heard_at = starts - sensor.stamp_offset_s        # when the reported direction reached the node
        s = node.pos
        for flight, loud in zip(flights, loudness):
            table = numbers["kinds"][MODULE_C_KIND[flight.kind]]
            m = table["model"]
            if np.linalg.norm(flight.pos - s, axis=1).min() > sensor.max_range_m[flight.kind]:
                continue
            te = heard_at.copy()
            for _ in range(8):
                te = heard_at - np.linalg.norm(flight.position(te) - s, axis=1) / c
            d = flight.position(te) - s
            r = np.maximum(np.linalg.norm(d, axis=1), 1.0)
            elev = np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1])))
            # signal-to-noise ratio: distance, this engine, this node tonight, gusts
            night = rng.normal(0.0, np.sqrt(max(m["snr_between_passes_sd_db"] ** 2 - sensor.source_level_sd_db ** 2, 0.0)))
            rho = float(np.exp(-period / m["snr_within_pass_tau_s"]))
            gusts = lfilter([np.sqrt(1.0 - rho * rho)], [1.0, -rho], rng.standard_normal(starts.size))
            gusts = m["snr_within_pass_sd_db"] * (gusts + rho ** np.arange(1, starts.size + 1) * rng.standard_normal())
            km = r / 1000.0
            snr = m["snr_1km_db"] - 20.0 * np.log10(km) - m["absorption_db_per_km"] * (km - 1.0) + loud + night + gusts
            closing = np.einsum("ij,ij->i", flight.velocity(te), -d) > 0.0
            lg = m["detect_logit"]
            score = lg["intercept"] + lg["per_db"] * np.clip(snr, *lg["snr_clip_db"]) + lg["approaching"] * closing
            heard = (flight.flying(te) & (rng.random(starts.size) < 1.0 / (1.0 + np.exp(-score)))
                     & (r <= sensor.max_range_m[flight.kind]) & (elev >= sensor.min_elevation_deg))
            if not heard.any():
                continue
            idx = np.flatnonzero(heard)
            sigma = np.clip(15.0 - 0.5 * snr[idx], 2.0, 15.0)                      # Module C's rule
            bearing = np.degrees(np.arctan2(d[idx, 0], d[idx, 1]) + node.gamma) + rng.normal(0.0, sigma)
            elevation = np.clip(np.round(elev[idx] + rng.normal(0.0, sigma / 2.0)), 0, 90)
            right_class = rng.random(idx.size) < _by_distance(table, "p_right_class", r[idx], 0.95)
            conf = np.clip(_by_distance(table, "class_conf", r[idx], 0.9) + rng.normal(0.0, 0.03, idx.size), 0.35, 0.99)
            decided = rng.random(idx.size) < _by_distance(table, "payload_decided", r[idx], 0.99)
            right_payload = rng.random(idx.size) < _by_distance(table, "payload_right", r[idx], 0.9)
            payload_conf = np.clip(_by_distance(table, "payload_conf", r[idx], 0.95), 0.6, 0.999)
            other = {"drone_fixed_wing": "drone_multirotor", "drone_multirotor": "drone_fixed_wing"}
            for k, i in enumerate(idx):
                armed = flight.armed if right_payload[k] else not flight.armed
                status = ("armed_or_loaded" if armed else "unloaded_or_decoy") if decided[k] else "unknown"
                out.append(Detection(
                    node_id=node.node_id, t=epoch + float(starts[i]), lat=node.lat, lon=node.lon, alt_m=node.alt_m,
                    hpe_m=1.5, bearing_deg=float(round(bearing[k]) % 360),
                    bearing_sigma_deg=float(np.clip(round(sigma[k] * sensor.sigma_report_factor), 0, 15)),
                    elevation_deg=float(elevation[k]), cls=flight.cls if right_class[k] else other[flight.cls],
                    class_conf=round(float(conf[k]), 3), health=sensor.gnss_health, payload_status=status,
                    payload_conf=round(float(payload_conf[k]), 3) if decided[k] else 0.0, c_sound_mps=c))
        # other sounds that the service calls a drone: one source, one direction, a few frames in a row
        sizes = np.array([size for size, _ in sensor.false_burst_sizes])
        weights = np.array([w for _, w in sensor.false_burst_sizes], dtype=float)
        for _ in range(rng.poisson(sensor.false_bursts_per_node_hour * (t_end - t_start) / 3600.0)):
            first = rng.integers(starts.size)
            azimuth, low = rng.uniform(0.0, 360.0), rng.uniform(0.0, 30.0)
            cls = "drone_multirotor" if rng.random() < sensor.false_p_multirotor else "drone_fixed_wing"
            status = str(rng.choice(["armed_or_loaded", "unloaded_or_decoy"]))
            for i in range(first, min(first + int(rng.choice(sizes, p=weights / weights.sum())), starts.size)):
                out.append(Detection(
                    node_id=node.node_id, t=epoch + float(starts[i]), lat=node.lat, lon=node.lon, alt_m=node.alt_m,
                    hpe_m=1.5, bearing_deg=float(round(azimuth + rng.normal(0.0, 15.0)) % 360), bearing_sigma_deg=15.0,
                    elevation_deg=float(np.clip(round(low + rng.normal(0.0, 7.5)), 0, 90)), cls=cls,
                    class_conf=round(float(rng.uniform(0.4, 0.9)), 3), health=sensor.gnss_health,
                    payload_status=status, payload_conf=round(float(rng.uniform(0.6, 0.95)), 3), c_sound_mps=c))
                _FALSE.add(out[-1])
    out.sort(key=lambda det: det.t)
    return out
