import bpy
import math

# Runs after phase1_land_node.py and phase2_sea_buoy.py.
# Illustrative motion for the clip, not a hydrodynamic or electrical simulation (decision 0076).

scene = bpy.context.scene
vl = bpy.context.view_layer
FPS, N = 30, 360          # 12 s
T = 90                    # heave period in frames (3 s) -> 4 full cycles, loops cleanly
A = 0.03                  # heave amplitude, m
ROLL = math.radians(3.0)
X1 = 0.35
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, N

bpy.data.objects["Env_01_Studio_Floor"].scale = (10.0, 10.0, 1.0)  # 35 m floor: its corners stay out of the orbiting camera

col_low = bpy.data.collections["02B_Lower_Sea_Buoy_HydroKeel"]
col_core = bpy.data.collections["01B_Buoy_Universal_Core_Pod"]
col_env = bpy.data.collections["03_Studio_Environment"]


def new_empty(name, loc, col):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.1
    e.location = loc
    col.objects.link(e)
    return e


def parent_keep(child, par):
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()


heave = new_empty("Buoy_Rig_Heave", (X1, 0.0, 0.0), col_low)
rotor = new_empty("Buoy_Rig_Rotor", (0.0, 0.0, 0.0), col_low)
rotor.parent = heave
vl.update()

buoy_objs = [o for o in list(col_core.objects) + list(col_low.objects)
             if o not in (heave, rotor)]
for o in buoy_objs:
    parent_keep(o, rotor if o.name.startswith(("Buoy_04", "Buoy_05", "Buoy_06")) else heave)

# Energised stator: own copy of the copper material so the land node stays unlit
st = bpy.data.objects["BuoyCore_04_Internal_Halbach_Stator"]
m = st.data.materials[0].copy()
m.name = "Mat_Copper_Stator_Buoy_Energised"
st.data.materials[0] = m
bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Emission Color"].default_value = (1.0, 0.45, 0.12, 1.0)
emit = bsdf.inputs["Emission Strength"]

# Camera: slow eased 50 deg arc around the pair (Bezier keys = ease in/out)
cam = scene.camera
pivot = new_empty("Env_Camera_Orbit_Pivot", (0.0, 0.0, -0.20), col_env)
vl.update()
parent_keep(cam, pivot)
pivot.rotation_euler.z = math.radians(-25.0)
pivot.keyframe_insert("rotation_euler", index=2, frame=1)
pivot.rotation_euler.z = math.radians(25.0)
pivot.keyframe_insert("rotation_euler", index=2, frame=N)

# Per-frame baked motion with linear interpolation
prefs = bpy.context.preferences.edit
old_interp = prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type = 'LINEAR'
try:
    angle = 0.0
    w_peak = 2 * math.pi / FPS   # 1 rev/s at peak heave speed
    for f in range(1, N + 1):
        ph = 2 * math.pi * (f - 1) / T
        heave.location.z = A * math.sin(ph)
        heave.rotation_euler.y = ROLL * math.cos(ph)
        heave.keyframe_insert("location", index=2, frame=f)
        heave.keyframe_insert("rotation_euler", index=1, frame=f)
        s = abs(math.cos(ph))    # |heave velocity|, normalised; symmetric blades spin one way on both strokes
        rotor.rotation_euler.z = angle
        rotor.keyframe_insert("rotation_euler", index=2, frame=f)
        angle += w_peak * s
        emit.default_value = 4.0 * s
        emit.keyframe_insert("default_value", frame=f)
    ocean = bpy.data.objects["Env_04_Sea_Water"].modifiers["Ocean"]  # waves run in real time
    ocean.time = 0.0
    ocean.keyframe_insert("time", frame=1)
    ocean.time = (N - 1) / FPS
    ocean.keyframe_insert("time", frame=N)
finally:
    prefs.keyframe_new_interpolation_type = old_interp

# Render settings: 1080p H.264 MP4, EEVEE 64 samples
r = scene.render
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
scene.eevee.taa_render_samples = 64
img = r.image_settings
if hasattr(img, "media_type"):
    img.media_type = 'VIDEO'
img.file_format = 'FFMPEG'
r.ffmpeg.format = 'MPEG4'
r.ffmpeg.codec = 'H264'
r.ffmpeg.constant_rate_factor = 'HIGH'
r.ffmpeg.ffmpeg_preset = 'GOOD'
r.ffmpeg.audio_codec = 'NONE'
r.filepath = "//project_icarus_sim_"
scene.frame_set(1)
print("PHASE_3_ANIMATION_DONE")
