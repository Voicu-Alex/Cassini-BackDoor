# Project Icarus — Blender MCP 3D Implementation Plan (Convertible Land Node & `HydroKeel` Sea Buoy)

> [!IMPORTANT]
> **Instructions for Claude (Connected to Blender MCP):**
> 1. **Two-Phase Execution Gate (MANDATORY):**
>    - **Phase 1:** Execute **only** the **Studio Environment** and the **Land Node (`X = -0.35 m`)** first (`Collections 01_Land_Universal_Core_Pod` + `02A_Lower_Land_Mast`). Then call `look` (`mode="angles"`, `shading="rendered"`) and **STOP to wait for the user's visual feedback**.
>    - **Phase 2:** Only after the user approves the Land Node (and the invariant Universal Core Pod), execute the **Sea Buoy (`X = +0.35 m`)** side-by-side (`Collections 01B_Buoy_Universal_Core_Pod` + `02B_Lower_Sea_Buoy_HydroKeel` with **Option A Coaxial Vertical-Axis `HydroKeel` Venturi Turbine**).
> 2. **Blender 5.3.0 API Compatibility Rules:**
>    - Always look up shader nodes by `n.type == "BSDF_PRINCIPLED"` (never by name alone).
>    - In Blender 4.0+/5.3, transmission is `"Transmission Weight"` on Principled BSDF, and emission is `"Emission Color"` + `"Emission Strength"`.
>    - Keep all object coordinates in real-world **meters (`1 BU = 1.0 m`)** around the common bayonet datum plane **`Z = 0.00 m`**.

---

## 1. Architectural Concept & Side-by-Side Scene Layout

**Project Icarus** uses a **Modular Universal Core Capsule ("One Core Pod, Two Mounts")** ([HARDWARE_DEVICE_PLAN.md §4.3–§6.2](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/module_b/HARDWARE_DEVICE_PLAN.md)):
- **Datum Plane (`Z = 0.00 m`):** The **Quarter-Turn ISO Bayonet Twist-Lock Flange**.
- **Above `Z = 0.00 m` (`Z = 0.00 m` to `+0.58 m`):** The **Universal Core Pod** is **100% identical** between the Land Node and the Sea Buoy.
- **Below `Z = 0.00 m` (`Z = +0.05 m` down to `-0.85 m`):** Swapping the lower assembly converts the node in `< 2 minutes` from a **Land / Offshore-Platform Mast (`X = -0.35 m`)** into an **Offshore Spar Buoy with a Coaxial Vertical-Axis Wave-Harnessing Venturi Turbine (`HydroKeel`, `X = +0.35 m`)**.

