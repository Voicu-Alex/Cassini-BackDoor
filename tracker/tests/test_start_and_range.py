"""When a track starts and which detections it may take (decision 0059)."""
import numpy as np

from dtrack import geo
from dtrack.contracts import Detection
from dtrack.sim.sensing import SensorModel, detect, is_false_alarm
from dtrack.sim.targets import fly_route
from dtrack.sim.world import demo_world
from dtrack.tracker import Tracker, TrackerConfig

WORLD = demo_world()
NODE = WORLD.nodes[0]


def _det(node, t, bearing, elevation=10.0, sigma=5.0, cls="drone_fixed_wing"):
    return Detection(node_id=node.node_id, t=t, lat=node.lat, lon=node.lon, alt_m=node.alt_m, bearing_deg=bearing,
                     bearing_sigma_deg=sigma, elevation_deg=elevation, cls=cls, class_conf=0.9,
                     payload_status="armed_or_loaded", payload_conf=0.9, c_sound_mps=340.0)


def test_one_detection_does_not_start_a_track():
    tracker = Tracker([], seed=0)
    tracker.process([_det(NODE, 100.0, 40.0)])
    assert tracker.live() == [] and tracker.counts["initiated"] == 0


def test_two_detections_of_one_node_start_a_track():
    tracker = Tracker([], seed=0)
    tracker.process([_det(NODE, 100.0, 40.0)])
    tracker.process([_det(NODE, 101.0, 42.0)])
    live = tracker.live()
    assert len(live) == 1 and live[0].status == "tentative" and live[0].hits == 2


def test_two_directions_that_cannot_be_one_source_start_nothing():
    tracker = Tracker([], seed=0)
    tracker.process([_det(NODE, 100.0, 40.0)])
    tracker.process([_det(NODE, 101.0, 170.0)])
    assert tracker.live() == []


def test_two_detections_far_apart_in_time_start_nothing():
    tracker = Tracker([], seed=0)
    tracker.process([_det(NODE, 100.0, 40.0)])
    tracker.process([_det(NODE, 100.0 + tracker.cfg.init_pair_s + 1.0, 40.0)])
    assert tracker.live() == []


def test_a_node_out_of_hearing_does_not_feed_a_track():
    """A confirmed track, and a detection from a node 20 km away whose bearing points
    straight at it: the gate would take it, the hearing range does not."""
    e0, n0 = WORLD.origin
    flight = fly_route([e0 + 1000.0, n0 + 36000.0], [[e0 + 1000.0, n0 + 20000.0]], 46.0, 300.0, t0=0.0,
                       rng=np.random.default_rng(0), kind="shahed", cls="drone_fixed_wing", armed=True, target_site=None)
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))
    tracker = Tracker(WORLD.sites, seed=1)
    tracker.process(dets)
    track = tracker.live("confirmed")[0]
    t = max(d.t for d in dets) + 1.0
    x = track.filt.predicted(t)[0]
    east, north = x[0] + 20000.0, x[1]
    lat, lon = geo.to_wgs(east, north)
    bearing = (270.0 + geo.convergence_deg(lat, lon)) % 360.0           # the track is due west of this node
    far = Detection(node_id="AC-FAR", t=t, lat=float(lat), lon=float(lon), alt_m=20.0, bearing_deg=float(bearing),
                    bearing_sigma_deg=5.0, elevation_deg=1.0, cls="drone_fixed_wing", class_conf=0.9)
    hits, matched = track.hits, tracker.counts["matched"]
    tracker.process([far])
    assert track.hits == hits and tracker.counts["matched"] == matched
    assert "AC-FAR" not in track.node_hits


def test_the_module_c_sensor_sends_what_module_c_sends():
    """One frame a second, sigma between 2 and 15 degrees, nothing beyond the measured
    range, and false alarms that the simulator can tell apart."""
    e0, n0 = WORLD.origin
    flight = fly_route([e0 + 1000.0, n0 + 36000.0], [[e0 + 1000.0, n0 + 20000.0]], 46.0, 300.0, t0=0.0,
                       rng=np.random.default_rng(0), kind="shahed", cls="drone_fixed_wing", armed=True, target_site=None)
    sensor = SensorModel.module_c(false_alarms=1.0)
    dets = detect(WORLD, [flight], sensor, np.random.default_rng(3))
    real = [d for d in dets if not is_false_alarm(d)]
    false = [d for d in dets if is_false_alarm(d)]
    assert len(real) > 100 and len(false) > 0
    assert all(2.0 <= d.bearing_sigma_deg <= 15.0 for d in dets)
    nodes = {n.node_id: n for n in WORLD.nodes}
    for d in real[::25]:
        # where the drone was when the sound left it: sound from 5 km away is 15 s old
        node, left = nodes[d.node_id].pos, d.t
        for _ in range(8):
            left = d.t - np.linalg.norm(flight.position(left) - node) / sensor.c_sound
        assert np.linalg.norm(flight.position(left) - node) <= sensor.max_range_m["shahed"] + 100.0
    by_node = {}
    for d in real:
        by_node.setdefault(d.node_id, []).append(d.t)
    gaps = np.concatenate([np.diff(sorted(times)) for times in by_node.values() if len(times) > 1])
    assert np.allclose(gaps, np.round(gaps)) and gaps.min() >= 0.999          # windows of one second
    # with no false alarms asked for, there are none
    quiet = detect(WORLD, [flight], SensorModel.module_c(false_alarms=0.0), np.random.default_rng(3))
    assert not any(is_false_alarm(d) for d in quiet)


