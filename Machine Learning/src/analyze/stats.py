"""Zone-, H3- and week-level statistics, GNSS interference metrics and the Composite Threat Index.

Composite Threat Index (CTI, 0-100), computed across the 8 named zones:
    w_i      = THREAT_WEIGHTS[category] x CONFIDENCE_WEIGHTS[confidence]   (per unique incident)
    I_z      = sum of w_i in zone z                                         (severity-weighted incidents)
    D_z      = I_z / (in-mask zone area / 10 000 km2)                       (density)
    G_z      = GNSS severity score of zone z (below; 0 when no coverage)
    M_z      = log(1 + media mentions in zone z)
    CTI_z    = 100 x (0.40 mm(I) + 0.20 mm(D) + 0.30 mm(G) + 0.10 mm(M)),  mm = min-max over zones
GNSS chronic score per hex (0-100) = 100 x p_jam x mean_ratio, where p_jam = share of *observed*
days with bad_ratio > 0.10 and mean_ratio = mean bad_ratio over observed days; NaN when the hex has
< GPSJAM_MIN_ACTIVE_DAYS observed days (insufficient flights != no jamming). Zone G_z = mean chronic
score over covered hexes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C
from src import geo, gazetteer
from src.config import RunConfig
from src.schema import THREAT_CATEGORIES

CAT_COLS = [f"n_{c}" for c in THREAT_CATEGORIES]
# Context layers, not incidents: GPSJam hex-days (GNSS metrics) and GFW offshore loitering (behaviour).
NON_INCIDENT_SOURCES = frozenset({"gpsjam", "gfw_loitering"})
GFW_SOURCES = ("gfw_gap", "gfw_encounter", "gfw_loitering")


def incidents_only(corpus: pd.DataFrame) -> pd.DataFrame:
    """Unique incidents used for counting: mapped records of every source except the context layers."""
    return corpus[~corpus["source"].isin(NON_INCIDENT_SOURCES) & corpus["named_zone"].notna()].copy()


def incident_weight(df: pd.DataFrame) -> pd.Series:
    return (df["threat_category"].map(C.THREAT_WEIGHTS).fillna(0.25)
            * df["confidence"].map(C.CONFIDENCE_WEIGHTS).fillna(0.4))


def week_start(ts: pd.Series) -> pd.Series:
    day = pd.to_datetime(ts, utc=True).dt.normalize()
    return day - pd.to_timedelta(day.dt.day_of_week, unit="D")


def window_weeks(cfg: RunConfig) -> pd.DatetimeIndex:
    first = week_start(pd.Series([pd.Timestamp(cfg.start)])).iloc[0]
    return pd.date_range(first, pd.Timestamp(cfg.end) - pd.Timedelta(days=1), freq="7D", tz="UTC")


def _mm(s: pd.Series) -> pd.Series:
    s = s.astype(float).fillna(0.0)
    rng = s.max() - s.min()
    return (s - s.min()) / rng if rng > 0 else s * 0.0


# ------------------------------------------------------------------ GNSS
def gnss_hex_metrics(hex_daily: pd.DataFrame) -> pd.DataFrame:
    usable = hex_daily[~hex_daily["status"].isin(["no_data_day", "suspect_day"])]
    obs = usable[usable["status"] == "observed"]
    m = pd.DataFrame(index=pd.Index(geo.h3_universe(), name="h3_res4"))
    m["days_with_data"] = usable.groupby("h3_res4").size()
    for status in ("observed", "low_coverage", "no_coverage"):
        m[f"days_{status}"] = usable[usable["status"] == status].groupby("h3_res4").size()
    go = obs.groupby("h3_res4")
    m["total_good"], m["total_bad"] = go["good"].sum(), go["bad"].sum()
    m["jam_days"] = go["jammed"].sum()
    m = m.fillna(0).astype(int)
    m["coverage_pct"] = (m["days_observed"] / m["days_with_data"].replace(0, np.nan)).round(3)
    m["mean_bad_ratio"] = go["bad_ratio"].mean().round(4)
    m["max_bad_ratio"] = go["bad_ratio"].max().round(4)
    m["pct_active_days_jammed"] = (m["jam_days"] / m["days_observed"].replace(0, np.nan)).round(4)
    enough = m["days_observed"] >= C.GPSJAM_MIN_ACTIVE_DAYS
    m["chronic_score"] = (100 * m["pct_active_days_jammed"] * m["mean_bad_ratio"]).where(enough).round(2)
    m["coverage_class"] = np.select([m["days_observed"] == 0, ~enough], ["no_coverage", "sparse"], "covered")
    m["named_zone"] = [geo.cell_zone(c) for c in m.index]
    return m.reset_index()


def gnss_zone_metrics(hex_metrics: pd.DataFrame, hex_daily: pd.DataFrame) -> pd.DataFrame:
    obs = hex_daily[hex_daily["status"] == "observed"]
    rows = []
    for zone in geo.ZONE_IDS:
        hm = hex_metrics[hex_metrics["named_zone"] == zone]
        covered = hm[hm["coverage_class"] == "covered"]
        zo = obs[obs["named_zone"] == zone]
        n_obs = len(zo)
        rows.append({
            "named_zone": zone, "gnss_hexes": len(hm), "gnss_hexes_covered": len(covered),
            "gnss_hex_coverage_pct": round(100 * len(covered) / len(hm), 1) if len(hm) else 0.0,
            "gnss_observed_hexdays": n_obs, "gnss_jammed_hexdays": int(zo["jammed"].sum()),
            "gnss_pct_hexdays_jammed": round(100 * zo["jammed"].mean(), 2) if n_obs else np.nan,
            "gnss_mean_bad_ratio": round(zo["bad_ratio"].mean(), 4) if n_obs else np.nan,
            "gnss_max_bad_ratio": round(zo["bad_ratio"].max(), 4) if n_obs else np.nan,
            "gnss_total_good_obs": int(zo["good"].sum()), "gnss_total_bad_obs": int(zo["bad"].sum()),
            "gnss_pct_hexes_chronic": round(100 * (covered["pct_active_days_jammed"] >= 0.5).mean(), 1)
            if len(covered) else np.nan,
            "gnss_severity_score": round(covered["chronic_score"].mean(), 2) if len(covered) else np.nan,
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ zones
def _dominant(row: pd.Series) -> tuple[str, float]:
    counts = row[CAT_COLS]
    total = counts.sum()
    if total == 0:
        return "none", 0.0
    non_other = counts.drop("n_other")
    pick = non_other.idxmax() if non_other.max() > 0 else "n_other"
    return pick[2:], round(100 * counts[pick] / total, 1)


def zone_stats(corpus: pd.DataFrame, gnss_zones: pd.DataFrame, cv_manifest: pd.DataFrame | None = None,
               sar: pd.DataFrame | None = None, rfi: pd.DataFrame | None = None) -> pd.DataFrame:
    inc = incidents_only(corpus)
    inc["w"] = incident_weight(inc)
    z = pd.DataFrame(index=pd.Index(geo.ZONE_IDS, name="named_zone"))
    z["zone_label"] = [geo.ZONE_LABELS[k] for k in z.index]
    z["area_km2_in_mask"] = [round(geo.zone_area_km2(k)) for k in z.index]
    z["unique_incidents"] = inc.groupby("named_zone").size()
    z["media_mentions"] = inc.groupby("named_zone")["mention_count"].sum()
    z["weighted_incidents"] = inc.groupby("named_zone")["w"].sum()
    cats = inc.groupby(["named_zone", "threat_category"]).size().unstack(fill_value=0)
    for cat in THREAT_CATEGORIES:
        z[f"n_{cat}"] = cats[cat] if cat in cats else 0
    z = z.fillna({c: 0 for c in ["unique_incidents", "media_mentions", "weighted_incidents", *CAT_COLS]})
    z[["unique_incidents", "media_mentions", *CAT_COLS]] = z[["unique_incidents", "media_mentions", *CAT_COLS]].astype(int)
    total = z["unique_incidents"].sum()
    z["pct_share"] = (100 * z["unique_incidents"] / total).round(2) if total else 0.0
    z["weighted_incidents"] = z["weighted_incidents"].round(2)
    z["incidents_per_10k_km2"] = (z["weighted_incidents"] / (z["area_km2_in_mask"] / 1e4)).round(3)
    z = z.join(gnss_zones.set_index("named_zone"))
    if sar is not None and not sar.empty:          # GFW Sentinel-1 detections: radar-seen vessels, with / without AIS
        g = sar.groupby(["named_zone", "matched"])["detections"].sum().unstack(fill_value=0)
        z["sar_vessel_detections"] = g.sum(axis=1)
        z["sar_dark_detections"] = g[False] if False in g else 0
        z[["sar_vessel_detections", "sar_dark_detections"]] = z[["sar_vessel_detections", "sar_dark_detections"]].fillna(0).astype(int)
        z["sar_dark_pct"] = (100 * z["sar_dark_detections"] / z["sar_vessel_detections"].replace(0, np.nan)).round(1)
    if rfi is not None and not rfi.empty:          # Sentinel-1 radio interference (electronic-warfare indicator)
        g = rfi.groupby("named_zone")
        z["rfi_observed_cell_days"] = g.size()
        z["rfi_cell_days"] = g["rfi"].sum()
        z[["rfi_observed_cell_days", "rfi_cell_days"]] = z[["rfi_observed_cell_days", "rfi_cell_days"]].fillna(0).astype(int)
        z["rfi_pct"] = (100 * z["rfi_cell_days"] / z["rfi_observed_cell_days"].replace(0, np.nan)).round(2)
    for src in GFW_SOURCES:                          # GFW behaviour counts (0 when the token is not set)
        z[f"{src}_events"] = corpus[corpus["source"] == src].groupby("named_zone").size()
        z[f"{src}_events"] = z[f"{src}_events"].fillna(0).astype(int)
    if cv_manifest is not None and not cv_manifest.empty and "eo_change_score" in cv_manifest:
        z["mean_eo_change_score"] = cv_manifest[cv_manifest["label"] == 1].groupby("named_zone")["eo_change_score"].mean().round(4)
    else:
        z["mean_eo_change_score"] = np.nan
    dom = z.apply(_dominant, axis=1, result_type="expand")
    z["dominant_threat"], z["dominant_threat_pct"] = dom[0], dom[1]
    w = C.CTI_WEIGHTS
    z["composite_threat_index"] = (100 * (w["incidents"] * _mm(z["weighted_incidents"])
                                          + w["density"] * _mm(z["incidents_per_10k_km2"])
                                          + w["gnss"] * _mm(z["gnss_severity_score"])
                                          + w["media"] * _mm(np.log1p(z["media_mentions"])))).round(1)
    z = z.sort_values(["composite_threat_index", "weighted_incidents"], ascending=False)
    z.insert(0, "rank", range(1, len(z) + 1))
    return z.reset_index()


# ------------------------------------------------------------------ H3 cells
def cell_table(corpus: pd.DataFrame, hex_metrics: pd.DataFrame) -> pd.DataFrame:
    inc = incidents_only(corpus)
    inc = inc[inc["h3_res4"].notna()]
    inc["w"] = incident_weight(inc)
    cells = sorted(set(geo.h3_universe()) | set(inc["h3_res4"]))
    t = pd.DataFrame(index=pd.Index(cells, name="h3_res4"))
    g = inc.groupby("h3_res4")
    t["unique_incidents"] = g.size()
    t["weighted_incidents"] = g["w"].sum().round(2)
    t["media_mentions"] = g["mention_count"].sum()
    t["dominant_threat"] = inc.groupby(["h3_res4", "threat_category"]).size().reset_index().sort_values(
        0, ascending=False).drop_duplicates("h3_res4").set_index("h3_res4")["threat_category"]
    t["last_incident_utc"] = g["timestamp_utc"].max()
    t = t.join(hex_metrics.set_index("h3_res4")[["chronic_score", "mean_bad_ratio", "max_bad_ratio",
                                                  "pct_active_days_jammed", "days_observed", "coverage_class"]])
    t[["unique_incidents", "media_mentions"]] = t[["unique_incidents", "media_mentions"]].fillna(0).astype(int)
    t["weighted_incidents"] = t["weighted_incidents"].fillna(0.0)
    t["coverage_class"] = t["coverage_class"].fillna("no_coverage")
    w = C.HOTSPOT_WEIGHTS
    t["hotspot_score"] = (100 * (w["incidents"] * _mm(np.log1p(t["weighted_incidents"]))
                                 + w["gnss"] * _mm(t["chronic_score"]))).round(2)
    centers = [geo.cell_center(c) for c in t.index]
    t["centroid_lat"], t["centroid_lon"] = [c[0] for c in centers], [c[1] for c in centers]
    t["named_zone"] = [geo.cell_zone(c) for c in t.index]
    return t.reset_index()


def h3_hotspots(cells: pd.DataFrame, scene_counts: pd.DataFrame | None = None, top: int = 20) -> pd.DataFrame:
    hs = cells.sort_values(["hotspot_score", "weighted_incidents"], ascending=False).head(top).copy()
    marks = [gazetteer.nearest_landmark(la, lo) for la, lo in zip(hs["centroid_lat"], hs["centroid_lon"])]
    hs["nearest_landmark"], hs["landmark_dist_km"] = [m[0] for m in marks], [m[1] for m in marks]
    hs["surface_type"] = [geo.surface_type(la, lo) for la, lo in zip(hs["centroid_lat"], hs["centroid_lon"])]
    if scene_counts is not None and not scene_counts.empty:
        hs = hs.merge(scene_counts, on="h3_res4", how="left")
    for col in ("cdse_s1_scenes", "cdse_s2_scenes_cc20"):
        hs[col] = hs[col].fillna(0).astype(int) if col in hs else np.nan
    hs.insert(0, "rank", range(1, len(hs) + 1))
    cols = ["rank", "h3_res4", "centroid_lat", "centroid_lon", "named_zone", "nearest_landmark", "landmark_dist_km",
            "surface_type", "hotspot_score", "unique_incidents", "weighted_incidents", "media_mentions",
            "dominant_threat", "chronic_score", "mean_bad_ratio", "max_bad_ratio", "pct_active_days_jammed",
            "days_observed", "coverage_class", "cdse_s1_scenes", "cdse_s2_scenes_cc20", "last_incident_utc"]
    return hs[cols]


# ------------------------------------------------------------------ weekly trends
TREND_CATS = ("uav_usv_drone", "vessel_attack", "sea_mine", "smuggling_illicit", "dark_vessel_ais",
              "terrorism_sabotage", "border_infra_anomaly", "gnss_interference", "other")


def weekly_trends(corpus: pd.DataFrame, hex_daily: pd.DataFrame, cfg: RunConfig) -> pd.DataFrame:
    weeks = window_weeks(cfg)
    grid = pd.MultiIndex.from_product([geo.ZONE_IDS, weeks], names=["named_zone", "week_start_utc"])
    out = pd.DataFrame(index=grid)
    inc = incidents_only(corpus)
    inc["week_start_utc"] = week_start(inc["timestamp_utc"])
    g = inc.groupby(["named_zone", "week_start_utc"])
    out["unique_incidents"] = g.size()
    out["media_mentions"] = g["mention_count"].sum()
    cats = inc.groupby(["named_zone", "week_start_utc", "threat_category"]).size().unstack(fill_value=0)
    for cat in TREND_CATS:
        out[f"n_{cat}"] = cats[cat] if cat in cats else 0
    obs = hex_daily[hex_daily["status"] == "observed"].copy()
    obs["week_start_utc"] = week_start(pd.to_datetime(obs["date"], utc=True))
    go = obs.groupby(["named_zone", "week_start_utc"])
    out["gnss_observed_hexdays"] = go.size()
    out["gnss_jammed_hexdays"] = go["jammed"].sum()
    out["gnss_mean_bad_ratio"] = go["bad_ratio"].mean().round(4)
    count_cols = [c for c in out.columns if c != "gnss_mean_bad_ratio"]
    out[count_cols] = out[count_cols].fillna(0).astype(int)
    out = out.reset_index()
    out["gnss_pct_hexdays_jammed"] = (100 * out["gnss_jammed_hexdays"]
                                      / out["gnss_observed_hexdays"].replace(0, np.nan)).round(2)
    end = pd.Timestamp(cfg.end)
    start = pd.Timestamp(cfg.start)
    out["days_in_window"] = [int(min(end, w + pd.Timedelta(days=7)).value - max(start, w).value) // 86_400_000_000_000
                             for w in out["week_start_utc"]]
    stats = out.groupby("named_zone")["unique_incidents"].agg(["mean", "std"]).fillna(0)
    thr = out["named_zone"].map(stats["mean"] + 2 * stats["std"])
    out["incident_spike"] = (out["unique_incidents"] >= np.maximum(3, thr)) & (out["unique_incidents"] > 0)
    jstats = out.groupby("named_zone")["gnss_pct_hexdays_jammed"].agg(["mean", "std"]).fillna(0)
    jthr = out["named_zone"].map(jstats["mean"] + 2 * jstats["std"])
    out["jamming_spike"] = (out["gnss_pct_hexdays_jammed"] > np.maximum(10, jthr)).fillna(False)
    out["week_start_utc"] = out["week_start_utc"].dt.strftime("%Y-%m-%d")
    return out
