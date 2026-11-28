import json

import numpy as np
import pytest

from dtrack.contracts import validate_track
from dtrack.ekf import EKF
from dtrack.sim.sensing import SensorModel, detect
from dtrack.sim.targets import fly_route
from dtrack.sim.world import demo_world
from dtrack.tracker import Tracker, TrackerConfig

WORLD = demo_world()


def _flight(speed=46.0, alt=300.0, x_km=1.0, to=None, **kw):
    e0, n0 = WORLD.origin
    end = [e0 + x_km * 1000.0, n0 + 20000.0] if to is None else to
    return fly_route([e0 + x_km * 1000.0, n0 + 36000.0], [end], speed, alt, t0=0.0,
                     rng=np.random.default_rng(0), kind="shahed", cls="drone_fixed_wing", armed=True,
                     target_site=None, **kw)


def _run(flight, sensor=None, config=None, seed=1):
    dets = detect(WORLD, [flight], sensor or SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(seed))
    tracker = Tracker(WORLD.sites, config, seed=seed)
    tracker.process(dets)
    return tracker, dets


@pytest.mark.parametrize("kind", ["pf", "ekf"])
def test_one_drone_gives_one_confirmed_track_near_the_truth(kind):
    flight = _flight()
    tracker, dets = _run(flight, config=TrackerConfig(filter=kind))
    confirmed = tracker.live("confirmed")
    assert len(confirmed) == 1
    tr = confirmed[0]
    truth = flight.position(tr.filt.t)
    velocity = flight.velocity(tr.filt.t)
    assert np.hypot(*(tr.filt.x[:2] - truth[:2])) < 400.0
    assert abs(tr.filt.speed - np.hypot(velocity[0], velocity[1])) < 8.0
    assert len(tr.confirmations) >= 2 and tr.cls == "drone_fixed_wing"


def test_track_message_follows_the_contract():
    flight = _flight()
    tracker, dets = _run(flight)
    t = max(d.t for d in dets)
    messages = tracker.messages(t)
    assert len(messages) == 1
    msg = json.loads(json.dumps(messages[0]))              # it must survive JSON
    validate_track(msg)
    assert [p["dt_s"] for p in msg["prediction"]] == [60, 300, 600]
    radii = [p["radius90_m"] for p in msg["prediction"]]
    assert radii == sorted(radii)
    assert msg["payload_status"] in ("armed_or_loaded", "unloaded_or_decoy")
    assert 0.0 <= msg["p_real"] <= 0.99
    # heading is clockwise from true north: this flight goes south
    assert abs(msg["state"]["heading_deg"] - 180.0) < 15.0
    # the list is sorted by the probability that the site is the target
    shares = [s["p_target"] for s in msg["threatened_sites"]]
    assert shares and shares[1:] == sorted(shares[1:], reverse=True) and shares[0] >= 0.7 * max(shares)
    assert all(0.0 <= s["p_reach_10min"] <= 1.0 and s["eta_s"] >= 0.0 for s in msg["threatened_sites"])


def test_a_coasting_track_keeps_reporting_and_its_region_grows():
    flight = _flight()
    tracker, dets = _run(flight)
    t = max(d.t for d in dets)
    now = tracker.messages(t)[0]
    later = tracker.messages(t + 120.0)[0]
    validate_track(later)
    assert later["track_id"] == now["track_id"]
    assert later["cov_m"][0][0] + later["cov_m"][1][1] > now["cov_m"][0][0] + now["cov_m"][1][1]
    assert later["state"]["lat"] < now["state"]["lat"]     # it kept flying south


def test_too_fast_for_a_drone_is_not_confirmed():
    """Noise gate 5: something at 100 m/s is an aircraft, whatever the classifier said."""
    tracker, _ = _run(_flight(speed=100.0))
    assert tracker.live("confirmed") == []


def test_one_node_alone_does_not_confirm():
    flight = _flight()
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))
    loudest = max({d.node_id for d in dets}, key=lambda n: sum(d.node_id == n for d in dets))
    tracker = Tracker(WORLD.sites, seed=1)
    tracker.process([d for d in dets if d.node_id == loudest])
    assert tracker.live("confirmed") == []
    assert tracker.counts["initiated"] >= 1 and tracker.ended == []


def test_other_classes_are_ignored():
    flight = _flight()
    dets = detect(WORLD, [flight], SensorModel(p_class_correct=0.0, false_alarms_per_node_day=0.0),
                  np.random.default_rng(1))
    assert dets and all(d.cls == "aircraft_helicopter" for d in dets)
    tracker = Tracker(WORLD.sites)
    tracker.process(dets)
    assert tracker.tracks == [] and tracker.counts["ignored_class"] == len(dets)


def test_messages_as_dicts_in_any_order():
    flight = _flight()
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))
    shuffled = [d.to_dict() for d in dets]
    np.random.default_rng(5).shuffle(shuffled)
    tracker = Tracker(WORLD.sites, seed=1)
    tracker.process(shuffled)
    assert len(tracker.live("confirmed")) == 1