```mermaid
flowchart TB
    classDef core fill:#1C2541,stroke:#4da6ff,stroke-width:2px,color:#F8FAFC
    classDef gnd fill:#124d2c,stroke:#2eb872,stroke-width:2px,color:#F8FAFC
    classDef sea fill:#5c2d0c,stroke:#FF6B00,stroke-width:2px,color:#F8FAFC

    subgraph LEFT["🌲 LEFT SIDE (X = -0.35 m) — PHASE 1: LAND NODE"]
        L_CORE["📦 01_Land_Universal_Core_Pod (Z = 0.00 to +0.58 m)<br/>• Translucent Smoked PC Shell (Ø110 mm) + Amber O-Rings<br/>• Internal Stack: 12-Pole Copper Stator + LiFePO4 + Unitary PCB + KIM1<br/>• 3-Louver Acoustic Splash Hood + 4× ePTFE Gore-Tex Mic Ports<br/>• Top ASA Radome + Galileo Patch + 185 mm Kinéis 401 MHz Whip"]:::core
        L_LOW["🔩 02A_Lower_Land_Mast (Z = 0.00 to -0.85 m)<br/>• Female Bayonet Receiver Cup + Amber Quick-Lock Latch<br/>• Ø46 mm Anodized 6061 Aluminum Mast Pole<br/>• 45°-Tilted 6W Monocrystalline Solar Panel on Cantilever Arm<br/>• 3-Leg Folding Tripod Base + Spreader Braces + Auger Foot Pads"]:::gnd
        L_CORE ===|"Bayonet Datum Z = 0.00 m"| L_LOW
    end

    subgraph RIGHT["🌊 RIGHT SIDE (X = +0.35 m) — PHASE 2: SEA BUOY (OPTION A TURBINE)"]
        R_CORE["📦 01B_Buoy_Universal_Core_Pod (Z = 0.00 to +0.58 m)<br/>• Exact Linked/Duplicated Universal Core Pod<br/>• Internal 12-Pole Copper Pancake Stator at Z = +0.028 m<br/>  couples magnetically through the solid 3 mm bottom cap"]:::core
        R_LOW["🌊 02B_Lower_Sea_Buoy_HydroKeel (Z = +0.06 to -0.78 m)<br/>• Ø280 mm Signal-Amber HDPE Float Collar + 3× Top 10W Solar Facets<br/>• OPTION A Coaxial Vertical-Axis Venturi Shroud (Z = -0.02 to -0.22 m)<br/>• 4-Blade Symmetrical-Camber Impeller + Top Halbach N52 Magnet Ring<br/>• 3× 316L Stainless Struts -> Ø160 mm Bottom Ballast Keel + Mooring Eye"]:::sea
        R_CORE ===|"Bayonet + Halbach Magnetic Coupling (Z = 0.00 m)"| R_LOW
    end
```

---

## 2. PBR Material Palette (60–30–10 Presentation Color System)

Every material is shared across both nodes so the 3D render matches the **Project Icarus** pitch deck (`#0B132B` Deep Black Sea Navy + `#F8FAFC` Alabaster/Stainless + `#FF6B00` Signal Amber):

| Material Name | Base Color `(R, G, B)` | Metallic | Roughness | Transmission / Alpha | Where Used |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `Mat_PC_Smoked_Glass` | `(0.12, 0.22, 0.35)` | `0.05` | `0.12` | `Transmission = 0.72`, `Alpha = 0.38` | $\varnothing 110\text{ mm}$ IP68 outer polycarbonate cylinder (reveals internal PCB, battery & copper stator). |
| `Mat_ASA_Tactical_Navy` | `(0.043, 0.075, 0.169)` | `0.05` | `0.42` | Opaque | Top radome, 3 acoustic splash louvers, tripod hubs, and Venturi shroud outer casing (`#0B132B`). |
| `Mat_Signal_Amber` | `(1.00, 0.42, 0.00)` | `0.05` | `0.28` | `Emission = 0.35` | IP68 silicone O-rings, mic anti-ice heater rings, bayonet lock latch, whip antenna tip, and Buoy `HDPE` float collar (`#FF6B00`). |
| `Mat_Alum_Anodized_Slate` | `(0.14, 0.18, 0.24)` | `0.82` | `0.32` | Opaque | Female bayonet receiver cup, $\varnothing 46\text{ mm}$ vertical mast pole, and tripod legs. |
| `Mat_SS316L_Brushed` | `(0.72, 0.75, 0.78)` | `0.92` | `0.22` | Opaque | Bayonet base flange & lugs, solar bracket, buoy cage struts, $4.5\text{ kg}$ bottom ballast keel, and mooring eye. |
| `Mat_ePTFE_GoreTex_White` | `(0.94, 0.96, 0.98)` | `0.00` | `0.75` | Opaque | 4 tetrahedral hydrophobic microphone membranes (`0° N, 90° E, 180° S, 270° W`). |
| `Mat_Solar_Monocrystalline` | `(0.03, 0.08, 0.22)` | `0.45` | `0.15` | Opaque | $6\text{ W}$ tilted land solar panel and $3\times$ top buoy solar facets. |
| `Mat_Copper_Stator` | `(0.85, 0.38, 0.20)` | `0.95` | `0.20` | Opaque | Internal 12-pole pancake stator coil inside the Core Pod's bottom cap ($Z = +0.028\text{ m}$) & `HydroKeel` CuNi impeller blades. |
| `Mat_Unitary_PCB_Emerald` | `(0.05, 0.35, 0.18)` | `0.20` | `0.35` | Opaque | Internal $53 \times 68\text{ mm}$ Unitary Carrier PCB. |
| `Mat_Kineis_KIM1_Gold` | `(0.85, 0.65, 0.18)` | `0.95` | `0.18` | Opaque | Internal Kinéis `KIM1` $1000\text{ mW}$ UHF shield can & top SMA bulkhead connector. |
| `Mat_LiFePO4_Pack` | `(0.10, 0.38, 0.72)` | `0.15` | `0.40` | Opaque | Internal 2S `LiFePO4` $38.4\text{ Wh}$ cylindrical battery pack. |

