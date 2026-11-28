import { hasPosition, type Track } from "./types";
// Placeholder decision thresholds; replace only with validated operational rules.
export const MIN_CONFIRMATIONS = 2;
export const ALERT_ETA_SECONDS = 600;
export const ALERT_REACH_PROBABILITY = 0.5;
export const DECOY_WEIGHT = 0.35;
// An Alert stays an Alert for this long after the last message that qualified, so a
// probability hovering around the threshold does not make the card blink.
export const ALERT_HOLD_SECONDS = 10;
// The site shown as most threatened changes only when another site leads by this much.
export const PRIMARY_SITE_MARGIN = 0.15;
export type AlertLevel = "Alert" | "Warning" | "Watch";
export function alertLevel(track: Track): AlertLevel {
  if ((track.confirmations?.length ?? 0) < MIN_CONFIRMATIONS) return "Watch";
  if (
    track.payload_status === "armed_or_loaded" &&
    track.threatened_sites?.some(
      (s) =>
        (s.tier === 1 || s.tier === 2) &&
        typeof s.eta_s === "number" &&
        s.eta_s < ALERT_ETA_SECONDS &&
        typeof s.p_reach_10min === "number" &&
        s.p_reach_10min >= ALERT_REACH_PROBABILITY,
    )
  )
    return "Alert";
  return "Warning";
}
export function threatScore(track: Track): number {
  return (
    (track.p_real ?? 0) *
    (track.payload_status === "unloaded_or_decoy" ? DECOY_WEIGHT : 1) *
    Math.max(0, ...(track.threatened_sites ?? []).map((s) => s.p_reach_10min ?? 0))
  );
}
export function compareTracks(a: Track, b: Track): number {
  const levels: Record<AlertLevel, number> = { Alert: 0, Warning: 1, Watch: 2 };
  return (
    levels[alertLevel(a)] - levels[alertLevel(b)] ||
    threatScore(b) - threatScore(a) ||
    a.track_id.localeCompare(b.track_id)
  );
}
// Site score by site_id, from sites.geojson. Where rings overlap, as in a city, several sites
// have the same reach probability; the score then decides which one a track is shown against.
export type SiteScores = Record<string, number>;
const NO_SCORES: SiteScores = {};
// Site centre by site_id, [lat, lon].
export type SiteCentres = Record<string, [number, number]>;
const NO_CENTRES: SiteCentres = {};
export const metres = (a: { lat: number; lon: number }, c: [number, number]) =>
  Math.hypot((a.lat - c[0]) * 111_200, (a.lon - c[1]) * 111_200 * Math.cos((c[0] * Math.PI) / 180));
