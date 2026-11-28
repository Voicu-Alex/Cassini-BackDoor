# 0001: The primary user is the civilian critical-infrastructure operator

- Date: 2026-11-27
- Who: team (grilling session, round 1; written up by omar)
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §2 (Q1), §4, §18; Module E alerts
- Source: PROJECT_PLAN.md at f5765a3

## Context
- Military air defence protects military assets. A refinery, a grain terminal or a gas compressor station has no air picture, and its operator learns about a drone when it hits (plan §3.2, §3.3).
- The first README (e3fd776, 19 minutes before the plan) aimed at merchant ships attacked at sea and named Challenge 2. The plan is filed under "Countering transnational crime and terrorism with EU space data".

## Decision
- The primary user is the security duty officer of a critical-infrastructure site in Dobrogea: a port, a refinery, an energy or a gas site.
- Alerts also go to MApN and the police.
- STS, ISU, the Border Police, DIICOT and insurers use the output as well (plan §4.2).

## Alternatives considered
- Merchant ships carrying their own sensors, with alerts to the threatened ships, the Coast Guard and ISU (README at e3fd776): not kept. The plan does not say why.

## Consequences
- False alarms decide adoption: the plan's duty officer mutes the system after three false alarms in a week (§4.1).
- The root README still describes the ship idea and Challenge 2.
