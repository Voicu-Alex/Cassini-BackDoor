# 0029: The dark-vessel scan links detections into objects across passes, flags objects that never move, and keeps scores of 0.35 and above

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS (`sar_vessel_scan.csv`: new columns `object_id` and `persistent`, score threshold); Modules D and E (offshore priors, map layer); Module C1
- Source: `Machine Learning/src/cv/detect.py` (`group_objects`, `--conf`), `data/outputs/sar_vessel_scan.csv` (commit dd21d51)

## Context
- A scan takes every Sentinel-1 pass of the week. A ship anchored all week is detected once per pass, so the row count overstates the number of ships.
- With the retrained detector (0028), the Sevastopol scan went from 14 to 26 detections. Looking at each one, some are thin straight lines or Y shapes 50–60 m from the shore, at the same spot on every pass: piers or floating booms.

## Decision
- Within one scanned area, detections less than 60 m apart get the same `object_id`.
- `persistent` is true for an object seen at the same spot on at least half of the usable passes (at least 3) on at least 3 days. Radar alone cannot tell a ship moored all week from a fixed structure, so these are flagged for a human, not removed.
- Reports count objects, not rows.
- The scan keeps detections with a score of 0.35 or more (`--conf`, default 0.35). At this threshold the detector's box recall on the held-out test chips is 0.931 and precision 0.939.

## Alternatives considered
- Count rows: double-counts every anchored ship.
- Drop detections near land: also drops ships moored at quays, which are the ones that matter at Sevastopol.
- Keep the detector's own threshold of 0.25: more faint detections, and the published numbers were measured at 0.35.

## Consequences
- Week of 20–26 Nov 2026: Sevastopol 13 objects, none with AIS, 3 of them persistent; Odesa 0 of 7 with AIS; Novorossiysk / CPC 3 of 19; Constanța anchorage (control) 35 of 38; Bosphorus 0 of 5 over 2 usable passes.
- A moving ship seen on two passes becomes two objects, so objects can still overcount ships in a lane.
- 60 m and "half of the passes" are judgement calls, not tuned values.
