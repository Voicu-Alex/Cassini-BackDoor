import bpy
import bmesh
import math
from mathutils import Vector

# Runs in the same namespace as phase1_land_node.py: needs make_mat, assign_mat, smooth_bevel,
# link_to_col, build_universal_core_pod and the mat_* materials.

scene = bpy.context.scene
col_buoy_core = bpy.data.collections.new("01B_Buoy_Universal_Core_Pod")
col_buoy_low = bpy.data.collections.new("02B_Lower_Sea_Buoy_HydroKeel")
scene.collection.children.link(col_buoy_core)
scene.collection.children.link(col_buoy_low)

X1, Y1 = 0.35, 0.0

# 1. Identical Universal Core Pod
build_universal_core_pod(X1, Y1, "BuoyCore", col_buoy_core)

mat_mag_n = make_mat("Mat_N52_Magnet_North_Red", (0.75, 0.06, 0.05), metallic=0.6, roughness=0.3)
mat_mag_s = make_mat("Mat_N52_Magnet_South_Blue", (0.05, 0.18, 0.75), metallic=0.6, roughness=0.3)

# Front 80 deg cutaway: camera looks from -Y, so revolved lower parts skip -130..-50 deg
CUT_START, CUT_SWEEP = -50.0, 280.0


def lathe(name, profile, mat, angle_deg=360.0, start_deg=0.0, segments=64, sharp_deg=35.0):
    """Revolve a closed (r, z) profile around the buoy axis; a partial sweep gets capped ends."""
    bm = bmesh.new()
    a0 = math.radians(start_deg)
    vs = [bm.verts.new((r * math.cos(a0), r * math.sin(a0), z)) for r, z in profile]
    es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=math.radians(angle_deg), steps=max(2, round(segments * angle_deg / 360.0)))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    obj = bpy.data.objects.new(name, me)
    obj.location = (X1, Y1, 0.0)
    col_buoy_low.objects.link(obj)
    assign_mat(obj, mat)
    return obj


def ring_profile(rc, zc, rad, n=16):
    return [(rc + rad * math.cos(2 * math.pi * k / n), zc + rad * math.sin(2 * math.pi * k / n)) for k in range(n)]


# 2. Annular Signal-Amber HDPE float collar (Z -0.07..+0.05, D290 mm) with 15 deg sloped deck
DECK_R0, DECK_Z0, DECK_R1, DECK_Z1 = 0.137, 0.026, 0.075, 0.043
lathe("Buoy_01_HDPE_Float_Collar",
      [(0.063, -0.070), (0.133, -0.070), (0.145, -0.058), (0.145, 0.014),
       (DECK_R0, DECK_Z0), (DECK_R1, DECK_Z1), (0.063, 0.050)],
      mat_amber, CUT_SWEEP, CUT_START, 96)
lathe("Buoy_01_Bayonet_Collar_Sleeve",
      [(0.0585, -0.066), (0.063, -0.066), (0.063, 0.054), (0.0585, 0.054)],
      mat_navy_asa, CUT_SWEEP, CUT_START, 64)

# 3x 10 W solar facets on the deck, tilted 15 deg outward (kept out of the front cutaway)
slope = (DECK_Z1 - DECK_Z0) / (DECK_R0 - DECK_R1)
tilt = math.atan(slope)
r_f = 0.106
z_deck = DECK_Z0 + (DECK_R0 - r_f) * slope
for i in range(3):
    ang = math.radians(90.0 + i * 120.0)
    rc, zc = r_f + 0.003 * math.sin(tilt), z_deck + 0.003 * math.cos(tilt)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X1 + rc * math.cos(ang), Y1 + rc * math.sin(ang), zc),
                                    rotation=(0.0, tilt, ang))
    sf = bpy.context.active_object
    sf.name = f"Buoy_02_Solar_10W_Facet_{i+1}"
    sf.scale = (0.052, 0.095, 0.006)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(sf, mat_solar)
    smooth_bevel(sf, 0.001)
    link_to_col(sf, col_buoy_low)

# 3. Halbach N52 coupler right under the pod's sealed bottom: back-iron + 6 alternating segments
lathe("Buoy_05_Halbach_Back_Iron", [(0.011, -0.0155), (0.043, -0.0155), (0.043, -0.0125), (0.011, -0.0125)],
      mat_slate, 360.0, 0.0, 48)
for i in range(6):
    lathe(f"Buoy_05_Halbach_N52_Segment_{i+1}",
          [(0.013, -0.0125), (0.042, -0.0125), (0.042, -0.0045), (0.013, -0.0045)],
          mat_mag_n if i % 2 == 0 else mat_mag_s, 56.0, i * 60.0 + 2.0, 48)

