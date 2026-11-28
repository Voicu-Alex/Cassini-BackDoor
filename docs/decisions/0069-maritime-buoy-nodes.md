# 0069: Maritime acoustic nodes on moored buoys

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: `module_a/place_sea.py`, `module_a/out/sea_nodes.geojson` (CONTRACTS hop 11, proposed, open point 19), `module_a/out/sea_report.md`, `module_a/out/map.html`; Modules A, B, C, E

## Context
The land plan (decision 0053) can only hear sea-side attacks from the shore. Its red team reports them separately and doesn't use them to pass a site, and Sulina port fails because the Danube Delta leaves no land candidates. Omar asked for maritime sensors placed in the water at the best points. Legality (in Romania, putting sensors in the sea needs approval) is left for the pitch on purpose.

## Decision
- **What protects what:** the targets are every Tier 1 site and every critical site (decision 0050's list) with at least one attack that starts over the sea, 15 km out. This gives 27 sites.
  - This is not 0053's rule ("the last 3 km is over the sea"). On the hand-traced coast that rule left out Sulina (3.8 km from the traced line) and Petromidia (3.6 km), although both are at the water.
  - The rule was changed after the first run showed those two missing, so the results of both rules are given below. Land nodes count first, so the wider rule adds buoys only where land can't already confirm.
- **Where buoys may go:** open-water points on a 1 km grid, east of the hand-traced coast, at least 300 m off it, where Copernicus GLO-90 reads exactly 0 m (sea). That gives 1,921 candidates. Depth, shipping lanes, moorings and permits are not modelled.
- **Sensor:** the same node, microphone 0.65 m above the water on Module B's spar buoy (the model ignores the mic height: reach depends on the slant distance to the drone). It is designed on Module C's measured Shahed-class curve with the background 10 dB louder (wind and waves): reach 1,010 m at 500 m altitude, frame in ≥ 50 % of seconds.
  - The curve was re-measured with 0052's code and seeds (`raw/pd_shahed.json`). It matches the committed numbers exactly: 2,375 m and 1,125 m at 50 % (calm and loud).
- **Placement:** greedy multi-cover. A node can confirm an attack when P(≥ 4 frames before the attack is 60 s from impact) ≥ 0.95, using a Poisson tail on the measured per-second probabilities (a shortcut; the red team uses the real per-second draws). Every sea-side attack (direction × 50 / 500 / 1,000 m) needs k capable nodes, with land nodes counted first. k goes from sparse to dense, as in 0053, and the first k that passes at every site is kept.
- **Judge:** place_nodes.py's red team (0053) on the sea-side attacks only, with 0053's pass bar unchanged: ≥ 95 % confirmed ≥ 60 s before impact per site on the loud sea, and ≥ 90 % with any one buoy lost (N-1, 500 m). Land nodes are not dropped in the N-1 check.

## Results (synthetic, coastal sites only; the final plan with the offshore assets is in [0070](0070-offshore-assets-and-platform-nodes.md))
| Rule for "sea-facing" | Sites | k = 2 | k = 3 |
|---|---|---|---|
| Last 3 km over the sea (0053's rule; first run) | 21 | 36 buoys, 16–17 of 21 pass (N-1 fails at 4–5) | 56 buoys, 21 of 21 |
| Attack starts over the sea (kept) | 27 | 47 buoys, 24 of 27 | **69 buoys, 27 of 27** |

- With land nodes only, the loud-sea share of sea-side attacks confirmed ≥ 60 s ranges from 0.4 % (Constanța Sud–Agigea) to 100 %; most sites are at 8–57 %. With the buoys every site is at 100 %, in both loud and calm seas, and at 100 % with any one buoy lost.
- **Sulina, over all directions** (a one-off check with the same red team, land and sea attacks): 82.0 % with land nodes only, 100 % with the buoys (calm sea); 61.9 % and 98.3 % on the loud sea. The land plan's only failing site is closed by the buoys.
- Buoys sit 0.3 to 11.7 km offshore (median 2.0 km), in a belt off Midia, Mamaia, Constanța, Agigea, Eforie, Mangalia and Sulina.

## Alternatives considered
- Shore-edge structures only (jetties, breakwaters, platforms): legally easier, but Omar asked for the ideal water points first.
- Adding sea attacks to `nodes_plan.geojson`: it would change hop 1 for Module B. A separate proposed file leaves it untouched until Ciobo and Flavius agree (open point 19).
- Hydrophones against drone boats: there is no measured underwater curve, so none is placed.

## Consequences
- Not modelled: Gerbera-class decoys at sea, drone boats, buoy drift, power and uplink. The node's Kinéis link and the 8-bit `node_id` issue (open point 7) now cover 268 nodes.
- The coast is hand-traced to about 1 km. Some near-shore candidates may be in harbour basins, which the DEM also reads as water.
