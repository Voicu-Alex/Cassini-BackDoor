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
