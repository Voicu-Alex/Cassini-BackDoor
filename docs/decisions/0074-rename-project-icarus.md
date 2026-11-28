# 0074: The project is renamed Project Icarus

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: the working name in plan line 3 ("rename freely")
- Affects: every file that named the project; `docs/CONTRACTS.md` hop 10 (`meta.format`); `tracker/dtrack/replay.py` and `tracker/out/replay/*.json`; `module_a/build.py`; all modules

## Context
The plan called "Dobrogea Shield" a working name, to be renamed freely. Omar renamed the project for the pitch.

## Decision
- Commit `76dafe6` changed the display name in 11 files: "Dobrogea Shield" became "Project Icarus" ("DOBROGEA SHIELD" became "PROJECT ICARUS" in the Module B figure title).
- This change renames the two machine identifiers that still carried the old name:
  - the replay format id `meta.format` (hop 10) is now `project-icarus-replay/1`, in `docs/CONTRACTS.md`, `tracker/dtrack/replay.py` and both replay files. The version stays `/1`, since the file's fields did not change.
  - the User-Agent that Module A sends to the Overpass API is now `project-icarus-module-a/0.1`.
- The region name "Dobrogea" stays wherever it names the place.

## Alternatives considered
- Keep the old ids and rename only the display name: no risk at all, but the old name would stay in a contract.
- Accept both format ids in readers: no reader in this repo checks `meta.format`, so there is nothing to make tolerant.

## Consequences
- No code in this repository reads `meta.format`; the tracker's 76 tests pass after the change.
- **Voicu:** the Lovable dashboard (decision 0055) lives in its own repository, which was not checked. If it compares `meta.format`, it must accept `project-icarus-replay/1`.
- Generated images (for example the Module B figure) keep the old title until they are rebuilt.
- Commit `76dafe6` went in without a decision; this file records it.