---

## 3. Phase 1 Specification — The Land Node (`X = -0.35 m`)

### A. `01_Land_Universal_Core_Pod` (`X = -0.35 m, Y = 0.00 m, Z = 0.00 m` to `+0.58 m`)
1. **Quarter-Turn ISO Bayonet Base Flange (`Z = 0.00 m` to `+0.024 m`):**
   - `Core_01_Bayonet_Base_Flange`: Cylinder (`r = 0.057 m`, `h = 0.024 m`, `Z = +0.012 m`, `Mat_SS316L_Brushed`).
   - `Core_01_Bayonet_Lug_1..3`: 3 radial locking lugs (`8 × 14 × 5 mm`) spaced every $120^\circ$ at `Z = +0.008 m`.
2. **Translucent Outer Shell & Dual IP68 O-Rings (`Z = +0.024 m` to `+0.276 m`):**
   - `Core_02_IP68_ORing_1..2`: Two torus rings (`R = 0.0555 m`, `r = 0.0025 m`, `Mat_Signal_Amber`) at `Z = +0.025 m` and `Z = +0.275 m`.
   - `Core_03_Polycarbonate_IP68_Shell`: Cylinder (`r = 0.055 m` [$\varnothing 110\text{ mm}$], `h = 0.252 m`, `Z = +0.150 m`, `Solidify = 0.003 m`, `Mat_PC_Smoked_Glass`).
3. **Internal Visible Electronics Stack (`Z = +0.028 m` to `+0.245 m`):**
   - `Core_04_Internal_Halbach_Stator`: Flat copper disc (`r = 0.044 m`, `h = 0.006 m`, `Z = +0.029 m`, `Mat_Copper_Stator`) sitting against the inner bottom face of the dry capsule.
   - `Core_05_Internal_LiFePO4_38Wh`: Cylinder (`r = 0.036 m`, `h = 0.072 m`, `Z = +0.078 m`, `Mat_LiFePO4_Pack`).
   - `Core_06_Internal_Unitary_PCB`: Vertical mezzanine board (`68 × 3 × 110 mm` at `Z = +0.185 m`, `Mat_Unitary_PCB_Emerald`).
   - `Core_07_Internal_Kineis_KIM1_Shield`: Gold RF shield (`48 × 9 × 64 mm` at `Z = +0.190 m`, `Mat_Kineis_KIM1_Gold`).
4. **Acoustic Sensing Head — 3 Louvers & 4 Tetrahedral `ePTFE` Mic Ports (`Z = +0.276 m` to `+0.352 m`):**
   - `Core_08_Acoustic_Chamber_Core`: Cylinder (`r = 0.052 m`, `h = 0.076 m`, `Z = +0.314 m`, `Mat_ASA_Tactical_Navy`).
   - `Core_09_Acoustic_Louver_1..3`: 3 downward-flared frustum cones (`r1 = 0.064 m`, `r2 = 0.051 m`, `h = 0.014 m`, `Solidify = 0.0025 m`) at `Z = +0.288 m, +0.314 m, +0.340 m` to shed rain and wave spray.
   - `Core_10_Mic_ePTFE_Vent_N/E/S/W` + `AntiIce_Ring`: 4 radial microphone ports at $0^\circ, 90^\circ, 180^\circ, 270^\circ$ (`r = 0.009 m` white Gore-Tex membrane surrounded by a `#FF6B00` Signal Amber resistive anti-ice ring).
