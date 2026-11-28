# Technical details - Black Sea maritime threat monitor

Countering transnational crime, smuggling and hybrid threats in the Black Sea with EU space data
(Copernicus Sentinel-1/2, Galileo/EGNOS integrity proxy) fused with OSINT. A local, reproducible Python
pipeline - no web app, server or database - that answers three operational questions:

1. **Where are the hotspots?** A deduplicated multi-source incident corpus ranked by zone and H3 cell.
2. **Where should we look next week?** A next-week forecaster per H3 cell (incidents, drones, GNSS jamming spikes).
3. **Which vessels are hiding?** A Sentinel-1 radar vessel detector (works through clouds, day and night) whose
   detections are matched against AIS to flag vessels that do not broadcast their identity, plus a map of where
   Sentinel-1 itself is blinded by electronic warfare.

**Snapshot of the one-year run (28 Nov 2025 - 27 Nov 2026):**

| Finding | Number |
|---|---|
| Most affected zone (Composite Threat Index) | Odesa - Snake Island corridor, CTI 100, 179 unique incidents, dominant threat drones |
| Vessels seen by Sentinel-1 radar (GFW detections) | 68,584, of which **50.5 % had no AIS** |
| No-AIS share by zone | Crimea/Kerch 83 %, Odesa 83 %, eastern ports 71 % vs Romania 20 %, Bulgaria 15 % |
| Next-week GNSS jamming-spike forecast | **42 %** of the 20 flagged cells hit (chance 14 %), vs 33 % for the best fair rule (rebound) |
| Our Sentinel-1 vessel detector (YOLO11) | mAP50 0.94 on held-out months, 100 % of vessel chips found, 0 false alarms on empty sea |
| Sentinel-1 blinded by radio interference (electronic warfare) | Kerch Strait **49 % of days**; eastern basin 10.6 %, Crimea/Azov 9.3 % of cell-days vs Romania/Odesa ~0.1 % |
| Interference is predictable | a cell with interference this week has it again next week in 60 % of cases (base rate 11 %) |

![Incident density and GNSS interference per H3 cell](img/hotspots_map.png)

![Vessels detected by our model vs AIS, 20-26 Nov 2026](img/dark_vessels_gallery.png)

---

## Quick start

```bash
cd blacksea-threat-pipeline
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # + requirements-ml.txt for torch / lightgbm / openeo
cp .env.example .env                       # optional credentials, see below

python run_pipeline.py --days 120                                   # Tier 1 (+ Tier 2 if .env) -> everything
python run_pipeline.py --days 365 --end-date 2026-11-27 --skip-fetch # offline rebuild from data/raw (no API calls)
python run_pipeline.py --days 120 --with-imagery                    # + Sentinel-1/2 change-detection chips
```

| Credential (`.env`) | Unlocks | Free? |
|---|---|---|
| none | GDELT, GPSJam, SeaLagom NAVAREA III, NGA ASAM, CDSE catalogue | yes |
| `GFW_API_TOKEN` | GFW events + **Sentinel-1 SAR vessel detections + hourly AIS presence** | yes |
| `ACLED_EMAIL`, `ACLED_PASSWORD` | ACLED conflict events (OAuth, no legacy `key=`) | account with API access |
| `CDSE_CLIENT_ID`, `CDSE_CLIENT_SECRET` | Sentinel Hub imagery: chips, vessel scans, RFI mosaics | yes (monthly PU quota) |

Useful flags: `--end-date`, `--sources gpsjam,navarea` (fetch subset), `--gdelt-events off|backfill|full`,
`--no-catalog`, `--no-forecast`. `GDELT_DOC_REQUEST_BUDGET=40` caps the throttled GDELT DOC crawl per run.

## How it fits together

```
 OSINT / warnings          GNSS integrity          Vessels (radar + AIS)           Sentinel imagery
 GDELT Events/DOC          GPSJam H3 daily         GFW events, SAR detections,     CDSE catalogue, Sentinel Hub
 NAVAREA III, NGA, ACLED   (ADS-B degradation)     hourly AIS presence             (S1 GRD, S2 L2A, SCL)
          |                        |                         |                              |
          v                        v                         v                              v
   normalise + geocode     cell x day coverage      dark-vessel density            chips / tiles / daily mosaics
   (mask, zones, H3)       (missing != zero)                 |                              |
   dedupe (mention_count)          |                         |                 +------------+-------------+
          |                        |                         |                 |            |             |
          +-----------+------------+-------------+-----------+           YOLO11 vessel   change pairs   RFI map
                      v                          v                       detector (Kaggle)  (S1/S2)     (EW)
          zone_stats / h3_hotspots /   H3 x week panel -> next-week          |
          weekly_trends / report        forecaster + watchlist          dark-vessel scan (radar vs AIS)
```

