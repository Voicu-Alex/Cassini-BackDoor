# Contracts

The only place where an interface between the modules of Dobrogea Shield is defined: files, messages, the 23-byte frame, shared enums, environment variables and entry points. Change it on `main` in its own commit **before** or together with the code that implements the change, and stage it by path (`git add docs/CONTRACTS.md`, decision 0011).

Version: v0.1, 2026-11-28. The content was copied from `PROJECT_PLAN.md` §10.3 and §14 and from `ARCHITECTURE_FLOW.md` §4 at commit `897be6d`, and from the files committed under `Machine Learning/`. Those sections now link here instead of repeating it (decision 0018), so an interface is changed in this file and nowhere else.

**What belongs here:** anything that crosses a module boundary: a file, a message, the frame, a value two modules must spell the same way, the transport that carries it. **What does not:** how a module computes what it sends, such as the noise gates, the tiering formula or the fusion rules. That is method. It stays in the module's section of the plan, and [Rules that read these contracts](#rules-that-read-these-contracts) says where.

Each contract is **built** (a producer exists in the repo) or **planned** (written in the plan, no code yet). What the plan leaves undefined is listed under [Open points](#open-points). Don't guess those: ask the owner and write the answer here.

## Modules
| Module | Owner | Produces | Consumes | Status |
|---|---|---|---|---|
| C1 Space layer (`Machine Learning/`) | Flavius | C1 files | Copernicus, Global Fishing Watch, GPSJam, GDELT, NAVAREA III | built |
| A Site map and tiers | Omar | `sites.geojson`, `spillover.geojson` (proposed), `nodes_plan.geojson` | C1 files, `incidents_corpus.jsonl`, OSM, GHSL | `sites.geojson` built (first pass); `nodes_plan.geojson` built (first pass, 199 nodes in three layers, decisions 0050, 0053) |
| B Edge node and Kinéis uplink (`module_b/`) | Ciobo | 23-byte frame | `nodes_plan.geojson`, Galileo PPS, EGNOS, OSNMA | built (firmware `Cassini_Drone_Node.ino`, `ABCL Converter.json`, `selftest.py`, `build.py`; `module_b/README.md`, decisions 0064 to 0067) |
| C2/C3 Acoustic ML (`module_c/`) | Flavius | `detection` | 23-byte frame, velocity feedback | built (v0: trained on synthetic and public recordings, `module_c/README.md`) |
| D Tracker (`tracker/`) | Voicu | `track`, velocity feedback, `replay.json` (proposed) | `detection`, `sites.geojson`; `sar_vessel_scan.csv` (not read yet, open point 13); `nodes_plan.geojson` (simulator and red team only) | built (first pass: run on simulated detections and on Module C's recorded ones, `tracker/README.md`, decisions 0056 to 0062 and 0071) |
| E Fusion, alerts, dashboard | not assigned (plan §22.4; the plan suggests Omar for the map UI and Voicu for the server) | alerts, dashboard, damage report | `track`, `sites.geojson`, C1 files | planned |

## Hops
| # | From → to | Contract | Transport | Fallback |
|---|---|---|---|---|
| 0 | C1 → A, D, E | [C1 files](#c1-files-hop-0) | files committed in `Machine Learning/data/outputs/` | the committed one-year outputs |
| 1 | A → B | [`nodes_plan.geojson`](#nodes_plangeojson-hop-1) | file in the repo: `module_a/out/nodes_plan.geojson` | manual coordinates around the demo site (for example Constanța Port, Petromidia or Neptun Deep) |
| 2 | A → D, E | [`sites.geojson`](#sitesgeojson-hop-2) | file in the repo: `module_a/out/sites.geojson` | the committed file |
| 3 | B → C2/C3 | [23-byte frame](#23-byte-frame-hop-3) | Kinéis KIM1 `AT+TX` → Kinéis satellites → Verhaert Connect (AllThingsTalk MQTT), decoded with `ABCL Converter.json` | USB serial or a local JSON bridge; replay of recorded frames |
| 4 | C2/C3 → D, E | [`detection`](#detection-hop-4) | "WebSocket/HTTP", not fixed (open point 1) | recorded frames replayed through live inference |
| 5 | D → C2/C3 | [velocity feedback](#velocity-feedback-hop-5) | "internal pub/sub", not fixed (open point 1) | C uses the node's own `doppler_slope` (byte 9) and the Doppler-invariant harmonic ratios (H₂ − H₁ and H₄ − H₂) only |
| 6 | D → E | [`track`](#track-hop-6) | "WebSocket/HTTP", not fixed (open point 1) | constant-velocity Kalman baseline |
| 7 | E → operators, MApN, STS, ISU, insurers | live map (H3 forecast, dark vessels, sites, tracks), alert cards, interference map, damage report (PDF, GeoJSON) | FastAPI with a Leaflet or Streamlit UI | recorded video of the scripted replay (plan §17) |
| 8 | A → E | [`spillover.geojson`](#spillovergeojson-hop-8) (proposed, open point 14) | file in the repo: `module_a/out/spillover.geojson` | the committed file |
| 9 | A → E | [`zones_of_interest.geojson`](#zones_of_interestgeojson-hop-9) (proposed, open point 15) | file in the repo: `module_a/out/zones_of_interest.geojson` | the committed file |
| 10 | D → E | [`replay.json`](#replayjson-hop-10) (proposed, open point 16) | files written by `python -m dtrack.replay [--scenario sea]` in `tracker/`: `tracker/out/replay/replay.json` and `replay_sea.json` | the same file is the fallback of hops 4 and 6 for the dashboard |
| 11 | A → B (and C, E) | [`sea_nodes.geojson`](#sea_nodesgeojson-hop-11) (proposed, open point 19) | file in the repo: `module_a/out/sea_nodes.geojson` | the committed file |

## Conventions
- Times are UTC, ISO-8601.
- Exchanged coordinates are WGS84 (EPSG:4326). Computation uses a metric projection; the plan's example is UTM 35N (EPSG:32635).
- Distances are in metres, speeds in m/s, angles in degrees, frequencies in Hz.
- ID formats are shown only by example: node `AC-03`, track `TRK-0042`, site `S-017`, sound event `evt-000123`.
- H3 cells are resolution 4, written as the 15-character index (`841e5ddffffffff`), in a column named `h3_res4`.

## Environment variables
Only C1 reads any. All are optional and come from `Machine Learning/.env` (template: `Machine Learning/.env.example`). Never commit the values.
| Name | Used by | Notes |
|---|---|---|
| `GFW_API_TOKEN` | C1 | Global Fishing Watch API v3: events, Sentinel-1 radar detections, hourly AIS presence. Without it `src.cv.detect` writes `ais_checked = False` |
| `CDSE_CLIENT_ID`, `CDSE_CLIENT_SECRET` | C1 | Copernicus Data Space OAuth client for Sentinel Hub imagery: training chips, 10 km scan tiles, daily interference mosaics, the Sentinel-2 water mask. `src.cv.detect` needs it |
| `ACLED_EMAIL`, `ACLED_PASSWORD` | C1 | ACLED conflict events. Not used in the committed run |
| `SEALAGOM_API_TOKEN` | C1 | NAVAREA III warnings. Without it the anonymous free tier applies (100 calls a day) |
| `GDELT_SOURCE_LANG`, `GDELT_DOC_REQUEST_BUDGET`, `SEALAGOM_COASTAL_IDS`, `SH_CATALOG_URL` | C1 | Optional tuning. Defaults in `Machine Learning/src/config.py` |

## Entry points
Run from `Machine Learning/` (C1). Module C2/C3 and Module B run from the repo root (tables below the C1 one). Module E has none yet. Module D runs from `tracker/` (table below Module C's). Module A: `python module_a/build.py` from the repo root (setup in `module_a/README.md`). It fetches OSM and the GHSL tile into `module_a/raw/` on the first run, reads the C1 files, and rewrites `sites.geojson`, `spillover.geojson`, `zones_of_interest.geojson`, `map.html` and `report.md` in `module_a/out/`. Then `python module_a/place_nodes.py` reads `out/sites.geojson`, fetches the Copernicus DEM GLO-90 tiles into `module_a/raw/dem/` and measures the node's detection curve with `module_c` (cached in `module_a/raw/pd_curve.json`, about 10 min) on the first run, and writes `out/nodes_plan.geojson`, `out/coverage_curve.png`, `out/nodes_report.md` and `out/nodes_map.json`, then redraws `out/map.html` (decisions 0049, 0054). `python module_a/build.py --map-only` redraws the map alone, without the Monte Carlo. Then `python module_a/place_sea.py` reads `out/sites.geojson` and `out/nodes_plan.geojson`, measures the Shahed-class curve once (cached in `module_a/raw/pd_shahed.json`, a few minutes), fetches offshore OSM features into `module_a/raw/osm_sea.json`, and writes `out/sea_nodes.geojson`, `out/sea_assets.geojson` and `out/sea_report.md`, then redraws `out/map.html` (decisions 0069, 0070).
| Command | Does |
|---|---|
| `python run_pipeline.py --days 365` | Fetches the sources and builds the incident corpus, the zone and cell rankings, the weekly panel, the forecast and the report |
| `python run_pipeline.py --days 365 --end-date 2026-11-27 --skip-fetch` | Rebuilds every output from `data/raw` with no network calls |
| `python -m src.cv.detect --top-hotspots 10 --days 14` | Scans recent Sentinel-1 passes and writes `sar_vessel_scan.csv` and `sar_scan_tiles.csv`. `--detector auto\|yolo\|cfar`, `--conf` (default 0.35) |
| `python -m src.cv.evaluate --model models/blacksea_vessel_yolo11s.onnx` | Box and chip metrics of one or more ONNX detectors on the same test chips |
| `python -m src.ingest.s1_rfi --days 365` | Builds the daily Sentinel-1 interference mosaics |
| `python -m src.cv.build_dataset --positives 600 --negatives 400` | Builds the YOLO training set |
| `python docs/make_figures.py --gallery --cv` | Rebuilds the figures in `Machine Learning/docs/img/` (`--cv`: training labels and the Kaggle plots in `runs_plots/`) |

Other `run_pipeline.py` flags: `--sources`, `--gdelt-events off|backfill|full`, `--no-catalog`, `--with-imagery`, `--max-pos-chips`, `--neg-ratio`, `--seed`, `--no-forecast`, `--log-level`.

Module C2/C3, from the repo root (setup in `module_c/README.md`):
| Command | Does |
|---|---|
| `python -I module_c/service.py --replay <frames.jsonl> [--out <detections.jsonl>] [--feedback <tracks.jsonl>]` | Frames in (hop 3), one `detection` JSON per line out (hop 4) |
| `cat <serial port> \| python -I module_c/service.py --stdin` | The same from `AT+TX=<46 hex>` lines (USB serial fallback) |
| `python -I module_c/demo.py` | Replays a Gerbera-class decoy and a Shahed-class pass over node AC-03 (`module_c/demo/`, `module_c/out/`) |
| `python -I module_c/build.py` | Trains and evaluates heads 1 and 2 from the recordings in `module_c/raw/` (download steps in `module_c/README.md`); writes `module_c/models/` and `module_c/out/eval/` |
| `python -I module_c/selftest.py` | Codec, physics, node DSP, time rule, TDOA and service checks |

Module D, from `tracker/` (setup in `tracker/README.md`). Until open point 1 is settled it reads and writes JSON lines, as Module C's service does (decision 0056):
| Command | Does |
|---|---|
| `python -m dtrack.run --detections <detections.jsonl> [--tracks <tracks.jsonl>] [--feedback <feedback.jsonl>]` | `detection` lines in (hop 4); one `track` line per confirmed track every `--period` seconds out (hop 6; default 2 s; stdout without `--tracks`). `--feedback` writes the velocity feedback (hop 5), the file `module_c/service.py --feedback` reads. Also `--sites` (default `module_a/out/sites.geojson`, `none` to track without sites), `--coast`, `--filter pf\|ekf`, `--seed` |
| `<detection lines> \| python -m dtrack.run --stdin` | The same on a live stream: the clock runs on from the newest detection |
| `python -m dtrack.evaluate --seeds 0:192 [--world synthetic\|dobrogea] [--sensor assumed\|module_c] [--false-alarms <x>] [--json <file>]` | Simulated flights through the tracker; prints the metrics of plan §12.5 |
| `python -m dtrack.redteam [--sites S-090,S-083] [--kind shahed\|decoy] [--false-alarms <x>] [--json <file>]` | Module A's red-team attacks on `nodes_plan.geojson`, judged by the tracker (decision 0062) |
| `python -m dtrack.replay --out out/replay/replay.json` | Writes `replay.json` (hop 10) |
| `python -m dtrack.figure [--replay <replay.json>] [--at <seconds>]` | Draws one instant of a replay file as a PNG |
| `python -m pytest` | Tests; one of them checks the code against the examples in this file |

Module B, from the repo root (setup and firmware instructions in `module_b/README.md` and `module_b/HARDWARE_DEVICE_PLAN.md`):
| Command | Does |
|---|---|
| `python -I module_b/selftest.py` | Verifies 23-byte C++/Python codec parity (200 random frames, 0 bit errors), `module_b/ABCL Converter.json` 23/23 byte coverage, Edge Gates 1–2 + `HydroKeel` rejection (`0/40` false frames), and 300 m loudspeaker TDOA (`< 1 m` error) |
| `python -I module_b/build.py` | Runs the 5 Outside Judges (§10.7) and 1,000-trial Monte Carlo coastal error-budget simulation; writes `module_b/out/report.md`, `metrics.json`, `error_budget_and_tdoa.png`, and `serial_demo_stream.txt` |
| `Get-Content module_b/out/serial_demo_stream.txt \| python -I module_c/service.py --stdin` | Streams recorded `AT+TX=<46 hex>` firmware frames from Module B directly into Module C's live decoder and ML classifier |

## Shared enums
```
DroneClass     = drone_fixed_wing | drone_multirotor | aircraft_helicopter | vehicle_road | background_wind
PayloadStatus  = armed_or_loaded | unloaded_or_decoy | unknown
Sensor         = acoustic                         # camera_rgb and camera_ir were removed (decision 0016)
TimeSource     = gnss_pps | ntp | free_running
OsnmaStatus    = authenticated | not_available | failed
GnssHealth     = ok | degraded | suspected_jamming | suspected_spoofing
FrameMode      = Snapshot | Pass-By S-Curve | Swarm Batch      # 2 bits; only 01 = Pass-By S-Curve is stated
LoadCategory   = heavy_warhead_40_50kg | none_decoy | light_payload_0_3_3kg | none | unknown   # detection.extra (decision 0034)
AlertLevel     = Watch | Warning | Alert
Tier           = 1 | 2 | 3
NamedZone      = danube_delta_border | constanta_ro_eez | bulgaria_coast_eez | odesa_snake_island
               | crimea_kerch | eastern_black_sea | bosphorus_north | central_offshore
ForecastTarget = incident | drone | jammed | jamming_spike
ForecastMethod = lightgbm | sklearn_hgb | persistence | recent_mean | history | rebound
TileStatus     = ok | rfi_suspected | no_data
SurfaceType    = open_sea | coastal_border           # open_sea = on water, 5 km or more from shore
CoverageClass  = covered | sparse | no_coverage      # GPSJam flights over the cell
SiteCategory   = nuclear_plant | refinery | fuel_storage | gas_facility | thermal_plant | wind_farm | solar_farm
               | substation | port | bridge | water_treatment | wastewater_plant | hospital | border_crossing
                                                  # military sites are context only, never in sites.geojson (decision 0021)
ThreatCategory = uav_usv_drone | vessel_attack | sea_mine | gnss_interference | dark_vessel_ais
               | smuggling_illicit | border_infra_anomaly | terrorism_sabotage | other
```

## Data schemas

### C1 files (hop 0)
Built. All paths are under `Machine Learning/data/outputs/`. The committed files come from a one-year run ending 2026-11-27.

`next_week_watchlist.csv`: 20 rows per `target`, 80 rows. Read by A (criterion C5, sensor placement) and E (map layer).
| Column | Type | Meaning |
|---|---|---|
| `rank` | int | 1 = highest risk within the `target` |
| `target` | ForecastTarget | |
| `method` | ForecastMethod | What produced the ranking for this target (decision 0007) |
| `h3_res4` | str | Cell |
| `named_zone` | NamedZone | |
| `centroid_lat`, `centroid_lon` | float | Cell centre |
| `nearest_landmark`, `landmark_dist_km` | str, float | Nearest port, cape or town and its distance |
| `risk_score` | float | Orders rows within one `target`. **Not a probability** |
| `expected_hit_rate` | float 0–1 | Share of cells in the same rank band (1–5, 6–10, 11–20) that had the event in the 8 test weeks |
| `persistence_rank` | float | Rank the cell would get from "same as this week" |
| `incidents_t0`, `incidents_roll4w` | number | Incidents in the feature week; sum over the last 4 weeks |
| `jamming_ratio_t0`, `jamming_roll4w_mean` | float or empty | Share of aircraft with degraded GNSS in the feature week; mean of the last 4 weeks. Empty when the cell has no GPSJam coverage |
| `gfw_loitering_t0` | int | Global Fishing Watch loitering events in the feature week |
| `week_days_in_window` | int | Days of the feature week inside the data window; 7 = complete |
| `features_week_utc`, `forecast_week_utc` | str | `YYYY-MM-DD to YYYY-MM-DD`: the week the features come from, and the week forecast |

In the committed file the `incident` and `drone` rows come from the `history` rule, and the `jammed` and `jamming_spike` rows from the model (`sklearn_hgb`).

`h3_hotspots.csv`: the top 20 cells over the whole window. Read by A and E.
| Column | Type | Meaning |
|---|---|---|
| `rank`, `h3_res4`, `centroid_lat`, `centroid_lon`, `named_zone`, `nearest_landmark`, `landmark_dist_km` | | As in the watchlist |
| `surface_type` | SurfaceType | |
| `hotspot_score` | float 0–100 | `100 × (0.6 × minmax(log1p(weighted_incidents)) + 0.4 × minmax(chronic_score))` |
| `unique_incidents`, `weighted_incidents`, `media_mentions` | int, float, int | Incidents after deduplication; the same weighted by threat category and confidence; articles |
| `dominant_threat` | ThreatCategory | |
| `chronic_score` | float 0–100 or empty | `100 × pct_active_days_jammed × mean_bad_ratio`. Empty when the cell has fewer than 7 observed days |
| `mean_bad_ratio`, `max_bad_ratio` | float 0–1 | Share of aircraft with degraded GNSS |
| `pct_active_days_jammed` | float 0–1 | Share of observed days above the 10 % jamming threshold |
| `days_observed` | number | Days with enough flights to judge |
| `coverage_class` | CoverageClass | `sparse` and `no_coverage` mean "unknown", not "no jamming" |
| `cdse_s1_scenes`, `cdse_s2_scenes_cc20` | int | Sentinel-1 scenes; Sentinel-2 scenes under 20 % cloud |
| `last_incident_utc` | timestamp | |

`sar_vessel_scan.csv`: one row per vessel detection per Sentinel-1 pass, 97 rows over the 5 scanned areas that had detections (6 were scanned). A ship seen on several passes has several rows: count objects with `object_id`, not rows (decision 0029). Read by D (offshore launch priors) and E.
| Column | Type | Meaning |
|---|---|---|
| `target` | str | Name of the scanned area |
| `acq_utc` | ISO UTC | Acquisition time of the pass |
| `lat`, `lon` | float | Detection centre |
| `h3_res4`, `named_zone` | | |
| `length_m_est` | int | Length estimated from the box, at 10 m per pixel |
| `score` | float 0–1 | Detector confidence. The scan keeps detections of 0.35 and above (`--conf`, decision 0029) |
| `ais_checked` | bool | False when no `GFW_API_TOKEN` was set |
| `ais_matched` | bool | An AIS position within ±1 hour and ±0.015° in both latitude and longitude (decision 0009) |
| `object_id` | int | Same object across passes: detections less than 60 m apart within one `target` (decision 0029). Unique within a `target` only |
| `persistent` | bool | The object sits at the same spot on at least half of the usable passes (at least 3) on at least 3 days: a ship moored all week or a fixed structure such as a pier or boom. Radar alone cannot tell them apart |

A dark vessel is an object whose rows have `ais_checked` true and `ais_matched` false.

`sar_scan_tiles.csv`: one row per pass per scanned area, 24 rows. Read it next to the detections.
| Column | Type | Meaning |
|---|---|---|
| `target`, `acq_utc` | | As above |
| `land_share` | float 0–1 | Share of the 10 km tile masked as land |
| `valid_share` | float 0–1 | Share of pixels with data |
| `sea_floor_share` | float 0–1 | Share of sea pixels at the noise floor (below −35 dB) |
| `sea_vv_median_db` | float | Median VV backscatter over open sea |
| `status` | TileStatus | `rfi_suspected` when `sea_vv_median_db > −5`. `no_data` when `valid_share < 0.5` or `sea_floor_share > 0.9` |
| `vessels` | int | Detections on the pass. On a pass that is not `ok`, 0 means "unusable", not "empty sea" |

Other C1 outputs, not read by another module yet:
| Path (under `Machine Learning/`) | Content |
|---|---|
| `data/outputs/zone_stats.csv` | The 8 zones ranked by a composite threat index |
| `data/outputs/weekly_trends.csv` | Zone × week counts with spike flags |
| `data/outputs/forecast_eval.csv` | Model against the simple rules, per target and split |
| `data/outputs/summary_report.md`, `data/outputs/black_sea_hotspots.png` | Report and map |
| `data/reference/black_sea_zones.geojson` | Polygons of the 8 zones (`zone`, `label`, `area_km2_in_mask`) |
| `models/blacksea_vessel_yolo11s.onnx` | Vessel detector, one class, retrained on 28 Nov 2026 (decision 0028; test numbers in `models/metrics.json`). Input `(1, 3, 512, 512)` float in [0, 1]: R = VV dB scaled from [−25, 0], G = VH dB from [−32, −5], B = VV − VH dB from [0, 15]. Output `(1, 5, N)` = cx, cy, w, h, score |

Named in the ML docs but not in the repo (rebuilt locally, git-ignored): `data/outputs/s1_rfi_map.png`, `data/processed/s1_rfi_cell_daily.parquet`, `data/processed/gfw_sar_detections.parquet`. The interference figure that is committed is `Machine Learning/docs/img/rfi_frequency_map.png`.

### `nodes_plan.geojson` (hop 1)
Built (first pass, `module_a/out/nodes_plan.geojson`, written by `module_a/place_nodes.py`; decision 0048). A GeoJSON FeatureCollection with one feature per proposed node, in three layers (decisions 0050, 0053): detection (greedy, most useful first), confirmation fill (2 nodes on Tier 1 threat sides and all round the focus sites), triangulation of the focus sites. First run: AC-01–21, AC-22–165, AC-166–199. Any prefix of the file is a coherent plan. Each feature is `{"type": "Feature", "properties": {…}, "geometry": {"type": "Point", "coordinates": [lon, lat]}}`, and its properties are:
| Property | Type | Meaning |
|---|---|---|
| `node_id` | str | `AC-01` … `AC-199`, in plan order (2 digits, 3 from AC-100). Not yet mapped to the 4-bit `node_id` of the frame, which can address only 16 (open point 7) |
| `role` | str | `detect`: placed to hear an approach, or to make a second node confirm it. `locate`: placed so that 3 nodes, at least 60° apart, hear a focus site's approach (TDOA). Every node detects; the role says why it is there |
| `lat`, `lon` | float | WGS84, 5 decimals. Equal to the geometry's coordinates |
| `alt_m` | float | Microphone height: Copernicus DEM ground height + 3 m mast, metres above the EGM2008 geoid |
| `acoustic_horizon_m` | number | Planning reach: the horizontal distance within which the node sends a frame in at least half the seconds for a Shahed-class drone 500 m above the ground, from the curve measured with Module C's node DSP (2320 in the first run, decision 0052). Synthetic. Terrain line of sight is already applied in `covered_sites` |
| `covered_sites` | list of str | `site_id`s of the Tier 1/2 sites with at least one ring point this node hears. Valid only against the `sites.geojson` of the same commit |
| `covered_site_names` | list of str | The `name` of each site in `covered_sites`, same order |

Example of `properties`:
```json
{"node_id": "AC-52", "role": "detect", "lat": 45.30755, "lon": 28.40657, "alt_m": 7.1, "acoustic_horizon_m": 2320.0,
 "covered_sites": ["S-006", "S-093", "S-123"],
 "covered_site_names": ["border crossing near Isaccea", "Portul Isaccea", "Isaccea-Oraș"]}
```
The coverage numbers behind the file are in `module_a/out/nodes_report.md`. The data is derived from OpenStreetMap (ODbL) and the Copernicus DEM: anything that shows it must credit "© OpenStreetMap contributors" and "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA".

### `sites.geojson` (hop 2)
Built (first pass, `module_a/out/sites.geojson`, written by `module_a/build.py`). A GeoJSON FeatureCollection with one feature per site. Each feature is `{"type": "Feature", "properties": {…}, "geometry": {"type": "Polygon", "coordinates": [[…]]}}`, and its properties are:
| Property | Type | Meaning |
|---|---|---|
| `site_id` | str | `S-001`… Assigned by sorting on category then name, so an id can change when OSM changes. Don't store ids across runs |
| `name` | str | OSM name, or `<category> near <nearest village>` when OSM has none |
| `category` | SiteCategory | |
| `C` | object | `C1` to `C7`, each 0–1. The criteria are defined in plan §9.4. `C5` holds the threat term T = mix of Reach (0.8) and Spillover (0.2) (decisions 0019, 0037) |
| `score` | float 0–100 | Importance of the site; higher is more important. Formula and weights: plan §9.4 |
| `tier` | Tier | 1 is the most important. Thresholds and the override: plan §9.4 |
| `rank_p05`, `rank_p95` | int | 5 % to 95 % rank interval from the Monte Carlo over weights (plan §9.5) |
| `p_tier1` | float 0–1 | Share of Monte Carlo runs in which the site is tier 1 |
| `ring_m` | number | Radius of the protection ring |

Example of `properties`:
```json
{"site_id": "S-017", "name": "<site name>", "category": "fuel_storage",
 "C": {"C1": 0.6, "C2": 0.9, "C3": 0.8, "C4": 0.7, "C5": 0.5, "C6": 0.9, "C7": 0.4},
 "score": 72.5, "tier": 1, "rank_p05": 3, "rank_p95": 9, "p_tier1": 0.93, "ring_m": 3000}
```
The data is derived from OpenStreetMap (ODbL): anything that shows it must credit "© OpenStreetMap contributors".

### `spillover.geojson` (hop 8)
Proposed by Omar (decision 0024). Waiting for the owner of Module E (open point 14). A FeatureCollection of `Point` features: settlements within 20 km of the Romania–Ukraine Danube border, where drones aimed at Ukrainian ports come down. This is collateral exposure for ISU, kept apart from the site score. Sorted by `spillover_score`, highest first.
| Property | Type | Meaning |
|---|---|---|
| `name` | str | OSM settlement name |
| `place` | str | OSM `place` value: `city`, `town` or `village` |
| `pop_1km` | int | GHSL 2025 population within 1 km |
| `T` | float 0–1 | The Spillover term at the settlement: recency-weighted incident density (decisions 0037, 0040), not the combined threat term |
| `spillover_score` | float 0–100 | `100 × T × log(1 + pop_1km) / log(1 + max pop_1km)` |
| `border_km` | float | Distance to the border line |

### `zones_of_interest.geojson` (hop 9)
Proposed by Omar (decision 0040). Waiting for the owner of Module E (open point 15). Sites from `sites.geojson` with a filtered incident within 15 km in the 30 days up to the data end date. The flag never changes `score` or `tier`: it marks "something happened nearby recently", for Module E to raise alert sensitivity if it chooses. A FeatureCollection of `Point` features (the site centroid), with top-level `window_start_utc` and `window_end_utc` (dates).
| Property | Type | Meaning |
|---|---|---|
| `site_id` | str | Same id as in `sites.geojson` from the same run |
| `name` | str | Same as in `sites.geojson` |
| `tier` | Tier | Same as in `sites.geojson` |
| `incidents_window` | int | Filtered incidents within 15 km in the window |
| `last_incident_utc` | str | Date (`YYYY-MM-DD`) of the latest of them |
| `nearest_km` | float | Distance from the site centroid to the nearest of them |

### `replay.json` (hop 10)
Proposed by Voicu (decision 0055). Waiting for Omar and the owner of Module E (open point 16). One JSON object holding a recorded incursion, so that the dashboard can be built and shown without a running backend. It defines no new message: `messages` holds [`detection`](#detection-hop-4) and [`track`](#track-hop-6) messages exactly as written below, and a live feed would send the same messages one at a time.
| Field | Type | Meaning |
|---|---|---|
| `meta.format` | str | `dobrogea-shield-replay/1` |
| `meta.scenario` | str | `border`: two drones over the Danube at the highest-scored site (`replay.json`). `sea`: a wave from the sea, an armed drone at Portul Constanța, a second at Portul Midia two minutes later and a decoy off Agigea (`replay_sea.json`, decisions 0063, 0073) |
| `meta.synthetic` | bool | `true` when the flights and what the nodes hear are simulated. The dashboard must say so on screen |
| `meta.node_source` | str | `nodes_plan.geojson + sea_nodes.geojson`, `nodes_plan.geojson` (written with `--sea-nodes none`), or `made up` when the file was written without a node plan |
| `meta.sea_range_factor` | number | Present with sea nodes: their hearing range as a share of `meta.sensor_range_m`, from the two files' `acoustic_horizon_m` (decision 0073) |
| `meta.sensor_range_m` | `{shahed, decoy, multirotor}` | Hearing range the simulator used per kind of drone. `shahed` is the plan's `acoustic_horizon_m`; the other two are simulator assumptions |
| `meta.note`, `meta.generated_by`, `meta.seed` | str, str, int | How the file was made |
| `meta.t_start`, `meta.t_end` | ISO UTC | Span of the recording |
| `meta.demo_site` | str | `site_id` the armed drone flies at |
| `meta.sites_in_tracker` | int | Number of sites the tracker was given (those within 40 km of the demo site) |
| `meta.track_period_s` | number | Seconds between `track` messages of one track |
| `meta.jammed_nodes` | str[] | Nodes whose detections carry `gnss_status.health = suspected_jamming` |
| `meta.counts` | `{detection, track, nodes}` | Message and node counts |
| `nodes[]` | `{node_id, lat, lon, alt_m, role?, mount?}` | Every node of the recording, including those that hear nothing: all nodes of [`nodes_plan.geojson`](#nodes_plangeojson-hop-1), with its `role`, then the nodes of [`sea_nodes.geojson`](#sea_nodesgeojson-hop-11) that have an `air_mic`, with `role` and `mount` |
| `truth[]` | `{label, kind, armed, target_site, path[]}` | The simulated flights; a recording can hold several armed ones. `kind` is `shahed`, `decoy` or `multirotor`; `path[]` is `{t_utc, lat, lon, alt_m}` every 5 s. Present only in a simulated recording |
| `messages[]` | `detection` \| `track` | Sorted by `t_utc` |

### `sea_nodes.geojson` (hop 11)
Proposed by Omar (decision 0069). Waiting for Ciobo, Flavius and the owner of Module E (open point 19). Maritime acoustic nodes, placed to confirm sea-side attacks on Tier 1 and critical coastal sites and on the offshore assets in `module_a/out/sea_assets.geojson` (platforms, subsea wells, the Constanța anchorage; decision 0070). Kept apart from `nodes_plan.geojson` so hop 1 doesn't change. Same Feature shape as hop 1 (`Point`, `[lon, lat]`), in plan order (most useful first). Properties:
| Property | Type | Meaning |
|---|---|---|
| `node_id` | str | `SN-01` … in plan order. Same open point 7 as `AC-nn` |
| `role` | str | `sea_detect`: placed so that 2 nodes (sea or land) confirm a sea-side attack at least 60 s before impact. `underwater_watch`: a hydrophone on subsea wells, not judged |
| `mount` | str | `moored_buoy`, `platform` (on an offshore platform's deck) or `subsea_template` |
| `sensors` | list of str | `air_mic`, `hydrophone` |
| `lat`, `lon` | float | WGS84, 5 decimals. Equal to the geometry's coordinates |
| `alt_m` | float or null | Microphone height above the water: 0.65 on a buoy (Module B spar buoy), null for `subsea_template` |
| `acoustic_horizon_m` | number or null | As in hop 1, but on the curve measured with the background 10 dB louder (wind and waves on a buoy), Shahed-class at 500 m. Synthetic |
| `offshore_m` | int | Distance to the hand-traced coast, metres |
| `covered_sites`, `covered_site_names` | list of str | Sites with at least one sea-side attack this node alone can help confirm: `S-…` ids from the `sites.geojson` of the same commit, and `X-…` ids from `sea_assets.geojson` |

The numbers behind the file are in `module_a/out/sea_report.md`.

### 23-byte frame (hop 3)
Built (`module_b/Cassini_Drone_Node/Cassini_Drone_Node.ino`, `module_b/ABCL Converter.json`, and `module_c/frame.py: SPEC`; decision 0065). 184 bits, sent as 46 hex characters with `AT+TX=<46 hex>` on the Kinéis KIM1. Every bit carries data: there is no padding and no checksum inside the 23 bytes (the Kinéis physical layer appends its own 32-bit CRC and 28-bit hardware `DEVICE_ID` header outside the 23-byte payload; decision 0066). A node sends a frame only when the sound passes noise gates 1 and 2 (decision 0013).
| Byte | Field | Encoding | Range |
|---|---|---|---|
| 0 | `node_id` · `osnma_status` · `gnss_health` | 4 bits (`7..4`) · 2 bits (`3..2`: `0=authenticated, 1=not_available, 2=failed`) · 2 bits (`1..0`: `0=ok, 1=degraded, 2=suspected_jamming, 3=suspected_spoofing`), MSB-first | 16 local sector slots (+ 28-bit Kinéis `DEVICE_ID` header for `AC-01..AC-199`, decision 0066) |
| 1–2 | `toa_ms_offset` | uint16 big-endian, `UTC_epoch_ms % 65536` disciplined by Galileo 1PPS (`< 100 ns`) or `DS3231` 0.5 ppm TCXO holdover (decision 0067) | 0–65535 ms (wraps every 65.536 s) |
| 3 | `temp_half_deg` | uint8 = round((T °C + 40) × 2), in 0.5 °C steps | −40 to +87.5 °C |
| 4 | `humidity_pct` | uint8 = round(RH %) | 0–100 % |
| 5–6 | `pressure_mbar` | uint16 big-endian = round(P hPa) | 0–2000 mbar |
| 7–8 | `f0_tenths_hz` | uint16 big-endian = round(f₀ × 10), in 0.1 Hz steps; f₀ is the lowest fundamental of the harmonic comb (decisions 0035, 0065) | up to 6553.5 Hz |
| 9 | `doppler_slope` | int8 two's complement = round((Δf₀/Δt) / 0.5), in 0.5 Hz/s steps | −64.0 to +63.5 Hz/s |
| 10–13 | `harmonics_db[4]` | 4 × uint8 = round((level_dBFS + 120.0) / 0.5), amplitude at f₀, 2f₀, 3f₀, 4f₀ in 0.5 dB steps (−120 to +7.5 dBFS; 0 dBFS = 120 dB SPL) | −120.0 to +7.5 dBFS |
| 14–16 | `band_energy[3]` | 3 × uint8 = round((level_dBFS + 120.0) / 0.5), log-energy in 50–250 Hz, 250–1000 Hz, 1–4 kHz in 0.5 dB steps | −120.0 to +7.5 dBFS |
| 17 | `bw_and_crest` | 4 bits (`7..4`) width of the −3 dB peak in 1 Hz steps · 4 bits (`3..0`) crest factor in 1 dB steps | 0–15 Hz · 0–15 dB |
| 18–19 | `doa_az_el` | uint16 big-endian: 9 bits (`15..7`) azimuth clockwise from True North (node → source) · 7 bits (`6..0`) elevation above horizontal, in 1° steps; `(511, 127)` = no array / null DOA (decisions 0065, 0067) | 0–359° (511=null), 0–90° (127=null) |
| 20 | `spl_and_sigma` | 4 bits (`7..4`) peak SPL code (`SPL = 30 + 6 × code` dBA) · 4 bits (`3..0`) bearing σ in 1° steps | 30–120 dBA · 0–15° |
| 21 | `imu_vibration` | uint8 = round(a_rms / 0.01g), peak/RMS accelerometer vibration in 0.01 g steps | 0.00–2.55 g |
| 22 | `mode_and_ref` | 2 bits (`7..6`) FrameMode (`0=Snapshot, 1=Pass-By S-Curve, 2=Swarm Batch`) · 6 bits (`5..0`) `tdoa_ref` (`0..63` → `evt-000000..evt-000063`) | 3 modes · 64 event ids |

The 23-byte payload does not repeat static mast coordinates or receiver capability: `node_pos` and static GNSS fields come from the node registry (`nodes_plan.geojson` / `module_c/nodes.json`), dynamically overridden by Byte 0's `osnma_status` and `gnss_health` (decision 0066), and `t_utc` is reconstructed from `toa_ms_offset` + reception epoch (decision 0067).

### `detection` (hop 4)
Built (v0, `module_c/service.py`). JSON, one message per classified frame, non-drone classes included.
| Field | Type | Meaning | Comes from |
|---|---|---|---|
| `msg_type` | `"detection"` | | |
| `node_id` | str | | frame byte 0 (open point 7) |
| `sensor` | Sensor | | constant |
| `t_utc` | ISO UTC, microseconds | When the sound reached the node | open point 4 |
| `time_source` | TimeSource | | not in the frame |
| `node_pos` | `{lat, lon, alt_m, hpe_m}` | Node position; `hpe_m` is the horizontal position error | not in the frame |
| `gnss_status.fix`, `.sbas_egnos`, `.galileo_sats` | str, bool, int | Example: `"3d"`, `true`, `8` | not in the frame |
| `gnss_status.osnma` | OsnmaStatus | | frame byte 0 |
| `gnss_status.health` | GnssHealth | | frame byte 0 |
| `class`, `class_conf` | DroneClass, float 0–1 | | C2 (head 1) |
| `bearing_deg`, `bearing_sigma_deg` | float or null | Direction of arrival and its standard deviation. Null when the node has no direction finding (decision 0031) | frame bytes 18–20 |
| `elevation_deg` | float or null | Null when the node has no direction finding | frame bytes 18–19 |
| `tdoa_ref` | str, optional | Shared id of the same sound across nodes, when matched | frame byte 22 |
| `extra.f0_obs_hz` | float | Observed fundamental | frame bytes 7–8 |
| `extra.f0_dedoppler_hz`, `extra.est_rpm` | float | Fundamental after Doppler removal (equal to `f0_obs_hz` until a pass-by fit or velocity feedback exists); engine speed = 60 x that frequency (decision 0035), which reads twice too high when only the blade rate is audible (most multirotor frames) | C3 |
| `extra.c_sound_mps` | float | `331.3 + 0.606 × T` | frame byte 3 |
| `extra.thd_ratio` | float | Total harmonic distortion | frame bytes 10–13 |
| `extra.payload_assessment.status` | PayloadStatus | `unknown` for non-drone classes and below 0.60 confidence (decision 0034) | C3 (head 2) |
| `extra.payload_assessment.confidence`, `.decoy_probability` | float 0–1 | For non-drone classes: 0 and 0.5 | C3 (head 2) |
| `extra.payload_assessment.est_load_category` | LoadCategory | | C3 (head 2) |

```json
{
  "msg_type": "detection",
  "node_id": "AC-03",
  "sensor": "acoustic",
  "t_utc": "2026-11-28T03:14:15.123456Z",
  "time_source": "gnss_pps",
  "node_pos": {"lat": 44.1733, "lon": 28.6383, "alt_m": 12.0, "hpe_m": 1.5},
  "gnss_status": {"fix": "3d", "sbas_egnos": true, "galileo_sats": 8, "osnma": "authenticated", "health": "ok"},
  "class": "drone_fixed_wing",
  "class_conf": 0.87,
  "bearing_deg": 312.5,
  "bearing_sigma_deg": 4.0,
  "elevation_deg": 8.0,
  "tdoa_ref": "evt-000123",
  "extra": {
    "f0_obs_hz": 224.5,
    "f0_dedoppler_hz": 200.2,
    "est_rpm": 6006,
    "c_sound_mps": 340.4,
    "thd_ratio": 0.64,
    "payload_assessment": {
      "status": "armed_or_loaded",
      "confidence": 0.84,
      "est_load_category": "heavy_warhead_40_50kg",
      "decoy_probability": 0.16
    }
  }
}
```

### Velocity feedback (hop 5)
Built (first pass, `python -m dtrack.run --feedback`). JSON, one message per confirmed track that was heard in the last 10 s, each time the tracks are published. C uses it to remove the Doppler shift from later frames of the same drone.
| Field | Type | Meaning |
|---|---|---|
| `track_id` | str | |
| `lat`, `lon` | float | Where the drone is at `t_utc` |
| `speed_mps` | float | Ground speed |
| `heading_deg` | float | Course over the ground, clockwise from true north (open point 3, settled by decision 0067) |
| `t_utc` | ISO UTC, milliseconds | The time the position and the velocity are valid for. Added as Flavius proposed (open point 9, decisions 0035 and 0061) |

```json
{"track_id": "TRK-0003", "lat": 44.138061, "lon": 28.657425, "speed_mps": 47.8, "heading_deg": 172.2, "t_utc": "2026-11-29T03:17:11.000Z"}
```

### `track` (hop 6)
Built (first pass, `python -m dtrack.run`). JSON. One message per **confirmed** track every 2 s (`--period`). A track is published as long as it lives, also when it is no longer heard: it then moves on prediction alone, for up to 900 s after `last_heard_utc` (decision 0059). A track that is not confirmed is never published. A track is confirmed once two nodes have each heard it three times, its speed is flyable, and it has been heard over 25 s or 12 times (decisions 0059 and 0071).
| Field | Type | Meaning |
|---|---|---|
| `msg_type` | `"track"` | |
| `track_id` | str | |
| `t_utc` | ISO UTC, milliseconds | Time of the state |
| `state` | `{lat, lon, alt_m, speed_mps, heading_deg}` | `alt_m` in the height system of `node_pos.alt_m`. `heading_deg`: course over the ground, clockwise from true north (open point 3, settled by decision 0067) |
| `cov_m` | 2 × 2 array | Covariance of the horizontal position. Module D writes m², rows and columns in the order east, north (decision 0058, open point 10) |
| `class` | DroneClass | |
| `p_real` | float 0–1 | Probability that the threat is real; the first term of the risk score. As built: `1 − Π(1 − c)` over the nodes that heard the track, at most 0.99 (decision 0059) |
| `payload_status`, `payload_conf` | PayloadStatus, float 0–1 | |
| `confirmations` | str[] | Nodes that confirmed the track: every node with a detection in it, sorted by `node_id` |
| `prediction[]` | `{dt_s, lat, lon, radius90_m}` | Predicted position `dt_s` seconds ahead and the radius of its 90 % region. Horizons: 60, 300 and 600 s |
| `threatened_sites[]` | `{site_id, p_target, p_reach_10min, eta_s, tier}` | `p_reach_10min`: probability that the drone enters the site's ring within 10 minutes. `eta_s`: median time to ring entry (0 inside the ring). `p_target` (added by Module D, open point 17): share of the forecast's possible futures that fly to this site. The list is ordered by `p_target`, largest first, and the site that was first stays first while its `p_target` is at least 0.7 of the largest. A site is listed when `p_reach_10min` ≥ 0.01 or `p_target` ≥ 0.05 (decision 0060) |
| `last_heard_utc` | ISO UTC, milliseconds | Time of the last detection the track used (added by Module D, open point 17). When it is more than a few seconds before `t_utc`, the track is coasting on prediction |

```json
{
  "msg_type": "track",
  "track_id": "TRK-0042",
  "t_utc": "2026-11-28T03:14:20.000Z",
  "state": {"lat": 45.10, "lon": 28.50, "alt_m": 150, "speed_mps": 48, "heading_deg": 150},
  "cov_m": [[400, 0], [0, 400]],
  "class": "drone_fixed_wing",
  "p_real": 0.78,
  "payload_status": "armed_or_loaded",
  "payload_conf": 0.84,
  "confirmations": ["AC-03", "AC-05", "AC-07"],
  "prediction": [
    {"dt_s": 60, "lat": 45.07, "lon": 28.54, "radius90_m": 600},
    {"dt_s": 300, "lat": 44.95, "lon": 28.70, "radius90_m": 3500},
    {"dt_s": 600, "lat": 44.80, "lon": 28.89, "radius90_m": 7400}
  ],
  "threatened_sites": [
    {"site_id": "S-017", "p_target": 0.37, "p_reach_10min": 0.41, "eta_s": 420, "tier": 1}
  ],
  "last_heard_utc": "2026-11-28T03:14:19.000Z"
}
```

## Rules that read these contracts
Planned. Each rule below is what one module does with the data above. That is method, not interface, so the rule is defined in the plan and its values are not repeated here. If a rule needs a new field, enum value or file, that part is added to this file.
| Rule | Module | Defined in |
|---|---|---|
| Site score and tier | A | plan §9.4 and §9.5 |
| Noise gates 1 to 4: what makes a node send a frame, and what C rejects afterwards | B (gates 1–2), C (gates 3–4) | plan §10.4 (decision 0013) |
| Noise gate 5: speed between nodes, and the ADS-B veto for known civil aircraft | D, with E | plan §10.4 |
| Measurement noise that grows with degraded GNSS and low confidence | D | plan §12.3 |
| When a track starts, which detections it takes, when it is published (two nodes, the speed gate, heard over 25 s or 12 times), when two tracks are one drone | D | plan §12.7 (decisions 0059 and 0071) |
| Prediction cone, threatened site, probability of reaching it and ETA | D | plan §12.3 and §12.7 (decision 0060) |
| Confirmation of a track by several nodes, and the combined confidence | E | plan §13.1 |
| Payload-weighted risk score | E | plan §13.1 (decision 0014) |
| Alert levels: Watch, Warning, Alert | E | plan §13.1 |

## Open points
Not defined anywhere yet. Each needs an answer from the people named, written into this file. Point 11 is about a rule, so its answer goes into plan §13.1.
| # | Contract | What is missing | Who settles it |
|---|---|---|---|
| 1 | Hops 4, 5, 6 | Transport. The plan says "WebSocket/HTTP" and "internal pub/sub" but gives no host, port, route or topic. Meanwhile Module C and Module D exchange JSON lines through files or a pipe (`module_c/service.py`, `python -m dtrack.run`; decision 0056) | Voicu, Flavius |
| 2 | `detection` | No field carries a position, although hop 4 is labelled "bearing/TDOA" and plan §12.3 expects a "position from TDOA" when 3 or more nodes hear the sound. Either C sends a solved position with its uncertainty, or D works from bearings only. See WEAKNESSES W2 and W3. A least-squares TDOA solver with covariance exists in `module_c/tdoa.py`, not wired. Module D as built works from the bearing and the elevation only (decision 0057); a solved position can be added as a second kind of measurement | Flavius, Ciobo, Voicu |
| 3 | `bearing_deg`, `heading_deg`, `doa_az_el` | **Settled (decisions 0058, 0067):** Azimuth/bearing is degrees clockwise from **True North** (`0..359°`), pointing **from the node toward the sound source** (Mic 0 aligned to True North at installation); elevation is degrees above the horizontal (`0..90°`); `heading_deg` is course over the ground clockwise from True North. Single-mic nodes send sentinel `(511, 127)` → `null` | Ciobo, Voicu |
| 4 | Frame → `detection.t_utc` | **Settled (decisions 0031, 0067):** `toa_ms_offset` is `uint16(UTC_epoch_ms % 65536)` disciplined by Galileo 1PPS (`< 100 ns`) or `DS3231` 0.5 ppm TCXO holdover. On serial/LoRa (`< 65.5 s`), C resolves the latest 65.536 s cycle at or before reception; over Kinéis satellite, the LEO pass reception timestamp `t_sat_rx` in the MQTT metadata disambiguates the 65.536 s cycle, while inter-node TDOA uses `signed_mod_65536(toa_i − toa_j)` | Ciobo, Flavius |
| 5 | `detection` | **Settled (decisions 0031, 0035, 0066):** Static mast coordinates (`node_pos`) and nominal GNSS capability come from the node registry (`nodes_plan.geojson` / `module_c/nodes.json`), dynamically overridden on every frame by Byte 0's `osnma_status` and `gnss_health` (switching `time_source` to `free_running` on TCXO holdover when jammed) | Ciobo, Flavius, Omar |
| 6 | 23-byte frame | **Settled (decisions 0031, 0035, 0065):** Official wire format locked to `module_c/frame.py: SPEC`, implemented in `Cassini_Drone_Node.ino` and `module_b/ABCL Converter.json` (big-endian `uint16`s, MSB-first bitfields, −120 dBFS offset in 0.5 dB steps, lowest-fundamental `f0` rule) | Ciobo |
| 7 | `node_id`, `tdoa_ref` | **Settled (decisions 0031, 0066):** Byte 0 keeps its 4-bit local sector slot (`0..15` → `AC-00..AC-15` on USB serial); over Kinéis satellite, the 28-bit hardware `DEVICE_ID` (`AT+ID`) in the Kinéis frame header / MQTT metadata maps uniquely to `AC-01..AC-199` in `nodes_plan.geojson`. `tdoa_ref` `0..63` maps to `evt-000000..evt-000063` | Ciobo, Flavius |
| 8 | Feature vector for C2/C3 | **Settled (decisions 0034, 0065):** The 19 physical measurements unpacked from the 23-byte frame are the exact Hop 3 contract; Module C derives its 16 scale-invariant ML features internally | Flavius, Ciobo |
| 9 | Velocity feedback | No altitude or vertical speed, and no link to the node or detection it should correct. `t_utc` is now sent by Module D, as Flavius proposed (decisions 0035, 0061); Module C uses the latest message per track at most 10 s before the detection | Voicu, Flavius |
| 10 | `track.cov_m` | Units and axes. The example `[[400, 0], [0, 400]]` reads as m² in east and north. Module D writes exactly that (decision 0058) | Voicu |
| 11 | Risk and alert rules (plan §13.1) | The plan gives no value for `tier_weight(site)`, for `W(payload)` when the status is `unknown`, for the length of the confirmation window, or for the size of the GNSS penalty | owner of Module E |
| 12 | `nodes_plan.geojson` | Settled: the geometry is `Point` (decision 0048). (The list of `category` values is settled too: `SiteCategory`, decision 0021) | Omar |
| 13 | `sar_vessel_scan.csv` → D | The plan sends "offshore dark-ship launch priors" to the tracker without saying how they are used. In the committed scan the Romanian zones hold three unmatched objects, all at the Constanța anchorage, which is a control area | Voicu, Flavius |
| 14 | `spillover.geojson` (hop 8) | Proposed by Module A (decision 0024). Does Module E show it, does ISU get it as a separate layer or alert, and are these fields enough? | owner of Module E, Omar |
| 15 | `zones_of_interest.geojson` (hop 9) | Proposed by Module A (decision 0040). Does Module E use the flag, for example to lower the confirmation bar at flagged sites? Are the 30-day window and 15 km radius right for it? | owner of Module E, Omar |
| 16 | `replay.json` (hop 10) and the dashboard stack (hop 7) | Proposed by Module D (decision 0055): a React front end built with Lovable in its own repository, fed by `replay.json` or by a WebSocket that sends the same messages. Hop 7 says "FastAPI with a Leaflet or Streamlit UI". Is this the dashboard, who owns it, and are these fields enough? The WebSocket address stays under open point 1 | Omar, Voicu, owner of Module E |
| 17 | `track.threatened_sites`, `track.last_heard_utc` | Added by Module D (decision 0060): `p_target`, the order of the list, and `last_heard_utc`. Does Module E alert on the first site of the list, on `p_reach_10min`, or on both? How does it show a track that is coasting, which Module D keeps publishing for up to 900 s? | the owner of Module E, Voicu |
| 18 | `detection.t_utc` | Module C stamps the start of the one-second window, and the direction in the same message is that of the sound that arrived about 0.5 s later (decision 0061). Which instant is `t_utc`? Module D uses it as written; at 47 m/s the difference is about 25 m | Flavius, Voicu |
| 19 | `sea_nodes.geojson` (hop 11) | Proposed by Module A (decision 0069). Can Module B's node work on a moored buoy (power, mooring, Kinéis from sea, wave noise on the mic)? Does Module C treat `SN-nn` frames like `AC-nn` ones? Does Module E show them and count them toward the 2-node confirmation? | Ciobo, Flavius, owner of Module E, Omar |