5. **Top Radome, Galileo Patch & Kinéis 401.62 MHz Whip Antenna (`Z = +0.352 m` to `+0.580 m`):**
   - `Core_11_Top_ASA_Radome`: Flattened UV-sphere dome (`r = 0.055 m`, `scale_z = 0.55`, `Z = +0.352 m`, `Mat_ASA_Tactical_Navy`).
   - `Core_12_Galileo_OSNMA_Patch`: $25 \times 25 \times 6\text{ mm}$ ceramic patch antenna at `Y = +0.018 m, Z = +0.376 m`.
   - `Core_13_Kineis_SMA_Bulkhead` + `Core_14_Kineis_401MHz_Whip_Antenna` + `Core_15_Kineis_Whip_Tip`: Hex brass SMA base + $185\text{ mm}$ quarter-wave vertical monopole whip (`r = 0.0045 m`, `Z = +0.392 m` to `+0.577 m`) with `#FF6B00` tip cap.

### B. `02A_Lower_Land_Mast` (`X = -0.35 m, Y = 0.00 m, Z = 0.00 m` down to `-0.85 m`)
1. **Female Bayonet Receiver Collar (`Z = 0.00 m` to `-0.055 m`):**
   - `Land_01_Bayonet_Receiver_Cup`: Cylinder (`r = 0.061 m`, `h = 0.055 m`, `Z = -0.0275 m`, `Mat_Alum_Anodized_Slate`) + `Land_02_Bayonet_Lock_Latch` (`Mat_Signal_Amber`).
2. **Mast Column & $45^\circ$-Tilted $6\text{ W}$ Solar Panel (`Z = -0.055 m` to `-0.820 m`):**
   - `Land_03_Anodized_Mast_Pole`: Cylinder (`r = 0.023 m`, `h = 0.765 m`, `Z = -0.4375 m`, `Mat_Alum_Anodized_Slate`).
   - `Land_04..07_Solar_Assembly`: Stainless mast clamp at `Z = -0.22 m` + cantilever arm (`-Y` direction) + $45^\circ$-tilted $180 \times 220\text{ mm}$ monocrystalline solar panel (`Mat_Solar_Monocrystalline` framed in `Mat_SS316L_Brushed`).
3. **Folding 3-Leg Tripod Base (`Z = -0.50 m` to `-0.85 m`):**
   - Upper fixed hub (`Z = -0.50 m`) + lower sliding collar (`Z = -0.74 m`) + 3 splayed legs (`r = 0.011 m`, reaching radius $0.28\text{ m}$ at `Z = -0.84 m`) + 3 stainless spreader braces + 3 circular ground-auger foot pads (`r = 0.032 m` at `Z = -0.844 m`).

---

## 4. Phase 1 Ready-to-Run Blender MCP Script (Execute This First, Then Call `look` & Pause)

Claude can pass the following self-contained script directly to `execute_blender_code` for **Phase 1**:

