"""The outside judge for Module D (plan section 12.5), on simulated flights.

    python -m dtrack.evaluate --seeds 2000:2400

For each flight the simulator produces the detections, the tracker follows them, and
every 10 s while the drone is being heard we ask the tracker where the drone will be
30 s to 10 min later. The answers are compared with where the simulated drone went:

- position error of the prediction, against the straight-line baseline;
- how often the 90 % region holds the true position (it should be about 90 %);
- how often the true target is the first, or among the first three, threatened sites;
- how good the probability of reaching a ring within 10 minutes is, and the ETA.

All numbers come from the simulator in dtrack/sim. They say how the tracker behaves
under that simulator's assumptions, not how it behaves in the field.
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass, field

import numpy as np

from .predict import ForecastConfig, forecast
from .contracts import DRONE_CLASSES
from .sim.sensing import SensorModel, detect, is_false_alarm
from .sim.targets import AttackerModel, dobrogea_attacker, random_flight
from .sim.world import World, demo_world, dobrogea_world
from .tracker import Tracker, TrackerConfig, threat_order

HORIZONS = (30, 60, 120, 300, 600)


@dataclass
class EvalConfig:
    sensor: SensorModel = field(default_factory=SensorModel)
    attacker: AttackerModel = field(default_factory=AttackerModel)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    sample_every_s: float = 10.0
    kind: str | None = None                 # None = draw the kind from the attacker model


def _inside(flight, sites):
    """(K, S) bool: is the flight inside each site's ring at each of its time steps."""
    return np.column_stack([np.hypot(flight.pos[:, 0] - s.east, flight.pos[:, 1] - s.north) <= s.ring_m
                            for s in sites])


def _next_entry(flight, inside, t):
    """Per site: seconds from t until the flight is next inside the ring (0 if it is
    inside at t, inf if it never is again)."""
    out = np.full(inside.shape[1], np.inf)
    later = flight.t >= t
    for j in range(inside.shape[1]):
        hit = np.flatnonzero(inside[:, j] & later)
        if hit.size:
            out[j] = max(float(flight.t[hit[0]]) - t, 0.0)
    return out


def _straight_rank(x, sites):
    """Sites ordered by how closely the straight line ahead passes them."""
    p, v = x[:2], x[3:5]
    u = v / max(np.hypot(v[0], v[1]), 1e-9)
    miss = []
    for s in sites:
        w = np.array([s.east, s.north]) - p
        along = float(w @ u)
        miss.append(float(np.hypot(*(w - along * u))) if along > 0.0 else 1e9 + float(np.hypot(*w)))
    return np.argsort(miss)


