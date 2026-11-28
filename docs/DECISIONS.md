# Decisions

Index of decisions. Each decision is one file in [`decisions/`](decisions/); the template and the rules are in its [README](decisions/README.md).
Append-only. Newest at the bottom. Format: `- NNNN | YYYY-MM-DD | who | title`.

0001 to 0016 were written on 2026-11-28, after the fact, from `PROJECT_PLAN.md`, `Machine Learning/docs/TECHNICAL.md` and the git history. Each carries the date and the author of the commit that introduced the decision. Where those sources give no reason or no alternative, the file says so instead of guessing.

## Decision files
- [0001](decisions/0001-primary-user-infrastructure-operators.md) | 2026-11-27 | team | The primary user is the civilian critical-infrastructure operator
- [0002](decisions/0002-detect-and-warn-no-neutralisation.md) | 2026-11-27 | team | Detect, predict, warn and recommend; neutralisation is out of scope
- [0003](decisions/0003-threats-air-drones.md) | 2026-11-27 | team | Threats in scope are air drones; sea drones are a next step
- [0004](decisions/0004-area-dobrogea.md) | 2026-11-27 | team | The area is Dobrogea: the Constanța–Tulcea coast and the Romanian bank of the Danube
- [0005](decisions/0005-eu-space-backbone.md) | 2026-11-27 | team | EU space technology is the backbone: every module uses Copernicus, Galileo or EGNOS
- [0006](decisions/0006-kalman-not-grover.md) | 2026-11-27 | team | Trajectory prediction uses a Kalman or particle filter, not Grover's algorithm
- [0007](decisions/0007-h3-weekly-forecast-and-watchlist.md) | 2026-11-28 | flavius | The space layer forecasts next week per H3 cell; the watchlist takes the best method per target and its score is a rank
- [0008](decisions/0008-vessel-detector-yolo11s-gfw-labels.md) | 2026-11-28 | flavius | The vessel detector is YOLO11s fine-tuned on Sentinel-1 chips labelled from Global Fishing Watch detections
- [0009](decisions/0009-dark-vessel-rule-and-blinded-passes.md) | 2026-11-28 | flavius | A radar detection is "dark" when no AIS position lies within ±1 h and ±0.015°; blinded passes are logged, not counted as empty
- [0010](decisions/0010-weaknesses-protocol.md) | 2026-11-28 | ciobo | Open design weaknesses live in WEAKNESSES.md and are resolved with a six-step protocol
- [0011](decisions/0011-direct-pushes-to-main.md) | 2026-11-28 | ciobo | Everyone commits straight to main, without pull requests
- [0012](decisions/0012-acoustic-nodes-23-byte-kineis-frame.md) | 2026-11-28 | ciobo | Ground nodes are acoustic and environmental only; they send a 23-byte feature frame over Kinéis and classification runs in the cloud
- [0013](decisions/0013-five-noise-gates.md) | 2026-11-28 | ciobo | Noise is rejected in five gates: two on the node, two in the cloud, one in the tracker
- [0014](decisions/0014-payload-assessment-weights-risk.md) | 2026-11-28 | ciobo | Each detection carries a payload assessment, and the risk score is weighted by it
- [0015](decisions/0015-space-layer-joins-the-system.md) | 2026-11-28 | ciobo | The Machine Learning/ pipeline becomes the space layer of the system; AIS-dark vessels and radar blind spots enter the scope
- [0016](decisions/0016-no-ground-cameras.md) | 2026-11-28 | ciobo | Ground cameras (Mod C4) are removed; YOLO11 runs only on Sentinel-1 radar
- [0017](decisions/0017-contracts-file-and-decision-log.md) | 2026-11-28 | voicu + voicu-claude | Interfaces live in docs/CONTRACTS.md, each decision gets one file in docs/decisions/, and AGENTS.md makes both mandatory
- [0018](decisions/0018-plan-links-to-contracts.md) | 2026-11-28 | voicu + voicu-claude | The plan and ARCHITECTURE_FLOW.md link to docs/CONTRACTS.md instead of repeating the contracts
- [0019](decisions/0019-multiplicative-site-risk.md) | 2026-11-28 | omar + omar-claude | The site score is threat × consequence, not a weighted sum
- [0020](decisions/0020-team-ahp-no-mentor.md) | 2026-11-28 | omar + omar-claude | AHP weights come from the four team members; no mentor input
- [0021](decisions/0021-site-list-from-osm.md) | 2026-11-28 | omar + omar-claude | The site list is extracted from OSM, with 14 categories
- [0022](decisions/0022-criteria-placeholders-and-tiers.md) | 2026-11-28 | omar + omar-claude | Placeholder values for C1–C7, the tier cut-offs and the ring radii
- [0023](decisions/0023-threat-surface.md) | 2026-11-28 | omar + omar-claude | The threat term T is a smooth surface from incidents, C1 cells and distance to the border
- [0024](decisions/0024-spillover-layer.md) | 2026-11-28 | omar + omar-claude | A separate spillover-exposure layer for settlements near the Danube border
- [0025](decisions/0025-module-a-tooling.md) | 2026-11-28 | omar + omar-claude | Module A tooling: one script, its own venv, no GDAL stack
- [0026](decisions/0026-map-basemap-tiles.md) | 2026-11-28 | omar + omar-claude | The Module A map uses CARTO light and Esri imagery tiles, not OSM's tile servers
- [0027](decisions/0027-map-basemap-esri-gray.md) | 2026-11-28 | omar + omar-claude | The light basemap is Esri World Light Gray, because CARTO needs an API key
- [0028](decisions/0028-vessel-detector-retrained-per-pass.md) | 2026-11-28 | flavius + flavius-claude | The vessel detector is retrained on chips cut from the right Sentinel-1 pass, on one GPU
- [0029](decisions/0029-scan-objects-and-score-threshold.md) | 2026-11-28 | flavius + flavius-claude | The dark-vessel scan links detections into objects across passes, flags objects that never move, and keeps scores of 0.35 and above
- [0030](decisions/0030-module-c-acoustic-stack.md) | 2026-11-28 | flavius + flavius-claude | Module C2/C3 lives in module_c/, uses gradient-boosted trees and writes JSON lines
- [0031](decisions/0031-module-c-frame-and-detection-placeholders.md) | 2026-11-28 | flavius + flavius-claude | Placeholders Module C uses until the open points of the frame and of `detection` are settled
- [0032](decisions/0032-reference-node-dsp.md) | 2026-11-28 | flavius + flavius-claude | Module C trains on frames from a Python reference of the node DSP, with gates 1-2 calibrated on training recordings
- [0033](decisions/0033-acoustic-training-data.md) | 2026-11-28 | flavius + flavius-claude | Acoustic training data: a physics synthesiser, ESC-50 and the Svanström recordings; the Al-Emadi dataset is excluded
- [0034](decisions/0034-acoustic-features-gates-payload.md) | 2026-11-28 | flavius + flavius-claude | Module C features, cloud gates 3-4 and payload output as built
- [0035](decisions/0035-module-c-review-fixes.md) | 2026-11-28 | flavius + flavius-claude | Module C after review: lowest-fundamental f0, weighted real recordings, odd multirotor orders, safer service
- [0036](decisions/0036-module-a-preregistered-judges.md) | 2026-11-28 | omar + omar-claude | Module A's checks and pass bars are fixed before the model changes
- [0037](decisions/0037-reach-and-spillover.md) | 2026-11-28 | omar + omar-claude | The threat term is split into Reach and Spillover
- [0038](decisions/0038-missing-ports-and-tuzla.md) | 2026-11-28 | omar + omar-claude | Midia, Mangalia and Sulina ports are added; an unconfirmed Tuzla site stands in for Neptun Deep onshore
- [0039](decisions/0039-extraction-fixes-after-results.md) | 2026-11-28 | omar + omar-claude | Two site-extraction fixes, made after the checks had been run
- [0040](decisions/0040-recency-weighting-and-zones-of-interest.md) | 2026-11-28 | omar + omar-claude | Recent incidents count more, and sites near a recent incident are flagged as zones of interest
- [0041](decisions/0041-acoustic-horizon.md) | 2026-11-28 | omar + omar-claude | Acoustic horizon of a node: 2 km for Shahed-class drones, 500 m as a sensitivity case
- [0042](decisions/0042-line-of-sight.md) | 2026-11-28 | omar + omar-claude | Terrain line of sight from a 3 m mast to a target 50 m above the ground
- [0043](decisions/0043-ring-points-and-direction-weights.md) | 2026-11-28 | omar + omar-claude | What a node must cover: ring points every 10°, weighted by the threat direction
- [0044](decisions/0044-placement-tier-weights.md) | 2026-11-28 | omar + omar-claude | Tier weights for placement: Tier 1 = 3, Tier 2 = 1, Tier 3 = 0
- [0045](decisions/0045-candidate-node-locations.md) | 2026-11-28 | omar + omar-claude | Candidate node locations: a 500 m grid within ring + 2 km, on land
- [0046](decisions/0046-greedy-mclp-and-node-count.md) | 2026-11-28 | omar + omar-claude | Greedy MCLP for detection coverage; the first layer of the node file stops at the knee of the curve (18 nodes)
- [0047](decisions/0047-dem-glo90-aws.md) | 2026-11-28 | omar + omar-claude | Copernicus DEM GLO-90 from the public AWS bucket
- [0048](decisions/0048-nodes-plan-contract.md) | 2026-11-28 | omar + omar-claude | `nodes_plan.geojson` as built: Point geometry, site names, nominal horizon; closes open point 12
- [0049](decisions/0049-placement-tooling.md) | 2026-11-28 | omar + omar-claude | Placement tooling: matplotlib for the curve, a separate script and report
- [0050](decisions/0050-layered-node-plan.md) | 2026-11-28 | omar + omar-claude | A layered node plan of 79: 18 detect, 43 detection fill on Tier 1, 18 triangulating 5 critical sites; supersedes the knee rule of 0046
- [0051](decisions/0051-node-preview-map-display.md) | 2026-11-28 | omar + omar-claude | The node map merges rings, hides Tier 2 rings inside Tier 1, merges sensor reach, numbers only the first 18
- [0052](decisions/0052-measured-sensor-model.md) | 2026-11-28 | omar + omar-claude | Node reach comes from a detection curve measured with Module C's node DSP (Shahed ≥ 50 % of seconds to 2.4 km), not a 2 km disc
- [0053](decisions/0053-red-team-confirmation-plan.md) | 2026-11-28 | omar + omar-claude | The plan is judged by a red team and confirmation needs 2 nodes: 199 nodes, 23 of 24 focus sites pass on land
- [0054](decisions/0054-one-module-a-map.md) | 2026-11-28 | omar + omar-claude | One Module A map: build.py draws sites, risk context and sensors into map.html; nodes_preview.html dropped; one colour per meaning
- [0055](decisions/0055-dashboard-lovable-and-replay-file.md) | 2026-11-28 | voicu + voicu-claude | Dashboard front end built with Lovable, fed by a replay file from Module D (proposed)
- [0056](decisions/0056-tracker-package-and-tooling.md) | 2026-11-28 | voicu + voicu-claude | Module D is the package `dtrack` in `tracker/`, on numpy and scipy; JSON lines in and out until the transport is settled
- [0057](decisions/0057-directions-only-sound-delay-particle-filter.md) | 2026-11-28 | voicu + voicu-claude | The tracker works from directions only, models the travel time of sound, and uses a particle filter
- [0058](decisions/0058-angle-and-covariance-conventions-assumed.md) | 2026-11-28 | voicu + voicu-claude | Compass angles and a covariance in m² assumed until open points 3 and 10 are settled (proposed)
- [0059](decisions/0059-track-start-confirmation-identity.md) | 2026-11-28 | voicu + voicu-claude | When a track starts, when it is published, when two tracks are one drone, and when a track ends
- [0060](decisions/0060-forecast-and-threatened-sites.md) | 2026-11-28 | voicu + voicu-claude | The forecast flies possible futures toward the sites; `threatened_sites` ordered by `p_target`; `last_heard_utc` (fields proposed)
- [0061](decisions/0061-module-c-as-measured.md) | 2026-11-28 | voicu + voicu-claude | Module C's detections measured through its own synthesiser and service; second sensor profile in the simulator; tracker adapted
- [0062](decisions/0062-red-team-with-the-tracker.md) | 2026-11-28 | voicu + voicu-claude | Module A's node plan is also judged with the tracker (`dtrack.redteam`)
- [0063](decisions/0063-sea-approach-replay.md) | 2026-11-28 | voicu + voicu-claude | A second replay: one armed drone in from the sea at Portul Constanța
- [0064](decisions/0064-module-b-convertible-hardware-and-hydrokeel.md) | 2026-11-28 | ciobo + ciobo-antigravity | Convertible land/buoy node hardware, Unitary PCB pruning, 0.5 ppm TCXO holdover and HydroKeel wave harvester
- [0065](decisions/0065-lock-23-byte-frame-spec-and-abcl.md) | 2026-11-28 | ciobo + ciobo-antigravity | Lock the 23-byte Kinéis frame encoding to Module C's SPEC and update ABCL Converter.json (open points 6 and 8)
- [0066](decisions/0066-node-id-kineis-header-and-registry.md) | 2026-11-28 | ciobo + ciobo-antigravity | Address 199 nodes via the 28-bit Kinéis hardware ID header + sector slot and read node metadata from the registry (open points 5 and 7)
- [0067](decisions/0067-toa-ms-offset-and-angle-conventions.md) | 2026-11-28 | ciobo + ciobo-antigravity | Settle toa_ms_offset epoch reconstruction and true-north clockwise array bearing conventions (open points 3 and 4)
- [0068](decisions/0068-reconcile-module-b-range-latency-and-tdoa-claims.md) | 2026-11-28 | ciobo + ciobo-antigravity | Reconcile Module B hardware plan specs with Module A/C/D measurements and WEAKNESSES W1/W3/W5
- [0069](decisions/0069-maritime-buoy-nodes.md) | 2026-11-28 | omar + omar-claude | Maritime nodes on moored buoys for the coastal sites: all 27 sea-facing Tier 1/critical sites pass the red team on sea-side attacks, Sulina fixed; proposed as sea_nodes.geojson
- [0070](decisions/0070-offshore-assets-and-platform-nodes.md) | 2026-11-28 | omar + omar-claude | Offshore assets (Neptun Deep, Ana, 6 Petrom platforms, Constanța anchorage) get platform nodes and buoy rings: 216 sea nodes, 36 of 36 targets pass; positions of Neptun, Ana and the anchorage are approximate
- [0071](decisions/0071-false-alarms-joining-and-publishing.md) | 2026-11-28 | voicu + voicu-claude | Tracker against false alarms: a node joins a track with two detections in a row, a track is published after 25 s or 12 detections; false tracks on the 199-node plan 46 a day to 2.4
- [0072](decisions/0072-team-ahp-matrices-two-judgements.md) | 2026-11-28 | omar + omar-claude | Team AHP in: four files but two judgements (Voicu = Omar's, Flavius = Ciobo's, with approval); weights 0.344/0.240/0.255/0.161, CR 0.013; Tier 1 unchanged, 7 sites move between Tiers 2 and 3
