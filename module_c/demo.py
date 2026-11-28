"""Scripted demo for the pitch (plan §17, step 5): a Gerbera-class decoy, then a Shahed-class armed drone, both
passing node AC-03 at the Port of Constanța. The frames come from the synthesiser through the reference node DSP,
which is the "recorded frames" fallback of hop 3, and go through the live service exactly as frames from the USB
serial bridge would.

    python -I module_c/demo.py

Writes module_c/demo/frames_gerbera.jsonl and frames_shahed.jsonl (46-hex frames with their received time), then
module_c/out/detections_demo.jsonl and module_c/out/demo_summary.md. Deterministic (fixed seeds).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from module_c import synth  # noqa: E402
from module_c.edge import NodeDSP, WindowContext  # noqa: E402
from module_c.frame import to_hex  # noqa: E402
from module_c.service import Service, iso  # noqa: E402

ROOT = Path(__file__).resolve().parent
ENV = {"temp_c": 9.0, "humidity_pct": 82.0, "pressure_mbar": 1016.0}     # a late-November night on the coast
SCENARIOS = [
    # name, kind, rpm, start (UTC), path: speed m/s, heading deg, altitude m, closest approach east/north m, tdoa_ref
    ("gerbera", "gerbera", 7800, datetime(2026, 11, 28, 3, 10, 0, tzinfo=timezone.utc), (40.0, 250.0, 180.0, 150.0, -420.0), 21),
    ("shahed", "shahed", 5800, datetime(2026, 11, 28, 3, 14, 0, tzinfo=timezone.utc), (47.0, 240.0, 220.0, 180.0, -480.0), 42),
]
ALERT = {"armed_or_loaded": "Alert (red): armed or loaded drone", "unloaded_or_decoy": "Warning (yellow): decoy or empty drone",
         "unknown": "Warning (yellow): payload unknown"}


def make_frames(name: str, kind: str, rpm: float, start: datetime, path_args: tuple, ref: int) -> Path:
    rng = np.random.default_rng(2026 + ref)
    src = synth.sample_source(kind, rng)
    src.families[0].f_hz = rpm / 60
    pre, dur = 6.0, 30.0
    v, head, alt, ce, cn = path_args
    path = synth.Path(v, head, alt, ce, cn, t_cpa_s=pre + 14.0)
    ev = synth.render(kind, rng, pre_roll_s=pre, event_s=dur, env=ENV, source=src, path=path)
    dsp = NodeDSP()
    n = dsp.n
    t0 = start.timestamp() - pre
    for i in range(int(pre)):
        dsp.window(ev.audio[i * n:(i + 1) * n], WindowContext(t_s=t0 + i, **ENV))
    lines = []
    for w in ev.windows:
        i = int(w["t_s"])
        sigma = float(np.clip(15 - 0.5 * w["snr_db"], 2, 15))
        ctx = WindowContext(t_s=t0 + i, azimuth_deg=(w["azimuth_deg"] + rng.normal(0, sigma)) % 360,
                            elevation_deg=w["elevation_deg"] + rng.normal(0, sigma / 2), bearing_sigma_deg=sigma,
                            vibration_g=0.02, node_id=3, tdoa_ref=ref, mode="Pass-By S-Curve", **ENV)
        r = dsp.window(ev.audio[i * n:(i + 1) * n], ctx)
        if r.frame is not None:
            received = datetime.fromtimestamp(t0 + i + 1.25, tz=timezone.utc)     # window end + serial latency
            lines.append(json.dumps({"hex": to_hex(r.frame), "received_utc": iso(received),
                                     "truth": {"kind": kind, "dist_m": round(w["dist_m"]), "snr_db": round(w["snr_db"], 1)}}))
    out = ROOT / "demo" / f"frames_{name}.jsonl"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    return out


def main() -> None:
    svc = Service()
    out_det = ROOT / "out" / "detections_demo.jsonl"
    out_det.parent.mkdir(exist_ok=True)
    all_det, summary = [], ["# Module C demo replay (written by `module_c/demo.py`)", "",
                            "Two synthetic passes over node AC-03 (Port of Constanța), 9 °C, 82 % humidity. Frames: "
                            "`module_c/demo/`. Detections: `module_c/out/detections_demo.jsonl`.", "",
                            "| Pass | Frames sent | Class (majority) | Payload (majority) | Mean payload confidence | f0 observed -> source | Rule of decision 0014 |",
                            "|---|---|---|---|---|---|---|"]
    for name, kind, rpm, start, path_args, ref in SCENARIOS:
        frames = make_frames(name, kind, rpm, start, path_args, ref)
        dets = []
        for line in frames.read_text().splitlines():
            m = json.loads(line)
            dets.append(svc.handle(m["hex"], datetime.fromisoformat(m["received_utc"].replace("Z", "+00:00"))))
        all_det += dets
        cls = Counter(d["class"] for d in dets).most_common(1)[0]
        pay = Counter(d["extra"]["payload_assessment"]["status"] for d in dets if d["class"].startswith("drone"))
        pay_top = pay.most_common(1)[0] if pay else ("unknown", 0)
        conf = np.mean([d["extra"]["payload_assessment"]["confidence"] for d in dets if d["class"].startswith("drone")] or [0])
        last = dets[-1]["extra"]
        summary.append(f"| {name} ({rpm} rpm, truth) | {len(dets)} | {cls[0]} ({cls[1]}/{len(dets)}) | {pay_top[0]} ({pay_top[1]}/{sum(pay.values())}) "
                       f"| {conf:.2f} | {dets[0]['extra']['f0_obs_hz']:.1f} Hz -> {last['f0_dedoppler_hz']:.1f} Hz (est. {last['est_rpm']} rpm) "
                       f"| {ALERT.get(pay_top[0], '-') if cls[0].startswith('drone') else 'no drone'} |")
    out_det.write_text("\n".join(json.dumps(d, separators=(",", ":")) for d in all_det) + "\n")
    summary += ["", "The alert level is Module E's decision (plan §13.1); the last column only applies the rule written "
                "in decision 0014 to Module C's output.", "",
                "Example `detection` (first frame of the Shahed pass):", "", "```json",
                json.dumps(next(d for d in all_det if d["tdoa_ref"].endswith("42")), indent=1), "```"]
    (ROOT / "out" / "demo_summary.md").write_text("\n".join(summary) + "\n")
    print("\n".join(summary[:8]))


if __name__ == "__main__":
    main()
