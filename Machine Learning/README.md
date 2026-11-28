# Black Sea threat pipeline (CASSINI Hackathon #12, Challenge 3)

Local, reproducible Python pipeline that

1. builds a deduplicated multi-source **incident corpus** for the Black Sea (last 120 days),
2. ranks the **8 named maritime zones** and **H3 res-4 hotspots** by threat type and time trend, and
3. produces **ML-ready datasets**: a leakage-free `(h3_res4, week)` forecasting panel and
   (with CDSE credentials) bi-temporal Sentinel-1/2 float32 chips with matched negatives.

No web app, server or database. Inputs are public APIs; outputs are JSONL / Parquet / CSV / NPY / PNG / Markdown.

## Quick start

```bash
cd blacksea-threat-pipeline
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # + requirements-ml.txt for torch / lightgbm / openeo
cp .env.example .env                       # optional: Tier 2/3 credentials

python run_pipeline.py --days 120                  # fetch Tier 1 (+ Tier 2 if .env) and build everything
python run_pipeline.py --days 120 --skip-fetch     # offline rebuild from data/raw (no API calls)
python run_pipeline.py --days 120 --with-imagery --max-pos-chips 40 --neg-ratio 1.0   # + Tier 3 chips
```

Useful flags: `--end-date YYYY-MM-DD` (reproducible window), `--sources gpsjam,navarea` (fetch subset; the
corpus is always built from everything cached), `--gdelt-events off|backfill|full`, `--no-catalog`.
`GDELT_DOC_REQUEST_BUDGET=40 python run_pipeline.py ...` caps the throttled DOC crawl per run; repeat to extend.

## Verify

```bash
less data/outputs/summary_report.md
column -s, -t < data/outputs/zone_stats.csv | cut -c1-220 | head -9
column -s, -t < data/outputs/h3_hotspots.csv | cut -c1-220 | head -11
python -c "import pandas as pd; c=pd.read_parquet('data/processed/incidents_corpus.parquet'); print(len(c)); print(pd.crosstab(c.source, c.threat_category))"
python -c "import pandas as pd; p=pd.read_parquet('data/ml/h3_weekly_panel.parquet'); print(p.shape); print(p.groupby('split')[['target_any_incident_next_week','target_jamming_spike_next_week']].mean())"
python -c "import json; print(json.dumps(json.load(open('data/processed/run_status.json')), indent=1))"
open data/outputs/black_sea_hotspots.png        # macOS; xdg-open on Linux
```

## Sources

| Tier | Source | Endpoint | Notes (verified 2026-11-27) |
|---|---|---|---|
| 1 | GDELT DOC 2.0 | `api.gdeltproject.org/api/v2/doc/doc` `mode=ArtList&format=json` | 6 place groups x 2 threat-term groups (queries <= 200 chars; GDELT rejects longer ones), 7-day slices halved to 24 h on the 250 cap; >= 5.5 s spacing, adaptive pacing + exponential 429 backoff, per-run request budget, resumable cache. GDELT throttles hard per IP (~1 call / 1.5 min observed) - re-run to keep filling the cache. |
| 1 | GDELT GEO 2.0 | `api.gdeltproject.org/api/v2/geo/geo` `format=GeoJSON` | Answers **HTTP 404** (retired); detected once per day and recorded. |
| 1 | GDELT Events | `data.gdeltproject.org/events/YYYYMMDD.export.CSV.zip` | Geo-coded CAMEO 18/19/20 events, bbox-filtered on the fly. Default `full` window (uniform coverage for trends); `backfill` = only days 89-120. |
| 1 | GPSJam | `gpsjam.org/data/YYYY-MM-DD-h3_4.csv` + `manifest.csv` | 120 daily H3 res-4 files; status per cell-day: no_data_day / suspect_day / no_coverage / low_coverage / observed. |
| 1 | SeaLagom | `www.sealagom.com/api/v2/messages/?scope=navarea&navarea_id=3` and `scope=coastal&coastal_id=30,31,34,41,122,127,211` | Numeric ids (`navarea_id=III` is silently ignored). Free tier: warnings in force, raw text only -> coordinates regex-parsed. 100 calls/day + lifetime cap -> daily snapshot cache. |
| 1 | NGA MSI ASAM | `msi.nga.mil/api/publications/asam?output=json` | Returned HTTP 503 from this network; retried, recorded, pipeline continues. |
| 1 | CDSE OData | `catalogue.dataspace.copernicus.eu/odata/v1/Products` | S1 IW GRDH + S2 L2A (cloudCover < 20) scene counts for the top-20 hotspots; no auth. |
| 2 | Global Fishing Watch v3 | `POST gateway.api.globalfishingwatch.org/v3/events` | `GFW_API_TOKEN`; gaps (`gapIntentionalDisabling: true`), encounters, loitering inside the Black Sea polygon. |
| 2 | ACLED | `GET acleddata.com/api/acled/read` | `ACLED_EMAIL`/`ACLED_PASSWORD`; OAuth password grant (`/oauth/token`, `client_id=acled`), cookie-login fallback, cursor pagination. No legacy `key=`. |
| 3 | Sentinel Hub (CDSE) | `sh.dataspace.copernicus.eu/api/v1/process` + Catalog | `CDSE_CLIENT_ID`/`CDSE_CLIENT_SECRET`; 256 x 256 px x 10 m UTM chips, float32. openEO helper for server-side medians. |