def run_flight(seed: int, world: World, cfg: EvalConfig, forecasts: dict) -> dict:
    """Simulate one flight, track it, and score every forecast configuration on it."""
    rng = np.random.default_rng(seed)
    flight = random_flight(world, rng, attacker=cfg.attacker, kind=cfg.kind)
    dets = detect(world, [flight], cfg.sensor, rng)
    tracker = Tracker(world.sites, cfg.tracker, seed=seed)
    frng = np.random.default_rng(seed + 7_000_000)
    inside = _inside(flight, world.sites)
    entry = _next_entry(flight, inside, flight.t0) + flight.t0
    site_ids = [s.site_id for s in world.sites]
    target = site_ids.index(flight.target_site) if flight.target_site else -1
    # sites within 3 km of the true target: where rings overlap, naming a neighbour is nearly right
    near = np.array([target >= 0 and np.hypot(s.east - world.sites[target].east, s.north - world.sites[target].north) <= 3000.0
                     for s in world.sites])

    drone_dets = [d for d in dets if d.cls in DRONE_CLASSES and not is_false_alarm(d)]
    out = {"seed": seed, "kind": flight.kind, "target": target, "duration": flight.t_end - flight.t0,
           "n_detections": len(dets), "n_nodes": len({d.node_id for d in drone_dets}),
           "t_first_detection": drone_dets[0].t if drone_dets else np.nan,
           "t_ring_entry": float(entry[target]) if target >= 0 else np.nan,
           "instants": [], "t_confirmed": np.nan, "t_p50": np.nan,
           "zigzag": flight.zigzag, "loiter": flight.loiter, "doglegs": flight.doglegs}

    by_second: dict = {}
    for d in dets:
        by_second.setdefault(int(d.t), []).append(d)
    next_sample = -np.inf
    ids, followed, max_live = set(), set(), 0
    first_site: dict = {}            # the site named first at the previous instant, per forecast and order
    for second in sorted(by_second):
        tracker.process(by_second[second])
        confirmed = tracker.live("confirmed")
        max_live = max(max_live, len(confirmed))
        fresh = [tr for tr in confirmed if tr.t_last >= second - 1.0]
        if not fresh:
            continue
        # the single simulated drone: take the confirmed track closest to it
        def miss(tr):
            return float(np.hypot(*(tr.filt.x[:2] - flight.position(tr.filt.t)[:2])))
        tr = min(fresh, key=miss)
        ids.add(tr.num)
        followed.add(tr.uid)
        if np.isnan(out["t_confirmed"]):
            out["t_confirmed"] = tr.t_confirmed
        if second < next_sample:
            continue
        next_sample = second + cfg.sample_every_s
        t = tr.filt.t
        x = tr.filt.x
        truth_now = flight.position(t)
        truth_v = flight.velocity(t)
        hdg_err = np.degrees(np.arctan2(x[3] * truth_v[1] - x[4] * truth_v[0], x[3] * truth_v[0] + x[4] * truth_v[1]))
        inst = {"t": t, "pos_err": miss(tr), "pos_sigma": tr.filt.pos_sigma, "hdg_err": float(hdg_err),
                "speed_err": tr.filt.speed - float(np.hypot(truth_v[0], truth_v[1])),
                "alt_err": float(x[2] - truth_now[2]), "nodes": len(tr.node_hits),
                "dist_target": (float(np.hypot(truth_now[0] - world.sites[target].east,
                                               truth_now[1] - world.sites[target].north)) if target >= 0 else np.nan),
                "p_agile": float(getattr(tr.filt, "p_agile", np.nan)),
                "base_err": {}, "course_err": {}, "f": {}}
        truth_at = {h: flight.position(t + h)[:2] for h in HORIZONS if t + h <= flight.t_end}
        made_good = tracker.made_good(tr)
        inst["has_course"] = made_good is not None
        v_course = np.array(made_good[:2]) if made_good is not None else x[3:5]
        for h, truth in truth_at.items():
            inst["base_err"][h] = float(np.hypot(*(x[:2] + x[3:5] * h - truth)))
            inst["course_err"][h] = float(np.hypot(*(x[:2] + v_course * h - truth)))
        base_rank = _straight_rank(x, world.sites)
        inst["base_top1"] = bool(target >= 0 and base_rank[0] == target)
        inst["base_top3"] = bool(target >= 0 and target in base_rank[:3])
        inst["base_near"] = bool(target >= 0 and near[base_rank[0]])
        to_entry = _next_entry(flight, inside, t)
        will_enter = to_entry <= 600.0
        draw = tr.filt.sample(max(c.n_samples for c in forecasts.values()), frng)
        for name, fcfg in forecasts.items():
            fc = forecast(draw[:fcfg.n_samples], world.sites, list(HORIZONS), fcfg, frng, span_s=600.0,
                          made_good=tracker.made_good(tr, fcfg))
            p, eta = fc.reach(0.0, 600.0)
            tcfg = cfg.tracker
            rec = {"err": {}, "cov": {}, "r90": {}, "p_reach": p.tolist(), "event": will_enter.tolist()}
            # the threatened sites in the order the tracker publishes them
            order = threat_order(p, fc.p_dest, world.sites, first_site.get(name), 0.01,
                                 tcfg.min_p_target, tcfg.top_site_keep)
            if order:
                first_site[name] = world.sites[order[0]].site_id
            rec["top1"] = bool(target >= 0 and order[:1] == [target])
            rec["top3"] = bool(target >= 0 and target in order[:3])
            rec["near"] = bool(target >= 0 and bool(order) and near[order[0]])
            rec.update({
                   "p_dest_target": float(fc.p_dest[target]) if target >= 0 else np.nan,
                   "eta": np.nan, "eta_true": np.nan})
            for i, h in enumerate(HORIZONS):
                if h in truth_at:
                    e = float(np.hypot(*(fc.centre(i) - truth_at[h])))
                    r = fc.radius90(i)
                    rec["err"][h], rec["cov"][h], rec["r90"][h] = e, bool(e <= r), r
            if target >= 0 and 0.0 < to_entry[target] <= 600.0 and p[target] >= 0.01:
                rec["eta"], rec["eta_true"] = float(eta[target]), float(to_entry[target])
            inst["f"][name] = rec
            if name == next(iter(forecasts)) and target >= 0 and np.isnan(out["t_p50"]) and p[target] >= 0.5:
                out["t_p50"] = t
        out["instants"].append(inst)
    out["n_track_ids"] = len(ids)
    out["max_live_confirmed"] = max_live
    out["confirmed_total"] = tracker.counts["confirmed"]
    out["merged"] = tracker.counts["merged"]
    out["n_false_alarms"] = sum(is_false_alarm(d) for d in dets)
    out["started"] = tracker.counts["initiated"]
    # confirmed tracks that never were the track nearest to the drone: duplicates and tracks made of false alarms
    out["stray_confirmed"] = sum(1 for tr in tracker.tracks + tracker.ended if tr.t_confirmed is not None and tr.uid not in followed
                                 and "same drone" not in tr.reason)
    return out


