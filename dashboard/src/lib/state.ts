import {
  alertLevel,
  compareStates,
  heldLevel,
  metres,
  primarySite,
  type SiteCentres,
  type SiteScores,
} from "./alertRules";
export type { SiteCentres };
import {
  hasPosition,
  type Message,
  type Node,
  type NodeState,
  type Picture,
  type Replay,
  type TrackState,
} from "./types";
export const TRACK_STALE_MS = 10_000;
// A track nobody has heard for this long is a forecast. It keeps its alert while the drone
// could still be on its way: until the arrival forecast when it was last heard, plus
// FORECAST_GRACE_MS. After that it is stale and raises no alert.
export const TRACK_UNHEARD_MS = 30_000;
export const FORECAST_GRACE_MS = 60_000;
export const NODE_HEARING_MS = 3_000;
// An armed drone that goes silent inside a protection zone and whose forecast position
// has passed the threatened site has possibly hit it. After IMPACT_SILENCE_MS without a
// sensor hearing it, the track stops at the point of its path nearest the site instead of
// flying on along the forecast, and it keeps its alert. Hearing it again lifts this.
export const IMPACT_SILENCE_MS = 6_000;
export const IMPACT_PASSED_M = 100;
// Seconds until the drone reaches its site, counted down from the track's last message.
// Falls back to the tracker's time to the protection ring when the site has no position.
export function siteEta(track: TrackState, t: number): number | undefined {
  const atMessage = track.siteEta_s ?? track.primary?.eta_s;
  return atMessage === undefined
    ? undefined
    : Math.max(0, atMessage - (t - Date.parse(track.message.t_utc)) / 1000);
}
// All historical state is reconstructed here; replay nodes are the optional baseline.
export function buildState(
  messages: Message[],
  t: number,
  baseNodes: Node[] = [],
  scores: SiteScores = {},
  centres: SiteCentres = {},
): Picture {
  const tracks = new Map<string, TrackState>();
  const nodes = new Map<string, NodeState>(
    baseNodes.map((n) => [n.node_id, { ...n, health: "ok", hearing: false }]),
  );
  const ordered = messages
    .filter((m) => Date.parse(m.t_utc) <= t)
    .sort((a, b) => Date.parse(a.t_utc) - Date.parse(b.t_utc));
  for (const m of ordered) {
    if (m.msg_type === "track") {
      const prior = tracks.get(m.track_id);
      const at = Date.parse(m.t_utc);
      const raw = alertLevel(m);
      const lastAlert = raw === "Alert" ? at : prior?.lastAlert;
      let trail = prior?.trail ?? [];
      if (hasPosition(m.state)) trail.push(m.state);
      let primary = primarySite(m, prior?.primary?.site_id, scores, centres);
      const heard = m.last_heard_utc === undefined ? at : Date.parse(m.last_heard_utc);
      const coasting = t - heard > TRACK_UNHEARD_MS;
      // each time the drone is heard again, move the time by which it should have arrived
      const expectedBy =
        prior?.expectedBy === undefined || heard > (prior.heardAt ?? -Infinity)
          ? at + (primary?.eta_s ?? 0) * 1000 + FORECAST_GRACE_MS
          : prior.expectedBy;
      let level = heldLevel(raw, lastAlert === undefined ? undefined : at - lastAlert);
      // the anchor is the last message sent while the drone was being heard
      const fresh = prior?.anchor === undefined || heard > (prior.heardAt ?? -Infinity);
      const anchor = (fresh ? undefined : prior?.anchor) ?? { primary, level };
      const siteId = anchor.primary?.site_id;
      const centre = siteId === undefined ? undefined : centres[siteId];
      const distance = centre && hasPosition(m.state) ? metres(m.state, centre) : undefined;
      const nearest =
        distance !== undefined && (fresh || distance < (prior?.nearest?.distance ?? Infinity))
          ? { message: m, trailLength: trail.length, distance }
          : fresh
            ? undefined
            : prior?.nearest;
      const impact =
        at - heard > IMPACT_SILENCE_MS &&
        anchor.level === "Alert" &&
        anchor.primary?.eta_s === 0 &&
        nearest !== undefined &&
        distance !== undefined &&
        distance > nearest.distance + IMPACT_PASSED_M;
      let message = m;
      if (impact) {
        const { prediction: _forecast, ...rest } = m;
        message = nearest.message.state ? { ...rest, state: nearest.message.state } : rest;
        trail = trail.slice(0, nearest.trailLength);
        primary = anchor.primary;
        level = "Alert";
      }
      // straight flight at the present speed to the centre of the site it threatens
      const primaryCentre = primary?.site_id === undefined ? undefined : centres[primary.site_id];
      const speed = m.state?.speed_mps;
      const siteEta_s = impact
        ? 0
        : primaryCentre && hasPosition(m.state) && speed !== undefined && speed > 1
          ? metres(m.state, primaryCentre) / speed
          : undefined;
      tracks.set(m.track_id, {
        message,
        siteEta_s,
        trail,
        stale: t - at > TRACK_STALE_MS || (!impact && coasting && t > expectedBy),
        unheard_s: coasting || impact ? Math.round((t - heard) / 1000) : undefined,
        impact,
        anchor,
        nearest,
        expectedBy,
        heardAt: heard,
        level,
        primary,
        lastAlert,
      });
    } else {
      const prior = nodes.get(m.node_id);
      nodes.set(m.node_id, {
        ...prior,
        ...m.node_pos,
        node_id: m.node_id,
        health: m.gnss_status?.health,
        hearing: t - Date.parse(m.t_utc) <= NODE_HEARING_MS,
        lastDetection: m,
      });
    }
  }
  return {
    tracks: [...tracks.values()].sort(compareStates),
    nodes: [...nodes.values()],
  };
}

// A recording is cut to start shortly before its first drone: the long silent approach, and
// any stray false alarm minutes earlier, are left out of the timeline. With a track in the
// recording the start is TRACK_LEAD_SECONDS before the first track message, which keeps the
// seconds in which the sensors first hear the drone; without one, REPLAY_LEAD_SECONDS
// before the first message.
export const REPLAY_LEAD_SECONDS = 10;
export const TRACK_LEAD_SECONDS = 30;
export function trimLead(replay: Replay, leadSeconds?: number): Replay {
  const earliest = (list: Replay["messages"]) =>
    list.reduce((t, m) => Math.min(t, Date.parse(m.t_utc)), Infinity);
  const firstTrack = earliest(replay.messages.filter((m) => m.msg_type === "track"));
  const tracked = Number.isFinite(firstTrack);
  const first = tracked ? firstTrack : earliest(replay.messages);
  leadSeconds ??= tracked ? TRACK_LEAD_SECONDS : REPLAY_LEAD_SECONDS;
  const start = Date.parse(replay.meta.t_start);
  if (!Number.isFinite(first) || first - leadSeconds * 1000 <= start) return replay;
  return {
    ...replay,
    meta: { ...replay.meta, t_start: new Date(first - leadSeconds * 1000).toISOString() },
  };
}
