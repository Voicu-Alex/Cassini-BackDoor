// Module A's sensor plan and the merged shapes its map.html draws (decisions 0051, 0054 of the main repository).
import {
  area,
  booleanPointInPolygon,
  circle,
  featureCollection,
  intersect,
  simplify,
  union,
} from "@turf/turf";
import type { Feature, MultiPolygon, Polygon } from "geojson";
import { z } from "zod";
import { hasPosition, isNumber, type Collection, type Position, type SiteFeature } from "./types";

export interface PlanNode {
  role?: string;
  hears: string[];
  order: number;
  // how far this node hears a Shahed-class drone; sea nodes hear less far than land ones
  horizon_m?: number;
  // moored_buoy, platform or subsea_template: only on the sea nodes (sea_nodes.geojson)
  mount?: string;
}
export interface Plan {
  horizon_m?: number;
  numbered: number;
  design_height_m?: number;
  nodes: Record<string, PlanNode>;
  why: Record<string, string>;
}
export const NO_PLAN: Plan = { numbered: 0, nodes: {}, why: {} };
// Hand-traced Danube/Chilia border, about 1 km accurate; copied from module_a/build.py.
export const BORDER: [number, number][] = [
  [45.47, 28.21],
  [45.44, 28.3],
  [45.3, 28.43],
  [45.24, 28.62],
  [45.22, 28.72],
  [45.33, 28.85],
  [45.42, 29.29],
  [45.4, 29.59],
  [45.43, 29.73],
];
// A Tier 2 ring is hidden when this share of it lies inside the Tier 1 area.
export const HIDE_INSIDE = 0.9;

export function parseNodePlan(value: unknown): Pick<Plan, "horizon_m" | "nodes"> {
  const result = z
    .object({
      features: z.array(
        z.object({
          properties: z.object({
            node_id: z.string(),
            role: z.string().optional().catch(undefined),
            acoustic_horizon_m: z.number().finite().optional().catch(undefined),
            mount: z.string().optional().catch(undefined),
            covered_site_names: z.array(z.string()).catch([]),
          }),
        }),
      ),
    })
    .parse(value);
  const nodes: Record<string, PlanNode> = {};
  result.features.forEach((f, order) => {
    const p = f.properties;
    nodes[p.node_id] = {
      hears: p.covered_site_names,
      order,
      ...(p.role ? { role: p.role } : {}),
      ...(p.acoustic_horizon_m !== undefined ? { horizon_m: p.acoustic_horizon_m } : {}),
      ...(p.mount ? { mount: p.mount } : {}),
    };
  });
  const horizon = result.features[0]?.properties.acoustic_horizon_m;
  return { nodes, ...(horizon !== undefined ? { horizon_m: horizon } : {}) };
}
export function parseNodesMap(value: unknown): Pick<Plan, "numbered" | "design_height_m"> {
  const r = z
    .object({
      n_numbered: z.number().int().min(0).catch(0),
      h_design: z.number().finite().optional().catch(undefined),
    })
    .parse(value);
  return {
    numbered: r.n_numbered,
    ...(r.h_design !== undefined ? { design_height_m: r.h_design } : {}),
  };
}
export const parseWhy = (value: unknown): Record<string, string> =>
  z.record(z.string(), z.string()).parse(value);

type Area = Feature<Polygon | MultiPolygon>;
export interface Zone {
  positions: [number, number][][];
  names: string[];
}
export interface ProtectionZones {
  tier1: Zone[];
  tier2: Zone[];
}
export function siteCentre(site: SiteFeature): [number, number] | undefined {
  const ring = site.geometry.coordinates[0];
  if (!ring?.length) return;
  const points = ring.slice(0, -1).filter((p) => isNumber(p[0]) && isNumber(p[1]));
  if (!points.length) return;
  return [
    points.reduce((s, p) => s + (p[1] ?? 0), 0) / points.length,
    points.reduce((s, p) => s + (p[0] ?? 0), 0) / points.length,
  ];
}
const disc = (lat: number, lon: number, radius_m: number, steps = 48) =>
  circle([lon, lat], radius_m, { steps, units: "meters" });
function merge(discs: Feature<Polygon>[]): Area | undefined {
  if (!discs.length) return;
  if (discs.length === 1) return discs[0];
  const merged = union(featureCollection(discs));
  // about 30 m: invisible at the zooms the console is used at, and far fewer points to draw
  return merged ? simplify(merged, { tolerance: 0.0003, highQuality: false }) : undefined;
}
// One entry per separate outline, with [lat, lon] rings ready for Leaflet.
function parts(shape: Area | undefined): Polygon["coordinates"][] {
  if (!shape) return [];
  return shape.geometry.type === "Polygon"
    ? [shape.geometry.coordinates]
    : shape.geometry.coordinates;
}
const toLeaflet = (rings: Polygon["coordinates"]) =>
  rings.map((r) => r.map((p) => [p[1] ?? 0, p[0] ?? 0] as [number, number]));

interface Ringed {
  name: string;
  centre: [number, number];
  ring: Feature<Polygon>;
}
function ringed(sites: Collection<SiteFeature>, tier: number): Ringed[] {
  return sites.features.flatMap((s) => {
    const c = siteCentre(s);
    const r = s.properties.ring_m;
    if (s.properties.tier !== tier || !c || !isNumber(r) || r <= 0) return [];
    return [{ name: s.properties.name ?? "—", centre: c, ring: disc(c[0], c[1], r, 64) }];
  });
}
function zones(shape: Area | undefined, members: Ringed[]): Zone[] {
  return parts(shape).map((coordinates) => ({
    positions: toLeaflet(coordinates),
    names: members
      .filter((m) =>
        booleanPointInPolygon([m.centre[1], m.centre[0]], { type: "Polygon", coordinates }),
      )
      .map((m) => m.name),
  }));
}
// Tier 1 rings merged into red outlines; Tier 2 rings merged into orange ones, minus those
// that lie almost entirely inside the Tier 1 area. Same rule as module_a/build.py.
export function protectionZones(sites: Collection<SiteFeature>): ProtectionZones {
  const t1 = ringed(sites, 1);
  const t2 = ringed(sites, 2);
  const red = merge(t1.map((s) => s.ring));
  const shown = t2.filter((s) => {
    if (!red) return true;
    const inside = intersect(featureCollection<Polygon | MultiPolygon>([s.ring, red]));
    return (inside ? area(inside) : 0) / area(s.ring) < HIDE_INSIDE;
  });
  return {
    tier1: zones(red, [...t1, ...t2.filter((s) => !shown.includes(s))]),
    tier2: zones(merge(shown.map((s) => s.ring)), shown),
  };
}
// Where at least one sensor hears a Shahed-class drone: discs of the measured horizon, merged.
// A node listed in `own` uses its own horizon (a buoy hears less far than a land node).
export function sensorReach(
  nodes: (Position & { node_id?: string })[],
  horizon_m: number | undefined,
  own: Record<string, number | undefined> = {},
): [number, number][][][] {
  const discs = nodes.filter(hasPosition).flatMap((n) => {
    const reach = (n.node_id !== undefined ? own[n.node_id] : undefined) ?? horizon_m;
    return isNumber(reach) && reach > 0 ? [disc(n.lat, n.lon, reach, reach < 1500 ? 24 : 48)] : [];
  });
  return parts(merge(discs)).map(toLeaflet);
}
