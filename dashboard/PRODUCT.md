# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary, as the product is meant:** the security duty officer of a civilian critical-infrastructure site in Dobrogea, Romania (a port, a refinery, a substation). Not a computer specialist. During an alarm they must understand within seconds which site is threatened, how much time is left and what to do.
- **Primary, as it is shown today (stated by the owner on 2026-11-28):** the jury of the CASSINI Hackathon (defence and space people), who will see the console inside a recorded presentation, not in a live demo. Every screen must read at a glance in a video frame.

## Product Purpose

Project Icarus is the operator console of an early-warning system for drones. Acoustic sensor nodes hear a drone, a tracker estimates where it is and where it is going, and the console shows it on a map with the threatened site, the time left and the recommended actions. Success: someone who has never seen the console can tell, from one frame, where the drone is, which site it threatens and how long remains.

## Positioning

Warning for civilian site operators, not for air defence: low-cost acoustic nodes placed around ranked sites, with EU space data (Copernicus, Galileo/EGNOS timing) behind the placement and the risk picture.

## Operating Context

- Shown as a replay of a recorded, simulated incursion. Two recordings exist: over the Danube border at Tulcea, and in from the sea at Constanța. The recording starts ten seconds before the first detection.
- The map is the main thing on the page. Information about each drone stays available but must not take half the page (owner, 2026-11-28).
- Built with Lovable; the repository syncs both ways with it.

## Capabilities and Constraints

- Data: `detection` and `track` messages, sites with tiers, a sensor plan, zones of interest, EU space layers. The console never invents a field, a number or a status that is not in the data; a missing value is shown as "—".
- Alert levels are Alert, Warning and Watch; the thresholds are placeholders pending a team decision.
- Recommended actions on an Alert: Shelter staff, Stop transfers, Notify ISU and MApN.
- Everything on screen is simulated and must stay labelled as simulated.
- Interface language: English (inferred from the existing console and the European final; not confirmed by the owner).

## Brand Commitments

- Name: Project Icarus. Subtitle: Drone early warning.
- The owner asked for a military or defence feel, and for a console that someone who is not good with computers can use: the important things must stand out.
- Sites and sensors on the map follow Module A's conventions: dark red Tier 1, orange Tier 2, grey Tier 3, blue reserved for sensors.

## Evidence on Hand

- `public/data/replay.json`, `public/data/replay_sea.json`: simulated recordings written by the tracker.
- `public/data/sites.geojson`, `nodes_plan.geojson`, `zones_of_interest.geojson`, `spillover.geojson`, and three EU space layer CSV files.
- No real incident recordings, no customers, no field results. None may be implied.

## Product Principles

1. The map comes first; everything else serves reading it.
2. One glance answers: where is it, what does it threaten, how long is left, what do I do.
3. Nothing is shown that the data does not say, and simulated data is always marked.
4. Plain words over jargon; a non-specialist must be able to read every label.
