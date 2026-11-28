"""A pass over several of Module C's nodes, as frames for its live service (hops 3 and 4).

    module_c/.venv/bin/python -I tracker/tools/module_c_scenario.py      # from the repository root

`module_c/demo.py` plays two passes over one node. A tracker needs at least two nodes
to confirm a track, so this script flies a Gerbera-class decoy and then a Shahed-class
drone past all four nodes of `module_c/nodes.json` (Port of Constanța). Each node's
audio comes from Module C's synthesiser and goes through its reference node DSP, as in
`module_c/demo.py`; nothing in Module C is changed. It writes, in `tracker/out/module_c/`:

- `frames.jsonl`: the 23-byte frames with their received time, the input of
  `module_c/service.py --replay`;
- `truth.json`: where the two drones really were, once a second.

The next steps are written by this script as it ends: Module C's service turns the
frames into `detection` messages, and `python -m dtrack.run` tracks them.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))                     # with -I the repository root is not on the path

import numpy as np  # noqa: E402

from module_c import synth  # noqa: E402
from module_c.edge import NodeDSP, WindowContext  # noqa: E402
from module_c.frame import to_hex  # noqa: E402
from module_c.physics import enu_m  # noqa: E402
from module_c.service import iso  # noqa: E402

OUT = ROOT / "tracker" / "out" / "module_c"
ENV = {"temp_c": 9.0, "humidity_pct": 82.0, "pressure_mbar": 1016.0}      # as in module_c/demo.py
PRE_ROLL_S = 6.0
EARTH_M = 6_371_000.0                                                    # as in module_c/physics.py

# Positions are metres east and north of node AC-03. Both drones come from the north and
# fly at the Port of Constanța (site S-090 in module_a/out/sites.geojson, 1587 m east and
# 3914 m south of AC-03). The decoy leads by four minutes, as in module_c/demo.py; the
# engine speeds are the ones of that demo.
ORIGIN = "AC-03"
TARGET_EN = (1587.0, -3914.0)
SCENARIO = [
    # label, kind, rpm, start (UTC), start point (east, north), speed m/s, altitude m above sea level, tdoa_ref
    ("decoy", "gerbera", 7800, datetime(2026, 11, 29, 3, 10, 0, tzinfo=timezone.utc), (700.0, 5000.0), 40.0, 200.0, 21),
    ("shahed", "shahed", 5800, datetime(2026, 11, 29, 3, 14, 0, tzinfo=timezone.utc), (121.0, 5000.0), 47.0, 250.0, 42),
]


def to_wgs(east: float, north: float, lat0: float, lon0: float) -> tuple[float, float]:
    """Inverse of module_c.physics.enu_m."""
    return lat0 + np.degrees(north / EARTH_M), lon0 + np.degrees(east / (EARTH_M * np.cos(np.radians(lat0))))


def main() -> None:
    nodes = {k: v for k, v in json.loads((ROOT / "module_c" / "nodes.json").read_text()).items() if not k.startswith("_")}
    lat0, lon0 = nodes[ORIGIN]["lat"], nodes[ORIGIN]["lon"]
    OUT.mkdir(parents=True, exist_ok=True)
    lines, truth = [], []
    for label, kind, rpm, start, start_en, speed, alt, ref in SCENARIO:
        rng = np.random.default_rng(2026 + ref)
        source = synth.sample_source(kind, rng)
        source.families[0].f_hz = rpm / 60
        leg = np.array(TARGET_EN) - np.array(start_en)
        length = float(np.hypot(leg[0], leg[1]))
        unit = leg / length
        heading = float(np.degrees(np.arctan2(unit[0], unit[1])) % 360.0)
        event_s = float(int(length / speed))
        cls, payload = synth.KINDS[kind]
        path_truth = []
        for k in range(int(event_s) + 1):
            east, north = np.array(start_en) + unit * speed * k
            lat, lon = to_wgs(east, north, lat0, lon0)
            path_truth.append({"t_utc": iso(datetime.fromtimestamp(start.timestamp() + k, tz=timezone.utc)),
                               "lat": round(float(lat), 6), "lon": round(float(lon), 6), "alt_m": alt})
        truth.append({"label": label, "kind": kind, "class": cls, "payload_status": payload, "rpm": rpm,
                      "speed_mps": speed, "heading_deg": round(heading, 1), "tdoa_ref": ref, "path": path_truth})
        for node_id, node in sorted(nodes.items()):
            # the start point as this node sees it; the node is the origin of the synthesiser's path
            lat_s, lon_s = to_wgs(start_en[0], start_en[1], lat0, lon0)
            east_s, north_s = enu_m(lat_s, lon_s, node["lat"], node["lon"])
            path = synth.Path(speed, heading, alt - node["alt_m"] + synth.MAST_M, east_s, north_s, t_cpa_s=PRE_ROLL_S)
            ev = synth.render(kind, rng, pre_roll_s=PRE_ROLL_S, event_s=event_s, env=ENV, source=source, path=path)
            dsp = NodeDSP()
            n = dsp.n
            t0 = start.timestamp() - PRE_ROLL_S
            for i in range(int(PRE_ROLL_S)):
                dsp.window(ev.audio[i * n:(i + 1) * n], WindowContext(t_s=t0 + i, **ENV))
            sent = 0
            for w in ev.windows:
                i = int(w["t_s"])
                sigma = float(np.clip(15 - 0.5 * w["snr_db"], 2, 15))                    # as in module_c/demo.py
                az = el = None
                if node.get("has_doa", False):
                    az = (w["azimuth_deg"] + rng.normal(0, sigma)) % 360
                    el = w["elevation_deg"] + rng.normal(0, sigma / 2)
                ctx = WindowContext(t_s=t0 + i, azimuth_deg=az, elevation_deg=el, bearing_sigma_deg=sigma,
                                    vibration_g=0.02, node_id=int(node_id.split("-")[1]), tdoa_ref=ref,
                                    mode="Pass-By S-Curve", **ENV)
                r = dsp.window(ev.audio[i * n:(i + 1) * n], ctx)
                if r.frame is not None:
                    received = datetime.fromtimestamp(t0 + i + 1.25, tz=timezone.utc)     # window end + serial latency
                    lines.append((received, json.dumps({
                        "hex": to_hex(r.frame), "received_utc": iso(received),
                        "truth": {"label": label, "node_id": node_id, "dist_m": round(w["dist_m"]),
                                  "snr_db": round(w["snr_db"], 1), "azimuth_deg": round(w["azimuth_deg"], 1),
                                  "elevation_deg": round(w["elevation_deg"], 1)}})))
                    sent += 1
            dists = [w["dist_m"] for w in ev.windows]
            print(f"{label:<7} {node_id}: {sent:3d} of {len(ev.windows)} windows sent, closest {min(dists):5.0f} m",
                  file=sys.stderr, flush=True)
    lines.sort(key=lambda pair: pair[0])
    (OUT / "frames.jsonl").write_text("\n".join(text for _, text in lines) + "\n")
    (OUT / "truth.json").write_text(json.dumps({
        "made_by": "tracker/tools/module_c_scenario.py", "synthetic": True, "env": ENV,
        "target": {"site_id": "S-090", "east_of_AC-03_m": TARGET_EN[0], "north_of_AC-03_m": TARGET_EN[1]},
        "drones": truth}, indent=1) + "\n")
    print(f"wrote {len(lines)} frames to {OUT / 'frames.jsonl'}\nnext:\n"
          "  rm -f tracker/out/module_c/detections.jsonl\n"
          "  module_c/.venv/bin/python -I module_c/service.py --replay tracker/out/module_c/frames.jsonl "
          "--out tracker/out/module_c/detections.jsonl --quiet > /dev/null\n"
          "  (cd tracker && ./.venv/bin/python -m dtrack.run --detections out/module_c/detections.jsonl "
          "--tracks out/module_c/tracks.jsonl --feedback out/module_c/feedback.jsonl)", file=sys.stderr)


if __name__ == "__main__":
    main()
