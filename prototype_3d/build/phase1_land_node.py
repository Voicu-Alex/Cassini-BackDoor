import bpy
import math
from mathutils import Vector

# 1. Clean scene reset
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for col in list(bpy.data.collections):
    bpy.data.collections.remove(col)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

col_core = bpy.data.collections.new("01_Land_Universal_Core_Pod")
col_mast = bpy.data.collections.new("02A_Lower_Land_Mast")
col_env  = bpy.data.collections.new("03_Studio_Environment")
scene.collection.children.link(col_core)
scene.collection.children.link(col_mast)
scene.collection.children.link(col_env)

def link_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)

def make_mat(name, base_color, metallic=0.0, roughness=0.35, transmission=0.0, alpha=1.0, emission_color=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        for k in ("Transmission Weight", "Transmission"):
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = transmission
                break
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if emission_color:
            for k in ("Emission Color", "Emission"):
                if k in bsdf.inputs:
                    bsdf.inputs[k].default_value = (*emission_color, 1.0)
                    break
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.diffuse_color = (*base_color, alpha)
    if alpha < 1.0 or transmission > 0.0:
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
    return mat

mat_pc_glass = make_mat("Mat_PC_Smoked_Glass", (0.12, 0.22, 0.35), metallic=0.05, roughness=0.12, transmission=0.72, alpha=0.38)
mat_navy_asa = make_mat("Mat_ASA_Tactical_Navy", (0.043, 0.075, 0.169), metallic=0.05, roughness=0.42)
mat_slate    = make_mat("Mat_Alum_Anodized_Slate", (0.14, 0.18, 0.24), metallic=0.82, roughness=0.32)
mat_ss316    = make_mat("Mat_SS316L_Brushed", (0.72, 0.75, 0.78), metallic=0.92, roughness=0.22)
mat_amber    = make_mat("Mat_Signal_Amber", (1.0, 0.42, 0.0), metallic=0.05, roughness=0.28, emission_color=(1.0, 0.42, 0.0), emission_strength=0.35)
mat_goretex  = make_mat("Mat_ePTFE_GoreTex_White", (0.94, 0.96, 0.98), metallic=0.0, roughness=0.75)
mat_solar    = make_mat("Mat_Solar_Monocrystalline", (0.03, 0.08, 0.22), metallic=0.45, roughness=0.15)
mat_pcb      = make_mat("Mat_Unitary_PCB_Emerald", (0.05, 0.35, 0.18), metallic=0.2, roughness=0.35)
mat_kim1     = make_mat("Mat_Kineis_KIM1_Gold", (0.85, 0.65, 0.18), metallic=0.95, roughness=0.18)
mat_battery  = make_mat("Mat_LiFePO4_Pack", (0.10, 0.38, 0.72), metallic=0.15, roughness=0.4)
mat_copper   = make_mat("Mat_Copper_Stator", (0.85, 0.38, 0.20), metallic=0.95, roughness=0.20)
mat_rubber   = make_mat("Mat_Antenna_Rubber", (0.05, 0.05, 0.06), metallic=0.0, roughness=0.65)
mat_cer_gnss = make_mat("Mat_Galileo_Ceramic_Patch", (0.82, 0.76, 0.65), metallic=0.1, roughness=0.25)

def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def smooth_bevel(obj, width=0.0015, segments=3):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = width
    bev.segments = segments
    bev.limit_method = 'ANGLE'

def build_universal_core_pod(x0, y0, prefix, target_col):
    """Builds the invariant Universal Core Pod from Z = 0.00 m to +0.58 m."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.057, depth=0.024, location=(x0, y0, 0.012))
    base = bpy.context.active_object
    base.name = f"{prefix}_01_Bayonet_Base_Flange"
    assign_mat(base, mat_ss316)
    smooth_bevel(base, 0.0015)
    link_to_col(base, target_col)

    for i in range(3):
        ang = math.radians(i * 120.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x0 + 0.058 * math.cos(ang), y0 + 0.058 * math.sin(ang), 0.008), rotation=(0, 0, ang))
        lug = bpy.context.active_object
        lug.name = f"{prefix}_01_Bayonet_Lug_{i+1}"
        lug.scale = (0.008, 0.014, 0.005)
        bpy.ops.object.transform_apply(scale=True)
        assign_mat(lug, mat_ss316)
        smooth_bevel(lug, 0.001)
        link_to_col(lug, target_col)

    for idx, z_pos in enumerate([0.025, 0.275]):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.0555, minor_radius=0.0025, major_segments=48, minor_segments=16, location=(x0, y0, z_pos))
        oring = bpy.context.active_object
        oring.name = f"{prefix}_02_IP68_ORing_{idx+1}"
        assign_mat(oring, mat_amber)
        link_to_col(oring, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.055, depth=0.252, location=(x0, y0, 0.150))
    hull = bpy.context.active_object
    hull.name = f"{prefix}_03_Polycarbonate_IP68_Shell"
    sol = hull.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.003
    assign_mat(hull, mat_pc_glass)
    smooth_bevel(hull, 0.001)
    link_to_col(hull, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.044, depth=0.006, location=(x0, y0, 0.029))
    stator = bpy.context.active_object
    stator.name = f"{prefix}_04_Internal_Halbach_Stator"
    assign_mat(stator, mat_copper)
    smooth_bevel(stator, 0.001)
    link_to_col(stator, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.036, depth=0.072, location=(x0, y0, 0.078))
    batt = bpy.context.active_object
    batt.name = f"{prefix}_05_Internal_LiFePO4_38Wh"
    assign_mat(batt, mat_battery)
    smooth_bevel(batt, 0.003)
    link_to_col(batt, target_col)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x0, y0 - 0.006, 0.185))
    pcb = bpy.context.active_object
    pcb.name = f"{prefix}_06_Internal_Unitary_PCB"
    pcb.scale = (0.068, 0.003, 0.110)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(pcb, mat_pcb)
    smooth_bevel(pcb, 0.0005)
    link_to_col(pcb, target_col)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x0, y0 + 0.004, 0.190))
    kim1 = bpy.context.active_object
    kim1.name = f"{prefix}_07_Internal_Kineis_KIM1_Shield"
    kim1.scale = (0.048, 0.009, 0.064)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(kim1, mat_kim1)
    smooth_bevel(kim1, 0.001)
    link_to_col(kim1, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.052, depth=0.076, location=(x0, y0, 0.314))
    ac_core = bpy.context.active_object
    ac_core.name = f"{prefix}_08_Acoustic_Chamber_Core"
    assign_mat(ac_core, mat_navy_asa)
    smooth_bevel(ac_core, 0.0015)
    link_to_col(ac_core, target_col)

    for idx, z_louver in enumerate([0.288, 0.302, 0.344]):  # gap 0.309-0.337 leaves the mic ports visible
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.064, radius2=0.051, depth=0.014, location=(x0, y0, z_louver))
        louver = bpy.context.active_object
        louver.name = f"{prefix}_09_Acoustic_Louver_{idx+1}"
        sol_l = louver.modifiers.new(name="Solidify", type='SOLIDIFY')
        sol_l.thickness = 0.0025
        assign_mat(louver, mat_navy_asa)
        smooth_bevel(louver, 0.0008)
        link_to_col(louver, target_col)

    for i, label in enumerate(["N_0deg", "E_90deg", "S_180deg", "W_270deg"]):
        ang = math.radians(i * 90.0)
        mx, my = x0 + 0.053 * math.cos(ang), y0 + 0.053 * math.sin(ang)
        rot = (0.0, math.pi / 2.0, ang)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.009, depth=0.004, location=(mx, my, 0.323), rotation=rot)
        vent = bpy.context.active_object
        vent.name = f"{prefix}_10_Mic_ePTFE_Vent_{label}"
        assign_mat(vent, mat_goretex)
        link_to_col(vent, target_col)

        bpy.ops.mesh.primitive_torus_add(major_radius=0.0095, minor_radius=0.0015, major_segments=24, minor_segments=12, location=(mx, my, 0.323), rotation=rot)
        bez = bpy.context.active_object
        bez.name = f"{prefix}_10_Mic_AntiIce_Ring_{label}"
        assign_mat(bez, mat_amber)
        link_to_col(bez, target_col)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.055, location=(x0, y0, 0.352))
    radome = bpy.context.active_object
    radome.name = f"{prefix}_11_Top_ASA_Radome"
    radome.scale = (1.0, 1.0, 0.55)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(radome, mat_navy_asa)
    smooth_bevel(radome, 0.001)
    link_to_col(radome, target_col)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x0, y0 + 0.018, 0.376))
    gnss_patch = bpy.context.active_object
    gnss_patch.name = f"{prefix}_12_Galileo_OSNMA_Patch"
    gnss_patch.scale = (0.025, 0.025, 0.006)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(gnss_patch, mat_cer_gnss)
    smooth_bevel(gnss_patch, 0.001)
    link_to_col(gnss_patch, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.008, depth=0.018, location=(x0, y0 - 0.012, 0.384))
    sma_base = bpy.context.active_object
    sma_base.name = f"{prefix}_13_Kineis_SMA_Bulkhead"
    assign_mat(sma_base, mat_kim1)
    smooth_bevel(sma_base, 0.0008)
    link_to_col(sma_base, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.0045, depth=0.185, location=(x0, y0 - 0.012, 0.485))
    whip = bpy.context.active_object
    whip.name = f"{prefix}_14_Kineis_401MHz_Whip_Antenna"
    assign_mat(whip, mat_rubber)
    smooth_bevel(whip, 0.0005)
    link_to_col(whip, target_col)

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.0052, depth=0.014, location=(x0, y0 - 0.012, 0.575))
    whip_tip = bpy.context.active_object
    whip_tip.name = f"{prefix}_15_Kineis_Whip_Tip"
    assign_mat(whip_tip, mat_amber)
    smooth_bevel(whip_tip, 0.001)
    link_to_col(whip_tip, target_col)

# Build Land Node at X0 = -0.35 m
X0, Y0 = -0.35, 0.0
build_universal_core_pod(X0, Y0, "LandCore", col_core)

# Build Lower Land Mast (Z = 0.00 to -0.85 m)
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.061, depth=0.055, location=(X0, Y0, -0.0275))
rx_cup = bpy.context.active_object
rx_cup.name = "Land_01_Bayonet_Receiver_Cup"
assign_mat(rx_cup, mat_slate)
smooth_bevel(rx_cup, 0.0015)
link_to_col(rx_cup, col_mast)

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X0 + 0.065, Y0, -0.025))
latch = bpy.context.active_object
latch.name = "Land_02_Bayonet_Lock_Latch"
latch.scale = (0.012, 0.028, 0.018)
bpy.ops.object.transform_apply(scale=True)
assign_mat(latch, mat_amber)
smooth_bevel(latch, 0.0015)
link_to_col(latch, col_mast)

bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.023, depth=0.765, location=(X0, Y0, -0.4375))
mast_pole = bpy.context.active_object
mast_pole.name = "Land_03_Anodized_Mast_Pole"
assign_mat(mast_pole, mat_slate)
smooth_bevel(mast_pole, 0.001)
link_to_col(mast_pole, col_mast)

bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.027, depth=0.036, location=(X0, Y0, -0.22))
solar_clamp = bpy.context.active_object
solar_clamp.name = "Land_04_Solar_Mast_Clamp"
assign_mat(solar_clamp, mat_ss316)
smooth_bevel(solar_clamp, 0.001)
link_to_col(solar_clamp, col_mast)

bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.008, depth=0.12, location=(X0, Y0 - 0.065, -0.22), rotation=(math.pi/2, 0, 0))
solar_arm = bpy.context.active_object
solar_arm.name = "Land_05_Solar_Cantilever_Arm"
assign_mat(solar_arm, mat_ss316)
smooth_bevel(solar_arm, 0.0008)
link_to_col(solar_arm, col_mast)

tilt_rad = math.radians(45.0)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X0, Y0 - 0.145, -0.205), rotation=(tilt_rad, 0, 0))
solar_frame = bpy.context.active_object
solar_frame.name = "Land_06_Solar_Panel_Frame"
solar_frame.scale = (0.180, 0.220, 0.010)
bpy.ops.object.transform_apply(scale=True)
assign_mat(solar_frame, mat_ss316)
smooth_bevel(solar_frame, 0.0015)
link_to_col(solar_frame, col_mast)

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X0, Y0 - 0.148, -0.202), rotation=(tilt_rad, 0, 0))
solar_cells = bpy.context.active_object
solar_cells.name = "Land_07_Solar_6W_Cells"
solar_cells.scale = (0.168, 0.208, 0.008)
bpy.ops.object.transform_apply(scale=True)
assign_mat(solar_cells, mat_solar)
link_to_col(solar_cells, col_mast)

bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.034, depth=0.048, location=(X0, Y0, -0.50))
tripod_hub = bpy.context.active_object
tripod_hub.name = "Land_08_Tripod_Upper_Hub"
assign_mat(tripod_hub, mat_navy_asa)
smooth_bevel(tripod_hub, 0.0015)
link_to_col(tripod_hub, col_mast)

bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.030, depth=0.036, location=(X0, Y0, -0.74))
tripod_lower_hub = bpy.context.active_object
tripod_lower_hub.name = "Land_09_Tripod_Lower_Slide_Hub"
assign_mat(tripod_lower_hub, mat_navy_asa)
smooth_bevel(tripod_lower_hub, 0.0015)
link_to_col(tripod_lower_hub, col_mast)

for i in range(3):
    ang = math.radians(i * 120.0 + 30.0)
    dx, dy = math.cos(ang), math.sin(ang)
    p_top = Vector((X0 + 0.032 * dx, Y0 + 0.032 * dy, -0.50))
    p_bot = Vector((X0 + 0.280 * dx, Y0 + 0.280 * dy, -0.84))
    vec = p_bot - p_top
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.011, depth=vec.length, location=(p_top + p_bot) * 0.5)
    leg = bpy.context.active_object
    leg.name = f"Land_10_Tripod_Leg_{i+1}"
    leg.rotation_mode = 'QUATERNION'
    leg.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    leg.rotation_mode = 'XYZ'
    assign_mat(leg, mat_slate)
    smooth_bevel(leg, 0.0008)
    link_to_col(leg, col_mast)

    p_hub = Vector((X0 + 0.028 * dx, Y0 + 0.028 * dy, -0.74))
    p_mid = (p_top * 0.42 + p_bot * 0.58)
    b_vec = p_mid - p_hub
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.007, depth=b_vec.length, location=(p_hub + p_mid) * 0.5)
    brace = bpy.context.active_object
    brace.name = f"Land_11_Tripod_Brace_{i+1}"
    brace.rotation_mode = 'QUATERNION'
    brace.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(b_vec.normalized())
    brace.rotation_mode = 'XYZ'
    assign_mat(brace, mat_ss316)
    link_to_col(brace, col_mast)

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.032, depth=0.012, location=(p_bot.x, p_bot.y, -0.844))
    foot = bpy.context.active_object
    foot.name = f"Land_12_Tripod_Foot_Pad_{i+1}"
    assign_mat(foot, mat_navy_asa)
    smooth_bevel(foot, 0.0015)
    link_to_col(foot, col_mast)

# Studio Floor, 3-Point Lights & Camera
bpy.ops.mesh.primitive_plane_add(size=3.5, location=(0.0, 0.0, -0.95))
floor = bpy.context.active_object
floor.name = "Env_01_Studio_Floor"
assign_mat(floor, make_mat("Mat_Studio_Floor", (0.025, 0.04, 0.08), metallic=0.2, roughness=0.4))
link_to_col(floor, col_env)

# Land ground block (X -0.70..-0.02): a cut-out section of soil with a grass top, 8 cm apart from the sea block
def ground_mat(name, stops, noise_scale, bump_strength, strata=0.0, roughness=0.9):
    """Procedural ground in object space (metres): noise-driven colour ramp, optional strata bands, matching bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = roughness
    m.diffuse_color = (*stops[len(stops) // 2][1], 1.0)  # Solid viewport ignores nodes
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 10.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    fac = noise.outputs["Fac"]
    if strata:
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type, wave.bands_direction = 'BANDS', 'Z'
        wave.inputs["Scale"].default_value = 40.0
        wave.inputs["Distortion"].default_value = 8.0
        nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = 'MULTIPLY_ADD'
        nt.links.new(wave.outputs["Fac"], mix.inputs[0])
        mix.inputs[1].default_value = strata
        nt.links.new(noise.outputs["Fac"], mix.inputs[2])
        fac = mix.outputs[0]
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1.0)
    els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1.0)
    for pos, rgb in stops[1:-1]:
        els.new(pos).color = (*rgb, 1.0)
    nt.links.new(fac, ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    nt.links.new(fac, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

mat_soil = ground_mat("Mat_Land_Soil", [(0.3, (0.045, 0.028, 0.015)), (0.55, (0.11, 0.07, 0.035)), (0.8, (0.21, 0.15, 0.09))],
                      30.0, 0.6, strata=0.35)
mat_turf = ground_mat("Mat_Land_Turf", [(0.3, (0.03, 0.045, 0.012)), (0.7, (0.07, 0.10, 0.03))], 60.0, 0.4)
for name, z0, z1, mat in [("Env_02_Land_Soil", -0.95, -0.865, mat_soil), ("Env_03_Land_Turf", -0.865, -0.85, mat_turf)]:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(X0 - 0.01, Y0, (z0 + z1) / 2))
    blk = bpy.context.active_object
    blk.name = name
    blk.scale = (0.68, 0.68, z1 - z0)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(blk, mat)
    blk.modifiers.new(name="Bevel", type='BEVEL').width = 0.003
    link_to_col(blk, col_env)

# Grass: hair strands on a hidden emitter just above the turf, darker at the root, varied per blade
bpy.ops.mesh.primitive_plane_add(size=0.66, location=(X0 - 0.01, Y0, -0.8498))
grass = bpy.context.active_object
grass.name = "Env_03b_Land_Grass"
gm = bpy.data.materials.new("Mat_Grass")
gm.use_nodes = True
gm.diffuse_color = (0.07, 0.19, 0.03, 1.0)  # Solid viewport ignores nodes
gnt = gm.node_tree
gbsdf = next(n for n in gnt.nodes if n.type == "BSDF_PRINCIPLED")
gbsdf.inputs["Roughness"].default_value = 0.55
hair_info = gnt.nodes.new("ShaderNodeHairInfo")
gramp = gnt.nodes.new("ShaderNodeValToRGB")
gels = gramp.color_ramp.elements
gels[0].color, gels[1].color = (0.035, 0.10, 0.015, 1.0), (0.17, 0.27, 0.05, 1.0)
gels.new(0.5).color = (0.07, 0.19, 0.03, 1.0)
gnt.links.new(hair_info.outputs["Random"], gramp.inputs["Fac"])
root_dark = gnt.nodes.new("ShaderNodeMath")
root_dark.operation = 'MULTIPLY_ADD'
gnt.links.new(hair_info.outputs["Intercept"], root_dark.inputs[0])
root_dark.inputs[1].default_value, root_dark.inputs[2].default_value = 0.7, 0.3
shade = gnt.nodes.new("ShaderNodeVectorMath")
shade.operation = 'SCALE'
gnt.links.new(gramp.outputs["Color"], shade.inputs[0])
gnt.links.new(root_dark.outputs[0], shade.inputs["Scale"])
gnt.links.new(shade.outputs["Vector"], gbsdf.inputs["Base Color"])
grass.data.materials.append(gm)
grass.modifiers.new(name="Grass", type='PARTICLE_SYSTEM')
gs = grass.particle_systems[0].settings
gs.type = 'HAIR'
gs.count = 5000
gs.hair_length = 0.035
gs.use_advanced_hair = True
gs.factor_random = 0.004  # advanced hair: a velocity in metres, keep it near the 3.5 cm length
gs.child_type = 'INTERPOLATED'
gs.child_percent, gs.rendered_child_count = 3, 8
gs.length_random = 0.3
gs.child_length_threshold = 0.4
gs.roughness_1, gs.roughness_endpoint, gs.clump_factor = 0.003, 0.01, 0.2
gs.radius_scale, gs.root_radius, gs.tip_radius = 0.0012, 1.0, 0.0
gs.material = 1
grass.show_instancer_for_render = grass.show_instancer_for_viewport = False
link_to_col(grass, col_env)

for l_name, loc, energy, col_rgb in [
    ("Env_Key_Light", (1.2, -1.8, 1.4), 180.0, (1.0, 0.98, 0.95)),
    ("Env_Fill_Light", (-1.8, -1.2, 0.6), 90.0, (0.75, 0.88, 1.0)),
    ("Env_Rim_Light", (-0.4, 1.6, 1.1), 140.0, (1.0, 0.65, 0.35)),
]:
    ldata = bpy.data.lights.new(name=l_name, type='AREA')
    ldata.energy, ldata.size, ldata.color = energy, 1.2, col_rgb
    lobj = bpy.data.objects.new(name=l_name, object_data=ldata)
    lobj.location = loc
    lobj.rotation_euler = (Vector((X0, Y0, -0.15)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    col_env.objects.link(lobj)

cam_data = bpy.data.cameras.new(name="Env_Camera")
cam_data.lens = 45.0
cam_obj = bpy.data.objects.new(name="Env_Camera", object_data=cam_data)
cam_obj.location = (X0, -3.6, 0.10)  # 45mm on 16:9 needs ~3.6 m to fit the 1.43 m node
cam_obj.rotation_euler = (Vector((X0, Y0, -0.135)) - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
col_env.objects.link(cam_obj)
scene.camera = cam_obj

if not scene.world:
    scene.world = bpy.data.worlds.new("World")
scene.world.use_nodes = True
bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
if bg:
    bg.inputs[0].default_value = (0.018, 0.032, 0.075, 1.0)
    bg.inputs[1].default_value = 1.0

print("PHASE_1_LAND_NODE_DONE")
