# Black Sea maritime-security hotspot report

Window **2025-11-27 -> 2026-11-27** (365 days, end exclusive) - generated 2026-11-28 03:26 UTC. Scope: bbox lat 40.8-47.3 / lon 27.3-42.0, restricted to the sea + ~30 km coastal strip (H3 res-4 universe: 368 cells).

## Headline

- **#1 odesa_snake_island** - CTI 100.0; 179 unique incidents (31.7% of mapped total), dominant threat `uav_usv_drone` (57%), GNSS severity 35.5.
- **#2 crimea_kerch** - CTI 56.6; 105 unique incidents (18.6% of mapped total), dominant threat `uav_usv_drone` (72%), GNSS severity 33.8.
- **#3 danube_delta_border** - CTI 49.1; 77 unique incidents (13.6% of mapped total), dominant threat `uav_usv_drone` (73%), GNSS severity 18.8.
- Worst chronic GNSS interference: **odesa_snake_island** (score 35.5, 94.9% of observed hex-days with >10% degraded aircraft).

## Zone ranking (Composite Threat Index)

| # | zone | CTI | incidents | % share | mentions | dominant | drone | vessel atk | mine | smuggling | dark AIS | sabotage | GNSS sev. | GNSS cov. % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | odesa_snake_island | 100.00 | 179 | 31.68 | 18,391 | uav_usv_drone | 102 | 43 | 3 | 0 | 2 | 25 | 35.46 | 70.00 |
| 2 | crimea_kerch | 56.60 | 105 | 18.58 | 3,832 | uav_usv_drone | 76 | 14 | 0 | 0 | 3 | 12 | 33.78 | 23.90 |
| 3 | danube_delta_border | 49.10 | 77 | 13.63 | 3,585 | uav_usv_drone | 56 | 12 | 0 | 0 | 2 | 3 | 18.79 | 100.00 |
| 4 | eastern_black_sea | 41.30 | 123 | 21.77 | 7,452 | uav_usv_drone | 70 | 29 | 2 | 0 | 7 | 14 | 8.75 | 38.50 |
| 5 | constanta_ro_eez | 21.50 | 9 | 1.59 | 103 | uav_usv_drone | 6 | 0 | 1 | 0 | 0 | 0 | 25.38 | 90.50 |
| 6 | central_offshore | 18.80 | 33 | 5.84 | 474 | uav_usv_drone | 15 | 1 | 1 | 10 | 0 | 3 | 14.93 | 78.70 |
| 7 | bulgaria_coast_eez | 16.90 | 23 | 4.07 | 433 | uav_usv_drone | 8 | 3 | 0 | 1 | 0 | 6 | 14.12 | 100.00 |
| 8 | bosphorus_north | 2.30 | 16 | 2.83 | 82 | smuggling_illicit | 4 | 3 | 0 | 6 | 2 | 1 | 2.60 | 100.00 |

### Dominant threat per zone

- `odesa_snake_island` (Odesa - Snake Island Maritime Corridor): `uav_usv_drone` - 57% of 179 incidents
- `crimea_kerch` (Crimea Coast - Kerch Strait - Sea of Azov): `uav_usv_drone` - 72% of 105 incidents
- `danube_delta_border` (Danube Delta / Sulina - Sf. Gheorghe - RO/UA river-sea border): `uav_usv_drone` - 73% of 77 incidents
- `eastern_black_sea` (Eastern Black Sea Ports (Novorossiysk - Tuapse - Sochi - Batumi)): `uav_usv_drone` - 57% of 123 incidents
- `constanta_ro_eez` (Constanta Port & Romanian EEZ (incl. Neptun Deep)): `uav_usv_drone` - 67% of 9 incidents
- `central_offshore` (Central Black Sea / High Seas & Anatolian coast (fallback)): `uav_usv_drone` - 46% of 33 incidents
- `bulgaria_coast_eez` (Bulgarian Coast & EEZ (Kaliakra - Varna - Burgas)): `uav_usv_drone` - 35% of 23 incidents
- `bosphorus_north` (Northern Bosphorus Approaches & Turkish Strait Entry): `smuggling_illicit` - 38% of 16 incidents

### Vessel behaviour (Global Fishing Watch, AIS-based)

Intentional AIS gaps count as `dark_vessel_ais` incidents; non-fishing encounters as low-confidence `smuggling_illicit` (possible transshipment); cargo/carrier/bunker/tanker/support loitering >= 20 km offshore is context only (not an incident).

