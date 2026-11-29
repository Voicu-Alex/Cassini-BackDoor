# Prototype 3D render: the Module B node as a land mast and as a sea buoy

**This is a prototype concept render.** It shows the planned Module B node as a 3D model. It is not footage of a physical unit, and the motion in the clip is illustrative, not the output of a hydrodynamic or electrical simulation (decisions [0076](../docs/decisions/0076-prototype-3d-render-of-the-module-b-node.md) and [0077](../docs/decisions/0077-prototype-render-land-and-sea-blocks-12-s.md)).

![Frame 120 of the clip](still_frame_120.jpg)

## Files
| File | What it is |
|---|---|
| `project_icarus_sim.mp4` | The clip: 12 s, 1920×1080, 30 fps, H.264, no audio, 360 frames |
| `project_icarus_nodes.blend` | The Blender 5.3 scene with its animation; the clip was rendered from it |
| `still_frame_120.jpg` | Frame 120 of the clip |
| `blender_node_implementation_plan.md` | The modelling spec the scene was built from: dimensions, materials, layout |
| `build/` | Scripts that rebuild the scene from scratch (`build.py` runs the three phases in order) |

## What the clip shows
- **Left, the land node** (X = −0.35 m): the universal core pod on the bayonet mast, with a 45° solar panel and a folding tripod. It stands on a block of soil with a grass top.
- **Right, the sea buoy** (X = +0.35 m): the same core pod on an amber float collar with three solar facets, the HydroKeel Venturi shroud with a 4-blade impeller, a Halbach magnet coupler under the pod, three stainless struts, the ballast keel and a mooring chain. It floats in a block of sea water over a sand bed. An 80° front cutaway through the collar and the shroud shows the magnet coupler and the impeller.
- **An 8 cm gap separates the land block from the sea block.**
- **The motion:**
  - Waves of about ±1.5 cm run across the water surface.
  - The buoy heaves ±3 cm with a 3 s period and rolls ±3°.
  - The impeller and the magnet ring turn the same way on the up and the down stroke, at a speed proportional to the heave speed: 1 rev/s at the peak, about 7.6 turns in the clip.
  - The copper stator inside the buoy's pod glows in step with the impeller speed.
  - The camera sweeps 50° around both nodes.
- **These motion values were picked so the clip reads well.** They are not measured or simulated performance, and they are not the energy figures in `module_b/HARDWARE_DEVICE_PLAN.md` §4.3.

The dimensions follow `blender_node_implementation_plan.md`, which cites `module_b/HARDWARE_DEVICE_PLAN.md` §4.3 to §6.2. Where the scene departs from that spec, decision 0076 lists it.

## Rebuild and render
```bash
# from the repo root; on macOS, blender is /Applications/Blender.app/Contents/MacOS/Blender
blender -b --factory-startup --python prototype_3d/build/build.py -- /tmp/project_icarus_nodes.blend
blender -b prototype_3d/project_icarus_nodes.blend -a   # writes project_icarus_sim_0001-0360.mp4 next to the .blend
```
The render took 20.8 minutes on an Apple-silicon Mac (EEVEE, 64 samples, about 3.5 s a frame).
