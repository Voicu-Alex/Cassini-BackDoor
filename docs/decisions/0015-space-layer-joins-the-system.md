# 0015: The Machine Learning/ pipeline becomes the space layer of the system; AIS-dark vessels and radar blind spots enter the scope

- Date: 2026-11-28
- Who: ciobo
- Status: accepted
- Supersedes: 0003 and 0004 in part (scope and area grow; nothing is removed)
- Affects: PROJECT_PLAN §2 (Q3, Q4, Q5, Q7), §6, §7, §11; ARCHITECTURE_FLOW.md; CONTRACTS (hop 0); Modules A, D and E
- Source: PROJECT_PLAN.md and ARCHITECTURE_FLOW.md at 046b576

## Context
- Flavius's pipeline in `Machine Learning/` was committed between 03:30 and 06:08 on 28 November as a stand-alone analysis of the Black Sea: a vessel detector on Sentinel-1, an interference map and a weekly forecast (0007, 0008, 0009).
- The plan of 10:28 that morning was acoustic-only and did not use it.

## Decision
- The pipeline is layer 1, "macro space intelligence" (Module C1). The acoustic nodes are the tactical layer.
- The scope grows from air drones to air drones plus AIS-dark vessels and the electronic-warfare blind spots seen by Sentinel-1.
- The area grows from Dobrogea to Dobrogea plus the Black Sea H3 grid, including Neptun Deep.
- The C1 files feed Module A (threat exposure, criterion C5, and sensor placement), Module D (offshore launch priors) and Module E (map layers).
- The story for the pitch: satellites show where ships hide and where satellites are blind, and that is where the acoustic nodes go.

## Alternatives considered
None recorded.

## Consequences
- The risk table in the plan still lists dark ships under scope creep, to be kept on a "next steps" slide (§20). That row predates this decision.
- How the tracker uses the dark-vessel positions is not defined (CONTRACTS, open point 13).
- A Sentinel satellite revisits every few days. The space layer says where to place sensors, not where a drone is now (§6).
