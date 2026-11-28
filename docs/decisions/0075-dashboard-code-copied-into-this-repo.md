# 0075: The dashboard's code is copied into this repository, in `dashboard/`

- Date: 2026-11-29
- Who: voicu + voicu-claude
- Status: accepted
- Supersedes: —
- Affects: decision 0055 (dashboard built with Lovable); new folder `dashboard/`; `README.md`

## Context
The dashboard (landing page and operator console, public at https://icarusalert.com) lives in its own private repository, `Voicu-Alex/screenshot-match`, because Lovable needs a repository of its own to sync with and publish from. Nothing in this repository showed that work: the latest commits here were hours older than the site, and anyone given only this repository could not see the front end.

## Decision
- `dashboard/` holds a copy of the dashboard repository at its commit `3c7ef5a` (2026-11-29): every tracked file except `.env`.
- `.env` is left out. It holds only the Lovable Cloud project address and publishable key, which are public by design, but rule "never commit `.env` files" is kept without exception.
- The Lovable repository (https://github.com/Voicu-Alex/screenshot-match) stays the source of truth; `README.md` links to it. Changes are made there, and the site is published from there. `dashboard/` is refreshed by copying again; it is never edited here first.
- `dashboard/AGENTS.md` is Lovable's own rules file for that code. It applies only inside `dashboard/`; this repository's `AGENTS.md` still governs everything else.

## Alternatives considered
- Link only (a line in the README): no duplication, but the code stays invisible to anyone who has access to this repository and not the other.
- Git submodule: always points at the exact commit, but a reader needs access to the private dashboard repository to see anything, which is the problem being solved.
- Move the dashboard here and point Lovable at this repository: Lovable syncs a whole repository on `main`, not a subfolder, and would start committing into the team's repository.

## Consequences
- The copy goes stale as the dashboard changes. Whoever refreshes it names the dashboard commit in the commit message.
- The dashboard does not read `meta.format`, so the rename in decision 0074 needs no change there. Its replay files in `dashboard/public/data/` still carry the old id `dobrogea-shield-replay/1`; they were copied before the rename and have not been regenerated.
- To run the copy: `cd dashboard && npm install && npx vite dev`. Push notifications need the Lovable Cloud secrets and do not work from a local copy.
- The dashboard's 61 tests passed at commit `3c7ef5a` in its own repository; they were not rerun from this folder.
