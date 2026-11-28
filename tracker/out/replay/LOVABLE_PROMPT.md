Build "Project Icarus": a single-screen operator console that warns the security duty officer of a critical-infrastructure site (port, refinery, substation) in Dobrogea, Romania, about incoming drones. Acoustic sensor nodes hear a drone, a tracker estimates where it is and where it is going, and this console shows it on a map with alert cards. It will be shown on a projector to a jury of defence people, so it must look like a calm, dense operations tool: no landing page, no marketing copy, no login.

## Stack and limits
- React + Vite + TypeScript + Tailwind + shadcn/ui, map with `react-leaflet`.
- Front end only. No Supabase, no database, no auth, no API routes.
- Desktop layout for 1920×1080. One page, no routing.
- Never invent a field, a number or a status that is not in the data described below. If a value is missing, show "—".

## Data
Everything is loaded with `fetch` from `/data/` (the `public/data/` folder):
- `/data/sites.geojson`: protected sites.
- `/data/spillover.geojson`: settlements near the border.
- `/data/replay.json`: a recorded incursion.

Create small placeholder files with exactly the shapes below so the app runs. I will overwrite them with the real files through GitHub, so read every property defensively.

### sites.geojson
FeatureCollection of Polygon features. `properties`:
```json
{"site_id": "S-084", "name": "Port Tulcea Aval", "category": "port", "score": 71.4, "tier": 1,
 "rank_p05": 1, "rank_p95": 1, "p_tier1": 1.0, "ring_m": 5000}
```
`tier` is 1, 2 or 3 (1 is the most important). `ring_m` is the radius of the protection ring around the site centre. `category` is one of: nuclear_plant, refinery, fuel_storage, gas_facility, thermal_plant, wind_farm, solar_farm, substation, port, bridge, water_treatment, wastewater_plant, hospital, border_crossing.

### spillover.geojson
FeatureCollection of Point features. `properties`: `{"name": "Tulcea", "place": "city", "pop_1km": 11706, "spillover_score": 90.2, "border_km": 7.9}`.