```python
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

    for idx, z_louver in enumerate([0.288, 0.314, 0.340]):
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
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.009, depth=0.004, location=(mx, my, 0.314), rotation=rot)
        vent = bpy.context.active_object
        vent.name = f"{prefix}_10_Mic_ePTFE_Vent_{label}"
        assign_mat(vent, mat_goretex)
        link_to_col(vent, target_col)

        bpy.ops.mesh.primitive_torus_add(major_radius=0.0095, minor_radius=0.0015, major_segments=24, minor_segments=12, location=(mx, my, 0.314), rotation=rot)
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
bpy.ops.mesh.primitive_plane_add(size=3.5, location=(0.0, 0.0, -0.85))
floor = bpy.context.active_object
floor.name = "Env_01_Studio_Floor"
assign_mat(floor, make_mat("Mat_Studio_Floor", (0.025, 0.04, 0.08), metallic=0.2, roughness=0.4))
link_to_col(floor, col_env)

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
cam_obj.location = (X0 - 0.10, -2.05, 0.05)
cam_obj.rotation_euler = (Vector((X0, Y0, -0.12)) - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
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
```

> [!WARNING]
> **Mandatory Gate After Phase 1:** After running the Phase 1 script above, call `look(mode="angles", shading="rendered")` to show the Land Node to the user and **wait for their visual feedback** before proceeding to Phase 2.

---

## 5. Phase 2 Specification — Side-by-Side Sea Buoy (`X = +0.35 m`) with Option A Coaxial `HydroKeel` Turbine

Once the user approves the Land Node (or requests tweaks to the Universal Core Pod), execute Phase 2 at **`X1 = +0.35 m, Y1 = 0.00 m`** so both nodes stand side-by-side (`0.70 m` center-to-center spacing):

### A. `01B_Buoy_Universal_Core_Pod` (`X = +0.35 m, Y = 0.00 m, Z = 0.00 m` to `+0.58 m`)
- Call `build_universal_core_pod(X1, Y1, "BuoyCore", col_buoy_core)` (applying any feedback tweaks from Phase 1) so the upper shell at `X = +0.35 m` is **100% identical** to the Land Node's upper shell.

### B. `02B_Lower_Sea_Buoy_HydroKeel` — Option A Coaxial Vertical-Axis Heave-Venturi Spar (`Z = +0.06 m` down to `-0.78 m`)
1. **Annular `HDPE` Buoyancy Collar + 3 Top $10\text{ W}$ Solar Facets (`Z = +0.06 m` to `-0.08 m`):**
   - `Buoy_01_HDPE_Float_Collar`: High-visibility **Signal Amber (`#FF6B00`)** chamfered cylinder/torus (`outer_radius = 0.145 m` [$\varnothing 290\text{ mm}$], `inner_radius = 0.058 m`, `depth = 0.12 m`, centered at `Z = -0.01 m`) that locks around the Bayonet Base Flange (`Z = 0.00 m`).
   - `Buoy_02_Top_Solar_Facet_1..3`: 3 trapezoidal monocrystalline solar panels (`Mat_Solar_Monocrystalline`) arrayed at $120^\circ$ intervals around the sloped upper deck of the float collar (`Z = +0.052 m`, tilted $15^\circ$ outward to shed sea spray and guano).
2. **Option A Coaxial Vertical-Axis `HydroKeel` Venturi Shroud (`Z = -0.04 m` to `-0.26 m`):**
   - **Coaxial Hourglass Venturi Duct (`Buoy_03_HydroKeel_Venturi_Shroud`):**
     - Aligned vertically along the central $Z$-axis directly below the Core Pod's bottom cap (`X = +0.35 m, Y = 0.00 m`).
     - Built from two joined/booleaned frustum cones (or a lathed profile mesh):
       - **Upper Bell-Mouth Inlet/Outlet (`Z = -0.04 m` to `-0.15 m`):** Tapers from `radius = 0.072 m` ($\varnothing 144\text{ mm}$ outer mouth) down to the **Venturi Throat (`radius = 0.048 m` [$\varnothing 96\text{ mm}$] at `Z = -0.15 m`)** ($\gamma_{\text{duct}} = 1.45\times$ flow acceleration).
       - **Lower Bell-Mouth Diffuser (`Z = -0.15 m` to `-0.26 m`):** Expands symmetrically from the $\varnothing 96\text{ mm}$ throat back to `radius = 0.072 m` at `Z = -0.26 m` so both upward and downward wave heave accelerate axially through the throat.
       - Add a **front $80^\circ$ cutaway window** (or semi-translucent `Mat_ASA_Tactical_Navy` / `Mat_SS316L_Brushed` struts) so the internal 4-blade impeller and magnetic coupler are clearly visible in renders!
