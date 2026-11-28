# Decision records

One file per decision: `NNNN-short-slug.md`. The next number is the highest existing one plus 1. Add one line to [`../DECISIONS.md`](../DECISIONS.md) in the same commit.

## What counts as a decision
Anything a teammate could later ask "why?" about:
- a choice between two or more reasonable options (a library, an algorithm, a parameter value, a data source)
- an assumption made because information was missing
- a placeholder value that will need replacing
- a shortcut taken for time, and what it costs
- a departure from `PROJECT_PLAN.md` or `docs/CONTRACTS.md`
- the solution chosen for an entry in `WEAKNESSES.md` (write it here before deleting the entry)

## Rules
- Commit the decision with the change it explains, or before it. Stage it by path (decision 0011).
- A merged decision is never edited. To change one, write a new file with `Supersedes: NNNN` and change the `Status` line of the old file. That line is the only edit allowed.
- If the decision changes an interface, update `docs/CONTRACTS.md` in the same commit.
- If two people take the same number, the later one renumbers when rebasing.
- Write what is known. If no alternative was considered, or no reason was recorded, say so.

## Template

```markdown
# NNNN: <title>

- Date: YYYY-MM-DD
- Who: <person> | <person> + <person>-<agent>
- Status: accepted | accepted, extended by MMMM | superseded by MMMM
- Supersedes: — | NNNN
- Affects: <plan sections / contracts / modules>
- Source: <commit or document>   (only for a decision written up after the fact)

## Context
<What forced a choice? What did we know and not know?>

## Decision
<What we chose, stated plainly.>

## Alternatives considered
- <option>: <why not>

## Consequences
<What this makes easier or harder, and the risks or placeholders to come back to.>
```
