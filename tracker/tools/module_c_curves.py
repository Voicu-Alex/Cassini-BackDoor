"""What Module C reports about a drone, by distance: the numbers behind the simulator's
`SensorModel.module_c()` preset.

    module_c/.venv/bin/python -I tracker/tools/module_c_curves.py        # from the repository root

Module D's simulator has to say how far a node hears a drone and how good its direction
is. Module C can answer that for its own pipeline: this script flies straight passes at
many distances through Module C's synthesiser, its reference node DSP and its live
service (the committed models), exactly as `module_c/demo.py` does, and counts what
comes out per 1-second window. It imports Module C and changes nothing in it.

The result is `tracker/data/module_c_sensor.json`. It is only as right as Module C's
synthesiser: the source levels there are assumptions (decision 0033), not measurements
of a Shahed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))                     # with -I the repository root is not on the path

import numpy as np  # noqa: E402

from module_c import synth  # noqa: E402
from module_c.edge import NodeDSP, WindowContext  # noqa: E402
from module_c.frame import to_hex  # noqa: E402
from module_c.service import Service  # noqa: E402

EDGES_M = [30, 60, 100, 150, 220, 330, 500, 750, 1100, 1700, 2500, 3700, 5500, 8000]

# kind -> (speed m/s, height above the ground m, closest horizontal distance m (log-uniform), half length of the pass m).
# Speeds are Module C's (synth.sample_path). Heights and distances are those of dtrack.sim.targets, so that the
# geometry is the one the simulated nodes will see.
PASSES = {
    "shahed": ((42.0, 52.0), (150.0, 600.0), (50.0, 5000.0), 4000.0),
    "gerbera": ((33.0, 45.0), (150.0, 600.0), (50.0, 5000.0), 4000.0),
    "multirotor_loaded": ((11.0, 22.0), (60.0, 150.0), (10.0, 600.0), 700.0),
    "multirotor_empty": ((11.0, 22.0), (60.0, 150.0), (10.0, 600.0), 700.0),
}
PRE_ROLL_S = 6.0


def one_pass(kind: str, seed: int, svc: Service, start: datetime) -> list[dict]:
    rng = np.random.default_rng(seed)
    (v_lo, v_hi), (h_lo, h_hi), (c_lo, c_hi), half = PASSES[kind]
    speed, height = rng.uniform(v_lo, v_hi), rng.uniform(h_lo, h_hi)
    cpa = float(np.exp(rng.uniform(np.log(c_lo), np.log(c_hi))))
    heading = rng.uniform(0.0, 360.0)
    side = np.radians(heading + 90.0 * rng.choice([-1, 1]))
    event_s = float(int(2.0 * half / speed))
    path = synth.Path(speed, heading, height, cpa * np.sin(side), cpa * np.cos(side), t_cpa_s=PRE_ROLL_S + event_s / 2.0)
    ev = synth.render(kind, rng, pre_roll_s=PRE_ROLL_S, event_s=event_s, path=path)
    dsp = NodeDSP()
    n = dsp.n
    t0 = start.timestamp()
    for i in range(int(PRE_ROLL_S)):
        dsp.window(ev.audio[i * n:(i + 1) * n], WindowContext(t_s=t0 + i, **ev.env))
    cls_true, payload_true = synth.KINDS[kind]
    rows = []
    for w in ev.windows:
        i = int(w["t_s"])
        sigma = float(np.clip(15 - 0.5 * w["snr_db"], 2, 15))                    # as in module_c/demo.py
        az = (w["azimuth_deg"] + rng.normal(0, sigma)) % 360
        el = w["elevation_deg"] + rng.normal(0, sigma / 2)
        ctx = WindowContext(t_s=t0 + i, azimuth_deg=az, elevation_deg=el, bearing_sigma_deg=sigma,
                            vibration_g=w["vibration_g"], node_id=3, tdoa_ref=seed % 64, **ev.env)
        r = dsp.window(ev.audio[i * n:(i + 1) * n], ctx)
        row = {"kind": kind, "event": seed, "t": i, "dist_m": w["dist_m"], "elev_deg": w["elevation_deg"],
               "snr_db": w["snr_db"], "sigma_deg": sigma, "approaching": w["v_radial_mps"] > 0, "sent": r.frame is not None,
               "node_gate": r.gate}
        if r.frame is not None:
            det = svc.handle(to_hex(r.frame), datetime.fromtimestamp(t0 + i + 1.25, tz=timezone.utc))
            pa = det["extra"]["payload_assessment"]
            az_err = (det["bearing_deg"] - w["azimuth_deg"] + 180.0) % 360.0 - 180.0
            row.update(cls=det["class"], cls_raw=svc.last_debug["class_before_gates"], cloud_gate=svc.last_debug["gate"],
                       class_conf=det["class_conf"], drone=det["class"].startswith("drone"), right_class=det["class"] == cls_true,
                       payload=pa["status"], payload_conf=pa["confidence"], payload_right=pa["status"] == payload_true,
                       sigma_reported=det["bearing_sigma_deg"], az_err=az_err, el_err=det["elevation_deg"] - w["elevation_deg"])
        rows.append(row)
    return rows


def table(rows: list[dict]) -> dict:
    """Per distance bin: how often a window becomes a drone detection, and how good it is."""
    edges = np.array(EDGES_M, dtype=float)
    dist = np.array([r["dist_m"] for r in rows])
    which = np.searchsorted(edges, dist) - 1
    out = {key: [] for key in ("windows", "p_frame", "p_drone", "p_right_class", "snr_db", "sigma_deg", "sigma_deg_sd",
                               "az_err_rms_deg", "el_err_rms_deg", "class_conf", "payload_decided", "payload_right",
                               "payload_conf")}

    def mean(values, digits=3):
        return None if len(values) == 0 else round(float(np.mean(values)), digits)

    for b in range(len(edges) - 1):
        here = [r for r, k in zip(rows, which) if k == b]
        drones = [r for r in here if r["sent"] and r["drone"]]
        decided = [r for r in drones if r["payload"] != "unknown"]
        enough = len(here) >= 30
        out["windows"].append(len(here))
        out["p_frame"].append(mean([r["sent"] for r in here]) if enough else None)
        out["p_drone"].append(mean([r["sent"] and r["drone"] for r in here]) if enough else None)
        few = len(drones) < 20
        out["p_right_class"].append(None if few else mean([r["right_class"] for r in drones]))
        out["snr_db"].append(mean([r["snr_db"] for r in here], 1) if enough else None)
        out["sigma_deg"].append(None if few else mean([r["sigma_reported"] for r in drones], 2))
        out["sigma_deg_sd"].append(None if few else round(float(np.std([r["sigma_reported"] for r in drones])), 2))
        out["az_err_rms_deg"].append(None if few else round(float(np.sqrt(np.mean([r["az_err"] ** 2 for r in drones]))), 2))
        out["el_err_rms_deg"].append(None if few else round(float(np.sqrt(np.mean([r["el_err"] ** 2 for r in drones]))), 2))
        out["class_conf"].append(None if few else mean([r["class_conf"] for r in drones]))
        out["payload_decided"].append(None if few else mean([r["payload"] != "unknown" for r in drones]))
        out["payload_right"].append(None if len(decided) < 20 else mean([r["payload_right"] for r in decided]))
        out["payload_conf"].append(None if len(decided) < 20 else mean([r["payload_conf"] for r in decided]))
    return out


def model(rows: list[dict]) -> dict:
    """The few numbers the simulator needs to produce detections like these.

    - The signal-to-noise ratio of a window: snr = snr_1km - 20 log10(d / 1 km) -
      absorption x (d - 1 km) / 1 km, plus what differs from pass to pass (a louder
      engine, a noisier night at the node) and what changes within a pass (gusts).
    - Whether a window becomes a drone detection: a logistic curve in the SNR, with a
      shift for a drone that is coming closer (the node's background estimate has not
      yet got used to its tone).
    - The bearing sigma is not fitted: Module C's synthesiser sets it from the SNR,
      sigma = clip(15 - 0.5 snr, 2, 15), with half of it for the elevation."""
    snr = np.array([r["snr_db"] for r in rows])
    km = np.array([r["dist_m"] for r in rows]) / 1000.0
    event = np.array([r["event"] for r in rows])
    t = np.array([r["t"] for r in rows])
    X = np.column_stack([np.ones(len(km)), -(km - 1.0)])
    snr_1km, absorption = np.linalg.lstsq(X, snr + 20.0 * np.log10(km), rcond=None)[0]
    resid = snr - (snr_1km - 20.0 * np.log10(km) - absorption * (km - 1.0))
    offset = {e: float(resid[event == e].mean()) for e in np.unique(event)}
    within = resid - np.array([offset[e] for e in event])
    a, b = [], []
    for e in np.unique(event):                                   # autocorrelation of the rest at a lag of 5 s
        x = within[event == e][np.argsort(t[event == e])]
        a += list(x[:-5])
        b += list(x[5:])
    rho5 = float(np.corrcoef(a, b)[0, 1])
    # logistic regression by Newton steps: P(drone detection) from the SNR and "approaching"
    y = np.array([bool(r["sent"] and r.get("drone")) for r in rows], dtype=float)
    Z = np.column_stack([np.ones(len(snr)), np.clip(snr, -30.0, 20.0), [float(r["approaching"]) for r in rows]])
    w = np.zeros(3)
    for _ in range(50):
        prob = 1.0 / (1.0 + np.exp(-Z @ w))
        w += np.linalg.solve(Z.T @ (Z * (prob * (1.0 - prob) + 1e-9)[:, None]) + 1e-6 * np.eye(3), Z.T @ (y - prob))
    return {"snr_1km_db": round(float(snr_1km), 2), "absorption_db_per_km": round(float(absorption), 2),
            "snr_between_passes_sd_db": round(float(np.std(list(offset.values()))), 2),
            "snr_within_pass_sd_db": round(float(within.std()), 2),
            "snr_within_pass_tau_s": round(-5.0 / float(np.log(rho5)), 1),
            "detect_logit": {"intercept": round(float(w[0]), 3), "per_db": round(float(w[1]), 4),
                             "approaching": round(float(w[2]), 3), "snr_clip_db": [-30.0, 20.0]}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--events", type=int, default=40, help="passes per kind")
    ap.add_argument("--out", default=str(ROOT / "tracker" / "data" / "module_c_sensor.json"))
    ap.add_argument("--rows", default=None, help="also write every window here (JSON lines)")
    ap.add_argument("--rows-in", default=None, help="summarise windows written earlier with --rows instead of rendering")
    args = ap.parse_args()
    t_run = time.time()
    start = datetime(2026, 11, 28, 1, 0, 0, tzinfo=timezone.utc)
    rows: list[dict] = []
    if args.rows_in:
        with open(args.rows_in) as handle:
            rows = [json.loads(line) for line in handle]
        args.events = len({r["event"] for r in rows if r["kind"] == "shahed"})
    else:
        svc = Service()
        k = 0
        for kind in PASSES:
            for e in range(args.events):
                rows += one_pass(kind, 100_000 * (list(PASSES).index(kind) + 1) + e, svc, start + timedelta(minutes=10 * k))
                k += 1
            print(f"{kind}: {args.events} passes, {time.time() - t_run:.0f} s", file=sys.stderr, flush=True)
    groups = {"shahed": ("shahed",), "gerbera": ("gerbera",), "multirotor": ("multirotor_loaded", "multirotor_empty")}
    metrics = json.loads((ROOT / "module_c" / "out" / "eval" / "metrics.json").read_text())
    commit = subprocess.run(["git", "log", "-1", "--format=%h %cI", "--", "module_c"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    out = {
        "made_by": "tracker/tools/module_c_curves.py",
        "module_c_commit": commit,
        "module_c_models_trained_utc": metrics["meta"]["trained_utc"],
        "passes_per_kind": args.events,
        "note": "Per 1-second window of a straight pass, by distance from the node to where the sound left the drone. "
                "p_drone: the node sent a frame and the service called it a drone (either drone class), after its gates. "
                "sigma_deg: the bearing sigma the detection carries. az_err and el_err: reported minus true direction. "
                "model: see model() in the script; bearing sigma = clip(15 - 0.5 snr, 2, 15) is Module C's own rule.",
        "passes": {name: {"speed_mps": list(PASSES[kinds[0]][0]), "height_m": list(PASSES[kinds[0]][1]),
                          "closest_m": list(PASSES[kinds[0]][2]), "half_length_m": PASSES[kinds[0]][3]}
                   for name, kinds in groups.items()},
        "edges_m": EDGES_M,
        "kinds": {},
        # measured by module_c/build.py on ESC-50 clips, none of which holds a drone
        "false_alarms": {key: metrics["false_alarms"][key] for key in
                         ("audio_hours", "clips", "drone_frames", "drone_frames_per_hour", "clips_with_a_drone_frame",
                          "clips_with_2plus_drone_frames", "clips_with_3plus_drone_frames")},
    }
    for name, kinds in groups.items():
        mine = [r for r in rows if r["kind"] in kinds]
        out["kinds"][name] = {"model": model(mine), **table(mine), "passes": len({r["event"] for r in mine})}
        for side, flag in (("approaching", True), ("receding", False)):
            out["kinds"][name]["p_drone_" + side] = table([r for r in mine if r["approaching"] == flag])["p_drone"]
        gates = {}
        for r in mine:
            if r["sent"] and r.get("cloud_gate"):
                gates[r["cloud_gate"]] = gates.get(r["cloud_gate"], 0) + 1
        out["kinds"][name]["cloud_gates_fired"] = gates
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n")
    if args.rows and not args.rows_in:
        with open(args.rows, "w") as handle:
            for r in rows:
                handle.write(json.dumps({key: (bool(v) if isinstance(v, (bool, np.bool_)) else v) for key, v in r.items()},
                                        default=float) + "\n")
    print(f"wrote {args.out} ({len(rows)} windows, {time.time() - t_run:.0f} s)", file=sys.stderr)


if __name__ == "__main__":
    main()
