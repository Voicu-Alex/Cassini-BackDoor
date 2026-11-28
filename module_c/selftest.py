"""Self-test of Module C2/C3: python -I module_c/selftest.py  (from the repo root; needs the trained models)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from module_c import tdoa  # noqa: E402
from module_c.edge import FS, NodeDSP, WindowContext  # noqa: E402
from module_c.features import EventState  # noqa: E402
from module_c.frame import Frame, decode, encode, to_hex  # noqa: E402
from module_c.physics import iso9613_alpha_db_per_m  # noqa: E402
from module_c.service import Service, t_utc_from_offset  # noqa: E402

DETECTION_KEYS = {"msg_type", "node_id", "sensor", "t_utc", "time_source", "node_pos", "gnss_status", "class", "class_conf",
                  "bearing_deg", "bearing_sigma_deg", "elevation_deg", "tdoa_ref", "extra"}


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  (' + detail + ')' if detail else ''}")
    return ok


def main() -> int:
    ok = True
    f = Frame(node_id=3, osnma_status="failed", gnss_health="suspected_spoofing", toa_ms_offset=65535, temp_c=-12.5,
              humidity_pct=100, pressure_mbar=1031, f0_hz=196.37, doppler_slope_hz_s=-63.5,
              harmonics_dbfs=(-31.2, -27.9, -40.1, -35.5), band_dbfs=(-25.0, -33.3, -48.8), bw_hz=2.4, crest_db=4.2,
              azimuth_deg=359.0, elevation_deg=90.0, spl_db=72.0, bearing_sigma_deg=4.0, vibration_g=0.05,
              mode="Swarm Batch", tdoa_ref=63)
    g = decode("AT+TX=" + to_hex(f))
    ok &= check("frame is 23 bytes and round-trips", len(encode(f)) == 23 and g == decode(encode(g)))
    ok &= check("quantisation within one step", abs(g.f0_hz - f.f0_hz) <= 0.05 and abs(g.harmonics_dbfs[0] - f.harmonics_dbfs[0]) <= 0.25
                and g.azimuth_deg == 359 and g.elevation_deg == 90 and g.tdoa_ref == 63 and g.doppler_slope_hz_s == -63.5,
                f"f0 {g.f0_hz}, H1 {g.harmonics_dbfs[0]}")
    a = iso9613_alpha_db_per_m(np.array([125, 1000, 4000]), 20, 70, 1013.25) * 1000
    ok &= check("ISO 9613-1 vs ISO 9613-2 table (20 C, 70 %)", abs(a[0] - 0.3) < 0.1 and abs(a[1] - 5.0) < 0.2 and abs(a[2] - 22.9) < 0.5,
                f"{np.round(a, 2)} dB/km")
    rng = np.random.default_rng(0)
    t = np.arange(3 * FS) / FS
    phase = 2 * np.pi * np.cumsum(190.0 + 2.0 * t) / FS
    x = sum(a_ * np.sin(k * phase) for k, a_ in zip((1, 2, 3, 4), (0.05, 0.08, 0.03, 0.04))) + 0.01 * rng.standard_normal(len(t))
    dsp = NodeDSP()
    res = [dsp.window(x[i * FS:(i + 1) * FS], WindowContext(t_s=i)) for i in range(3)]
    ok &= check("node DSP: harmonic tone sent, f0 and slope right", all(r.frame for r in res) and abs(res[1].frame.f0_hz - 193.0) < 0.3
                and abs(res[1].frame.doppler_slope_hz_s - 2.0) < 0.3, f"f0 {res[1].frame.f0_hz:.2f}, slope {res[1].frame.doppler_slope_hz_s:.2f}")
    noise = 0.05 * rng.standard_normal(10 * FS)
    dsp = NodeDSP()
    ok &= check("node DSP: white noise not sent", not any(dsp.window(noise[i * FS:(i + 1) * FS], WindowContext(t_s=i)).frame for i in range(10)))
    sent = datetime(2026, 11, 28, 3, 14, 15, 123000, tzinfo=timezone.utc)
    off = int(sent.timestamp() * 1000) % 65536
    ok &= check("t_utc rebuilt from toa_ms_offset (2 s delivery)", t_utc_from_offset(sent + timedelta(seconds=2), off) == sent)
    c = 331.3 + 0.606 * 15
    nodes = np.array([[0, 0], [1000, 0], [0, 1000], [1000, 1000]], float)
    src = np.array([300.0, 650.0])
    toa = np.hypot(*(src - nodes).T) / c + rng.normal(0, 1e-4, 4)
    xy, cov, _ = tdoa.solve(nodes, toa, 15.0, toa_sigma_s=1e-4)
    ok &= check("TDOA: 4 nodes, 0.1 ms noise", np.hypot(*(xy - src)) < 5, f"error {np.hypot(*(xy - src)):.2f} m")
    ev = EventState()
    for k in range(30):
        xx = 47 * (k - 14)
        f0 = 193.3 * c / (c + 47 * xx / np.hypot(558, xx))
        ev.update(float(k), Frame(f0_hz=f0 if k % 7 else f0 / 2, temp_c=15.0), False)     # with octave errors
    ok &= check("pass-by Doppler fit (with octave errors)", ev.f_src is not None and abs(ev.f_src - 193.3) < 1.0,
                f"f_src {ev.f_src}, v {ev.speed_mps}")
    demo = Path(__file__).resolve().parent / "demo" / "frames_shahed.jsonl"
    if demo.exists():
        svc = Service()
        dets = [svc.handle(m["hex"], datetime.fromisoformat(m["received_utc"].replace("Z", "+00:00")))
                for m in map(json.loads, demo.read_text().splitlines())]
        d = dets[-1]
        ok &= check("service: detection has the contract fields", set(d) == DETECTION_KEYS and set(d["extra"]["payload_assessment"])
                    == {"status", "confidence", "est_load_category", "decoy_probability"}, ", ".join(sorted(set(d) ^ DETECTION_KEYS)))
        ok &= check("service: Shahed demo pass -> fixed-wing, armed", d["class"] == "drone_fixed_wing"
                    and d["extra"]["payload_assessment"]["status"] == "armed_or_loaded", f"{d['class']}, {d['extra']['payload_assessment']['status']}")
        lines = demo.read_text().splitlines()
        m = json.loads(lines[0])
        fr = decode(m["hex"])
        fr.node_id = 0
        d0 = svc.handle(encode(fr).hex(), datetime.fromisoformat(m["received_utc"].replace("Z", "+00:00")))
        ok &= check("service: unknown node id falls back to _default", d0["node_id"] == "AC-00" and d0["node_pos"]["hpe_m"] >= 1000
                    and d0["bearing_deg"] is None)
        node = {"lat": 44.1733, "lon": 28.6383}
        fb = [{"track_id": "TRK-1", "t_utc": f"2026-11-28T03:14:{k:02d}Z", "lat": 44.1733, "lon": 28.6383 - (20 - k) * 0.0006,
               "speed_mps": 47.0, "heading_deg": 90.0} for k in range(0, 40, 2)]
        s2 = Service(feedback=fb)
        v_early = s2._radial_speed(node, datetime(2026, 11, 28, 3, 14, 5, tzinfo=timezone.utc))
        ok &= check("service: velocity feedback matched in time, not at the CPA", v_early is not None and v_early > 40, f"v_r {v_early}")
    print("ALL PASS" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
