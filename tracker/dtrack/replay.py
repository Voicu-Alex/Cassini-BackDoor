"""A scripted incursion, written as one file the dashboard can play back.

    python -m dtrack.replay --out out/replay/replay.json

Two simulated drones cross the Danube border towards the highest-scored site in
`sites.geojson`: an armed Shahed-class drone that flies at the site, and a decoy that
passes through. `--scenario sea` writes a second file, `replay_sea.json`: a wave from
the sea, with an armed drone at Portul Constanța, a second one at Portul Midia two
minutes later, and a decoy off Agigea (decision 0073).
Simulated nodes hear them, the tracker follows them, and every `detection` (hop 4) and
`track` (hop 6) message is written in time order.

What is real and what is not:

- The sites are Module A's `sites.geojson`.
- The nodes are Module A's `nodes_plan.geojson`, all of them, and the Shahed-class
  hearing range is the plan's `acoustic_horizon_m`. Without that file (`--nodes none`)
  a made-up layout is used: rings around the demo site and two rows along the border.
- With the land plan come Module A's sea nodes, `sea_nodes.geojson` (hop 11, proposed):
  every one that has a microphone in the air. Each hears as far as its own
  `acoustic_horizon_m` says, which is less than on land. `--sea-nodes none` leaves them out.
- The flights, the sensor model and the jamming episode are simulated (dtrack/sim).
- The `track` messages are the tracker's real output on those detections. Nothing in
  them is edited afterwards.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os

import numpy as np

from . import geo
from .contracts import format_time, parse_time, validate_track
from .sim.sensing import SensorModel, detect
from .sim.targets import KMH, fly_route
from .sim.world import NODE_ALT_M, Node, World
from .sites import load_sites
from .tracker import Tracker

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SITES = os.path.normpath(os.path.join(HERE, "..", "..", "module_a", "out", "sites.geojson"))
DEFAULT_NODES = os.path.normpath(os.path.join(HERE, "..", "..", "module_a", "out", "nodes_plan.geojson"))
DEFAULT_SEA_NODES = os.path.normpath(os.path.join(HERE, "..", "..", "module_a", "out", "sea_nodes.geojson"))

# The Romania-Ukraine border along the Danube and the Chilia arm, (lat, lon), west to east.
# Copied from BORDER in module_a/build.py: hand-traced, about 1 km accurate.
BORDER = [(45.47, 28.21), (45.44, 28.30), (45.30, 28.43), (45.24, 28.62), (45.22, 28.72), (45.33, 28.85),
          (45.42, 29.29), (45.40, 29.59), (45.43, 29.73)]


def _border_plane() -> np.ndarray:
    east, north = geo.to_plane(np.array([p[0] for p in BORDER]), np.array([p[1] for p in BORDER]))
    return np.column_stack([east, north])


def inside_romania_m(point) -> float:
    """Distance from the border line in metres, positive on the Romanian side."""
    line = _border_plane()
    best, signed = np.inf, 0.0
    for a, b in zip(line[:-1], line[1:]):
        seg = b - a
        length = float(np.hypot(seg[0], seg[1]))
        unit = seg / length
        w = np.asarray(point, dtype=float) - a
        along = float(np.clip(w @ unit, 0.0, length))
        off = w - along * unit
        dist = float(np.hypot(off[0], off[1]))
        if dist < best:
            best = dist
            signed = dist if float(w @ np.array([unit[1], -unit[0]])) >= 0.0 else -dist
    return signed


def _border_rows(centre, reach_m: float, spacing_m: float, inside_m: tuple) -> list:
    """Points along the border within `reach_m` of `centre`, moved `inside_m` into Romania."""
    line = _border_plane()
    points = []
    for row, depth in enumerate(inside_m):
        carry = 0.5 * spacing_m * (row % 2)
        for a, b in zip(line[:-1], line[1:]):
            seg = b - a
            length = float(np.hypot(seg[0], seg[1]))
            unit = seg / length
            normal = np.array([unit[1], -unit[0]])       # right of west-to-east travel: the Romanian bank
            s = carry
            while s < length:
                p = a + s * unit + depth * normal
                if np.hypot(p[0] - centre[0], p[1] - centre[1]) <= reach_m and inside_romania_m(p) >= 0.9 * depth:
                    points.append((float(p[0]), float(p[1])))
                s += spacing_m
            carry = s - length
    return points


def load_node_plan(path: str) -> tuple:
    """Nodes of `nodes_plan.geojson` (hop 1), their roles, and the plan's hearing range."""
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    nodes, roles, horizons = [], {}, []
    for feature in doc["features"]:
        p = feature["properties"]
        east, north = geo.to_plane(p["lat"], p["lon"])
        nodes.append(Node(node_id=str(p["node_id"]), east=float(east), north=float(north),
                          alt_m=float(p["alt_m"]), lat=float(p["lat"]), lon=float(p["lon"]),
                          gamma=float(np.radians(geo.convergence_deg(p["lat"], p["lon"])))))
        roles[str(p["node_id"])] = str(p.get("role", ""))
        horizons.append(float(p["acoustic_horizon_m"]))
    return nodes, roles, float(np.median(horizons))


