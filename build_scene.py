import bpy
import bmesh
import json
import math
import os
import random
import numpy as np
from mathutils import Vector

# ==============================================================================
# Elizabeth Township (Henderson Road / Fiore Property) HQ Architectural 3D Scene
# 2K QHD (2560x1440) | Cycles CPU 96 samples | Nishita Golden-Hour + Mist Haze
# Sources:
#   - USGS 3DEP Elevation DEM (float32, EPSG:3857, smoothed)
#   - ESRI World Imagery 4K Satellite Tile (4096x2909, EPSG:3857)
#   - OpenStreetMap residential footprints (534 western/southern homes)
#   - Langan Dec 21/22, 2026 Henderson Road Data Center Concept Plan (14 bldgs)
# ==============================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GIS_DIR = os.path.join(BASE_DIR, "gis")
RENDER_DIR = os.path.join(BASE_DIR, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)

with open(os.path.join(GIS_DIR, "site_meta.json")) as f:
    META = json.load(f)

DEM_RAW = np.load(os.path.join(GIS_DIR, "dem_elev_m.npy")).astype(np.float32)

# Gentle separable Gaussian smoothing (sigma ~ 0.9 px) to eliminate close-up DEM stair-stepping
def smooth_dem(arr, passes=2):
    out = arr.copy()
    k = np.array([0.2, 0.6, 0.2], dtype=np.float32)
    for _ in range(passes):
        # Horizontal
        p = np.pad(out, ((0, 0), (1, 1)), mode='edge')
        out = k[0] * p[:, :-2] + k[1] * p[:, 1:-1] + k[2] * p[:, 2:]
        # Vertical
        p = np.pad(out, ((1, 1), (0, 0)), mode='edge')
        out = k[0] * p[:-2, :] + k[1] * p[1:-1, :] + k[2] * p[2:, :]
    return out

DEM = smooth_dem(DEM_RAW, passes=2)

with open(os.path.join(GIS_DIR, "osm_buildings.json")) as f:
    OSM_BLDGS = json.load(f)

WIDTH_M = float(META["width_m"])
HEIGHT_M = float(META["height_m"])
DEM_H, DEM_W = DEM.shape
Z_BASE = float(np.nanmin(DEM_RAW))  # ~220.76 m (Youghiogheny River level)
FT_TO_M = 0.3048

def uv_to_xy(u, v):
    x = (u - 0.5) * WIDTH_M
    y = (0.5 - v) * HEIGHT_M
    return x, y

def xy_to_uv(x, y):
    u = x / WIDTH_M + 0.5
    v = 0.5 - y / HEIGHT_M
    return u, v

def get_elev_m(u, v):
    u = max(0.0, min(1.0, u))
    v = max(0.0, min(1.0, v))
    fx = u * (DEM_W - 1)
    fy = v * (DEM_H - 1)
    x0 = int(math.floor(fx))
    y0 = int(math.floor(fy))
    x1 = min(x0 + 1, DEM_W - 1)
    y1 = min(y0 + 1, DEM_H - 1)
    dx = fx - x0
    dy = fy - y0
    z = (float(DEM[y0, x0]) * (1 - dx) * (1 - dy) +
         float(DEM[y0, x1]) * dx * (1 - dy) +
         float(DEM[y1, x0]) * (1 - dx) * dy +
         float(DEM[y1, x1]) * dx * dy)
    return z - Z_BASE

def get_elev_xy(x, y):
    u, v = xy_to_uv(x, y)
    return get_elev_m(u, v)

# ------------------------------------------------------------------------------
# Reset Blender scene & configure Cycles 2K QHD
# ------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 96
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.018
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 3
scene.cycles.transmission_bounces = 2
scene.render.resolution_x = 2560
scene.render.resolution_y = 1440
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
scene.view_settings.exposure = -2.15

