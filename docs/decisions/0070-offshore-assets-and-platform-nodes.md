# 0070: Offshore assets get their own sensors: Neptun Deep, Ana, the Petrom platforms and the Constanța anchorage

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: — (extends [0069](0069-maritime-buoy-nodes.md), whose coastal-site method is unchanged)
- Affects: `module_a/place_sea.py`, `module_a/out/sea_nodes.geojson` (hop 11, proposed), `module_a/out/sea_assets.geojson`, `module_a/out/sea_report.md`, `module_a/out/map.html`; Modules A, B, E

## Context
The buoys of 0069 guard only the last 15 km into coastal land sites, about 3.5 % of the territorial sea. They leave out the offshore assets that matter most commercially (Neptun Deep, the Midia gas platforms) and the anchorage, where ships wait. None of these are in `sites.geojson`, which holds land sites from OSM. Omar asked to cover Neptun Deep and to show every sensor that would be useful for both the commercial and the government pitch.

## Decision
- **Sea assets, kept out of `sites.geojson`** (so hop 2 doesn't change) and written to `out/sea_assets.geojson` with an id `X-…` and the source of each position:
  - **From OSM** (`man_made=offshore_platform`, south of 45.0° N; the one platform further north is in Ukrainian waters): the six OMV Petrom platforms PGSU 3, 4, 6, 7, PFSS-8 and PFSS-U, off the Danube Delta.
  - **Not in OSM, taken as field-level points from third parties** (Global Energy Monitor, MarineLink Ports Directory); all **approximate**:
    - the Neptun Deep production platform, put at the Pelican South field point (44.034, 30.533);
    - the Domino subsea wells (43.881, 30.717);
    - the Ana platform, Midia Gas Development (44.0717, 29.9699);
    - the Constanța anchorage (44.1393, 28.7794).
  - The two traffic separation lanes from OSM are drawn as context. OSM has no subsea pipelines or cables in Romanian waters, so none are drawn, and no route is invented.
- **Platforms and the anchorage are targets** for the same placement and red team as 0069, with every attack direction counted (open sea all round).
- **Every platform carries a node on its deck** (air mic + hydrophone), placed before any buoy, because a node there needs no mooring and the operator has a reason to host it. Buoys then fill the gaps.
- **Domino's subsea wells** get one hydrophone node (`underwater_watch`) against drone boats and divers. There is no underwater detection curve, so it is drawn but not judged.
- The sea polygon reaches 32° E so that Neptun Deep is inside. Candidates are on a 1 km grid within reach of each target: 7,151 open-water points plus the 8 platform decks.

## Results (synthetic, Module C's measured Shahed-class curve on the loud sea)
- Design sweep: k = 2 gives 148 buoys, 31 of 36 targets pass; **k = 3 gives 207 buoys + 8 platform nodes, 36 of 36 pass** (≥ 95 % of sea-side attacks confirmed ≥ 60 s before impact, and ≥ 90 % with any one buoy lost).
- Every offshore asset goes from 0 % (land nodes can't hear it) to 100 %. The 27 coastal sites stay at 100 %.
- 216 sea nodes in all, including the Domino hydrophone. 80 of them serve coastal sites; the rest ring the offshore assets. They sit 0.3 to 143 km offshore (median 28 km).

## Alternatives considered
- Add the sea assets to `sites.geojson` with a new `SiteCategory`: they have no C1–C7 scores, and it would change hop 2 for Modules D and E. Kept apart until the team agrees.
- Covering the open sea or the shipping corridor with buoys: about 1,500–2,000 buoys for the 12-mile strip alone at 1 km reach. Left to C1's AIS/SAR layer and to ship-mounted sensors.
- Drawing the Neptun Deep–Tuzla and Ana–Vadu pipelines as straight lines: they would look like data and aren't.

## Consequences
- The positions of Neptun Deep, Ana and the anchorage must be replaced with operator or chart coordinates before anything leaves the team.
- Buoy rings around platforms 100+ km offshore need power and an uplink. That is Ciobo's question (CONTRACTS open point 19).
- Drone boats, mines and decoys at sea are not judged by any of this.