def load_sea_nodes(path: str, land_horizon_m: float) -> tuple:
    """Nodes of `sea_nodes.geojson` (hop 11) that carry a microphone, their roles and mounts.

    A sea node hears less far than a land one (wind and waves): its `range_factor` is its
    own `acoustic_horizon_m` over the land plan's. The subsea template has no microphone
    in the air and is left out."""
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    nodes, roles, mounts = [], {}, {}
    for feature in doc["features"]:
        p = feature["properties"]
        if p.get("alt_m") is None or p.get("acoustic_horizon_m") is None or "air_mic" not in p.get("sensors", []):
            continue
        east, north = geo.to_plane(p["lat"], p["lon"])
        nodes.append(Node(node_id=str(p["node_id"]), east=float(east), north=float(north),
                          alt_m=float(p["alt_m"]), lat=float(p["lat"]), lon=float(p["lon"]),
                          gamma=float(np.radians(geo.convergence_deg(p["lat"], p["lon"]))),
                          range_factor=float(p["acoustic_horizon_m"]) / land_horizon_m))
        roles[str(p["node_id"])] = str(p.get("role", ""))
        mounts[str(p["node_id"])] = str(p.get("mount", ""))
    return nodes, roles, mounts


def build_world(sites: list, demo_site, around_m: float = 40000.0, nodes: list | None = None) -> World:
    """The demo site with its neighbours and the nodes.

    With no node plan: two rings of nodes around the demo site and two rows on the border;
    a ring point is kept only if it lies at least 1 km inside Romania."""
    centre = (demo_site.east, demo_site.north)
    near = [s for s in sites if np.hypot(s.east - centre[0], s.north - centre[1]) <= around_m]
    if nodes is not None:
        return World(sites=near, nodes=list(nodes), origin=centre)
    points = _border_rows(centre, reach_m=24000.0, spacing_m=3000.0, inside_m=(1500.0, 3000.0))
    for radius, count in ((demo_site.ring_m + 1000.0, 8), (demo_site.ring_m + 6000.0, 14)):
        for k in range(count):
            a = 2.0 * np.pi * (k + 0.5) / count
            p = (centre[0] + radius * np.sin(a), centre[1] + radius * np.cos(a))
            if inside_romania_m(p) >= 1000.0:
                points.append(p)
    nodes = []
    for i, (east, north) in enumerate(points, start=1):
        lat, lon = geo.to_wgs(east, north)
        nodes.append(Node(node_id=f"AC-{i:02d}", east=east, north=north, alt_m=NODE_ALT_M, lat=float(lat),
                          lon=float(lon), gamma=float(np.radians(geo.convergence_deg(lat, lon)))))
    return World(sites=near, nodes=nodes, origin=centre)


SEA_SITE_NAME = "Portul Constanța"        # default target of the sea scenario, looked up by name


SEA_SECOND_SITE = "Portul Midia"          # the second armed drone of the sea scenario flies here
SEA_DECOY_SITE = "Portul Constanța Sud - Agigea"   # the decoy heads for it, then turns away


def _out_to_sea(site, bearing_deg: float, dist_m: float) -> tuple:
    """The point `dist_m` from a site on a compass bearing."""
    a = np.radians(bearing_deg)
    return (site.east + dist_m * np.sin(a), site.north + dist_m * np.cos(a))