# Collections
def make_collection(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

COL_TERRAIN  = make_collection("01_Terrain_and_River")
COL_ROADS    = make_collection("02_Campus_Access_Roads")
COL_DC       = make_collection("03_DataCenters_14_Langan")
COL_BLOOM    = make_collection("04_Bloom_FuelCells_50pct")
COL_TURBINE  = make_collection("05_GasTurbines_PowerGen_50pct")
COL_BERM     = make_collection("06_Berm_10ft_and_Trees")
COL_HOMES    = make_collection("07_Nearby_Homes_OSM")
COL_RINGS    = make_collection("08_Noise_and_Setback_Overlays")
COL_LANDFILL = make_collection("09_DeedRestricted_Landfill")
COL_CAMS     = make_collection("10_Cameras")

def link_obj(obj, col):
    col.objects.link(obj)
    return obj

# ------------------------------------------------------------------------------
# World: Warm Golden-Hour Nishita Physical Sky + Mist Atmospheric Depth Haze
# ------------------------------------------------------------------------------
world = bpy.data.worlds.new("GoldenHourSky")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
w_sky.sky_type = 'NISHITA'
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(21.5)   # Golden late-afternoon raking light
w_sky.sun_rotation  = math.radians(142.0)  # SW sun casting sculptural NE shadows
w_sky.air_density   = 1.25
w_sky.dust_density  = 1.10
w_sky.ozone_density = 1.20
w_bg.inputs["Strength"].default_value = 0.50
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# Enable Mist Pass + Compositor aerial perspective haze
scene.view_layers[0].use_pass_mist = True
world.mist_settings.use_mist = True
world.mist_settings.start = 550.0
world.mist_settings.depth = 3800.0
world.mist_settings.falloff = 'QUADRATIC'

scene.use_nodes = True
cnt = scene.node_tree
cnt.nodes.clear()
c_rl   = cnt.nodes.new("CompositorNodeRLayers")
c_mul  = cnt.nodes.new("CompositorNodeMath")
c_mul.operation = 'MULTIPLY'
c_mul.inputs[1].default_value = 0.22  # Subtle atmospheric aerial perspective
c_mix  = cnt.nodes.new("CompositorNodeMixRGB")
c_mix.blend_type = 'MIX'
c_mix.inputs[2].default_value = (0.64, 0.72, 0.80, 1.0)  # Soft warm-blue sky haze
c_comp = cnt.nodes.new("CompositorNodeComposite")
cnt.links.new(c_rl.outputs["Mist"], c_mul.inputs[0])
cnt.links.new(c_mul.outputs["Value"], c_mix.inputs["Fac"])
cnt.links.new(c_rl.outputs["Image"], c_mix.inputs[1])
cnt.links.new(c_mix.outputs["Image"], c_comp.inputs["Image"])

# ------------------------------------------------------------------------------
# Rich PBR Materials (with procedural ribbing, AO, water ripples, natural greens)
# ------------------------------------------------------------------------------
def make_pbr_mat(name, color, roughness=0.6, metallic=0.0, emission=None, emission_strength=0.0, bump_scale=0.0, bump_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emission_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if bump_scale > 0 and bump_strength > 0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 6.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.08
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_ribbed_wall_mat(name, color, roughness=0.46, metallic=0.18, wave_scale=4.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    # Ambient Occlusion subtle contact darkening
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 6.0
    ao.inputs["Color"].default_value = (*color, 1.0)
    nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])

    # Vertical architectural wall panel ribbing
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.inputs["Scale"].default_value = wave_scale
    wave.inputs["Distortion"].default_value = 0.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

MAT_SLOPE_EARTH = make_pbr_mat("Mat_GradedSlope", (0.14, 0.21, 0.09), roughness=0.95, bump_scale=2.5, bump_strength=0.18)
MAT_PAD_CONC    = make_pbr_mat("Mat_ConcretePad", (0.34, 0.35, 0.34), roughness=0.88, bump_scale=4.0, bump_strength=0.08)
MAT_GRAVEL_PAD  = make_pbr_mat("Mat_GravelPad", (0.39, 0.39, 0.37), roughness=0.93, bump_scale=8.0, bump_strength=0.15)
MAT_ASPHALT     = make_pbr_mat("Mat_AsphaltRoad", (0.12, 0.13, 0.14), roughness=0.82, bump_scale=6.0, bump_strength=0.06)

MAT_DC_WALL     = make_ribbed_wall_mat("Mat_DC_PrecastWall", (0.62, 0.66, 0.70), roughness=0.46, metallic=0.14, wave_scale=4.0)
MAT_DC_PARAPET  = make_pbr_mat("Mat_DC_Parapet", (0.16, 0.22, 0.30), roughness=0.38, metallic=0.35)
MAT_DC_LOUVER   = make_pbr_mat("Mat_DC_LouverGlass", (0.07, 0.11, 0.16), roughness=0.18, metallic=0.55)
MAT_DC_ROOF     = make_pbr_mat("Mat_DC_RoofMembrane", (0.45, 0.48, 0.52), roughness=0.78, bump_scale=3.0, bump_strength=0.05)
MAT_DC_CHILLER  = make_pbr_mat("Mat_DC_Chiller", (0.36, 0.40, 0.44), roughness=0.42, metallic=0.55)
MAT_DC_FAN      = make_pbr_mat("Mat_DC_FanDark", (0.11, 0.13, 0.15), roughness=0.50, metallic=0.60)

MAT_BLOOM_BODY  = make_pbr_mat("Mat_Bloom_Enclosure", (0.82, 0.84, 0.86), roughness=0.35, metallic=0.22)
MAT_BLOOM_VENT  = make_pbr_mat("Mat_Bloom_Vent", (0.20, 0.23, 0.27), roughness=0.45, metallic=0.50)
MAT_BLOOM_CURB  = make_pbr_mat("Mat_Bloom_Curb", (0.22, 0.24, 0.28), roughness=0.65, metallic=0.30)
MAT_SWITCHGEAR  = make_pbr_mat("Mat_Switchgear", (0.28, 0.33, 0.38), roughness=0.48, metallic=0.45)

MAT_TURB_HALL   = make_ribbed_wall_mat("Mat_Turbine_Hall", (0.24, 0.30, 0.37), roughness=0.44, metallic=0.35, wave_scale=3.2)
MAT_TURB_ROOF   = make_pbr_mat("Mat_Turbine_Roof", (0.28, 0.32, 0.36), roughness=0.62, metallic=0.30)
MAT_TURB_STACK  = make_pbr_mat("Mat_Turbine_Stack", (0.68, 0.70, 0.72), roughness=0.30, metallic=0.78)
MAT_STACK_BAND  = make_pbr_mat("Mat_Stack_AviationRed", (0.68, 0.14, 0.10), roughness=0.45, metallic=0.20)

MAT_BERM_GRASS  = make_pbr_mat("Mat_Berm_Grass", (0.14, 0.25, 0.09), roughness=0.92, bump_scale=3.5, bump_strength=0.18)
MAT_TRUNK       = make_pbr_mat("Mat_Tree_Trunk", (0.15, 0.10, 0.06), roughness=0.94)
MAT_FOLIAGE = [
    make_pbr_mat("Mat_Tree_PineDark",  (0.05, 0.14, 0.05), roughness=0.88, bump_scale=6.0, bump_strength=0.15),
    make_pbr_mat("Mat_Tree_OakRich",   (0.09, 0.20, 0.06), roughness=0.86, bump_scale=5.0, bump_strength=0.14),
    make_pbr_mat("Mat_Tree_MapleWarm", (0.14, 0.24, 0.08), roughness=0.85, bump_scale=5.0, bump_strength=0.14),
    make_pbr_mat("Mat_Tree_Olive",     (0.16, 0.22, 0.09), roughness=0.87, bump_scale=5.0, bump_strength=0.14),
]

MAT_HOME_WALLS = [
    make_pbr_mat("Mat_Home_Cream", (0.78, 0.74, 0.66), roughness=0.76),
    make_pbr_mat("Mat_Home_WarmGray", (0.62, 0.63, 0.61), roughness=0.76),
    make_pbr_mat("Mat_Home_Taupe", (0.68, 0.62, 0.54), roughness=0.78),
    make_pbr_mat("Mat_Home_Sage",  (0.56, 0.62, 0.55), roughness=0.76),
]
MAT_HOME_ROOF   = make_pbr_mat("Mat_Home_Shingle", (0.17, 0.16, 0.16), roughness=0.82, bump_scale=8.0, bump_strength=0.12)
MAT_HOME_WIN    = make_pbr_mat("Mat_Home_Window",  (0.06, 0.10, 0.14), roughness=0.12, metallic=0.25)
MAT_LANDFILL    = make_pbr_mat("Mat_Landfill_Zone", (0.48, 0.42, 0.29), roughness=0.95, bump_scale=3.0, bump_strength=0.15)

# Top-down View 3 overlay rings (crisp, vivid, visible ONLY in View 3!)
MAT_RING_100  = make_pbr_mat("Mat_Ring_100ft",  (0.96, 0.16, 0.14), roughness=0.4, emission=(0.96, 0.16, 0.14), emission_strength=3.0)
MAT_RING_250  = make_pbr_mat("Mat_Ring_250ft",  (0.96, 0.48, 0.10), roughness=0.4, emission=(0.96, 0.48, 0.10), emission_strength=2.8)
MAT_RING_500  = make_pbr_mat("Mat_Ring_500ft",  (0.96, 0.80, 0.12), roughness=0.4, emission=(0.96, 0.80, 0.12), emission_strength=2.6)
MAT_RING_1000 = make_pbr_mat("Mat_Ring_1000ft", (0.16, 0.80, 0.96), roughness=0.4, emission=(0.16, 0.80, 0.96), emission_strength=2.8)
MAT_RING_1500 = make_pbr_mat("Mat_Ring_1500ft", (0.68, 0.44, 0.96), roughness=0.4, emission=(0.68, 0.44, 0.96), emission_strength=2.4)
MAT_BLOOM_RING = make_pbr_mat("Mat_Bloom_ZoneLine", (0.86, 0.18, 0.58), roughness=0.4, emission=(0.86, 0.18, 0.58), emission_strength=2.2)
MAT_TURB_RING  = make_pbr_mat("Mat_Turb_ZoneLine",  (0.90, 0.34, 0.14), roughness=0.4, emission=(0.90, 0.34, 0.14), emission_strength=2.2)

# ------------------------------------------------------------------------------
# 1. Build High-Resolution Smoothed 3DEP Terrain + Reflective Youghiogheny River
# ------------------------------------------------------------------------------
def build_terrain_and_river():
    nx, ny = 450, 320
    bm = bmesh.new()
    verts_grid = []
    for j in range(ny):
        v = j / (ny - 1)
        row = []
        for i in range(nx):
            u = i / (nx - 1)
            x, y = uv_to_xy(u, v)
            z = get_elev_m(u, v)
            row.append(bm.verts.new((x, y, z)))
        verts_grid.append(row)
    bm.verts.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for j in range(ny - 1):
        for i in range(nx - 1):
            v00 = verts_grid[j][i]
            v10 = verts_grid[j][i + 1]
            v11 = verts_grid[j + 1][i + 1]
            v01 = verts_grid[j + 1][i]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            uvs = [
                (i / (nx - 1), 1.0 - j / (ny - 1)),
                (i / (nx - 1), 1.0 - (j + 1) / (ny - 1)),
                ((i + 1) / (nx - 1), 1.0 - (j + 1) / (ny - 1)),
                ((i + 1) / (nx - 1), 1.0 - j / (ny - 1)),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    mesh = bpy.data.meshes.new("USGS_3DEP_Terrain_HQ_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("USGS_3DEP_Terrain_HQ", mesh)
    link_obj(obj, COL_TERRAIN)

    # 4K Satellite Material with subtle micro-detail normal bump so closeups feel organic
    mat = bpy.data.materials.new("Mat_ESRI_Satellite_4K")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.90
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.08
    tex = nt.nodes.new("ShaderNodeTexImage")
    sat_path = os.path.join(GIS_DIR, "sat_site_3857_4k.png")
    if not os.path.exists(sat_path):
        sat_path = os.path.join(GIS_DIR, "sat_site_3857.png")
    img = bpy.data.images.load(sat_path)
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.14
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.35
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.append(mat)

    # Reflective Youghiogheny River Water Plane (gently graded from SE upstream +3.4m to NW downstream +1.8m)
    bm_w = bmesh.new()
    wnx, wny = 40, 30
    wgrid = []
    for j in range(wny):
        v = j / (wny - 1)
        row = []
        for i in range(wnx):
            u = i / (wnx - 1)
            x, y = uv_to_xy(u, v)
            # Gentle downstream gradient toward NW (u=0.2, v=0.05)
            z_water = 2.0 + 1.45 * (0.55 * u + 0.45 * v)
            row.append(bm_w.verts.new((x, y, z_water)))
        wgrid.append(row)
    for j in range(wny - 1):
        for i in range(wnx - 1):
            f = bm_w.faces.new((wgrid[j][i], wgrid[j + 1][i], wgrid[j + 1][i + 1], wgrid[j][i + 1]))
            f.smooth = True
    wmesh = bpy.data.meshes.new("Youghiogheny_River_Water_Mesh")
    bm_w.to_mesh(wmesh)
    bm_w.free()
    wobj = bpy.data.objects.new("Youghiogheny_River_Water", wmesh)
    link_obj(wobj, COL_TERRAIN)

    # Realistic reflective river water shader
    wmat = bpy.data.materials.new("Mat_Youghiogheny_Water")
    wmat.use_nodes = True
    wnt = wmat.node_tree
    wbsdf = wnt.nodes.get("Principled BSDF")
    wbsdf.inputs["Base Color"].default_value = (0.015, 0.055, 0.050, 1.0)
    wbsdf.inputs["Roughness"].default_value = 0.045
    wbsdf.inputs["IOR"].default_value = 1.333
    if "Specular IOR Level" in wbsdf.inputs:
        wbsdf.inputs["Specular IOR Level"].default_value = 0.65
    if "Coat Weight" in wbsdf.inputs:
        wbsdf.inputs["Coat Weight"].default_value = 0.45
        wbsdf.inputs["Coat Roughness"].default_value = 0.03
    wtc = wnt.nodes.new("ShaderNodeTexCoord")
    wn1 = wnt.nodes.new("ShaderNodeTexNoise")
    wn1.inputs["Scale"].default_value = 0.22
    wn1.inputs["Detail"].default_value = 5.0
    wn1.inputs["Roughness"].default_value = 0.55
    wbump = wnt.nodes.new("ShaderNodeBump")
    wbump.inputs["Strength"].default_value = 0.045
    wbump.inputs["Distance"].default_value = 0.08
    wnt.links.new(wtc.outputs["Object"], wn1.inputs["Vector"])
    wnt.links.new(wn1.outputs["Fac"], wbump.inputs["Height"])
    wnt.links.new(wbump.outputs["Normal"], wbsdf.inputs["Normal"])
    wobj.data.materials.append(wmat)

build_terrain_and_river()

# ------------------------------------------------------------------------------
# Geometry Helpers: Boxes, Cylinders, and Sloped 2:1 Earthen Grading Aprons
# ------------------------------------------------------------------------------
def add_box(name, cx, cy, z_bottom, sx, sy, sz, rot_deg, mat, col):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z = (v.co.z + 0.5) * sz
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (cx, cy, z_bottom)
    obj.rotation_euler = (0.0, 0.0, math.radians(rot_deg))
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj

def add_sloped_grading_pad(name, cx, cy, z_top, top_sx, top_sy, depth_m, slope_flare, rot_deg, pad_mat, col):
    """Creates a clean flat concrete/gravel pad atop a 2:1 sloped vegetated earthen embankment (no vertical cliffs!)."""
    bm = bmesh.new()
    hx, hy = top_sx * 0.5, top_sy * 0.5
    bx, by = hx + slope_flare, hy + slope_flare
    # Top 4 verts at z=0, bottom 4 verts at z=-depth_m
    t0 = bm.verts.new((-hx, -hy, 0.0))
    t1 = bm.verts.new(( hx, -hy, 0.0))
    t2 = bm.verts.new(( hx,  hy, 0.0))
    t3 = bm.verts.new((-hx,  hy, 0.0))
    b0 = bm.verts.new((-bx, -by, -depth_m))
    b1 = bm.verts.new(( bx, -by, -depth_m))
    b2 = bm.verts.new(( bx,  by, -depth_m))
    b3 = bm.verts.new((-bx,  by, -depth_m))
    # Top face (mat 0 = concrete/gravel)
    f_top = bm.faces.new((t0, t1, t2, t3))
    f_top.material_index = 0
    # 4 sloped earth embankment faces (mat 1 = grassy earth slope)
    for f_verts in [(b0, b1, t1, t0), (b1, b2, t2, t1), (b2, b3, t3, t2), (b3, b0, t0, t3)]:
        f = bm.faces.new(f_verts)
        f.material_index = 1
        f.smooth = False
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (cx, cy, z_top)
    obj.rotation_euler = (0.0, 0.0, math.radians(rot_deg))
    obj.data.materials.append(pad_mat)
    obj.data.materials.append(MAT_SLOPE_EARTH)
    link_obj(obj, col)
    return obj

def add_cylinder(name, cx, cy, z_bottom, radius, height, mat, col, segs=22):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius * 0.94, depth=height)
    for v in bm.verts:
        v.co.z += height * 0.5
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (cx, cy, z_bottom)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj

def build_ribbon(name, uv_pts, width_m, z_offset, mat, col):
    xy_pts = [uv_to_xy(u, v) for u, v in uv_pts]
    dense = []
    for i in range(len(xy_pts) - 1):
        p0 = Vector((xy_pts[i][0], xy_pts[i][1]))
        p1 = Vector((xy_pts[i + 1][0], xy_pts[i + 1][1]))
        steps = max(2, int((p1 - p0).length / 14.0))
        for s in range(steps):
            p = p0.lerp(p1, s / steps)
            dense.append((p.x, p.y))
    dense.append(xy_pts[-1])
    bm = bmesh.new()
    left_v, right_v = [], []
    for idx, (px, py) in enumerate(dense):
        if idx < len(dense) - 1:
            tx, ty = dense[idx + 1][0] - px, dense[idx + 1][1] - py
        else:
            tx, ty = px - dense[-2][0], py - dense[-2][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        xl, yl = px - nx * width_m * 0.5, py - ny * width_m * 0.5
        xr, yr = px + nx * width_m * 0.5, py + ny * width_m * 0.5
        left_v.append(bm.verts.new((xl, yl, get_elev_xy(xl, yl) + z_offset)))
        right_v.append(bm.verts.new((xr, yr, get_elev_xy(xr, yr) + z_offset)))
    for i in range(len(left_v) - 1):
        f = bm.faces.new((left_v[i], right_v[i], right_v[i + 1], left_v[i + 1]))
        f.smooth = True
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj

# ------------------------------------------------------------------------------
# 2. Internal Campus Access Roads (from Henderson Rd / Controlled Access Point)
# ------------------------------------------------------------------------------
build_ribbon("Road_MainSpine", [
    (0.320, 0.695), (0.405, 0.635), (0.468, 0.520), (0.515, 0.435), (0.565, 0.365), (0.635, 0.305)
], 12.0, 0.45, MAT_ASPHALT, COL_ROADS)
build_ribbon("Road_SouthLoop", [
    (0.468, 0.520), (0.545, 0.515), (0.655, 0.545), (0.765, 0.573)
], 10.0, 0.45, MAT_ASPHALT, COL_ROADS)

# ------------------------------------------------------------------------------
# 3. 14 Langan Two-Story Data Center Buildings (Detailed Architectural Massing)
#    Footprint: 168 m x 86 m (154,655 sf baseplate / 309,310 sf 2-story, 232 MW ea)
#    PLACEHOLDER HEIGHT: 45 ft (13.72 m) + rooftop chillers/AHU bays
# ------------------------------------------------------------------------------
DC_LEN = 168.0
DC_WID = 86.0
DC_H   = 45.0 * FT_TO_M  # 13.72 m PLACEHOLDER

DC_BUILDINGS = [
    ("DC_01", 0.500, 0.280, 43.0),
    ("DC_02", 0.528, 0.312, 43.0),
    ("DC_03", 0.556, 0.344, 43.0),
    ("DC_04", 0.548, 0.402, 43.0),
    ("DC_05", 0.576, 0.434, 43.0),
    ("DC_06", 0.604, 0.466, 43.0),
    ("DC_07", 0.556, 0.538, 16.0),
    ("DC_08", 0.608, 0.522, 16.0),
    ("DC_09", 0.568, 0.580, 16.0),
    ("DC_10", 0.620, 0.564, 16.0),
    ("DC_11", 0.695, 0.552, 0.0),
    ("DC_12", 0.748, 0.552, 0.0),
    ("DC_13", 0.695, 0.594, 0.0),
    ("DC_14", 0.748, 0.594, 0.0),
]

def build_detailed_dc(name, u, v, rot_deg):
    x, y = uv_to_xy(u, v)
    z_g = get_elev_m(u, v)
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    # Sloped vegetated grading apron + concrete pad
    add_sloped_grading_pad(name + "_Pad", x, y, z_g + 0.5, DC_LEN + 20.0, DC_WID + 20.0,
                           depth_m=28.0, slope_flare=34.0, rot_deg=rot_deg, pad_mat=MAT_PAD_CONC, col=COL_DC)

    z0 = z_g + 0.5
    # Main precast ribbed architectural shell
    add_box(name + "_Shell", x, y, z0, DC_LEN, DC_WID, DC_H, rot_deg, MAT_DC_WALL, COL_DC)
    # Recessed dark horizontal office/louver band along mid-height
    add_box(name + "_LouverBand", x, y, z0 + DC_H * 0.52, DC_LEN + 0.4, DC_WID + 0.4, 2.2, rot_deg, MAT_DC_LOUVER, COL_DC)
    # Crisp dark-navy upper parapet trim
    add_box(name + "_Parapet", x, y, z0 + DC_H - 1.5, DC_LEN + 1.0, DC_WID + 1.0, 1.8, rot_deg, MAT_DC_PARAPET, COL_DC)
    # Roof membrane
    add_box(name + "_Roof", x, y, z0 + DC_H + 0.1, DC_LEN - 2.4, DC_WID - 2.4, 0.35, rot_deg, MAT_DC_ROOF, COL_DC)

    # Detailed rooftop HVAC / chiller rows (8 individual modular units + circular fan shrouds per building!)
    bm_ch = bmesh.new()
    bm_fn = bmesh.new()
    n_units = 8
    pitch = (DC_LEN * 0.82) / n_units
    for k in range(n_units):
        lx = -DC_LEN * 0.41 + (k + 0.5) * pitch
        ly = DC_WID * 0.21
        wx = x + lx * ca - ly * sa
        wy = y + lx * sa + ly * ca
        wz = z0 + DC_H + 0.45
        # Chiller cabinet
        ret = bmesh.ops.create_cube(bm_ch, size=1.0)
        for vt in ret["verts"]:
            px = vt.co.x * (pitch * 0.72)
            py = vt.co.y * (DC_WID * 0.26)
            pz = (vt.co.z + 0.5) * 3.1
            vt.co.x = wx + px * ca - py * sa
            vt.co.y = wy + px * sa + py * ca
            vt.co.z = wz + pz
        # Dual cooling fan shrouds atop each chiller
        for foff in (-pitch * 0.18, pitch * 0.18):
            fx = wx + foff * ca
            fy = wy + foff * sa
            ret_f = bmesh.ops.create_cone(bm_fn, cap_ends=True, cap_tris=False, segments=10,
                                          radius1=2.1, radius2=2.1, depth=0.65)
            for vt in ret_f["verts"]:
                vt.co.x += fx
                vt.co.y += fy
                vt.co.z += wz + 3.4
    # Penthouse mechanical core on opposite side
    lx, ly = 0.0, -DC_WID * 0.24
    wx = x + lx * ca - ly * sa
    wy = y + lx * sa + ly * ca
    ret_p = bmesh.ops.create_cube(bm_ch, size=1.0)
    for vt in ret_p["verts"]:
        px = vt.co.x * (DC_LEN * 0.45)
        py = vt.co.y * 12.0
        pz = (vt.co.z + 0.5) * 2.4
        vt.co.x = wx + px * ca - py * sa
        vt.co.y = wy + px * sa + py * ca
        vt.co.z = z0 + DC_H + 0.45 + pz

    for sfx, bmm, mat in [("_Chillers", bm_ch, MAT_DC_CHILLER), ("_Fans", bm_fn, MAT_DC_FAN)]:
        m = bpy.data.meshes.new(name + sfx + "_Mesh")
        bmm.to_mesh(m)
        bmm.free()
        o = bpy.data.objects.new(name + sfx, m)
        o.data.materials.append(mat)
        link_obj(o, COL_DC)

for name, u, v, rot in DC_BUILDINGS:
    build_detailed_dc(name, u, v, rot)

# ------------------------------------------------------------------------------
# 4. Bloom Energy Double-Stack Fuel Cell Yards (~1,685 MW, ~52% of 3,248 MW)
#    Clean concrete/gravel pad + sloped earth apron + dark-steel curb (NO neon pink boxes!)
#    PLACEHOLDER HEIGHT: 14 ft (4.27 m) double-stack modular enclosures + switchgear skids
# ------------------------------------------------------------------------------
def build_bloom_yard(prefix, u_c, v_c, len_m, wid_m, rot_deg, n_rows, n_cols):
    x, y = uv_to_xy(u_c, v_c)
    z_g = get_elev_m(u_c, v_c)
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    # Sloped vegetated earth apron + clean gravel/concrete pad (completely fixes View 2 cliff!)
    add_sloped_grading_pad(prefix + "_Pad", x, y, z_g + 0.4, len_m + 18.0, wid_m + 18.0,
                           depth_m=32.0, slope_flare=46.0, rot_deg=rot_deg, pad_mat=MAT_GRAVEL_PAD, col=COL_BLOOM)

    # Tasteful dark-steel perimeter curb/fence rail
    for side in (-1, 1):
        ox = -sa * side * (wid_m * 0.5 + 7.5)
        oy =  ca * side * (wid_m * 0.5 + 7.5)
        add_box(f"{prefix}_CurbY{side}", x + ox, y + oy, z_g + 0.4, len_m + 16.0, 1.2, 1.8, rot_deg, MAT_BLOOM_CURB, COL_BLOOM)
    for side in (-1, 1):
        ox = ca * side * (len_m * 0.5 + 7.5)
        oy = sa * side * (len_m * 0.5 + 7.5)
        add_box(f"{prefix}_CurbX{side}", x + ox, y + oy, z_g + 0.4, 1.2, wid_m + 16.0, 1.8, rot_deg, MAT_BLOOM_CURB, COL_BLOOM)

    # Top-down subtle magenta outline visible ONLY in View 3 (COL_RINGS)
    for side in (-1, 1):
        ox = -sa * side * (wid_m * 0.5 + 8.5)
        oy =  ca * side * (wid_m * 0.5 + 8.5)
        add_box(f"{prefix}_MapOutlineY{side}", x + ox, y + oy, z_g + 0.8, len_m + 18.0, 3.2, 0.5, rot_deg, MAT_BLOOM_RING, COL_RINGS)
    for side in (-1, 1):
        ox = ca * side * (len_m * 0.5 + 8.5)
        oy = sa * side * (len_m * 0.5 + 8.5)
        add_box(f"{prefix}_MapOutlineX{side}", x + ox, y + oy, z_g + 0.8, 3.2, wid_m + 18.0, 0.5, rot_deg, MAT_BLOOM_RING, COL_RINGS)

    # Double-stack Bloom Energy fuel cell modular rows + dark vent bands
    unit_h = 14.0 * FT_TO_M  # 4.27 m PLACEHOLDER
    row_pitch = wid_m / max(n_rows, 1)
    col_pitch = len_m / max(n_cols, 1)
    bm_u = bmesh.new()
    bm_v = bmesh.new()
    z_pad = z_g + 0.45
    for r in range(n_rows):
        ly = -wid_m * 0.5 + (r + 0.5) * row_pitch
        for c in range(n_cols):
            lx = -len_m * 0.5 + (c + 0.5) * col_pitch
            wx = x + lx * ca - ly * sa
            wy = y + lx * sa + ly * ca
            ux = col_pitch * 0.78
            uy = row_pitch * 0.52
            ret = bmesh.ops.create_cube(bm_u, size=1.0)
            for vt in ret["verts"]:
                px, py, pz = vt.co.x * ux, vt.co.y * uy, (vt.co.z + 0.5) * unit_h
                vt.co.x = wx + px * ca - py * sa
                vt.co.y = wy + px * sa + py * ca
                vt.co.z = z_pad + pz
            # Dark mid-seam / vent louver strip separating lower & upper Bloom stack
            ret2 = bmesh.ops.create_cube(bm_v, size=1.0)
            for vt in ret2["verts"]:
                px, py, pz = vt.co.x * (ux + 0.15), vt.co.y * (uy + 0.15), (vt.co.z + 0.5) * 0.55
                vt.co.x = wx + px * ca - py * sa
                vt.co.y = wy + px * sa + py * ca
                vt.co.z = z_pad + unit_h * 0.48 + pz

    for sfx, bmm, mat in [("_Units", bm_u, MAT_BLOOM_BODY), ("_Vents", bm_v, MAT_BLOOM_VENT)]:
        m = bpy.data.meshes.new(prefix + sfx + "_Mesh")
        bmm.to_mesh(m)
        bmm.free()
        o = bpy.data.objects.new(prefix + sfx, m)
        o.data.materials.append(mat)
        link_obj(o, COL_BLOOM)

    # Switchgear / inverter skids along eastern service edge
    for k in range(4):
        lx = -len_m * 0.36 + k * (len_m * 0.24)
        ly = wid_m * 0.5 + 3.2
        wx = x + lx * ca - ly * sa
        wy = y + lx * sa + ly * ca
        add_box(f"{prefix}_Switchgear_{k+1}", wx, wy, z_pad, 16.0, 5.5, 4.0, rot_deg, MAT_SWITCHGEAR, COL_BLOOM)

build_bloom_yard("Bloom_North_1005MW", 0.448, 0.390, 330.0, 185.0, 43.0, n_rows=10, n_cols=12)
build_bloom_yard("Bloom_South_680MW",  0.446, 0.555, 260.0, 155.0, 28.0, n_rows=8,  n_cols=10)

# ------------------------------------------------------------------------------
# 5. Natural Gas Turbines / Enclosed Engines Power Generation (~50%)
#    PLACEHOLDER HEIGHTS: 65 ft (19.8 m) acoustic halls, 110 ft (33.5 m) stacks
# ------------------------------------------------------------------------------
def build_turbine_complex(prefix, u_c, v_c, pad_l, pad_w, rot_deg, n_units):
    x, y = uv_to_xy(u_c, v_c)
    z_g = get_elev_m(u_c, v_c)
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    add_sloped_grading_pad(prefix + "_Pad", x, y, z_g + 0.5, pad_l, pad_w,
                           depth_m=34.0, slope_flare=44.0, rot_deg=rot_deg, pad_mat=MAT_PAD_CONC, col=COL_TURBINE)

    # Top-down map outline only (COL_RINGS)
    for side in (-1, 1):
        ox = -sa * side * (pad_w * 0.5 - 1.5)
        oy =  ca * side * (pad_w * 0.5 - 1.5)
        add_box(f"{prefix}_MapEdgeY{side}", x + ox, y + oy, z_g + 0.9, pad_l, 3.5, 0.5, rot_deg, MAT_TURB_RING, COL_RINGS)

    hall_h  = 65.0 * FT_TO_M   # 19.81 m PLACEHOLDER
    stack_h = 110.0 * FT_TO_M  # 33.53 m PLACEHOLDER
    spacing = (pad_l * 0.82) / max(n_units, 1)
    z_pad = z_g + 0.55

    for k in range(n_units):
        lx = -pad_l * 0.41 + (k + 0.5) * spacing
        wx = x + lx * ca
        wy = y + lx * sa
        hsx = spacing * 0.70
        hsy = pad_w * 0.44
        # Ribbed acoustic turbine hall
        add_box(f"{prefix}_Hall_{k+1}", wx, wy, z_pad, hsx, hsy, hall_h, rot_deg, MAT_TURB_HALL, COL_TURBINE)
        add_box(f"{prefix}_Roof_{k+1}", wx, wy, z_pad + hall_h, hsx - 1.5, hsy - 1.5, 0.8, rot_deg, MAT_TURB_ROOF, COL_TURBINE)
        # Dark acoustic intake louver strip
        add_box(f"{prefix}_Intake_{k+1}", wx, wy, z_pad + hall_h * 0.55, hsx + 0.5, hsy + 0.5, 3.4, rot_deg, MAT_DC_LOUVER, COL_TURBINE)
        # Substation transformer skid on front side
        tx = wx + sa * (hsy * 0.65)
        ty = wy - ca * (hsy * 0.65)
        add_box(f"{prefix}_Xfmr_{k+1}", tx, ty, z_pad, hsx * 0.42, 12.0, 6.5, rot_deg, MAT_SWITCHGEAR, COL_TURBINE)
        # Dual brushed-steel exhaust stacks with structural collars & aviation red band
        for s_off in (-spacing * 0.16, spacing * 0.16):
            sx = wx + s_off * ca - (pad_w * 0.28) * sa
            sy = wy + s_off * sa + (pad_w * 0.28) * ca
            add_cylinder(f"{prefix}_Stack_{k+1}_{s_off:.0f}", sx, sy, z_pad, 3.1, stack_h, MAT_TURB_STACK, COL_TURBINE)
            add_cylinder(f"{prefix}_Band_{k+1}_{s_off:.0f}",  sx, sy, z_pad + stack_h * 0.84, 3.18, 2.8, MAT_STACK_BAND, COL_TURBINE)

build_turbine_complex("PowerGen_NE_EnclosedEngines", 0.660, 0.285, 760.0, 285.0, -48.0, n_units=5)
build_turbine_complex("PowerGen_Central_10ac",       0.502, 0.478, 170.0, 125.0,  43.0, n_units=2)

# Deed Restricted Site / Former Demolition Debris Landfill
lx, ly = uv_to_xy(0.678, 0.488)
lz = get_elev_m(0.678, 0.488)
add_sloped_grading_pad("DeedRestricted_Landfill_Zone", lx, ly, lz + 0.3, 150.0, 125.0,
                       depth_m=12.0, slope_flare=18.0, rot_deg=-18.0, pad_mat=MAT_LANDFILL, col=COL_LANDFILL)

# ------------------------------------------------------------------------------
# 6. Proposed 10-ft High, +/- 100-ft Wide Landscaped Berm + Organic Multi-Species Trees
# ------------------------------------------------------------------------------
BERM_UV_PTS = [
    (0.365, 0.285), (0.382, 0.355), (0.394, 0.425),
    (0.400, 0.495), (0.396, 0.565), (0.385, 0.630), (0.368, 0.680),
]

def add_organic_tree(bm_trunks, bm_fol_list, wx, wy, wz, height_m, is_pine, rng):
    # Brown trunk
    r_tr = height_m * 0.045
    ret_t = bmesh.ops.create_cone(bm_trunks, cap_ends=True, cap_tris=False, segments=6,
                                  radius1=r_tr * 1.3, radius2=r_tr * 0.6, depth=height_m * 0.42)
    for v in ret_t["verts"]:
        v.co.x += wx
        v.co.y += wy
        v.co.z += wz + height_m * 0.21

    if is_pine:
        bm_f = bm_fol_list[0]  # Deep pine green
        # 3-tiered layered evergreen spruce boughs
        tiers = [(0.30, 0.46, 0.34), (0.54, 0.38, 0.27), (0.76, 0.32, 0.19)]
        for zf, hf, rf in tiers:
            ret = bmesh.ops.create_cone(bm_f, cap_ends=True, cap_tris=False, segments=9,
                                        radius1=height_m * rf * rng.uniform(0.88, 1.15),
                                        radius2=height_m * rf * 0.12,
                                        depth=height_m * hf)
            for v in ret["verts"]:
                v.co.x += wx + rng.uniform(-0.25, 0.25)
                v.co.y += wy + rng.uniform(-0.25, 0.25)
                v.co.z += wz + height_m * zf
    else:
        bm_f = bm_fol_list[rng.randint(1, len(bm_fol_list) - 1)]
        # Organic multi-lobe deciduous oak/maple crown (4-5 overlapping puffs)
        n_puffs = rng.randint(4, 5)
        base_r = height_m * rng.uniform(0.24, 0.31)
        for p in range(n_puffs):
            ang = 2.0 * math.pi * p / n_puffs + rng.uniform(-0.4, 0.4)
            dist = 0.0 if p == 0 else base_r * rng.uniform(0.45, 0.85)
            pr = base_r * (1.05 if p == 0 else rng.uniform(0.68, 0.92))
            pz = wz + height_m * (0.68 if p == 0 else rng.uniform(0.54, 0.78))
            ret = bmesh.ops.create_icosphere(bm_f, subdivisions=2, radius=pr)
            for v in ret["verts"]:
                # Slight organic squash & jitter
                v.co.x += wx + math.cos(ang) * dist
                v.co.y += wy + math.sin(ang) * dist
                v.co.z = pz + v.co.z * rng.uniform(0.75, 0.95)

def build_berm_and_organic_trees():
    xy_pts = [uv_to_xy(u, v) for u, v in BERM_UV_PTS]
    dense = []
    for i in range(len(xy_pts) - 1):
        p0 = Vector((xy_pts[i][0], xy_pts[i][1]))
        p1 = Vector((xy_pts[i + 1][0], xy_pts[i + 1][1]))
        steps = max(2, int((p1 - p0).length / 12.0))
        for s in range(steps):
            p = p0.lerp(p1, s / steps)
            dense.append((p.x, p.y))
    dense.append(xy_pts[-1])

    berm_h     = 10.0 * FT_TO_M  # 3.048 m (EXACT LANGAN SPEC)
    half_base  = 50.0 * FT_TO_M  # 15.24 m (+/- 100 ft wide, EXACT LANGAN SPEC)
    half_crest = 12.0 * FT_TO_M

    bm = bmesh.new()
    rings = []
    for idx, (px, py) in enumerate(dense):
        if idx == 0:
            tx, ty = dense[1][0] - px, dense[1][1] - py
        elif idx == len(dense) - 1:
            tx, ty = px - dense[-2][0], py - dense[-2][1]
        else:
            tx, ty = dense[idx + 1][0] - dense[idx - 1][0], dense[idx + 1][1] - dense[idx - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        profile = [(-half_base, -2.0), (-half_crest, berm_h), (half_crest, berm_h), (half_base, -2.0)]
        rings.append([bm.verts.new((px + nx * off, py + ny * off, get_elev_xy(px + nx * off, py + ny * off) + dz)) for off, dz in profile])
    for i in range(len(rings) - 1):
        for k in range(3):
            f = bm.faces.new((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]))
            f.smooth = True

    mesh = bpy.data.meshes.new("Langan_10ft_Berm_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Langan_10ft_High_100ft_Wide_Berm", mesh)
    obj.data.materials.append(MAT_BERM_GRASS)
    link_obj(obj, COL_BERM)

    # Organic multi-species trees along berm + naturalistic woodland groves along western residential ridge!
    rng = random.Random(101)
    bm_trunks = bmesh.new()
    bm_fol = [bmesh.new() for _ in MAT_FOLIAGE]

    # A. Dense staggered multi-species tree screening along the 10-ft berm
    for idx, (px, py) in enumerate(dense):
        if idx < len(dense) - 1:
            tx, ty = dense[idx + 1][0] - px, dense[idx + 1][1] - py
        else:
            tx, ty = px - dense[-2][0], py - dense[-2][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        for lateral in (-11.0, -4.0, 3.5, 10.5):
            if rng.random() < 0.28:
                continue
            wx = px + nx * (lateral + rng.uniform(-2.2, 2.2)) + rng.uniform(-3.5, 3.5)
            wy = py + ny * (lateral + rng.uniform(-2.2, 2.2)) + rng.uniform(-3.5, 3.5)
            wz = get_elev_xy(wx, wy) + berm_h * (0.95 if abs(lateral) < 5.0 else 0.45)
            h_tree = rng.uniform(7.6, 10.4)  # 25-34 ft PLACEHOLDER
            add_organic_tree(bm_trunks, bm_fol, wx, wy, wz, h_tree, rng.random() < 0.48, rng)

    # B. Naturalistic wooded ridge & neighborhood trees in View 2 foreground (western slope between homes & berm)
    for _ in range(160):
        u = rng.uniform(0.285, 0.375)
        v = rng.uniform(0.320, 0.560)
        wx, wy = uv_to_xy(u, v)
        # Keep clear right in front of View 2 camera lens (u=0.300, v=0.375)
        cam2_x, cam2_y = uv_to_xy(0.300, 0.375)
        if math.hypot(wx - cam2_x, wy - cam2_y) < 35.0:
            continue
        wz = get_elev_xy(wx, wy)
        h_tree = rng.uniform(8.5, 13.5)
        add_organic_tree(bm_trunks, bm_fol, wx, wy, wz, h_tree, rng.random() < 0.32, rng)

    m_tr = bpy.data.meshes.new("Organic_Trees_Trunks_Mesh")
    bm_trunks.to_mesh(m_tr)
    bm_trunks.free()
    o_tr = bpy.data.objects.new("Organic_Trees_Trunks", m_tr)
    o_tr.data.materials.append(MAT_TRUNK)
    link_obj(o_tr, COL_BERM)

    for idx, (bmm, mat) in enumerate(zip(bm_fol, MAT_FOLIAGE)):
        m = bpy.data.meshes.new(f"Organic_Trees_Canopy_{idx}_Mesh")
        bmm.to_mesh(m)
        bmm.free()
        o = bpy.data.objects.new(f"Organic_Trees_Canopy_{idx}", m)
        o.data.materials.append(mat)
        link_obj(o, COL_BERM)

build_berm_and_organic_trees()

# ------------------------------------------------------------------------------
# 7. Real OSM Residential Homes (Architectural Siding, Shingle Roofs & Windows)
# ------------------------------------------------------------------------------
def build_nearby_homes():
    rng = random.Random(77)
    bm_walls = [bmesh.new() for _ in MAT_HOME_WALLS]
    bm_roof  = bmesh.new()
    bm_win   = bmesh.new()
    count = 0

    for b in OSM_BLDGS:
        u, v = b["u"], b["v"]
        in_west  = (0.14 <= u <= 0.36 and 0.24 <= v <= 0.68)
        in_south = (0.33 <= u <= 0.46 and 0.72 <= v <= 0.94)
        if not (in_west or in_south):
            continue
        x, y = uv_to_xy(u, v)
        z = get_elev_m(u, v)
        w_idx = rng.randint(0, len(bm_walls) - 1)
        sx = rng.uniform(11.0, 14.5)
        sy = rng.uniform(8.5, 11.0)
        sh = rng.uniform(5.8, 7.2)
        rot = rng.uniform(-0.35, 0.35)
        ca, sa = math.cos(rot), math.sin(rot)

        # House body seated cleanly into slope
        ret = bmesh.ops.create_cube(bm_walls[w_idx], size=1.0)
        for vt in ret["verts"]:
            px, py = vt.co.x * sx, vt.co.y * sy
            vt.co.x = x + px * ca - py * sa
            vt.co.y = y + px * sa + py * ca
            vt.co.z = z - 3.0 + (vt.co.z + 0.5) * (sh + 3.0)

        # Architectural dark shingle pitched roof with eaves overhang
        ret_r = bmesh.ops.create_cone(bm_roof, cap_ends=True, cap_tris=False, segments=4,
                                      radius1=math.hypot(sx, sy) * 0.56, radius2=0.35, depth=3.4)
        for vt in ret_r["verts"]:
            # Align square pyramid with house axes
            rx = (vt.co.x - vt.co.y) * 0.7071 * (sx / max(sx, sy) + 0.12)
            ry = (vt.co.x + vt.co.y) * 0.7071 * (sy / max(sx, sy) + 0.12)
            vt.co.x = x + rx * ca - ry * sa
            vt.co.y = y + rx * sa + ry * ca
            vt.co.z = z + sh + (vt.co.z + 1.7)

        # Subtle dark window bands on upper/lower stories for foreground western homes
        if 0.25 <= u <= 0.35 and 0.30 <= v <= 0.55:
            ret_w = bmesh.ops.create_cube(bm_win, size=1.0)
            for vt in ret_w["verts"]:
                px, py = vt.co.x * (sx * 0.65), vt.co.y * (sy + 0.15)
                vt.co.x = x + px * ca - py * sa
                vt.co.y = y + px * sa + py * ca
                vt.co.z = z + sh * 0.62 + vt.co.z * 1.3
        count += 1

    for idx, (bmm, mat) in enumerate(zip(bm_walls, MAT_HOME_WALLS)):
        m = bpy.data.meshes.new(f"OSM_Homes_Wall_{idx}_Mesh")
        bmm.to_mesh(m)
        bmm.free()
        o = bpy.data.objects.new(f"OSM_Homes_Wall_{idx}", m)
        o.data.materials.append(mat)
        link_obj(o, COL_HOMES)

    for name, bmm, mat in [("OSM_Homes_Roofs", bm_roof, MAT_HOME_ROOF), ("OSM_Homes_Windows", bm_win, MAT_HOME_WIN)]:
        m = bpy.data.meshes.new(name + "_Mesh")
        bmm.to_mesh(m)
        bmm.free()
        o = bpy.data.objects.new(name, m)
        o.data.materials.append(mat)
        link_obj(o, COL_HOMES)

    print(f"Built {count} detailed OSM residential homes")

build_nearby_homes()

# ------------------------------------------------------------------------------
# 8. Illustrative Noise-Dissipation & Setback Overlays (View 3 Top-Down Only)
# ------------------------------------------------------------------------------
def build_terrain_ring(name, center_u, center_v, radius_ft, width_m, mat, segs=180):
    cx, cy = uv_to_xy(center_u, center_v)
    r_m = radius_ft * FT_TO_M
    bm = bmesh.new()
    inner_v, outer_v = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        ca, sa = math.cos(ang), math.sin(ang)
        xi, yi = cx + (r_m - width_m * 0.5) * ca, cy + (r_m - width_m * 0.5) * sa
        xo, yo = cx + (r_m + width_m * 0.5) * ca, cy + (r_m + width_m * 0.5) * sa
        inner_v.append(bm.verts.new((xi, yi, get_elev_xy(xi, yi) + 2.8)))
        outer_v.append(bm.verts.new((xo, yo, get_elev_xy(xo, yo) + 2.8)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((inner_v[k], outer_v[k], outer_v[kn], inner_v[kn]))
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, COL_RINGS)

RING_CENTER_U, RING_CENTER_V = 0.455, 0.455
build_terrain_ring("Ring_100ft_Setback",    RING_CENTER_U, RING_CENTER_V,  100.0, 5.0, MAT_RING_100)
build_terrain_ring("Ring_250ft_Zone",       RING_CENTER_U, RING_CENTER_V,  250.0, 6.0, MAT_RING_250)
build_terrain_ring("Ring_500ft_Zone",       RING_CENTER_U, RING_CENTER_V,  500.0, 7.5, MAT_RING_500)
build_terrain_ring("Ring_1000ft_NoiseMax",  RING_CENTER_U, RING_CENTER_V, 1000.0, 9.5, MAT_RING_1000)
build_terrain_ring("Ring_1500ft_LanganBuf", RING_CENTER_U, RING_CENTER_V, 1500.0, 8.5, MAT_RING_1500)

build_ribbon("Western_100ft_Property_Setback", [
    (0.355, 0.270), (0.335, 0.360), (0.305, 0.445), (0.255, 0.535), (0.265, 0.625), (0.330, 0.720)
], 6.5, 2.5, MAT_RING_100, COL_RINGS)

# ------------------------------------------------------------------------------
# 9. Cameras & High-Quality 2K QHD Rendering
# ------------------------------------------------------------------------------
def make_camera(name, loc_xyz, target_xyz, lens_mm=34.0, ortho=False, ortho_scale=3100.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.clip_start = 1.0
    cam_data.clip_end = 15000.0
    if ortho:
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = ortho_scale
    cam = bpy.data.objects.new(name, cam_data)
    cam.location = Vector(loc_xyz)
    direction = Vector(target_xyz) - Vector(loc_xyz)
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    link_obj(cam, COL_CAMS)
    return cam

cx_site, cy_site = uv_to_xy(0.56, 0.44)
cz_site = get_elev_m(0.56, 0.44)

# Cam 1: Aerial Isometric Overview (cinematic SW drone angle catching reflective river & golden-hour hills)
c1_x, c1_y = uv_to_xy(0.16, 0.86)
cam1 = make_camera("Cam_01_Aerial_Overview",
                   (c1_x, c1_y, cz_site + 790.0),
                   (cx_site + 55.0, cy_site + 15.0, cz_site),
                   lens_mm=36.0)

# Cam 2: Nearest Home Sightline (wooded western residential ridge looking ESE over 10-ft berm & trees)
c2_x, c2_y = uv_to_xy(0.298, 0.376)
c2_z = get_elev_m(0.298, 0.376)
t2_x, t2_y = uv_to_xy(0.525, 0.440)
t2_z = get_elev_m(0.525, 0.440)
cam2 = make_camera("Cam_02_Nearest_Home_Sightline",
                   (c2_x, c2_y, c2_z + 10.5),
                   (t2_x, t2_y, t2_z + 9.0),
                   lens_mm=32.0)

# Cam 3: Georeferenced Top-Down Orthographic Map View (crisp, zero haze)
c3_x, c3_y = uv_to_xy(0.51, 0.47)
cam3 = make_camera("Cam_03_Noise_Contours_TopDown",
                   (c3_x, c3_y, cz_site + 2600.0),
                   (c3_x, c3_y, cz_site),
                   ortho=True, ortho_scale=3100.0)

# Cam 4: Power & Berm Architectural Close-Up (Bloom 50% vs Gas Turbines 50% & 10-ft berm)
c4_x, c4_y = uv_to_xy(0.31, 0.64)
c4_z = get_elev_m(0.31, 0.64)
t4_x, t4_y = uv_to_xy(0.55, 0.39)
t4_z = get_elev_m(0.55, 0.39)
cam4 = make_camera("Cam_04_Power_and_Berm_Closeup",
                   (c4_x, c4_y, c4_z + 295.0),
                   (t4_x, t4_y, t4_z + 8.0),
                   lens_mm=38.0)

blend_path = os.path.join(BASE_DIR, "elizabeth_twp_datacenter.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("Saved HQ Blend file:", blend_path)

renders = [
    ("raw_01_aerial_overview_hq.png",        cam1, False, 0.22),
    ("raw_02_nearest_home_sightline_hq.png", cam2, False, 0.16),
    ("raw_03_noise_contours_topdown_hq.png", cam3, True,  0.00),
    ("raw_04_power_and_berm_closeup_hq.png", cam4, False, 0.18),
]

for fname, cam, show_rings, haze_fac in renders:
    COL_RINGS.hide_render = not show_rings
    c_mul.inputs[1].default_value = haze_fac
    scene.camera = cam
    out_path = os.path.join(RENDER_DIR, fname)
    scene.render.filepath = out_path
    print(f"Rendering HQ 2K {fname} (rings={show_rings}, haze={haze_fac})...")
    bpy.ops.render.render(write_still=True)
    print(f"Done: {out_path}")

COL_RINGS.hide_render = False
c_mul.inputs[1].default_value = 0.20
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("ALL HQ 2K RENDERS COMPLETE")
