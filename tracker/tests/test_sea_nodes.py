"""Sea nodes in the replay: which ones are loaded, and how far they hear."""
import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from dtrack import replay
from dtrack.sim.sensing import SensorModel, detect
from dtrack.sim.targets import fly_route
from dtrack.sim.world import World

SEA_FILE = Path(replay.DEFAULT_SEA_NODES)
needs_sea = pytest.mark.skipif(not SEA_FILE.exists(), reason="module_a/out/sea_nodes.geojson is not there")


@needs_sea
def test_sea_nodes_load_without_the_hydrophone_and_hear_less_far():
    features = json.loads(SEA_FILE.read_text(encoding="utf-8"))["features"]
    with_mic = [f for f in features if "air_mic" in f["properties"]["sensors"] and f["properties"]["alt_m"] is not None]
    nodes, roles, mounts = replay.load_sea_nodes(str(SEA_FILE), land_horizon_m=2320.0)
    assert len(nodes) == len(with_mic) < len(features)
    assert all(0.0 < n.range_factor < 1.0 for n in nodes)
    assert set(mounts.values()) <= {"moored_buoy", "platform"}
    assert set(roles) == {n.node_id for n in nodes}


def test_a_node_with_a_smaller_range_factor_hears_a_passing_drone_less_often():
    rng = np.random.default_rng(3)
    node = replay.Node(node_id="N", east=0.0, north=0.0, alt_m=1.0, lat=44.0, lon=28.6, gamma=0.0)
    flight = fly_route(start=(-6000.0, 1500.0), waypoints=[(6000.0, 1500.0)], speed=45.0, alt=150.0, t0=0.0,
                       rng=rng, kind="shahed", cls="drone_fixed_wing", armed=True, target_site=None)
    heard = []
    for factor in (1.0, 0.4):
        world = World(sites=[], nodes=[dataclasses.replace(node, range_factor=factor)], origin=(0.0, 0.0))
        dets = detect(world, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(5))
        heard.append(len(dets))
    assert heard[0] > heard[1]
    assert heard[1] == 0          # 1.5 km to the side is beyond 1.25 x 0.4 x 2,000 m
