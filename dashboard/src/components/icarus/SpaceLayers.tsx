import { memo } from "react";
import { col } from "@/lib/mapColors";
import { CircleMarker, Pane, Polygon, Tooltip } from "react-leaflet";
import { cellToBoundary, isValidCell } from "h3-js";
import type { SpaceData } from "@/lib/space";
const hexagon = (cell: string) =>
  isValidCell(cell) ? (cellToBoundary(cell) as [number, number][]) : undefined;
const percent = (value: number | undefined) =>
  value === undefined ? "—" : `${Math.round(value * 100)}%`;
const words = (value: string) => (value ? value.replaceAll("_", " ") : "—");
// Rank bands are the ones the forecast was scored on (1–5, 6–10, 11–20).
const bandOpacity = (rank: number) => (rank <= 5 ? 0.34 : rank <= 10 ? 0.2 : 0.1);
// Drawn under the sites and tracks; static, so it renders only when a toggle changes.
function SpaceLayers({
  space,
  watchlist,
  hotspots,
  vessels,
  target,
}: {
  space: SpaceData;
  watchlist: boolean;
  hotspots: boolean;
  vessels: boolean;
  target: string;
}) {
  return (
    <Pane name="space" style={{ zIndex: 350 }}>
      {watchlist &&
        space.watchlist
          .filter((c) => c.target === target)
          .map((c) => {
            const ring = hexagon(c.h3);
            return (
              ring && (
                <Polygon
                  key={`watch-${c.target}-${c.h3}`}
                  positions={ring}
                  pathOptions={{
                    color: col("--space"),
                    weight: 1,
                    fillColor: col("--space"),
                    fillOpacity: bandOpacity(c.rank),
                  }}
                >
                  <Tooltip sticky>
                    Watchlist · {words(c.target)} · rank {c.rank} of 20
                    <br />
                    Near {c.landmark || "—"}
                    {c.landmarkKm !== undefined ? ` (${c.landmarkKm} km)` : ""}
                    <br />
                    Week {c.forecastWeek || "—"}
                    <br />
                    Cells in this rank band had the event in {percent(c.hitRate)} of test weeks
                    <br />
                    Method: {words(c.method)} · a ranking, not a probability
                  </Tooltip>
                </Polygon>
              )
            );
          })}
      {hotspots &&
        space.hotspots.map((c) => {
          const ring = hexagon(c.h3);
          return (
            ring && (
              <Polygon
                key={`hot-${c.h3}`}
                positions={ring}
                pathOptions={{
                  color: col("--map-ink"),
                  weight: 1.5,
                  dashArray: "6 5",
                  fillOpacity: 0.04,
                }}
              >
                <Tooltip sticky>
                  One-year hotspot · rank {c.rank} of 20 · score {c.score ?? "—"}
                  <br />
                  Near {c.landmark || "—"} · {c.incidents ?? "—"} incidents
                  <br />
                  Dominant threat: {words(c.dominantThreat)}
                  <br />
                  GNSS data coverage: {words(c.coverage)}
                </Tooltip>
              </Polygon>
            )
          );
        })}
      {vessels &&
        space.vessels.map((v) => (
          <CircleMarker
            key={`vessel-${v.area}-${v.objectId}`}
            center={[v.lat, v.lon]}
            radius={5}
            pathOptions={{
              color: col("--map-ink"),
              weight: 1.5,
              dashArray: v.persistent ? "2 3" : undefined,
              fillColor: col("--map-ink"),
              fillOpacity: v.dark ? 0.85 : 0,
            }}
          >
            <Tooltip>
              Sentinel-1 radar detection · {v.area || "—"}
              <br />
              {v.dark ? "No AIS match" : v.aisChecked ? "AIS matched" : "AIS not checked"}
              {v.persistent ? " · same spot all week (moored ship or fixed structure)" : ""}
              <br />
              Seen on {v.passes} {v.passes === 1 ? "pass" : "passes"} · last {v.lastSeen || "—"}
              <br />
              Length ≈ {v.lengthM ?? "—"} m · detector score {v.score ?? "—"}
            </Tooltip>
          </CircleMarker>
        ))}
    </Pane>
  );
}
export default memo(SpaceLayers);