def _job(args):
    return run_flight(*args)


def evaluate(seeds, world: World | None = None, cfg: EvalConfig | None = None,
             forecasts: dict | None = None, workers: int | None = None) -> list[dict]:
    """Run one flight per seed. workers: processes to use (None = all cores, 1 = none)."""
    world = world or demo_world()
    cfg = cfg or EvalConfig()
    forecasts = forecasts or {"default": cfg.tracker.forecast}
    jobs = [(int(s), world, cfg, forecasts) for s in seeds]
    if workers == 1 or len(jobs) < 4:
        return [run_flight(*job) for job in jobs]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(workers) as pool:
        return pool.map(_job, jobs, chunksize=4)


def summarise(runs: list[dict], name: str = "default") -> dict:
    """Pool the instants of all flights into the numbers of plan section 12.5."""
    inst = [i for r in runs for i in r["instants"]]
    out = {"flights": len(runs), "instants": len(inst)}
    heard = [r for r in runs if not np.isnan(r["t_first_detection"])]
    tracked = [r for r in runs if not np.isnan(r["t_confirmed"])]
    out["heard"] = len(heard)
    out["tracked"] = len(tracked)
    if tracked:
        out["confirm_delay_median_s"] = float(np.median([r["t_confirmed"] - r["t_first_detection"] for r in tracked]))
        out["extra_ids"] = int(sum(r["n_track_ids"] - 1 for r in tracked))
        out["flights_with_two_live_tracks"] = int(sum(r["max_live_confirmed"] > 1 for r in tracked))
    out["stray_confirmed"] = int(sum(r["stray_confirmed"] for r in runs))
    out["false_alarm_frames"] = int(sum(r["n_false_alarms"] for r in runs))
    out["tracks_started"] = int(sum(r["started"] for r in runs))
    out["hours"] = float(sum(r["duration"] for r in runs) / 3600.0)
    aimed = [r for r in tracked if r["target"] >= 0 and np.isfinite(r["t_ring_entry"])]
    if aimed:
        lead = np.array([r["t_ring_entry"] - r["t_confirmed"] for r in aimed])
        out["warning_median_s"] = float(np.median(lead))
        out["warning_p10_s"] = float(np.quantile(lead, 0.10))
        p50 = np.array([r["t_ring_entry"] - r["t_p50"] for r in aimed if not np.isnan(r["t_p50"])])
        out["p50_share"] = float(len(p50) / len(aimed))
        if len(p50):
            out["p50_lead_median_s"] = float(np.median(p50))
    if not inst:
        return out
    out["track_pos_rmse_m"] = float(np.sqrt(np.mean([i["pos_err"] ** 2 for i in inst])))
    out["track_pos_median_m"] = float(np.median([i["pos_err"] for i in inst]))
    out["track_speed_rmse"] = float(np.sqrt(np.mean([i["speed_err"] ** 2 for i in inst])))
    out["track_heading_rmse_deg"] = float(np.sqrt(np.mean([i["hdg_err"] ** 2 for i in inst])))
    out["track_heading_median_deg"] = float(np.median(np.abs([i["hdg_err"] for i in inst])))
    out["has_course"] = float(np.mean([i["has_course"] for i in inst]))

    def table(instants):
        rows_by_h = {}
        for h in HORIZONS:
            rows = [(i["f"][name]["err"][h], i["base_err"][h], i["f"][name]["cov"][h], i["f"][name]["r90"][h],
                     i["course_err"][h]) for i in instants if h in i["f"][name]["err"]]
            if not rows:
                continue
            a = np.array(rows, dtype=float)
            rows_by_h[h] = {
                "n": len(a), "rmse_m": float(np.sqrt(np.mean(a[:, 0] ** 2))),
                "rmse_base_m": float(np.sqrt(np.mean(a[:, 1] ** 2))),
                "rmse_course_m": float(np.sqrt(np.mean(a[:, 4] ** 2))),
                "median_m": float(np.median(a[:, 0])), "median_base_m": float(np.median(a[:, 1])),
                "coverage": float(a[:, 2].mean()), "radius90_median_m": float(np.median(a[:, 3]))}
        return rows_by_h

    out["horizons"] = table(inst)
    out["by_style"] = {
        "weaving": table([i for r in runs if r["zigzag"] for i in r["instants"]]),
        "not weaving": table([i for r in runs if not r["zigzag"] for i in r["instants"]])}
    # is the gain over the straight line more than luck? resample whole flights
    boot = np.random.default_rng(0)
    per_flight = [[(i["f"][name]["err"].get(h, np.nan), i["base_err"].get(h, np.nan)) for h in HORIZONS]
                  for r in runs for i in r["instants"]]
    owner = np.array([k for k, r in enumerate(runs) for _ in r["instants"]])
    if per_flight:
        sq = np.array(per_flight, dtype=float) ** 2                      # (instants, horizons, 2)
        sums = np.zeros((len(runs), len(HORIZONS), 2))
        counts = np.zeros((len(runs), len(HORIZONS)))
        np.add.at(sums, owner, np.nan_to_num(sq))
        np.add.at(counts, owner, ~np.isnan(sq[:, :, 0]))
        picks = boot.integers(0, len(runs), size=(2000, len(runs)))
        tot = sums[picks].sum(axis=1)                                    # (2000, horizons, 2)
        ratio = np.sqrt(tot[:, :, 0] / np.maximum(tot[:, :, 1], 1e-9))
        for k, h in enumerate(HORIZONS):
            if h in out["horizons"]:
                lo, hi = np.quantile(ratio[:, k], [0.025, 0.975])
                out["horizons"][h]["ratio_ci"] = [float(lo), float(hi)]
    aimed_inst = [i for r in runs if r["target"] >= 0 for i in r["instants"]]
    if aimed_inst:
        out["site"] = {
            "n": len(aimed_inst),
            "top1": float(np.mean([i["f"][name]["top1"] for i in aimed_inst])),
            "top3": float(np.mean([i["f"][name]["top3"] for i in aimed_inst])),
            "top1_base": float(np.mean([i["base_top1"] for i in aimed_inst])),
            "top3_base": float(np.mean([i["base_top3"] for i in aimed_inst])),
            "near": float(np.mean([i["f"][name]["near"] for i in aimed_inst])),
            "near_base": float(np.mean([i["base_near"] for i in aimed_inst]))}
    p = np.array([q for i in inst for q in i["f"][name]["p_reach"]])
    e = np.array([q for i in inst for q in i["f"][name]["event"]], dtype=float)
    out["reach"] = {"n": len(p), "brier": float(np.mean((p - e) ** 2)),
                    "brier_base_rate": float(np.mean((e.mean() - e) ** 2)), "bins": []}
    for lo, hi in ((0.0, 0.05), (0.05, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 0.95), (0.95, 1.001)):
        m = (p >= lo) & (p < hi)
        if m.any():
            out["reach"]["bins"].append({"from": lo, "to": min(hi, 1.0), "n": int(m.sum()),
                                         "mean_p": float(p[m].mean()), "happened": float(e[m].mean())})
    eta = np.array([(i["f"][name]["eta"], i["f"][name]["eta_true"]) for i in inst
                    if not np.isnan(i["f"][name]["eta"])])
    if len(eta):
        rel = np.abs(eta[:, 0] - eta[:, 1]) / np.maximum(eta[:, 1], 1.0)
        out["eta"] = {"n": len(eta), "median_rel_err": float(np.median(rel)),
                      "share_within_30pct": float(np.mean(rel <= 0.30)),
                      "median_abs_err_s": float(np.median(np.abs(eta[:, 0] - eta[:, 1])))}
    return out


