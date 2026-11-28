# 0006: Trajectory prediction uses a Kalman or particle filter, not Grover's algorithm

- Date: 2026-11-27
- Who: team (grilling session, round 1; written up by omar)
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §2 (Q6), §12; Module D
- Source: PROJECT_PLAN.md at f5765a3

## Context
Grover's algorithm had been proposed for predicting where a drone is heading. Drones zig-zag and loiter, so the target cannot be read off the flight path (§3.2).

## Decision
- Module D is a classical tracker: a constant-velocity Kalman filter first, an EKF or UKF for bearing measurements, then IMM (constant velocity, coordinated turn, loiter) or a particle filter (§12.3).
- The wording in §2 became "Kalman / IMM / particle filter" on 2026-11-28 (046b576).

## Alternatives considered
- Grover's algorithm: it speeds up searching an unsorted list. It does not model motion, it needs a quantum computer or a simulator, and it gives no advantage at hackathon scale. Judges with a technical background would flag it (§12.2).
- A slide on quantum optimisation for sensor placement stays optional, as future work (§12.2).

## Consequences
- Module D is measured against a straight-line extrapolation and has to say so if it does not beat it (§12.5).
