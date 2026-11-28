"""Cloud noise gates 3 and 4 (plan §10.4, decision 0013), applied after head 1. As built (decision 0034):

  3a  RPM jitter: a frame of an event whose df0/dt changes by more than 15 Hz/s^2 (std over the last 8 frames) is
      a hand-throttled or loaded ground engine (moped, chainsaw), not an autopilot -> vehicle_road.
  3b  Stationary: >= 5 s with no Doppler change, f0 steady within 0.5 % and (with direction finding) no bearing
      sweep -> a parked engine or a mower, not a fixed-wing drone -> vehicle_road. Applied to fixed-wing only:
      a multirotor can hover, and hovering near a site is exactly what must not be vetoed.
  4a  ISO 9613-1 compensation of the harmonics, only when the distance is known (features.py; WEAKNESSES W4).
  4b  Elevation: every frame of the event (>= 3) arrived below 5 degrees -> on the ground or on the water ->
      vehicle_road. Needs a node with direction finding. The OSM road and waterway mask of the plan needs the node
      position and Module A's map and is not built.

Thresholds 3a (15 Hz/s^2) and 4b (5 degrees) are the plan's; the 3b numbers are this module's.
"""
from __future__ import annotations

import numpy as np

from module_c.features import EventState

AIRBORNE = ("drone_fixed_wing", "drone_multirotor", "aircraft_helicopter")
DRONES = ("drone_fixed_wing", "drone_multirotor")
JITTER_MAX_HZ_S2 = 15.0


def stats(ev: EventState | None) -> dict:
    """What the gates need from an event's history, at the time of its latest frame."""
    if ev is None:
        return {"jitter_hz_s2": float("nan"), "stationary": False, "low_elevation": False}
    return {"jitter_hz_s2": ev.jitter_hz_s2(), "stationary": ev.is_stationary(), "low_elevation": ev.low_elevation()}


def decide(cls: str, st: dict, has_doa: bool) -> tuple[str, str | None]:
    """(class after gates, name of the gate that changed it, or None)."""
    j = st["jitter_hz_s2"]
    if cls in DRONES and np.isfinite(j) and j > JITTER_MAX_HZ_S2:
        return "vehicle_road", "gate3a"
    if cls == "drone_fixed_wing" and st["stationary"]:
        return "vehicle_road", "gate3b"
    if has_doa and cls in AIRBORNE and st["low_elevation"]:
        return "vehicle_road", "gate4b"
    return cls, None


def apply(cls: str, ev: EventState | None, has_doa: bool) -> tuple[str, str | None]:
    return decide(cls, stats(ev), has_doa)
