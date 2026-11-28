# 0055: Dashboard front end built with Lovable, fed by a replay file

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: proposed by Module D; waiting for Omar and the owner of Module E (CONTRACTS open point 16)
- Supersedes: —
- Affects: CONTRACTS hops 7 and 10, `replay.json`; PROJECT_PLAN §13.2; Modules D, E

## Context
Module E has no owner (plan §22.4), and no dashboard exists one day before the demo. Plan §13.2 names FastAPI with Leaflet/MapLibre, kepler.gl or Streamlit. Voicu wants to build the front end with Lovable, which generates a React app.

Two facts shaped the choice:
- Lovable cannot work on an existing repository. It creates its own and syncs with it.
- The transport of `detection` and `track` is not settled (open point 1), so there is nothing live to connect to yet.

## Decision
- The dashboard front end is a React + Vite + Leaflet app generated with Lovable, in the repository Lovable creates. This repository links to it.
- It reads `sites.geojson` and `spillover.geojson` as files, and gets its messages from one of two sources behind one interface: a replay file, or a WebSocket that sends the same `detection` and `track` messages one per frame. The WebSocket address comes from `VITE_WS_URL`; host, port and route stay under open point 1.
- Module D writes the replay file: `python -m dtrack.replay` → `tracker/out/replay/replay.json` (fields in CONTRACTS, hop 10). It defines no new message.
- The scripted scenario: an armed Shahed-class drone flies from north of Izmail to the highest-scored site in `sites.geojson` (the port at Tulcea; its `site_id` changes when Module A rebuilds the file, so the replay is regenerated after every rebuild), while a decoy crosses further west and passes through. The `track` messages are the tracker's output on the simulated detections and are not edited.
- Alert levels are computed in the front end, in one file, from plan §13.1.
- The front end also shows three C1 files as map layers, copied unchanged (hop 0): `next_week_watchlist.csv`, `h3_hotspots.csv` and `sar_vessel_scan.csv`.

## Alternatives considered
- Streamlit: fastest to write, but the map redraws on every update and there is no timeline scrubber without custom components.
- A hand-written Leaflet page served by FastAPI: fits the plan, but costs the hours Lovable saves.
- Lovable with its Supabase backend: the tracker is Python; a second backend would have to be fed and kept in step.

## Consequences
- The UI lives outside this repository. A snapshot should be copied in before the final, so the submission is in one place.
- The demo site was picked by score, because plan §22.1 (which site is the story) is still open. `--site` changes it.
- Placeholders and assumptions to come back to:
  - The nodes are Module A's `nodes_plan.geojson` (all 199), and the Shahed-class hearing range is its `acoustic_horizon_m` (2320 m). The decoy still uses the simulator's 2000 m, although `module_a/out/nodes_report.md` measures 625 m for a Gerbera-class decoy; with that value the decoy would hardly be heard. Before the node plan existed the replay used a made-up layout (`--nodes none`).
  - Three nodes are marked `suspected_jamming` for the whole recording, to give the interference layer something to show.
  - Alert rule values the plan does not give (open point 11): an Alert needs `p_reach_10min ≥ 0.5` and is held for 10 s after the last message that qualified; the site shown on a card changes only when another leads by 0.1; `W(payload)` is 1.0 for `unknown`; `tier_weight` is left out of the sort key.
- With the node plan, the first `track` message for the armed drone comes 107 s before it reaches the site (seed 7, state of 2026-11-28 evening): the planned nodes sit within about 2 km of the site rings, so nothing hears the drone further out. Earlier runs on a made-up layout with rows along the border gave 291 s and 355 s. For its first 22 s the track carries the payload call `unloaded_or_decoy`.
- After the armed drone reaches the site, the tracker keeps the track alive (it drops a silent confirmed track only after 900 s). The recording stops 10 s after arrival, so this does not show, but a live feed would show a ghost track.
