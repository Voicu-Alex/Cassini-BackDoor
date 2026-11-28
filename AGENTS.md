# Agent rules: Dobrogea Shield

Four people work on this repo, each with one or more AI agents, on different laptops, all pushing to `main`. **Git is the only coordination channel**: if it isn't pushed, nobody else knows about it. Follow these rules in every session.

## Files that coordinate us
| File | Purpose |
|---|---|
| `PROJECT_PLAN.md` | What we are building and why. One section per module, plus timeline, demo and pitch. It links to `docs/CONTRACTS.md` for every interface. |
| `ARCHITECTURE_FLOW.md` | Who owns which module and how data flows between them, as diagrams. |
| `docs/CONTRACTS.md` | Interfaces between modules: files, messages, the 23-byte frame, shared enums, env vars, entry points. The only place where they are defined. |
| `docs/DECISIONS.md` | Index of decisions. One line per file in `docs/decisions/`. |
| `docs/decisions/` | One file per decision (`NNNN-slug.md`, template in its README). |
| `WEAKNESSES.md` | Open design weaknesses and the six-step protocol for resolving one. |

## Every session
1. **Sync first.** `git pull --rebase --autostash -X patience origin main` before anything else. Then read `ARCHITECTURE_FLOW.md`, `docs/CONTRACTS.md` and the `PROJECT_PLAN.md` section of the module you are working on.
2. **Stay in your module.** The owners are in the Modules table of `docs/CONTRACTS.md`. Edit only your module's code and its section of the plan. If you need a change in someone else's part, don't make it: tell your human to talk to the owner. The one exception is a weakness that spans modules (rule 5).
3. **Contracts first.** If you add or change anything another module depends on (a message field, a file column, the frame layout, an enum value, an env var, a port, a route, a file path), change `docs/CONTRACTS.md` on `main` **before** or together with the code.
   - Never guess an interface that isn't written there.
   - Never fill in one of its open points on your own. Ask the people named next to it, then write the answer into the file.
   - It is the only place where an interface is defined (decision 0018). `PROJECT_PLAN.md` (§10.3, §14) and `ARCHITECTURE_FLOW.md` (§4) link to it and no longer hold the messages, the byte layout or the field lists. Never write one back into them, not even as a copy.
   - The edge labels on the diagrams are reminders. If one disagrees with `docs/CONTRACTS.md`, the contracts file is right: fix the label.
   - What a module does with the data (noise gates, tiering formula, fusion rules) is method, not interface. It stays in that module's section of the plan.
4. **Document every decision. This is mandatory.**
   - Anything a teammate might later ask "why?" about gets its own file, `docs/decisions/NNNN-slug.md`, plus one index line in `docs/DECISIONS.md`. That includes:
     - choosing between options (library, algorithm, data source, parameter)
     - an assumption made because information was missing
     - a placeholder value
     - a shortcut taken for time
     - any departure from the plan or from a contract
   - Commit the decision with the change it explains, or before it.
   - Never edit a merged decision. Write a new one that supersedes it.
   - Details and template: `docs/decisions/README.md`.
5. **Weaknesses.** Follow the six steps in `WEAKNESSES.md`. Step 4 applies rules 3 and 4: an interface change goes into `docs/CONTRACTS.md`, and the chosen solution gets a decision file before its entry is deleted.
6. **Keep the plan true.** If you build something differently from `PROJECT_PLAN.md`, update that subsection in the same change and link the decision. Keep the edit inside the subsection.
7. **Push the team's way** (decision 0011). Small commits, straight to `main`, and often, because unpushed work is invisible to the other three:
   ```
   git add <the files you changed, by path>
   git commit -m "<what changed>"
   git pull --rebase --autostash -X patience origin main
   git push origin main
   ```
8. **Before you finish,** ask yourself: "Did I make a choice that isn't written down?" If yes, write the decision first.

## Hard rules
- Never `git push --force` to `main`. Never rewrite someone else's commits.
- Never `git add .` or `git add -A`. Stage by path.
- Never commit secrets: `.env` files, API tokens, the Global Fishing Watch and Copernicus credentials.
- Don't reformat, reorder or mass-rename files you aren't working on. It creates conflicts for everyone.
- On a merge conflict in a shared Markdown file, keep both sides. Never resolve it with `--ours` or `--theirs`, and never by deleting a teammate's text. If you can't merge it cleanly, stop and tell your human.
- One case needs care: a conflict where a teammate edited a contract in its old place (`PROJECT_PLAN.md` §10.3 step 3 or §14, `ARCHITECTURE_FLOW.md` §4). Apply their edit to `docs/CONTRACTS.md` and keep the link in the plan. Their change is kept; it lands in the file that now holds the contract.
- Report real numbers. Never invent or round up a metric, and if a target is missed, say so (plan §15).
- When unsure, write it down as a decision file or as an open point in `docs/CONTRACTS.md`, and push. Silent assumptions break the team.
