"""A picture of a recorded incursion: tracks, 90 % regions, threatened site.

    python -m dtrack.replay                       # writes out/replay/replay.json
    python -m dtrack.figure                       # draws it to out/replay/replay.png

Left: the map at one moment. Right: what the tracker said about each simulated drone
over time, against what the drone really did. The picture is drawn from the `track`
messages in the file, so it shows what Module E receives, nothing more.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import geo
from .contracts import parse_time
from .sim.world import BACKDROP_FILE, SITES_FILE, load_backdrop
from .sites import load_sites

# Colours: the dataviz reference palette. Two series (blue, orange), checked with its
# validator for colour-blind separation; grey for context; the reserved "critical" red
# for the threatened site, always next to a marker and a label.
INK, MUTED, FAINT, WATER, SURFACE = "#191919", "#666666", "#b5b5b5", "#eef1f4", "#ffffff"
SERIES = ("#257de0", "#f47230")
CRITICAL = "#dc3c3d"
PAYLOAD = {"armed_or_loaded": "armed", "unloaded_or_decoy": "decoy", "unknown": "payload unknown"}


def _plane(lat, lon):
    east, north = geo.to_plane(np.asarray(lat, dtype=float), np.asarray(lon, dtype=float))
    return np.column_stack([np.atleast_1d(east), np.atleast_1d(north)])


def read(replay_path, sites_path=SITES_FILE) -> dict:
    """The recording in the units of the picture: seconds and metres in the plane."""
    with open(replay_path, encoding="utf-8") as handle:
        doc = json.load(handle)
    t0 = parse_time(doc["meta"]["t_start"])
    sites = load_sites(str(sites_path))
    by_id = {s.site_id: s for s in sites}
    flights = []
    for f in doc.get("truth", []):
        t = np.array([parse_time(p["t_utc"]) - t0 for p in f["path"]])
        xy = _plane([p["lat"] for p in f["path"]], [p["lon"] for p in f["path"]])
        flights.append({"label": f["label"], "armed": f["armed"], "target": f.get("target_site"), "t": t, "xy": xy,
                        "tracks": {}})
    tracks = [m for m in doc["messages"] if m["msg_type"] == "track"]
    for m in tracks:
        m["_t"] = parse_time(m["t_utc"]) - t0
        m["_xy"] = _plane(m["state"]["lat"], m["state"]["lon"])[0]
    # which simulated drone is each track message about? the nearest one, within 6 km
    for m in tracks:
        best, miss = None, 6000.0
        for f in flights:
            if not f["t"][0] <= m["_t"] <= f["t"][-1] + 5.0:
                continue
            truth = np.array([np.interp(m["_t"], f["t"], f["xy"][:, k]) for k in (0, 1)])
            d = float(np.hypot(*(m["_xy"] - truth)))
            if d < miss:
                best, miss = f, d
        if best is not None:
            best["tracks"][m["_t"]] = m
    for f in flights:
        f["entry"] = float("nan")
        if f["target"] in by_id:
            site = by_id[f["target"]]
            fine = np.arange(f["t"][0], f["t"][-1] + 0.5, 1.0)
            x, y = np.interp(fine, f["t"], f["xy"][:, 0]), np.interp(fine, f["t"], f["xy"][:, 1])
            inside = np.hypot(x - site.east, y - site.north) <= site.ring_m
            if inside.any():
                f["entry"] = float(fine[np.argmax(inside)])
    detections = [(parse_time(m["t_utc"]) - t0, m["node_id"]) for m in doc["messages"] if m["msg_type"] == "detection"]
    nodes = {n["node_id"]: _plane(n["lat"], n["lon"])[0] for n in doc["nodes"]}
    centre = by_id.get(doc["meta"].get("demo_site"))
    return {"meta": doc["meta"], "sites": sites, "by_id": by_id, "flights": flights, "detections": detections,
            "nodes": nodes, "centre": centre, "span": parse_time(doc["meta"]["t_end"]) - t0}


def p_reach(msg: dict, site_id: str | None) -> float:
    """The message's probability for one site; without a site, the highest it gives to any."""
    values = [s["p_reach_10min"] for s in msg["threatened_sites"] if site_id is None or s["site_id"] == site_id]
    return max(values, default=0.0)


