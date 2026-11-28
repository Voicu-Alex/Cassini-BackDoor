# 0005: EU space technology is the backbone: every module uses Copernicus, Galileo or EGNOS

- Date: 2026-11-27
- Who: team (grilling session, round 1; written up by omar)
- Status: accepted, extended by 0012
- Supersedes: —
- Affects: PROJECT_PLAN §2 (Q5), §8; every module
- Source: PROJECT_PLAN.md at f5765a3

## Context
The hackathon judges the use of space data. The plan rates "judges say not enough space data" as a medium-likelihood, high-impact risk (§20).

## Decision
EU space services carry the system; they are not added for show. Plan §8 maps each service to the module that depends on it:
- A: Copernicus Sentinel-2, the Land Monitoring Service and the DEM, for the site map and the tiers.
- B: Galileo PPS timing, OSNMA authentication and EGNOS, for node time and position.
- E: Sentinel-1 change detection for damage reports, and Copernicus EMS as the activation path.

## Alternatives considered
None recorded.

## Consequences
- Each module has to show its space dependency in the pitch (§8 is "the judges' checklist").
- §8 has no row for Module D. Its link is indirect: GNSS health scales the tracker's measurement noise, and the Copernicus-based tiers weight the predicted destination.
- 0012 adds Kinéis satellite connectivity to the list.
