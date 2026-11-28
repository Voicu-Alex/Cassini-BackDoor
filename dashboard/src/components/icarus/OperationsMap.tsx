import { trackKind } from "@/lib/kind";
import { Fragment, memo, useEffect, useMemo, useRef, type ReactNode } from "react";
import {
  Circle,
  CircleMarker,
  MapContainer,
  Marker,
  Pane,
  Polygon,
  Polyline,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import { col } from "@/lib/mapColors";
import L from "leaflet";
import { Crosshair, Minus, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import SpaceLayers from "@/components/icarus/SpaceLayers";
import type { SpaceData } from "@/lib/space";
import { BORDER, protectionZones, sensorReach, siteCentre, type Plan } from "@/lib/plan";
import {
  hasPosition,
  isNumber,
  type Collection,
  type Picture,
  type SiteFeature,
  type SettlementFeature,
  type Truth,
  type Zones,
} from "@/lib/types";
export interface Layers {
  sites: boolean;
  tier3: boolean;
  nodes: boolean;
  interference: boolean;
  tracks: boolean;
  prediction: boolean;
  allPredictions: boolean;
  settlements: boolean;
  truth: boolean;
  zones: boolean;
  reach: boolean;
  protection: boolean;
  tier1Fill: boolean;
  satellite: boolean;
  placeNames: boolean;
  watchlist: boolean;
  hotspots: boolean;
  vessels: boolean;
}
interface Props {
  picture: Picture;
  sites: Collection<SiteFeature>;
  settlements: Collection<SettlementFeature>;
  truth: Truth[];
  space: SpaceData;
  zones: Zones;
  plan: Plan;
  focusSiteId: string | undefined;
  forecastTarget: string;
  layers: Layers;
  selected: string | null;
  onSelect: (id: string) => void;
  time: number;
}
const centre = siteCentre;
const TIER_VAR = ["--site-one", "--site-two", "--site-three"];
const tierColor = (tier: number | undefined) => col(TIER_VAR[(tier ?? 3) - 1] ?? "--site-three");
const zoneNames = (names: string[]) =>
  names.slice(0, 6).join(", ") + (names.length > 6 ? ` and ${names.length - 6} more` : "");
// Module A's picture: where the sensors hear, the merged protection zones and the border.
const PlanLayers = memo(function PlanLayers({
  sites,
  nodes,
  horizon,
  planNodes,
  reach,
  protection,
  tier1Fill,
}: {
  sites: Collection<SiteFeature>;
  nodes: Picture["nodes"];
  horizon: number | undefined;
  planNodes: Plan["nodes"];
  reach: boolean;
  protection: boolean;
  tier1Fill: boolean;
}) {
  // The node list is rebuilt every second with the same positions; merging 199 discs is
  // slow, so it is redone only when a position really changes.
  const where = nodes.map((n) => `${n.lat},${n.lon}`).join(";");
  const heard = useMemo(
    () =>
      reach
        ? sensorReach(
            nodes,
            horizon,
            Object.fromEntries(Object.entries(planNodes).map(([id, n]) => [id, n.horizon_m])),
          )
        : [],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [reach, where, horizon, planNodes],
  );
  const zones = useMemo(
    () => (protection || tier1Fill ? protectionZones(sites) : { tier1: [], tier2: [] }),
    [protection, tier1Fill, sites],
  );
  const outline = (tier: 1 | 2) =>
    zones[tier === 1 ? "tier1" : "tier2"].map((z, i) => (
      <Polygon
        key={`${tier}-${i}`}
        positions={z.positions}
        pathOptions={{ color: tierColor(tier), weight: 2, fill: false }}
      >
        <Tooltip sticky>
          Tier {tier} zone: {z.names.length} sites
          <br />
          {zoneNames(z.names)}
        </Tooltip>
      </Polygon>
    ));
  return (
    <Pane name="plan" style={{ zIndex: 340 }}>
      {heard.length > 0 && (
        <Polygon
          positions={heard}
          interactive={false}
          pathOptions={{
            color: col("--sensor"),
            weight: 1,
            fillColor: col("--sensor"),
            fillOpacity: 0.25,
          }}
        />
      )}
      {tier1Fill &&
        zones.tier1.map((z, i) => (
          <Polygon
            key={`fill-${i}`}
            positions={z.positions}
            interactive={false}
            pathOptions={{ stroke: false, fillColor: tierColor(1), fillOpacity: 0.15 }}
          />
        ))}
      {protection && outline(2)}
      {protection && outline(1)}
      <Polyline positions={BORDER} pathOptions={{ color: "#000", weight: 2, dashArray: "4 4" }}>
        <Tooltip sticky>RO-UA border (approx.)</Tooltip>
      </Polyline>
    </Pane>
  );
});
// Sites with a recent incident nearby: an amber ring on the site centre.
const ZonesLayer = memo(function ZonesLayer({ zones }: { zones: Zones }) {
  return (
    <>
      {zones.zones.map((z, i) => (
        <CircleMarker
          key={z.site_id ?? i}
          center={[z.lat, z.lon]}
          radius={11}
          pathOptions={{ color: "#000", weight: 2, dashArray: "3 3", fill: false }}
        >
          <Tooltip>
            Zone of interest: {z.name ?? "—"} · Tier {z.tier ?? "—"}
            <br />
            {z.incidents_window ?? "—"} incident{z.incidents_window === 1 ? "" : "s"} within 15 km
            {zones.window_start_utc && zones.window_end_utc
              ? ` (${zones.window_start_utc} to ${zones.window_end_utc})`
              : ""}
            <br />
            Latest {z.last_incident_utc ?? "—"} · nearest {z.nearest_km ?? "—"} km away
          </Tooltip>
        </CircleMarker>
      ))}
    </>
  );
});
function MapBehavior({
  picture,
  selected,
  focus,
}: Pick<Props, "picture" | "selected"> & { focus: [number, number] | undefined }) {
  const map = useMap();
  const fitted = useRef(false);
  const focused = useRef("");
  // Start on the site the recording is about; the nodes cover all of Dobrogea.
  useEffect(() => {
    const key = focus ? focus.join(",") : "";
    if (!focus || focused.current === key) return;
    map.setView(focus, 11, { animate: false });
    focused.current = key;
    fitted.current = true;
  }, [map, focus]);
  const lastSelected = useRef<string | null>(null);
  useEffect(() => {
    if (fitted.current) return;
    const positions = picture.nodes
      .filter(hasPosition)
      .map((n) => [n.lat, n.lon] as [number, number]);
    if (!positions.length) return;
    map.fitBounds(L.latLngBounds(positions).pad(0.6), { animate: false, maxZoom: 11 });
    fitted.current = true;
  }, [map, picture.nodes]);
  useEffect(() => {
    if (selected === lastSelected.current) return;
    const track = picture.tracks.find((t) => t.message.track_id === selected);
    if (!hasPosition(track?.message.state)) return;
    map.panTo([track.message.state.lat, track.message.state.lon]);
    lastSelected.current = selected;
  }, [map, picture.tracks, selected]);
  const fit = () => {
    const positions = picture.nodes
      .filter(hasPosition)
      .map((n) => [n.lat, n.lon] as [number, number]);
    if (positions.length) map.fitBounds(L.latLngBounds(positions).pad(0.6));
  };
  return (
    <div className="map-toolbar">
      <Button
        variant="map"
        size="icon"
        title="Zoom in"
        aria-label="Zoom in"
        onClick={() => map.zoomIn()}
      >
        <Plus />
      </Button>
      <Button
        variant="map"
        size="icon"
        title="Zoom out"
        aria-label="Zoom out"
        onClick={() => map.zoomOut()}
      >
        <Minus />
      </Button>
      <Button
        variant="map"
        size="icon"
        title="Fit sensor nodes"
        aria-label="Fit sensor nodes"
        onClick={fit}
      >
        <Crosshair />
      </Button>
    </div>
  );
}
const safeRadius = (r: unknown) => (isNumber(r) && r >= 0 ? r : undefined);
// Sites are static: drawn again only when the file, the tier toggle or the highlight changes.
const SitesLayer = memo(function SitesLayer({
  sites,
  tier3,
  highlightedId,
  why,
}: {
  sites: Collection<SiteFeature>;
  why: Record<string, string>;
  tier3: boolean;
  highlightedId: string | undefined;
}) {
  return (
    <>
      {sites.features
        .filter((s) => tier3 || s.properties.tier !== 3)
        .map((site, i) => {
          const p = site.properties;
          const c = centre(site);
          const color = tierColor(p.tier);
          // A tier that changes between Monte Carlo runs gets a dashed outline, as in map.html.
          const robust = !isNumber(p.p_tier1) || p.p_tier1 > 0.9 || p.p_tier1 < 0.1;
          const highlighted = p.site_id !== undefined && p.site_id === highlightedId;
          const positions = site.geometry.coordinates.map((r) =>
            r
              .filter((v) => isNumber(v[0]) && isNumber(v[1]))
              .map((v) => [v[1] ?? 0, v[0] ?? 0] as [number, number]),
          );
          const label = (
            <>
              <b>{p.name ?? "—"}</b> ({p.site_id ?? "—"})
              <br />
              {p.category?.replaceAll("_", " ") ?? "—"} · <b>Tier {p.tier ?? "—"}</b> · score{" "}
              {p.score ?? "—"}
              <br />
              Why: {(p.site_id && why[p.site_id]) || "—"}
              <br />
              Tier 1 in {isNumber(p.p_tier1) ? `${Math.round(p.p_tier1 * 100)} %` : "—"} of runs ·
              rank {p.rank_p05 ?? "—"}-{p.rank_p95 ?? "—"}
            </>
          );
          return (
            <Fragment key={p.site_id ?? i}>
              <Polygon
                positions={positions}
                pathOptions={{
                  color,
                  fillColor: color,
                  weight: p.tier === 1 ? 3 : p.tier === 2 ? 2 : 1,
                  fillOpacity: p.tier === 3 ? 0.2 : robust ? 0.7 : 0.25,
                  ...(robust ? {} : { dashArray: "6 4" }),
                }}
              >
                <Tooltip sticky>{label}</Tooltip>
              </Polygon>
              {highlighted && c && safeRadius(p.ring_m) !== undefined && (
                <Circle
                  center={c}
                  radius={p.ring_m ?? 0}
                  interactive={false}
                  pathOptions={{ color: col("--alert"), weight: 3, fillOpacity: 0.08 }}
                >
                  <Tooltip permanent direction="bottom" className="map-label">
                    {p.name ?? "—"} · T{p.tier ?? "—"}
                  </Tooltip>
                </Circle>
              )}
            </Fragment>
          );
        })}
    </>
  );
});
// Each sensor is a small face drawn on the canvas: smiling while it hears nothing,
// angry and red while it hears a drone. The rim carries GNSS health.
type Mood = "calm" | "alarmed";
type FaceOptions = L.CircleMarkerOptions & { mood: Mood; ink: string };
type FaceLayer = L.CircleMarker & { options: FaceOptions };
type FaceInternals = FaceLayer & {
  _renderer: {
    _ctx?: CanvasRenderingContext2D;
    _drawing?: boolean;
    _updateCircle(layer: unknown): void;
  };
  _point: L.Point;
  _radius: number;
  _empty(): boolean;
};
const FaceMarker = (
  L.CircleMarker as unknown as {
    extend(proto: object): new (at: L.LatLngExpression, options: FaceOptions) => FaceLayer;
  }
).extend({
  _updatePath(this: FaceInternals) {
    const renderer = this._renderer;
    renderer._updateCircle(this);
    const ctx = renderer._ctx;
    if (!ctx || !renderer._drawing || this._empty()) return;
    const { x, y } = this._point;
    const r = this._radius;
    const calm = this.options.mood === "calm";
    const ink = calm ? "#7a4612" : "#4a0d0a";
    ctx.save();
    ctx.globalAlpha = 1;
    // a soft lit ball: yellow when quiet, red when it hears a drone
    const ball = ctx.createRadialGradient(x - r * 0.25, y - r * 0.4, r * 0.1, x, y, r);
    const stops = calm ? ["#fff4a8", "#ffd23a", "#f0961a"] : ["#ffa48c", "#ea3f2c", "#a31414"];
    ball.addColorStop(0, stops[0]!);
    ball.addColorStop(0.5, stops[1]!);
    ball.addColorStop(1, stops[2]!);
    ctx.beginPath();
    ctx.arc(x, y, Math.max(1, r - 0.6), 0, Math.PI * 2);
    ctx.fillStyle = ball;
    ctx.fill();
    ctx.fillStyle = ctx.strokeStyle = ink;
    ctx.lineCap = "round";
    ctx.lineWidth = Math.max(1.1, r * 0.16);
    if (calm) {
      if (r >= 7) {
        ctx.fillStyle = "rgba(255, 96, 60, 0.32)";
        for (const side of [-1, 1]) {
          ctx.beginPath();
          ctx.arc(x + side * r * 0.62, y + r * 0.2, r * 0.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      // closed, smiling eyes and a wide smile
      for (const side of [-1, 1]) {
        ctx.beginPath();
        ctx.arc(x + side * r * 0.36, y - r * 0.06, r * 0.2, Math.PI * 1.08, Math.PI * 1.92);
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(x, y + r * 0.06, r * 0.52, Math.PI * 0.14, Math.PI * 0.86);
      ctx.stroke();
    } else {
      // oval eyes under brows that slope down to the middle, and a short frown
      ctx.fillStyle = ink;
      for (const side of [-1, 1]) {
        ctx.beginPath();
        ctx.ellipse(x + side * r * 0.34, y + r * 0.02, r * 0.12, r * 0.17, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(x + side * r * 0.66, y - r * 0.42);
        ctx.quadraticCurveTo(x + side * r * 0.36, y - r * 0.5, x + side * r * 0.14, y - r * 0.2);
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(x, y + r * 0.78, r * 0.3, Math.PI * 1.14, Math.PI * 1.86);
      ctx.stroke();
    }
    ctx.restore();
  },
});
// Faces shrink when the map is zoomed out so 199 of them do not pile up.
function faceRadius(zoom: number, mood: Mood): number {
  const base = zoom >= 12 ? 10 : zoom >= 11 ? 8.5 : zoom >= 10 ? 7 : 5.5;
  return mood === "alarmed" ? base + 2 : base;
}
const MOUNTS: Record<string, string> = {
  moored_buoy: "moored buoy",
  platform: "platform deck",
  subsea_template: "subsea template",
};
const escapeHtml = (text: string) =>
  text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

const SensorsLayer = memo(
  function SensorsLayer({ nodes, plan }: { nodes: Picture["nodes"]; plan: Plan }) {
    const map = useMap();
    const group = useRef<L.LayerGroup | null>(null);
    const faces = useRef(new Map<string, FaceLayer>());
    useEffect(() => {
      if (!map.getPane("sensors")) map.createPane("sensors").style.zIndex = "450";
      const layer = L.layerGroup().addTo(map);
      const known = faces.current;
      group.current = layer;
      const onZoom = () =>
        known.forEach((face) => face.setRadius(faceRadius(map.getZoom(), face.options.mood)));
      map.on("zoomend", onZoom);
      return () => {
        map.off("zoomend", onZoom);
        layer.remove();
        known.clear();
        group.current = null;
      };
    }, [map]);
    useEffect(() => {
      const layer = group.current;
      if (!layer) return;
      const seen = new Set<string>();
      for (const n of nodes) {
        if (!hasPosition(n)) continue;
        seen.add(n.node_id);
        const planned = plan.nodes[n.node_id];
        const role = n.role ?? planned?.role;
        const mood: Mood = n.hearing ? "alarmed" : "calm";
        const bad = n.health !== undefined && n.health !== "ok";
        const rim =
          n.health === "degraded"
            ? col("--warning")
            : bad
              ? col("--alert")
              : mood === "alarmed"
                ? "#7d1010"
                : "#b9690f";
        const style: FaceOptions = {
          pane: "sensors",
          mood,
          ink: "",
          radius: faceRadius(map.getZoom(), mood),
          color: rim,
          weight: bad ? 2.5 : 1,
          fillColor: mood === "alarmed" ? "#ea3f2c" : "#ffd23a",
          fillOpacity: 1,
        };
        const hears = planned
          ? `<br>covers: ${escapeHtml(planned.hears.slice(0, 8).join(", ") || "—")}${planned.hears.length > 8 ? " ..." : ""}`
          : "";
        const tip =
          `<b>${escapeHtml(n.node_id)}</b>${role ? ` (${escapeHtml(role.replaceAll("_", " "))})` : ""}` +
          `${planned?.mount ? `, on a ${escapeHtml(MOUNTS[planned.mount] ?? planned.mount)}` : ""} | ` +
          `${n.hearing ? "hearing a drone" : "hears nothing"} | mic ${n.alt_m ?? "—"} m above sea | ` +
          `GNSS ${escapeHtml(n.health?.replaceAll("_", " ") ?? "—")}${hears}`;
        let face = faces.current.get(n.node_id);
        if (!face) {
          face = new FaceMarker([n.lat, n.lon], style);
          face.bindTooltip(tip, { direction: "bottom", offset: [0, 8] });
          layer.addLayer(face);
          faces.current.set(n.node_id, face);
        } else {
          face.setStyle(style);
          face.setRadius(style.radius ?? 7);
          face.setTooltipContent(tip);
        }
      }
      faces.current.forEach((face, id) => {
        if (seen.has(id)) return;
        layer.removeLayer(face);
        faces.current.delete(id);
      });
    }, [map, nodes, plan]);
    return null;
  },
  (a, b) =>
    a.plan === b.plan &&
    a.nodes.length === b.nodes.length &&
    a.nodes.every((n, i) => {
      const o = b.nodes[i];
      return n.node_id === o?.node_id && n.health === o.health && !!n.hearing === !!o.hearing;
    }),
);
// Static layers are drawn on canvases. What changes every second (tracks, predictions,
// halos) goes to one small SVG layer above them, so a moving drone never repaints the sites.
function LivePane({ children }: { children: (renderer: L.Renderer) => ReactNode }) {
  const map = useMap();
  const renderer = useMemo(() => {
    if (!map.getPane("live")) map.createPane("live").style.zIndex = "460";
    return L.svg({ pane: "live", padding: 0.5 });
  }, [map]);
  return <>{children(renderer)}</>;
}
function OperationsMap({
  picture,
  sites,
  settlements,
  truth,
  space,
  zones,
  plan,
  focusSiteId,
  forecastTarget,
  layers,
  selected,
  onSelect,
  time,
}: Props) {
  const focusSite = sites.features.find((s) => s.properties.site_id === focusSiteId);
  const focus = focusSite ? centre(focusSite) : undefined;
  const selectedTrack = picture.tracks.find((t) => t.message.track_id === selected);
  const topThreat = selectedTrack?.primary;
  const topSite = sites.features.find((s) => s.properties.site_id === topThreat?.site_id);
  const topCentre = topSite ? centre(topSite) : undefined;
  return (
    <MapContainer
      center={[45.3, 28.72]}
      zoom={10}
      zoomControl={false}
      preferCanvas
      className="map-canvas"
      attributionControl
    >
      <TileLayer
        key={layers.satellite ? "satellite" : "gray"}
        url={`https://server.arcgisonline.com/ArcGIS/rest/services/${layers.satellite ? "World_Imagery" : "Canvas/World_Light_Gray_Base"}/MapServer/tile/{z}/{y}/{x}`}
        maxZoom={layers.satellite ? 18 : 16}
        attribution="© Esri · © OpenStreetMap contributors · Copernicus"
      />
      {layers.placeNames && (
        <TileLayer
          url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}"
          maxZoom={16}
          zIndex={2}
        />
      )}
      <MapBehavior picture={picture} selected={selected} focus={focus} />
      <PlanLayers
        sites={sites}
        nodes={picture.nodes}
        horizon={plan.horizon_m}
        planNodes={plan.nodes}
        reach={layers.reach && layers.nodes}
        protection={layers.protection}
        tier1Fill={layers.tier1Fill}
      />
      {layers.sites && layers.zones && <ZonesLayer zones={zones} />}
      <SpaceLayers
        space={space}
        watchlist={layers.watchlist}
        hotspots={layers.hotspots}
        vessels={layers.vessels}
        target={forecastTarget}
      />
      {layers.sites && (
        <SitesLayer
          sites={sites}
          why={plan.why}
          tier3={layers.tier3}
          highlightedId={topThreat?.site_id}
        />
      )}
      <LivePane>
        {(live) => (
          <>
            {layers.interference &&
              picture.nodes
                .filter((n) => hasPosition(n) && n.health !== undefined && n.health !== "ok")
                .map(
                  (n) =>
                    hasPosition(n) && (
                      <CircleMarker
                        renderer={live}
                        key={`halo-${n.node_id}`}
                        center={[n.lat, n.lon]}
                        radius={16}
                        pathOptions={{
                          color: col("--alert"),
                          weight: 1,
                          fillColor: col("--alert"),
                          fillOpacity: 0.18,
                        }}
                      />
                    ),
                )}
            {layers.nodes && <SensorsLayer nodes={picture.nodes} plan={plan} />}
            {layers.nodes &&
              picture.nodes.map(
                (n) =>
                  n.hearing &&
                  hasPosition(n) && (
                    <Marker
                      key={`hearing-${n.node_id}`}
                      position={[n.lat, n.lon]}
                      interactive={false}
                      icon={L.divIcon({
                        className: "sensor-icon",
                        html: `<div class="node-hearing ${n.health ?? "unknown"}"></div>`,
                        iconSize: [12, 12],
                        iconAnchor: [6, 6],
                      })}
                    />
                  ),
              )}
            {layers.tracks &&
              picture.tracks.map(({ message: m, trail, stale }) => {
                if (!hasPosition(m.state)) return null;
                const active = m.track_id === selected;
                const color = stale
                  ? col("--track-unknown")
                  : m.payload_status === "armed_or_loaded"
                    ? col("--alert")
                    : m.payload_status === "unloaded_or_decoy"
                      ? col("--warning")
                      : col("--track-unknown");
                const angle = isNumber(m.state.heading_deg) ? m.state.heading_deg : 0;
                return (
                  <Fragment key={m.track_id}>
                    <Polyline
                      renderer={live}
                      positions={trail
                        .filter(hasPosition)
                        .map((p) => [p.lat, p.lon] as [number, number])}
                      pathOptions={{ color, weight: 2, opacity: stale ? 0.35 : 0.7 }}
                    />
                    <Marker
                      position={[m.state.lat, m.state.lon]}
                      eventHandlers={{ click: () => onSelect(m.track_id) }}
                      icon={L.divIcon({
                        className: "track-icon",
                        html: `<div class="track-arrow ${m.payload_status ?? "unknown"} ${stale ? "stale" : ""} ${active ? "selected" : ""}"><svg viewBox="0 0 28 28" style="transform:rotate(${angle}deg)"><path d="M14 3 L24 24 L14 19 L4 24 Z"/></svg></div>`,
                        iconSize: active ? [36, 36] : [28, 28],
                        iconAnchor: active ? [18, 18] : [14, 14],
                      })}
                    >
                      <Tooltip permanent direction="right" offset={[14, 0]} className="map-label">
                        {m.track_id}
                        <span className="map-label-kind"> · {trackKind(m).short}</span>
                      </Tooltip>
                    </Marker>
                  </Fragment>
                );
              })}
            {layers.prediction &&
              picture.tracks
                .filter((t) => layers.allPredictions || t.message.track_id === selected)
                .map(({ message: m }) => {
                  if (!hasPosition(m.state)) return null;
                  const predictions = (m.prediction ?? []).filter(hasPosition);
                  const color =
                    m.payload_status === "armed_or_loaded" ? col("--alert") : col("--prediction");
                  return (
                    <Fragment key={`prediction-${m.track_id}`}>
                      <Polyline
                        renderer={live}
                        positions={[
                          [m.state.lat, m.state.lon],
                          ...predictions.map((p) => [p.lat, p.lon] as [number, number]),
                        ]}
                        pathOptions={{ color, weight: 1.5, dashArray: "5 7", opacity: 0.7 }}
                      />
                      {predictions.map(
                        (p, i) =>
                          safeRadius(p.radius90_m) !== undefined && (
                            <Circle
                              renderer={live}
                              key={i}
                              center={[p.lat, p.lon]}
                              radius={p.radius90_m ?? 0}
                              pathOptions={{
                                color,
                                weight: 1,
                                fillOpacity: 0.055,
                                dashArray: "4 4",
                              }}
                            >
                              <Tooltip
                                permanent
                                direction="bottom"
                                className="map-label prediction-label"
                              >
                                {isNumber(p.dt_s) ? `+${p.dt_s / 60} min` : "—"}
                              </Tooltip>
                            </Circle>
                          ),
                      )}
                    </Fragment>
                  );
                })}
            {layers.prediction && hasPosition(selectedTrack?.message.state) && topCentre && (
              <Polyline
                renderer={live}
                positions={[
                  [selectedTrack.message.state.lat, selectedTrack.message.state.lon],
                  topCentre,
                ]}
                pathOptions={{
                  color: col("--site-one"),
                  weight: 1,
                  dashArray: "2 5",
                  opacity: 0.7,
                }}
              />
            )}
            {layers.settlements &&
              settlements.features.map((s, i) => {
                const [lon, lat] = s.geometry.coordinates;
                return (
                  isNumber(lat) &&
                  isNumber(lon) && (
                    <Circle
                      renderer={live}
                      key={i}
                      center={[lat, lon]}
                      radius={
                        isNumber(s.properties.spillover_score)
                          ? Math.max(0, s.properties.spillover_score) * 30
                          : 0
                      }
                      pathOptions={{ color: col("--spillover"), weight: 2, fillOpacity: 0.2 }}
                    >
                      <Tooltip>
                        {s.properties.name ?? "—"} · {s.properties.place ?? "—"}
                        <br />
                        Spillover: {s.properties.spillover_score ?? "—"}
                        <br />
                        Population (1 km): {s.properties.pop_1km ?? "—"}
                        <br />
                        Border: {s.properties.border_km ?? "—"} km
                      </Tooltip>
                    </Circle>
                  )
                );
              })}
            {layers.truth &&
              truth.map((t, i) => (
                <Polyline
                  renderer={live}
                  key={i}
                  positions={(t.path ?? [])
                    .filter((p) => hasPosition(p) && (!p.t_utc || Date.parse(p.t_utc) <= time))
                    .filter(hasPosition)
                    .map((p) => [p.lat, p.lon] as [number, number])}
                  pathOptions={{
                    color: col("--map-ink"),
                    weight: 1,
                    dashArray: "1 5",
                    opacity: 0.65,
                  }}
                >
                  <Tooltip>{t.label ?? "—"}</Tooltip>
                </Polyline>
              ))}
          </>
        )}
      </LivePane>
    </MapContainer>
  );
}
export default memo(OperationsMap);