def summary(rec: dict) -> list[str]:
    lines = []
    for f in rec["flights"]:
        times = sorted(f["tracks"])
        if not times:
            lines.append(f"{f['label']}: never tracked")
            continue
        first = f["tracks"][times[0]]
        line = (f"{f['label']}: first track message at {times[0]:.0f} s as {first['track_id']} "
                f"({PAYLOAD[first['payload_status']]})")
        if f["target"]:
            site = rec["by_id"][f["target"]]
            alert = next((t for t in times if p_reach(f["tracks"][t], f["target"]) >= 0.5), None)
            line += f" | true target {site.site_id} {site.name}, ring entered at {f['entry']:.0f} s"
            if alert is not None and alert <= f["entry"]:
                eta = next(s["eta_s"] for s in f["tracks"][alert]["threatened_sites"] if s["site_id"] == f["target"])
                line += (f" | P(reach) >= 0.5 from {alert:.0f} s, {f['entry'] - alert:.0f} s before the ring "
                         f"(ETA said {eta:.0f} s)")
            else:
                line += " | P(reach) did not reach 0.5 before the ring"
        else:
            worst = max(p_reach(f["tracks"][t], None) for t in times)
            line += f" | no target; highest P(reach) it was given for any site: {worst:.2f}"
        lines.append(line)
    return lines


