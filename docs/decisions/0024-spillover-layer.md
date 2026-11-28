# 0024: A separate spillover-exposure layer for settlements near the Danube border

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted by Module A; interface proposed (CONTRACTS open point 14)
- Supersedes: —
- Affects: CONTRACTS hop 8 and `spillover.geojson`; PROJECT_PLAN §9.9; Modules A, E

## Context
Drones aimed at the Ukrainian ports of Izmail and Reni have come down on the Romanian bank (Plauru, Ceatalchioi). Those villages are not targets, and the site score (decision 0019) rightly gives them little weight. But ISU needs to know where people are exposed.

## Decision
- `module_a/out/spillover.geojson` lists OSM villages, towns and cities within 20 km of the border line.
- Each gets `spillover_score = 100 × T × log(1 + pop_1km) / log(1 + max)`, using GHSL population within 1 km.
- It is kept apart from `sites.geojson` and shown as its own layer on the Module A map.
- The fields are defined in CONTRACTS.md. The Module E owner decides how it reaches ISU (open point 14).

## Alternatives considered
- Settlements as sites in `sites.geojson`: that would mix targeting and collateral exposure in one ranking, which is what decision 0019 avoids.

## Consequences
- First run: 38 settlements. Tulcea, Tudor Vladimirescu, Somova, Mineri and Isaccea lead. Plauru and Ceatalchioi, where drones actually came down, sit in the top 10 because of their high T, despite small populations.
- 20 km and the 1 km population radius are placeholders.