## Outputs

| Path | Content |
|---|---|
| `data/processed/incidents_corpus.{jsonl,parquet}` | Canonical corpus, exact schema below (Parquet stores `raw_metadata` as a JSON string) |
| `data/processed/records_prededupe.{jsonl,parquet}` | Same schema before event-level dedup (audit trail) |
| `data/processed/gpsjam_hex_daily.parquet`, `gnss_hex_metrics.csv` | Cell x day GNSS grid with coverage status; per-cell chronic metrics |
| `data/processed/cdse_scenes.parquet`, `run_status.json` | Scene index for hotspots; per-source fetch status |
| `data/outputs/zone_stats.csv` | 8 zones ranked by Composite Threat Index, category breakdown, GNSS metrics |
| `data/outputs/h3_hotspots.csv` | Top-20 res-4 cells: centroid, zone, nearest landmark, incidents, GNSS, CDSE scene counts |
| `data/outputs/weekly_trends.csv` | Zone x week incidents per category + jamming, spike flags |
| `data/outputs/summary_report.md` | Executive summary, coverage/caveats, CTI formula, ML readiness audit |
| `data/outputs/black_sea_hotspots.png` | Incident density + GNSS interference small multiples |
| `data/ml/h3_weekly_panel.parquet` | 368 cells x ~18 weeks, lags/rolls/ring-1 neighbours, next-week targets, chronological split |
| `data/ml/cv_chips_plan.parquet` | Positive/negative sampling plan (written with `--with-imagery`, even without credentials) |
| `data/ml/cv_chips_manifest.{parquet,jsonl}`, `data/ml/chips/{s1,s2}/<sample_id>/{before,after}.npy` | Tier 3 chips + manifest + quick-looks |
| `data/reference/black_sea_zones.geojson` | Zone polygons (clipped to the marine/coastal mask), mask, sea polygon, bbox |

Corpus schema: `incident_id` (SHA-256), `source`, `timestamp_utc`, `lat`, `lon`, `geo_precision`
(`exact|port_level|zone_centroid|h3_cell`), `h3_res4`, `named_zone`, `threat_category`, `title`, `summary`,
`source_url`, `confidence`, `mention_count`, `raw_metadata`. Source `gdelt_events` is an addition to the
requested list (GDELT Events exports, which replace the retired GEO API).

## Method notes

* **Scope mask.** Records must fall in the bbox *and* the sea + ~30 km coastal strip (+ Danube Delta); inland
  events in the bbox (Kherson, Anatolian interior) are counted as out-of-scope, not dumped into `central_offshore`.
* **Geocoding.** Explicit coordinates (NAVTEX formats `42-53.9 N 30-00.8 E`, `41 55.13 N – 035 30.33 E`, DMS,
  decimal, DDMM.m) -> `exact`; 68-place gazetteer -> `port_level`; regions/directions ("north-western Black Sea")
  -> `zone_centroid`. A bare "Black Sea" is left unmapped on purpose. GDELT geocodes on the generic Black Sea
  feature or on capitals (statement locations such as Istanbul) are re-geocoded from the article URL.
* **Dedup.** GDELT records sharing zone + category, within 48 h, with title similarity >= 0.35
  (0.5 Jaccard + 0.5 overlap) collapse into one incident with `mention_count` = summed mentions; NAVTEX
  re-broadcasts collapse at 72 h / 0.60.
* **GNSS.** `bad_ratio = bad / (good + bad)` on days with >= 3 aircraft; chronic score = 100 x share of observed
  days with ratio > 0.10 x mean ratio; NaN below 7 observed days (missing flights != zero jamming).
* **Composite Threat Index** and hotspot score formulas are printed in `summary_report.md` and `src/analyze/stats.py`.
* **ML leakage control.** Panel features use weeks <= t, targets week t+1 only, chronological split. CV splits use
  H3 res-3 spatial blocks ordered by time; negatives inherit their positive's split and spatial negatives come only
  from blocks not used by another split.

## Training hooks

```python
from src.ml.dataset import ChipPairDataset, load_panel_xy
ds = ChipPairDataset("data/ml/cv_chips_manifest.parquet", split="train", sensor="s1")   # torch tensors if torch installed
X, y = load_panel_xy(target="target_any_incident_next_week", split="train")              # LightGBM-ready
```

openEO server-side median baseline for one chip:
`python -m src.imagery.openeo_helper --sensor s1 --lat 46.49 --lon 30.74 --start 2026-08-01 --end 2026-09-30 --out data/ml/baselines/odesa_s1.tif`