---

## 1. Hotspots: incident corpus and zone ranking

Every source is normalised into one schema (`incident_id` SHA-256, `source`, `timestamp_utc`, `lat`, `lon`,
`geo_precision`, `h3_res4`, `named_zone`, `threat_category`, `title`, `summary`, `source_url`, `confidence`,
`mention_count`, `raw_metadata`), restricted to the sea plus a ~30 km coastal strip, assigned to 8 named zones and
H3 res-4 cells, and deduplicated (40 articles about one drone strike become one incident with `mention_count` 40).
The one-year corpus has 31,170 rows: 796 incidents (565 geolocated), 25,173 jammed GPSJam cell-days and
5,201 offshore loitering events (context layers, not counted as incidents).

**The main OSINT source is the GDELT Events export** (755 of the 780 news/warning incident records; GDELT DOC adds 9,
NAVAREA III 16). Its positions come from GDELT's own geocoder, refined from the article title/URL with a 68-place
gazetteer that prefers the place named as the event location ("off Odesa", "near Sulina") over origins and
destinations ("departing Constanta", "bound for Varna"). When ACLED is configured, a GDELT record matching a verified
ACLED event (same zone and category, <= 48 h, <= 30 km) is folded into the ACLED record (its `mention_count` added).
No ACLED account was available for this run, so ACLED contributes nothing to the numbers here.

| # | Zone | CTI | Incidents | Dominant threat | GNSS severity | Radar vessels | No AIS | S1 interference |
|---|---|---|---|---|---|---|---|---|
| 1 | Odesa - Snake Island | 100.0 | 179 | drones | 35.5 | 852 | 83 % | 0.1 % |
| 2 | Crimea - Kerch - Azov | 56.6 | 105 | drones | 33.8 | 11,828 | 83 % | 9.3 % |
| 3 | Danube Delta / RO-UA border | 49.1 | 77 | drones | 18.8 | 3,805 | 20 % | 0 % |
| 4 | Eastern ports (Novorossiysk - Batumi) | 41.3 | 123 | drones | 8.8 | 9,078 | 71 % | 10.6 % |
| 5 | Constanta & Romanian EEZ | 21.5 | 9 | drones | 25.4 | 6,288 | 20 % | 0.1 % |
| 6 | Central Black Sea & Anatolian coast | 18.8 | 33 | drones | 14.9 | 23,011 | 51 % | 1.5 % |
| 7 | Bulgarian coast & EEZ | 16.9 | 23 | drones | 14.1 | 4,483 | 15 % | 1.0 % |
| 8 | Northern Bosphorus approaches | 2.3 | 16 | smuggling | 2.6 | 9,239 | 35 % | 0 % |

CTI = 100 x (0.40 severity-weighted incidents + 0.20 incident density + 0.30 GNSS chronic severity + 0.10 media
volume), each min-max scaled across zones - formula and weights in `data/outputs/summary_report.md`. In the map
above, hatched cells had too few flights to judge GNSS interference: *no coverage is not the same as no jamming*.

## 2. Where to look next week: the forecaster

`src/ml/forecast.py` trains gradient boosting (LightGBM when available, else scikit-learn HistGradientBoosting) on a
leakage-free `(H3 cell, week)` panel - lags, 4-week rolls, ring-1 neighbours, GNSS jamming dynamics, GFW
behaviour, radar dark-vessel counts, Sentinel-1 interference. Weeks are 7-day blocks counted back from the end of the
data, so the week the forecast starts from is always complete. Training uses the first 36 weeks, model choice the
next 8 (validation), and every number below comes from the last 8 (test), which nothing was tuned on.

Four targets per cell for the following week:

| Target | Meaning | Base rate (test) |
|---|---|---|
| incident | any incident (news, warnings) | 2.1 % |
| drone | a drone incident | 1.5 % |
| jammed | >= 10 % of aircraft GNSS-degraded (level; chronic cells count) | 58 % |
| jamming spike | >= 10 % and >= 5 points above the cell's own last-4-weeks mean (a sudden rise) | 14 % |

