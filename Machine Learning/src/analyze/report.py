"""Executive markdown summary: data/outputs/summary_report.md."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from src import config as C
from src import geo
from src.analyze.stats import NON_INCIDENT_SOURCES, incidents_only
from src.config import RunConfig
from src.schema import GDELT_FAMILY


def _fmt(v: Any) -> str:
    if isinstance(v, (bool, np.bool_)):
        return "yes" if v else ""
    if v is None or v is pd.NA or (isinstance(v, float) and np.isnan(v)):
        return "-"
    if isinstance(v, float):
        return f"{v:,.2f}" if abs(v) < 1000 else f"{v:,.0f}"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    return str(v).replace("|", "/")


def _table(df: pd.DataFrame, cols: list[str], headers: list[str] | None = None) -> str:
    headers = headers or cols
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(_fmt(r[c]) for c in cols) + " |" for _, r in df.iterrows()]
    return "\n".join(lines)


def _source_table(status: dict, norm: dict, dd: dict, corpus: pd.DataFrame) -> pd.DataFrame:
    sources = sorted(set(norm) | {k for k in status if k not in ("pipeline",)})
    rows = []
    for s in sources:
        st, n, d = status.get(s, {}), norm.get(s, {}), dd.get(s, {})
        in_window = n.get("mapped", 0) + n.get("unmapped", 0)
        rows.append({"source": s, "fetch_status": st.get("status", "-"),
                     "raw_records": n.get("raw", 0), "in_window": in_window,
                     "out_of_scope": n.get("out_of_scope", 0),
                     "unmapped_pct": round(100 * n.get("unmapped", 0) / in_window, 1) if in_window else np.nan,
                     "corpus_records": int((corpus["source"] == s).sum()) if not corpus.empty else 0,
                     "amplification": d.get("amplification_ratio")})
    return pd.DataFrame(rows)


def build(cfg: RunConfig, status: dict, norm_stats: dict, dedupe_stats: dict, corpus: pd.DataFrame,
          zones: pd.DataFrame, hotspots: pd.DataFrame, trends: pd.DataFrame, panel: pd.DataFrame,
          manifest: pd.DataFrame | None, plan: pd.DataFrame | None, *, forecast_eval: pd.DataFrame | None = None,
          watch: pd.DataFrame | None = None) -> str:
    inc = incidents_only(corpus)
    all_inc = corpus[~corpus["source"].isin(NON_INCIDENT_SOURCES)]
    unmapped = all_inc[all_inc["named_zone"].isna()]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out: list[str] = [
        "# Black Sea maritime-security hotspot report",
        "",
        f"Window **{cfg.start:%Y-%m-%d} -> {cfg.end:%Y-%m-%d}** ({cfg.days} days, end exclusive) - generated {now}. "
        f"Scope: bbox lat 40.8-47.3 / lon 27.3-42.0, restricted to the sea + ~30 km coastal strip "
        f"(H3 res-4 universe: {len(geo.h3_universe())} cells).",
        "",
        "## Headline",
        "",
    ]
    top = zones.head(3)
    if inc.empty:
        out.append("No mapped incidents in the corpus yet - see source status below.")
    for r in top.itertuples(index=False):
        gnss = "no GNSS coverage" if pd.isna(r.gnss_severity_score) else f"GNSS severity {r.gnss_severity_score:.1f}"
        out.append(f"- **#{r.rank} {r.named_zone}** - CTI {r.composite_threat_index:.1f}; {r.unique_incidents} unique incidents "
                   f"({r.pct_share:.1f}% of mapped total), dominant threat `{r.dominant_threat}` "
                   f"({r.dominant_threat_pct:.0f}%), {gnss}.")
    jam = zones.dropna(subset=["gnss_severity_score"]).sort_values("gnss_severity_score", ascending=False).head(1)
    for r in jam.itertuples(index=False):
        out.append(f"- Worst chronic GNSS interference: **{r.named_zone}** (score {r.gnss_severity_score:.1f}, "
                   f"{r.gnss_pct_hexdays_jammed:.1f}% of observed hex-days with >10% degraded aircraft).")
    out += ["", "## Zone ranking (Composite Threat Index)", "",
            _table(zones, ["rank", "named_zone", "composite_threat_index", "unique_incidents", "pct_share", "media_mentions",
                           "dominant_threat", "n_uav_usv_drone", "n_vessel_attack", "n_sea_mine", "n_smuggling_illicit",
                           "n_dark_vessel_ais", "n_terrorism_sabotage", "gnss_severity_score", "gnss_hex_coverage_pct"],
                   ["#", "zone", "CTI", "incidents", "% share", "mentions", "dominant", "drone", "vessel atk", "mine",
                    "smuggling", "dark AIS", "sabotage", "GNSS sev.", "GNSS cov. %"]),
            "", "### Dominant threat per zone", ""]
    for r in zones.itertuples(index=False):
        out.append(f"- `{r.named_zone}` ({geo.ZONE_LABELS[r.named_zone]}): " + (
            f"`{r.dominant_threat}` - {r.dominant_threat_pct:.0f}% of {r.unique_incidents} incidents"
            if r.unique_incidents else "no mapped incidents"))
    if "gfw_loitering_events" in zones and zones[["gfw_gap_events", "gfw_encounter_events", "gfw_loitering_events"]].to_numpy().sum():
        out += ["", "### Vessel behaviour (Global Fishing Watch, AIS-based)", "",
                "Intentional AIS gaps count as `dark_vessel_ais` incidents; non-fishing encounters as low-confidence "
                "`smuggling_illicit` (possible transshipment); cargo/carrier/bunker/tanker/support loitering >= 20 km "
                "offshore is context only (not an incident).", "",
                _table(zones, ["named_zone", "gfw_gap_events", "gfw_encounter_events", "gfw_loitering_events"],
                       ["zone", "intentional AIS gaps", "non-fishing encounters", "offshore loitering"])]
    if "sar_vessel_detections" in zones and zones["sar_vessel_detections"].sum():
        sz = zones.sort_values("sar_dark_pct", ascending=False)
        tot, dark = int(zones["sar_vessel_detections"].sum()), int(zones["sar_dark_detections"].sum())
        out += ["", "### Radar-detected vessels without AIS (GFW Sentinel-1 detections)", "",
                f"{tot:,} vessel detections by Sentinel-1 SAR in the window, **{dark:,} ({100 * dark / tot:.0f}%) not "
                "matched to any AIS transmission** - dark vessels or small craft without a transponder. Radar sees "
                "through clouds, so this layer is weather-independent.", "",
                _table(sz, ["named_zone", "sar_vessel_detections", "sar_dark_detections", "sar_dark_pct"],
                       ["zone", "SAR detections", "without AIS", "% without AIS"])]
    if "rfi_pct" in zones and zones["rfi_observed_cell_days"].sum():
        rz = zones.sort_values("rfi_pct", ascending=False)
        out += ["", "### Sentinel-1 radio interference (electronic-warfare indicator)", "",
                "Share of observed cell-days where >= 5 % of offshore sea pixels exceed VH -15 dB in the daily Sentinel-1 "
                "mosaic (normal open water: -30 to -36 dB). Emitters (military radars, jammers) blind the radar there.", "",
                _table(rz, ["named_zone", "rfi_observed_cell_days", "rfi_cell_days", "rfi_pct"],
                       ["zone", "observed cell-days", "cell-days with RFI", "% with RFI"])]
    out += ["", "## Top H3 hotspots (res 4)", "",
            _table(hotspots.head(10), ["rank", "h3_res4", "named_zone", "nearest_landmark", "landmark_dist_km",
                                       "hotspot_score", "unique_incidents", "dominant_threat", "chronic_score",
                                       "cdse_s1_scenes", "cdse_s2_scenes_cc20"],
                   ["#", "cell", "zone", "landmark", "km", "score", "incidents", "dominant", "GNSS chronic",
                    "S1 scenes", "S2 cc<20"]),
            "", "Full list: `data/outputs/h3_hotspots.csv` (top 20, with centroids).", ""]
    spikes = trends[trends["incident_spike"] | trends["jamming_spike"]]
    out += ["## Weekly trends & spikes", ""]
    if spikes.empty:
        out.append("No week exceeded the spike rule (>= max(3, zone mean + 2 sd) incidents, or jammed hex-day share "
                   "> max(10 %, zone mean + 2 sd)).")
    else:
        out.append(_table(spikes, ["week_start_utc", "named_zone", "unique_incidents", "gnss_pct_hexdays_jammed",
                                   "incident_spike", "jamming_spike"],
                          ["week", "zone", "incidents", "% hex-days jammed", "incident spike", "jamming spike"]))
    out += ["", "## Data coverage & quality", "",
            _table(_source_table(status, norm_stats, dedupe_stats, corpus),
                   ["source", "fetch_status", "raw_records", "in_window", "out_of_scope", "unmapped_pct",
                    "corpus_records", "amplification"],
                   ["source", "fetch", "raw", "in window", "out of scope (inland/outside)", "unmapped %",
                    "corpus rows", "articles per incident"]),
            ""]
    notes = {k: v for k, v in status.items() if isinstance(v, dict) and v.get("status") not in (None, "ok", "cached")}
    for src, v in notes.items():
        detail = v.get("error") or v.get("note") or (f"HTTP {v['http_status']}" if v.get("http_status") else "")
        out.append(f"- `{src}`: **{v.get('status')}** {detail}".rstrip())
    doc = status.get("gdelt_doc", {})
    if isinstance(doc, dict) and doc.get("coverage_pct"):
        out.append("- `gdelt_doc` window coverage by place group: " + ", ".join(
            f"{k} {v:.0f}%" for k, v in doc["coverage_pct"].items())
            + f" ({doc.get('truncated_slices', 0)} capped 24 h slices kept truncated). GDELT throttles per IP; "
            "re-running resumes from cache. Weekly news counts are only comparable across fully covered weeks.")
    gd = corpus[corpus["source"].isin(GDELT_FAMILY)]
    out += ["",
            f"- Corpus: **{len(corpus):,}** records ({len(all_inc):,} incidents; context layers: "
            f"{int((corpus['source'] == 'gpsjam').sum()):,} jammed GPSJam hex-days, "
            f"{int((corpus['source'] == 'gfw_loitering').sum()):,} GFW offshore-loitering events).",
            f"- Unmapped (no resolvable location): **{len(unmapped):,}** "
            f"({100 * len(unmapped) / max(len(all_inc), 1):.1f}% of incidents); "
            f"{int(unmapped['raw_metadata'].map(lambda m: m.get('unmapped_reason') == 'generic_black_sea').sum()):,} "
            "only say 'Black Sea' and are deliberately not assigned to a zone.",
            f"- GDELT dedup: {sum(dedupe_stats.get(s, {}).get('records_in', 0) for s in GDELT_FAMILY):,} GDELT records "
            f"-> {len(gd):,} canonical incidents (mention_count preserves media volume).",
            "- Geo precision of mapped incidents: " + ", ".join(
                f"{k} {v:,}" for k, v in inc["geo_precision"].value_counts().items()) + "."]
    gz = zones.set_index("named_zone")
    no_cov = gz[gz["gnss_hex_coverage_pct"] < 50].index.tolist()
    out += [f"- GNSS: hexes with < {C.GPSJAM_MIN_ACTIVE_DAYS} observed days are *no coverage*, not *no jamming*. "
            f"Zones with < 50 % covered hexes: {', '.join(no_cov) if no_cov else 'none'} - their GNSS score "
            "understates reality (civil traffic avoids closed airspace over the northern Black Sea).",
            "", "## Composite Threat Index - formula", "",
            "```",
            "w_i   = THREAT_WEIGHT[category] x CONFIDENCE_WEIGHT[confidence]",
            "I_z   = sum w_i over unique incidents in zone z (GPSJam excluded)",
            "D_z   = I_z / (in-mask zone area / 10,000 km2)",
            "G_z   = mean over covered hexes of 100 x p_jam x mean_bad_ratio",
            "M_z   = log(1 + media mentions)",
            f"CTI_z = 100 x ({C.CTI_WEIGHTS['incidents']} mm(I) + {C.CTI_WEIGHTS['density']} mm(D) + "
            f"{C.CTI_WEIGHTS['gnss']} mm(G) + {C.CTI_WEIGHTS['media']} mm(M)),  mm = min-max across the 8 zones",
            "```",
            "", "Threat weights: " + ", ".join(f"{k} {v}" for k, v in C.THREAT_WEIGHTS.items()) +
            ". Confidence weights: " + ", ".join(f"{k} {v}" for k, v in C.CONFIDENCE_WEIGHTS.items()) + ".",
            "Hotspot score (per cell) = 100 x (0.6 mm(log1p weighted incidents) + 0.4 mm(GNSS chronic score)).", ""]

    out += ["## ML dataset readiness audit", "", "### Forecasting panel `data/ml/h3_weekly_panel.parquet`", ""]
    if panel is not None and not panel.empty:
        ps = panel.groupby("split").agg(rows=("h3_res4", "size"), weeks=("week_start_utc", "nunique"))
        for t in ("target_any_incident_next_week", "target_drone_next_week", "target_jamming_spike_next_week"):
            ps[t] = panel.groupby("split")[t].mean().mul(100).round(2)
        ps = ps.reset_index()
        out += [f"{len(panel):,} rows = {panel['h3_res4'].nunique()} cells x {panel['week_start_utc'].nunique()} weeks "
                "(positive rate % per target):", "",
                _table(ps, ["split", "rows", "weeks", "target_any_incident_next_week", "target_drone_next_week",
                            "target_jamming_spike_next_week"],
                       ["split", "rows", "weeks", "any incident %", "drone %", "jamming spike %"]),
                "", "Recommended baseline: LightGBM binary objective with `scale_pos_weight` (or focal loss), "
                "evaluate PR-AUC / Brier on the chronological test weeks; compare against a persistence baseline "
                "(`incidents_t0 > 0`).", ""]
    out += ["### CV chips `data/ml/cv_chips_manifest.parquet`", ""]
    if manifest is not None and not manifest.empty:
        ok = manifest[manifest["status"] == "ok"]
        out.append(f"{len(ok)} / {len(manifest)} planned samples extracted. Class balance: "
                   f"{int((ok['label'] == 1).sum())} positive / {int((ok['label'] == 0).sum())} negative.")
        bal = ok.groupby(["split", "label", "negative_type"]).size().reset_index(name="n")
        out += ["", _table(bal, ["split", "label", "negative_type", "n"]), ""]
        coastal = ok[ok["surface_type"] == "coastal_border"]
        if len(coastal):
            yield_ = coastal["s2_before_npy"].notna().mean() * 100
            out.append(f"- S2 cloud-free (SCL valid >= {C.S2_MIN_VALID_RATIO:.0%}) yield on coastal pairs: {yield_:.0f}%.")
        out.append(f"- Mean EO change score: positives {ok.loc[ok['label'] == 1, 'eo_change_score'].mean():.3f}, "
                   f"negatives {ok.loc[ok['label'] == 0, 'eo_change_score'].mean():.3f}.")
    elif plan is not None and not plan.empty:
        out.append(f"Tier 3 credentials not set - sampling plan only ({len(plan)} samples, "
                   f"{int(plan['label'].sum())} positive) in `data/ml/cv_chips_plan.parquet`. "
                   "Add CDSE_CLIENT_ID/CDSE_CLIENT_SECRET to `.env` and re-run with `--with-imagery`.")
    else:
        out.append("Not generated (run with `--with-imagery`).")
    if forecast_eval is not None and not forecast_eval.empty:
        test = forecast_eval[forecast_eval["split"] == "test"]
        out += ["", "### Next-week forecaster - does it beat simple rules? (`data/outputs/forecast_eval.csv`)", "",
                "Test weeks only (chronologically last). precision@K = share of the K flagged cells that had the event "
                "the following week. Rules: persistence = same as this week, recent_mean = 4-week level, history = how "
                "often the cell had the event before, rebound = cell below its long-run jamming level. For "
                "jamming_spike only history/rebound are fair (chronic cells cannot spike by construction).", "",
                _table(test, ["target", "method", "precision_at_5", "precision_at_20", "recall_at_20", "pr_auc", "roc_auc",
                              "base_rate", "positives", "weeks"],
                       ["target", "method", "precision@5", "precision@20", "recall@20", "PR-AUC", "ROC-AUC", "base rate",
                        "positives", "weeks"])]
    if watch is not None and not watch.empty:
        out += ["", f"### Watchlist for {watch['forecast_week_utc'].iloc[0]} "
                    f"(features from {watch['features_week_utc'].iloc[0]}, "
                    f"{int(watch['week_days_in_window'].iloc[0])} days observed)", "",
                "Each list uses the method that ranked best on the validation weeks (model or rule). `risk score` only "
                "orders cells (for the model it is class-weighted, not a probability; for `history` it is the cell's "
                "past event frequency); `expected hit rate` is how often cells in that rank band had the event in the "
                "test weeks.", ""]
        watch = watch.assign(persistence_rank=watch["persistence_rank"].astype("Int64"))
        for name, g in watch.groupby("target", sort=False):
            out += [f"**{name}** - method `{g['method'].iloc[0]}` (top 10 of 20, `data/outputs/next_week_watchlist.csv`)", "",
                    _table(g.head(10), ["rank", "h3_res4", "named_zone", "nearest_landmark", "risk_score",
                                        "expected_hit_rate", "persistence_rank"],
                           ["#", "cell", "zone", "landmark", "risk score", "expected hit rate", "rank by last week"]), ""]
    out += ["", "Recommended CV baselines: Siamese ResNet-18/ConvNeXt-T (shared weights, |f(before) - f(after)| head) "
            "on 3-channel SAR; DINOv2-S frozen features + logistic head for few-shot; CFAR counts and change "
            "scores as a non-learned baseline. 256 px at 10 m resolves medium/large vessels (>~20-30 m) only.",
            "", "## Caveats", "",
            "- News-derived records (GDELT) are geocoded from titles/URLs to port-level points: they indicate *where "
            "coverage concentrates*, not exact event positions. A GDELT record matching a verified ACLED event (same zone and category, <= 48 h, <= 30 km) is merged into the ACLED record.",
            "- SeaLagom free tier returns warnings *in force* only; cancelled warnings from earlier in the window are "
            "missing unless earlier daily snapshots were cached. NGA ASAM is frequently unreachable outside the US.",
            "- GPSJam measures ADS-B integrity degradation of aircraft above the area - a proxy for GNSS jamming/"
            "spoofing exposure, not a maritime receiver measurement.",
            "- GFW/ACLED rows appear only when the Tier 2 tokens are configured; GFW behaviours are weak labels.",
            "- `central_offshore` is the fallback zone and includes the Anatolian coast (Samsun, Sinop, Trabzon...).", ""]
    return "\n".join(out)