3. **4-Blade Symmetrical-Camber Impeller + Zero-Penetration Halbach `N52` Magnetic Coupler (`Z = -0.015 m` to `-0.18 m`):**
   - `Buoy_04_HydroKeel_Rotor_Shaft`: Central vertical zirconia/stainless rotor spindle (`r = 0.010 m`, `Z = -0.012 m` to `-0.20 m`).
   - `Buoy_05_Halbach_Magnet_Disc`: Disc at the top of the rotor shaft (`r = 0.042 m`, `h = 0.008 m`, at `Z = -0.008 m`) carrying **6 alternating Red/Blue `N52` Neodymium Magnet segments** positioned just $3\text{ mm}$ below the Core Pod's internal copper pancake stator (`Z = +0.029 m`), visually demonstrating **zero-penetration Halbach magnetic power transfer** through the sealed hull.
   - `Buoy_06_HydroKeel_Blade_1..4`: 4 pitched symmetrical-camber hydrofoil blades (`Mat_Copper_Stator` / CuNi anti-fouling bronze) radiating from the rotor hub inside the Venturi throat (`Z = -0.15 m`, pitched at $28^\circ$).
4. **3-Strut `316L` Stainless Spar Cage, Bottom $4.5\text{ kg}$ Ballast Keel & Mooring Shackle (`Z = -0.07 m` to `-0.78 m`):**
   - `Buoy_07_Spar_Strut_1..3`: 3 vertical $\varnothing 14\text{ mm}$ `316L` brushed stainless steel struts (`r = 0.082 m` radial offset, $120^\circ$ apart) connecting the upper `HDPE` float collar (`Z = -0.06 m`), the `HydroKeel` Venturi shroud (`Z = -0.15 m`), and the bottom ballast keel (`Z = -0.64 m`).
   - `Buoy_08_Bottom_Ballast_Keel_4_5kg`: Heavy machined `316L` stainless steel torus/ring (`outer_radius = 0.088 m`, `depth = 0.055 m` at `Z = -0.65 m`) that lowers the center of gravity for spar stability ($\text{GM} > 18\text{ cm}$).
   - `Buoy_09_Mooring_Swivel_Eye` + `Chain_Links`: Forged stainless mooring eye and 3 catenary anchor chain links extending from `Z = -0.68 m` to `-0.78 m`.
5. **Semi-Transparent Waterline Plane (`Z = -0.01 m` around `X = +0.35 m`):**
   - Optional subtle $0.65 \times 0.65\text{ m}$ translucent cyan waterline disc at `Z = -0.01 m` around the Sea Buoy to show the $65\text{ cm}$ freeboard of the microphone/antenna above the sea surface and the submerged `HydroKeel` turbine below.

---

## 6. Phase 2 Ready-to-Run Blender MCP Script (Execute Only After User Approves Phase 1)