Every target is compared with rules that need no model: *same as this week*, *4-week average*, *the cell's own
history* (how often it had the event before) and, for spikes, a *rebound* rule (cell currently below its long-run
jamming level). "Same as this week" is not a fair rule for spikes: a chronically jammed cell (95 % every week) cannot
spike by definition, so ranking by current level puts the least eligible cells first.

![Forecast skill vs the best simple rule](img/forecast_skill.png)

| Test weeks, precision@20 | Model | Same as this week | 4-week average | Cell history | Rebound |
|---|---|---|---|---|---|
| incident | 17.5 % | 13.8 % | **22.5 %** | 21.3 % | - |
| drone | 15.0 % | 11.3 % | **18.8 %** | **18.8 %** | - |
| jammed | **100 %** | 98.1 % | 96.9 % | 96.9 % | - |
| jamming spike | **41.9 %** | (24.4 %) | (23.8 %) | 29.4 % | 33.1 % |

- **GNSS jamming spikes are predictable beyond simple rules**: 42 % of the 20 flagged cells spike the next week
  (chance 14 %, best fair rule 33 %). This is the EGNOS/Galileo use case: warn where navigation is about to degrade.
- **"Jammed" is easy** because jamming is chronic: last week's level is already 98 % right; the model adds little.
- **Incidents and drones: a simple rule wins.** The cell's own history or the 4-week average beat the model, so the
  watchlist uses the rule for these targets (picked on the validation weeks). Labels come from news: the honest
  message is "where activity recurs", not "where the next attack will be".
- **Why complete weeks matter:** a partial last week (e.g. 4 days of a calendar week) has low counts, looks like a
  quiet week and makes the following week look like a spike. Counting weeks back from the end of the data keeps
  every week the forecast starts from at 7 days.
- **Scores are rankings, not probabilities.** Class weighting pushes raw model scores to 0.9+ even when few flagged
  cells hit. The watchlist reports `risk_score` (ordering only) and `expected_hit_rate`, the hit rate of that rank
  band on the test weeks (ranks 1-5 / 6-10 / 11-20).
- **Satellite features add nothing measurable here**: removing the Sentinel-1 interference or the radar vessel
  features moves test precision@20 by at most 2.5 points, inside the noise of 8 weeks. Their value is the maps.
- Output for 27 Nov - 3 Dec 2026 (`data/outputs/next_week_watchlist.csv`): incidents - Odesa, Novorossiysk, Izmail,
  Sochi, Tuapse; jamming spikes - Bilhorod-Dnistrovskyi, **Neptun Deep**, open sea SW of Sevastopol, off Sfantu
  Gheorghe, west of Cape Tarkhankut.

## 3. Which vessels are hiding: Sentinel-1 radar vessel detection

### What "vessel without AIS" means
AIS is the radio transponder through which a ship broadcasts its name, identifier, flag, GPS position, speed and
course. It is mandatory for large and passenger ships, not for small boats. Radar sees a hull whether or not it
cooperates, so **radar detection with no AIS signal nearby in time and space = a non-cooperative vessel worth
checking**. Not automatically illegal: small boats are exempt, warships rarely broadcast (Sevastopol), ships
entering Ukrainian ports switch AIS off for safety (Odesa). The remainder - shadow-fleet tankers, smuggling,
illegal fishing - is what Challenge #3 is about. GFW found **zero** intentional AIS-gap events in the Black Sea in
a year, so here dark vessels can only be found by radar.

### Training data from Global Fishing Watch labels
68,584 GFW Sentinel-1 detections (position +- 1 km, AIS-matched or not) are the labels. For a balanced sample
(8 zones x with/without AIS) a 2.56 km Sentinel-1 chip is cut at 10 m/px from the pass of that day that localises
the most GFW detections (morning and evening passes are tried separately), and the vessel is localised with a
calibrated CFAR (peak >= 9 dB above the sea inside the GFW cell, >= 15 dB anywhere). Result: 672 chips, 923 labelled
vessels, chronological split (train to Aug 2026, val Aug-Sep, test 24 Sep - 24 Nov: 155 chips, 248 vessels). Clouds
are irrelevant: this is radar. Trying both passes of the day matters: a whole-day request returns only the latest
pass, which loses ~10 % of the vessel chips (mostly morning detections).

