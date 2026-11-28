"""Module D: detections in, tracks out.

    tracker = Tracker(sites)
    tracker.process(detections)        # any number of `detection` messages, any order
    messages = tracker.messages(t)     # one `track` message per confirmed track

What happens to a detection:

1. It is kept only if the acoustic ML called it a drone.
2. It is matched to an existing track (global nearest neighbour: one Hungarian
   assignment per node and scan, on the likelihood of the innovation).
3. If it matches no track, it may start a tentative one. The particle filter starts
   from two directions that one node reports within a few seconds. The Kalman filter
   (kept as the baseline) needs two bearings from different nodes that cross.
4. A tentative track is confirmed once it has enough detections from at least two
   nodes and a speed that a drone can fly (noise gate 5, plan section 10.4).

A track that has not been heard for a few minutes is too uncertain to be matched to a
single bearing. It keeps coasting, and when the drone is heard again a new track forms
and takes over the old track's identity.

Two tracks in the same place are one drone tracked twice, and are merged, unless one
node has heard both in the same frame: one node, one frame, two directions means two
sources, and such tracks are never merged.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

from . import geo
from .contracts import DRONE_CLASSES, PREDICTION_HORIZONS_S, Detection, track_message, velocity_feedback
from .ekf import EKF
from .measure import Measurement
from .pf import Manoeuvre, ParticleFilter
from .predict import Forecast, ForecastConfig, forecast
from .sites import Site


@dataclass
class TrackerConfig:
    filter: str = "pf"                     # "pf" (particle filter) or "ekf" (Kalman baseline)

    # motion of the particles, by class: straight stretches and turns
    manoeuvre: dict = field(default_factory=lambda: {
        "drone_fixed_wing": Manoeuvre(),
        "drone_multirotor": Manoeuvre(q_h=2.0, straight_s=200.0, agile_straight_s=20.0, turn_s=10.0,
                                      turn_rate_max=0.5)})
    # motion of the Kalman baseline: power spectral density of the acceleration, m^2/s^3
    accel_psd: dict = field(default_factory=lambda: {"drone_fixed_wing": 1.0, "drone_multirotor": 4.0})
    accel_psd_vertical: float = 0.3
    use_delay: bool = True                 # model the travel time of sound
    c_sound: float = 340.0                 # used when a detection carries no c_sound_mps

    # measurement noise
    sigma_floor_deg: float = 1.0           # never trust a bearing more than this
    elevation_sigma_factor: float = 1.0    # elevation sigma = factor x bearing sigma
    conf_floor: float = 0.25
    gnss_factor: dict = field(default_factory=lambda: {
        "ok": 1.0, "degraded": 1.5, "suspected_jamming": 2.0, "suspected_spoofing": 3.0})
    min_class_conf: float = 0.30
    payload_memory_s: float = 90.0         # payload assessments fade with this time constant

    # association
    scan_window_s: float = 0.25
    gate: float = 13.82                    # chi-square, 2 degrees of freedom, 99.9 %
    max_lag_s: float = 10.0                # a detection older than the track by more is ignored
    stale_after_s: float = 30.0            # a track silent for longer than this, and
    stale_sigma_m: float = 1000.0          # more uncertain than this, is not matched to single bearings

    # starting a particle filter: two detections of one node, this close in time, that can be one source
    init_pair_s: float = 5.0
    # a node that has not fed a track for longer than this joins it only with two such detections:
    # most false alarms are one frame long (inf: with any detection in the gate of the track)
    join_pair_after_s: float = 5.0
    init_pair_rate: tuple = (0.35, 0.20)   # rad/s: how fast the azimuth and the elevation of a drone can change
    n_particles: int = 4000
    speed_prior: dict = field(default_factory=lambda: {       # mean, sigma in m/s, by class
        "drone_fixed_wing": (45.0, 10.0), "drone_multirotor": (17.0, 6.0)})
    speed_prior_range: tuple = (5.0, 80.0)
    init_range_m: tuple = (100.0, 3500.0)  # horizontal distance at which a node can first hear a drone
    init_max_height_m: float = 3000.0
    init_vspeed_sigma: float = 3.0

    # starting a Kalman filter from two crossing bearings
    init_window_s: float = 3.0
    init_min_cross_deg: float = 15.0
    init_max_range_m: float = 6000.0
    init_max_sigma_m: float = 2500.0
    init_speed_sigma: float = 40.0         # m/s, per horizontal axis
    init_lag_speed: float = 30.0           # m/s, for the motion during the travel time of sound

    # confirmation and noise gate 5
    confirm_hits: int = 6
    # a drone is heard for minutes, a false alarm for a few seconds: a track is published once
    # it has been heard over this many seconds, or this many times
    confirm_span_s: float = 25.0
    confirm_hits_fast: int = 12
    confirm_nodes: int = 2                 # nodes that must have heard the drone ...
    confirm_node_hits: int = 3             # ... this many times each
    speed_gate: tuple = (10.0, 65.0)       # m/s, plan section 10.4
    speed_gate_accept: float = 0.90        # confirm when P(speed inside the gate) is at least this
    speed_gate_reject: float = 0.10        # a strike when it is at most this
    speed_gate_strikes: int = 5
    trail_sigma_m: float = 500.0           # the estimate joins the trail only when it is this sure
    min_p_target: float = 0.05             # a site this likely to be the target is listed even if it is far
    top_site_keep: float = 0.7             # the first site stays first while it has this share of the leader's samples
    presence_max_silence_s: float = 30.0   # a node without direction finding is credited to a track heard this recently
    # no node hears a drone further away than this (Module C, measured: data/module_c_sensor.json)
    hear_range_m: dict = field(default_factory=lambda: {"drone_fixed_wing": 6000.0, "drone_multirotor": 1000.0})
    takeover_radius_m: float = 1000.0      # "same place" when comparing a new track with an old one
    takeover_drift_mps: float = 10.0       # ... widened by this much per second of silence
    takeover_arrival_grace_s: float = 30.0   # a forecast sample that reached its target longer ago explains no new track
    distinct_frames: int = 2               # one node heard both tracks in the same frame this often: two drones
    recent_window_s: float = 20.0          # "recent" updates of a track are those within this time
    recheck_s: float = 10.0                # how often a track is compared with the others (same drone twice?)
    area_km2: float = 2500.0               # size of the watched area, for "is this a new drone?"

    # track life
    drop_tentative_s: float = 12.0
    keep_ended: int = 200                  # confirmed tracks kept on record after they end
    drop_confirmed_s: float = 900.0

    forecast: ForecastConfig = field(default_factory=ForecastConfig)


@dataclass
class Track:
    num: int
    filt: object                           # ParticleFilter or EKF
    t_start: float
    t_last: float
    status: str = "tentative"              # tentative | confirmed | dropped
    reason: str = ""
    hits: int = 0
    t_confirmed: float | None = None
    strikes: int = 0
    node_hits: dict = field(default_factory=dict)
    node_conf: dict = field(default_factory=dict)       # sum of class_conf x GNSS factor
    node_last: dict = field(default_factory=dict)       # node_id -> time of its last detection in this track
    class_weight: dict = field(default_factory=dict)
    p_armed_sum: float = 0.0               # payload evidence; old detections fade (TrackerConfig.payload_memory_s)
    p_armed_n: float = 0.0
    t_payload: float = -1e18               # time of the last payload assessment
    trail: list = field(default_factory=list)           # (t, east, north, sigma) of the estimate, once a second
    top_site: str | None = None                         # the site reported first in the last message
    uid: int = 0                                        # never changes, unlike num
    recent: list = field(default_factory=list)          # times of the last updates
    together: dict = field(default_factory=dict)        # uid of another track -> frames in which one node heard both
    distinct: set = field(default_factory=set)          # uids of tracks known to be other drones
    t_checked: float = -1e18                            # when it was last compared with the other tracks

    @property
    def track_id(self) -> str:
        return f"TRK-{self.num:04d}"

    @property
    def cls(self) -> str:
        return max(self.class_weight, key=self.class_weight.get) if self.class_weight else DRONE_CLASSES[0]

    @property
    def confirmations(self) -> list[str]:
        return sorted(self.node_hits)

    def p_real(self) -> float:
        """1 - prod(1 - c_i) over the nodes that heard the track (plan section 13.1)."""
        miss = 1.0
        for node_id, hits in self.node_hits.items():
            miss *= 1.0 - min(self.node_conf[node_id] / hits, 0.99)
        return float(min(1.0 - miss, 0.99))

    def payload(self) -> tuple[str, float]:
        if self.p_armed_n < 1e-6:
            return "unknown", 0.0
        p = self.p_armed_sum / self.p_armed_n
        return ("armed_or_loaded", p) if p >= 0.5 else ("unloaded_or_decoy", 1.0 - p)

    def absorb(self, other: "Track", memory_s: float = 0.0) -> None:
        """Take over the history of an older track of the same drone."""
        self.num = min(self.num, other.num)
        self.t_start = min(self.t_start, other.t_start)
        self.hits += other.hits
        if other.t_confirmed is not None:
            self.t_confirmed = other.t_confirmed if self.t_confirmed is None else min(self.t_confirmed, other.t_confirmed)
        for key, value in other.node_hits.items():
            self.node_hits[key] = self.node_hits.get(key, 0) + value
        for key, value in other.node_conf.items():
            self.node_conf[key] = self.node_conf.get(key, 0.0) + value
        for key, value in other.node_last.items():
            self.node_last[key] = max(self.node_last.get(key, value), value)
        for key, value in other.class_weight.items():
            self.class_weight[key] = self.class_weight.get(key, 0.0) + value
        # payload evidence: `other` is the older track, so its evidence has faded by now
        fade = float(np.exp(-max(self.t_payload - other.t_payload, 0.0) / memory_s)) if memory_s > 0 else 1.0
        self.p_armed_sum += fade * other.p_armed_sum
        self.p_armed_n += fade * other.p_armed_n
        self.t_payload = max(self.t_payload, other.t_payload)
        self.top_site = self.top_site or other.top_site
        self.distinct |= other.distinct
        for key, value in other.together.items():
            self.together[key] = max(self.together.get(key, 0), value)
        self.recent = sorted(self.recent + other.recent)

    def recent_hits(self, t: float, window_s: float) -> int:
        """Updates in the last `window_s` seconds before t."""
        return sum(1 for when in self.recent if when >= t - window_s)


def threat_order(p_reach, p_target, sites, previous: str | None = None, min_p: float = 0.01,
                 min_target: float = 0.05, keep: float = 0.7) -> list[int]:
    """Indices of the sites to report as threatened, in the order they are reported.

    A site is listed if the drone may enter its ring within 10 minutes (p_reach), or if
    a fair share of the forecast samples are flying to it (p_target) even though it is
    further away than that. The list is sorted by p_target: the first site is the one
    the tracker would name as the target. Two neighbours often have almost the same
    share, so the site named first last time stays first until another is clearly
    ahead; the name on the alert should not flicker."""
    listed = [j for j in range(len(sites)) if p_reach[j] >= min_p or p_target[j] >= min_target]
    listed.sort(key=lambda j: (-p_target[j], -p_reach[j], sites[j].tier, -sites[j].score))
    if not listed:
        return listed
    held = next((j for j in listed if sites[j].site_id == previous), None)
    if held is not None and p_target[held] > 0.0 and p_target[held] >= keep * p_target[listed[0]]:
        listed.remove(held)
        listed.insert(0, held)
    return listed


# weight of a node's confidence in p_real when its GNSS is not healthy (open point 11)
GNSS_CONF_FACTOR = {"ok": 1.0, "degraded": 0.8, "suspected_jamming": 0.6, "suspected_spoofing": 0.3}


class Tracker:
    def __init__(self, sites: list[Site] | None = None, config: TrackerConfig | None = None,
                 seed: int = 0):
        self.sites = list(sites or [])
        self.cfg = config or TrackerConfig()
        self.tracks: list[Track] = []               # the live tracks
        self.ended: list[Track] = []                # confirmed tracks that are over, newest last
        self.rng = np.random.default_rng(seed)
        self._next = 1
        self._pending: list[Measurement] = []       # Kalman only: unmatched, waiting for a second node
        self._heard: dict = {}                      # node_id -> [measurement, track that took it] of its last seconds
        self._nodes: dict = {}
        self.counts = {"detections": 0, "ignored_class": 0, "matched": 0, "unmatched": 0,
                       "initiated": 0, "confirmed": 0, "merged": 0, "dropped_speed_gate": 0,
                       "dropped_tentative": 0, "no_particle_fits": 0, "no_direction": 0,
                       "no_direction_credited": 0}

    # --- input -------------------------------------------------------------------
    def process(self, detections) -> None:
        """Take in `detection` messages (dicts or Detection objects)."""
        dets = [d if isinstance(d, Detection) else Detection.from_dict(d) for d in detections]
        self.counts["detections"] += len(dets)
        kept = []
        for d in dets:
            if d.cls in DRONE_CLASSES and d.class_conf >= self.cfg.min_class_conf:
                kept.append(d)
            else:
                self.counts["ignored_class"] += 1
        kept.sort(key=lambda d: d.t)
        i = 0
        while i < len(kept):
            j = i
            while j < len(kept) and kept[j].t - kept[i].t <= self.cfg.scan_window_s:
                j += 1
            self._scan(kept[i:j])
            i = j

    def live(self, status: str | None = None) -> list[Track]:
        return [tr for tr in self.tracks if tr.status != "dropped" and (status is None or tr.status == status)]

    # --- one scan ----------------------------------------------------------------
    def _scan(self, dets: list[Detection]) -> None:
        by_node: dict = {}
        for d in dets:
            by_node.setdefault(d.node_id, []).append(d)
        self._expire(dets[0].t)
        for node_dets in by_node.values():
            for d in node_dets:
                if not d.has_direction:
                    self._presence(d)
            meas = [self.measurement(d) for d in node_dets if d.has_direction]
            if not meas:
                continue
            pairs, free = self._assign(meas)
            touched, taker = [], {}
            for tr, m, earlier in pairs:
                if earlier is not None and earlier[1] is None:  # it was waiting for this one
                    earlier[1] = tr
                    self._update(tr, earlier[0])
                self._update(tr, m)
                touched.append(tr)
                taker[id(m)] = tr
            for m in free:
                self.counts["unmatched"] += 1
                started = self._initiate(m)
                if started is not None:
                    touched.append(started)
                    taker[id(m)] = started
            for m in meas:
                self._remember(m, taker.get(id(m)))
            self._heard_together(touched)
        self._maintain(dets[-1].t)

    def _heard_together(self, tracks: list) -> None:
        """One node reported these tracks in the same frame, from different directions.
        A node gives one direction per source, so they are different drones."""
        need = self.cfg.distinct_frames
        for i, a in enumerate(tracks):
            for b in tracks[i + 1:]:
                if a is b:
                    continue
                a.together[b.uid] = a.together.get(b.uid, 0) + 1
                b.together[a.uid] = b.together.get(a.uid, 0) + 1
                if a.together[b.uid] >= need:
                    a.distinct.add(b.uid)
                    b.distinct.add(a.uid)

    def _node(self, d: Detection):
        """(position in the plane, grid convergence) of the node that sent d."""
        key = (d.node_id, round(d.lat, 6), round(d.lon, 6), round(d.alt_m, 1))
        if key not in self._nodes:
            east, north = geo.to_plane(d.lat, d.lon)
            self._nodes[key] = (np.array([east, north, d.alt_m]),
                                float(np.radians(geo.convergence_deg(d.lat, d.lon))))
        return self._nodes[key]

    def _presence(self, d: Detection) -> None:
        """A detection from a node without direction finding (Module C sends null
        angles): it says that a drone is within hearing of the node, not where. It
        cannot start or steer a track. It is credited to the nearest confirmed track
        within hearing range, as one more node that hears it: its class, payload and
        confidence count, and it appears in `confirmations`."""
        cfg = self.cfg
        self.counts["no_direction"] += 1
        node, _ = self._node(d)
        best = None
        for tr in self.live("confirmed"):
            if d.t - tr.t_last > cfg.presence_max_silence_s:
                continue
            x, _, _ = tr.filt.predicted(d.t)
            dist = float(np.hypot(x[0] - node[0], x[1] - node[1]))
            if dist <= self._reach(tr.cls, d.cls) and (best is None or dist < best[0]):
                best = (dist, tr)
        if best is not None:
            self._credit(best[1], d)
            self.counts["no_direction_credited"] += 1

    def measurement(self, d: Detection) -> Measurement:
        """A detection in the units of the filter: radians, metres in the plane."""
        node, gamma = self._node(d)
        cfg = self.cfg
        sigma = np.radians(max(d.bearing_sigma_deg, cfg.sigma_floor_deg)
                           * cfg.gnss_factor.get(d.health, 1.0)
                           / np.sqrt(max(d.class_conf, cfg.conf_floor)))
        # near the zenith the azimuth of a direction is poorly defined
        elev = np.radians(np.clip(d.elevation_deg, 0.0, 80.0))
        R = np.diag([(sigma / np.cos(elev)) ** 2, (sigma * cfg.elevation_sigma_factor) ** 2])
        z = np.radians([d.bearing_deg, d.elevation_deg])
        return Measurement(t=d.t, z=z, R=R, node=node, gamma=gamma,
                           c=d.c_sound_mps or cfg.c_sound, det=d)

    def _reach(self, *classes: str) -> float:
        """How far a node can hear a drone that is one of these classes."""
        known = [self.cfg.hear_range_m[c] for c in classes if c in self.cfg.hear_range_m]
        return max(known) if known else max(self.cfg.hear_range_m.values())

    def _assign(self, meas: list[Measurement]):
        """Match one node's measurements to tracks. Returns (matches, unmatched). A
        match is (track, measurement, earlier): `earlier` is the entry of `_heard` that
        lets the node join the track (see `join_pair_after_s`), or None."""
        cfg = self.cfg
        tracks = self.live()
        if not tracks or not meas:
            return [], list(meas)
        big = 1e9
        cost = np.full((len(tracks), len(meas)), big)
        earlier: dict = {}
        node = meas[0].node
        for i, tr in enumerate(tracks):
            # a track that is out of this node's hearing cannot be what the node hears. With
            # bearings good to 15 degrees the gate alone lets a track anywhere in a wide
            # sector take the detection.
            x = tr.filt.x
            away = float(np.hypot(x[0] - node[0], x[1] - node[1])) - 2.0 * tr.filt.pos_sigma
            for j, m in enumerate(meas):
                if m.t < tr.filt.t - cfg.max_lag_s:
                    continue
                if away - cfg.speed_gate[1] * max(m.t - tr.filt.t, 0.0) > self._reach(tr.cls, m.det.cls):
                    continue
                if m.t - tr.t_last > cfg.stale_after_s:
                    _, P, _ = tr.filt.predicted(m.t)
                    if np.sqrt(max(np.linalg.eigvalsh(P[:2, :2])[-1], 0.0)) > cfg.stale_sigma_m:
                        continue
                d2, logdet = tr.filt.score(m)
                if d2 > cfg.gate:
                    continue
                if self._joins(tr, m):
                    # one detection alone is most often a false alarm: both it and one the
                    # node sent just before must fit the track
                    entry = self._partner(m, lambda w: tr.filt.score(w)[0] <= cfg.gate)
                    if entry is None:
                        continue
                    earlier[i, j] = entry
                cost[i, j] = d2 + logdet
        rows, cols = linear_sum_assignment(cost)
        pairs, taken = [], set()
        for i, j in zip(rows, cols):
            if cost[i, j] < big:
                pairs.append((tracks[i], meas[j], earlier.get((i, j))))
                taken.add(j)
        return pairs, [m for j, m in enumerate(meas) if j not in taken]

    def _update(self, tr: Track, m: Measurement) -> None:
        if isinstance(tr.filt, ParticleFilter):
            tr.filt.man = self.cfg.manoeuvre.get(tr.cls, tr.filt.man)
        else:
            tr.filt.q_h = self.cfg.accel_psd.get(tr.cls, 1.0)
        if tr.filt.update(m) == 0.0:
            self.counts["no_particle_fits"] += 1
            return
        self._count(tr, m)
        self.counts["matched"] += 1
        if not tr.trail or tr.filt.t - tr.trail[-1][0] >= 1.0:
            sigma = tr.filt.pos_sigma
            if sigma <= self.cfg.trail_sigma_m:
                x = tr.filt.x
                tr.trail.append((tr.filt.t, float(x[0]), float(x[1]), sigma))
                keep = tr.filt.t - 2.0 * self.cfg.forecast.course_window_s
                while tr.trail[0][0] < keep:
                    tr.trail.pop(0)

    def _count(self, tr: Track, m: Measurement) -> None:
        d: Detection = m.det
        tr.hits += 1
        tr.t_last = max(tr.t_last, m.t)
        tr.node_last[d.node_id] = max(tr.node_last.get(d.node_id, m.t), m.t)
        tr.recent.append(m.t)
        while tr.recent[0] < m.t - self.cfg.recent_window_s:
            tr.recent.pop(0)
        self._credit(tr, d)

    def _credit(self, tr: Track, d: Detection) -> None:
        """Node, class and payload votes of one detection."""
        tr.node_hits[d.node_id] = tr.node_hits.get(d.node_id, 0) + 1
        tr.node_conf[d.node_id] = (tr.node_conf.get(d.node_id, 0.0)
                                   + d.class_conf * GNSS_CONF_FACTOR.get(d.health, 1.0))
        tr.class_weight[d.cls] = tr.class_weight.get(d.cls, 0.0) + d.class_conf
        if d.payload_status in ("armed_or_loaded", "unloaded_or_decoy"):
            # the newest assessments count most: after a gap, or after two drones that fly
            # together have been confused, the track says what is being heard now
            if tr.p_armed_n > 0.0:
                fade = float(np.exp(-max(d.t - tr.t_payload, 0.0) / self.cfg.payload_memory_s))
                tr.p_armed_sum *= fade
                tr.p_armed_n *= fade
            tr.p_armed_sum += d.payload_conf if d.payload_status == "armed_or_loaded" else 1.0 - d.payload_conf
            tr.p_armed_n += 1.0
            tr.t_payload = max(tr.t_payload, d.t)

    # --- starting a track ------------------------------------------------------
    def _joins(self, tr: Track, m: Measurement) -> bool:
        """Is the node of m new to this track, or back after a silence?"""
        return m.t - tr.node_last.get(m.det.node_id, -np.inf) > self.cfg.join_pair_after_s

    def _partner(self, m: Measurement, fits=None, unused: bool = False):
        """The entry [measurement, track that took it] of the detection the same node
        sent a few seconds before m that can be the same source: the nearest in
        direction, or None. fits: a further test on that detection. unused: only a
        detection that no track took."""
        cfg = self.cfg
        best = None
        for entry in self._heard.get(m.det.node_id, ()):
            first, by = entry
            dt = m.t - first.t
            if not 0.0 < dt <= cfg.init_pair_s or (unused and by is not None):
                continue
            apart = 0.0
            for k in (0, 1):
                gap = abs(float(np.arctan2(np.sin(m.z[k] - first.z[k]), np.cos(m.z[k] - first.z[k]))))
                sigma = float(np.sqrt(first.R[k, k] + m.R[k, k]))
                if gap > 3.0 * sigma + cfg.init_pair_rate[k] * dt:
                    break
                apart += (gap / sigma) ** 2
            else:
                if (best is None or apart < best[0]) and (fits is None or fits(first)):
                    best = (apart, entry)
        return None if best is None else best[1]

    def _remember(self, m: Measurement, by) -> None:
        """Keep a detection, and the track that took it, for the next ones of its node."""
        kept = [e for e in self._heard.get(m.det.node_id, ()) if m.t - e[0].t <= self.cfg.init_pair_s]
        self._heard[m.det.node_id] = kept[-15:] + [[m, by]]

    def _initiate(self, m: Measurement):
        """Start a track from a measurement no track explains. Returns the new track,
        or None if the measurement only waits for a second one (Kalman filter)."""
        cfg = self.cfg
        q_h = cfg.accel_psd.get(m.det.cls, 1.0)
        if cfg.filter == "pf":
            # One direction is enough to place the particles, but a single frame is most
            # often a false alarm (Module C: 49 of 61 false events are one frame long). A
            # track starts when the same node reports a second direction soon after that
            # can be the same source.
            entry = self._partner(m, unused=True)
            if entry is None:
                return None
            first = entry[0]
            mean, sigma = cfg.speed_prior.get(first.det.cls, (45.0, 10.0))
            filt = ParticleFilter.from_direction(
                first, self.rng, cfg.n_particles, speed_mean=mean, speed_sigma=sigma,
                speed_range=cfg.speed_prior_range, range_m=cfg.init_range_m,
                max_height_m=cfg.init_max_height_m, vspeed_sigma=cfg.init_vspeed_sigma,
                man=cfg.manoeuvre.get(first.det.cls), use_delay=cfg.use_delay)
            tr = Track(num=self._next, filt=filt, t_start=first.t, t_last=first.t, uid=self._next)
            self._next += 1
            self.tracks.append(tr)
            self.counts["initiated"] += 1
            entry[1] = tr
            self._count(tr, first)
            self._update(tr, m)
            return tr
        self._pending = [p for p in self._pending if m.t - p.t <= cfg.init_window_s]
        best = None
        for other in self._pending:
            if other.det.node_id == m.det.node_id or abs(m.t - other.t) > cfg.init_window_s:
                continue
            start = self._triangulate(m, other)
            if start is not None and (best is None or start[2] < best[0][2]):
                best = (start, other)
        if best is None:
            self._pending.append(m)
            return None
        (x0, P0, _), other = best
        self._pending = [p for p in self._pending if p is not other]
        filt = EKF(x0, P0, max(m.t, other.t), q_h=q_h, q_v=cfg.accel_psd_vertical, use_delay=cfg.use_delay)
        tr = Track(num=self._next, filt=filt, t_start=min(m.t, other.t), t_last=max(m.t, other.t), uid=self._next)
        self._next += 1
        self.tracks.append(tr)
        self.counts["initiated"] += 1
        # the two bearings fixed the position; run them through the filter as well so
        # that the counts and the class votes include them
        for first in sorted((m, other), key=lambda q: q.t):
            self._update(tr, first)
        return tr

    def _triangulate(self, a: Measurement, b: Measurement):
        """Cross two bearings. Returns (x0, P0, size) or None if they do not give a fix."""
        cfg = self.cfg
        ba, bb = a.z[0] - a.gamma, b.z[0] - b.gamma            # grid bearings
        ua = np.array([np.sin(ba), np.cos(ba)])
        ub = np.array([np.sin(bb), np.cos(bb)])
        cross = ua[0] * ub[1] - ua[1] * ub[0]
        if abs(cross) < np.sin(np.radians(cfg.init_min_cross_deg)):
            return None
        base = b.node[:2] - a.node[:2]
        ra = (base[0] * ub[1] - base[1] * ub[0]) / cross
        rb = (base[0] * ua[1] - base[1] * ua[0]) / cross
        if not (50.0 < ra < cfg.init_max_range_m and 50.0 < rb < cfg.init_max_range_m):
            return None
        pos = a.node[:2] + ra * ua
        info = np.zeros((2, 2))
        heights, height_var = [], []
        for m, r, u in ((a, ra, ua), (b, rb, ub)):
            normal = np.array([u[1], -u[0]])
            info += np.outer(normal, normal) / (r * r * m.R[0, 0])
            heights.append(m.node[2] + r * np.tan(m.z[1]))
            height_var.append((r / np.cos(m.z[1]) ** 2) ** 2 * m.R[1, 1])
        lag = cfg.init_lag_speed * (0.5 * (ra + rb) / a.c + abs(a.t - b.t))
        P_pos = np.linalg.inv(info) + lag * lag * np.eye(2)
        size = float(np.sqrt(np.linalg.eigvalsh(P_pos)[-1]))
        if size > cfg.init_max_sigma_m:
            return None
        height = float(np.clip(np.mean(heights), 0.0, 8000.0))
        x0 = np.array([pos[0], pos[1], height, 0.0, 0.0, 0.0])
        P0 = np.zeros((6, 6))
        P0[:2, :2] = P_pos
        P0[2, 2] = float(np.mean(height_var)) + (0.5 * (heights[0] - heights[1])) ** 2 + 25.0 ** 2
        P0[3, 3] = P0[4, 4] = cfg.init_speed_sigma ** 2
        P0[5, 5] = cfg.init_vspeed_sigma ** 2
        return x0, P0, size

    # --- confirming, merging, dropping -------------------------------------------
    def _expire(self, t: float) -> None:
        """Drop the tracks that have been silent too long at time t. Called before the
        detections of a scan are matched, so that how long a track lives does not
        depend on whether anything else happened to be heard in the meantime."""
        cfg = self.cfg
        for tr in self.live():
            idle = t - tr.t_last
            if tr.status == "tentative" and idle > cfg.drop_tentative_s:
                self._drop(tr, "not heard again")
                self.counts["dropped_tentative"] += 1
            elif tr.status == "confirmed" and idle > cfg.drop_confirmed_s:
                self._drop(tr, "silent too long")

    def _maintain(self, t: float) -> None:
        cfg = self.cfg
        lo, hi = cfg.speed_gate
        self._expire(t)
        for tr in self.live():
            idle = t - tr.t_last
            if idle > cfg.scan_window_s:        # not updated in this scan
                continue
            # the speed is measured only once two nodes have each heard the drone a few times
            if sum(hits >= cfg.confirm_node_hits for hits in tr.node_hits.values()) < cfg.confirm_nodes:
                continue
            p_flyable = tr.filt.p_speed_in(lo, hi)
            if p_flyable <= cfg.speed_gate_reject:
                tr.strikes += 1
                if tr.strikes >= cfg.speed_gate_strikes:
                    self._drop(tr, f"speed gate: {tr.filt.speed:.0f} m/s")
                    self.counts["dropped_speed_gate"] += 1
                continue
            tr.strikes = 0
            if (tr.status == "tentative" and tr.hits >= cfg.confirm_hits and p_flyable >= cfg.speed_gate_accept
                    and (tr.t_last - tr.t_start >= cfg.confirm_span_s or tr.hits >= cfg.confirm_hits_fast)):
                tr.status = "confirmed"
                tr.t_confirmed = t
                self.counts["confirmed"] += 1
                self._take_over(tr, t)
        self._reconcile(t)

    def _same_drone(self, old: Track, new: Track, t: float) -> float:
        """How well the track `old` explains the track `new`: the share of old's
        possible positions now that are where `new` is, or 0.0 if that share is no more
        than chance, or if a node has heard the two as separate sources.

        Two explanations are compared. Either both tracks follow one drone: then `new`
        sits where some of the old track's forecast samples are. Or `new` is a drone we
        have not seen before: that is equally likely anywhere in the watched area.

        Samples that reached their target some time ago do not count. Such a sample
        stays at the site, and a drone that has hit its target is not heard again:
        without this, the second drone of a wave that follows the first one's route
        would be taken for the first one as soon as it came near a site on that route."""
        cfg = self.cfg
        if new.uid in old.distinct or old.uid in new.distinct:
            return 0.0
        lead = max(t - old.filt.t, 0.0)
        # the forecast has no drone running late (a loiter, a detour): allow for it
        radius = max(cfg.takeover_radius_m, 2.0 * new.filt.pos_sigma, cfg.takeover_drift_mps * lead)
        gap = float(np.hypot(*(new.filt.x[:2] - old.filt.x[:2])))
        if gap > radius + cfg.speed_gate[1] * lead + 3.0 * old.filt.pos_sigma:
            return 0.0                                           # too far to have flown
        chance = np.pi * radius ** 2 / (cfg.area_km2 * 1e6)      # share expected for a new drone
        fc = forecast(old.filt.sample(cfg.forecast.n_samples, self.rng), self.sites, [lead],
                      cfg.forecast, self.rng, made_good=self.made_good(old))
        near = np.linalg.norm(fc.samples[0] - new.filt.x[:2], axis=1) <= radius
        share = float(np.mean(near & fc.flying(0, cfg.takeover_arrival_grace_s)))
        return share if share > chance else 0.0

    def _find_twin(self, tr: Track, t: float):
        """A confirmed track that follows the same drone as `tr`, or None. Returns
        (keep, gone): the one that is being updated more often keeps its filter."""
        window = self.cfg.recent_window_s
        mine = tr.recent_hits(t, window)
        best = None
        for other in self.live("confirmed"):
            if other is tr:
                continue
            theirs = other.recent_hits(t, window)
            # ask the question from the side of the track heard less: where would it be now?
            old, new = (tr, other) if (mine, -tr.uid) < (theirs, -other.uid) else (other, tr)
            share = self._same_drone(old, new, t)
            if share > 0.0 and (best is None or share > best[0]):
                best = (share, new, old)
        return None if best is None else (best[1], best[2])

    def _take_over(self, new: Track, t: float) -> None:
        """`new` was just confirmed. If another confirmed track follows the same drone,
        the two become one, under the older id."""
        twin = self._find_twin(new, t)
        if twin is not None:
            self._merge(*twin)

    def _merge(self, keep: Track, gone: Track) -> None:
        keep.absorb(gone, self.cfg.payload_memory_s)
        self._drop(gone, f"same drone as {keep.track_id}")
        self.counts["merged"] += 1

    def _reconcile(self, t: float) -> None:
        """Now and then compare each confirmed track with the others: a track that was
        lost and picked up again under a new id, or a drone that is tracked twice, is
        made one track."""
        cfg = self.cfg
        if len(self.live("confirmed")) < 2:
            return
        for tr in self.live("confirmed"):
            if tr.status != "confirmed" or t - tr.t_checked < cfg.recheck_s:
                continue
            tr.t_checked = t
            twin = self._find_twin(tr, t)
            if twin is not None:
                self._merge(*twin)

    def _drop(self, tr: Track, reason: str) -> None:
        """End a track. One that was never published is forgotten; one that was stays on
        record in `ended`. A service that runs for weeks starts thousands of tracks
        from false alarms, each with its particles."""
        if tr.status == "dropped":
            return
        tr.status = "dropped"
        tr.reason = reason
        self.tracks = [other for other in self.tracks if other is not tr]
        if tr.t_confirmed is not None:
            self.ended.append(tr)
            del self.ended[:-self.cfg.keep_ended]

    # --- output ------------------------------------------------------------------
    def made_good(self, tr: Track, fcfg: ForecastConfig | None = None):
        """(v_east, v_north, sigma) in m/s: the straight line from where the track was
        a few minutes ago (ForecastConfig.course_window_s) to where it was last heard,
        divided by the time. None while the track is too young, or if it was not well
        located at both ends."""
        fcfg = fcfg or self.cfg.forecast
        if len(tr.trail) < 2:
            return None
        t1, e1, n1, s1 = tr.trail[-1]
        if tr.filt.t - t1 > 10.0:
            return None
        first = next(point for point in tr.trail if point[0] >= t1 - fcfg.course_window_s)
        t0, e0, n0, s0 = first
        if t1 - t0 < fcfg.course_min_s:
            return None
        dt = t1 - t0
        return (e1 - e0) / dt, (n1 - n0) / dt, max(fcfg.course_sigma_floor, float(np.hypot(s0, s1)) / dt)

    def forecast(self, tr: Track, t: float, horizons=PREDICTION_HORIZONS_S, reach_window_s: float = 600.0) -> Forecast:
        """Samples of the track's future. Lead 0 is time t; the others are t + horizon."""
        since = max(t - tr.filt.t, 0.0)
        leads = [since] + [since + h for h in horizons]
        draw = tr.filt.sample(self.cfg.forecast.n_samples, self.rng)
        return forecast(draw, self.sites, leads, self.cfg.forecast, self.rng,
                        span_s=since + max(reach_window_s, max(horizons, default=0.0)),
                        made_good=self.made_good(tr))

    def message(self, tr: Track, t: float, min_p: float = 0.01) -> dict:
        """The `track` message of one track at time t (docs/CONTRACTS.md, hop 6)."""
        cfg = self.cfg
        since = max(t - tr.filt.t, 0.0)
        fc = self.forecast(tr, t)
        x, P, _ = tr.filt.predicted(t)
        if since > 1.0:
            # coasting: the filter only knows "straight on". The samples also know that
            # drones turn towards sites, so the reported position comes from them.
            east, north = fc.centre(0)
            cov = fc.cov(0)
        else:
            east, north = x[0], x[1]
            cov = P[:2, :2]
        lat, lon = geo.to_wgs(east, north)
        heading = np.degrees(np.arctan2(x[3], x[4])) + geo.convergence_deg(lat, lon)
        prediction = []
        for i, h in enumerate(PREDICTION_HORIZONS_S, start=1):
            c = fc.centre(i)
            plat, plon = geo.to_wgs(c[0], c[1])
            prediction.append({"dt_s": h, "lat": round(float(plat), 6), "lon": round(float(plon), 6),
                               "radius90_m": round(fc.radius90(i), 0)})
        p, eta = fc.reach(start_s=since, window_s=600.0)
        order = threat_order(p, fc.p_dest, self.sites, tr.top_site, min_p, cfg.min_p_target, cfg.top_site_keep)
        threatened = []
        for j in order:
            # a far target is not reached inside the 10 minutes: its time comes from the
            # samples that are flying to it
            when = eta[j] if np.isfinite(eta[j]) else fc.eta_dest[j] - since
            if not np.isfinite(when):
                continue
            threatened.append({"site_id": self.sites[j].site_id, "p_target": round(float(fc.p_dest[j]), 3),
                               "p_reach_10min": round(float(p[j]), 3), "eta_s": round(max(float(when), 0.0), 0),
                               "tier": self.sites[j].tier})
        if threatened:
            tr.top_site = threatened[0]["site_id"]
        status, conf = tr.payload()
        # the mean of the samples' speeds; the speed of the mean velocity is too low when
        # the heading is uncertain
        speed = tr.filt.speed if since <= 1.0 else float(np.hypot(x[3], x[4]))
        return track_message(
            track_id=tr.track_id, t=t, lat=float(lat), lon=float(lon), alt_m=float(x[2]),
            speed_mps=float(speed), heading_deg=float(heading), cov_en=cov,
            cls=tr.cls, p_real=tr.p_real(), payload_status=status, payload_conf=conf,
            confirmations=tr.confirmations, prediction=prediction, threatened_sites=threatened,
            last_heard=tr.t_last)

    def messages(self, t: float) -> list[dict]:
        self._expire(t)
        return [self.message(tr, t) for tr in self.live("confirmed")]

    def feedback(self, t: float, max_age_s: float = 10.0) -> list[dict]:
        """Velocity feedback for the acoustic ML (hop 5): tracks heard in the last seconds."""
        out = []
        for tr in self.live("confirmed"):
            if t - tr.t_last > max_age_s:
                continue
            x, _, _ = tr.filt.predicted(t)
            lat, lon = geo.to_wgs(x[0], x[1])
            heading = np.degrees(np.arctan2(x[3], x[4])) + geo.convergence_deg(lat, lon)
            out.append(velocity_feedback(track_id=tr.track_id, lat=float(lat), lon=float(lon),
                                         speed_mps=float(np.hypot(x[3], x[4])), heading_deg=float(heading), t=t))
        return out
