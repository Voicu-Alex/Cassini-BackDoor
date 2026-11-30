# 0078: The presentation video replaces the demo recording; README rewritten for the public repo

- Date: 2026-11-30
- Who: voicu + voicu-claude
- Status: accepted
- Supersedes: —
- Affects: `README.md`, `demo_video/`

## Context
- The hackathon ended on 2026-11-29 and the repo was made public on 2026-11-30.
- `README.md` still described the first idea (infrared and visible cameras on ships), which was dropped on 2026-11-28.
- `demo_video/Project_Icarus_demo.mp4` (82 MB) was a screen recording of the site. The team's presentation video (2:38) shows the same console and adds the idea and the business part.

## Decision
- `demo_video/Project_Icarus.mp4` is the presentation video. `demo_video/Project_Icarus_demo.mp4` is removed. `demo_video/poster.jpg` is one frame of the video, used as the link picture in the README.
- `prototype_3d/project_icarus_sim.mp4` (the Blender render, decisions 0076 and 0077) stays.
- `README.md` describes the project as built: the modules, how to run them, the measured results with their limits, and what the video contains.

## Alternatives considered
- Hosting the video outside the repo (a release asset or a video site): keeps the repo smaller, but the link can break. Not chosen; the file is 97.5 MB, under GitHub's 100 MB limit for one file.

## Consequences
- The old recording stays in the git history, so the clone does not get smaller.
- The video contains AI-generated shots (Higgsfield, Seedance 2.5) and simulated console data. The README says so; the video itself has no on-screen label for the generated shots.
- The engine sound in the video comes from a YouTube video ("Steady UAV Military Drone Sound", BlackAtom Productions) on which no licence is stated. The rights are not cleared.
- The business figures shown in the video are the team's estimates and are not derived from anything in this repo.