![Random sample of training labels](img/cv_training_labels.png)

```bash
python -m src.cv.build_dataset --positives 600 --negatives 400   # ~670 chips, ~490 PU; needs CDSE + GFW tokens
# upload data/cv/blacksea_s1_vessels.zip as a Kaggle Dataset, run notebooks/kaggle_train_vessel_detector.ipynb
# (one T4 GPU, AdamW lr 0.001 cosine, AMP off, class "vessel"; Internet on), put blacksea_vessel_yolo11s.onnx in models/
```

### Model: YOLO11s fine-tuned on Kaggle (one T4)

| Held-out test (2 months, 155 chips, 248 vessels) | Value |
|---|---|
| mAP50 / mAP50-95 | 0.94 / 0.64 |
| Box precision / recall (local ONNX check, `python -m src.cv.evaluate`) | 0.917 / 0.931 |
| Vessel chips found - all / with AIS-dark vessels | 100 % / 100 % |
| False alarms on empty-sea chips | 0 % |

On the same test chips, a model trained on whole-day (single-pass) chips with 2-GPU mixed precision scores 0.913 /
0.891 and finds 96.9 % of vessel chips.

| Labels (test batch) | Model predictions (same images) |
|---|---|
| ![test labels](img/cv_test_labels.jpg) | ![test predictions](img/cv_test_predictions.jpg) |

![Training curves](img/cv_training_curves.png)

150 epochs on one T4 (AdamW, cosine schedule, full precision): after ~25 warm-up epochs the validation curves are
stable. The validation set is small (60 chips), so the test set (248 vessels) is the reliable number.
**Honest limitation:** on the 57 chips where GFW saw a vessel but CFAR found nothing (faint or small targets), the
model finds a vessel inside the GFW cell in 44 % (AIS-dark: 32 %) - faint/small boats need their own labels (next
step: more chips, point labels for faint targets).

### Dark-vessel scan (radar vs AIS)
`python -m src.cv.detect --top-hotspots 10 --days 14` fetches every Sentinel-1 pass over the targets as 10 x 10 km
tiles (catalogue slices < 2 min apart are one pass; each pass is requested for its own +-5 min window), blanks land
with a Sentinel-2 SCL water mask, runs the detector on overlapping 256 px windows, merges boxes across window seams
(NMS + centre-inside suppression) and checks GFW hourly AIS presence (+-1 h, +-1.5 km). Passes blinded by
interference (`rfi_suspected`) or at the noise floor almost everywhere (`no_data`) are logged, not counted as
"0 vessels". Detections <= 60 m apart on different passes are one object; an object at the same spot in >= half of
the passes on >= 3 days is flagged `persistent` (a ship moored all week or a fixed structure such as a pier or
floating boom - radar alone cannot tell them apart). Week of 20-26 Nov 2026 (score >= 0.35): Constanta anchorage
35 of 38 objects matched to AIS, Sevastopol 0 of 13 (6 passes; 3 persistent), Odesa 0 of 7, Novorossiysk/CPC 3 of
19, Bosphorus 0 of 5 (2 usable passes - too few to judge), Kerch 3 of 4 passes blinded (gallery at the top). Matching is reliable for anchored or slow vessels;
fast vessels in shipping lanes can be over-flagged because AIS presence has one position per hour.

## 4. Electronic warfare: where Sentinel-1 is blinded (RFI)

Ground emitters in C-band (military radars, jammers) saturate Sentinel-1: open water normally returns VH -30 to
-36 dB, interference shows up as bright horizontal stripes or white patches. The scanner logs such passes as
`rfi_suspected` instead of reporting "0 vessels" (Kerch Strait: sea VV +5.8, +0.2, -1.3 dB on 3 of 4 passes).
`python -m src.ingest.s1_rfi --days 365` builds one ~1 km VH mosaic per day for the whole basin (~1.2 PU/day)
and counts, per H3 cell and day, the share of offshore pixels above -15 dB.

![Daily Sentinel-1 VH mosaics with interference stripes](img/rfi_daily_mosaics.png)

Sea pixels come from a Sentinel-2 SCL water mask eroded ~2 km from land (the coarse coastline polygon let land strips
near Trabzon and Samsun pass as sea and created false "100 % interference" cells; the water mask removed them).
A cell-day is affected when >= 5 % of its sea pixels exceed VH -15 dB. One year, 365 daily mosaics, ~440 PU:

