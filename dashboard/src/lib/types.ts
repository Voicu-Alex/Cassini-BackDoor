export type Health = "ok" | "degraded" | "suspected_jamming" | "suspected_spoofing";
export type Payload = "armed_or_loaded" | "unloaded_or_decoy" | "unknown";
export type Classification =
  | "drone_fixed_wing"
  | "drone_multirotor"
  | "aircraft_helicopter"
  | "vehicle_road"
  | "background_wind";
export interface Position {
  lat?: number;
  lon?: number;
  alt_m?: number;
  hpe_m?: number;
}
export interface Node extends Position {
  node_id: string;
  role?: string;
}
export interface Detection {
  msg_type: "detection";
  node_id: string;
  t_utc: string;
  sensor?: string;
  time_source?: string;
  node_pos?: Position;
  gnss_status?: {
    fix?: string;
    sbas_egnos?: boolean;
    galileo_sats?: number;
    osnma?: string;
    health?: Health;
  };
  class?: Classification;
  class_conf?: number;
  bearing_deg?: number;
  bearing_sigma_deg?: number;
  elevation_deg?: number;
  extra?: { payload_assessment?: { status?: Payload; confidence?: number } };
}
export interface Prediction extends Position {
  dt_s?: number;
  radius90_m?: number;
}
export interface Threat {
  site_id?: string;
  p_target?: number;
  p_reach_10min?: number;
  eta_s?: number;
  tier?: number;
}
export interface Track {
  msg_type: "track";
  track_id: string;
  t_utc: string;
  state?: Position & { speed_mps?: number; heading_deg?: number };
  cov_m?: number[][];
  class?: Classification;
  p_real?: number;
  payload_status?: Payload;
  payload_conf?: number;
  confirmations?: string[];
  // when a node last heard this drone; later messages are the tracker coasting
  last_heard_utc?: string;
  prediction?: Prediction[];
  threatened_sites?: Threat[];
}
export type Message = Detection | Track;
export interface Truth {
  label?: string;
  kind?: string;
  armed?: boolean;
  target_site?: string;
  path?: (Position & { t_utc?: string })[];
}
export interface Replay {
  meta: {
    synthetic?: boolean;
    note?: string;
    t_start: string;
    t_end: string;
    demo_site?: string;
    jammed_nodes?: string[];
  };
  nodes: Node[];
  truth: Truth[];
  messages: Message[];
}
export interface SiteProperties {
  site_id?: string;
  name?: string;
  category?: string;
  score?: number;
  tier?: number;
  rank_p05?: number;
  rank_p95?: number;
  p_tier1?: number;
  ring_m?: number;
}
export interface SettlementProperties {
  name?: string;
  place?: string;
  pop_1km?: number;
  spillover_score?: number;
  border_km?: number;
}
// A site with a recent incident nearby (zones_of_interest.geojson from Module A).
export interface ZoneOfInterest {
  site_id?: string;
  name?: string;
  tier?: number;
  incidents_window?: number;
  last_incident_utc?: string;
  nearest_km?: number;
  lat: number;
  lon: number;
}
export interface Zones {
  window_start_utc?: string;
  window_end_utc?: string;
  zones: ZoneOfInterest[];
}
export interface SiteFeature {
  type: "Feature";
  geometry: { type: "Polygon"; coordinates: number[][][] };
  properties: SiteProperties;
}
export interface SettlementFeature {
  type: "Feature";
  geometry: { type: "Point"; coordinates: number[] };
  properties: SettlementProperties;
}
export interface Collection<T> {
  type: "FeatureCollection";
  features: T[];
}
export interface TrackState {
  message: Track;
  trail: Position[];
  stale: boolean;
  // Seconds since a sensor last heard the drone, when that is long enough for the position
  // to be a forecast only. The track still counts and still alerts until `expectedBy`.
  unheard_s?: number | undefined;
  // Until when a track nobody hears is believed: its forecast arrival, plus a margin.
  expectedBy?: number | undefined;
  heardAt?: number | undefined;
  // Seconds to the centre of the primary site at the time of `message`, flying straight at
  // the present speed; 0 after a possible impact.
  siteEta_s?: number | undefined;
  // An armed drone went silent inside a protection zone: shown where it was last heard.
  impact?: boolean | undefined;
  // What the track said when the drone was last heard, and the point of its path since
  // then that lies nearest the threatened site; `impact` falls back to these.
  anchor?: { primary: Threat | undefined; level: "Alert" | "Warning" | "Watch" } | undefined;
  nearest?: { message: Track; trailLength: number; distance: number } | undefined;
  // Level after the alert hold, and the site shown as most threatened (both from alertRules).
  level: "Alert" | "Warning" | "Watch";
  primary?: Threat | undefined;
  lastAlert?: number | undefined;
}
export interface NodeState extends Node {
  health?: Health | undefined;
  hearing: boolean;
  lastDetection?: Detection;
}
export interface Picture {
  tracks: TrackState[];
  nodes: NodeState[];
}
export function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}
export function hasPosition<T extends Position>(
  p: T | undefined,
): p is T & { lat: number; lon: number } {
  return (
    !!p && isNumber(p.lat) && isNumber(p.lon) && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180
  );
}
