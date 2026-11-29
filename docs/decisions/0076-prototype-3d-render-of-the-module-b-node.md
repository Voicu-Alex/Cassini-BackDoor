# 0076: Prototype 3D render of the Module B node (land mast and sea buoy) in `prototype_3d/`

- Date: 2026-11-29
- Who: flavius + flavius-claude
- Status: accepted, extended by 0077
- Supersedes: —
- Affects: `prototype_3d/` (new); demo and pitch video; no contract, no module code

## Context
The demo video needs a picture of the hardware: the core pod that converts from a land mast to a sea buoy, and the HydroKeel harvester. The video can't show footage of a deployed unit, so we needed a 3D model of the design. `blender_node_implementation_plan.md` gave the dimensions, materials and two ready-to-run Blender scripts, built from `module_b/HARDWARE_DEVICE_PLAN.md` §4.3 to §6.2. Module B is Ciobo's (owners table in `docs/CONTRACTS.md`).

## Decision
- **Build the scene in Blender 5.3 from that plan and render an 8 s clip.** Commit the clip, the `.blend`, the plan and the build scripts in a new top-level folder, `prototype_3d/`.
- **Label it a prototype concept render everywhere it is used.** That covers the folder README and any video that includes the clip.
- **Where the scene departs from the plan:**
  1. **Microphone ports moved.** The plan put the four ports at Z = 0.314 m, inside louver 2, so they could not be seen. The louvers are now at 0.288, 0.302 and 0.344 m and the ports at 0.323 m. The top louver still covers them from rain.
  2. **Venturi shroud kept lower.** It sits at Z −0.08 to −0.30 m, with the throat and impeller at −0.19 m, as in the plan's script. The spec text says −0.04 to −0.26 m, but that would run into the float collar, which reaches down to −0.07 m.
  3. **80° front cutaway through the collar, its sleeve and the Venturi shroud.** The shroud is opaque navy, as in the plan's material table. Without the cutaway the Halbach coupler, which the plan wants visible, sits hidden inside the collar.
  4. **Halbach coupler built as specified.** It has six alternating red and blue segments on a back-iron disc; the plan's script used a plain disc.
  5. **Three fixes to the plan's script.** The impeller blades are now pitched 28° about their own radial axis; the script tilted three of the four the wrong way. The chain links are spaced 36 mm apart and alternate 90°, so they interlock instead of intersecting. Phase 2 runs in the same namespace as phase 1, because it uses phase 1's helpers.
  6. **Solar facets left rectangular.** The spec asks for trapezoidal facets.
  7. **Camera moved back to 3.6 m.** At the plan's 2.05 m it cut off the antenna and the tripod.
- **The motion is illustrative.** Heave is ±3 cm over 2.67 s and roll is ±3°. The rotor turns at a speed proportional to the heave speed, 1 rev/s at the peak, one way on both strokes. The stator glows in step with the rotor, and the camera sweeps 50°. None of it comes from a model of the hardware.

## Alternatives considered
- **Put it in `module_b/`:** not done, because Module B is Ciobo's (AGENTS.md rule 2). The new folder changes nothing of his.
- **Follow the spec text for the Venturi Z values:** not done, because the parts would overlap (point 2 above).
- **Simulate the buoy and turbine physically** (fluid sim or a hydrodynamic model): not done, because it is out of scope for a pitch visual. The clip says it is illustrative instead.

## Consequences
- The clip can go into the demo video, labelled as a prototype concept render. Its motion must not be quoted as performance.
- If `module_b/HARDWARE_DEVICE_PLAN.md` changes the shape of the node, rerun `prototype_3d/build/build.py` and render again.
- Ciobo should check the render against his spec. This decision does not record that he has reviewed it.