![Share of days with Sentinel-1 interference per H3 cell, one year](img/rfi_frequency_map.png)

- **Where**: Kerch Strait 49 % of observed days, Sea of Azov near Taganrog/Temryuk ~32 %, Russian/Abkhaz coast near
  Sochi-Sukhumi ~26 %, west of Crimea; by zone eastern basin 10.6 %, Crimea/Kerch/Azov 9.3 %, central 1.5 %,
  Bulgaria 1.0 %, Odesa and Romania ~0.1 %, Danube Delta and Bosphorus 0 %.
- **Predictable**: a cell with interference this week has it again next week in 60 % of cases vs 11 % base rate
  (x5.5) - last weeks' map is a good forecast of next week's radar blind spots.
- **Complementary to GNSS jamming**: per-cell rank correlation with the GPSJam chronic score is only 0.21, so it adds
  an independent electronic-warfare layer (C-band radar interference vs GNSS jamming measured from aircraft).
- **As a forecaster feature** it adds nothing measurable (test precision@20 within +-2.5 points with or without
  it) - its value is the map itself.

Why it matters: emitters sit at fixed military sites, so interference is persistent and predictable; it marks
active electronic warfare (complementary to GNSS jamming) and the places where satellite radar monitoring is
unreliable - exactly where in-situ sensors (Kineis satellite-IoT buoys) or patrols add value.

## 5. Bi-temporal change pairs (Sentinel-1/2)

`--with-imagery` also builds before/after chip pairs (S1 VV/VH dB float32, S2 6 bands + SCL, cloudy S2 rejected
below 80 % clear pixels) with matched temporal and spatial negatives and a leakage-free spatial-block split -
80 pairs so far, loader in `src/ml/dataset.py`. The example below shows an open-sea pair where ships appear after;
the uniform shift in the difference panel is sea state (wind), which is why the change score is median-normalised.
News-geocoded positives often fall on a port or city centre, so these labels are weak; the vessel detector above
is the stronger computer-vision product.

![Example Sentinel-1 before/after pair with detected targets](img/eo_change_pair_example.png)

---

## Data sources (verified 2026-11)

| Tier | Source | Endpoint | Notes |
|---|---|---|---|
| 1 | GDELT Events | `data.gdeltproject.org/events/YYYYMMDD.export.CSV.zip` | Geocoded CAMEO 18/19/20 events, whole window; generic "Black Sea" and capital-city geocodes re-geocoded from the URL. |
| 1 | GDELT DOC 2.0 | `api.gdeltproject.org/api/v2/doc/doc` | 6 place x 2 threat groups (queries <= 200 chars), adaptive slicing, >= 5.5 s spacing + 429 backoff, resumable. Heavily throttled per IP (~1 call per several minutes observed). |
| 1 | GDELT GEO 2.0 | `api.gdeltproject.org/api/v2/geo/geo` | HTTP 404 (retired); detected and recorded. |
| 1 | GPSJam | `gpsjam.org/data/YYYY-MM-DD-h3_4.csv` | Daily H3 res-4 ADS-B degradation; missing flights kept distinct from zero jamming; empty suspect-day files skipped. |
| 1 | SeaLagom NAVAREA III + NAVTEX | `www.sealagom.com/api/v2/messages/` | Numeric `navarea_id=3`; free tier = warnings in force, text only -> positions regex-parsed; routine notices filtered. |
| 1 | NGA MSI ASAM | `msi.nga.mil/api/publications/asam` | HTTP 503 from this network; retried and recorded. |
| 1 | CDSE OData catalogue | `catalogue.dataspace.copernicus.eu/odata/v1/Products` | S1 / S2 scene counts for hotspots, no auth. |
| 2 | GFW events | `gateway.api.globalfishingwatch.org/v3/events` | 201 on success; 0 intentional AIS gaps; pair-trawling encounters dropped; offshore cargo loitering as context. |
| 2 | GFW 4Wings | `.../v3/4wings/report` | `public-global-sar-presence` (radar detections, matched / unmatched) and `public-global-presence` (hourly AIS). |
| 2 | ACLED | `acleddata.com/api/acled/read` | OAuth password grant, cookie fallback, cursor pagination (adapter tested against mocked responses). |
| 3 | Sentinel Hub on CDSE | `sh.dataspace.copernicus.eu/api/v1/process` + Catalog | Chips, 10 km scan tiles, daily RFI mosaics, S2 SCL land mask. Copernicus DEM answered 403 for this account. |

