# 0010: Open design weaknesses live in WEAKNESSES.md and are resolved with a six-step protocol

- Date: 2026-11-28
- Who: ciobo
- Status: accepted
- Supersedes: —
- Affects: WEAKNESSES.md, PROJECT_PLAN.md, every module
- Source: WEAKNESSES.md at d7a2dc8

## Decision
- WEAKNESSES.md lists the unresolved weaknesses of the design: W1 to W8 at commit 897be6d.
- Whoever resolves one, person or agent, follows six steps: analyse the root cause, propose at least three candidate solutions, score them, write the winner into PROJECT_PLAN.md, delete the entry from WEAKNESSES.md, push.
- Each candidate is scored 0–10 on five criteria, combined into a performance index J from 0 to 100. The weights are reliability gain 30 %, latency 20 %, fit in the 23-byte frame and in 2 KB of RAM 20 %, feasibility within the hackathon 20 %, cost 10 %. The highest J wins.

## Alternatives considered
None recorded.

## Consequences
- A resolved weakness disappears from WEAKNESSES.md. Its candidates and scores survive only in the git history unless they are written down as a decision (0017).
