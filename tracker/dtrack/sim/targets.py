"""Simulated drones: who flies, from where, to which site, along which route.

Speeds are the plan's (section 12.4): 150 to 185 km/h for Shahed-class drones and
40 to 80 km/h for small drones. Everything else in the attacker model (how often a
route has a dog-leg, a zig-zag or a loiter, how sites are chosen) is an assumption
of this simulator, written out in AttackerModel so that it can be varied.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..measure import wrap
from .world import World

KMH = 1.0 / 3.6


@dataclass
class Trajectory:
    t: np.ndarray            # (K,) seconds
    pos: np.ndarray          # (K, 3) east, north, up
    kind: str                # shahed | decoy | multirotor
    cls: str                 # DroneClass the acoustic ML should report
    armed: bool
    target_site: str | None  # site_id it flies to, or None if it only passes through
    label: str = ""
    zigzag: bool = False     # the route weaves around its course
    loiter: bool = False     # the route has circles in it
    doglegs: int = 0         # waypoints before the final one

    @property
    def t0(self) -> float:
        return float(self.t[0])

    @property
    def t_end(self) -> float:
        return float(self.t[-1])

    def position(self, t):
        """Position at time(s) t, clamped to the ends of the flight."""
        t = np.asarray(t, dtype=float)
        return np.stack([np.interp(t, self.t, self.pos[:, k]) for k in range(3)], axis=-1)

    def velocity(self, t, h: float = 0.5):
        return (self.position(np.asarray(t) + h) - self.position(np.asarray(t) - h)) / (2.0 * h)

    def flying(self, t):
        t = np.asarray(t, dtype=float)
        return (t >= self.t0) & (t <= self.t_end)


@dataclass
class AttackerModel:
    kinds: dict = field(default_factory=lambda: {"shahed": 0.7, "decoy": 0.2, "multirotor": 0.1})
    p_target: float = 0.8                     # the rest pass through without a target
    tier_weight: dict = field(default_factory=lambda: {1: 6.0, 2: 3.0, 3: 1.0})
    p_waypoints: tuple = (0.4, 0.4, 0.2)      # chance of 0, 1, 2 dog-legs on the route
    dogleg_sigma: float = 0.12                # sideways offset of a dog-leg, share of route length
    p_zigzag: float = 0.3
    p_loiter: float = 0.15
    entry_north_m: float = 36000.0            # long-range drones enter here (north of the origin)
    entry_half_width_m: float = 22000.0
    exit_south_m: float = -30000.0


def dobrogea_attacker() -> AttackerModel:
    """The attacker for `dobrogea_world`: long-range drones enter 6 km north of the line
    of nodes, anywhere across 44 km, so the eastern ones arrive over the lagoons and
    the sea and go around the line."""
    return AttackerModel(entry_north_m=46000.0, entry_half_width_m=22000.0, exit_south_m=-30000.0)


def fly_route(start, waypoints, speed: float, alt: float, *, t0: float, rng: np.random.Generator,
              kind: str, cls: str, armed: bool, target_site: str | None, turn_rate: float = 0.11,
              zigzag: tuple | None = None, loiter: tuple | None = None, dive: bool = False,
              dt: float = 0.5, t_max: float = 3600.0) -> Trajectory:
    """Fly from `start` through `waypoints` (east, north) at a limited turn rate.

    zigzag = (amplitude_rad, period_s, phase): the heading swings around the course.
    loiter = (waypoint_index, turns, radius_m): circles flown on reaching that waypoint.
    dive: descend to the ground over the last 1500 m (a drone hitting its target).
    """
    waypoints = [np.asarray(w, dtype=float) for w in waypoints]
    final = waypoints[-1]
    pos = np.asarray(start, dtype=float).copy()
    to_first = waypoints[0] - pos
    psi = float(np.arctan2(to_first[0], to_first[1]))
    height = alt
    k = 0
    circling = 0.0
    wobble = 0.0
    t = t0
    times, points = [t], [np.array([pos[0], pos[1], height])]
    while t - t0 < t_max:
        to_wp = waypoints[k] - pos
        dist = float(np.hypot(to_wp[0], to_wp[1]))
        dist_final = float(np.hypot(final[0] - pos[0], final[1] - pos[1]))
        wobble += dt * (-wobble / 20.0) + np.sqrt(dt) * 0.3 * rng.standard_normal()
        v = speed + wobble
        if circling > 0.0:
            omega = v / loiter[2]
            psi += omega * dt
            circling -= omega * dt
        else:
            course = np.arctan2(to_wp[0], to_wp[1])
            if zigzag is not None and dist_final > 4000.0:
                course += zigzag[0] * np.sin(2.0 * np.pi * (t - t0) / zigzag[1] + zigzag[2])
            psi += float(np.clip(wrap(course - psi), -turn_rate * dt, turn_rate * dt))
        pos = pos + v * dt * np.array([np.sin(psi), np.cos(psi)])
        wanted = alt * min(dist_final / 1500.0, 1.0) if dive else alt
        height += float(np.clip(wanted - height, -12.0 * dt, 6.0 * dt))
        t += dt
        times.append(t)
        points.append(np.array([pos[0], pos[1], height]))
        last = k == len(waypoints) - 1
        if dist < (max(60.0, 1.5 * v * dt) if last else 300.0):
            if last:
                break
            if loiter is not None and loiter[0] == k:
                circling = 2.0 * np.pi * loiter[1]
            k += 1
    return Trajectory(t=np.array(times), pos=np.array(points), kind=kind, cls=cls, armed=armed,
                      target_site=target_site, zigzag=zigzag is not None, loiter=loiter is not None,
                      doglegs=len(waypoints) - 1)


def random_flight(world: World, rng: np.random.Generator, t0: float = 0.0,
                  attacker: AttackerModel | None = None, kind: str | None = None) -> Trajectory:
    """One drone drawn from the attacker model."""
    a = attacker or AttackerModel()
    e0, n0 = world.origin
    if kind is None:
        names = list(a.kinds)
        kind = str(rng.choice(names, p=np.array([a.kinds[k] for k in names]) / sum(a.kinds.values())))

    target = None
    if rng.random() < a.p_target or kind == "multirotor":
        w = np.array([a.tier_weight.get(s.tier, 1.0) for s in world.targets])
        target = world.targets[int(rng.choice(len(world.targets), p=w / w.sum()))]

    if kind == "multirotor":
        # short range: launched 7 to 10 km from its target, from any side
        speed = rng.uniform(40.0, 80.0) * KMH
        alt = rng.uniform(60.0, 150.0)
        angle = rng.uniform(0.0, 2.0 * np.pi)
        reach = rng.uniform(7000.0, 10000.0)
        start = np.array([target.east + reach * np.sin(angle), target.north + reach * np.cos(angle)])
        end = np.array([target.east, target.north])
        cls, armed, turn_rate = "drone_multirotor", True, 0.5
    else:
        speed = rng.uniform(150.0, 185.0) * KMH
        alt = rng.uniform(150.0, 600.0)
        start = np.array([e0 + rng.uniform(-a.entry_half_width_m, a.entry_half_width_m), n0 + a.entry_north_m])
        if target is not None:
            end = np.array([target.east, target.north])
        else:
            end = np.array([e0 + rng.uniform(-25000.0, 25000.0), n0 + a.exit_south_m])
        cls, armed, turn_rate = "drone_fixed_wing", kind == "shahed", 0.11

    line = end - start
    length = float(np.hypot(line[0], line[1]))
    side = np.array([line[1], -line[0]]) / length
    n_wp = 0 if kind == "multirotor" and rng.random() < 0.6 else int(rng.choice(3, p=a.p_waypoints))
    fractions = np.sort(rng.uniform(0.3, 0.7, size=n_wp))
    waypoints = []
    for f in fractions:
        offset = float(np.clip(rng.normal(0.0, a.dogleg_sigma), -0.3, 0.3)) * length
        waypoints.append(start + f * line + offset * side)
    waypoints.append(end)

    zigzag = None
    if rng.random() < a.p_zigzag:
        zigzag = (np.radians(rng.uniform(10.0, 25.0)), rng.uniform(40.0, 90.0), rng.uniform(0.0, 2.0 * np.pi))
    loiter = None
    if n_wp and rng.random() < a.p_loiter / (1.0 - a.p_waypoints[0]):
        loiter = (int(rng.integers(n_wp)), int(rng.integers(1, 3)), rng.uniform(800.0, 1500.0))

    return fly_route(start, waypoints, speed, alt, t0=t0, rng=rng, kind=kind, cls=cls, armed=armed,
                     target_site=target.site_id if target is not None else None, turn_rate=turn_rate,
                     zigzag=zigzag, loiter=loiter, dive=target is not None)
