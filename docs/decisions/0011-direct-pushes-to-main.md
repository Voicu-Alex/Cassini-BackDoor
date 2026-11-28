# 0011: Everyone commits straight to main, without pull requests

- Date: 2026-11-28
- Who: ciobo
- Status: accepted
- Supersedes: —
- Affects: every commit; AGENTS.md
- Source: WEAKNESSES.md step 6 at d7a2dc8

## Context
Four people and their agents edit the same Markdown files during the hackathon.

## Decision
- There are no branches and no pull requests. Commits go to `origin/main`.
- Files are staged by explicit path. `git add .` and `git add -A` are not used, because they can pick up a teammate's datasets or unfinished experiments.
- A Markdown edit stays inside the subsection being changed.
- The sequence is: commit, `git fetch origin main`, `git pull --rebase --autostash -X patience origin main`, `git push origin main`.
- On a conflict in a shared Markdown file, both sides are kept. It is never resolved with `--ours` or `--theirs`.

## Alternatives considered
- Pull requests: not used. The reason is not recorded.

## Consequences
- Nothing is reviewed before it lands on `main`.
