import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { equallyThreatened } from "./alertRules";
import { parseReplay, parseSites } from "./data";
import { LANDING_FACTS } from "./landingFacts";
import { buildState } from "./state";

const read = (n: string) => JSON.parse(readFileSync(`public/data/${n}`, "utf8"));
const sites = parseSites(read("sites.geojson")).features.map((f) => f.properties);
const scores = Object.fromEntries(sites.map((p) => [p.site_id, p.score ?? 0]));
// Seconds from the first live Alert that names a drone's site to that drone reaching it.
function alertLeads(file: string): Record<string, number> {
  const replay = parseReplay(read(file));
  const leads: Record<string, number> = {};
  for (const flight of (replay.truth ?? []).filter((f) => f.armed && f.target_site)) {
    const impact = Date.parse(flight.path?.at(-1)?.t_utc ?? "");
    for (let t = Date.parse(replay.meta.t_start); t <= impact; t += 1000) {
      const alerted = buildState(replay.messages, t, replay.nodes, scores).tracks.some(
        (s) =>
          !s.stale &&
          s.level === "Alert" &&
          // the alert names this site, alone or as the equally threatened neighbour
          (s.primary?.site_id === flight.target_site ||
            equallyThreatened(s.message, s.primary, scores).some(
              (x) => x.site_id === flight.target_site,
            )),
      );
      if (alerted) {
        leads[sites.find((p) => p.site_id === flight.target_site)?.name ?? ""] =
          (impact - t) / 1000;
        break;
      }
    }
  }
  return leads;
}
describe("landing page figures", () => {
  it("counts the sites and sensors of the map", () => {
    const nodes = parseReplay(read("replay.json")).nodes;
    const sea = read("sea_nodes.geojson").features.filter(
      (f: { properties: { sensors: string[]; alt_m: number | null } }) =>
        f.properties.sensors.includes("air_mic") && f.properties.alt_m !== null,
    ).length;
    expect(sites.length).toBe(LANDING_FACTS.sites);
    expect(nodes.length).toBe(LANDING_FACTS.sensors);
    expect(sea).toBe(LANDING_FACTS.seaSensors);
    expect(nodes.length - sea).toBe(LANDING_FACTS.landSensors);
  });
  it("states the alert lead the console gives in each recording", { timeout: 120_000 }, () => {
    const border = alertLeads("replay.json");
    const sea = alertLeads("replay_sea.json");
    expect(Object.values(border)).toEqual([LANDING_FACTS.tulceaAlertLead_s]);
    expect(sea["Portul Constanța"]).toBe(LANDING_FACTS.constantaAlertLead_s);
    expect(sea["Portul Midia"]).toBe(LANDING_FACTS.midiaAlertLead_s);
  });
});
