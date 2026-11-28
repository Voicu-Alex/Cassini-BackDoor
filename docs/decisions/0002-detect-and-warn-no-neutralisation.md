# 0002: Detect, predict, warn and recommend; neutralisation is out of scope

- Date: 2026-11-27
- Who: team (grilling session, round 1; written up by omar)
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §2 (Q2), §6, §19; every module
- Source: PROJECT_PLAN.md at f5765a3

## Context
The system serves civilian sites. Jamming, spoofing and interception are reserved to the military, and the area already has heavy GNSS interference (plan §3.1, §19).

## Decision
- The system detects, predicts, warns and recommends an action. It hands off to the military: MApN decides on interception.
- Sensing is passive. Nodes receive sound and environmental data and transmit only their own telemetry.

## Alternatives considered
- Neutralisation (jamming, spoofing, interception, lasers, nets): military-only, and spoofing endangers civilian ships and aircraft (§6).

## Consequences
- The product is judged on warning time and on trust, not on drones stopped.
- Passive sensing is the legal and privacy argument of the pitch (§19).