// Scores this close (out of 100) do not separate two sites. Among the sites that are tied
// this way, the one nearest the drone is shown: a port on the shore before the refinery
// behind it.
export const SCORE_TIE_MARGIN = 3;
// Sites within PRIMARY_SITE_MARGIN of the largest reach probability count as equally
// reachable: differences that small are noise. Among them the lower tier number wins, then
// the higher score, then the larger probability.
const hasCentres = (c: SiteCentres) => Object.keys(c).length > 0;
function ranked(track: Track, scores: SiteScores, centres: SiteCentres = NO_CENTRES) {
  const all = track.threatened_sites ?? [];
  const top = Math.max(...all.map((s) => s.p_reach_10min ?? -1));
  const score = (s: { site_id?: string }) => (s.site_id ? (scores[s.site_id] ?? -1) : -1);
  const near = (s: (typeof all)[number]) =>
    (s.p_reach_10min ?? -1) >= top - PRIMARY_SITE_MARGIN ? 0 : 1;
  const order = [...all].sort(
    (a, b) =>
      near(a) - near(b) ||
      (near(a) ? (b.p_reach_10min ?? -1) - (a.p_reach_10min ?? -1) : 0) ||
      (a.tier ?? 9) - (b.tier ?? 9) ||
      score(b) - score(a) ||
      (b.p_reach_10min ?? -1) - (a.p_reach_10min ?? -1) ||
      (a.eta_s ?? Infinity) - (b.eta_s ?? Infinity),
  );
  const first = order[0];
  const here = track.state;
  if (!first || !hasPosition(here)) return order;
  const away = (s: { site_id?: string }) => {
    const c = s.site_id === undefined ? undefined : centres[s.site_id];
    return c ? metres(here, c) : Infinity;
  };
  const tied = order.filter(
    (s) => near(s) === 0 && s.tier === first.tier && score(s) >= score(first) - SCORE_TIE_MARGIN,
  );
  if (tied.length < 2 || !tied.some((s) => away(s) < Infinity)) return order;
  tied.sort((a, b) => away(a) - away(b));
  return [...tied, ...order.filter((s) => !tied.includes(s))];
}
export function mostThreatened(
  track: Track,
  scores: SiteScores = NO_SCORES,
  centres: SiteCentres = NO_CENTRES,
) {
  return ranked(track, scores, centres)[0];
}
export function heldLevel(raw: AlertLevel, msSinceLastAlert: number | undefined): AlertLevel {
  return raw === "Warning" &&
    msSinceLastAlert !== undefined &&
    msSinceLastAlert <= ALERT_HOLD_SECONDS * 1000
    ? "Alert"
    : raw;
}
// The earlier site is kept only when nothing but the probability or the arrival time
// would move the choice, so the card does not flicker between equals.
export function primarySite(
  track: Track,
  priorSiteId: string | undefined,
  scores: SiteScores = NO_SCORES,
  centres: SiteCentres = NO_CENTRES,
) {
  const best = mostThreatened(track, scores, centres);
  const prior = priorSiteId
    ? track.threatened_sites?.find((s) => s.site_id === priorSiteId)
    : undefined;
  if (!prior || !best) return best;
  const score = (id: string | undefined) => (id ? (scores[id] ?? -1) : -1);
  return (prior.p_reach_10min ?? 0) >= (best.p_reach_10min ?? 0) - PRIMARY_SITE_MARGIN &&
    (prior.tier ?? 9) <= (best.tier ?? 9) &&
    score(prior.site_id) >= score(best.site_id) + (hasCentres(centres) ? SCORE_TIE_MARGIN : 0)
    ? prior
    : best;
}
// Sites the drone reaches as surely as the one shown, of the same tier, highest score first.
// Where protection zones overlap (a port beside its refinery) nothing in a track says which
// of them is the target, so the console names the runner-up too instead of guessing.
export function equallyThreatened(
  track: Track,
  shown: { site_id?: string; tier?: number; p_reach_10min?: number } | undefined,
  scores: SiteScores = NO_SCORES,
) {
  if (!shown) return [];
  const score = (id: string | undefined) => (id ? (scores[id] ?? -1) : -1);
  return (track.threatened_sites ?? [])
    .filter(
      (s) =>
        s.site_id !== shown.site_id &&
        s.tier === shown.tier &&
        (s.p_reach_10min ?? -1) >= (shown.p_reach_10min ?? 0) - PRIMARY_SITE_MARGIN,
    )
    .sort((a, b) => score(b.site_id) - score(a.site_id));
}
export function compareStates(
  a: { message: Track; level: AlertLevel },
  b: { message: Track; level: AlertLevel },
): number {
  const levels: Record<AlertLevel, number> = { Alert: 0, Warning: 1, Watch: 2 };
  return (
    levels[a.level] - levels[b.level] ||
    threatScore(b.message) - threatScore(a.message) ||
    a.message.track_id.localeCompare(b.message.track_id)
  );
}
export function sitesAtRisk(track: Track): number {
  return (track.threatened_sites ?? []).filter(
    (s) => (s.p_reach_10min ?? 0) >= ALERT_REACH_PROBABILITY,
  ).length;
}