| zone | intentional AIS gaps | non-fishing encounters | offshore loitering |
|---|---|---|---|
| odesa_snake_island | 0 | 0 | 2 |
| crimea_kerch | 0 | 0 | 167 |
| danube_delta_border | 0 | 0 | 0 |
| eastern_black_sea | 0 | 0 | 1,735 |
| constanta_ro_eez | 0 | 0 | 849 |
| central_offshore | 0 | 10 | 1,798 |
| bulgaria_coast_eez | 0 | 0 | 385 |
| bosphorus_north | 0 | 6 | 265 |

### Radar-detected vessels without AIS (GFW Sentinel-1 detections)

68,584 vessel detections by Sentinel-1 SAR in the window, **34,644 (51%) not matched to any AIS transmission** - dark vessels or small craft without a transponder. Radar sees through clouds, so this layer is weather-independent.

| zone | SAR detections | without AIS | % without AIS |
|---|---|---|---|
| odesa_snake_island | 852 | 710 | 83.30 |
| crimea_kerch | 11,828 | 9,813 | 83.00 |
| eastern_black_sea | 9,078 | 6,467 | 71.20 |
| central_offshore | 23,011 | 11,776 | 51.20 |
| bosphorus_north | 9,239 | 3,198 | 34.60 |
| danube_delta_border | 3,805 | 778 | 20.40 |
| constanta_ro_eez | 6,288 | 1,246 | 19.80 |
| bulgaria_coast_eez | 4,483 | 656 | 14.60 |

### Sentinel-1 radio interference (electronic-warfare indicator)

Share of observed cell-days where >= 5 % of offshore sea pixels exceed VH -15 dB in the daily Sentinel-1 mosaic (normal open water: -30 to -36 dB). Emitters (military radars, jammers) blind the radar there.

| zone | observed cell-days | cell-days with RFI | % with RFI |
|---|---|---|---|
| eastern_black_sea | 6,811 | 724 | 10.63 |
| crimea_kerch | 13,121 | 1,218 | 9.28 |
| central_offshore | 14,045 | 205 | 1.46 |
| bulgaria_coast_eez | 3,265 | 33 | 1.01 |
| odesa_snake_island | 2,334 | 3 | 0.13 |
| constanta_ro_eez | 3,160 | 2 | 0.06 |
| danube_delta_border | 367 | 0 | 0.00 |
| bosphorus_north | 1,221 | 0 | 0.00 |

## Top H3 hotspots (res 4)

| # | cell | zone | landmark | km | score | incidents | dominant | GNSS chronic | S1 scenes | S2 cc<20 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 841e5ddffffffff | odesa_snake_island | Odesa | 14.40 | 89.32 | 168 | uav_usv_drone | 36.00 | 258 | 79 |
| 2 | 841e5e7ffffffff | danube_delta_border | Izmail | 4.40 | 51.49 | 40 | uav_usv_drone | 15.63 | 191 | 31 |
| 3 | 842d729ffffffff | eastern_black_sea | Novorossiysk | 19.20 | 47.94 | 74 | uav_usv_drone | - | 256 | 74 |
| 4 | 841e5d1ffffffff | odesa_snake_island | Kinburn Spit | 20.60 | 46.04 | 4 | uav_usv_drone | 40.98 | 196 | 70 |
| 5 | 841e58bffffffff | odesa_snake_island | Zatoka | 43.60 | 44.68 | 1 | sea_mine | 43.58 | 196 | 83 |
| 6 | 841e585ffffffff | danube_delta_border | Vylkove | 24.80 | 44.66 | 13 | uav_usv_drone | 22.59 | 193 | 77 |
| 7 | 842d54dffffffff | eastern_black_sea | Tuapse | 10.30 | 44.38 | 18 | uav_usv_drone | 16.79 | 194 | 47 |
| 8 | 841e59bffffffff | crimea_kerch | Cape Tarkhankut | 33.80 | 40.00 | 0 | - | 49.11 | 261 | 45 |
| 9 | 842d231ffffffff | central_offshore | Filyos | 112.70 | 39.96 | 0 | - | 49.06 | 194 | 73 |
| 10 | 842d2edffffffff | central_offshore | Sevastopol | 170.50 | 39.82 | 0 | - | 48.89 | 131 | 73 |

Full list: `data/outputs/h3_hotspots.csv` (top 20, with centroids).

## Weekly trends & spikes

