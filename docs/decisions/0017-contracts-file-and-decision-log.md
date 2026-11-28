# 0017: Interfaces live in docs/CONTRACTS.md, each decision gets one file in docs/decisions/, and AGENTS.md makes both mandatory

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted, extended by 0018
- Supersedes: —
- Affects: AGENTS.md, CLAUDE.md, GEMINI.md, docs/; PROJECT_PLAN §2 and §14; ARCHITECTURE_FLOW §4; WEAKNESSES.md

## Context
- Interfaces are spread over PROJECT_PLAN.md §10.3 and §14 and ARCHITECTURE_FLOW.md §4. The plan is about 950 lines, and four people and their agents edit it on `main` (0011).
- Decisions are a seven-row table without reasons (§2). The reasons for the changes of 28 November are only in commit messages, and a resolved weakness is deleted from WEAKNESSES.md (0010).

## Decision
- `docs/CONTRACTS.md` describes every interface between modules. An interface change is made there first, in its own commit or together with the code.
- `docs/decisions/NNNN-slug.md` holds one decision per file, with a one-line index in `docs/DECISIONS.md`. A merged decision is not edited; a new one supersedes it.
- `AGENTS.md` at the repo root states the rules for every agent session. It keeps the team's existing rules (0010, 0011) and adds two: contracts first, and a decision file for every choice. `CLAUDE.md` and `GEMINI.md` point to it.
- A weakness resolved through the WEAKNESSES.md protocol is written up as a decision before its entry is deleted.
- Decisions 0001 to 0016 were written on 2026-11-28 from the plan, the ML docs and the git history. They carry the date and the author of the commit that introduced them.

## Alternatives considered
- Keep everything in PROJECT_PLAN.md: every interface change and every decision would touch the one file all four edit, and the reasons would stay in commit messages.
- One DECISIONS.md holding all the text: two people appending to the same file conflict on almost every push.
- The two docs without AGENTS.md: the other agents follow WEAKNESSES.md and ARCHITECTURE_FLOW.md, which send interface changes to PROJECT_PLAN.md §14, so CONTRACTS.md would fall behind without anyone noticing.
- Replace PROJECT_PLAN.md §14 with a link right away: it removes text from a file the other three are editing, without their agreement. Left for the team to decide. (Done later the same day: 0018.)

## Consequences
- PROJECT_PLAN.md §14 and ARCHITECTURE_FLOW.md §4 still show the contracts, and step 4 of the WEAKNESSES.md protocol still names only the plan. Until they link to CONTRACTS.md, an interface change has to be made in both places. (They link to it since 0018.)
- Omar, Ciobo and Flavius have not confirmed these rules yet.
- CONTRACTS.md lists 13 points that the plan leaves undefined. They are open, not decided.
- Two people can take the same decision number. The later one renumbers when rebasing.
