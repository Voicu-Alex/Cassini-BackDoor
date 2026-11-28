# 0018: The plan and ARCHITECTURE_FLOW.md link to docs/CONTRACTS.md instead of repeating the contracts

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted
- Supersedes: 0017 in part (its consequence that an interface change is made in two places)
- Affects: PROJECT_PLAN header, §10.3 (step 3) and §14; ARCHITECTURE_FLOW header and §4; WEAKNESSES protocol steps 4 and 6; AGENTS.md rules 3 and 5; docs/CONTRACTS.md

## Context
- After 0017 each contract existed in up to three places: `docs/CONTRACTS.md`, PROJECT_PLAN.md (§10.3 for the frame, §14 for the messages) and the interface matrix in ARCHITECTURE_FLOW.md §4.
- Step 4 of the WEAKNESSES.md protocol told agents to write contract changes into PROJECT_PLAN.md §14. An agent following it would have changed the plan and left CONTRACTS.md as it was, and a module built from CONTRACTS.md would have been built on an old message.
- 0017 left the removal from the plan for the team to decide. Voicu decided to do it at once, before anyone builds against either copy.

## Decision
- An interface is defined in `docs/CONTRACTS.md` and nowhere else.
- PROJECT_PLAN.md §14 keeps its heading and number. It now holds a table that maps the old §14.1a, §14.1b, §14.2 and §14.3 to the sections of CONTRACTS.md. Step 3 of §10.3 links to the frame table instead of listing the bytes. A note above the plan's table of contents points to AGENTS.md, CONTRACTS.md and DECISIONS.md.
- ARCHITECTURE_FLOW.md §4 links to the Hops table in CONTRACTS.md instead of repeating the matrix, and its header says where the contracts are. The diagrams are unchanged. Their edge labels are reminders: CONTRACTS.md wins if they disagree.
- WEAKNESSES.md step 4 sends interface changes to CONTRACTS.md and asks for a decision file. Step 6 stages those files too.
- Method stays in the plan: the tiering formula (§9.4), the noise gates (§10.4), the tracker (§12.3) and the fusion rules (§13.1). CONTRACTS.md links to them and no longer repeats their values.
- Nothing was dropped in the move. Before the text was removed, every field name, value and example in §10.3 step 3, §14 and the §4 matrix was checked to be present in CONTRACTS.md.

## Alternatives considered
- Keep both copies and change them in the same commit (the state after 0017): it depends on every agent remembering, and the WEAKNESSES.md protocol said otherwise.
- Keep the copies in the plan under a note "copy, do not edit": a copy still goes out of date, and an agent that reads only the plan would build on it.
- Make the plan the source and drop CONTRACTS.md: every interface change would again touch the 950-line file that all four edit, and the open points and the files of the space layer have no place in §14.
- Move the noise gates and the fusion rules into CONTRACTS.md as well: they are what one module does, not what two modules agree on, and removing them would empty §10.4 and §13.1 of the plan.

## Consequences
- References to "§14.1", "§14.2" and "§14.3" in the plan, in ARCHITECTURE_FLOW.md and in WEAKNESSES.md still resolve: §14 lists them, with a link each.
- Omar, Ciobo and Flavius have not agreed to this yet, and the change edits text they wrote (plan §10.3 and §14, ARCHITECTURE_FLOW §4, WEAKNESSES steps 4 and 6). The removed text stays in the git history at `897be6d`, so the change can be reverted.
- A teammate with unpushed edits to the old §14, to §10.3 step 3 or to the §4 matrix gets a conflict on the next rebase. That edit belongs in CONTRACTS.md (AGENTS.md, hard rules).
- An agent that loads neither AGENTS.md nor CONTRACTS.md on its own still reaches them, because the plan, ARCHITECTURE_FLOW.md and WEAKNESSES.md point there.
