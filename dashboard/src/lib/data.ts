import { z } from "zod";
import type { Collection, Message, Replay, SettlementFeature, SiteFeature, Zones } from "./types";
const num = z.number().finite().optional().catch(undefined);
const text = z.string().optional().catch(undefined);
const position = { lat: num, lon: num, alt_m: num, hpe_m: num };
const payload = z
  .enum(["armed_or_loaded", "unloaded_or_decoy", "unknown"])
  .optional()
  .catch(undefined);
const classification = z
  .enum([
    "drone_fixed_wing",
    "drone_multirotor",
    "aircraft_helicopter",
    "vehicle_road",
    "background_wind",
  ])
  .optional()
  .catch(undefined);
const timestamp = z.string().refine((t) => Number.isFinite(Date.parse(t)), "Invalid UTC timestamp");
const track = z.object({
  msg_type: z.literal("track"),
  track_id: z.string(),
  t_utc: timestamp,
  state: z
    .object({ ...position, speed_mps: num, heading_deg: num })
    .optional()
    .catch(undefined),
  cov_m: z.array(z.array(z.number())).optional().catch(undefined),
  class: classification,
  p_real: num,
  payload_status: payload,
  payload_conf: num,
  confirmations: z.array(z.string()).optional().catch(undefined),
  last_heard_utc: z.string().optional().catch(undefined),
  prediction: z
    .array(z.object({ ...position, dt_s: num, radius90_m: num }))
    .optional()
    .catch(undefined),
  threatened_sites: z
    .array(z.object({ site_id: text, p_target: num, p_reach_10min: num, eta_s: num, tier: num }))
    .optional()
    .catch(undefined),
});
const detection = z.object({
  msg_type: z.literal("detection"),
  node_id: z.string(),
  t_utc: timestamp,
  sensor: text,
  time_source: text,
  node_pos: z.object(position).optional().catch(undefined),
  gnss_status: z
    .object({
      fix: text,
      sbas_egnos: z.boolean().optional().catch(undefined),
      galileo_sats: num,
      osnma: text,
      health: z
        .enum(["ok", "degraded", "suspected_jamming", "suspected_spoofing"])
        .optional()
        .catch(undefined),
    })
    .optional()
    .catch(undefined),
  class: classification,
  class_conf: num,
  bearing_deg: num,
  bearing_sigma_deg: num,
  elevation_deg: num,
  extra: z
    .object({ payload_assessment: z.object({ status: payload, confidence: num }).optional() })
    .optional()
    .catch(undefined),
});
const messageSchema = z.discriminatedUnion("msg_type", [track, detection]);
// JSON roundtrip omits undefined optional keys, keeping the public types strict.
export function parseMessage(value: unknown): Message {
  return JSON.parse(JSON.stringify(messageSchema.parse(value))) as Message;
}
export function parseReplay(value: unknown): Replay {
  const schema = z.object({
    meta: z.object({
      synthetic: z.boolean().optional().catch(undefined),
      note: text,
      t_start: timestamp,
      t_end: timestamp,
      demo_site: text,
      jammed_nodes: z.array(z.string()).optional().catch(undefined),
    }),
    nodes: z.array(z.object({ node_id: z.string(), role: text, ...position })).default([]),
    truth: z
      .array(
        z.object({
          label: text,
          kind: text,
          armed: z.boolean().optional().catch(undefined),
          target_site: text,
          path: z
            .array(z.object({ ...position, t_utc: timestamp.optional() }))
            .optional()
            .catch(undefined),
        }),
      )
      .default([]),
    messages: z.array(messageSchema),
  });
  const result = schema.parse(value);
  if (Date.parse(result.meta.t_end) <= Date.parse(result.meta.t_start))
    throw new Error("meta.t_end must be after meta.t_start");
  return JSON.parse(JSON.stringify(result)) as Replay;
}
export function parseSites(value: unknown): Collection<SiteFeature> {
  const result = z
    .object({
      type: z.literal("FeatureCollection"),
      features: z.array(
        z.object({
          type: z.literal("Feature"),
          geometry: z.object({
            type: z.literal("Polygon"),
            coordinates: z.array(z.array(z.array(z.number().finite()).min(2)).min(4)).min(1),
          }),
          properties: z
            .object({
              site_id: text,
              name: text,
              category: text,
              score: num,
              tier: num,
              rank_p05: num,
              rank_p95: num,
              p_tier1: num,
              ring_m: num,
            })
            .nullish()
            .transform((p) => p ?? {}),
        }),
      ),
    })
    .parse(value);
  return JSON.parse(JSON.stringify(result)) as Collection<SiteFeature>;
}
export function parseSettlements(value: unknown): Collection<SettlementFeature> {
  const result = z
    .object({
      type: z.literal("FeatureCollection"),
      features: z.array(
        z.object({
          type: z.literal("Feature"),
          geometry: z.object({
            type: z.literal("Point"),
            coordinates: z.array(z.number().finite()).min(2),
          }),
          properties: z
            .object({ name: text, place: text, pop_1km: num, spillover_score: num, border_km: num })
            .nullish()
            .transform((p) => p ?? {}),
        }),
      ),
    })
    .parse(value);
  return JSON.parse(JSON.stringify(result)) as Collection<SettlementFeature>;
}
export function parseZones(value: unknown): Zones {
  const result = z
    .object({
      type: z.literal("FeatureCollection"),
      window_start_utc: text,
      window_end_utc: text,
      features: z.array(
        z.object({
          geometry: z.object({
            type: z.literal("Point"),
            coordinates: z.array(z.number().finite()).min(2),
          }),
          properties: z
            .object({
              site_id: text,
              name: text,
              tier: num,
              incidents_window: num,
              last_incident_utc: text,
              nearest_km: num,
            })
            .nullish()
            .transform((p) => p ?? {}),
        }),
      ),
    })
    .parse(value);
  return JSON.parse(
    JSON.stringify({
      window_start_utc: result.window_start_utc,
      window_end_utc: result.window_end_utc,
      zones: result.features.map((f) => ({
        ...f.properties,
        lon: f.geometry.coordinates[0],
        lat: f.geometry.coordinates[1],
      })),
    }),
  ) as Zones;
}
export async function loadFile<T>(
  path: string,
  parse: (v: unknown) => T,
  signal: AbortSignal,
): Promise<T> {
  try {
    const response = await fetch(path, { signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return parse(await response.json());
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error(`${path}: ${error instanceof Error ? error.message : "Invalid data"}`);
  }
}
