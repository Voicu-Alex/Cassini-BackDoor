# 0038: Midia, Mangalia and Sulina ports are added; an unconfirmed Tuzla site stands in for Neptun Deep onshore

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: — (extends 0021)
- Affects: `sites.geojson`; PROJECT_PLAN §9.2; Module A

## Context
Decision 0021 missed three ports because OSM tags them `landuse=harbour` or `industrial=shipyard`, which the first query didn't ask for. The plan also lists the Neptun Deep onshore facilities near Tuzla. Small-box Overpass queries on 2026-11-28 found:
- **Midia:** relation 8051951 "Portul Midia" (`landuse=harbour`), next to Petromidia.
- **Mangalia:** way 754625481 "Quay C" (`landuse=harbour`) and way 588981059 "Damen Shipyards Mangalia" (`industrial=shipyard`).
- **Sulina:** way 88180475, unnamed `landuse=harbour` at 45.156 N, 29.676 E.
- **Tuzla:** ways 1551365072 and 1551365079, unnamed `landuse=industrial` at about 43.974 N, 28.645 E. Esri imagery shows a fenced plant with process equipment, but nothing in OSM or the imagery names it.

## Decision
- `landuse=harbour` and `industrial=shipyard` count as `port` everywhere (a second cached query, `raw/osm_extra.json`).
- The two Tuzla ways are added as `gas_facility` named "industrial site near Tuzla (unconfirmed Neptun Deep onshore)". **This is an assumption.** It gets no named overrides: no extra cascade or symbolic value is given to Neptun Deep until someone confirms the site.

## Alternatives considered
- Leaving Neptun Deep out: it's the region's main new energy asset and the plan names it, so an honest "unconfirmed" beats a silent gap.
- Naming it "Neptun Deep" outright: not verified, so no.

## Consequences
- Anyone who knows the site should confirm it or correct the OSM ids. Then a new decision can give it Neptun Deep's cascade and symbolic values.