| week | zone | incidents | % hex-days jammed | incident spike | jamming spike |
|---|---|---|---|---|---|
| 2026-04-13 | danube_delta_border | 5 | 73.33 | yes |  |
| 2026-08-17 | danube_delta_border | 5 | 82.35 | yes |  |
| 2026-05-11 | constanta_ro_eez | 0 | 97.44 |  | yes |
| 2026-07-13 | bulgaria_coast_eez | 1 | 91.16 |  | yes |
| 2026-10-19 | bulgaria_coast_eez | 3 | 58.90 | yes |  |
| 2026-11-23 | bulgaria_coast_eez | 3 | 58.33 | yes |  |
| 2026-07-13 | odesa_snake_island | 8 | 91.67 | yes |  |
| 2026-07-27 | odesa_snake_island | 8 | 100.00 | yes |  |
| 2026-08-17 | odesa_snake_island | 9 | 100.00 | yes |  |
| 2026-09-07 | odesa_snake_island | 8 | 100.00 | yes |  |
| 2026-07-06 | crimea_kerch | 11 | 88.89 | yes |  |
| 2026-08-03 | eastern_black_sea | 7 | 48.65 | yes |  |
| 2026-08-10 | eastern_black_sea | 8 | 50.00 | yes |  |
| 2026-09-21 | eastern_black_sea | 2 | 55.95 |  | yes |
| 2025-12-01 | bosphorus_north | 5 | 26.53 | yes |  |
| 2026-07-13 | bosphorus_north | 0 | 72.45 |  | yes |
| 2026-08-17 | bosphorus_north | 0 | 64.29 |  | yes |
| 2026-11-09 | bosphorus_north | 4 | 7.14 | yes |  |
| 2026-08-03 | central_offshore | 1 | 72.32 |  | yes |
| 2026-09-28 | central_offshore | 8 | 48.55 | yes |  |
| 2026-11-16 | central_offshore | 4 | 43.42 | yes |  |

## Data coverage & quality

| source | fetch | raw | in window | out of scope (inland/outside) | unmapped % | corpus rows | articles per incident |
|---|---|---|---|---|---|---|---|
| cdse_catalog | ok | 0 | 0 | 0 | - | 0 | - |
| gdelt_doc | partial | 16 | 15 | 0 | 80.00 | 9 | 1.67 |
| gdelt_events | ok | 5,020 | 3,155 | 1,865 | 19.30 | 755 | 4.18 |
| gdelt_geo | unavailable | 0 | 0 | 0 | - | 0 | - |
| gfw_encounter | - | 16 | 16 | 0 | 0.00 | 16 | 1.00 |
| gfw_loitering | - | 5,219 | 5,201 | 0 | 0.00 | 5,201 | 1.00 |
| gpsjam | ok | 25,173 | 25,173 | 0 | 0.00 | 25,173 | 1.00 |
| navarea_iii | ok | 28 | 18 | 0 | 11.10 | 16 | 1.12 |
| nga_asam | unavailable | 0 | 0 | 0 | - | 0 | - |

