import numpy as np

from dtrack import contracts
from dtrack.sim.sensing import SensorModel, detect
from dtrack.sim.targets import fly_route, random_flight
from dtrack.sim.world import demo_world

WORLD = demo_world()


def _crossing(speed=46.0, alt=300.0, x_km=1.0):
    """A straight flight south across the outer line of nodes."""
    e0, n0 = WORLD.origin
    return fly_route([e0 + x_km * 1000.0, n0 + 36000.0], [[e0 + x_km * 1000.0, n0 + 20000.0]], speed, alt,
                     t0=0.0, rng=np.random.default_rng(0), kind="shahed", cls="drone_fixed_wing",
                     armed=True, target_site=None)


def test_world_has_the_expected_shape():
    assert len(WORLD.sites) == 5 and {s.tier for s in WORLD.sites} == {1, 2, 3}
    assert len(WORLD.nodes) == 73 and len({n.node_id for n in WORLD.nodes}) == 73
    site = WORLD.sites[0]
    ring = [n for n in WORLD.nodes if abs(np.hypot(n.east - site.east, n.north - site.north) - 4000.0) < 1.0]
    assert len(ring) == 8


def test_a_flight_to_a_site_ends_there():
    rng = np.random.default_rng(3)
    for _ in range(5):
        f = random_flight(WORLD, rng, kind="shahed")
        speed = np.linalg.norm(f.velocity(f.t0 + 60.0)[:2])
        assert 150 / 3.6 - 3 < speed < 185 / 3.6 + 3
        if f.target_site:
            site = WORLD.site(f.target_site)
            assert np.hypot(f.pos[-1, 0] - site.east, f.pos[-1, 1] - site.north) < 150.0
            assert f.pos[-1, 2] < 0.5 * f.pos[len(f.pos) // 2, 2]     # it descends on its target


def test_the_reported_direction_points_at_where_the_sound_left_the_drone():
    f = _crossing()
    quiet = SensorModel(sigma_near_deg=0.0, sigma_far_deg=0.0, p_class_correct=1.0, false_alarms_per_node_day=0.0)
    dets = detect(WORLD, [f], quiet, np.random.default_rng(1))
    assert len(dets) > 40
    nodes = {n.node_id: n for n in WORLD.nodes}
    worst_now, worst_then = 0.0, 0.0
    for d in dets:
        node = nodes[d.node_id]
        # solve the emission time independently of the simulator's loop
        te = d.t
        for _ in range(30):
            te = d.t - np.linalg.norm(f.position(te) - node.pos) / quiet.c_sound
        for when, name in ((te, "then"), (d.t, "now")):
            rel = f.position(when) - node.pos
            if np.hypot(rel[0], rel[1]) < 300.0:
                continue                                    # near the zenith one degree of rounding is a lot
            true_bearing = np.degrees(np.arctan2(rel[0], rel[1]) + node.gamma)
            err = abs((d.bearing_deg - true_bearing + 180.0) % 360.0 - 180.0)
            if name == "then":
                worst_then = max(worst_then, err)
            else:
                worst_now = max(worst_now, err)
    assert worst_then <= 0.51            # only the rounding to whole degrees is left
    assert worst_now > 4.0               # against the present position the error is several degrees


def test_detections_follow_the_contract_and_are_sorted():
    f = _crossing()
    dets = detect(WORLD, [f], SensorModel(), np.random.default_rng(2))
    times = [d.t for d in dets]
    assert times == sorted(times)
    for d in dets:
        assert d.cls in contracts.ALL_CLASSES and d.health in contracts.GNSS_HEALTH
        assert 0.0 <= d.bearing_deg < 360.0 and 0.0 <= d.elevation_deg <= 90.0
        assert 1.0 <= d.bearing_sigma_deg <= 16.0 and d.bearing_deg == round(d.bearing_deg)
        again = contracts.Detection.from_dict(d.to_dict())
        assert again.node_id == d.node_id and abs(again.t - d.t) < 1e-5


def test_a_node_does_not_hear_beyond_its_range():
    f = _crossing()
    dets = [d for d in detect(WORLD, [f], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(4))]
    nodes = {n.node_id: n for n in WORLD.nodes}
    for d in dets:
        assert np.linalg.norm(f.position(d.t) - nodes[d.node_id].pos) < 1.25 * 2000.0 + 400.0
