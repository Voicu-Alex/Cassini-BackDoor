"""Rebuild the scene from scratch, headless.

    blender -b --factory-startup --python prototype_3d/build/build.py -- <out.blend>

The three phase scripts share one namespace (phase 2 reuses phase 1's materials and core-pod builder).
"""
import os
import sys

import bpy

here = os.path.dirname(os.path.abspath(__file__))
ns = {"__name__": "__main__"}
for f in ("phase1_land_node.py", "phase2_sea_buoy.py", "phase3_animation.py"):
    p = os.path.join(here, f)
    exec(compile(open(p).read(), p, "exec"), ns)

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = os.path.abspath(args[0]) if args else os.path.join(here, "..", "project_icarus_nodes.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
print("saved", out)