def _confirmed_track(seed=1):
    e0, n0 = WORLD.origin
    flight = fly_route([e0 + 1000.0, n0 + 36000.0], [[e0 + 1000.0, n0 + 20000.0]], 46.0, 300.0, t0=0.0,
                       rng=np.random.default_rng(0), kind="shahed", cls="drone_fixed_wing", armed=True, target_site=None)
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(seed))
    tracker = Tracker(WORLD.sites, seed=seed)
    tracker.process(dets)
    return tracker, tracker.live("confirmed")[0], max(d.t for d in dets)


def _from_the_east(track, t, away_m=2000.0):
    """A detection, at time t, from a new node `away_m` east of where the track is."""
    x = track.filt.predicted(t)[0]
    lat, lon = geo.to_wgs(x[0] + away_m, x[1])
    return Detection(node_id="AC-NEW", t=t, lat=float(lat), lon=float(lon), alt_m=20.0,
                     bearing_deg=float((270.0 + geo.convergence_deg(lat, lon)) % 360.0), bearing_sigma_deg=5.0,
                     elevation_deg=float(np.degrees(np.arctan2(x[2] - 20.0, away_m))), cls="drone_fixed_wing", class_conf=0.9)


def test_a_node_joins_a_track_with_two_detections_in_a_row():
    """One detection from a node that was not hearing the track changes nothing: most
    false alarms are one frame long. When the node sends a second one, both are used."""
    tracker, track, t_end = _confirmed_track()
    hits = track.hits
    tracker.process([_from_the_east(track, t_end + 1.0)])
    assert track.hits == hits and "AC-NEW" not in track.node_hits and len(tracker.live()) == 1
    tracker.process([_from_the_east(track, t_end + 2.0)])
    assert track.hits == hits + 2 and track.node_hits["AC-NEW"] == 2 and len(tracker.live()) == 1
    # from now on the node is heard at once
    tracker.process([_from_the_east(track, t_end + 3.0)])
    assert track.hits == hits + 3


def test_a_second_detection_that_comes_too_late_does_not_join():
    tracker, track, t_end = _confirmed_track()
    hits = track.hits
    tracker.process([_from_the_east(track, t_end + 1.0)])
    tracker.process([_from_the_east(track, t_end + 2.0 + tracker.cfg.init_pair_s)])
    assert track.hits == hits and "AC-NEW" not in track.node_hits


def test_a_track_is_published_once_it_has_been_heard_long_enough_or_often_enough():
    e0, n0 = WORLD.origin
    flight = fly_route([e0 + 1000.0, n0 + 36000.0], [[e0 + 1000.0, n0 + 20000.0]], 46.0, 300.0, t0=0.0,
                       rng=np.random.default_rng(0), kind="shahed", cls="drone_fixed_wing", armed=True, target_site=None)
    dets = detect(WORLD, [flight], SensorModel(false_alarms_per_node_day=0.0), np.random.default_rng(1))

    def run(**changes):
        tracker = Tracker(WORLD.sites, TrackerConfig(**changes), seed=1)
        tracker.process(dets)
        return tracker

    by_time = run(confirm_hits_fast=10 ** 9)
    track = by_time.live("confirmed")[0]
    assert track.t_confirmed - track.t_start >= by_time.cfg.confirm_span_s
    by_count = run(confirm_span_s=1e9)
    assert by_count.counts["confirmed"] >= 1
    assert run(confirm_span_s=1e9, confirm_hits_fast=10 ** 9).counts["confirmed"] == 0
    at_once = run(confirm_span_s=0.0).live("confirmed")[0]
    assert at_once.t_confirmed <= track.t_confirmed


def test_false_alarms_alone_make_no_track_and_fill_no_memory():
    """An hour of Module C's false alarms at its measured rate, at 73 nodes, with no
    drone: about 2,000 false drone frames. Hundreds of tracks start and are forgotten.
    Without the two rules above this hour ends with a published track."""
    sensor = SensorModel.module_c(false_alarms=1.0)
    dets = detect(WORLD, [], sensor, np.random.default_rng(900011), t_start=0.0, t_end=3600.0)
    assert len(dets) > 1500 and all(is_false_alarm(d) for d in dets)
    tracker = Tracker(WORLD.sites, seed=2)
    tracker.process(dets)
    assert tracker.counts["initiated"] > 100
    assert tracker.counts["confirmed"] == 0 and tracker.ended == []
    assert len(tracker.tracks) < 10
    loose = Tracker(WORLD.sites, TrackerConfig(join_pair_after_s=1e9, confirm_span_s=0.0), seed=2)
    loose.process(dets)
    assert loose.counts["confirmed"] >= 1


def test_a_track_that_ends_is_kept_on_record():
    tracker, track, t_end = _confirmed_track()
    assert tracker.messages(t_end + tracker.cfg.drop_confirmed_s + 1.0) == []
    assert tracker.live() == [] and tracker.ended == [track] and track.reason == "silent too long"