def sea_flights(world: World, demo_site, rng: np.random.Generator) -> list:
    """A wave from the sea, low over the water, each drone from 30 km out:

    - an armed drone from just north of east (bearing 80) at the demo site,
    - a second armed drone, two minutes later, from the east-north-east at Portul Midia,
    - a decoy from the south-east that heads for Agigea and turns south 4 km off it.

    The three routes stay kilometres apart, so the tracker is not asked to tell crossing
    drones apart here. A second site that is not in the world is skipped."""
    by_name = {s.name: s for s in world.sites}
    flights = []
    armed = fly_route(
        start=_out_to_sea(demo_site, 80.0, 30000.0), waypoints=[(demo_site.east, demo_site.north)],
        speed=165.0 * KMH, alt=150.0, t0=30.0, rng=rng, kind="shahed", cls="drone_fixed_wing", armed=True,
        target_site=demo_site.site_id, zigzag=(np.radians(15.0), 60.0, 0.0), dive=True)
    armed.label = "armed Shahed-class, comes in over the sea from the east"
    flights.append(armed)
    second = by_name.get(SEA_SECOND_SITE)
    if second is not None and second.site_id != demo_site.site_id:
        other = fly_route(
            start=_out_to_sea(second, 65.0, 30000.0), waypoints=[(second.east, second.north)],
            speed=165.0 * KMH, alt=150.0, t0=150.0, rng=rng, kind="shahed", cls="drone_fixed_wing", armed=True,
            target_site=second.site_id, zigzag=(np.radians(15.0), 60.0, 1.0), dive=True)
        other.label = f"armed Shahed-class, comes in over the sea at {second.name}"
        flights.append(other)
    lure = by_name.get(SEA_DECOY_SITE)
    if lure is not None:
        decoy = fly_route(
            start=_out_to_sea(lure, 135.0, 30000.0),
            waypoints=[_out_to_sea(lure, 120.0, 4000.0), _out_to_sea(lure, 170.0, 16000.0)],
            speed=155.0 * KMH, alt=300.0, t0=0.0, rng=rng, kind="decoy", cls="drone_fixed_wing", armed=False,
            target_site=None)
        decoy.label = f"decoy, heads for {lure.name} and turns south 4 km off it"
        flights.append(decoy)
    return flights


def scripted_flights(world: World, demo_site, rng: np.random.Generator, scenario: str = "border") -> list:
    """border: an armed drone that flies at the demo site, and a decoy that passes west of it.
    sea: see sea_flights."""
    if scenario == "sea":
        return sea_flights(world, demo_site, rng)
    e0, n0 = world.origin
    armed = fly_route(
        start=(e0 + 9000.0, n0 + 32000.0),
        waypoints=[(e0 + 4000.0, n0 + 16500.0), (e0, n0)],
        speed=165.0 * KMH, alt=300.0, t0=30.0, rng=rng, kind="shahed", cls="drone_fixed_wing", armed=True,
        target_site=demo_site.site_id, zigzag=(np.radians(15.0), 60.0, 0.0), dive=True)
    armed.label = "armed Shahed-class, flies at the demo site"
    decoy = fly_route(
        start=(e0 - 8000.0, n0 + 24000.0),
        waypoints=[(e0 - 6500.0, n0 + 9000.0), (e0 - 7500.0, n0 - 14000.0)],
        speed=155.0 * KMH, alt=450.0, t0=0.0, rng=rng, kind="decoy", cls="drone_fixed_wing", armed=False,
        target_site=None)
    decoy.label = "decoy, passes 7 km west of the demo site"
    return [armed, decoy]


def jam(dets: list, node_ids: set) -> list:
    """Mark the detections of some nodes as heard under suspected jamming."""
    out = []
    for d in dets:
        if d.node_id in node_ids:
            d = dataclasses.replace(d, health="suspected_jamming", time_source="free_running",
                                    gnss={"fix": "none", "sbas_egnos": False, "galileo_sats": 0,
                                          "osnma": "not_available"})
        out.append(d)
    return out