def test_velocity_feedback_has_the_contract_fields():
    flight = _flight()
    tracker, dets = _run(flight)
    fb = tracker.feedback(max(d.t for d in dets))
    assert len(fb) == 1 and set(fb[0]) == {"track_id", "lat", "lon", "speed_mps", "heading_deg", "t_utc"}
    # Module C matches the feedback to its detection by time (its proposal for open point 9)
    from dtrack.contracts import parse_time
    assert abs(parse_time(fb[0]["t_utc"]) - max(d.t for d in dets)) < 1e-3


def test_degraded_gnss_widens_the_measurement_noise():
    flight = _flight()
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))
    tracker = Tracker(WORLD.sites)
    d = dets[len(dets) // 2]
    ok = tracker.measurement(d).R
    import dataclasses
    bad = tracker.measurement(dataclasses.replace(d, health="suspected_jamming")).R
    assert np.allclose(bad, 4.0 * ok)


def test_kalman_filter_settles_on_clean_bearings():
    """Three nodes, noise-free directions of a drone on a straight line."""
    from dtrack.measure import Measurement, angles
    nodes = [np.array([0.0, 0.0, 10.0]), np.array([3000.0, 0.0, 10.0]), np.array([1500.0, 2500.0, 10.0])]
    truth = np.array([500.0, 1500.0, 300.0, 40.0, -10.0, 0.0])
    P0 = np.diag([300.0 ** 2] * 2 + [100.0 ** 2] + [40.0 ** 2] * 2 + [5.0 ** 2])
    ekf = EKF(truth + np.array([200.0, -150.0, 50.0, 0.0, 0.0, 0.0]) * 1.0 - np.concatenate([np.zeros(3), truth[3:]]),
              P0, 0.0, q_h=0.01, q_v=0.01)
    R = np.diag([np.radians(0.5) ** 2] * 2)
    for step in range(1, 40):
        t = float(step)
        x = truth.copy()
        x[:3] += truth[3:] * t
        for node in nodes:
            ekf.update(Measurement(t=t, z=angles(x, node, 340.0), R=R, node=node, gamma=0.0, c=340.0))
    assert np.linalg.norm(ekf.x[:3] - x[:3]) < 25.0
    assert np.linalg.norm(ekf.x[3:5] - truth[3:5]) < 1.5


def test_a_track_says_when_it_was_last_heard():
    from dtrack.contracts import parse_time
    flight = _flight()
    tracker, dets = _run(flight)
    t = max(d.t for d in dets)
    now = tracker.messages(t)[0]
    later = tracker.messages(t + 90.0)[0]
    assert abs(parse_time(now["last_heard_utc"]) - t) < 1.0
    assert later["last_heard_utc"] == now["last_heard_utc"] and later["t_utc"] != now["t_utc"]


def test_the_course_made_good_of_a_straight_flight_is_its_velocity():
    flight = _flight()
    tracker, dets = _run(flight)
    tr = tracker.live("confirmed")[0]
    ve, vn, sigma = tracker.made_good(tr)
    truth = flight.velocity(tr.filt.t - 30.0)
    # the estimate comes with its own sigma (about 5 m/s here); over twelve seeds the error is 3 to 4 m/s RMS
    assert abs(ve - truth[0]) < 3.0 * sigma and abs(vn - truth[1]) < 3.0 * sigma and 1.0 < sigma < 8.0


def test_two_drones_three_kilometres_apart_get_a_track_each():
    e0, n0 = WORLD.origin
    def one(x_km, armed, seed):
        return fly_route([e0 + x_km * 1000.0, n0 + 36000.0], [[e0 + x_km * 1000.0, n0 + 20000.0]], 46.0, 300.0,
                         t0=0.0, rng=np.random.default_rng(seed), kind="shahed" if armed else "decoy",
                         cls="drone_fixed_wing", armed=armed, target_site=None)
    flights = [one(1.0, True, 0), one(4.0, False, 1)]
    sensor = SensorModel(false_alarms_per_node_day=0.0, payload_accuracy=1.0)
    dets = detect(WORLD, flights, sensor, np.random.default_rng(2))
    tracker = Tracker(WORLD.sites, seed=2)
    tracker.process(dets)
    confirmed = tracker.live("confirmed")
    assert len(confirmed) == 2
    calls = set()
    for tr in confirmed:
        k = min((0, 1), key=lambda i: np.hypot(*(tr.filt.x[:2] - flights[i].position(tr.filt.t)[:2])))
        assert np.hypot(*(tr.filt.x[:2] - flights[k].position(tr.filt.t)[:2])) < 400.0
        calls.add((k, tr.payload()[0]))
    assert calls == {(0, "armed_or_loaded"), (1, "unloaded_or_decoy")}


def test_the_first_threatened_site_does_not_flip_between_neighbours():
    """Two sites 400 m apart have almost the same rings, so their probabilities differ
    only by the noise of the samples. The more important one is named first, every time."""
    from dtrack.sites import Site
    e0, n0 = WORLD.origin
    twins = [Site("S-900", "minor twin", 2, 3000.0, e0 + 1000.0, n0 + 12000.0, score=40.0),
             Site("S-901", "major twin", 1, 3000.0, e0 + 1400.0, n0 + 12000.0, score=80.0),
             Site("S-902", "far away", 1, 3000.0, e0 - 60000.0, n0 + 12000.0, score=90.0)]
    flight = _flight()
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))
    tracker = Tracker(twins, seed=1)
    tracker.process(dets)
    t = max(d.t for d in dets)
    first, gaps = [], []
    for k in range(12):
        sites = tracker.messages(t + 2.0 * k)[0]["threatened_sites"]
        first.append(sites[0]["site_id"])
        p = {item["site_id"]: item["p_reach_10min"] for item in sites}
        gaps.append(abs(p["S-900"] - p["S-901"]))
        rest = [item["p_target"] for item in sites[1:]]
        assert rest == sorted(rest, reverse=True)
        assert "S-902" not in p
    assert max(gaps) < 0.05                      # both rings are reached with the same probability
    assert set(first) == {"S-901"}               # the tier 1 twin draws twice the samples and is named every time


