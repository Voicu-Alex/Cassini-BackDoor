#!/usr/bin/env python3
"""Black Sea maritime-security corpus, hotspot analytics and ML-dataset pipeline (CASSINI Challenge #3).

Examples
  python run_pipeline.py --days 120                         # Tier 1 fetch (+ Tier 2 if .env) + everything
  python run_pipeline.py --days 120 --skip-fetch            # rebuild all outputs from data/raw (offline)
  python run_pipeline.py --days 120 --with-imagery --max-pos-chips 40 --neg-ratio 1.0   # + Tier 3 chips
  python run_pipeline.py --sources gpsjam,navarea           # fetch only these (corpus uses all cached raw)
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timezone
from itertools import chain

import pandas as pd

from src import config as C
from src import geo
from src.analyze import report, stats, visualize
from src.config import RunConfig
from src.imagery import sampler
from src.ml import forecast
from src.ingest import acled, asam, cdse_catalog, gdelt, gfw, gfw_sar, gpsjam, navarea, s1_rfi
from src.net import RunStatus
from src.transform.build_panel import build_panel
from src.transform.dedupe import dedupe
from src.transform.normalize import normalize, write_corpus

log = logging.getLogger("pipeline")
FETCH_ORDER = ("navarea", "asam", "gpsjam", "gdelt_events", "gdelt_geo", "gdelt_doc", "gfw", "gfw_sar", "acled", "s1_rfi")
STATUS_KEY = {"navarea": "navarea_iii", "asam": "nga_asam", "gfw": "gfw", "acled": "acled"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=120, help="window length in days (default 120)")
    ap.add_argument("--end-date", help="exclusive window end YYYY-MM-DD (default: today 00:00 UTC)")
    ap.add_argument("--skip-fetch", action="store_true", help="no network: rebuild outputs from data/raw")
    ap.add_argument("--sources", default=",".join(FETCH_ORDER), help=f"comma list to fetch from {FETCH_ORDER}")
    ap.add_argument("--gdelt-events", choices=("off", "backfill", "full"), default="full",
                    help="GDELT daily Events exports: full = whole window (default, uniform coverage for trends); "
                         "backfill = only days 89-120 that the DOC API cannot reach")
    ap.add_argument("--no-catalog", action="store_true", help="skip the CDSE OData scene index for hotspots")
    ap.add_argument("--with-imagery", action="store_true", help="Tier 3: plan + extract Sentinel-1/2 chips")
    ap.add_argument("--max-pos-chips", type=int, default=40)
    ap.add_argument("--neg-ratio", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-forecast", action="store_true", help="skip the next-week forecaster + watchlist")
    ap.add_argument("--log-level", default="INFO")
    return ap.parse_args(argv)


def run_fetch(cfg: RunConfig, selected: list[str], status: RunStatus) -> None:
    enabled = C.tier2_enabled()
    fetchers = {
        "navarea": lambda: navarea.fetch(cfg), "asam": lambda: asam.fetch(cfg), "gpsjam": lambda: gpsjam.fetch(cfg),
        "gdelt_events": lambda: gdelt.fetch_events(cfg, cfg.gdelt_events_mode),
        "gdelt_geo": lambda: gdelt.fetch_geo(cfg), "gdelt_doc": lambda: gdelt.fetch_doc(cfg),
        "gfw": lambda: gfw.fetch(cfg), "gfw_sar": lambda: gfw_sar.fetch(cfg), "acled": lambda: acled.fetch(cfg),
        "s1_rfi": lambda: s1_rfi.fetch(cfg),
    }
    for name in FETCH_ORDER:
        if name not in selected:
            continue
        key = STATUS_KEY.get(name, name)
        if name in enabled and not enabled[name]:
            status.set(key, status="disabled", note="credentials not set in .env")
            continue
        t0 = time.time()
        log.info("fetch %s ...", name)
        try:
            result = fetchers[name]()
        except Exception as exc:  # noqa: BLE001 - one source must never kill the run
            log.exception("fetch %s failed", name)
            result = {"status": "error", "error": f"{type(exc).__name__}: {exc}"[:300]}
        status.set(key, **result, seconds=round(time.time() - t0, 1))
        status.save()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=args.log_level.upper(), format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    end = (datetime.strptime(args.end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc) if args.end_date
           else C.utc_midnight())
    cfg = RunConfig(days=args.days, end=end, skip_fetch=args.skip_fetch, gdelt_events_mode=args.gdelt_events,
                    with_catalog=not args.no_catalog, with_imagery=args.with_imagery,
                    max_pos_chips=args.max_pos_chips, neg_ratio=args.neg_ratio, seed=args.seed)
    C.ensure_dirs()
    geo.export_reference_geojson(C.REFERENCE_DIR / "black_sea_zones.geojson")
    log.info("window %s -> %s (%d d); tier2=%s tier3=%s", f"{cfg.start:%Y-%m-%d}", f"{cfg.end:%Y-%m-%d}", cfg.days,
             C.tier2_enabled(), C.tier3_enabled())
    status = RunStatus()
    if not cfg.skip_fetch:
        run_fetch(cfg, [s.strip() for s in args.sources.split(",") if s.strip()], status)

    # ---- corpus
    hex_daily = gpsjam.build_hex_daily(cfg)
    hex_daily.to_parquet(C.PROCESSED_DIR / "gpsjam_hex_daily.parquet", index=False)
    sar = gfw_sar.load(cfg)                     # GFW Sentinel-1 vessel detections (empty without GFW token)
    sar.to_parquet(C.PROCESSED_DIR / "gfw_sar_detections.parquet", index=False)
    rfi = s1_rfi.load(cfg)                      # Sentinel-1 interference per cell-day (empty without CDSE mosaics)
    rfi.to_parquet(C.PROCESSED_DIR / "s1_rfi_cell_daily.parquet", index=False)
    records = chain(gdelt.load_doc(cfg), gdelt.load_geo(cfg), gdelt.load_events(cfg), navarea.load(cfg),
                    asam.load(cfg), gfw.load(cfg), acled.load(cfg), gpsjam.interference_records(hex_daily))
    pre, norm_stats = normalize(records, cfg)
    write_corpus(pre, C.PROCESSED_DIR / "records_prededupe")
    corpus, dedupe_stats = dedupe(pre)
    jsonl, parquet = write_corpus(corpus, C.PROCESSED_DIR / "incidents_corpus")
    log.info("corpus: %d normalized records -> %d canonical rows (%s)", len(pre), len(corpus), parquet.name)

    # ---- GNSS + cells + CDSE catalogue for hotspots
    hex_metrics = stats.gnss_hex_metrics(hex_daily)
    hex_metrics.to_csv(C.PROCESSED_DIR / "gnss_hex_metrics.csv", index=False)
    gnss_zones = stats.gnss_zone_metrics(hex_metrics, hex_daily)
    cells = stats.cell_table(corpus, hex_metrics)
    prelim = stats.h3_hotspots(cells, None, top=C.CATALOG_TOP_K_HOTSPOTS)
    points = [(r.h3_res4, r.centroid_lat, r.centroid_lon) for r in prelim.itertuples(index=False)]
    if cfg.with_catalog and not cfg.skip_fetch:
        try:
            status.set("cdse_catalog", **cdse_catalog.fetch(cfg, points))
        except Exception as exc:  # noqa: BLE001
            log.exception("CDSE catalogue failed")
            status.set("cdse_catalog", status="error", error=str(exc)[:300])
    scenes = cdse_catalog.load(cfg, cells=[p[0] for p in points])
    scenes.to_parquet(C.PROCESSED_DIR / "cdse_scenes.parquet", index=False)
    hotspots = stats.h3_hotspots(cells, cdse_catalog.scene_counts(scenes), top=20)

    # ---- Tier 3 imagery (plan always with --with-imagery; chips only with credentials)
    manifest = plan = None
    if cfg.with_imagery:
        manifest = sampler.run(corpus, cells, cfg)
    if manifest is None and (C.ML_DIR / "cv_chips_manifest.parquet").exists():
        manifest = pd.read_parquet(C.ML_DIR / "cv_chips_manifest.parquet")
    if (C.ML_DIR / "cv_chips_plan.parquet").exists():
        plan = pd.read_parquet(C.ML_DIR / "cv_chips_plan.parquet")

    # ---- ML panel + analytics outputs
    panel = build_panel(corpus, hex_daily, cfg, manifest, sar=sar, rfi=rfi)
    panel.to_parquet(C.ML_DIR / "h3_weekly_panel.parquet", index=False)
    forecast_eval = watch = None
    if not args.no_forecast:
        try:
            forecast_eval, watch = forecast.run(panel)
        except Exception:  # noqa: BLE001 - the forecaster must not block the analytics outputs
            log.exception("forecaster failed")
    zones = stats.zone_stats(corpus, gnss_zones, manifest, sar=sar, rfi=rfi)
    trends = stats.weekly_trends(corpus, hex_daily, cfg)
    zones.to_csv(C.OUTPUTS_DIR / "zone_stats.csv", index=False)
    hotspots.to_csv(C.OUTPUTS_DIR / "h3_hotspots.csv", index=False)
    trends.to_csv(C.OUTPUTS_DIR / "weekly_trends.csv", index=False)
    visualize.hotspot_map(cells, hotspots, C.OUTPUTS_DIR / "black_sea_hotspots.png",
                          f"{cfg.start:%Y-%m-%d} to {cfg.end:%Y-%m-%d}")
    visualize.quicklook_sheet(manifest, C.ROOT, C.OUTPUTS_DIR / "eo_quicklook_samples.png")
    if not rfi.empty:
        visualize.rfi_map(s1_rfi.cell_metrics(rfi), C.OUTPUTS_DIR / "s1_rfi_map.png", f"{cfg.start:%Y-%m-%d} to {cfg.end:%Y-%m-%d}")
    doc_cov = gdelt.doc_coverage(cfg)              # from the cache, so it is right even after an interrupted crawl
    status.set("gdelt_doc", coverage_pct=doc_cov,
               **({} if status.data.get("gdelt_doc", {}).get("status") else
                  {"status": "partial" if min(doc_cov.values(), default=0) < 100 else "ok"}))
    status.set("pipeline", status="ok", window_start=f"{cfg.start:%Y-%m-%d}", window_end=f"{cfg.end:%Y-%m-%d}",
               corpus_rows=len(corpus))
    status.save()
    md = report.build(cfg, status.data, norm_stats, dedupe_stats, corpus, zones, hotspots, trends, panel, manifest, plan,
                      forecast_eval=forecast_eval, watch=watch)
    (C.OUTPUTS_DIR / "summary_report.md").write_text(md, encoding="utf-8")

    log.info("outputs: %s", ", ".join(p.name for p in sorted(C.OUTPUTS_DIR.glob("*")) if p.is_file()))
    print("\nTop zones by Composite Threat Index:")
    print(zones[["rank", "named_zone", "composite_threat_index", "unique_incidents", "dominant_threat",
                 "gnss_severity_score"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