def build(sites_path: str, site_id: str | None, seed: int, every_s: float, start_utc: str,
          nodes_path: str | None = None, scenario: str = "border", sea_nodes_path: str | None = None) -> dict:
    sites = load_sites(sites_path)
    if site_id:
        demo_site = next(s for s in sites if s.site_id == site_id)
    elif scenario == "sea":
        demo_site = next(s for s in sites if s.name == SEA_SITE_NAME)
    else:
        demo_site = max(sites, key=lambda s: s.score)
    sensor = SensorModel()
    plan_nodes, roles, mounts, sea_factor = None, {}, {}, None
    if nodes_path:
        plan_nodes, roles, horizon = load_node_plan(nodes_path)
        sensor.range_m["shahed"] = horizon
        if sea_nodes_path:
            # after the land nodes, so that adding them leaves the land nodes' numbering alone
            sea, sea_roles, mounts = load_sea_nodes(sea_nodes_path, horizon)
            plan_nodes = plan_nodes + sea
            roles.update(sea_roles)
            sea_factor = sea[0].range_factor if sea else None
    world = build_world(sites, demo_site, nodes=plan_nodes)
    rng = np.random.default_rng(seed)
    flights = scripted_flights(world, demo_site, rng, scenario)
    epoch = parse_time(start_utc)
    # the replay stops 10 s after the last armed drone reaches its site
    t_end = max(f.t_end for f in flights if f.armed) + 10.0
    dets = detect(world, flights, sensor, rng, t_start=0.0, t_end=t_end, epoch=epoch)

    # border scenario: the three westernmost nodes that hear anything report suspected
    # jamming throughout. The sea scenario has none, so that its warning time is not
    # shortened by a scripted extra.
    west = set()
    if scenario == "border":
        east_of = {n.node_id: n.east for n in world.nodes}
        west = set(sorted({d.node_id for d in dets}, key=east_of.get)[:3])
        dets = jam(dets, west)

    tracker = Tracker(world.sites, seed=seed)
    by_second: dict = {}
    for d in dets:
        by_second.setdefault(int(d.t - epoch), []).append(d)
    messages = []
    next_emit = 0.0
    for second in range(int(t_end) + 1):
        batch = by_second.get(second, [])
        if batch:
            tracker.process(batch)
            messages += [d.to_dict() for d in batch]
        if second >= next_emit:
            next_emit = second + every_s
            for msg in tracker.messages(epoch + second + 1.0):
                validate_track(msg)
                messages.append(msg)
    messages.sort(key=lambda m: parse_time(m["t_utc"]))

    truth = []
    for f in flights:
        keep = np.flatnonzero(f.t <= t_end)[::10]         # one point every 5 s
        lat, lon = geo.to_wgs(f.pos[keep, 0], f.pos[keep, 1])
        truth.append({"label": f.label, "kind": f.kind, "armed": f.armed, "target_site": f.target_site,
                      "path": [{"t_utc": format_time(epoch + float(f.t[k]), "milliseconds"),
                                "lat": round(float(la), 6), "lon": round(float(lo), 6),
                                "alt_m": round(float(f.pos[k, 2]), 0)}
                               for k, la, lo in zip(keep, lat, lon)]})
    n_track = sum(m["msg_type"] == "track" for m in messages)
    return {
        "meta": {
            "format": "dobrogea-shield-replay/1",
            "synthetic": True,
            "scenario": scenario,
            "note": ("Simulated flights over the real sites.geojson. "
                     + ("The nodes are Module A's nodes_plan.geojson; what they hear is simulated. "
                        if plan_nodes is not None else "The node layout is made up, not a node plan. ")
                     + "The track messages are the tracker's output."),
            "node_source": ("made up" if plan_nodes is None
                            else "nodes_plan.geojson + sea_nodes.geojson" if mounts else "nodes_plan.geojson"),
            **({"sea_range_factor": round(sea_factor, 4)} if sea_factor is not None else {}),
            "sensor_range_m": {k: float(v) for k, v in sensor.range_m.items()},
            "generated_by": "tracker/dtrack/replay.py",
            "seed": seed,
            "t_start": format_time(epoch, "milliseconds"),
            "t_end": format_time(epoch + t_end, "milliseconds"),
            "demo_site": demo_site.site_id,
            "sites_in_tracker": len(world.sites),
            "track_period_s": every_s,
            "jammed_nodes": sorted(west),
            "counts": {"detection": len(messages) - n_track, "track": n_track, "nodes": len(world.nodes)},
        },
        "nodes": [{"node_id": n.node_id, "lat": round(n.lat, 6), "lon": round(n.lon, 6), "alt_m": n.alt_m,
                   **({"role": roles[n.node_id]} if roles.get(n.node_id) else {}),
                   **({"mount": mounts[n.node_id]} if mounts.get(n.node_id) else {})}
                  for n in world.nodes],
        "truth": truth,
        "messages": messages,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sites", default=DEFAULT_SITES, help="sites.geojson from Module A")
    ap.add_argument("--site", default=None, help="site_id the armed drone flies at (default: highest score)")
    ap.add_argument("--nodes", default=DEFAULT_NODES,
                    help="nodes_plan.geojson from Module A, or 'none' for a made-up layout")
    ap.add_argument("--sea-nodes", default=DEFAULT_SEA_NODES,
                    help="sea_nodes.geojson from Module A, or 'none' for land nodes only")
    ap.add_argument("--scenario", default="border", choices=["border", "sea"],
                    help="border: over the Danube at the highest-scored site, with a decoy. "
                         "sea: over the sea at Portul Constanța, with a decoy along the coast")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--every", type=float, default=2.0, help="seconds between track messages")
    ap.add_argument("--start", default="2026-11-29T03:10:00Z", help="UTC time of the first simulated second")
    ap.add_argument("--out", default=None, help="default: out/replay/replay.json, or replay_sea.json")
    args = ap.parse_args()
    if args.out is None:
        args.out = os.path.join("out", "replay", "replay.json" if args.scenario == "border" else "replay_sea.json")
    doc = build(args.sites, args.site, args.seed, args.every, args.start,
                None if args.nodes == "none" else args.nodes, args.scenario,
                None if "none" in (args.nodes, args.sea_nodes) else args.sea_nodes)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, ensure_ascii=False, separators=(",", ":"))
    meta = doc["meta"]
    print(f"{args.out}: {os.path.getsize(args.out) / 1e6:.2f} MB, demo site {meta['demo_site']}, "
          f"{meta['counts']['nodes']} nodes, {meta['counts']['detection']} detections, "
          f"{meta['counts']['track']} track messages, {meta['t_start']} to {meta['t_end']}")


if __name__ == "__main__":
    main()
