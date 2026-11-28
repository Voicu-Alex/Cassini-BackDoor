// The space layer: files written by the Copernicus / GPSJam pipeline of the main repository.
// Columns are defined in docs/CONTRACTS.md there ("C1 files"); nothing is recomputed here.
export const FORECAST_TARGETS = ["drone", "incident", "jammed", "jamming_spike"] as const;
export type ForecastTarget = (typeof FORECAST_TARGETS)[number];
export interface WatchCell {
  rank: number;
  target: string;
  method: string;
  h3: string;
  landmark: string;
  landmarkKm: number | undefined;
  hitRate: number | undefined;
  forecastWeek: string;
}
export interface Hotspot {
  rank: number;
  h3: string;
  landmark: string;
  score: number | undefined;
  incidents: number | undefined;
  dominantThreat: string;
  coverage: string;
}
export interface VesselObject {
  area: string;
  objectId: string;
  lat: number;
  lon: number;
  passes: number;
  lastSeen: string;
  lengthM: number | undefined;
  score: number | undefined;
  aisChecked: boolean;
  dark: boolean;
  persistent: boolean;
}
export interface SpaceData {
  watchlist: WatchCell[];
  hotspots: Hotspot[];
  vessels: VesselObject[];
}
export const NO_SPACE: SpaceData = { watchlist: [], hotspots: [], vessels: [] };
export function parseCsv(text: string, required: string[]): Record<string, string>[] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") {
      row.push(cell);
      cell = "";
    } else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(cell);
      cell = "";
      if (row.length > 1 || row[0] !== "") rows.push(row);
      row = [];
    } else cell += c;
  }
  if (cell !== "" || row.length) {
    row.push(cell);
    rows.push(row);
  }
  const header = rows[0] ?? [];
  const missing = required.filter((name) => !header.includes(name));
  if (missing.length) throw new Error(`missing column ${missing.join(", ")}`);
  return rows.slice(1).map((r) => Object.fromEntries(header.map((name, i) => [name, r[i] ?? ""])));
}
const num = (value: string | undefined) => {
  const n = value === undefined || value.trim() === "" ? NaN : Number(value);
  return Number.isFinite(n) ? n : undefined;
};
export function parseWatchlist(text: string): WatchCell[] {
  return parseCsv(text, ["rank", "target", "h3_res4"]).flatMap((r) => {
    const rank = num(r["rank"]);
    if (rank === undefined || !r["h3_res4"]) return [];
    return [
      {
        rank,
        target: r["target"] ?? "",
        method: r["method"] ?? "",
        h3: r["h3_res4"],
        landmark: r["nearest_landmark"] ?? "",
        landmarkKm: num(r["landmark_dist_km"]),
        hitRate: num(r["expected_hit_rate"]),
        forecastWeek: r["forecast_week_utc"] ?? "",
      },
    ];
  });
}
export function parseHotspots(text: string): Hotspot[] {
  return parseCsv(text, ["rank", "h3_res4"]).flatMap((r) => {
    const rank = num(r["rank"]);
    if (rank === undefined || !r["h3_res4"]) return [];
    return [
      {
        rank,
        h3: r["h3_res4"],
        landmark: r["nearest_landmark"] ?? "",
        score: num(r["hotspot_score"]),
        incidents: num(r["unique_incidents"]),
        dominantThreat: r["dominant_threat"] ?? "",
        coverage: r["coverage_class"] ?? "",
      },
    ];
  });
}
// One entry per object, not per detection: a ship seen on several passes has several rows.
export function parseVessels(text: string): VesselObject[] {
  const groups = new Map<string, Record<string, string>[]>();
  for (const r of parseCsv(text, ["target", "acq_utc", "lat", "lon", "object_id"])) {
    const key = `${r["target"]}#${r["object_id"]}`;
    groups.set(key, [...(groups.get(key) ?? []), r]);
  }
  return [...groups.values()].flatMap((rows) => {
    const last = [...rows].sort((a, b) => (a["acq_utc"] ?? "").localeCompare(b["acq_utc"] ?? ""))[
      rows.length - 1
    ];
    const lat = num(last?.["lat"]);
    const lon = num(last?.["lon"]);
    if (!last || lat === undefined || lon === undefined) return [];
    const checked = rows.every((r) => r["ais_checked"] === "True");
    return [
      {
        area: last["target"] ?? "",
        objectId: last["object_id"] ?? "",
        lat,
        lon,
        passes: rows.length,
        lastSeen: last["acq_utc"] ?? "",
        lengthM: num(last["length_m_est"]),
        score: num(last["score"]),
        aisChecked: checked,
        dark: checked && rows.every((r) => r["ais_matched"] === "False"),
        persistent: last["persistent"] === "True",
      },
    ];
  });
}
export async function loadText<T>(
  path: string,
  parse: (text: string) => T,
  signal: AbortSignal,
): Promise<T> {
  try {
    const response = await fetch(path, { signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return parse(await response.text());
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error(`${path}: ${error instanceof Error ? error.message : "Invalid data"}`);
  }
}