# 4. Rotor shaft (Z -0.0155..-0.258)
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.010, depth=0.2425, location=(X1, Y1, -0.13675))
shaft = bpy.context.active_object
shaft.name = "Buoy_04_HydroKeel_Rotor_Shaft"
assign_mat(shaft, mat_ss316)
smooth_bevel(shaft, 0.001)
link_to_col(shaft, col_buoy_low)

# 5. Option A coaxial hourglass Venturi shroud: mouths R72 at Z -0.08 / -0.30, throat R48 at Z -0.19
ZT, ZTOP, ZBOT, RT, RM, WALL = -0.19, -0.08, -0.30, 0.048, 0.072, 0.004
inner = []
for k in range(25):
    z = ZTOP + (ZBOT - ZTOP) * k / 24
    inner.append((RT + (RM - RT) * (abs(z - ZT) / (ZT - ZBOT)) ** 1.5, z))
outer = [(r + WALL, z) for r, z in reversed(inner)]
lathe("Buoy_03_HydroKeel_Venturi_Shroud", inner + outer, mat_navy_asa, CUT_SWEEP, CUT_START, 96, sharp_deg=45)
for idx, (rc, zc) in enumerate([(RM + WALL / 2, ZTOP), (RT + WALL + 0.003, ZT), (RM + WALL / 2, ZBOT)]):
    lathe(f"Buoy_03C_Venturi_Guard_Ring_{idx+1}", ring_profile(rc, zc, 0.0035), mat_ss316,
          CUT_SWEEP, CUT_START, 96, sharp_deg=80)

# 4-blade impeller at the throat, each blade pitched 28 deg about its own radial axis
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.014, depth=0.024, location=(X1, Y1, ZT))
hub = bpy.context.active_object
hub.name = "Buoy_06_HydroKeel_Impeller_Hub"
assign_mat(hub, mat_ss316)
smooth_bevel(hub, 0.001)
link_to_col(hub, col_buoy_low)
for i in range(4):
    ang = math.radians(i * 90.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X1 + 0.028 * math.cos(ang), Y1 + 0.028 * math.sin(ang), ZT),
                                    rotation=(math.radians(28.0), 0.0, ang))
    blade = bpy.context.active_object
    blade.name = f"Buoy_06_HydroKeel_Impeller_Blade_{i+1}"
    blade.scale = (0.034, 0.016, 0.0035)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(blade, mat_copper)
    smooth_bevel(blade, 0.0008)
    link_to_col(blade, col_buoy_low)

# 6. 3x D14 316L spar struts (Z -0.065..-0.65), placed clear of the front cutaway
for i in range(3):
    ang = math.radians(90.0 + i * 120.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.007, depth=0.585,
                                        location=(X1 + 0.082 * math.cos(ang), Y1 + 0.082 * math.sin(ang), -0.3575))
    strut = bpy.context.active_object
    strut.name = f"Buoy_07_SS316L_Spar_Strut_{i+1}"
    assign_mat(strut, mat_ss316)
    smooth_bevel(strut, 0.0005)
    link_to_col(strut, col_buoy_low)

bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.088, depth=0.055, location=(X1, Y1, -0.65))
ballast = bpy.context.active_object
ballast.name = "Buoy_08_SS316L_Ballast_Keel_4_5kg"
assign_mat(ballast, mat_ss316)
smooth_bevel(ballast, 0.004)
link_to_col(ballast, col_buoy_low)

# Mooring eye + 2 chain links: 36 mm pitch so the 6 mm wire of adjacent links interlocks without intersecting
for idx, (zc, rz) in enumerate([(-0.705, 0.0), (-0.741, math.pi / 2), (-0.777, 0.0)]):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.024, minor_radius=0.006, major_segments=28, minor_segments=12,
                                     location=(X1, Y1, zc), rotation=(math.pi / 2, 0.0, rz))
    lk = bpy.context.active_object
    lk.name = "Buoy_09_Mooring_Swivel_Eye" if idx == 0 else f"Buoy_09_Mooring_Chain_Link_{idx}"
    assign_mat(lk, mat_ss316)
    bpy.ops.object.shade_smooth()
    link_to_col(lk, col_buoy_low)

# 7. Sea block (X 0.06..0.64): a cut-out section of sea over a sand bed, 8 cm apart from the land block.
# One mesh: the wave surface (hole for the collar) plus side walls dropped into the sand, all moved by one Ocean modifier
# so the walls follow the waves; the walls darken and cloud up with depth.
WL, SAND_TOP, W = -0.01, -0.905, 0.58
# wet sand, dark enough that the water in front of it still reads as water
mat_sand = ground_mat("Mat_Seabed_Sand", [(0.3, (0.15, 0.13, 0.09)), (0.75, (0.30, 0.26, 0.18))], 45.0, 0.5, roughness=0.95)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X1, Y1, (SAND_TOP - 0.95) / 2))
sand = bpy.context.active_object
sand.name = "Env_06_Seabed_Sand"
sand.scale = (W + 0.006, W + 0.006, SAND_TOP + 0.95)  # 3 mm proud of the water walls, whose feet end inside it
bpy.ops.object.transform_apply(scale=True)
assign_mat(sand, mat_sand)
link_to_col(sand, col_env)

