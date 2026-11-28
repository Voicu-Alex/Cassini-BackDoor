import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { equallyThreatened, mostThreatened, primarySite, PRIMARY_SITE_MARGIN } from "./alertRules";
import { parseReplay, parseSites } from "./data";
import { siteCentre } from "./plan";
import { buildState } from "./state";
import type { Track } from "./types";

const track = (sites: NonNullable<Track["threatened_sites"]>): Track => ({
  msg_type: "track",
  track_id: "T",
  t_utc: "2026-11-29T03:10:00Z",
  threatened_sites: sites,
});
const read = (n: string) => JSON.parse(readFileSync(`public/data/${n}`, "utf8"));
describe("site shown for a track", () => {
  const tied = track([
    { site_id: "marina", p_reach_10min: 1, eta_s: 0, tier: 1 },
    { site_id: "port", p_reach_10min: 1, eta_s: 5, tier: 1 },
    { site_id: "substation", p_reach_10min: 1, eta_s: 0, tier: 2 },
  ]);
  it("takes the higher-scored site when reach and tier are the same", () => {
    expect(mostThreatened(tied, { marina: 40, port: 80, substation: 90 })?.site_id).toBe("port");
  });
  it("does not keep an earlier pick through a tie", () => {
    expect(primarySite(tied, "marina", { marina: 40, port: 80 })?.site_id).toBe("port");
  });
  it("still keeps the earlier site against a slightly higher reach", () => {
    const t = track([
      { site_id: "a", p_reach_10min: 0.55, tier: 1 },
      { site_id: "b", p_reach_10min: 0.6, tier: 1 },
    ]);
    expect(primarySite(t, "a", {})?.site_id).toBe("a");
  });
  it("names the runner-up of the same tier that is reached as surely", () => {
    const t = track([
      { site_id: "refinery", p_reach_10min: 1, tier: 1 },
      { site_id: "port", p_reach_10min: 1, tier: 1 },
      { site_id: "depot", p_reach_10min: 0.95, tier: 1 },
      { site_id: "substation", p_reach_10min: 1, tier: 2 },
      { site_id: "far", p_reach_10min: 0.4, tier: 1 },
    ]);
    const shown = t.threatened_sites?.[0];
    expect(equallyThreatened(t, shown, { port: 42, depot: 30 }).map((s) => s.site_id)).toEqual([
      "port",
      "depot",
    ]);
  });
  // Every armed drone of a recording: at the moment it reaches its site, the card of
  // the track that follows it names that site.
  it.each(["replay_sea.json", "replay.json"])("names the armed drone's site in %s", (file) => {
    const replay = parseReplay(read(file));
    const sites = parseSites(read("sites.geojson")).features.map((f) => f.properties);
    const scores = Object.fromEntries(sites.map((p) => [p.site_id, p.score ?? 0]));
    const armed = (replay.truth ?? []).filter((f) => f.armed && f.target_site);
    expect(armed.length).toBeGreaterThan(0);
    for (const flight of armed) {
      const impact = Date.parse(flight.path?.at(-1)?.t_utc ?? "");
      const live = buildState(replay.messages, impact, replay.nodes, scores).tracks.filter(
        (s) => !s.stale,
      );
      // the site itself, or a neighbour of the same tier that the drone reaches just as surely
      const named = live.some((s) => {
        const own = s.message.threatened_sites?.find((x) => x.site_id === flight.target_site);
        const top = s.primary;
        return (
          top?.site_id === flight.target_site ||
          (own !== undefined &&
            top !== undefined &&
            own.tier === top.tier &&
            (top.p_reach_10min ?? 0) - (own.p_reach_10min ?? 0) <= PRIMARY_SITE_MARGIN)
        );
      });
      expect(named, `${file}: ${flight.target_site}`).toBe(true);
    }
  });
  // With the sites' positions the console no longer needs the "or": from the first alert
  // to the impact, the card names the site the armed drone is flying at.
  it.each(["replay_sea.json", "replay.json"])("shows the armed drone's own site in %s", (file) => {
    const replay = parseReplay(read(file));
    const features = parseSites(read("sites.geojson")).features;
    const scores = Object.fromEntries(
      features.map((f) => [f.properties.site_id, f.properties.score ?? 0]),
    );
    const centres = Object.fromEntries(
      features.flatMap((f) => {
        const c = siteCentre(f);
        return c ? [[f.properties.site_id, c] as const] : [];
      }),
    );
    for (const flight of (replay.truth ?? []).filter((f) => f.armed && f.target_site)) {
      const impact = Date.parse(flight.path?.at(-1)?.t_utc ?? "");
      for (const before of [0, 20_000]) {
        const alerts = buildState(replay.messages, impact - before, replay.nodes, scores, centres)
          .tracks.filter((s) => !s.stale && s.level === "Alert")
          .map((s) => s.primary?.site_id);
        expect(alerts, `${file}: ${flight.target_site} ${before}`).toContain(flight.target_site);
      }
    }
  });
});