def test_two_drones_in_trail_keep_their_own_tracks_and_payload_calls():
    """An armed drone and a decoy 20 s (900 m) behind it on the same route."""
    e0, n0 = WORLD.origin
    def one(t0, armed, seed):
        return fly_route([e0 + 1000.0, n0 + 36000.0], [[e0 + 1000.0, n0 + 20000.0]], 46.0, 300.0, t0=t0,
                         rng=np.random.default_rng(seed), kind="shahed" if armed else "decoy",
                         cls="drone_fixed_wing", armed=armed, target_site=None)
    flights = [one(0.0, True, 0), one(20.0, False, 1)]
    sensor = SensorModel(false_alarms_per_node_day=0.0, payload_accuracy=1.0)
    dets = detect(WORLD, flights, sensor, np.random.default_rng(2))
    tracker = Tracker(WORLD.sites, seed=2)
    tracker.process(dets)
    confirmed = tracker.live("confirmed")
    assert len(confirmed) == 2
    assert {tr.payload()[0] for tr in confirmed} == {"armed_or_loaded", "unloaded_or_decoy"}


def test_a_far_target_is_listed_with_its_time_although_it_is_not_reached_in_ten_minutes():
    """45 km ahead at 46 m/s is 16 minutes away: no chance within 10 minutes, but it is the target."""
    from dtrack.sites import Site
    e0, n0 = WORLD.origin
    far = [Site("S-950", "far ahead", 1, 3000.0, e0 + 1000.0, n0 - 25000.0, score=80.0)]
    flight = _flight()
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))
    tracker = Tracker(far, seed=1)
    tracker.process(dets)
    t = max(d.t for d in dets)
    msg = tracker.messages(t)[0]
    validate_track(msg)
    first = msg["threatened_sites"][0]
    position = flight.position(t)
    direct_s = (np.hypot(position[0] - far[0].east, position[1] - far[0].north) - 3000.0) / 46.0
    assert first["site_id"] == "S-950" and first["p_target"] > 0.4 and first["p_reach_10min"] < 0.05
    assert direct_s > 700.0 and abs(first["eta_s"] - direct_s) < 0.25 * direct_s


def test_a_node_without_direction_finding_is_credited_but_does_not_steer():
    """Module C sends null angles for a node that has no microphone array."""
    from dataclasses import replace
    flight = _flight()
    tracker, dets = _run(flight)
    tr = tracker.live("confirmed")[0]
    before = tr.filt.x.copy(), tr.hits, tr.t_last
    last = dets[-1]
    from dtrack import geo
    lat, lon = geo.to_wgs(tr.filt.x[0] + 800.0, tr.filt.x[1])       # a node 800 m from the drone
    blind = replace(last, node_id="AC-99", lat=float(lat), lon=float(lon), bearing_deg=None,
                    bearing_sigma_deg=None, elevation_deg=None, payload_status="armed_or_loaded", payload_conf=0.9)
    assert not blind.has_direction
    tracker.process([blind.to_dict()])                       # as a message, the way it arrives
    assert tracker.counts["no_direction"] == 1 and tracker.counts["no_direction_credited"] == 1
    assert np.allclose(tr.filt.x, before[0]) and (tr.hits, tr.t_last) == before[1:]
    assert "AC-99" in tracker.messages(last.t)[0]["confirmations"]
    # far from every track it is only counted
    nowhere = replace(blind, lat=last.lat + 1.0, node_id="AC-98")
    tracker.process([nowhere])
    assert tracker.counts["no_direction"] == 2 and tracker.counts["no_direction_credited"] == 1
    # and alone it never starts a track
    alone = Tracker(WORLD.sites, seed=3)
    alone.process([blind] * 8)
    assert not alone.live()