def draw(rec: dict, path, at_s: float | None = None) -> float:
    """Draw the recording at `at_s` seconds from its start. Default: 60 s after the first
    track message about an armed drone. Returns the time drawn."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Circle, Polygon

    flights = rec["flights"]
    order = sorted(range(len(flights)), key=lambda i: (not flights[i]["armed"], i))
    colour = {id(flights[i]): SERIES[k % len(SERIES)] for k, i in enumerate(order)}
    if at_s is None:
        firsts = [min(f["tracks"]) for f in flights if f["tracks"] and f["armed"]] or \
                 [min(f["tracks"]) for f in flights if f["tracks"]] or [0.0]
        at_s = min(firsts) + 60.0
    centre = rec["centre"] or rec["sites"][0]
    e0, n0 = centre.east, centre.north

    def km(xy):
        xy = np.atleast_2d(xy)
        return (xy[:, 0] - e0) / 1000.0, (xy[:, 1] - n0) / 1000.0

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": FAINT,
                         "axes.linewidth": 0.6, "xtick.color": MUTED, "ytick.color": MUTED,
                         "axes.labelcolor": MUTED, "text.color": INK})
    fig = plt.figure(figsize=(12.5, 8.4), dpi=170, facecolor=SURFACE)
    grid = fig.add_gridspec(2, 2, width_ratios=[1.5, 1.0], left=0.055, right=0.985, top=0.885, bottom=0.165,
                            wspace=0.16, hspace=0.42)
    ax = fig.add_subplot(grid[:, 0])

    # view: the flights and the nodes that heard something
    heard_ever = {node for _, node in rec["detections"]}
    pts = np.vstack([f["xy"] for f in flights] + [rec["nodes"][n] for n in heard_ever] + [[e0, n0]])
    x_all, y_all = km(pts)
    pad = 0.07 * max(np.ptp(x_all), np.ptp(y_all))
    xlim = (x_all.min() - pad - 2.0, x_all.max() + pad + 2.0)
    ylim = (y_all.min() - pad - centre.ring_m / 1000.0, y_all.max() + pad)

    if Path(BACKDROP_FILE).exists():
        for shape in load_backdrop():
            if shape["kind"] != "wetland":
                x, y = km(shape["en"])
                if x.max() > xlim[0] and x.min() < xlim[1] and y.max() > ylim[0] and y.min() < ylim[1]:
                    ax.add_patch(Polygon(np.column_stack([x, y]), closed=True, facecolor=WATER, edgecolor="none", zorder=0))

    size = {1: 26, 2: 13, 3: 5}
    for tier in (3, 2, 1):
        x, y = km(np.array([[s.east, s.north] for s in rec["sites"] if s.tier == tier]))
        ax.scatter(x, y, s=size[tier], marker="s", facecolor="#8a8a8a", edgecolor=SURFACE, linewidth=0.4, zorder=2)
    recent = {node for t, node in rec["detections"] if at_s - 30.0 <= t <= at_s}
    ids = list(rec["nodes"])
    x, y = km(np.array([rec["nodes"][i] for i in ids]))
    hot = np.array([i in recent for i in ids])
    ax.scatter(x[~hot], y[~hot], s=16, marker="o", facecolor=SURFACE, edgecolor=MUTED, linewidth=0.7, zorder=3)
    ax.scatter(x[hot], y[hot], s=24, marker="o", facecolor=INK, edgecolor=SURFACE, linewidth=0.6, zorder=4)

    top_alert = None
    for k, i in enumerate(order):
        f = flights[i]
        c = colour[id(f)]
        x, y = km(f["xy"])
        past = f["t"] <= at_s
        ax.plot(x[past], y[past], color=MUTED, linewidth=0.9, zorder=5)
        ax.plot(x[~past], y[~past], color=MUTED, linewidth=0.9, linestyle=(0, (1, 2.2)), zorder=5)
        times = [t for t in sorted(f["tracks"]) if t <= at_s]
        if not times:
            continue
        msg = f["tracks"][times[-1]]
        hx, hy = km(np.array([f["tracks"][t]["_xy"] for t in times]))
        ax.plot(hx, hy, color=c, linewidth=2.0, solid_capstyle="round", zorder=7)
        side = 1.0 if k % 2 == 0 else -1.0
        for pred in msg["prediction"]:
            cx, cy = km(_plane(pred["lat"], pred["lon"]))
            r = pred["radius90_m"] / 1000.0
            ax.add_patch(Circle((cx[0], cy[0]), r, facecolor=c, alpha=0.10, edgecolor="none", zorder=1))
            ax.add_patch(Circle((cx[0], cy[0]), r, facecolor="none", edgecolor=c, linewidth=1.1, zorder=6))
            ax.annotate(f"+{pred['dt_s'] // 60} min", (cx[0] + side * r, cy[0]), xytext=(side * 3, 0),
                        textcoords="offset points", ha="left" if side > 0 else "right", va="center",
                        fontsize=7.5, color=MUTED, zorder=11)
        ax.scatter([hx[-1]], [hy[-1]], s=60, facecolor=c, edgecolor=SURFACE, linewidth=2.0, zorder=9)
        ax.annotate(f"{msg['track_id']}  {PAYLOAD[msg['payload_status']]}\n{msg['state']['speed_mps'] * 3.6:.0f} km/h, "
                    f"{len(msg['confirmations'])} nodes", (hx[-1], hy[-1]), xytext=(side * 11, 9),
                    textcoords="offset points", ha="left" if side > 0 else "right", va="bottom", fontsize=8.5,
                    color=INK, zorder=12, bbox=dict(facecolor=SURFACE, edgecolor="none", alpha=0.85, pad=1.5))
        if top_alert is None and msg["threatened_sites"]:
            top_alert = msg

    if top_alert is not None:
        top = top_alert["threatened_sites"][0]
        site = rec["by_id"][top["site_id"]]
        sx, sy = km([site.east, site.north])
        ring = site.ring_m / 1000.0
        ax.add_patch(Circle((sx[0], sy[0]), ring, facecolor="none", edgecolor=CRITICAL, linewidth=1.6, zorder=8))
        ax.scatter(sx, sy, s=70, marker="^", facecolor=CRITICAL, edgecolor=SURFACE, linewidth=1.2, zorder=10)
        ax.annotate(f"▲ {site.site_id} {site.name} (tier {site.tier})\n"
                    f"{top_alert['track_id']}: P(ring reached within 10 min) = {top['p_reach_10min']:.2f}\n"
                    f"ETA to the ring {top['eta_s'] / 60.0:.1f} min",
                    (sx[0], sy[0] - ring), xytext=(0, -5), textcoords="offset points", ha="center", va="top",
                    fontsize=8.5, color=INK, zorder=12, bbox=dict(facecolor=SURFACE, edgecolor="none", alpha=0.85, pad=1.5))

    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.set_xlabel(f"km east of {centre.name}")
    ax.set_ylabel(f"km north of {centre.name}")
    ax.tick_params(length=2.5, width=0.6)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)

    handles = []
    for i in order:
        f = flights[i]
        handles.append(Line2D([], [], color=colour[id(f)], linewidth=2.0,
                              label=f"track and 90 % regions: {f['label']}"))
    handles += [
        Line2D([], [], color=MUTED, linewidth=0.9, label="true path of a simulated drone (dotted: still to come)"),
        Line2D([], [], color=CRITICAL, linewidth=1.6, marker="^", markersize=6, markerfacecolor=CRITICAL,
               markeredgecolor=SURFACE, label="most threatened site and its ring"),
        Line2D([], [], linestyle="none", marker="s", markersize=5.5, markerfacecolor="#8a8a8a", markeredgecolor=SURFACE,
               label="site (larger: higher tier)"),
        Line2D([], [], linestyle="none", marker="o", markersize=4.5, markerfacecolor=SURFACE, markeredgecolor=MUTED,
               label="simulated node (black: heard a drone in the last 30 s)"),
    ]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.05, 0.015), ncol=2, frameon=False, fontsize=8.5,
               handlelength=2.4, columnspacing=2.2, labelspacing=0.5)

    panels = (("p", "Probability of reaching a ring within 10 min"),
              ("eta", "Minutes to ring entry: said (colour) and true (grey)"))
    for row, (key, title) in enumerate(panels):
        axr = fig.add_subplot(grid[row, 1])
        for i in order:
            f = flights[i]
            c = colour[id(f)]
            times = np.array(sorted(f["tracks"]))
            if times.size == 0:
                continue
            keep = times <= f["entry"] if np.isfinite(f["entry"]) else np.ones(times.size, dtype=bool)
            times = times[keep]
            if times.size == 0:
                continue
            msgs = [f["tracks"][t] for t in times]
            if key == "p":
                value = np.array([p_reach(m, f["target"]) for m in msgs])
                axr.plot(times / 60.0, value, color=c, linewidth=2.0, solid_capstyle="round")
                axr.scatter([times[-1] / 60.0], [value[-1]], s=34, facecolor=c, edgecolor=SURFACE, linewidth=1.5, zorder=5)
                what = (f"for its target, {rec['by_id'][f['target']].name}" if f["target"] else "highest for any site (it has no target)")
                axr.annotate(what, (times[-1] / 60.0, value[-1]), xytext=(7, 0), textcoords="offset points",
                             ha="left", va="center", fontsize=8, color=INK)
            elif f["target"]:
                said = np.array([next((s["eta_s"] for s in m["threatened_sites"] if s["site_id"] == f["target"]), np.nan)
                                 for m in msgs]) / 60.0
                axr.plot(times / 60.0, (f["entry"] - times) / 60.0, color=FAINT, linewidth=1.4)
                axr.plot(times / 60.0, said, color=c, linewidth=2.0, solid_capstyle="round")
            if np.isfinite(f["entry"]):
                axr.axvline(f["entry"] / 60.0, color=MUTED, linewidth=0.7)
                if key == "p":
                    axr.annotate("true ring entry", (f["entry"] / 60.0, 0.0), xytext=(-3, 3), textcoords="offset points",
                                 ha="right", va="bottom", fontsize=7.5, color=MUTED, rotation=90)
        axr.axvline(at_s / 60.0, color=INK, linewidth=0.7)
        if key == "p":
            axr.set_ylim(-0.03, 1.06)
            axr.annotate("map drawn here", (at_s / 60.0, 1.06), xytext=(3, -2), textcoords="offset points",
                         ha="left", va="top", fontsize=7.5, color=MUTED)
        else:
            axr.set_ylim(0.0, None)
        lo = min((min(f["tracks"]) for f in flights if f["tracks"]), default=0.0) / 60.0
        axr.set_xlim(lo - 0.4, lo + (rec["span"] / 60.0 - lo) * (1.55 if key == "p" else 1.0) + 0.4)
        axr.set_title(title, loc="left", fontsize=9.5, color=INK, pad=6)
        axr.set_xlabel("minutes since the start of the recording")
        axr.grid(True, color="#e6e6e6", linewidth=0.6)
        axr.set_axisbelow(True)
        axr.tick_params(length=2.5, width=0.6)
        for spine in ("top", "right"):
            axr.spines[spine].set_visible(False)

    fig.suptitle(f"Recorded incursion, {at_s / 60.0:.1f} min in: what the tracker reports", x=0.055, y=0.965,
                 ha="left", fontsize=13, color=INK)
    fig.text(0.055, 0.925, "Simulated drones and simulated nodes over Module A's real sites. Circles: where each track "
                           "expects its drone in 1, 5 and 10 minutes (90 % regions).", fontsize=9, color=MUTED, ha="left")
    fig.text(0.985, 0.012, "Sites and water © OpenStreetMap contributors", fontsize=7, color=MUTED, ha="right")
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)
    return at_s


def main() -> None:
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--replay", default=str(here / "out" / "replay" / "replay.json"))
    ap.add_argument("--sites", default=str(SITES_FILE))
    ap.add_argument("--out", default=None, help="default: next to the replay file, with .png")
    ap.add_argument("--at", type=float, default=None, help="seconds from the start of the recording")
    args = ap.parse_args()
    rec = read(args.replay, args.sites)
    for line in summary(rec):
        print(line)
    out = args.out or str(Path(args.replay).with_suffix(".png"))
    at = draw(rec, out, args.at)
    print(f"{out} (drawn at {at:.0f} s)")


if __name__ == "__main__":
    main()
