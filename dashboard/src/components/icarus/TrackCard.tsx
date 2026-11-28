import { trackKind } from "@/lib/kind";
import { Building2, CircleHelp, Navigation, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { siteEta } from "@/lib/state";
import { equallyThreatened, sitesAtRisk } from "@/lib/alertRules";
import { isNumber, type SiteFeature, type TrackState } from "@/lib/types";
export const percentage = (value: unknown) =>
  isNumber(value) ? `${Math.round(value * 100)}%` : "—";
export const countdown = (seconds: unknown) => {
  if (!isNumber(seconds)) return "—";
  const s = Math.max(0, Math.ceil(seconds));
  return `${Math.floor(s / 60)
    .toString()
    .padStart(2, "0")}:${(s % 60).toString().padStart(2, "0")}`;
};
export const ALERT_ACTIONS = ["Shelter staff", "Stop transfers", "Notify ISU and MApN"];
export default function TrackCard({
  track,
  sites,
  selected,
  onSelect,
  time,
}: {
  track: TrackState;
  sites: SiteFeature[];
  selected: boolean;
  onSelect: () => void;
  time: number;
}) {
  const m = track.message;
  const level = track.level;
  const threat = track.primary;
  const others = Math.max(0, sitesAtRisk(m) - 1);
  const site = sites.find((s) => s.properties.site_id === threat?.site_id);
  const scores = Object.fromEntries(
    sites.map((s) => [s.properties.site_id, s.properties.score ?? 0]),
  );
  const twinId = equallyThreatened(m, threat, scores)[0]?.site_id;
  const twin = sites.find((s) => s.properties.site_id === twinId)?.properties.name;
  const eta = siteEta(track, time);
  const payload =
    m.payload_status === "armed_or_loaded"
      ? "Armed or loaded"
      : m.payload_status === "unloaded_or_decoy"
        ? "Unloaded or decoy"
        : m.payload_status === "unknown"
          ? "Unknown payload"
          : "—";
  const classLabel = trackKind(m).label;
  if (!selected)
    return (
      <Button
        variant="track"
        onClick={onSelect}
        aria-pressed={false}
        aria-label={`Select ${m.track_id}`}
        className={`track-card compact ${level.toLowerCase()} ${track.stale ? "stale" : ""}`}
      >
        <div className="compact-row">
          <span className="level-badge">{level}</span>
          <span className="compact-site">{site?.properties.name ?? "—"}</span>
          <span className="compact-eta">{countdown(eta)}</span>
        </div>
        <div className="compact-sub">
          <span className="track-kind">{classLabel}</span> · {payload}
        </div>
      </Button>
    );
  return (
    <Button
      variant="track"
      onClick={onSelect}
      aria-pressed={selected}
      aria-label={`Select ${m.track_id}`}
      className={`track-card ${level.toLowerCase()} ${selected ? "selected" : ""} ${track.stale ? "stale" : ""}`}
    >
      <div className="w-full min-w-0">
        <div className="card-head">
          <span className="level-badge">
            <span className="status-dot" />
            {level}
          </span>
          <span className="track-id">{m.track_id}</span>
        </div>
        <div className="track-class">{classLabel}</div>
        <div className="payload-line">
          {m.payload_status === "armed_or_loaded" ? (
            <ShieldAlert className="size-3" />
          ) : (
            <CircleHelp className="size-3" />
          )}
          <span>{payload}</span>
          <span className="confidence-value">{percentage(m.payload_conf)} confidence</span>
        </div>
        <div className="card-rule" />
        <div className="threat-site">
          <Building2 className="size-3 text-muted-foreground" />
          <span>{site?.properties.name ?? "—"}</span>
          <span className="tier-label">Tier {threat?.tier ?? "—"}</span>
        </div>
        {others > 0 && (
          <div className="site-others">
            {twin
              ? `or ${twin}${others > 1 ? `, and ${others - 1} more within reach` : ""}`
              : `and ${others} more site${others === 1 ? "" : "s"} within reach`}
          </div>
        )}
        <div className="card-stats">
          <div>
            <span className="stat-label">ETA to site</span>
            <span className="stat-value eta">{countdown(eta)}</span>
          </div>
          <div>
            <span className="stat-label">Reach, 10 min</span>
            <span className="stat-value">{percentage(threat?.p_reach_10min)}</span>
          </div>
          <div>
            <span className="stat-label">Real drone</span>
            <span className="stat-value">{percentage(m.p_real)}</span>
          </div>
        </div>
        <div className="heard-by">
          Heard by {m.confirmations?.length ?? 0} sensor{m.confirmations?.length === 1 ? "" : "s"}
          {track.stale ? (
            <span className="stale-label">No recent detection</span>
          ) : (
            track.unheard_s !== undefined && (
              <span className="stale-label">
                {track.impact ? "Possible impact" : "Forecast"} · last heard{" "}
                {countdown(track.unheard_s)} ago
              </span>
            )
          )}
        </div>
        <div className="telemetry-row">
          <span>
            {isNumber(m.state?.speed_mps) ? Math.round(m.state.speed_mps * 3.6) : "—"} km/h
          </span>
          <span>{isNumber(m.state?.alt_m) ? Math.round(m.state.alt_m) : "—"} m altitude</span>
          <span className="flex items-center gap-1">
            <Navigation className="size-3" />
            {isNumber(m.state?.heading_deg) ? `${Math.round(m.state.heading_deg)}°` : "—"}
          </span>
        </div>
      </div>
    </Button>
  );
}
