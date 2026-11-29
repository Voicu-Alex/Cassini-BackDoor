# 0077: Prototype render, second version: a land block and a sea block, realistic ground and water, 12 s

- Date: 2026-11-29
- Who: flavius + flavius-claude
- Status: accepted
- Supersedes: — (extends 0076)
- Affects: `prototype_3d/` (scene, scripts, clip, still); no contract, no module code

## Context
Feedback on the first clip (decision 0076):
- The water around the buoy did not read as water. It was a thin ring at the waterline, seen almost edge-on.
- Nothing separated the land case from the sea case.
- The clip should run about 12 s.
- After a first fix, the ask was for more realistic water and ground.

## Decision
- **Two blocks with an 8 cm gap between them.** The studio floor drops to Z −0.95 m.
  - **The land block** (X −0.70 to −0.02 m) is a cut-out of soil with strata and a turf top. Hair grass, 3.5 cm long, grows on the turf.
  - **The sea block** (X 0.06 to 0.64 m) is a column of water over a wet sand bed. The water mesh is one piece: the wave surface, with a hole for the float collar, plus side walls that drop into the sand. One Ocean modifier moves it all, so the walls follow the waves. The waves are about ±1.5 cm and run in real time. The water darkens and clouds up with depth (alpha 0.25 at the surface, 0.8 at the bed), so the turbine still shows through.
  - The thin waterline ring from 0076 is gone.
- **Camera.** It is raised so it looks down 12° at the scene, so the water surface shows. The lens is 48 mm, and it still sweeps 50° around both nodes.
- **Length 12 s** (360 frames at 30 fps). The heave period becomes 3 s, so the clip holds 4 full cycles. The rotor makes about 7.6 turns.
- **The water uses dithered transparency, not blended.** With blended transparency, EEVEE sorted the faces inside the one water mesh wrongly and dropped the front wall.

## Alternatives considered
- **A fluid simulation:** not done. It is slow to bake, and the clip does not need real flow.
- **A separate wave surface over a plain box:** not done. The box's top edge stays flat while the surface moves, so the two would not meet.
- **Blended transparency for the water:** dropped, for the reason above.

## Consequences
- The sea block is a cut-out for illustration. Its 0.58 m width and its waves are not the scale of a real sea state.
- The motion stays illustrative, as in 0076.
- Each frame now takes about 3.5 s to render on an Apple-silicon Mac, up from about 1.8 s, because of the grass and the dithered water.
