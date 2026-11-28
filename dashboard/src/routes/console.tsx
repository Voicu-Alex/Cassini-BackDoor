import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { ClientOnly, createFileRoute, Link } from "@tanstack/react-router";
import {
  Activity,
  ArrowRightToLine,
  Bell,
  BellOff,
  Share,
  SquarePlus,
  ChevronDown,
  Layers as LayersIcon,
  Pause,
  Play,
  Radar,
  Radio,
  Shield,
  TriangleAlert,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import TrackCard, { ALERT_ACTIONS, countdown } from "@/components/icarus/TrackCard";
import { siteEta } from "@/lib/state";
import { equallyThreatened } from "@/lib/alertRules";
import { nextJump } from "@/lib/jump";
import {
  alertNotices,
  broadcast,
  disableNotifications,
  enableNotifications,
  leadKey,
  needsHomeScreen,
  notify,
  notifyState,
  subscribePush,
  type NotifyState,
} from "@/lib/notify";
import type { Layers } from "@/components/icarus/OperationsMap";
import type { Truth } from "@/lib/types";
import { FORECAST_TARGETS, type ForecastTarget } from "@/lib/space";
import { SCENARIOS, useFeed, type ScenarioId } from "@/lib/feed";
const OperationsMap = lazy(() => import("@/components/icarus/OperationsMap"));
interface InstallOffer extends Event {
  prompt: () => Promise<unknown>;
}
type HintId = "scenario" | "layers" | "speed" | "notify";
const HINTS_KEY = "icarus-hints-closed";
export const Route = createFileRoute("/console")({
  head: () => ({
    meta: [
      { title: "Project Icarus" },
      {
        name: "description",
        content:
          "Critical-infrastructure drone early-warning operator console for Dobrogea, Romania.",
      },
      { property: "og:title", content: "Project Icarus | Drone Early Warning" },
      {
        property: "og:description",
        content:
          "Acoustic sensor status, drone tracks, threat assessment and recorded incursion replay.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Index,
});
const initialLayers: Layers = {
  sites: true,
  tier3: false,
  nodes: true,
  interference: true,
  tracks: true,
  prediction: true,
  allPredictions: false,
  settlements: false,
  truth: false,
  zones: false,
  reach: true,
  protection: true,
  tier1Fill: false,
  satellite: false,
  placeNames: true,
  watchlist: false,
  hotspots: false,
  vessels: false,
};
const targetLabel: Record<ForecastTarget, string> = {
  drone: "Drone incidents",
  incident: "All incidents",
  jammed: "GNSS jamming",
  jamming_spike: "Jamming spike",
};
const noTruth: Truth[] = [];
const clock = (t: number) => (t ? new Date(t).toISOString().slice(11, 19) : "—");
function Index() {
  const feed = useFeed();
  const seaNodes = feed.picture.nodes.filter((n) => feed.plan.nodes[n.node_id]?.mount).length;
  const seaHorizon = Object.values(feed.plan.nodes).find((n) => n.mount && n.horizon_m)?.horizon_m;
  const [selected, setSelected] = useState<string | null>(null);
  const [layers, setLayers] = useState(initialLayers);
  const [layersOpen, setLayersOpen] = useState(false);
  // Helper pop-ups next to four controls. Each closes on its X or when the control is
  // used, and stays closed on this device.
  const [hints, setHints] = useState<Record<HintId, boolean>>({
    scenario: false,
    layers: false,
    speed: false,
    notify: false,
  });
  useEffect(() => {
    let closed: string[] = [];
    try {
      closed = JSON.parse(localStorage.getItem(HINTS_KEY) ?? "[]") as string[];
    } catch {
      // unreadable storage: show the hints
    }
    setHints({
      scenario: !closed.includes("scenario"),
      layers: !closed.includes("layers"),
      speed: !closed.includes("speed"),
      notify: !closed.includes("notify"),
    });
  }, []);
  const [notifications, setNotifications] = useState<NotifyState>("off");
  const [notifyNote, setNotifyNote] = useState<string | null>(null);
  // iPhone and iPad cannot be sent to "Add to Home Screen" by a page; the steps are shown.
  const [homeScreenGuide, setHomeScreenGuide] = useState(false);
  const leadKeyRef = useRef<string | undefined>(undefined);
  // Android and desktop Chrome hand the page an install offer; it is kept and shown as an
  // optional button once notifications are on. Nothing is installed unless it is pressed.
  const [installOffer, setInstallOffer] = useState<InstallOffer | null>(null);
  useEffect(() => {
    const keep = (event: Event) => {
      event.preventDefault();
      setInstallOffer(event as InstallOffer);
    };
    const done = () => setInstallOffer(null);
    window.addEventListener("beforeinstallprompt", keep);
    window.addEventListener("appinstalled", done);
    return () => {
      window.removeEventListener("beforeinstallprompt", keep);
      window.removeEventListener("appinstalled", done);
    };
  }, []);
  useEffect(() => {
    const state = notifyState();
    setNotifications(state);
    leadKeyRef.current = leadKey();
    // keep the saved subscription fresh; harmless when the server has no push set up
    if (state === "on") void subscribePush();
  }, []);
  const toggleNotifications = async () => {
    setNotifyNote(null);
    setHomeScreenGuide(false);
    if (notifications === "on") {
      setNotifications(disableNotifications());
      return;
    }
    const next = await enableNotifications();
    setNotifications(next);
    if (next === "on") {
      const push = await subscribePush();
      void notify({
        title: "Project Icarus",
        body:
          push === "subscribed"
            ? "Alert notifications are on, also with the site closed."
            : "Alert notifications are on. Keep this page open, in any tab.",
        tag: "icarus-enabled",
      });
      setNotifyNote(
        push === "subscribed"
          ? "Notifications are on, also when this site is closed."
          : "Notifications are on while this page stays open.",
      );
    } else if (next === "blocked")
      setNotifyNote("Notifications are blocked for this site. Allow them in the browser settings.");
    else if (next === "unsupported") {
      if (needsHomeScreen()) setHomeScreenGuide(true);
      else setNotifyNote("This browser cannot show notifications.");
    }
  };
  const closeHint = (id: HintId) =>
    setHints((prior) => {
      if (!prior[id]) return prior;
      const next = { ...prior, [id]: false };
      try {
        localStorage.setItem(
          HINTS_KEY,
          JSON.stringify((Object.keys(next) as HintId[]).filter((k) => !next[k])),
        );
      } catch {
        // storage unavailable: the hint is closed for this visit only
      }
      return next;
    });
  const hint = (id: HintId, text: string, side: "above" | "below") =>
    hints[id] && (
      <span className={`hint hint-${side} hint-${id}`} role="note">
        <button type="button" aria-label={`Close the tip: ${text}`} onClick={() => closeHint(id)}>
          <X aria-hidden="true" />
        </button>
        {text}
      </span>
    );
  const [forecastTarget, setForecastTarget] = useState<ForecastTarget>("drone");
  // A derived default keeps selection deterministic without storing track history.
  const active =
    selected && feed.picture.tracks.some((t) => t.message.track_id === selected)
      ? selected
      : (feed.picture.tracks[0]?.message.track_id ?? null);
  const counts = { Alert: 0, Warning: 0, Watch: 0 };
  feed.picture.tracks.forEach((t) => {
    if (!t.stale) counts[t.level]++;
  });
  // The banner over the map shows the selected Alert in full, or the most urgent one when
  // the selection is not an Alert; the other Alerts sit minimised under it.
  const alertTracks = feed.picture.tracks.filter((t) => !t.stale && t.level === "Alert");
  const alertTrack = alertTracks.find((t) => t.message.track_id === selected) ?? alertTracks[0];
  const siteName = (id: string | undefined) =>
    feed.sites.features.find((s) => s.properties.site_id === id)?.properties.name;
  const alertSite = feed.sites.features.find(
    (s) => s.properties.site_id === alertTrack?.primary?.site_id,
  )?.properties.name;
  const alertTwinId =
    alertTrack &&
    equallyThreatened(alertTrack.message, alertTrack.primary, feed.scores)[0]?.site_id;
  const alertTwin = feed.sites.features.find((s) => s.properties.site_id === alertTwinId)
    ?.properties.name;
  const alertEtaAtMessage = alertTrack?.primary?.eta_s;
  const alertEta =
    alertTrack && alertEtaAtMessage !== undefined
      ? Math.max(0, alertEtaAtMessage - (feed.time - Date.parse(alertTrack.message.t_utc)) / 1000)
      : undefined;
  const alertSiteEta = alertTrack && siteEta(alertTrack, feed.time);
  // System notifications: one when a drone first raises an Alert, one more if it becomes a
  // possible impact. Rewinding the recording or changing scenario lets them fire again.
  const sentNotices = useRef(new Set<string>());
  const lastNoticeTime = useRef(0);
  const noticeScenario = useRef(feed.scenario);
  const alertKey = alertTracks
    .map((t) => `${t.message.track_id}:${t.impact ? "impact" : "alert"}`)
    .join("|");
  useEffect(() => {
    if (feed.time < lastNoticeTime.current - 2000 || noticeScenario.current !== feed.scenario)
      sentNotices.current.clear();
    lastNoticeTime.current = feed.time;
    noticeScenario.current = feed.scenario;
    const lead = leadKeyRef.current;
    if (notifications !== "on" && !lead) return;
    const notices = alertNotices(
      alertTracks.map((t) => ({
        id: t.message.track_id,
        site: siteName(t.primary?.site_id) ?? "a protected site",
        eta_s: siteEta(t, feed.time),
        impact: t.impact === true,
      })),
      sentNotices.current,
      feed.source === "replay",
    );
    notices.forEach((n) => {
      if (notifications === "on") void notify(n);
      // the leading device also wakes every subscribed phone, open or closed
      if (lead) void broadcast(n, lead);
    });
    // alertKey names every alert and whether it became an impact; the time is watched so
    // that a rewind clears what was sent
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alertKey, notifications, feed.scenario, feed.time]);
  const interference = feed.picture.nodes.filter(
    (n) => n.health !== undefined && n.health !== "ok",
  ).length;
  const unknownHealth = feed.picture.nodes.filter((n) => n.health === undefined).length;
  const jump = nextJump(feed.ticks, feed.time);
  const start = feed.replay ? Date.parse(feed.replay.meta.t_start) : 0;
  const end = feed.replay ? Date.parse(feed.replay.meta.t_end) : 1;
  const layer = (key: keyof Layers, label: string, sub = false) => (
    <label className={`layer-option ${sub ? "sub" : ""}`} key={key}>
      <Checkbox
        checked={layers[key]}
        onCheckedChange={(v) => setLayers((p) => ({ ...p, [key]: v === true }))}
        aria-label={label}
      />
      <span>{label}</span>
      {key === "nodes" && <span className="layer-swatch" style={{ background: "#ffd23a" }} />}
      {key === "interference" && <span className="layer-swatch bg-alert" />}
      {key === "watchlist" && (
        <span className="layer-swatch" style={{ background: "var(--space)" }} />
      )}
    </label>
  );
  return (
    <main className="console">
      <header className="topbar">
        <div className="notch notch-brand">
          <Link to="/" className="identity" title="Back to the start page">
            <div className="brand-mark">
              <Radar size={27} strokeWidth={1.3} />
            </div>
            <div>
              <h1>Project Icarus</h1>
              <div className="identity-sub">Drone early warning</div>
            </div>
          </Link>
          <div className="utc-clock">
            <strong>
              {clock(feed.time)} <span className="text-xs text-muted-foreground">UTC</span>
            </strong>
            <div className="clock-date">
              {feed.time ? new Date(feed.time).toISOString().slice(0, 10) : "—"}
            </div>
          </div>
        </div>
        <div className="notch notch-status">
          <div className="status-counts">
            {(["Alert", "Warning", "Watch"] as const).map((level) => (
              <div
                className={`status-count level-${level.toLowerCase()} ${counts[level] ? "" : "zero"}`}
                key={level}
              >
                <span className="status-dot" />
                <strong>{counts[level]}</strong>
                <span>{level}</span>
              </div>
            ))}
          </div>
          <div
            className={`gnss-header ${interference ? "" : "zero"}`}
            title={
              unknownHealth
                ? `${unknownHealth} nodes have unknown GNSS health`
                : "GNSS health not ok"
            }
          >
            <Radio size={16} />
            <strong>{interference}</strong>
            <span>
              GNSS
              <br />
              interference
            </span>
          </div>
          <div className="notify-anchor">
            <button
              type="button"
              className={`notify-toggle ${notifications === "on" ? "on" : ""}`}
              aria-pressed={notifications === "on"}
              aria-label={
                notifications === "on" ? "Turn alert notifications off" : "Notify me of alerts"
              }
              title={notifications === "on" ? "Alert notifications are on" : "Notify me of alerts"}
              onClick={() => {
                closeHint("notify");
                void toggleNotifications();
              }}
            >
              {notifications === "on" ? (
                <Bell aria-hidden="true" />
              ) : (
                <BellOff aria-hidden="true" />
              )}
            </button>
            {homeScreenGuide && (
              <div className="notify-note home-guide" role="status">
                <button type="button" aria-label="Close" onClick={() => setHomeScreenGuide(false)}>
                  <X aria-hidden="true" />
                </button>
                <div>
                  <strong>To get alerts on this device</strong>
                  <ol>
                    <li>
                      <Share aria-hidden="true" />
                      <span>
                        Tap <b>Share</b> in the browser bar
                      </span>
                    </li>
                    <li>
                      <SquarePlus aria-hidden="true" />
                      <span>
                        Tap <b>View More</b>, then <b>Add to Home Screen</b>
                      </span>
                    </li>
                    <li>
                      <Bell aria-hidden="true" />
                      <span>
                        Open <b>Icarus</b> from there and tap the bell
                      </span>
                    </li>
                  </ol>
                </div>
              </div>
            )}
            {notifications !== "on" &&
              !homeScreenGuide &&
              !notifyNote &&
              hint("notify", "Get phone alerts", "below")}
            {notifyNote && (
              <span className="notify-note" role="status">
                <button type="button" aria-label="Close" onClick={() => setNotifyNote(null)}>
                  <X aria-hidden="true" />
                </button>
                <span>
                  {notifyNote}
                  {installOffer && notifications === "on" && (
                    <button
                      type="button"
                      className="install-offer"
                      onClick={() => {
                        void installOffer.prompt();
                        setInstallOffer(null);
                      }}
                    >
                      <SquarePlus aria-hidden="true" />
                      Add to Home Screen
                    </button>
                  )}
                </span>
              </span>
            )}
          </div>
          <div className="replay-badge">
            <span className="status-dot" />
            <span className="badge-long">
              {feed.source === "replay" ? "REPLAY · simulated data" : `LIVE · ${feed.connection}`}
            </span>
            <span className="badge-short">{feed.source === "replay" ? "Simulated" : "Live"}</span>
          </div>
        </div>
      </header>
      {feed.errors.length > 0 && (
        <div className="data-errors" role="alert">
          {feed.errors.map((e) => (
            <div key={e}>{e}</div>
          ))}
        </div>
      )}
      <div className="workspace">
        <section className="map-section" aria-label="Operational map">
          <ClientOnly fallback={<div className="loading-map">Loading operational map…</div>}>
            <Suspense fallback={<div className="loading-map">Loading operational map…</div>}>
              <OperationsMap
                picture={feed.picture}
                sites={feed.sites}
                settlements={feed.settlements}
                truth={feed.source === "replay" ? (feed.replay?.truth ?? noTruth) : noTruth}
                space={feed.space}
                zones={feed.zones}
                plan={feed.plan}
                focusSiteId={feed.replay?.meta.demo_site}
                forecastTarget={forecastTarget}
                layers={layers}
                selected={active}
                onSelect={setSelected}
                time={feed.pictureTime}
              />
            </Suspense>
          </ClientOnly>
          <div className="layers-anchor">
            <Button
              variant="map"
              size="sm"
              className={`layers-toggle ${layersOpen ? "open" : ""}`}
              aria-expanded={layersOpen}
              onClick={() => {
                closeHint("layers");
                setLayersOpen((p) => !p);
              }}
            >
              <LayersIcon />
              Layers
            </Button>
            {hint("layers", "See more layers", "below")}
          </div>
          {layersOpen && (
            <div className="layers-panel">
              <div className="layer-group">
                <div className="layer-heading">Threat</div>
                {layer("tracks", "Drone tracks")}
                {layer("prediction", "Predicted path")}
                {feed.source === "replay" && layer("truth", "True path (simulation)")}
              </div>
              <div className="layer-group">
                <div className="layer-heading">Sensors</div>
                {layer("nodes", "Sensors")}
                {layer("reach", "Hearing range")}
                {layer("interference", "GNSS interference")}
              </div>
              <div className="layer-group">
                <div className="layer-heading">Sites</div>
                {layer("sites", "Protected sites")}
                {layer("protection", "Protection zones")}
              </div>
              <details className="layer-more">
                <summary>
                  More layers
                  <ChevronDown className="size-3" />
                </summary>
                <div className="layer-group">
                  <div className="layer-heading">Sites and context</div>
                  {layer("tier3", "Tier 3 sites")}
                  {layer("zones", "Recent incident nearby")}
                  {layer("tier1Fill", "Tier 1 area fill")}
                  {layer("settlements", "Villages at risk")}
                  {layer("allPredictions", "Predicted path for every track")}
                </div>
                <div className="layer-group">
                  <div className="layer-heading">Base map</div>
                  {layer("satellite", "Satellite")}
                  {layer("placeNames", "Place names")}
                </div>
                <div className="layer-group">
                  <div className="layer-heading">EU space data</div>
                  {layer("watchlist", "Next-week watchlist")}
                  {layers.watchlist && (
                    <select
                      className="layer-select"
                      aria-label="Watchlist target"
                      value={forecastTarget}
                      onChange={(e) => setForecastTarget(e.target.value as ForecastTarget)}
                    >
                      {FORECAST_TARGETS.map((t) => (
                        <option key={t} value={t}>
                          {targetLabel[t]}
                        </option>
                      ))}
                    </select>
                  )}
                  {layer("hotspots", "One-year hotspots")}
                  {layer("vessels", "Radar vessel detections")}
                </div>
              </details>
            </div>
          )}
          <details className="map-legend">
            <summary>Legend</summary>
            <b>
              Acoustic sensor plan: {feed.picture.nodes.length} sensors
              {seaNodes > 0
                ? ` (${feed.picture.nodes.length - seaNodes} on land, ${seaNodes} at sea)`
                : ""}
            </b>
            <div>
              <span className="lg-face calm" /> yellow, smiling: the sensor hears nothing
            </div>
            <div>
              <span className="lg-face alarmed" /> red, angry: the sensor hears a drone
            </div>
            <div>
              <span className="lg-dot red" /> red rim: GNSS interference suspected
            </div>
            <div>
              <span className="lg-box" style={{ background: "var(--sensor)", opacity: 0.35 }} />{" "}
              light blue: where a sensor hears a Shahed-class drone
              {feed.plan.design_height_m !== undefined ? ` at ${feed.plan.design_height_m} m` : ""}
              {feed.plan.horizon_m !== undefined
                ? ` (${(feed.plan.horizon_m / 1000).toFixed(2)} km on land${seaHorizon !== undefined ? `, ${(seaHorizon / 1000).toFixed(2)} km on a buoy` : ""}, measured)`
                : ""}
            </div>
            <b>Sites and zones</b>
            <div>
              <span className="lg-box" style={{ background: "var(--site-one)" }} /> Tier 1{" "}
              <span className="lg-box" style={{ background: "var(--site-two)" }} /> Tier 2{" "}
              <span className="lg-box" style={{ background: "var(--site-three)", opacity: 0.4 }} />{" "}
              Tier 3 <span className="lg-box dashed" /> tier not stable
            </div>
            <div>
              <span className="lg-ring" style={{ borderColor: "var(--site-one)" }} /> Tier 1
              protection zone (rings merged){" "}
              <span className="lg-ring" style={{ borderColor: "var(--site-two)" }} /> Tier 2 zone
            </div>
            <div>
              <span className="lg-ring dashed" /> zone of interest (recent incident nearby)
            </div>
            <b>Tracks</b>
            <div>
              <svg
                className="lg-arrow"
                viewBox="0 0 28 28"
                style={{ fill: "var(--alert)" }}
                aria-hidden
              >
                <path d="M14 3 L24 24 L14 19 L4 24 Z" />
              </svg>{" "}
              armed / loaded{" "}
              <svg
                className="lg-arrow"
                viewBox="0 0 28 28"
                style={{ fill: "var(--warning)" }}
                aria-hidden
              >
                <path d="M14 3 L24 24 L14 19 L4 24 Z" />
              </svg>{" "}
              decoy{" "}
              <svg
                className="lg-arrow"
                viewBox="0 0 28 28"
                style={{ fill: "var(--track-unknown)" }}
                aria-hidden
              >
                <path d="M14 3 L24 24 L14 19 L4 24 Z" />
              </svg>{" "}
              unknown or stale
            </div>
            <b>Sources</b>
            <div className="lg-sources">
              Tiles © Esri, HERE, Garmin. Sites © OpenStreetMap contributors. Sensor heights:
              Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018,
              provided under COPERNICUS by the European Union and ESA. Space data: Copernicus
              Sentinel-1, GPSJam, Global Fishing Watch, GDELT.
            </div>
          </details>
        </section>
        {alertTrack && (
          <div className="alert-banner" role="alert">
            <span className="banner-level">{alertTrack.impact ? "Possible impact" : "Alert"}</span>
            <div className="banner-main">
              <strong>
                {alertSite ?? "—"}
                {alertTwin && <span className="banner-twin"> or {alertTwin}</span>}
              </strong>
              <span>
                {alertTrack.impact
                  ? `Armed drone went silent inside the protection zone · last heard ${countdown(alertTrack.unheard_s)} ago`
                  : alertEta !== undefined && alertEta > 0
                    ? "Armed drone nearing the protection zone"
                    : "Armed drone inside the protection zone"}
                {!alertTrack.impact &&
                  alertTrack.unheard_s !== undefined &&
                  ` · forecast, last heard ${countdown(alertTrack.unheard_s)} ago`}
              </span>
            </div>
            {alertSiteEta !== undefined && (
              <span className="banner-time">
                <span className="eta-label">ETA</span>
                {countdown(alertSiteEta)}
              </span>
            )}
            <ul className="banner-actions" aria-label="Recommended actions">
              {ALERT_ACTIONS.map((action) => (
                <li key={action}>{action}</li>
              ))}
            </ul>
            {alertTracks.length > 1 && (
              <div className="banner-more" aria-label="Other alerts">
                {alertTracks
                  .filter((t) => t !== alertTrack)
                  .map((t) => {
                    const twin = siteName(
                      equallyThreatened(t.message, t.primary, feed.scores)[0]?.site_id,
                    );
                    const eta = siteEta(t, feed.time);
                    const toRing =
                      (t.primary?.eta_s ?? 0) - (feed.time - Date.parse(t.message.t_utc)) / 1000;
                    return (
                      <button
                        type="button"
                        className="banner-second"
                        title="Show this alert in full"
                        key={t.message.track_id}
                        onClick={() => setSelected(t.message.track_id)}
                      >
                        <span className="banner-level">
                          {t.impact ? "Possible impact" : "Alert"}
                        </span>
                        <span className="second-site">
                          <strong>{siteName(t.primary?.site_id) ?? "—"}</strong>
                          {twin && ` or ${twin}`}
                        </span>
                        <span className="second-note">
                          {t.impact
                            ? `silent for ${countdown(t.unheard_s)}`
                            : toRing > 0
                              ? "nearing the protection zone"
                              : "inside the protection zone"}
                        </span>
                        {eta !== undefined && (
                          <span className="second-time">
                            <span className="eta-label">ETA</span>
                            {countdown(eta)}
                          </span>
                        )}
                      </button>
                    );
                  })}
              </div>
            )}
          </div>
        )}
        <aside className="track-dock" aria-label="Tracked drones">
          {feed.loading ? (
            <div className="dock-empty">Loading…</div>
          ) : feed.picture.tracks.length ? (
            feed.picture.tracks.map((t) => (
              <TrackCard
                key={t.message.track_id}
                track={t}
                sites={feed.sites.features}
                selected={t.message.track_id === active}
                onSelect={() => setSelected(t.message.track_id)}
                time={feed.time}
              />
            ))
          ) : (
            <div className="dock-empty">
              <span className="status-dot text-watch" />
              No drones tracked. Sensors are listening.
            </div>
          )}
        </aside>
      </div>
      {feed.source === "replay" && (
        <footer className="timeline">
          <div className="timeline-top">
            <div className="timeline-label notch">
              {hint("scenario", "Change the drone location", "above")}
              <span className="timeline-caption">Scenario</span>
              <select
                className="layer-select scenario-select"
                aria-label="Scenario"
                value={feed.scenario}
                onChange={(e) => {
                  closeHint("scenario");
                  feed.setScenario(e.target.value as ScenarioId);
                }}
              >
                {SCENARIOS.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
              <span className="eyebrow">
                {feed.replay
                  ? `${Math.floor((end - start) / 60000)} min ${Math.round((end - start) / 1000) % 60} sec`
                  : "—"}
              </span>
            </div>
            <div className="timeline-controls notch">
              <div className="timeline-legend">
                <span className="legend-item">
                  <span className="status-dot" />
                  First track
                </span>
                <span className="legend-item">
                  <span className="status-dot text-alert" />
                  First alert
                </span>
              </div>
              <Button
                variant="default"
                size="sm"
                className="jump-button"
                disabled={!jump}
                onClick={() => jump && feed.seek(jump.t)}
              >
                <ArrowRightToLine />
                {jump?.label ?? "Jump to first track"}
              </Button>
              <span className="timeline-caption">Speed</span>
              <div className="speed-group">
                {hint("speed", "Change the speed", "above")}
                {[1, 4, 16].map((speed) => (
                  <Button
                    key={speed}
                    variant="ghost"
                    size="sm"
                    className={speed === feed.speed ? "active" : ""}
                    aria-pressed={speed === feed.speed}
                    onClick={() => {
                      closeHint("speed");
                      feed.setSpeed(speed);
                    }}
                  >
                    {speed}×
                  </Button>
                ))}
              </div>
              {feed.liveAvailable && (
                <Button variant="outline" size="sm" onClick={() => feed.setSource("live")}>
                  Live feed
                </Button>
              )}
            </div>
          </div>
          <div className="timeline-bottom notch">
            <Button
              variant="default"
              size="icon"
              className="play-button"
              disabled={!feed.replay}
              aria-label={feed.playing ? "Pause replay" : "Play replay"}
              onClick={() => {
                if (!feed.playing && feed.time >= end) feed.seek(start);
                feed.setPlaying((p) => !p);
              }}
            >
              {feed.playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}
            </Button>
            <span className="time-readout">{clock(feed.time)}</span>
            <div className="scrubber-wrap">
              {feed.ticks.map((tick, i) => (
                <span
                  key={i}
                  className={`tick-mark ${tick.kind === "alert" ? "alert" : ""}`}
                  style={{
                    left: `${Math.max(0, Math.min(100, ((tick.t - start) / (end - start)) * 100))}%`,
                  }}
                  title={`${tick.id} · ${tick.kind} · ${clock(tick.t)}`}
                />
              ))}
              <input
                type="range"
                className="scrubber"
                aria-label="Replay timeline"
                min={start}
                max={end}
                step={100}
                value={Math.max(start, feed.time)}
                disabled={!feed.replay}
                onChange={(e) => feed.seek(Number(e.target.value))}
              />
              <div className="timeline-times">
                {Array.from({ length: 7 }, (_, i) => (
                  <span key={i}>{clock(start + ((end - start) * i) / 6)}</span>
                ))}
              </div>
            </div>
          </div>
        </footer>
      )}
      {feed.source === "live" && (
        <div className="flex h-12 items-center justify-between border-t border-border px-7">
          <span className="text-xs text-muted-foreground">{feed.connection}</span>
          <Button variant="outline" size="sm" onClick={() => feed.setSource("replay")}>
            Return to replay
          </Button>
        </div>
      )}
    </main>
  );
}