mat_water_top = make_mat("Mat_Sea_Water_Surface", (0.03, 0.22, 0.30), metallic=0.0, roughness=0.03, transmission=0.85, alpha=0.75)
mat_water_top.surface_render_method = 'DITHERED'  # BLENDED mis-sorts faces inside one object and drops the front wall
mat_water = bpy.data.materials.new("Mat_Sea_Water_Body")
mat_water.use_nodes = True
mat_water.diffuse_color = (0.02, 0.20, 0.30, 0.5)  # Solid viewport ignores nodes
wnt = mat_water.node_tree
wbsdf = next(n for n in wnt.nodes if n.type == "BSDF_PRINCIPLED")
wbsdf.inputs["Roughness"].default_value = 0.05
geo = wnt.nodes.new("ShaderNodeNewGeometry")
sep = wnt.nodes.new("ShaderNodeSeparateXYZ")
wnt.links.new(geo.outputs["Position"], sep.inputs[0])
depth = wnt.nodes.new("ShaderNodeMapRange")          # 0 at the seabed .. 1 at the waterline
depth.inputs["From Min"].default_value, depth.inputs["From Max"].default_value = SAND_TOP, WL
wnt.links.new(sep.outputs["Z"], depth.inputs["Value"])
wramp = wnt.nodes.new("ShaderNodeValToRGB")
wels = wramp.color_ramp.elements
wels[0].color, wels[1].color = (0.01, 0.12, 0.18, 1.0), (0.04, 0.33, 0.42, 1.0)  # saturated: a near-black deep only greys the sand
wels.new(0.6).color = (0.02, 0.20, 0.30, 1.0)
wnt.links.new(depth.outputs["Result"], wramp.inputs["Fac"])
wnt.links.new(wramp.outputs["Color"], wbsdf.inputs["Base Color"])
murk = wnt.nodes.new("ShaderNodeMapRange")           # alpha 0.8 at the seabed .. 0.25 at the waterline (turbine stays visible)
murk.inputs["From Min"].default_value, murk.inputs["From Max"].default_value = SAND_TOP, WL
murk.inputs["To Min"].default_value, murk.inputs["To Max"].default_value = 0.8, 0.25
wnt.links.new(sep.outputs["Z"], murk.inputs["Value"])
wnt.links.new(murk.outputs["Result"], wbsdf.inputs["Alpha"])
mat_water.surface_render_method = 'DITHERED'

bpy.ops.mesh.primitive_grid_add(x_subdivisions=96, y_subdivisions=96, size=W, location=(X1, Y1, WL))
water = bpy.context.active_object
water.name = "Env_04_Sea_Water"
bm = bmesh.new()
bm.from_mesh(water.data)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().xy.length < 0.15], context='FACES')
edge_r = W / 2 - 1e-4
outer = [e for e in bm.edges if e.is_boundary and all(max(abs(v.co.x), abs(v.co.y)) > edge_r for v in e.verts)]
ext = bmesh.ops.extrude_edge_only(bm, edges=outer)
bmesh.ops.translate(bm, verts=[g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)], vec=(0, 0, -0.925))
for g in ext["geom"]:
    if isinstance(g, bmesh.types.BMFace):
        g.material_index = 1
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(water.data)
bm.free()
water.data.materials.append(mat_water_top)
water.data.materials.append(mat_water)
for p in water.data.polygons:
    p.use_smooth = p.material_index == 0  # smooth waves, flat walls (no streaks down the walls)
ocean = water.modifiers.new(name="Ocean", type='OCEAN')
ocean.geometry_mode = 'DISPLACE'
ocean.resolution = 10
ocean.spatial_size = 2
ocean.wind_velocity = 3.0
ocean.wave_scale = 0.03  # about +/-1.5 cm on this 0.58 m patch
ocean.choppiness = 0.0  # sideways chop would make the walls wobble and slip off the sand
link_to_col(water, col_env)

# Re-aim lights and camera at the pair (land X=-0.35, buoy X=+0.35)
for ln in ("Env_Key_Light", "Env_Fill_Light", "Env_Rim_Light"):
    lo = bpy.data.objects[ln]
    lo.rotation_euler = (Vector((0.0, 0.0, -0.20)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
cam = scene.camera
cam.data.lens = 48.0
cam.location = (0.0, -4.0, 0.62)  # 12 deg above the target, so the water surface reads as a surface
cam.rotation_euler = (Vector((0.0, 0.0, -0.20)) - cam.location).to_track_quat('-Z', 'Y').to_euler()

print("PHASE_2_SEA_BUOY_DONE")
