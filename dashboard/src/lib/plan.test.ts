import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { parseSites } from "./data";
import { parseNodePlan, parseNodesMap, protectionZones, sensorReach } from "./plan";
import type { Collection, SiteFeature } from "./types";

const site = (id: string, tier: number, lon: number, lat: number, ring_m: number): SiteFeature => ({
  type: "Feature",
  geometry: {
    type: "Polygon",
    coordinates: [
      [
        [lon - 0.001, lat - 0.001],
        [lon + 0.001, lat - 0.001],
        [lon + 0.001, lat + 0.001],
        [lon - 0.001, lat + 0.001],
        [lon - 0.001, lat - 0.001],
      ],
    ],
  },
  properties: { site_id: id, name: id, tier, ring_m },
});
const collection = (features: SiteFeature[]): Collection<SiteFeature> => ({
  type: "FeatureCollection",
  features,
});

describe("protectionZones", () => {
  it("merges overlapping Tier 1 rings and keeps distant ones apart", () => {
    const z = protectionZones(
      collection([
        site("A", 1, 28.6, 44.1, 5000),
        site("B", 1, 28.65, 44.1, 5000),
        site("C", 1, 29.6, 45.2, 5000),
      ]),
    );
    expect(z.tier1).toHaveLength(2);
    expect(z.tier1.map((p) => p.names.sort().join()).sort()).toEqual(["A,B", "C"]);
    expect(z.tier2).toEqual([]);
  });
  it("hides a Tier 2 ring inside the Tier 1 area and lists its site there", () => {
    const z = protectionZones(
      collection([
        site("A", 1, 28.6, 44.1, 5000),
        site("in", 2, 28.6, 44.105, 3000),
        site("out", 2, 29.2, 44.9, 3000),
      ]),
    );
    expect(z.tier2).toHaveLength(1);
    expect(z.tier2[0]?.names).toEqual(["out"]);
    expect(z.tier1[0]?.names.sort()).toEqual(["A", "in"]);
  });
});
describe("sensorReach", () => {
  it("is empty without a horizon and merges overlapping discs", () => {
    const nodes = [
      { lat: 44.1, lon: 28.6 },
      { lat: 44.1, lon: 28.61 },
      { lat: 45.0, lon: 29.0 },
    ];
    expect(sensorReach(nodes, undefined)).toEqual([]);
    expect(sensorReach(nodes, 2320)).toHaveLength(2);
  });
});
describe("Module A files", () => {
  const read = (name: string) => JSON.parse(readFileSync(`public/data/${name}`, "utf8"));
  it("reads the node plan and its map notes", () => {
    const plan = parseNodePlan(read("nodes_plan.geojson"));
    expect(Object.keys(plan.nodes).length).toBeGreaterThan(0);
    expect(plan.horizon_m).toBeGreaterThan(0);
    expect(parseNodesMap(read("nodes_map.json")).numbered).toBeGreaterThanOrEqual(0);
  });
  it("builds zones from the real sites", () => {
    const z = protectionZones(parseSites(read("sites.geojson")));
    expect(z.tier1.length).toBeGreaterThan(0);
  });
});