- `nga_asam`: **unavailable** nga_asam: HTTP 503 after 4 attempts (https://msi.nga.mil/api/publications/asam)
- `gdelt_geo`: **unavailable** GEO API returned 404 earlier today
- `gdelt_doc`: **partial**
- `gdelt_doc` window coverage by place group: danube-kinetic 0%, danube-maritime 4%, ro_bg-kinetic 4%, ro_bg-maritime 4%, odesa-kinetic 0%, odesa-maritime 4%, crimea-kinetic 0%, crimea-maritime 4%, east-kinetic 0%, east-maritime 0%, south-kinetic 0%, south-maritime 0% (0 capped 24 h slices kept truncated). GDELT throttles per IP; re-running resumes from cache. Weekly news counts are only comparable across fully covered weeks.

- Corpus: **31,170** records (796 incidents; context layers: 25,173 jammed GPSJam hex-days, 5,201 GFW offshore-loitering events).
- Unmapped (no resolvable location): **231** (29.0% of incidents); 47 only say 'Black Sea' and are deliberately not assigned to a zone.
- GDELT dedup: 3,170 GDELT records -> 764 canonical incidents (mention_count preserves media volume).
- Geo precision of mapped incidents: port_level 533, exact 26, zone_centroid 6.
- GNSS: hexes with < 7 observed days are *no coverage*, not *no jamming*. Zones with < 50 % covered hexes: crimea_kerch, eastern_black_sea - their GNSS score understates reality (civil traffic avoids closed airspace over the northern Black Sea).

## Composite Threat Index - formula

```
w_i   = THREAT_WEIGHT[category] x CONFIDENCE_WEIGHT[confidence]
I_z   = sum w_i over unique incidents in zone z (GPSJam excluded)
D_z   = I_z / (in-mask zone area / 10,000 km2)
G_z   = mean over covered hexes of 100 x p_jam x mean_bad_ratio
M_z   = log(1 + media mentions)
CTI_z = 100 x (0.4 mm(I) + 0.2 mm(D) + 0.3 mm(G) + 0.1 mm(M)),  mm = min-max across the 8 zones
```

Threat weights: vessel_attack 1.0, uav_usv_drone 1.0, sea_mine 1.0, terrorism_sabotage 1.0, smuggling_illicit 0.8, border_infra_anomaly 0.8, dark_vessel_ais 0.6, gnss_interference 0.6, other 0.25. Confidence weights: high 1.0, medium 0.7, low 0.4.
Hotspot score (per cell) = 100 x (0.6 mm(log1p weighted incidents) + 0.4 mm(GNSS chronic score)).

## ML dataset readiness audit

### Forecasting panel `data/ml/h3_weekly_panel.parquet`

19,504 rows = 368 cells x 53 weeks (positive rate % per target):

| split | rows | weeks | any incident % | drone % | jamming spike % |
|---|---|---|---|---|---|
| forecast | 736 | 2 | - | - | - |
| test | 2,944 | 8 | 1.94 | 1.29 | 19.22 |
| train | 12,880 | 35 | 1.48 | 1.20 | 18.60 |
| val | 2,944 | 8 | 2.07 | 1.53 | 17.89 |

Recommended baseline: LightGBM binary objective with `scale_pos_weight` (or focal loss), evaluate PR-AUC / Brier on the chronological test weeks; compare against a persistence baseline (`incidents_t0 > 0`).

### CV chips `data/ml/cv_chips_manifest.parquet`

80 / 80 planned samples extracted. Class balance: 40 positive / 40 negative.

| split | label | negative_type | n |
|---|---|---|---|
| test | 0 | spatial_hard_negative | 4 |
| test | 0 | temporal_baseline | 4 |
| test | 1 | none | 8 |
| train | 0 | spatial_hard_negative | 13 |
| train | 0 | temporal_baseline | 14 |
| train | 1 | none | 27 |
| val | 0 | spatial_hard_negative | 3 |
| val | 0 | temporal_baseline | 2 |
| val | 1 | none | 5 |

- S2 cloud-free (SCL valid >= 80%) yield on coastal pairs: 97%.
- Mean EO change score: positives 0.305, negatives 0.216.

### Next-week forecaster - does it beat simple rules? (`data/outputs/forecast_eval.csv`)

Test weeks only (chronologically last). precision@20 = share of the 20 flagged cells that had the event the following week; recall@20 = share of that week's events caught.

| target | method | precision@20 | recall@20 | PR-AUC | base rate | positives | weeks |
|---|---|---|---|---|---|---|---|
| incident | sklearn_hgb | 0.17 | 0.47 | 0.31 | 0.02 | 57 | 8 |
| incident | persistence | 0.12 | 0.32 | 0.17 | 0.02 | 57 | 8 |
| incident | recent_mean | 0.20 | 0.57 | 0.27 | 0.02 | 57 | 8 |
| drone | sklearn_hgb | 0.15 | 0.65 | 0.41 | 0.01 | 38 | 8 |
| drone | persistence | 0.09 | 0.38 | 0.20 | 0.01 | 38 | 8 |
| drone | recent_mean | 0.16 | 0.70 | 0.33 | 0.01 | 38 | 8 |
| jamming_spike | sklearn_hgb | 0.71 | 0.44 | 0.70 | 0.19 | 266 | 8 |
| jamming_spike | persistence | 0.26 | 0.15 | 0.20 | 0.19 | 266 | 8 |
| jamming_spike | recent_mean | 0.24 | 0.15 | 0.19 | 0.19 | 266 | 8 |

### Watchlist for the week of 2026-11-30 (features from week 2026-11-23, 4 days observed)

**incident** (top 10 of 20, `data/outputs/next_week_watchlist.csv`)

| # | cell | zone | landmark | probability | rank by last week |
|---|---|---|---|---|---|
| 1 | 841e5ddffffffff | odesa_snake_island | Odesa | 0.99 | 1.00 |
| 2 | 841e5e7ffffffff | danube_delta_border | Izmail | 0.97 | 6.00 |
| 3 | 842d76bffffffff | crimea_kerch | Kerch Strait | 0.95 | 6.00 |
| 4 | 841e5e3ffffffff | danube_delta_border | Chilia | 0.93 | 6.00 |
| 5 | 841e585ffffffff | danube_delta_border | Vylkove | 0.89 | 6.00 |
| 6 | 842d54dffffffff | eastern_black_sea | Tuapse | 0.81 | 6.00 |
| 7 | 841ee97ffffffff | bulgaria_coast_eez | Cape Kaliakra | 0.79 | 6.00 |
| 8 | 841e5a9ffffffff | danube_delta_border | Sulina | 0.77 | 6.00 |
| 9 | 841eeb7ffffffff | bulgaria_coast_eez | Nesebar | 0.76 | 2.00 |
| 10 | 842d569ffffffff | eastern_black_sea | Sochi | 0.75 | 6.00 |

**drone** (top 10 of 20, `data/outputs/next_week_watchlist.csv`)

| # | cell | zone | landmark | probability | rank by last week |
|---|---|---|---|---|---|
| 1 | 841e5ddffffffff | odesa_snake_island | Odesa | 0.98 | 1.00 |
| 2 | 841e5e7ffffffff | danube_delta_border | Izmail | 0.91 | 4.00 |
| 3 | 841e5e3ffffffff | danube_delta_border | Chilia | 0.86 | 4.00 |
| 4 | 842d76bffffffff | crimea_kerch | Kerch Strait | 0.86 | 4.00 |
| 5 | 842d569ffffffff | eastern_black_sea | Sochi | 0.70 | 4.00 |
| 6 | 841e585ffffffff | danube_delta_border | Vylkove | 0.57 | 4.00 |
| 7 | 841e5e5ffffffff | danube_delta_border | Reni | 0.41 | 4.00 |
| 8 | 841eeb7ffffffff | bulgaria_coast_eez | Nesebar | 0.40 | 4.00 |
| 9 | 842d54dffffffff | eastern_black_sea | Tuapse | 0.35 | 4.00 |
| 10 | 842d2d9ffffffff | crimea_kerch | Cape Tarkhankut | 0.29 | 4.00 |

**jamming_spike** (top 10 of 20, `data/outputs/next_week_watchlist.csv`)

| # | cell | zone | landmark | probability | rank by last week |
|---|---|---|---|---|---|
| 1 | 841e5c3ffffffff | odesa_snake_island | Bilhorod-Dnistrovskyi | 0.96 | - |
| 2 | 842d253ffffffff | constanta_ro_eez | Neptun Deep | 0.95 | - |
| 3 | 841e593ffffffff | crimea_kerch | Cape Tarkhankut | 0.94 | 41.00 |
| 4 | 842d259ffffffff | constanta_ro_eez | Constanta | 0.90 | 153.00 |
| 5 | 842d0d3ffffffff | eastern_black_sea | Gelendzhik | 0.88 | 153.00 |
| 6 | 841e533ffffffff | danube_delta_border | Galati | 0.87 | 153.00 |
| 7 | 842d2c7ffffffff | crimea_kerch | Sevastopol | 0.84 | - |
| 8 | 841eedbffffffff | danube_delta_border | Tulcea | 0.84 | 153.00 |
| 9 | 842d755ffffffff | crimea_kerch | Berdiansk | 0.81 | - |
| 10 | 842d203ffffffff | central_offshore | Neptun Deep | 0.79 | 153.00 |


Recommended CV baselines: Siamese ResNet-18/ConvNeXt-T (shared weights, |f(before) - f(after)| head) on 3-channel SAR; DINOv2-S frozen features + logistic head for few-shot; CFAR counts and change scores as a non-learned baseline. 256 px at 10 m resolves medium/large vessels (>~20-30 m) only.

## Caveats

- News-derived records (GDELT) are geocoded from titles/URLs to port-level points: they indicate *where coverage concentrates*, not exact event positions. Cross-source duplicates (e.g. GDELT vs ACLED) are not merged.
- SeaLagom free tier returns warnings *in force* only; cancelled warnings from earlier in the window are missing unless earlier daily snapshots were cached. NGA ASAM is frequently unreachable outside the US.
- GPSJam measures ADS-B integrity degradation of aircraft above the area - a proxy for GNSS jamming/spoofing exposure, not a maritime receiver measurement.
- GFW/ACLED rows appear only when the Tier 2 tokens are configured; GFW behaviours are weak labels.
- `central_offshore` is the fallback zone and includes the Anatolian coast (Samsun, Sinop, Trabzon...).
