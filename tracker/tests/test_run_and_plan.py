"""The commands: `dtrack.run` on Module C's recorded detections, and the node plan."""
import io
import json
from pathlib import Path

import pytest

from dtrack import redteam
from dtrack.contracts import validate_track
from dtrack.run import Publisher, parse_line, run_file
from dtrack.sim.world import NODES_FILE, SITES_FILE, plan_world
from dtrack.sites import load_sites
from dtrack.tracker import Tracker

RECORDED = Path(__file__).resolve().parents[1] / "out" / "module_c" / "detections.jsonl"
needs_plan = pytest.mark.skipif(not (NODES_FILE.exists() and SITES_FILE.exists()),
                                reason="module_a/out/nodes_plan.geojson or sites.geojson is not there")


def test_a_line_that_is_not_a_detection_is_skipped(capsys):
    assert parse_line("") is None
    assert parse_line("not json") is None
    assert parse_line('{"msg_type": "track"}') is None
    assert parse_line('{"msg_type": "detection", "node_id": "AC-01"}') is None
    assert "skipped a line" in capsys.readouterr().err


@pytest.mark.skipif(not RECORDED.exists(), reason="tracker/out/module_c/detections.jsonl is not there")
def test_module_c_detections_become_valid_track_and_feedback_messages():
    """The pass in out/module_c: Module C's service output for four nodes, one of them
    without direction finding. The Shahed-class drone is tracked; every line written is
    a valid message."""
    dets = [d for d in (parse_line(line) for line in RECORDED.read_text().splitlines()) if d is not None]
    assert len(dets) > 400 and any(not d.has_direction for d in dets)
    tracks, feedback = io.StringIO(), io.StringIO()
    pub = Publisher(Tracker(load_sites(str(SITES_FILE)) if SITES_FILE.exists() else [], seed=0), tracks, feedback)
    run_file(dets, pub, period_s=2.0)
    messages = [json.loads(line) for line in tracks.getvalue().splitlines()]
    assert messages and pub.n_tracks == len(messages)
    for msg in messages:
        validate_track(msg)
        assert msg["last_heard_utc"] <= msg["t_utc"]
    last = messages[-1]
    assert last["class"] == "drone_fixed_wing" and last["payload_status"] == "armed_or_loaded"
    assert len(last["confirmations"]) >= 3
    times = [msg["t_utc"] for msg in messages]
    assert times == sorted(times)
    for line in feedback.getvalue().splitlines():
        fb = json.loads(line)
        assert set(fb) == {"track_id", "lat", "lon", "speed_mps", "heading_deg", "t_utc"}


@needs_plan
def test_the_node_plan_loads_as_a_world():
    world = plan_world()
    ids = [n.node_id for n in world.nodes]
    assert len(ids) > 10 and len(set(ids)) == len(ids)
    assert all(43.5 < n.lat < 45.6 and 27.5 < n.lon < 30.0 for n in world.nodes)
    assert len({n.alt_m for n in world.nodes}) == 1                      # flat ground
    assert len({n.alt_m for n in plan_world(flat=False).nodes}) > 1      # the plan's own heights
    focus = redteam.focus_sites(world)
    assert focus and set(focus) <= {s.site_id for s in world.sites}


@needs_plan
def test_one_red_team_attack_is_scored(monkeypatch):
    """A short attack on a site with nodes around it: the tracker and Module A's rule
    both see it, and the result has what the report needs."""
    monkeypatch.setattr(redteam, "START_M", 7000.0)
    monkeypatch.setattr(redteam, "_WORLD", None)
    world = redteam._world()
    site = redteam.focus_sites(world)[0]
    out = redteam.run_attack((site, 0.0, 500.0, "shahed", 0.0, 11))
    assert out["site"] == site and 120.0 < out["impact"] < 180.0
    assert out["detections"] > 0 and out["nodes"] >= 1 and out["false_frames"] == 0
    assert 0.0 <= out["warn_track"] <= out["impact"] and 0.0 <= out["warn_rule"] <= out["impact"]
    summary = redteam.summarise([out])
    assert summary["all"]["attacks"] == 1 and set(summary["by_site"]) == {site}
    assert "tracker" in redteam.report(summary, {site: "x"})
