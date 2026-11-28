"""Where the drone will be in the next minutes, and which site it threatens.

Monte Carlo over the filter's uncertainty (plan section 12.3, step 6). Each sample is
one possible future of the drone:

1. Position, heading and speed are drawn from the filter's estimate.
2. The sample gets a destination: one of the sites, or none. The prior weights sites
   by tier. The likelihood is how well the sample's heading points at the site, and
   it has two parts: a drone on its last leg points straight at its target (to a few
   degrees), a drone still on a dog-leg points only roughly towards it.
3. A sample that is in a turn (the filter says so) finishes it first.
   A sample with no destination then keeps flying, its heading drifting slowly.
   A sample on its last leg flies at its site and stops there.
   A sample on a dog-leg stays on it for a random time, then turns towards the site
   and stops there. The random leg time stands for the waypoints we cannot see.

Outputs are read off the samples: the predicted position at a lead time is their mean,
the 90 % radius is the distance from that mean which holds 90 % of them, the
probability of reaching a site is the share of samples that enter its ring, and the
ETA is the median entry time of those that do.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.special import i0e

from .measure import wrap
from .sites import Site


@dataclass
class ForecastConfig:
    """The values marked "calibrated" were chosen on simulated flights with seeds 0 to
    191 (decision 0060): lowest position error, with the 90 % region holding the truth
    about 90 % of the time."""

    n_samples: int = 1500
    step_s: float = 5.0
    tier_weight: dict = field(default_factory=lambda: {1: 4.0, 2: 2.0, 3: 1.0})
    p_no_target: float = 0.35        # prior share of drones that go to none of our sites (calibrated)
    kappa: float = 8.0               # sharpness of "the heading points roughly at the destination" (calibrated)
    direct_share: float = 0.3        # chance that a drone with a target is on its last leg, straight at it (calibrated)
    kappa_direct: float = 300.0      # sharpness of the heading on that last leg: 300 is about 3 degrees (calibrated)
    leg_time_s: float = 240.0        # mean time a drone stays on its leg before turning in (calibrated)
    turn_s: float = 12.0             # mean time left in a turn that is under way (calibrated)
    homing_tau_s: float = 20.0       # how fast it turns towards the site once it does
    turn_rate_max: float = 0.10      # rad/s
    wander: float = 0.008            # heading random walk, rad per sqrt(s) (calibrated)
    speed_min: float = 10.0
    speed_max: float = 65.0
    arrive_m: float = 150.0
    # A drone that weaves points somewhere else every few seconds, but its course over
    # the last minute hardly moves. Some samples are flown along that course instead.
    course_share: float = 0.5        # share of samples flown along the course made good (calibrated)
    course_agile: bool = False       # samples the filter marks as "weaving" always are (tried: no gain)
    course_window_s: float = 180.0   # the course made good is measured over this long (calibrated)
    course_min_s: float = 30.0       # ... and not at all over less than this
    course_sigma_floor: float = 2.0  # m/s, least uncertainty of the velocity made good


@dataclass
class Forecast:
    leads: np.ndarray       # (L,) seconds after the state time
    samples: np.ndarray     # (L, N, 2) east, north
    entry_s: np.ndarray     # (N, S) time of first entry into each site's ring; inf if none
    p_dest: np.ndarray      # (S,) share of samples heading for each site
    p_none: float           # share of samples with no destination
    sites: list
    span_s: float           # how far the samples were flown
    eta_dest: np.ndarray = None   # (S,) median time at which the samples heading for a site enter its ring;
                                  # past the time flown it is extrapolated at the sample's speed; nan if none
    arrived_s: np.ndarray = None  # (N,) time at which the sample reached its destination; inf if it has not

    def flying(self, i: int, grace_s: float = 0.0) -> np.ndarray:
        """(N,) bool: at lead i, is the sample still in the air, or did it reach its
        destination no more than `grace_s` ago? A sample that has arrived stays at the
        site: that drone has hit and will not be heard again."""
        return self.arrived_s > self.leads[i] - grace_s

    def centre(self, i: int) -> np.ndarray:
        return self.samples[i].mean(axis=0)

    def radius90(self, i: int) -> float:
        d = np.linalg.norm(self.samples[i] - self.centre(i), axis=1)
        return float(np.quantile(d, 0.90))

    def cov(self, i: int) -> np.ndarray:
        return np.cov(self.samples[i].T)

    def reach(self, start_s: float = 0.0, window_s: float = 600.0):
        """(p, eta_s) per site: probability of being inside the ring at some time in
        [start, start + window], and the median time to entry counted from `start`.
        A sample already inside at `start` has entry time 0."""
        if not self.sites:
            return np.zeros(0), np.zeros(0)
        hit = self.entry_s <= start_s + window_s
        p = hit.mean(axis=0)
        eta = np.full(len(self.sites), np.nan)
        for j in range(len(self.sites)):
            if hit[:, j].any():
                eta[j] = float(np.median(np.maximum(self.entry_s[hit[:, j], j] - start_s, 0.0)))
        return p, eta


def forecast(draw, sites: list[Site], leads, cfg: ForecastConfig, rng: np.random.Generator,
             span_s: float | None = None, made_good=None) -> Forecast:
    """Fly possible futures. `draw` is (N, 5) or (N, 6): samples of [east, north, v_east,
    v_north, turn_rate, weaving] from the filter (its `sample` method), one future per
    row. `made_good` is (v_east, v_north, sigma) in m/s: the velocity the track made
    good over the last minute or so (Tracker.made_good), or None if it is not known."""
    leads = np.atleast_1d(np.asarray(leads, dtype=float))
    span = float(max(leads.max(), span_s or 0.0))
    draw = np.array(draw, dtype=float)
    n = len(draw)
    if made_good is not None and (cfg.course_share > 0.0 or cfg.course_agile):
        along = rng.random(n) < cfg.course_share
        if cfg.course_agile and draw.shape[1] > 5:
            along |= draw[:, 5] > 0.5
        k = int(along.sum())
        draw[along, 2:4] = np.asarray(made_good[:2], dtype=float) + made_good[2] * rng.standard_normal((k, 2))
        draw[along, 4] = 0.0
    pos = draw[:, :2].copy()
    psi = np.arctan2(draw[:, 2], draw[:, 3])
    spd = np.clip(np.hypot(draw[:, 2], draw[:, 3]), cfg.speed_min, cfg.speed_max)
    omega = draw[:, 4] if draw.shape[1] > 4 else np.zeros(n)
    turn_until = np.where(omega != 0.0, rng.exponential(cfg.turn_s, size=n), 0.0)

    n_sites = len(sites)
    site_xy = np.array([[s.east, s.north] for s in sites], dtype=float).reshape(n_sites, 2)
    ring = np.array([s.ring_m for s in sites], dtype=float)

    # --- destination of each sample ------------------------------------------------
    dest = np.full(n, -1)
    if n_sites:
        prior = np.array([cfg.tier_weight.get(s.tier, 1.0) for s in sites], dtype=float)
        prior = (1.0 - cfg.p_no_target) * prior / prior.sum()
        to_site = site_xy[None, :, :] - pos[:, None, :]                      # (N, S, 2)
        off = wrap(np.arctan2(to_site[..., 0], to_site[..., 1]) - psi[:, None])
        # von Mises density of the heading error, relative to a uniform heading:
        # exp(kappa cos(off)) / I0(kappa), written with the scaled Bessel function
        broad = np.exp(cfg.kappa * (np.cos(off) - 1.0)) / i0e(cfg.kappa)
        like = broad
        if cfg.direct_share > 0.0:
            sharp = np.exp(cfg.kappa_direct * (np.cos(off) - 1.0)) / i0e(cfg.kappa_direct)
            like = cfg.direct_share * sharp + (1.0 - cfg.direct_share) * broad
        like[omega != 0.0] = 1.0        # the heading of a drone in a turn says nothing yet
        weight = np.column_stack([prior[None, :] * like, np.full(n, cfg.p_no_target)])
        weight /= weight.sum(axis=1, keepdims=True)
        pick = (rng.random(n)[:, None] > np.cumsum(weight, axis=1)).sum(axis=1)
        pick = np.minimum(pick, n_sites)
        dest = np.where(pick == n_sites, -1, pick)
    has = dest >= 0
    target = site_xy[np.clip(dest, 0, None)] if n_sites else np.zeros((n, 2))
    turn_at = turn_until + rng.exponential(cfg.leg_time_s, size=n)
    if n_sites and cfg.direct_share > 0.0:
        # was the destination picked because the sample points straight at it? Then the
        # sample is on its last leg and has no dog-leg left to fly.
        rows = np.flatnonzero(has & (omega == 0.0))
        part = cfg.direct_share * sharp[rows, dest[rows]]
        on_last_leg = rng.random(len(rows)) * like[rows, dest[rows]] < part
        turn_at[rows[on_last_leg]] = 0.0

    # --- fly ---------------------------------------------------------------------
    # Ring entries are looked for only at the sites a sample can reach in the time
    # flown: a sample keeps its speed, so it cannot get further than speed x span.
    entry = np.full((n, n_sites), np.inf)
    if n_sites:
        d0 = np.hypot(pos[:, 0:1] - site_xy[None, :, 0], pos[:, 1:2] - site_xy[None, :, 1])
        entry[d0 <= ring[None, :]] = 0.0
        near = np.flatnonzero(((d0 - ring[None, :]) <= (spd * span)[:, None]).any(axis=0))
    else:
        near = np.zeros(0, dtype=int)
    sx, sy, ring_near = site_xy[near, 0], site_xy[near, 1], ring[near]
    ring2 = ring_near ** 2
    entry_near = np.ascontiguousarray(entry[:, near].T)                       # one row per site
    not_entered = np.isinf(entry_near)
    work_x, work_y = np.empty(entry_near.shape), np.empty(entry_near.shape)
    work_in = np.empty(entry_near.shape, dtype=bool)
    out = np.empty((len(leads), n, 2))
    for i, lead in enumerate(leads):
        if lead <= 0.0:
            out[i] = pos
    frozen = np.zeros(n, dtype=bool)
    arrived_s = np.full(n, np.inf)
    dt = cfg.step_s
    t = 0.0
    for _ in range(int(np.ceil(span / dt))):
        turning = t < turn_until
        homing = has & (t >= turn_at) & ~frozen
        brg = np.arctan2(target[:, 0] - pos[:, 0], target[:, 1] - pos[:, 1])
        turn = np.clip(wrap(brg - psi) * (dt / cfg.homing_tau_s),
                       -cfg.turn_rate_max * dt, cfg.turn_rate_max * dt)
        dpsi = (np.where(turning, omega * dt, np.where(homing, turn, 0.0))
                + cfg.wander * np.sqrt(dt) * rng.standard_normal(n))
        mid = psi + 0.5 * dpsi
        psi = psi + dpsi
        step = spd[:, None] * dt * np.column_stack([np.sin(mid), np.cos(mid)])
        new = np.where(frozen[:, None], pos, pos + step)
        arrived = has & ~frozen & (np.linalg.norm(new - target, axis=1) < np.maximum(cfg.arrive_m, spd * dt))
        new[arrived] = target[arrived]
        arrived_s[arrived] = t + dt
        frozen |= arrived
        # Which samples are inside which rings now. Only the sites whose ring touches the
        # box around all the samples are looked at; this loop is most of the cost of a
        # forecast on a map with hundreds of sites.
        lo, hi = new.min(axis=0), new.max(axis=0)
        cols = np.flatnonzero((sx >= lo[0] - ring_near) & (sx <= hi[0] + ring_near)
                              & (sy >= lo[1] - ring_near) & (sy <= hi[1] + ring_near))
        if cols.size:
            k = cols.size
            d2 = np.subtract(np.ascontiguousarray(new[:, 0])[None, :], sx[cols, None], out=work_x[:k])
            np.multiply(d2, d2, out=d2)
            dy = np.subtract(np.ascontiguousarray(new[:, 1])[None, :], sy[cols, None], out=work_y[:k])
            np.multiply(dy, dy, out=dy)
            d2 += dy
            crossing = np.less_equal(d2, ring2[cols, None], out=work_in[:k])
            crossing &= not_entered if k == len(near) else not_entered[cols]
            hit = np.flatnonzero(crossing.ravel())
            if hit.size:
                c, rows = np.divmod(hit, n)
                c = cols[c]
                before = np.sqrt((pos[rows, 0] - sx[c]) ** 2 + (pos[rows, 1] - sy[c]) ** 2)
                after = np.sqrt(d2.ravel()[hit])
                frac = np.clip((before - ring_near[c]) / np.maximum(before - after, 1e-9), 0.0, 1.0)
                entry_near[c, rows] = t + frac * dt
                not_entered[c, rows] = False
        for i, lead in enumerate(leads):
            if t < lead <= t + dt:
                out[i] = pos + ((lead - t) / dt) * (new - pos)
        pos = new
        t += dt
    for i, lead in enumerate(leads):          # a lead past the last step (rounding)
        if lead > t:
            out[i] = pos
    entry[:, near] = entry_near.T

    p_dest = np.array([(dest == j).mean() for j in range(n_sites)])
    eta_dest = np.full(n_sites, np.nan)
    rows = np.flatnonzero(has)
    if len(rows):
        own = dest[rows]
        when = entry[rows, own]
        late = ~np.isfinite(when)
        left = np.hypot(pos[rows, 0] - site_xy[own, 0], pos[rows, 1] - site_xy[own, 1]) - ring[own]
        when = np.where(late, t + np.maximum(left, 0.0) / spd[rows], when)
        for j in np.unique(own):
            eta_dest[j] = float(np.median(when[own == j]))
    return Forecast(leads=leads, samples=out, entry_s=entry, p_dest=p_dest,
                    p_none=float((dest < 0).mean()), sites=list(sites), span_s=span, eta_dest=eta_dest,
                    arrived_s=arrived_s)


def straight_line(x, lead_s: float) -> np.ndarray:
    """The baseline: keep the estimated velocity. Returns [east, north]."""
    return np.array([x[0] + x[3] * lead_s, x[1] + x[4] * lead_s])