def report(s: dict, title: str = "") -> str:
    lines = [title] if title else []
    lines.append(f"flights {s['flights']} | heard {s['heard']} | tracked (confirmed) {s['tracked']} | "
                 f"instants scored {s['instants']}")
    if "confirm_delay_median_s" in s:
        lines.append(f"confirmation {s['confirm_delay_median_s']:.0f} s after the first detection (median) | "
                     f"extra track ids {s['extra_ids']} | flights with two live tracks {s['flights_with_two_live_tracks']}")
    if "stray_confirmed" in s:
        lines.append(f"confirmed tracks that were never the track on the drone: {s['stray_confirmed']} in {s['hours']:.1f} h of flights "
                     f"({s['false_alarm_frames']} false-alarm frames, {s['tracks_started']} tracks started)")
    if "warning_median_s" in s:
        lines.append(f"confirmed track before ring entry: median {s['warning_median_s']:.0f} s, "
                     f"10th percentile {s['warning_p10_s']:.0f} s")
    if "p50_lead_median_s" in s:
        lines.append(f"P(reach in 10 min) >= 0.5 for the true target: in {100 * s['p50_share']:.0f} % of aimed flights, "
                     f"median {s['p50_lead_median_s']:.0f} s before ring entry")
    if "track_pos_rmse_m" in s:
        lines.append(f"track while heard: position RMSE {s['track_pos_rmse_m']:.0f} m (median {s['track_pos_median_m']:.0f} m), "
                     f"speed RMSE {s['track_speed_rmse']:.1f} m/s, "
                     f"heading error RMSE {s['track_heading_rmse_deg']:.1f} deg (median {s['track_heading_median_deg']:.1f} deg)")
    if "horizons" in s:
        lines.append("horizon |     n | RMSE ours | RMSE straight | ours / straight (95 % interval) | median ours | median straight "
                     "| 90 % region holds | median radius")
        for h, r in s["horizons"].items():
            lo, hi = r.get("ratio_ci", (np.nan, np.nan))
            lines.append(f"{int(h):5d} s | {r['n']:5d} | {r['rmse_m']:7.0f} m | {r['rmse_base_m']:11.0f} m | "
                         f"{r['rmse_m'] / r['rmse_base_m']:11.2f} ({lo:.2f} to {hi:.2f}) | {r['median_m']:9.0f} m | "
                         f"{r['median_base_m']:13.0f} m | {100 * r['coverage']:14.1f} % | {r['radius90_median_m']:9.0f} m")
        for style, rows in s.get("by_style", {}).items():
            parts = [f"{int(h)} s: {r['rmse_m']:.0f} m against {r['rmse_base_m']:.0f} m" for h, r in rows.items()
                     if int(h) in (60, 120, 300)]
            if parts:
                lines.append(f"   flights {style}: " + "; ".join(parts))
    if "site" in s:
        t = s["site"]
        lines.append(f"threatened site (n={t['n']}): top-1 {100 * t['top1']:.1f} % (straight line {100 * t['top1_base']:.1f} %), "
                     f"top-3 {100 * t['top3']:.1f} % (straight line {100 * t['top3_base']:.1f} %), "
                     f"first choice within 3 km of the true target {100 * t['near']:.1f} % (straight line {100 * t['near_base']:.1f} %)")
    if "reach" in s:
        r = s["reach"]
        lines.append(f"P(reach ring in 10 min): Brier {r['brier']:.4f} (always saying the base rate: {r['brier_base_rate']:.4f})")
        lines.append("   said        n   mean said   happened")
        for b in r["bins"]:
            lines.append(f"   {b['from']:.2f}-{b['to']:.2f} {b['n']:6d}   {b['mean_p']:.3f}       {b['happened']:.3f}")
    if "eta" in s:
        e = s["eta"]
        lines.append(f"ETA to ring entry (n={e['n']}): median error {e['median_abs_err_s']:.0f} s "
                     f"({100 * e['median_rel_err']:.0f} %), within 30 %: {100 * e['share_within_30pct']:.0f} %")
    return "\n".join(lines)


