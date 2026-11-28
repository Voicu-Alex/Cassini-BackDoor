"""Spatio-temporal forecasting panel: one row per (h3_res4, week_start_utc) for every analysis cell.

Weeks are 7-day blocks anchored on the end of the data window ([end-7d, end), [end-14d, end-7d), ...), so the
block the forecast is made from is always complete (calendar weeks left a 4-day last week whose low counts
looked like a "quiet" week and inflated rebound "spikes"). Only the first block of the window can be partial.

Leakage rules: every feature uses weeks <= t; targets use week t+1 only. Lags are NaN where the
history precedes the window (GBDTs handle NaN natively). Jamming features are NaN when the cell had
no observed GPSJam day that week (no flights != no jamming); `jamming_observed_days_t0` says which.
Targets are only defined when week t+1 lies fully inside the window; other rows get split='forecast'.
Chronological split over target-bearing weeks: last ~15 % -> test, previous ~15 % -> val, rest -> train.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C
from src import geo, gazetteer
from src.analyze.stats import incidents_only
from src.config import RunConfig

CATEGORY_FEATURES = {"uav_usv_drone": "drone_incidents_t0", "vessel_attack": "vessel_attack_t0",
                     "sea_mine": "sea_mine_t0", "smuggling_illicit": "smuggling_t0",
                     "terrorism_sabotage": "sabotage_t0", "dark_vessel_ais": "dark_vessel_t0"}
SOURCE_FEATURES = {"gfw_gap": "gfw_gaps_t0", "gfw_loitering": "gfw_loitering_t0",
                   "gfw_encounter": "gfw_encounters_t0", "navarea_iii": "navarea_warnings_t0"}
SAR_FEATURES = ["sar_vessels_t0", "sar_dark_t0", "sar_dark_lag1", "neighbor_sar_dark_t0"]
RFI_FEATURES = ["rfi_frac_t0", "rfi_days_t0", "rfi_frac_lag1", "neighbor_rfi_frac_t0"]
PANEL_FEATURES = [
    "centroid_lat", "centroid_lon", "is_coastal", "dist_to_coast_km", "dist_to_nearest_port_km", "zone_code",
    "week_of_window", "week_days_in_window", "incidents_t0", "incidents_lag1", "incidents_lag2", "incidents_lag4",
    "incidents_roll4w", "neighbor_incidents_lag1", "media_mentions_t0", *CATEGORY_FEATURES.values(),
    *SOURCE_FEATURES.values(), *SAR_FEATURES, *RFI_FEATURES, "jamming_ratio_t0", "jamming_observed_days_t0", "jamming_days_t0",
    "jamming_ratio_lag1", "jamming_delta_lag1", "jamming_roll4w_mean", "neighbor_jamming_ratio_t0",
]
# Kept in the panel for analysis but NOT a model input: chip locations were chosen from full-window hotspot
# rankings, so using it as a feature would leak later information into earlier weeks.
ANALYSIS_ONLY = ["mean_eo_change_score"]
TARGETS = ["target_any_incident_next_week", "target_incident_count_next_week", "target_drone_next_week",
           "target_jammed_next_week", "target_jamming_spike_next_week"]


def week_bins(cfg: RunConfig) -> list[pd.Timestamp]:
    end = pd.Timestamp(cfg.end)
    n = -(-cfg.days // 7)
    return [end - pd.Timedelta(days=7 * k) for k in range(n, 0, -1)]


def bin_start(ts: pd.Series, cfg: RunConfig) -> pd.Series:
    """Start of the end-anchored 7-day block containing each timestamp."""
    end = pd.Timestamp(cfg.end)
    day = pd.to_datetime(ts, utc=True).dt.normalize()
    k = np.ceil((end - day) / pd.Timedelta(days=7)).astype(int)
    return end - pd.to_timedelta(7 * k, unit="D")


def _static(cells: list[str]) -> pd.DataFrame:
    rows = []
    for c in cells:
        lat, lon = geo.cell_center(c)
        d_coast = geo.dist_to_coast_km(lat, lon)
        rows.append({"h3_res4": c, "named_zone": geo.cell_zone(c), "centroid_lat": lat, "centroid_lon": lon,
                     "dist_to_coast_km": round(d_coast, 1), "is_coastal": int(d_coast <= C.COASTAL_CELL_MAX_KM),
                     "dist_to_nearest_port_km": gazetteer.dist_to_nearest_port_km(lat, lon)})
    df = pd.DataFrame(rows)
    df["zone_code"] = df["named_zone"].map({z: i for i, z in enumerate(geo.ZONE_IDS)})
    return df


def _neighbor_sum(p: pd.DataFrame, col: str, cells: list[str], how: str = "sum") -> pd.Series:
    """Ring-1 (h3.grid_disk k=1, excluding self) aggregate of `col` per (cell, week)."""
    pos = {c: i for i, c in enumerate(cells)}
    adj = np.zeros((len(cells), len(cells)), dtype=np.float32)
    for c in cells:
        for n in geo.neighbors(c):
            if n in pos:
                adj[pos[c], pos[n]] = 1.0
    wide = p.pivot(index="week_start_utc", columns="h3_res4", values=col).reindex(columns=cells)
    values = wide.to_numpy(dtype=float)
    if how == "sum":
        agg = np.nan_to_num(values) @ adj.T
    else:
        present = (~np.isnan(values)).astype(float)
        num, den = np.nan_to_num(values) @ adj.T, present @ adj.T
        agg = np.divide(num, den, out=np.full_like(num, np.nan), where=den > 0)
    out = pd.DataFrame(agg, index=wide.index, columns=cells).stack(future_stack=True)
    out.index.names = ["week_start_utc", "h3_res4"]
    return out.reorder_levels(["h3_res4", "week_start_utc"])


def build_panel(corpus: pd.DataFrame, hex_daily: pd.DataFrame, cfg: RunConfig,
                cv_manifest: pd.DataFrame | None = None, sar: pd.DataFrame | None = None,
                rfi: pd.DataFrame | None = None) -> pd.DataFrame:
    cells, weeks = list(geo.h3_universe()), week_bins(cfg)
    week_start = lambda ts: bin_start(ts, cfg)  # noqa: E731 - end-anchored 7-day blocks
    p = pd.DataFrame(index=pd.MultiIndex.from_product([cells, weeks], names=["h3_res4", "week_start_utc"]))

    events = corpus[corpus["h3_res4"].isin(cells)].copy()
    events["week_start_utc"] = week_start(events["timestamp_utc"])
    inc = incidents_only(events)
    g = inc.groupby(["h3_res4", "week_start_utc"])
    p["incidents_t0"] = g.size()
    p["media_mentions_t0"] = g["mention_count"].sum()
    for cat, col in CATEGORY_FEATURES.items():
        p[col] = inc[inc["threat_category"] == cat].groupby(["h3_res4", "week_start_utc"]).size()
    for src, col in SOURCE_FEATURES.items():
        p[col] = events[events["source"] == src].groupby(["h3_res4", "week_start_utc"]).size()

    obs = hex_daily[hex_daily["status"] == "observed"].copy()
    obs["week_start_utc"] = week_start(pd.to_datetime(obs["date"], utc=True))
    go = obs.groupby(["h3_res4", "week_start_utc"])
    p["jamming_ratio_t0"] = go["bad_ratio"].mean()
    p["jamming_observed_days_t0"] = go.size()
    p["jamming_days_t0"] = go["jammed"].sum()

    if sar is not None and not sar.empty:          # GFW Sentinel-1 vessel detections per cell-week
        sw = sar.assign(week_start_utc=week_start(sar["date"]))
        p["sar_vessels_t0"] = sw.groupby(["h3_res4", "week_start_utc"])["detections"].sum()
        p["sar_dark_t0"] = sw[~sw["matched"]].groupby(["h3_res4", "week_start_utc"])["detections"].sum()
    else:
        p["sar_vessels_t0"] = p["sar_dark_t0"] = np.nan
    if rfi is not None and not rfi.empty:          # Sentinel-1 interference: weekly mean share + days affected
        rw = rfi.assign(week_start_utc=week_start(pd.to_datetime(rfi["date"], utc=True)))
        gr = rw.groupby(["h3_res4", "week_start_utc"])
        p["rfi_frac_t0"] = gr["rfi_frac"].mean()
        p["rfi_days_t0"] = gr["rfi"].sum()
    else:
        p["rfi_frac_t0"] = p["rfi_days_t0"] = np.nan
    p["mean_eo_change_score"] = np.nan
    if cv_manifest is not None and not cv_manifest.empty and cv_manifest["eo_change_score"].notna().any():
        cv = cv_manifest.dropna(subset=["eo_change_score", "t_after_utc"]).copy()
        cv["week_start_utc"] = week_start(pd.to_datetime(cv["t_after_utc"], utc=True))
        p["mean_eo_change_score"] = cv.groupby(["h3_res4", "week_start_utc"])["eo_change_score"].mean()

    counts = ["incidents_t0", "media_mentions_t0", *CATEGORY_FEATURES.values(), *SOURCE_FEATURES.values(),
              *([] if sar is None or sar.empty else ["sar_vessels_t0", "sar_dark_t0"]),
              "jamming_observed_days_t0", "jamming_days_t0"]
    p[counts] = p[counts].fillna(0).astype(int)
    p = p.reset_index().sort_values(["h3_res4", "week_start_utc"]).reset_index(drop=True)

    grp = p.groupby("h3_res4", sort=False)
    for lag in (1, 2, 4):
        p[f"incidents_lag{lag}"] = grp["incidents_t0"].shift(lag)
    p["incidents_roll4w"] = grp["incidents_t0"].transform(lambda s: s.rolling(4, min_periods=1).sum())  # t-3..t
    p["jamming_ratio_lag1"] = grp["jamming_ratio_t0"].shift(1)
    p["sar_dark_lag1"] = grp["sar_dark_t0"].shift(1)
    p["rfi_frac_lag1"] = grp["rfi_frac_t0"].shift(1)
    p["jamming_delta_lag1"] = p["jamming_ratio_t0"] - p["jamming_ratio_lag1"]
    p["jamming_roll4w_mean"] = grp["jamming_ratio_t0"].transform(lambda s: s.rolling(4, min_periods=1).mean())
    key = ["h3_res4", "week_start_utc"]
    p = p.set_index(key)
    p["neighbor_incidents_lag1"] = _neighbor_sum(p.reset_index(), "incidents_lag1", cells)
    p["neighbor_jamming_ratio_t0"] = _neighbor_sum(p.reset_index(), "jamming_ratio_t0", cells, how="mean")
    p["neighbor_sar_dark_t0"] = _neighbor_sum(p.reset_index(), "sar_dark_t0", cells)
    p["neighbor_rfi_frac_t0"] = _neighbor_sum(p.reset_index(), "rfi_frac_t0", cells, how="mean")
    p = p.reset_index()

    start, end = pd.Timestamp(cfg.start), pd.Timestamp(cfg.end)
    days = {w: int((min(end, w + pd.Timedelta(days=7)) - max(start, w)).days) for w in weeks}
    p["week_days_in_window"] = p["week_start_utc"].map(days)
    p["week_of_window"] = p["week_start_utc"].map({w: i for i, w in enumerate(weeks)})

    grp = p.groupby("h3_res4", sort=False)
    next_full = grp["week_days_in_window"].shift(-1).eq(7)
    nxt_inc, nxt_drone = grp["incidents_t0"].shift(-1), grp["drone_incidents_t0"].shift(-1)
    nxt_jam = grp["jamming_ratio_t0"].shift(-1)
    p["target_incident_count_next_week"] = nxt_inc.where(next_full).astype("Int32")
    p["target_any_incident_next_week"] = (nxt_inc > 0).astype("Int8").where(next_full)
    p["target_drone_next_week"] = (nxt_drone > 0).astype("Int8").where(next_full)
    # Level target: >= 10 % of aircraft degraded next week (chronic cells included) - the plain operational question.
    p["target_jammed_next_week"] = (nxt_jam >= C.GPSJAM_JAM_THRESHOLD).astype("Int8").where(next_full & nxt_jam.notna())
    # Spike target: a sudden rise (>= 10 % and >= 5 points above the cell's last-4-weeks mean). Chronically jammed
    # cells (mean > 95 %) can never spike by construction, so "same as last week" is not a fair baseline for it;
    # forecast.py compares it with the cell's own spike history and a rebound rule instead.
    spike = (nxt_jam >= C.GPSJAM_JAM_THRESHOLD) & ((nxt_jam - p["jamming_roll4w_mean"].fillna(0)) >= 0.05)
    p["target_jamming_spike_next_week"] = spike.astype("Int8").where(next_full & nxt_jam.notna())

    target_weeks = sorted(p.loc[next_full, "week_start_utc"].unique())
    n = len(target_weeks)
    n_test = max(1, round(0.15 * n)) if n >= 3 else 0
    n_val = max(1, round(0.15 * n)) if n >= 3 else 0
    split = {w: "train" for w in target_weeks}
    split.update({w: "val" for w in target_weeks[n - n_test - n_val: n - n_test]})
    split.update({w: "test" for w in target_weeks[n - n_test:]})
    p["split"] = p["week_start_utc"].map(split).fillna("forecast")

    p = p.merge(_static(cells), on="h3_res4", how="left")
    cols = ["h3_res4", "week_start_utc", "named_zone", "split", *PANEL_FEATURES, *ANALYSIS_ONLY, *TARGETS]
    return p[cols]
