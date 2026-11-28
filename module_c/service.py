"""Module C2/C3 live inference: 23-byte frames in (hop 3), `detection` messages out (hop 4), as in docs/CONTRACTS.md.

    python -I module_c/service.py --replay module_c/demo/frames_shahed.jsonl --out module_c/out/detections.jsonl
    cat /dev/cu.usbmodemXXXX | python -I module_c/service.py --stdin          # USB serial fallback (plan §10.3)

Input, one frame per line:
  - JSON: {"hex": "<46 hex>", "received_utc": "2026-11-28T03:14:17.250Z"}   (replay files, a local JSON bridge)
  - text containing `AT+TX=<46 hex>` or a bare 46-character hex token     (serial; received time = local clock)
Output: one `detection` JSON object per line on stdout and/or --out. The transport of hop 4 is open point 1, so this
writes JSON lines and nothing else. A readable summary of each detection goes to stderr.

Per frame: decode (frame.py) -> causal event state per (node, tdoa_ref) -> features (features.py) -> head 1 ->
gates 3-4 (gates.py) -> head 2 for drones -> `detection`. Placeholders this needs (decision 0031):
  - node position, time source and GNSS fix details from nodes.json (open point 5);
  - t_utc rebuilt from `toa_ms_offset` as the latest instant at or before the received time whose UTC milliseconds
    modulo 65536 equal the offset; valid when the frame arrives within 65.5 s (serial, LoRa), not after a Kinéis
    gap of minutes (open point 4, WEAKNESSES W1);
  - node_id and tdoa_ref strings from the 4- and 6-bit numbers (open point 7).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib  # noqa: E402
import numpy as np  # noqa: E402

from module_c import gates  # noqa: E402
from module_c.features import EventState, est_rpm, frame_features  # noqa: E402
from module_c.frame import SPEC, Frame, decode  # noqa: E402
from module_c.physics import enu_m, radial_speed_towards  # noqa: E402

ROOT = Path(__file__).resolve().parent
HEX = re.compile(r"(?:AT\+TX=)?([0-9A-Fa-f]{46})\b")
EVENT_GAP_S = 10.0
LOAD_CATEGORY = {  # (class, status) -> est_load_category (value list: decision 0034, CONTRACTS LoadCategory)
    ("drone_fixed_wing", "armed_or_loaded"): "heavy_warhead_40_50kg",
    ("drone_fixed_wing", "unloaded_or_decoy"): "none_decoy",
    ("drone_multirotor", "armed_or_loaded"): "light_payload_0_3_3kg",
    ("drone_multirotor", "unloaded_or_decoy"): "none",
}


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_time(s: str | None) -> datetime:
    if not s:
        return datetime.now(timezone.utc)
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def t_utc_from_offset(received: datetime, toa_ms_offset: int) -> datetime:
    """Latest instant <= received whose epoch milliseconds modulo 65536 equal the frame's offset (placeholder)."""
    ms = int(received.timestamp() * 1000)
    back = (ms - toa_ms_offset) % 65536
    return datetime.fromtimestamp((ms - back) / 1000, tz=timezone.utc)