## Outputs

| Path | Content |
|---|---|
| `data/processed/incidents_corpus.{jsonl,parquet}` | Canonical corpus (schema above) |
| `data/outputs/zone_stats.csv`, `h3_hotspots.csv`, `weekly_trends.csv` | Zone ranking, top-20 cells, week x zone trends with spike flags |
| `data/outputs/summary_report.md` | Executive report: ranking, coverage and caveats, formulas, ML readiness |
| `data/outputs/forecast_eval.csv`, `next_week_watchlist.csv` | Forecaster vs rules; top-20 cells per target for next week |
| `data/processed/gfw_sar_detections.parquet` | GFW radar vessel detections, AIS-matched or not |
| `data/cv/blacksea_s1_vessels.zip` | YOLO dataset (PNG chips, boxes, metadata, data.yaml) |
| `notebooks/kaggle_train_vessel_detector.ipynb`, `models/*.onnx` | Training notebook and exported detector |
| `data/outputs/sar_vessel_scan.csv`, `sar_scan_tiles.csv`, `sar_dark_vessels_gallery.png` | Dark-vessel scan: vessels, per-pass status (incl. RFI), figure |
| `data/processed/s1_rfi_cell_daily.parquet`, `data/outputs/s1_rfi_map.png` | Sentinel-1 interference share per H3 cell and day; one-year map |
| `data/ml/h3_weekly_panel.parquet`, `cv_chips_manifest.parquet` | ML panel (368 cells x 53 weeks) and change-pair manifest |
| `data/reference/black_sea_zones.geojson` | Zone polygons, marine mask, sea polygon, bbox |

## Method notes and limitations

* **Scope mask**: bbox AND sea + ~30 km coast (+ Danube Delta); inland events are out of scope, not "central sea".
* **Geocoding**: explicit coordinates -> `exact`; 68-place gazetteer -> `port_level` (the place introduced as the
  event location wins over origins/destinations); regions -> `zone_centroid`; a bare "Black Sea" stays unmapped on
  purpose.
* **Dedup**: within GDELT (48 h, same zone/category, title similarity) and within NAVAREA; GDELT -> ACLED folding when
  ACLED is configured.
* **News labels are weak**: GDELT positions are where coverage concentrates, not exact event locations.
* **GNSS**: GPSJam measures aircraft ADS-B degradation - a proxy for jamming exposure, not a ship receiver;
  northern/eastern airspace is closed, so coverage there is low.
* **AIS matching** uses one AIS position per vessel per hour - reliable for anchored vessels, conservative for fast ones.
* **ML leakage control**: panel features use weeks <= t and targets week t+1 with a chronological split;
  `mean_eo_change_score` stays in the panel for analysis but is not a model input (chip locations were chosen from
  full-window hotspots). CV uses a chronological split (vessel detector) or H3 res-3 spatial blocks ordered by time
  (change pairs).
* **Sentinel-1 passes**: requests use the exact pass (+-5 min around the acquisition time), never a whole day - a
  whole-day "most recent" mosaic returned the evening pass for a morning acquisition, double-counting vessels and
  checking AIS 12 h off.

## Verify

```bash
less data/outputs/summary_report.md
column -s, -t < data/outputs/zone_stats.csv | cut -c1-200 | head -9
column -s, -t < data/outputs/next_week_watchlist.csv | cut -c1-160 | head -21
python -c "import pandas as pd; c=pd.read_parquet('data/processed/incidents_corpus.parquet'); print(len(c)); print(c.source.value_counts())"
python -c "import json; print(json.dumps(json.load(open('data/processed/run_status.json')), indent=1))"
open docs/img/*.png
```

## Training hooks

```python
from src.ml.dataset import ChipPairDataset, load_panel_xy
ds = ChipPairDataset("data/ml/cv_chips_manifest.parquet", split="train", sensor="s1")   # torch tensors if torch installed
X, y = load_panel_xy(target="target_jamming_spike_next_week", split="train")             # LightGBM-ready
```

openEO server-side median baseline for one chip:
`python -m src.imagery.openeo_helper --sensor s1 --lat 46.49 --lon 30.74 --start 2026-08-01 --end 2026-09-30 --out data/ml/baselines/odesa_s1.tif`