def _seeds(text: str):
    a, b = text.split(":")
    return range(int(a), int(b))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", default="2000:2100", help="first:last (last excluded)")
    ap.add_argument("--world", default="synthetic", choices=["synthetic", "dobrogea"],
                    help="synthetic: five made-up sites; dobrogea: Module A's sites around Constanța")
    ap.add_argument("--kind", default=None, choices=["shahed", "decoy", "multirotor"])
    ap.add_argument("--sensor", default="assumed", choices=["assumed", "module_c"],
                    help="assumed: the numbers in dtrack/sim/sensing.py; module_c: Module C as measured "
                         "(data/module_c_sensor.json)")
    ap.add_argument("--false-alarms", type=float, default=None,
                    help="assumed: false frames per node and day (default 1); module_c: multiple of the false-alarm "
                         "rate Module C measured on ESC-50 clips (default 1 = 28.4 frames per node and hour)")
    ap.add_argument("--filter", default="pf", choices=["pf", "ekf"])
    ap.add_argument("--no-delay", action="store_true", help="tracker ignores the travel time of sound")
    ap.add_argument("--min-elevation", type=float, default=0.0,
                    help="nodes drop directions below this elevation in degrees (noise gate 4b says 5)")
    ap.add_argument("--frame-period", type=float, default=2.0, help="seconds between frames of a node")
    ap.add_argument("--range", type=float, default=2000.0, help="nominal hearing range for Shahed-class, metres")
    ap.add_argument("--sigma-factor", type=float, default=1.0,
                    help="reported bearing sigma / true sigma (below 1: the node is over-confident)")
    ap.add_argument("--no-picket", action="store_true", help="only the rings of nodes around the sites")
    ap.add_argument("--uniform-targets", action="store_true", help="the attacker ignores the tiers")
    ap.add_argument("--json", default=None, help="write the summary here")
    args = ap.parse_args()
    cfg = EvalConfig(kind=args.kind)
    cfg.tracker.filter = args.filter
    cfg.tracker.use_delay = not args.no_delay
    if args.sensor == "module_c":
        cfg.sensor = SensorModel.module_c(1.0 if args.false_alarms is None else args.false_alarms)
    else:
        cfg.sensor.frame_period_s = args.frame_period
        cfg.sensor.range_m["shahed"] = cfg.sensor.range_m["decoy"] = args.range
        if args.false_alarms is not None:
            cfg.sensor.false_alarms_per_node_day = args.false_alarms
    cfg.sensor.min_elevation_deg = args.min_elevation
    cfg.sensor.sigma_report_factor = args.sigma_factor
    if args.uniform_targets:
        cfg.attacker.tier_weight = {1: 1.0, 2: 1.0, 3: 1.0}
    if args.world == "dobrogea":
        world = dobrogea_world(line_rows=0 if args.no_picket else 2)
        entry = dobrogea_attacker()
        cfg.attacker.entry_north_m, cfg.attacker.entry_half_width_m = entry.entry_north_m, entry.entry_half_width_m
        cfg.attacker.exit_south_m = entry.exit_south_m
    else:
        world = demo_world(picket=not args.no_picket)
    t0 = time.time()
    runs = evaluate(_seeds(args.seeds), world=world, cfg=cfg)
    s = summarise(runs)
    changed = [f"{k} {v}" for k, v in (("min elevation", args.min_elevation), ("frame period", args.frame_period),
                                       ("range", args.range), ("sigma factor", args.sigma_factor))
               if v != ap.get_default(k.replace(" ", "_"))]
    changed += [name for name, on in (("no picket line", args.no_picket), ("uniform targets", args.uniform_targets)) if on]
    if args.sensor == "module_c":
        changed.insert(0, f"sensor module_c, false alarms x{1.0 if args.false_alarms is None else args.false_alarms:g}")
    elif args.false_alarms is not None:
        changed.insert(0, f"false alarms {args.false_alarms:g} per node and day")
    print(report(s, f"seeds {args.seeds} | world {args.world} | kind {args.kind or 'mixed'} | filter {args.filter} | "
                    f"delay {'ignored' if args.no_delay else 'modelled'} | {', '.join(changed) or 'default settings'} | "
                    f"{len(world.sites)} sites, {len(world.nodes)} nodes | {time.time() - t0:.0f} s"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(s, handle, indent=1)


if __name__ == "__main__":
    main()