class Service:
    def __init__(self, models: Path = ROOT / "models", registry: Path = ROOT / "nodes.json",
                 feedback: list[dict] | None = None):
        self.h1 = joblib.load(models / "head1.joblib")
        self.h2 = joblib.load(models / "head2.joblib")
        self.meta = json.loads((models / "meta.json").read_text())
        self.min_conf = self.meta["payload_min_conf"]
        reg = json.loads(registry.read_text())
        self.nodes = {k: v for k, v in reg.items() if not k.startswith("_")}
        self.default_node = reg.get("_default")
        self.warned: set[str] = set()
        self.events: dict[tuple[str, int], tuple[float, EventState]] = {}
        # hop 5: {track_id, lat, lon, speed_mps, heading_deg[, t_utc]}. Without t_utc (open point 9) the last message
        # of each track wins; with it, the latest message at most 10 s before the detection.
        self.feedback = feedback or []
        import sklearn
        if sklearn.__version__ != self.meta.get("sklearn"):
            print(f"warning: models saved with scikit-learn {self.meta.get('sklearn')}, running {sklearn.__version__}; "
                  "install module_c/requirements.txt or rerun module_c/build.py", file=sys.stderr)

    def _radial_speed(self, node: dict, t_utc: datetime) -> float | None:
        """Velocity feedback (hop 5): per track, the message valid at the detection time; then the track nearest to
        the node within 5 km. Never the nearest point of a whole flight file, which is the CPA (radial speed 0)."""
        latest: dict[str, dict] = {}
        for fb in self.feedback:
            if "t_utc" in fb:
                age = (t_utc - parse_time(fb["t_utc"])).total_seconds()
                if not 0 <= age <= 10:
                    continue
                if fb["track_id"] in latest and parse_time(latest[fb["track_id"]]["t_utc"]) > parse_time(fb["t_utc"]):
                    continue
            latest[fb["track_id"]] = fb                         # without t_utc: the last message of the track wins
        best = None
        for fb in latest.values():
            d = float(np.hypot(*enu_m(fb["lat"], fb["lon"], node["lat"], node["lon"])))
            if d < 5000 and (best is None or d < best[0]):
                best = (d, radial_speed_towards(node["lat"], node["lon"], fb["lat"], fb["lon"], fb["speed_mps"], fb["heading_deg"]))
        return None if best is None else best[1]

    def handle(self, hex_str: str, received: datetime) -> dict:
        fr: Frame = decode(hex_str)
        node_id = SPEC.node_fmt.format(fr.node_id)
        node = self.nodes.get(node_id)
        if node is None:
            if self.default_node is None:
                raise KeyError(f"{node_id} is not in the node registry ({ROOT / 'nodes.json'})")
            node = self.default_node
            if node_id not in self.warned:
                self.warned.add(node_id)
                print(f"warning: {node_id} is not in nodes.json; using _default (position unknown, hpe_m "
                      f"{node['hpe_m']})", file=sys.stderr)
        t_utc = t_utc_from_offset(received, fr.toa_ms_offset)
        t_s = t_utc.timestamp()
        key = (node_id, fr.tdoa_ref)
        last = self.events.get(key)
        ev = last[1] if last and t_s - last[0] <= EVENT_GAP_S else EventState()
        has_doa = bool(node.get("has_doa", False))
        ev.update(t_s, fr, has_doa)
        self.events[key] = (t_s, ev)
        v_r = self._radial_speed(node, t_utc)
        x, info = frame_features(fr, ev, v_radial_mps=v_r)
        proba = self.h1.predict_proba(x[None, :])[0]
        classes = list(self.h1.classes_)
        k = int(np.argmax(proba))
        cls_raw = classes[k]
        cls, gate = gates.apply(cls_raw, ev, has_doa)
        p_drone = float(sum(proba[classes.index(c)] for c in gates.DRONES if c in classes))
        conf = float(proba[k]) if gate is None else max(float(proba[classes.index(cls)]), 1 - p_drone)
        payload = {"status": "unknown", "confidence": 0.0, "est_load_category": "unknown", "decoy_probability": 0.5}
        if cls in gates.DRONES:
            p = float(self.h2.predict_proba(np.append(x, 1.0 if cls == "drone_fixed_wing" else 0.0)[None, :])[0, 1])
            pc = max(p, 1 - p)
            status = ("armed_or_loaded" if p >= 0.5 else "unloaded_or_decoy") if pc >= self.min_conf else "unknown"
            payload = {"status": status, "confidence": round(pc, 3),
                       "est_load_category": LOAD_CATEGORY.get((cls, status), "unknown"), "decoy_probability": round(1 - p, 3)}
        det = {
            "msg_type": "detection", "node_id": node_id, "sensor": "acoustic", "t_utc": iso(t_utc),
            "time_source": node.get("time_source", "gnss_pps"),
            "node_pos": {"lat": node["lat"], "lon": node["lon"], "alt_m": node["alt_m"], "hpe_m": node["hpe_m"]},
            "gnss_status": {"fix": node.get("fix"), "sbas_egnos": node.get("sbas_egnos"), "galileo_sats": node.get("galileo_sats"),
                            "osnma": fr.osnma_status, "health": fr.gnss_health},
            "class": cls, "class_conf": round(conf, 3),
            "bearing_deg": fr.azimuth_deg if has_doa else None,
            "bearing_sigma_deg": fr.bearing_sigma_deg if has_doa else None,
            "elevation_deg": fr.elevation_deg if has_doa else None,
            "tdoa_ref": SPEC.ref_fmt.format(fr.tdoa_ref),
            "extra": {"f0_obs_hz": round(info["f0_obs_hz"], 2), "f0_dedoppler_hz": round(info["f0_dedoppler_hz"], 2),
                      "est_rpm": round(est_rpm(cls, info["f0_dedoppler_hz"])), "c_sound_mps": round(info["c_sound_mps"], 1),
                      "thd_ratio": round(info["thd_ratio"], 3), "payload_assessment": payload},
        }
        self.last_debug = {"class_before_gates": cls_raw, "gate": gate, "dedoppler": info["dedoppler_method"]}
        return det


def lines_in(args) -> list[tuple[str, datetime]]:
    out = []
    src = open(args.replay) if args.replay else sys.stdin
    for line in src:
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            msg = json.loads(line)
            out.append((msg["hex"], parse_time(msg.get("received_utc"))))
            continue
        m = HEX.search(line)
        if m:
            out.append((m.group(1), datetime.now(timezone.utc)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--replay", help="JSON-lines file of frames")
    g.add_argument("--stdin", action="store_true", help="read frames from stdin (serial bridge, AT+TX lines)")
    ap.add_argument("--out", help="append detections to this JSON-lines file")
    ap.add_argument("--feedback", help="JSON-lines velocity feedback from Module D (hop 5)")
    ap.add_argument("--quiet", action="store_true", help="no summary on stderr")
    args = ap.parse_args()
    fb = [json.loads(x) for x in open(args.feedback)] if args.feedback else None
    svc = Service(feedback=fb)
    out = open(args.out, "a") if args.out else None
    src = lines_in(args) if args.replay else None
    stream = src if src is not None else ((m.group(1), datetime.now(timezone.utc)) for ln in sys.stdin for m in [HEX.search(ln)] if m)
    for hx, rec in stream:
        try:
            det = svc.handle(hx, rec)
        except (ValueError, KeyError) as e:
            print(f"skipped frame {hx[:12]}...: {e}", file=sys.stderr)
            continue
        line = json.dumps(det, separators=(",", ":"))
        print(line, flush=True)
        if out:
            out.write(line + "\n")
            out.flush()
        if not args.quiet:
            pa = det["extra"]["payload_assessment"]
            print(f"  {det['node_id']} {det['t_utc'][11:19]}  {det['class']:<20} {det['class_conf']:.2f}  payload {pa['status']:<17} "
                  f"{pa['confidence']:.2f}  f0 {det['extra']['f0_obs_hz']:7.1f} Hz -> {det['extra']['f0_dedoppler_hz']:7.1f} Hz "
                  f"({svc.last_debug['dedoppler']}){'  [' + svc.last_debug['gate'] + ']' if svc.last_debug['gate'] else ''}",
                  file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