### replay.json
```json
{
  "meta": {"synthetic": true, "note": "...", "t_start": "2026-11-29T03:10:00.000Z", "t_end": "2026-11-29T03:23:04.000Z",
           "demo_site": "S-084", "jammed_nodes": ["AC-03"]},
  "nodes": [{"node_id": "AC-01", "lat": 45.252363, "lon": 28.534191, "alt_m": 20.0}],
  "truth": [{"label": "armed Shahed-class, flies at the demo site", "kind": "shahed", "armed": true, "target_site": "S-084",
             "path": [{"t_utc": "2026-11-29T03:10:30.000Z", "lat": 45.4736, "lon": 28.9323, "alt_m": 300}]}],
  "messages": [ ...detection and track messages, sorted by t_utc... ]
}
```
A `detection` message (one node heard something):
```json
{"msg_type": "detection", "node_id": "AC-03", "sensor": "acoustic", "t_utc": "2026-11-29T03:20:14.809656Z",
 "time_source": "gnss_pps", "node_pos": {"lat": 45.230291, "lon": 28.603949, "alt_m": 20.0, "hpe_m": 1.5},
 "gnss_status": {"fix": "3d", "sbas_egnos": true, "galileo_sats": 8, "osnma": "authenticated", "health": "ok"},
 "class": "drone_fixed_wing", "class_conf": 0.87, "bearing_deg": 312.5, "bearing_sigma_deg": 4.0, "elevation_deg": 8.0,
 "extra": {"payload_assessment": {"status": "armed_or_loaded", "confidence": 0.84}}}
```
A `track` message (the tracker's estimate of one drone, sent every 2 s per track):
```json
{"msg_type": "track", "track_id": "TRK-0002", "t_utc": "2026-11-29T03:17:35.000Z",
 "state": {"lat": 45.10, "lon": 28.50, "alt_m": 150, "speed_mps": 48, "heading_deg": 150},
 "cov_m": [[400, 0], [0, 400]],
 "class": "drone_fixed_wing", "p_real": 0.78, "payload_status": "armed_or_loaded", "payload_conf": 0.84,
 "confirmations": ["AC-03", "AC-05", "AC-07"],
 "prediction": [{"dt_s": 60, "lat": 45.07, "lon": 28.54, "radius90_m": 600},
                {"dt_s": 300, "lat": 44.95, "lon": 28.70, "radius90_m": 3500},
                {"dt_s": 600, "lat": 44.85, "lon": 28.80, "radius90_m": 7000}],
 "threatened_sites": [{"site_id": "S-084", "p_reach_10min": 0.41, "eta_s": 420, "tier": 1}]}
```
Enums:
- `class`: drone_fixed_wing | drone_multirotor | aircraft_helicopter | vehicle_road | background_wind
- `payload_status`: armed_or_loaded | unloaded_or_decoy | unknown
- `gnss_status.health`: ok | degraded | suspected_jamming | suspected_spoofing
- `heading_deg`: degrees clockwise from true north.
- `prediction[]`: predicted position `dt_s` seconds ahead; `radius90_m` is the radius of the circle that holds the drone with 90 % probability.
- `threatened_sites[]`: `p_reach_10min` is the probability that the drone enters that site's ring within 10 minutes, `eta_s` the expected seconds until it does. Join on `site_id` to get the site name.

## Data layer (keep it in one place)
- `src/lib/types.ts`: TypeScript types for the shapes above.
- `src/lib/feed.ts`: one hook, `useFeed()`, with two sources behind the same interface:
  - **Replay** (default): loads `/data/replay.json` and plays `messages` by `t_utc` on a simulated clock.
  - **Live**: if the env var `VITE_WS_URL` is set, open a WebSocket to it. Each text frame is one JSON `detection` or `track` message, same shapes. Reconnect with backoff and show the connection state.
- `src/lib/state.ts`: a pure function `buildState(messages, t)` that returns the picture at time `t` from all messages with `t_utc <= t`. Seeking on the timeline calls it again; nothing else holds history.
  - Tracks: latest message per `track_id`, plus the trail of its past positions. A track with no message in the last 10 s is "stale": draw it greyed out.
  - Nodes: start from `replay.nodes`, add any node seen in a detection (`node_pos`). A node's GNSS health is the `gnss_status.health` of its latest detection ("ok" until it has one). A node "is hearing" if it sent a detection in the last 3 s.
- `src/lib/alertRules.ts`: the only place where alert levels are decided, with the constants at the top and a comment that they are placeholders:
  - **Alert** (red): `payload_status` is armed_or_loaded, at least 2 `confirmations`, and some threatened site of tier 1 or 2 has `eta_s < 600` and `p_reach_10min >= 0.5`.
  - **Warning** (amber): at least 2 `confirmations`, and not an Alert. This includes decoys.
  - **Watch** (green): everything else.
  - Sort key within a level: `p_real × W × max p_reach_10min`, where W = 1.0 for armed_or_loaded and unknown, 0.35 for unloaded_or_decoy.

## Screen
**Top bar.** "Project Icarus", the current time in UTC, counts of Alert / Warning / Watch tracks, the number of nodes whose GNSS health is not ok. In replay mode a permanent badge: "REPLAY · simulated data". In live mode: the connection state.

**Map (most of the screen).** Basemap: Esri World Light Gray, tiles `https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`, attribution "Tiles © Esri, HERE, Garmin · Site data © OpenStreetMap contributors". Start fitted to the nodes. Layers, each with a toggle in a small layer control:
1. Sites: polygon plus a circle of radius `ring_m`, coloured by tier (tier 1 strongest). Tier 3 is off by default. Tooltip: name, category, tier, score.
2. Sensor nodes: small dots, coloured by GNSS health (ok green, degraded yellow, suspected_jamming or suspected_spoofing red). A node that is hearing pulses.
3. GNSS interference: a soft red halo around every node whose health is not ok.
4. Tracks: an arrow rotated by `heading_deg`, red for armed_or_loaded, amber for unloaded_or_decoy, grey for unknown, with its trail. Label: track id.
5. Prediction: for the selected track (or all, by toggle), translucent circles of radius `radius90_m` at the three predicted positions, joined to the current position by a dashed line, each labelled +1 min, +5 min, +10 min. Highlight the ring of the site with the highest `p_reach_10min` and draw a thin line to it.
6. Settlements at risk (`spillover.geojson`), off by default: circles sized by `spillover_score`.
7. Simulated ground truth (`replay.truth`), off by default and only in replay mode: the true path of each drone as a thin dotted line.

**Right panel: alert cards**, sorted by level and then by the sort key. Each card: level badge, track id, class, payload status with `payload_conf`, `p_real`, the most threatened site (name, tier), ETA as a mm:ss countdown, `p_reach_10min` as a percentage, the confirming nodes, speed in km/h, altitude, heading. Clicking a card selects the track and pans the map to it. A red Alert card also shows the recommended actions: "Shelter staff", "Stop transfers", "Notify ISU and MApN". Empty state: "No tracks."

**Bottom: timeline** (replay mode only). Play/pause, speed 1× / 4× / 16×, a scrubber from `meta.t_start` to `meta.t_end`, and tick marks where each track first appears and where it first becomes an Alert. A "Jump to first track" button.

## Quality bar
- Seeking backwards and forwards must give the same picture as playing through.
- No layout shift when cards appear. The map never re-centres on its own after the first fit.
- If a data file is missing or malformed, show which file and why instead of a blank screen.
