"""Module A's node plan, judged by the tracker (hops 1, 4 and 6).

    python -m dtrack.redteam                          # Module A's focus sites, Shahed-class
    python -m dtrack.redteam --kind decoy --false-alarms 1 --json out/redteam_decoy.json

Module A judges its node plan with a red team (decision 0053): straight attacks on each
focus site from every 10 degrees, starting 15 km out at 47 m/s, at 50, 500 and 1000 m
above the ground. There, an attack is confirmed when two nodes have each sent four
frames. This module flies the same attacks past the simulated nodes of
`nodes_plan.geojson` and through the tracker, and reports what an operator would see:

- whether a `track` message on the drone is published, and how long before the impact;
- whether that message names the attacked site;
- how far the published position is from the drone.

Module A's rule (two nodes, four frames each) is counted on the same detections, so the
two answers stand side by side.

What differs from Module A's red team, apart from the tracker:

- There a node "sends a frame" with a probability that depends on the distance only.
  Here a detection is a frame that Module C's service calls a drone, drawn from the
  model in `data/module_c_sensor.json`: it changes from pass to pass and with gusts.
- A detection reaches the tracker `LATENCY_S` after the start of its one-second window.
- One draw per direction and height by default, not five.

Everything is simulated. The ground is flat, as in Module A's red team.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import numpy as np

from . import geo
from .contracts import DRONE_CLASSES
from .sim.sensing import SensorModel, detect, is_false_alarm
from .sim.targets import fly_route
from .sim.world import NODE_ALT_M, World, around, plan_world
from .tracker import Tracker

REPORT_FILE = Path(__file__).resolve().parents[2] / "module_a" / "out" / "nodes_report.md"

START_M, SPEED_MPS = 15000.0, 47.0           # Module A's red team (decision 0053)
HEIGHTS_M = (50.0, 500.0, 1000.0)
WARN_S = 60.0                                # its target: confirmed at least this long before the impact
RULE_NODES, RULE_FRAMES = 2, 4               # its rule for "confirmed"
MAST_M = 3.0                                 # a node's microphone is this high above the ground
LATENCY_S = 1.25                             # window start to arrival: the 1 s window, then 0.25 s, as in module_c/demo.py
PERIOD_S = 1.0                               # the tracker is asked for `track` messages this often
ON_DRONE_M = 2000.0                          # a published track closer than this to the drone is "on the drone"
NODES_WITHIN_M = START_M + 6000.0            # nodes further from the site than this cannot hear the attack
NEAR_M = 3000.0                              # naming a site this close to the attacked one is nearly right

_WORLD: World | None = None


def _world() -> World:
    global _WORLD
    if _WORLD is None:
        _WORLD = plan_world()
    return _WORLD


def focus_sites(world: World, report=REPORT_FILE) -> list:
    """The sites Module A's red team attacks: the rows of the red-team table in its node
    report. Without that report: every Tier 1 site."""
    try:
        text = Path(report).read_text(encoding="utf-8")
    except OSError:
        text = ""
    section = re.search(r"^## Red team.*?(?=^## )", text, flags=re.M | re.S)
    known = {s.site_id for s in world.sites}
    ids = [m for m in re.findall(r"^\| (S-\d+) \|", section.group(0) if section else "", flags=re.M) if m in known]
    return list(dict.fromkeys(ids)) or [s.site_id for s in world.sites if s.tier == 1]


def run_attack(job) -> dict:
    """One attack: (site_id, bearing from the site to the start in degrees, height above
    the ground in metres, kind, false-alarm scale, seed)."""
    site_id, bearing, height, kind, false_alarms, seed = job
    world = _world()
    site = world.site(site_id)
    rng = np.random.default_rng(seed)
    a = np.radians(bearing)
    start = (site.east + START_M * np.sin(a), site.north + START_M * np.cos(a))
    flight = fly_route(start, [(site.east, site.north)], SPEED_MPS, NODE_ALT_M - MAST_M + height, t0=0.0, rng=rng,
                       kind=kind, cls="drone_fixed_wing", armed=kind == "shahed", target_site=site_id)
    impact = flight.t_end
    dets = detect(around(world, site.east, site.north, NODES_WITHIN_M), [flight], SensorModel.module_c(false_alarms), rng)
    real = [d for d in dets if d.cls in DRONE_CLASSES and not is_false_alarm(d)]

    out = {"site": site_id, "bearing": bearing, "height": height, "kind": kind, "impact": impact,
           "detections": len(real), "nodes": len({d.node_id for d in real}), "false_frames": len(dets) - len(real),
           "warn_rule": 0.0, "warn_track": 0.0, "stray": 0, "at_warn": None}
    frames: dict = {}
    for d in real:
        frames[d.node_id] = frames.get(d.node_id, 0) + 1
        if sum(n >= RULE_FRAMES for n in frames.values()) >= RULE_NODES:
            out["warn_rule"] = max(impact - (d.t + LATENCY_S), 0.0)
            break

    near = {s.site_id for s in world.sites if np.hypot(s.east - site.east, s.north - site.north) <= NEAR_M}
    tracker = Tracker(world.sites, seed=seed)
    on_drone, others = set(), set()
    i, now = 0, PERIOD_S
    while now <= impact:
        j = i
        while j < len(dets) and dets[j].t + LATENCY_S <= now:
            j += 1
        if j > i:
            tracker.process(dets[i:j])
            i = j
        truth = flight.position(now)
        best = None
        for msg in tracker.messages(now):
            east, north = geo.to_plane(msg["state"]["lat"], msg["state"]["lon"])
            miss = float(np.hypot(east - truth[0], north - truth[1]))
            if miss <= ON_DRONE_M:
                on_drone.add(msg["track_id"])
                if best is None or miss < best[0]:
                    best = (miss, msg)
            else:
                others.add(msg["track_id"])
        if best is not None:
            if out["warn_track"] == 0.0:
                out["warn_track"] = impact - now
            if now <= impact - WARN_S:
                # what the operator sees at the last moment that still leaves WARN_S
                miss, msg = best
                listed = [s["site_id"] for s in msg["threatened_sites"]]
                out["at_warn"] = {"miss": miss, "first": listed[:1] == [site_id], "top3": site_id in listed[:3],
                                  "near": bool(listed) and listed[0] in near, "listed": site_id in listed,
                                  "payload": msg["payload_status"], "class": msg["class"]}
        now += PERIOD_S
    out["stray"] = len(others - on_drone)
    return out


def run(jobs: list, workers: int | None = None) -> list:
    if workers == 1 or len(jobs) < 8:
        return [run_attack(job) for job in jobs]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(workers) as pool:
        return pool.map(run_attack, jobs, chunksize=8)


def summarise(runs: list) -> dict:
    def block(rs):
        track = np.array([r["warn_track"] for r in rs])
        rule = np.array([r["warn_rule"] for r in rs])
        seen = [r["at_warn"] for r in rs if r["at_warn"] is not None]
        return {
            "attacks": len(rs),
            "track_in_time": float(np.mean(track >= WARN_S)), "rule_in_time": float(np.mean(rule >= WARN_S)),
            "track_ever": float(np.mean(track > 0.0)), "rule_ever": float(np.mean(rule > 0.0)),
            "warn_track_median": float(np.median(track)), "warn_rule_median": float(np.median(rule)),
            "warn_track_p10": float(np.percentile(track, 10)), "warn_rule_p10": float(np.percentile(rule, 10)),
            "named_first": float(np.mean([s["first"] for s in seen])) if seen else float("nan"),
            "named_near": float(np.mean([s["near"] for s in seen])) if seen else float("nan"),
            "named_top3": float(np.mean([s["top3"] for s in seen])) if seen else float("nan"),
            "listed": float(np.mean([s["listed"] for s in seen])) if seen else float("nan"),
            "miss_median": float(np.median([s["miss"] for s in seen])) if seen else float("nan"),
            "miss_p90": float(np.percentile([s["miss"] for s in seen], 90)) if seen else float("nan"),
            "payload_right": (float(np.mean([s["payload"] == ("armed_or_loaded" if r["kind"] == "shahed" else "unloaded_or_decoy")
                                             for r in rs for s in [r["at_warn"]] if s is not None])) if seen else float("nan")),
            "stray": int(sum(r["stray"] for r in rs)), "false_frames": int(sum(r["false_frames"] for r in rs)),
            "hours": float(sum(r["impact"] for r in rs) / 3600.0),
        }

    sites = sorted({r["site"] for r in runs})
    heights = sorted({r["height"] for r in runs})
    return {"all": block(runs),
            "by_height": {f"{h:g}": block([r for r in runs if r["height"] == h]) for h in heights},
            "by_site": {s: block([r for r in runs if r["site"] == s]) for s in sites}}


def report(s: dict, names: dict, title: str = "") -> str:
    def pc(x):
        return "  n/a" if not np.isfinite(x) else f"{100.0 * x:5.1f}"

    a = s["all"]
    lines = [title] if title else []
    lines += [
        f"attacks: {a['attacks']} ({a['hours']:.1f} h of flight); confirmed means at least {WARN_S:.0f} s before the impact",
        f"  tracker, a track message on the drone : {pc(a['track_in_time'])} % in time ({pc(a['track_ever'])} % at any time); "
        f"warning median {a['warn_track_median']:.0f} s, 10th percentile {a['warn_track_p10']:.0f} s",
        f"  Module A's rule, {RULE_NODES} nodes x {RULE_FRAMES} frames     : {pc(a['rule_in_time'])} % in time ({pc(a['rule_ever'])} % at any time); "
        f"warning median {a['warn_rule_median']:.0f} s, 10th percentile {a['warn_rule_p10']:.0f} s",
        f"  {WARN_S:.0f} s before the impact, where a track is on the drone: attacked site named first {pc(a['named_first'])} %, "
        f"a site within {NEAR_M / 1000:g} km of it first {pc(a['named_near'])} %, in the first three {pc(a['named_top3'])} %, "
        f"listed {pc(a['listed'])} %",
        f"    position error median {a['miss_median']:.0f} m (90th percentile {a['miss_p90']:.0f} m); "
        f"payload right {pc(a['payload_right'])} %",
        f"  other confirmed tracks, never within {ON_DRONE_M / 1000:g} km of the drone: {a['stray']} "
        f"({a['false_frames']} false frames in {a['hours']:.1f} h)",
        "", "by height above the ground: in time, tracker / rule; median warning, tracker / rule"]
    for h, b in s["by_height"].items():
        lines.append(f"  {float(h):6.0f} m: {pc(b['track_in_time'])} % / {pc(b['rule_in_time'])} %; "
                     f"{b['warn_track_median']:4.0f} s / {b['warn_rule_median']:4.0f} s")
    lines += ["", "by site: in time, tracker / rule; median warning, tracker / rule; attacked site named first"]
    for site, b in s["by_site"].items():
        lines.append(f"  {site} {names.get(site, '')[:38]:<38} {pc(b['track_in_time'])} % / {pc(b['rule_in_time'])} %; "
                     f"{b['warn_track_median']:4.0f} s / {b['warn_rule_median']:4.0f} s; {pc(b['named_first'])} %")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sites", default=None, help="site ids, comma separated (default: Module A's focus sites)")
    ap.add_argument("--step", type=float, default=10.0, help="degrees between attack directions")
    ap.add_argument("--heights", default=",".join(f"{h:g}" for h in HEIGHTS_M), help="metres above the ground")
    ap.add_argument("--draws", type=int, default=1, help="attacks per site, direction and height")
    ap.add_argument("--kind", default="shahed", choices=["shahed", "decoy"])
    ap.add_argument("--false-alarms", type=float, default=0.0,
                    help="multiple of the false-alarm rate Module C measured on ESC-50 clips (28.4 frames per node and hour)")
    ap.add_argument("--seed", type=int, default=0, help="first seed; one seed per attack")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--json", default=None, help="write the summary and every attack here")
    args = ap.parse_args()

    world = _world()
    sites = args.sites.split(",") if args.sites else focus_sites(world)
    heights = [float(h) for h in args.heights.split(",")]
    jobs, seed = [], args.seed
    for site in sites:
        for bearing in np.arange(0.0, 360.0, args.step):
            for height in heights:
                for _ in range(args.draws):
                    jobs.append((site, float(bearing), height, args.kind, args.false_alarms, seed))
                    seed += 1
    t0 = time.time()
    runs = run(jobs, args.workers)
    s = summarise(runs)
    names = {x.site_id: x.name for x in world.sites}
    print(report(s, names, f"red team on nodes_plan.geojson | {len(sites)} sites, {len(world.nodes)} nodes | {args.kind} | "
                           f"Module C false alarms x{args.false_alarms:g} | seeds {args.seed}:{seed} | {time.time() - t0:.0f} s"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump({"summary": s, "attacks": runs}, handle, indent=1)


if __name__ == "__main__":
    main()
