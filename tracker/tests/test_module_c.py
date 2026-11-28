"""Module C's real output (hop 4): the detections Flavius's service wrote for his demo."""
import json
from pathlib import Path

import numpy as np
import pytest

from dtrack.contracts import Detection
from dtrack.tracker import Tracker

DEMO = Path(__file__).resolve().parents[2] / "module_c" / "out" / "detections_demo.jsonl"
pytestmark = pytest.mark.skipif(not DEMO.exists(), reason="module_c/out/detections_demo.jsonl is not there")


def _messages():
    return [json.loads(line) for line in DEMO.read_text().splitlines() if line.strip()]


def test_every_demo_detection_parses():
    messages = _messages()
    assert len(messages) > 20
    for msg in messages:
        d = Detection.from_dict(msg)
        assert d.node_id == msg["node_id"] and d.cls == msg["class"]
        assert d.payload_status == msg["extra"]["payload_assessment"]["status"]
        assert d.c_sound_mps == msg["extra"]["c_sound_mps"]
        assert d.has_direction and 0.0 <= d.bearing_deg < 360.0 and 1.0 <= d.bearing_sigma_deg <= 15.0


def test_null_angles_and_null_gnss_details_parse():
    """What the service sends for a node without a microphone array, or one missing from its registry."""
    msg = _messages()[0]
    msg.update(bearing_deg=None, bearing_sigma_deg=None, elevation_deg=None)
    msg["gnss_status"].update(fix=None, sbas_egnos=None, galileo_sats=None)
    msg["node_pos"]["hpe_m"] = 1000.0
    d = Detection.from_dict(json.loads(json.dumps(msg)))
    assert not d.has_direction and d.hpe_m == 1000.0
    again = Detection.from_dict(json.loads(json.dumps(d.to_dict())))
    assert not again.has_direction and again.gnss["fix"] is None


def test_one_node_alone_follows_the_pass_but_confirms_nothing():
    """Both demo passes are heard by AC-03 only. The tracker keeps a tentative track on
    each, with Module C's payload call, and confirms neither: that needs two nodes."""
    tracker = Tracker([], seed=0)
    messages = _messages()
    passes = {}
    for msg in messages:
        passes.setdefault(msg["tdoa_ref"], []).append(msg)
    assert len(passes) == 2
    calls = {}
    for ref, group in passes.items():
        tracker.process(group)
        live = tracker.live()
        assert len(live) >= 1 and not tracker.live("confirmed")
        best = max(live, key=lambda tr: tr.hits)
        assert best.hits >= 0.6 * sum(m["class"].startswith("drone") for m in group)
        calls[ref] = best.payload()[0]
        tracker.tracks.clear()
    assert set(calls.values()) == {"armed_or_loaded", "unloaded_or_decoy"}
    assert tracker.counts["ignored_class"] == sum(not m["class"].startswith("drone") for m in messages)