```python
import bpy
import math
from mathutils import Vector

scene = bpy.context.scene
col_buoy_core = bpy.data.collections.new("01B_Buoy_Universal_Core_Pod")
col_buoy_low  = bpy.data.collections.new("02B_Lower_Sea_Buoy_HydroKeel")
scene.collection.children.link(col_buoy_core)
scene.collection.children.link(col_buoy_low)

X1, Y1 = 0.35, 0.0

# 1. Re-use the exact same Universal Core Pod builder at X1 = +0.35 m
build_universal_core_pod(X1, Y1, "BuoyCore", col_buoy_core)

# 2. Annular Signal-Amber HDPE Float Collar (Z = -0.065 to +0.045 m, Ø290 mm)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.145, depth=0.110, location=(X1, Y1, -0.010))
float_collar = bpy.context.active_object
float_collar.name = "Buoy_01_HDPE_Float_Collar"
assign_mat(float_collar, mat_amber)
smooth_bevel(float_collar, 0.012, 4)
link_to_col(float_collar, col_buoy_low)

# Inner dark collar sleeve gripping the Bayonet Base
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.063, depth=0.118, location=(X1, Y1, -0.010))
collar_sleeve = bpy.context.active_object
collar_sleeve.name = "Buoy_01_Bayonet_Collar_Sleeve"
assign_mat(collar_sleeve, mat_navy_asa)
smooth_bevel(collar_sleeve, 0.002)
link_to_col(collar_sleeve, col_buoy_low)

# 3 Top 10W Monocrystalline Solar Facets on the Float Collar Deck (Z = +0.048 m)
for i in range(3):
    ang = math.radians(i * 120.0 + 30.0)
    sx = X1 + 0.102 * math.cos(ang)
    sy = Y1 + 0.102 * math.sin(ang)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 0.048), rotation=(0, 0, ang))
    sf = bpy.context.active_object
    sf.name = f"Buoy_02_Solar_10W_Facet_{i+1}"
    sf.scale = (0.052, 0.095, 0.006)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(sf, mat_solar)
    smooth_bevel(sf, 0.001)
    link_to_col(sf, col_buoy_low)

# 3. OPTION A: Coaxial Vertical-Axis HydroKeel Venturi Shroud (Z = -0.08 to -0.32 m)
# Upper Converging Venturi Cone (Z = -0.08 to -0.20 m, R_in = 0.074 -> R_throat = 0.048 m)
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.048, radius2=0.074, depth=0.120, location=(X1, Y1, -0.140))
v_top = bpy.context.active_object
v_top.name = "Buoy_03A_HydroKeel_Venturi_Upper"
sol_vt = v_top.modifiers.new(name="Solidify", type='SOLIDIFY')
sol_vt.thickness = 0.004
assign_mat(v_top, mat_pc_glass)  # Semi-translucent shroud so internal 4-blade impeller is clearly visible!
smooth_bevel(v_top, 0.001)
link_to_col(v_top, col_buoy_low)

# Lower Diverging Venturi Diffuser Cone (Z = -0.20 to -0.32 m, R_throat = 0.048 -> R_out = 0.074 m)
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.074, radius2=0.048, depth=0.120, location=(X1, Y1, -0.260))
v_bot = bpy.context.active_object
v_bot.name = "Buoy_03B_HydroKeel_Venturi_Lower"
sol_vb = v_bot.modifiers.new(name="Solidify", type='SOLIDIFY')
sol_vb.thickness = 0.004
assign_mat(v_bot, mat_pc_glass)
smooth_bevel(v_bot, 0.001)
link_to_col(v_bot, col_buoy_low)

# Stainless Venturi Throat Reinforcement Ring (Z = -0.20 m) & Inlet/Outlet Guard Rings
for idx, (z_ring, r_ring) in enumerate([(-0.080, 0.075), (-0.200, 0.050), (-0.320, 0.075)]):
    bpy.ops.mesh.primitive_torus_add(major_radius=r_ring, minor_radius=0.0035, major_segments=48, minor_segments=16, location=(X1, Y1, z_ring))
    v_ring = bpy.context.active_object
    v_ring.name = f"Buoy_03C_Venturi_Guard_Ring_{idx+1}"
    assign_mat(v_ring, mat_ss316)
    link_to_col(v_ring, col_buoy_low)

# 4. Coaxial Rotor Shaft, Top Halbach N52 Magnetic Coupling Disc & 4 Symmetrical-Camber Blades
# Central Rotor Spindle from Z = -0.008 m (right under Core Pod bottom cap!) down to Z = -0.26 m
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.011, depth=0.250, location=(X1, Y1, -0.133))
shaft = bpy.context.active_object
shaft.name = "Buoy_04_HydroKeel_Rotor_Shaft"
assign_mat(shaft, mat_ss316)
smooth_bevel(shaft, 0.001)
link_to_col(shaft, col_buoy_low)

# Halbach N52 Magnetic Coupling Disc at Z = -0.006 m (couples across 3mm cap to internal copper stator!)
bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.042, depth=0.008, location=(X1, Y1, -0.006))
halbach_disc = bpy.context.active_object
halbach_disc.name = "Buoy_05_Halbach_Magnetic_Coupler"
assign_mat(halbach_disc, mat_slate)
smooth_bevel(halbach_disc, 0.001)
link_to_col(halbach_disc, col_buoy_low)

# 4 Symmetrical-Camber Hydrofoil Blades at the Venturi Throat (Z = -0.200 m)
for i in range(4):
    ang = math.radians(i * 90.0)
    bx = X1 + 0.027 * math.cos(ang)
    by = Y1 + 0.027 * math.sin(ang)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, -0.200))
    blade = bpy.context.active_object
    blade.name = f"Buoy_06_HydroKeel_Impeller_Blade_{i+1}"
    blade.scale = (0.036, 0.016, 0.0035)
    bpy.ops.object.transform_apply(scale=True)
    # Pitch blade by 28 deg around radial axis and rotate by ang around Z
    eul = blade.rotation_euler
    eul.rotate_axis('X', math.radians(28.0))
    eul.rotate_axis('Z', ang)
    assign_mat(blade, mat_copper)
    smooth_bevel(blade, 0.0008)
    link_to_col(blade, col_buoy_low)

# 5. 3x 316L Stainless Spar Cage Struts, Bottom 4.5 kg Ballast Keel Ring & Mooring Shackle (Z = -0.06 to -0.78 m)
for i in range(3):
    ang = math.radians(i * 120.0)
    sx = X1 + 0.078 * math.cos(ang)
    sy = Y1 + 0.078 * math.sin(ang)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.007, depth=0.600, location=(sx, sy, -0.360))
    strut = bpy.context.active_object
    strut.name = f"Buoy_07_SS316L_Spar_Strut_{i+1}"
    assign_mat(strut, mat_ss316)
    smooth_bevel(strut, 0.0005)
    link_to_col(strut, col_buoy_low)

# Bottom 4.5 kg 316L Stainless Steel Ballast Keel Ring at Z = -0.660 m
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.086, depth=0.048, location=(X1, Y1, -0.660))
ballast = bpy.context.active_object
ballast.name = "Buoy_08_SS316L_Ballast_Keel_4_5kg"
assign_mat(ballast, mat_ss316)
smooth_bevel(ballast, 0.004)
link_to_col(ballast, col_buoy_low)

# Bottom Mooring Swivel Eye & Catenary Chain Link Preview (Z = -0.71 to -0.79 m)
for idx, (z_link, rot_y) in enumerate([(-0.705, 0.0), (-0.745, math.pi/2), (-0.785, 0.0)]):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.024, minor_radius=0.006, major_segments=28, minor_segments=12, location=(X1, Y1, z_link), rotation=(math.pi/2, rot_y, 0))
    link_obj = bpy.context.active_object
    link_obj.name = f"Buoy_09_Mooring_Chain_Link_{idx+1}"
    assign_mat(link_obj, mat_ss316)
    link_to_col(link_obj, col_buoy_low)

# Re-center Camera to frame both the Land Node (X = -0.35) and Sea Buoy (X = +0.35) side-by-side
cam_obj = scene.camera
if cam_obj:
    cam_obj.location = (0.0, -2.35, 0.02)
    cam_obj.rotation_euler = (Vector((0.0, 0.0, -0.14)) - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()

print("PHASE_2_SEA_BUOY_DONE")
```
