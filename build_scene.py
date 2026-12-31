import bpy
import bmesh
import json
import math
import os
import random
import sys
import time
import numpy as np
from mathutils import Vector, Matrix, Euler

# ==============================================================================
# Elizabeth Township (Henderson Road / Fiore Property) Photorealistic 4K 3D Scene
# 4K UHD (3840x2160) | Cycles Apple Silicon Metal GPU + MetalRT Hardware RT
# (Automatic CPU + OpenImageDenoise fallback on non-GPU hosts)
#
# Sources:
#   - USGS 3DEP Elevation DEM (float32, EPSG:3857, smoothly civil-graded)
#   - ESRI World Imagery 4K Satellite Tile (4096x2909, EPSG:3857)
#   - OpenStreetMap residential footprints (western, southern, Oak Drive, and north-bank homes)
#   - Langan Dec 21/22, 2026 Henderson Road Data Center Concept Plan (14 bldgs)
#
# CLI usage (optional flags after `--`):
#   blender -b -P build_scene.py
#   blender -b -P build_scene.py -- --samples 128 --res 3840x2160 --views 1,2,3,4
# ==============================================================================

# Portable workspace paths (works identically on macOS M3 Pro & Linux)
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
GIS_DIR    = os.path.join(BASE_DIR, "gis")
RENDER_DIR = os.path.join(BASE_DIR, "renders")
EXPORT_DIR = os.path.join(BASE_DIR, "exports")
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

# ------------------------------------------------------------------------------
# Verified Langan Concept Specs & Placeholder Parameters (Swap when CAD arrives)
# ------------------------------------------------------------------------------
FT_TO_M = 0.3048

# PLACEHOLDER HEIGHTS (keep labeled until Langan provides final CAD/survey data)
DC_LEN_M            = 168.0                 # 154,655 sf baseplate / 309,310 sf 2-story
DC_WID_M            = 86.0
DC_HEIGHT_M         = 65.0 * FT_TO_M        # 65 ft confirmed by Tim Hendricks, Dec 28 2026
# Fuel cells follow the Langan Dec 21/22 sketch Zach re-sent on Dec 28: "DOUBLE STACK FUEL CELLS".
# Bloom's Feb 2026 Energy Server 6.5 sheet lists one server at 29'5" x 4'4" x 8'2". The 2024 sheet
# also lists the stacked-ready server at 34'2" x 4'6" x 9'3". The 9'3" figure is one stacked-ready
# server, not a published two-high elevation. The model shows two of those servers one above the
# other, about 18.5 ft. Row spacing is a PLACEHOLDER. Tim Hendricks proposed 3-high stacking on
# Dec 28; the sketch Zach sent was not revised.
BLOOM_LEVELS        = 3   # Dec 29, 2026: Tim Hendricks directed 3-high stacking (Dec 28), superseding the Langan double-stack label
BLOOM_SERVER_KW     = 325.0
BLOOM_UNIT_LEN_M    = (34.0 + 2.0 / 12.0) * FT_TO_M
BLOOM_UNIT_WID_M    = 4.5 * FT_TO_M
BLOOM_LEVEL_H_M     = 9.25 * FT_TO_M
BLOOM_MODULES       = 8
BLOOM_YARD_MW       = {
    "Bloom_North_1005MW": 1005.0,
    "Bloom_South_680MW": 680.0,
    # Option 2 yards (concept sketch page 2), added Dec 30, 2026
    "Bloom_North_832MW": 832.0,
    "Bloom_South_554MW": 554.0,
    "Bloom_Southeast_324MW": 324.0,
}
# Gas engines: Caterpillar G3520K packages from the Cleveland Brothers note Tim forwarded
# (2.5 MW, enclosure about 504 in x 148 in, 12 ft side clearance). Tim proposed 3 levels in buildings.
# Hall height and stack height were not provided; 18 ft per level and stacks 12 ft above the roof are PLACEHOLDERS.
ENGINE_LEVELS       = 3
ENGINE_LEVEL_H_M    = 18.0 * FT_TO_M
ENGINE_HALL_H_M     = ENGINE_LEVELS * ENGINE_LEVEL_H_M
ENGINE_STACK_H_M    = ENGINE_HALL_H_M + 12.0 * FT_TO_M
# About 860 ft. The traced northeast yard spans roughly 764 ft to 964 ft on the USGS DEM.
HALL_MIN_ELEV_FT    = 860.0
GENSET_MW           = 2.5
GENSET_LEN_M        = (504.0 / 12.0) * FT_TO_M
GENSET_WID_M        = (148.0 / 12.0) * FT_TO_M
GENSET_CLEAR_M      = 12.0 * FT_TO_M
CAMPUS_MW           = 14 * 232.0
BERM_HEIGHT_M       = 20.0 * FT_TO_M        # 20 ft, raised from Langan 10 ft at Tim Hendricks's request (Dec 30, 2026)
BERM_HALF_BASE_M    = 50.0 * FT_TO_M        # +/- 100 ft wide EXACT LANGAN SPEC
BERM_HALF_CREST_M   = 11.0 * FT_TO_M
BERM_TREE_MIN_H_M   = 25.0 * FT_TO_M        # 25-34 ft PLACEHOLDER screening trees
BERM_TREE_MAX_H_M   = 34.0 * FT_TO_M

# Parse optional CLI arguments after `--`
def parse_cli_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {
        "samples": None,          # Auto: 128 on Metal/GPU, 64 on CPU fallback
        "res_x": 3840,
        "res_y": 2160,
        "views": [1, 2, 3, 4],
        "skip_render": False,
        "skip_export": False,
    }
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--samples" and i + 1 < len(argv):
            opts["samples"] = int(argv[i + 1]); i += 2
        elif a == "--res" and i + 1 < len(argv):
            w, h = argv[i + 1].lower().split("x")
            opts["res_x"], opts["res_y"] = int(w), int(h); i += 2
        elif a == "--views" and i + 1 < len(argv):
            opts["views"] = [int(x.strip()) for x in argv[i + 1].split(",") if x.strip()]; i += 2
        elif a == "--skip-render":
            opts["skip_render"] = True; i += 1
        elif a == "--skip-export":
            opts["skip_export"] = True; i += 1
        else:
            i += 1
    return opts

CLI = parse_cli_args()

def modeled_home(u, v):
    """Neighborhoods shown in the community model, data center side of the
    Youghiogheny River only (Dec 30, 2026 direction). The old north box
    (Railroad Street Rear, South Versailles Township) is across the river
    and is no longer modeled or featured."""
    in_west = 0.14 <= u <= 0.42 and 0.24 <= v <= 0.68
    in_south = 0.33 <= u <= 0.46 and 0.72 <= v <= 0.94
    return in_west or in_south

# ------------------------------------------------------------------------------
# Load USGS 3DEP DEM, Site Metadata, and OSM Residential Buildings
# ------------------------------------------------------------------------------
with open(os.path.join(GIS_DIR, "site_meta.json")) as f:
    META = json.load(f)

DEM_RAW = np.load(os.path.join(GIS_DIR, "dem_elev_m.npy")).astype(np.float32)

def smooth_dem(arr, passes=2):
    """Gentle separable Gaussian smoothing to remove DEM stair-stepping while preserving hills."""
    out = arr.copy()
    k = np.array([0.2, 0.6, 0.2], dtype=np.float32)
    for _ in range(passes):
        p = np.pad(out, ((0, 0), (1, 1)), mode='edge')
        out = k[0] * p[:, :-2] + k[1] * p[:, 1:-1] + k[2] * p[:, 2:]
        p = np.pad(out, ((1, 1), (0, 0)), mode='edge')
        out = k[0] * p[:-2, :] + k[1] * p[1:-1, :] + k[2] * p[2:, :]
    return out

DEM_NATURAL = smooth_dem(DEM_RAW, passes=2)

with open(os.path.join(GIS_DIR, "osm_buildings.json")) as f:
    OSM_BLDGS = json.load(f)

WIDTH_M  = float(META["width_m"])
HEIGHT_M = float(META["height_m"])
DEM_H, DEM_W = DEM_NATURAL.shape
Z_BASE   = float(np.nanmin(DEM_RAW))  # ~220.76 m (Youghiogheny River base)

def uv_to_xy(u, v):
    return (u - 0.5) * WIDTH_M, (0.5 - v) * HEIGHT_M

def xy_to_uv(x, y):
    return x / WIDTH_M + 0.5, 0.5 - y / HEIGHT_M

def sample_dem_grid(grid, u, v):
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
    z = (float(grid[y0, x0]) * (1 - dx) * (1 - dy) +
         float(grid[y0, x1]) * dx * (1 - dy) +
         float(grid[y1, x0]) * (1 - dx) * dy +
         float(grid[y1, x1]) * dx * dy)
    return z - Z_BASE

def get_natural_elev_xy(x, y):
    u, v = xy_to_uv(x, y)
    return sample_dem_grid(DEM_NATURAL, u, v)

def get_water_z_uv(u, v):
    # Gentle downstream gradient toward NW horseshoe exit
    return 2.05 + 1.40 * (0.55 * u + 0.45 * v)

# ------------------------------------------------------------------------------
# Site Layout Definitions (Langan Dec 21/22 Concept Plan)
# Coordinates come from gis/langan_layout.json, traced from concept-sketch page 1.
# ------------------------------------------------------------------------------
with open(os.path.join(GIS_DIR, os.environ.get("HENDERSON_LAYOUT", "langan_layout.json"))) as f:
    LANGAN = json.load(f)

DC_BUILDINGS = [
    (dc["name"], dc["u"], dc["v"], dc["rot"]) for dc in LANGAN["dc"]
]
DC_PAD_SIZE = {
    dc["name"]: (dc["pad_l"], dc["pad_w"]) for dc in LANGAN["dc"]
}

# View 2 looks from 26 Oak Drive, Buena Vista (Oak Drive neighborhood,
# Elizabeth Township), the closest home to a data center wall on the data
# center side of the Youghiogheny River. Measured 1,807 ft from that house
# footprint to the DC_10 wall. The previous viewpoint, 101 Railroad Street
# Rear (1,566 ft to DC_02), is across the river in South Versailles Township
# and was removed Dec 30, 2026 per the river-side homes rule.
VIEW2_CAM_U, VIEW2_CAM_V = 0.39883, 0.55444
VIEW2_TGT_U, VIEW2_TGT_V = 0.56297, 0.53219
# Option 2 override (Dec 30, 2026): runners set HENDERSON_VIEW2_CAM="u,v" and
# HENDERSON_VIEW2_TGT="u,v" (Rischitelli parcel on Lexington Dr -> DC_03).
if os.environ.get("HENDERSON_VIEW2_CAM"):
    VIEW2_CAM_U, VIEW2_CAM_V = (float(x) for x in os.environ["HENDERSON_VIEW2_CAM"].split(","))
if os.environ.get("HENDERSON_VIEW2_TGT"):
    VIEW2_TGT_U, VIEW2_TGT_V = (float(x) for x in os.environ["HENDERSON_VIEW2_TGT"].split(","))

BLOOM_YARDS = [
    (b["name"], [tuple(pt) for pt in b["yard_uv"]], b["rot"], tuple(b["unit_pitch_m"]))
    for b in LANGAN["bloom"]
]

# Central power building and the NE engine yard are both traced from the sketch.
# Halls are placed later, inside those traced areas and clear of the campus roads.
_ENGINE = LANGAN["engine"]
_POWER = LANGAN["power"]
ENGINE_YARD_UV = [tuple(pt) for pt in _ENGINE["yard_uv"]]
CENTRAL_POWER = {
    "name": "PowerGen_Central_10ac",
    "u": _POWER["u"], "v": _POWER["v"],
    "len_m": _POWER["len_m"], "wid_m": _POWER["wid_m"], "rot": _POWER["rot"],
}

_LANDFILL = LANGAN["landfill"]
LANDFILL_SPEC = (
    "DeedRestricted_Landfill_Zone",
    _LANDFILL["u"], _LANDFILL["v"], _LANDFILL["len_m"], _LANDFILL["wid_m"], _LANDFILL["rot"],
)

BERM_UV_PTS = [tuple(pt) for pt in LANGAN["berm_uv"]]
PROPERTY_LINE_UV = [tuple(pt) for pt in LANGAN["property_line_uv"]]

ROAD_SPECS = [
    (road["name"], [tuple(pt) for pt in road["uv"]], road["width_m"])
    for road in LANGAN["roads"]
]

# ------------------------------------------------------------------------------
# Civil Cut/Fill Terrain Grading (Eliminates ALL Sharp Grading Cutoffs!)
# ------------------------------------------------------------------------------
def compute_balanced_pad_z(cx, cy, sx, sy, rot_deg, bias_cut=0.35):
    """Balanced cut/fill pad elevation sampled across the full footprint."""
    ca, sa = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    zs = []
    for fx in (-0.45, -0.22, 0.0, 0.22, 0.45):
        for fy in (-0.45, -0.22, 0.0, 0.22, 0.45):
            wx = cx + fx * sx * ca - fy * sy * sa
            wy = cy + fx * sx * sa + fy * sy * ca
            zs.append(get_natural_elev_xy(wx, wy))
    z_mean = float(np.mean(zs))
    z_med  = float(np.median(zs))
    z_min  = float(np.min(zs))
    # Slight bias toward balanced cut-into-hillside reduces exposed fill embankment height
    return z_mean * (1.0 - bias_cut * 0.25) + min(z_med, z_mean) * (bias_cut * 0.25) - max(0.0, (z_med - z_min) * 0.08)

def points_in_poly(xx, yy, poly):
    inside = np.zeros(np.shape(xx), dtype=bool)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if y0 == y1:
            continue
        crosses = (y0 > yy) != (y1 > yy)
        inside ^= crosses & (xx < (x1 - x0) * (yy - y0) / (y1 - y0) + x0)
    return inside

def poly_edge_distance(xx, yy, poly):
    best = np.full(np.shape(xx), np.inf)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        ex, ey = x1 - x0, y1 - y0
        t = np.clip(((xx - x0) * ex + (yy - y0) * ey) / max(ex * ex + ey * ey, 1e-9), 0.0, 1.0)
        best = np.minimum(best, np.hypot(xx - (x0 + t * ex), yy - (y0 + t * ey)))
    return best

def pad_outside_distance(p, xx, yy):
    """Distance outside a pad edge (0 inside), for rectangular pads and traced polygon yards."""
    if "poly" in p:
        return np.where(points_in_poly(xx, yy, p["poly"]), 0.0, poly_edge_distance(xx, yy, p["poly"]))
    rad = math.radians(p["rot_deg"])
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = xx - p["cx"], yy - p["cy"]
    qx = np.maximum(np.abs(dx * ca + dy * sa) - p["hx"], 0.0)
    qy = np.maximum(np.abs(-dx * sa + dy * ca) - p["hy"], 0.0)
    return np.sqrt(qx * qx + qy * qy)

GRADED_PADS = {}  # name -> dict(cx, cy, hx, hy, rot_deg, z_pad, blend_min, kind[, poly])

def _road_segments_xy():
    segs = []
    for _name, uv_pts, width in ROAD_SPECS:
        xy = [uv_to_xy(u, v) for u, v in uv_pts]
        for a, b in zip(xy, xy[1:]):
            segs.append((a, b, width * 0.5))
    return segs

ROAD_SEGS = None

def dist_to_road_edge(x, y):
    """Distance from a point to the nearest campus road edge. Negative means inside the pavement."""
    global ROAD_SEGS
    if ROAD_SEGS is None:
        ROAD_SEGS = _road_segments_xy()
    best = 1e9
    for (x0, y0), (x1, y1), half in ROAD_SEGS:
        ex, ey = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * ex + (y - y0) * ey) / max(ex * ex + ey * ey, 1e-9)))
        best = min(best, math.hypot(x - (x0 + t * ex), y - (y0 + t * ey)) - half)
    return best

def rect_corners(cx, cy, length, width, rot_deg):
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    corners = []
    for sx in (-0.5, 0.5):
        for sy in (-0.5, 0.5):
            lx, ly = sx * length, sy * width
            corners.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
    return corners

def hall_fits_yard(cx, cy, length, width, rot_deg, yard_poly, road_gap=8.0, edge_gap=10.0):
    corners = rect_corners(cx, cy, length, width, rot_deg)
    xs = np.array([p[0] for p in corners])
    ys = np.array([p[1] for p in corners])
    if not points_in_poly(xs, ys, yard_poly).all():
        return False
    if poly_edge_distance(xs, ys, yard_poly).min() < edge_gap:
        return False
    if not all(dist_to_road_edge(x, y) >= road_gap for x, y in corners):
        return False
    # The traced yard follows the sketch, including ground that drops toward the river.
    # Keep enclosed halls on the upper yard, near the data-center plateau, until a grading plan arrives.
    hall_min_z = HALL_MIN_ELEV_FT * FT_TO_M - Z_BASE
    if min(get_natural_elev_xy(x, y) for x, y in corners) < hall_min_z:
        return False
    # Radiators sit about 10 m outside the long side, so keep that strip off the road too.
    rad = math.radians(rot_deg)
    rx = cx + math.sin(rad) * (width * 0.5 + 10.0)
    ry = cy - math.cos(rad) * (width * 0.5 + 10.0)
    if get_natural_elev_xy(rx, ry) < hall_min_z:
        return False
    return dist_to_road_edge(rx, ry) >= road_gap

def gensets_per_hall(length_m, width_m):
    """Count G3520K packages that fit on one level, then times the proposed 3 levels."""
    bay = GENSET_LEN_M + GENSET_CLEAR_M
    row = GENSET_WID_M + GENSET_CLEAR_M
    along = max(1, int((length_m - GENSET_CLEAR_M) / bay + 1e-6))
    across = max(1, int((width_m - GENSET_CLEAR_M) / row + 1e-6))
    return along * across * ENGINE_LEVELS

def plan_engine_halls():
    """Place enclosed engine halls inside the Langan yards. Building layout is not on the sketch."""
    # Only the yards in the loaded layout count; BLOOM_YARD_MW also holds the other option's yards.
    bloom_mw = sum(BLOOM_YARD_MW[name] for name, _uv, _rot, _pitch in BLOOM_YARDS)
    engine_mw = CAMPUS_MW - bloom_mw
    genset_target = int(math.ceil(engine_mw / GENSET_MW))

    # The sketch draws the central red area as the power-generation building itself, about 10 acres.
    # Match that envelope. A service apron keeps the walls off the campus roads. Internal engine count is not on the sketch.
    # Northeast halls use 4 genset rows so each enclosed building reads as a hall, not a narrow strip.
    hall_wid = 4 * (GENSET_WID_M + GENSET_CLEAR_M) + GENSET_CLEAR_M + 0.2
    # The sketch draws this red area as the building itself. Keep a narrow apron off the campus roads.
    central_len = CENTRAL_POWER["len_m"] - 16.0
    central_wid = CENTRAL_POWER["wid_m"] - 18.0
    ccx, ccy = uv_to_xy(CENTRAL_POWER["u"], CENTRAL_POWER["v"])
    central_share = 10.0 / (10.0 + 109.0)
    central_target = max(ENGINE_LEVELS, int(round(genset_target * central_share)))
    central = {
        "name": "PowerGen_Central_Hall",
        "cx": ccx, "cy": ccy,
        "len_m": central_len, "wid_m": central_wid,
        "rot": CENTRAL_POWER["rot"],
        "gensets": central_target,
        "yard": "central",
    }

    yard = [uv_to_xy(u, v) for u, v in ENGINE_YARD_UV]
    hall_len = 7 * (GENSET_LEN_M + GENSET_CLEAR_M) + GENSET_CLEAR_M
    rot = _ENGINE["rot"]
    rad = math.radians(rot)
    ca, sa = math.cos(rad), math.sin(rad)
    xs = [p[0] for p in yard]
    ys = [p[1] for p in yard]
    cx0, cy0 = float(np.mean(xs)), float(np.mean(ys))
    remaining = max(0, genset_target - central["gensets"])
    per_hall = gensets_per_hall(hall_len, hall_wid)
    halls_needed = int(math.ceil(remaining / max(per_hall, 1)))

    def hall_candidates(gap_l, gap_w):
        found = []
        for row in range(-12, 13):
            for col in range(-14, 15):
                lx = col * (hall_len + gap_l)
                ly = row * (hall_wid + gap_w)
                hx = cx0 + lx * ca - ly * sa
                hy = cy0 + lx * sa + ly * ca
                if hall_fits_yard(hx, hy, hall_len, hall_wid, rot, yard, road_gap=14.0):
                    found.append((hx, hy))
        return found

    # Spread the halls across the traced yard instead of filling the first edge that fits.
    candidates = []
    for gap_l, gap_w in ((28.0, 36.0), (40.0, 48.0), (56.0, 64.0), (22.0, 28.0), (16.0, 20.0)):
        found = hall_candidates(gap_l, gap_w)
        if len(found) >= halls_needed:
            candidates = found
            if len(found) <= halls_needed + 4:
                break
        elif len(found) > len(candidates):
            candidates = found
    if halls_needed > 0 and len(candidates) > halls_needed:
        step = len(candidates) / halls_needed
        candidates = [candidates[min(len(candidates) - 1, int(i * step))] for i in range(halls_needed)]

    halls = []
    for hx, hy in candidates:
        if remaining <= 0:
            break
        halls.append({
            "name": f"PowerGen_NE_Hall_{len(halls) + 1}",
            "cx": hx, "cy": hy,
            "len_m": hall_len, "wid_m": hall_wid,
            "rot": rot,
            "gensets": min(per_hall, remaining),
            "yard": "ne",
        })
        remaining -= halls[-1]["gensets"]

    placed = central["gensets"] + sum(h["gensets"] for h in halls)
    print(
        f"[Engines] campus {CAMPUS_MW:.0f} MW - Bloom {bloom_mw:.0f} MW = {engine_mw:.0f} MW; "
        f"target {genset_target} G3520K packages; central building follows the 10-acre envelope; "
        f"NE halls {len(halls)} hold {sum(h['gensets'] for h in halls)}; placed {placed}; shortfall {max(0, genset_target - placed)}",
        flush=True,
    )
    return [central] + halls

ENGINE_HALLS = plan_engine_halls()

def register_all_graded_pads():
    for name, u, v, rot in DC_BUILDINGS:
        cx, cy = uv_to_xy(u, v)
        sx, sy = DC_PAD_SIZE[name]
        z_pad = compute_balanced_pad_z(cx, cy, sx, sy, rot, bias_cut=0.30)
        GRADED_PADS[name] = dict(cx=cx, cy=cy, hx=sx * 0.5, hy=sy * 0.5,
                                 rot_deg=rot, z_pad=z_pad, blend_min=36.0, slope_ratio=3.0, kind="dc")

    for name, yard_uv, rot, _ in BLOOM_YARDS:
        poly = [uv_to_xy(u, v) for u, v in yard_uv]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        gx, gy = np.meshgrid(np.arange(min(xs), max(xs), 10.0), np.arange(min(ys), max(ys), 10.0))
        keep = points_in_poly(gx, gy, poly)
        zs = np.array([get_natural_elev_xy(x, y) for x, y in zip(gx[keep], gy[keep])])
        GRADED_PADS[name] = dict(cx=float(gx[keep].mean()), cy=float(gy[keep].mean()), poly=poly,
                                 rot_deg=rot, z_pad=float(np.median(zs)), blend_min=52.0, slope_ratio=3.4, kind="bloom")

    cx, cy = uv_to_xy(CENTRAL_POWER["u"], CENTRAL_POWER["v"])
    z_pad = compute_balanced_pad_z(cx, cy, CENTRAL_POWER["len_m"], CENTRAL_POWER["wid_m"], CENTRAL_POWER["rot"], bias_cut=0.40)
    GRADED_PADS[CENTRAL_POWER["name"]] = dict(
        cx=cx, cy=cy, hx=CENTRAL_POWER["len_m"] * 0.5, hy=CENTRAL_POWER["wid_m"] * 0.5,
        rot_deg=CENTRAL_POWER["rot"], z_pad=z_pad, blend_min=50.0, slope_ratio=3.1, kind="engine")

    for hall in ENGINE_HALLS:
        if hall["yard"] != "ne":
            continue
        z_pad = compute_balanced_pad_z(hall["cx"], hall["cy"], hall["len_m"], hall["wid_m"], hall["rot"], bias_cut=0.40)
        GRADED_PADS[hall["name"]] = dict(
            cx=hall["cx"], cy=hall["cy"], hx=hall["len_m"] * 0.5, hy=hall["wid_m"] * 0.5,
            rot_deg=hall["rot"], z_pad=z_pad, blend_min=36.0, slope_ratio=3.1, kind="engine")

    lname, lu, lv, lpl, lpw, lrot = LANDFILL_SPEC
    cx, cy = uv_to_xy(lu, lv)
    z_pad = compute_balanced_pad_z(cx, cy, lpl, lpw, lrot, bias_cut=0.20)
    GRADED_PADS[lname] = dict(cx=cx, cy=cy, hx=lpl * 0.5, hy=lpw * 0.5,
                              rot_deg=lrot, z_pad=z_pad, blend_min=32.0, slope_ratio=2.8, kind="landfill")

register_all_graded_pads()

ROAD_MAX_GRADE = 0.08
ROAD_FLAT_HALF_M = 5.6
ROAD_BLEND_M = 16.0
ROAD_BED_DROP_M = 0.18

def _sample_elev_array(grid, u, v):
    u = max(0.0, min(1.0, float(u)))
    v = max(0.0, min(1.0, float(v)))
    fx = u * (grid.shape[1] - 1)
    fy = v * (grid.shape[0] - 1)
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    x1, y1 = min(x0 + 1, grid.shape[1] - 1), min(y0 + 1, grid.shape[0] - 1)
    dx, dy = fx - x0, fy - y0
    return (float(grid[y0, x0]) * (1.0 - dx) * (1.0 - dy) +
            float(grid[y0, x1]) * dx * (1.0 - dy) +
            float(grid[y1, x0]) * (1.0 - dx) * dy +
            float(grid[y1, x1]) * dx * dy)

def _densify_xy(xy_pts, step_m):
    dense = []
    for i in range(len(xy_pts) - 1):
        x0, y0 = xy_pts[i]
        x1, y1 = xy_pts[i + 1]
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(math.ceil(dist / step_m)))
        for s in range(steps):
            t = s / steps
            dense.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    dense.append(xy_pts[-1])
    return dense

def _smooth_values(values, passes=4):
    out = list(values)
    for _ in range(passes):
        nxt = out[:]
        for i in range(1, len(out) - 1):
            nxt[i] = 0.25 * out[i - 1] + 0.50 * out[i] + 0.25 * out[i + 1]
        out = nxt
    return out

def _limit_grade(xy_pts, zs, max_grade):
    out = list(zs)
    for _ in range(3):
        for i in range(1, len(out)):
            dist = math.hypot(xy_pts[i][0] - xy_pts[i - 1][0], xy_pts[i][1] - xy_pts[i - 1][1]) or 1.0
            lim = max_grade * dist
            out[i] = min(max(out[i], out[i - 1] - lim), out[i - 1] + lim)
        for i in range(len(out) - 2, -1, -1):
            dist = math.hypot(xy_pts[i + 1][0] - xy_pts[i][0], xy_pts[i + 1][1] - xy_pts[i][1]) or 1.0
            lim = max_grade * dist
            out[i] = min(max(out[i], out[i + 1] - lim), out[i + 1] + lim)
    return out

def build_road_profiles(z_abs):
    """Smoothed, grade-limited centerline profiles that meet at shared junctions."""
    profiles = []
    for name, uv_pts, width in ROAD_SPECS:
        xy = [uv_to_xy(u, v) for u, v in uv_pts]
        dense = _densify_xy(xy, 5.0)
        zs = []
        for x, y in dense:
            u, v = xy_to_uv(x, y)
            zs.append(_sample_elev_array(z_abs, u, v))
        zs = _limit_grade(dense, _smooth_values(zs, passes=5), ROAD_MAX_GRADE)
        profiles.append({"name": name, "xy": dense, "z": zs, "width": width})

    ends = []
    for pi, prof in enumerate(profiles):
        ends.append((pi, 0, prof["xy"][0]))
        ends.append((pi, -1, prof["xy"][-1]))

    used = [False] * len(ends)
    for i, end in enumerate(ends):
        if used[i]:
            continue
        cluster = [i]
        for j in range(i + 1, len(ends)):
            if math.hypot(end[2][0] - ends[j][2][0], end[2][1] - ends[j][2][1]) <= 8.0:
                cluster.append(j)
        if len(cluster) < 2:
            continue
        z_vals = []
        for k in cluster:
            pi, idx, _ = ends[k]
            z_vals.append(profiles[pi]["z"][idx])
            used[k] = True
        z_meet = sum(z_vals) / len(z_vals)
        for k in cluster:
            pi, idx, _ = ends[k]
            prof = profiles[pi]
            delta = z_meet - prof["z"][idx]
            # Ease the junction elevation back into the road over about 40 m.
            span = 0.0
            order = range(len(prof["z"])) if idx == 0 else range(len(prof["z"]) - 1, -1, -1)
            prev = None
            for n in order:
                if prev is not None:
                    span += math.hypot(prof["xy"][n][0] - prev[0], prof["xy"][n][1] - prev[1])
                fade = max(0.0, 1.0 - span / 40.0)
                prof["z"][n] += delta * fade
                prev = prof["xy"][n]
            prof["z"] = _limit_grade(prof["xy"], prof["z"], ROAD_MAX_GRADE)
    return profiles

def grade_road_corridors(z_abs, xx, yy, slope_mask):
    """Cut a continuous road bed so terrain cannot hide the campus pavement."""
    profiles = build_road_profiles(z_abs)
    sx, sy, sz = [], [], []
    for prof in profiles:
        for (x, y), z in zip(prof["xy"], prof["z"]):
            sx.append(x)
            sy.append(y)
            sz.append(z)
    sx = np.asarray(sx, dtype=np.float32)
    sy = np.asarray(sy, dtype=np.float32)
    sz = np.asarray(sz, dtype=np.float32)

    pad_lock = np.zeros(z_abs.shape, dtype=bool)
    for pad in GRADED_PADS.values():
        pad_lock |= pad_outside_distance(pad, xx, yy) <= 1.0

    out = z_abs.copy()
    max_grade = 0.0
    for prof in profiles:
        for i in range(1, len(prof["z"])):
            dist = math.hypot(prof["xy"][i][0] - prof["xy"][i - 1][0], prof["xy"][i][1] - prof["xy"][i - 1][1]) or 1.0
            max_grade = max(max_grade, abs(prof["z"][i] - prof["z"][i - 1]) / dist)

    rows = z_abs.shape[0]
    chunk = 24
    for r0 in range(0, rows, chunk):
        r1 = min(rows, r0 + chunk)
        dx = xx[r0:r1, :, None] - sx[None, None, :]
        dy = yy[r0:r1, :, None] - sy[None, None, :]
        d2 = dx * dx + dy * dy
        nearest = np.argmin(d2, axis=2)
        dist = np.sqrt(np.min(d2, axis=2))
        target = sz[nearest] - ROAD_BED_DROP_M
        lock = pad_lock[r0:r1]
        flat = (dist <= ROAD_FLAT_HALF_M) & ~lock
        blend = (dist > ROAD_FLAT_HALF_M) & (dist < ROAD_BLEND_M) & ~lock
        t = np.clip((dist - ROAD_FLAT_HALF_M) / (ROAD_BLEND_M - ROAD_FLAT_HALF_M), 0.0, 1.0)
        fade = 1.0 - (t * t * (3.0 - 2.0 * t))
        chunk_z = out[r0:r1]
        chunk_z = np.where(flat, target, chunk_z)
        chunk_z = np.where(blend, chunk_z * (1.0 - fade) + target * fade, chunk_z)
        out[r0:r1] = chunk_z
        cut = np.abs(chunk_z - z_abs[r0:r1])
        slope_mask[r0:r1] = np.maximum(
            slope_mask[r0:r1],
            np.where((~lock) & (dist < ROAD_BLEND_M) & (cut > 0.8), np.clip(cut / 4.0, 0.0, 1.0), 0.0),
        )

    print(f"[Roads] Graded {len(profiles)} centerlines into one bed, max grade {max_grade * 100:.1f}%", flush=True)
    return out.astype(np.float32), profiles

def build_graded_dem_arrays():
    """Smoothly grade DEM_NATURAL around every pad with C2 quintic embankments (zero cliff cutoffs)."""
    u_vec = np.linspace(0.0, 1.0, DEM_W, dtype=np.float32)
    v_vec = np.linspace(0.0, 1.0, DEM_H, dtype=np.float32)
    uu, vv = np.meshgrid(u_vec, v_vec)
    xx = (uu - 0.5) * WIDTH_M
    yy = (0.5 - vv) * HEIGHT_M

    z_nat = DEM_NATURAL - Z_BASE
    z_water = 2.05 + 1.40 * (0.55 * uu + 0.45 * vv)

    # Accumulate weighted target elevation from overlapping/adjacent pads smoothly
    weight_sum = np.zeros_like(z_nat, dtype=np.float32)
    target_sum = np.zeros_like(z_nat, dtype=np.float32)
    max_w      = np.zeros_like(z_nat, dtype=np.float32)
    slope_mask = np.zeros_like(z_nat, dtype=np.float32)

    for p in GRADED_PADS.values():
        dist = pad_outside_distance(p, xx, yy)

        # Dynamic gentle embankment run proportional to cut/fill height (~3:1 landscaped slope)
        dz_abs = np.abs(z_nat - p["z_pad"])
        blend_d = np.maximum(p["blend_min"], np.minimum(95.0, dz_abs * p["slope_ratio"] + 16.0))
        # Never push graded fill into the Youghiogheny River channel
        river_guard = np.clip((z_nat - (z_water + 2.5)) / 8.0, 0.0, 1.0)

        t = np.clip(dist / blend_d, 0.0, 1.0)
        # C2 quintic smoothstep (zero derivative & curvature discontinuity at pad edge & toe!)
        s = 1.0 - (t * t * t * (t * (t * 6.0 - 15.0) + 10.0))
        w = np.where(dist <= 0.5, 1.0, s * river_guard)

        # Subtle turf/hydroseeded slope mask on the graded embankment ring (0 inside pad, 1 on cut/fill slope)
        sm = np.where((dist > 0.5) & (w > 0.05) & (dz_abs > 1.8),
                      np.sin(np.clip(w, 0.0, 1.0) * math.pi) * np.clip((dz_abs - 1.5) / 8.0, 0.0, 1.0),
                      0.0)
        slope_mask = np.maximum(slope_mask, sm)

        # Higher priority weight inside exact pad footprint
        prio = np.where(dist <= 1.0, 100.0, w * w + 1e-6)
        weight_sum += np.where(w > 0.0, prio * w, 0.0)
        target_sum += np.where(w > 0.0, prio * w * (p["z_pad"] - 0.12), 0.0)
        max_w = np.maximum(max_w, w)

    has_w = weight_sum > 1e-6
    z_target = np.where(has_w, target_sum / np.maximum(weight_sum, 1e-6), z_nat)
    z_graded = z_nat * (1.0 - max_w) + z_target * max_w

    # One gentle smoothing pass ONLY on transition slopes (not inside flat pads) for organic civil contours
    z_smooth = smooth_dem(z_graded, passes=2)
    on_slope = (max_w > 0.02) & (max_w < 0.98)
    z_graded = np.where(on_slope, z_graded * 0.45 + z_smooth * 0.55, z_graded)

    z_abs = (z_graded + Z_BASE).astype(np.float32)
    z_abs, profiles = grade_road_corridors(z_abs, xx, yy, slope_mask)
    return z_abs, slope_mask.astype(np.float32), profiles

DEM, GRADED_SLOPE_MASK, ROAD_PROFILES = build_graded_dem_arrays()

def get_elev_m(u, v):
    return sample_dem_grid(DEM, u, v)

def get_elev_xy(x, y):
    u, v = xy_to_uv(x, y)
    return sample_dem_grid(DEM, u, v)

def get_slope_mask_uv(u, v):
    u = max(0.0, min(1.0, u))
    v = max(0.0, min(1.0, v))
    fx = u * (DEM_W - 1)
    fy = v * (DEM_H - 1)
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    x1, y1 = min(x0 + 1, DEM_W - 1), min(y0 + 1, DEM_H - 1)
    dx, dy = fx - x0, fy - y0
    return (float(GRADED_SLOPE_MASK[y0, x0]) * (1 - dx) * (1 - dy) +
            float(GRADED_SLOPE_MASK[y0, x1]) * dx * (1 - dy) +
            float(GRADED_SLOPE_MASK[y1, x0]) * (1 - dx) * dy +
            float(GRADED_SLOPE_MASK[y1, x1]) * dx * dy)

# ------------------------------------------------------------------------------
# Reset Blender Scene & Configure Cycles (Apple Silicon Metal + MetalRT + 4K)
# ------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

def configure_cycles_render(res_x, res_y, samples_override=None):
    scene.render.engine = 'CYCLES'
    cp = bpy.context.preferences.addons["cycles"].preferences

    active_backend = "CPU"
    gpu_active = False

    # Prefer Apple Silicon METAL + Hardware Ray Tracing (MetalRT) on macOS M1/M2/M3/M4
    preferred_backends = ["METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"]
    if sys.platform != "darwin":
        preferred_backends = ["OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"]

    for backend in preferred_backends:
        try:
            cp.compute_device_type = backend
            cp.refresh_devices()
            devices = cp.get_devices_for_type(backend)
            gpu_devs = [d for d in devices if d.type == backend]
            if gpu_devs:
                for d in cp.devices:
                    d.use = (d.type == backend)
                if backend == "METAL" and hasattr(cp, "metalrt"):
                    # Enable Apple Silicon M3 Pro hardware-accelerated ray tracing
                    cp.metalrt = 'ON'
                scene.cycles.device = 'GPU'
                active_backend = backend
                gpu_active = True
                print(f"[Cycles] Enabled GPU backend={backend}, devices={[d.name for d in gpu_devs]}"
                      + (f", metalrt={cp.metalrt}" if backend == "METAL" and hasattr(cp, "metalrt") else ""))
                break
        except Exception:
            continue

    if not gpu_active:
        try:
            cp.compute_device_type = 'NONE'
        except Exception:
            pass
        scene.cycles.device = 'CPU'
        print("[Cycles] No Metal/GPU device on this host; using CPU with OpenImageDenoise fallback.")

    # Resolution & 4K UHD output settings
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.compression = 15

    # Sampling, Adaptive Sampling & OpenImageDenoise (crisp 4K arch-viz)
    default_samples = 128 if gpu_active else 48
    scene.cycles.samples = samples_override if samples_override is not None else default_samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015 if gpu_active else 0.022
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    try:
        scene.cycles.denoising_prefilter = 'ACCURATE'
    except Exception:
        pass
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = gpu_active

    # Physically plausible bounce limits (balanced quality & speed)
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    # AgX filmic color management
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -2.08
    print(f"[Cycles] Configured {res_x}x{res_y}, backend={active_backend}, samples={scene.cycles.samples}, OIDN=ON")
    return gpu_active

GPU_ACTIVE = configure_cycles_render(CLI["res_x"], CLI["res_y"], CLI["samples"])

# Collections
def make_collection(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

COL_TREE_PROTOS = make_collection("00_Tree_Prototypes_Hidden")
COL_TERRAIN     = make_collection("01_Terrain_and_River")
COL_ROADS       = make_collection("02_Campus_Access_Roads")
COL_DC          = make_collection("03_DataCenters_14_Langan")
COL_BLOOM       = make_collection("04_Bloom_FuelCells_50pct")
COL_ENGINE     = make_collection("05_GasEngines_PowerGen_50pct")
COL_BERM        = make_collection("06_Berm_20ft_and_Trees")
COL_HOMES       = make_collection("07_Nearby_Homes_OSM")
COL_RINGS       = make_collection("08_Noise_and_Setback_Overlays")
COL_LANDFILL    = make_collection("09_DeedRestricted_Landfill")
COL_CAMS        = make_collection("10_Cameras")

# Hide tree prototype origin collection from viewport & render (referenced only by Geometry Nodes!)
COL_TREE_PROTOS.hide_viewport = True
COL_TREE_PROTOS.hide_render = True

def link_obj(obj, col):
    col.objects.link(obj)
    return obj

# ------------------------------------------------------------------------------
# World: Warm Golden-Hour Nishita Physical Sky + Subtle Atmospheric Depth Haze
# ------------------------------------------------------------------------------
world = bpy.data.worlds.new("GoldenHourSky")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
_sky_types = [it.identifier for it in w_sky.bl_rna.properties["sky_type"].enum_items]
w_sky.sky_type      = 'NISHITA' if 'NISHITA' in _sky_types else 'MULTIPLE_SCATTERING'
w_sky.sun_disc      = True
w_sky.sun_size      = math.radians(0.65)
w_sky.sun_elevation = math.radians(22.0)   # Sculptural late-afternoon golden-hour sun
w_sky.sun_rotation  = math.radians(141.0)  # SW sun raking across hillside & facades
w_sky.air_density   = 1.22
if hasattr(w_sky, "dust_density"):
    w_sky.dust_density = 1.08
elif hasattr(w_sky, "aerosol_density"):
    w_sky.aerosol_density = 1.08
w_sky.ozone_density = 1.25
w_bg.inputs["Strength"].default_value = 0.52
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# Mist pass + Compositor aerial perspective haze
scene.view_layers[0].use_pass_mist = True
world.mist_settings.use_mist = True
world.mist_settings.start = 580.0
world.mist_settings.depth = 4000.0
world.mist_settings.falloff = 'QUADRATIC'

if hasattr(scene, "compositing_node_group") and not hasattr(scene, "node_tree"):
    cnt = bpy.data.node_groups.new("AerialHazeCompositor", "CompositorNodeTree")
    cnt.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = cnt
    c_rl   = cnt.nodes.new("CompositorNodeRLayers")
    c_mul  = cnt.nodes.new("ShaderNodeMath")
    c_mul.operation = 'MULTIPLY'
    c_mul.inputs[1].default_value = 0.20
    c_mix  = cnt.nodes.new("ShaderNodeMix")
    c_mix.data_type = 'RGBA'
    c_mix.blend_type = 'MIX'
    c_mix.inputs[7].default_value = (0.68, 0.75, 0.82, 1.0)  # Soft warm-blue valley haze
    c_comp = cnt.nodes.new("NodeGroupOutput")
    cnt.links.new(c_rl.outputs["Mist"], c_mul.inputs[0])
    cnt.links.new(c_mul.outputs["Value"], c_mix.inputs[0])
    cnt.links.new(c_rl.outputs["Image"], c_mix.inputs[6])
    cnt.links.new(c_mix.outputs[2], c_comp.inputs["Image"])
else:
    scene.use_nodes = True
    cnt = scene.node_tree
    cnt.nodes.clear()
    c_rl   = cnt.nodes.new("CompositorNodeRLayers")
    c_mul  = cnt.nodes.new("CompositorNodeMath")
    c_mul.operation = 'MULTIPLY'
    c_mul.inputs[1].default_value = 0.20
    c_mix  = cnt.nodes.new("CompositorNodeMixRGB")
    c_mix.blend_type = 'MIX'
    c_mix.inputs[2].default_value = (0.68, 0.75, 0.82, 1.0)  # Soft warm-blue valley haze
    c_comp = cnt.nodes.new("CompositorNodeComposite")
    cnt.links.new(c_rl.outputs["Mist"], c_mul.inputs[0])
    cnt.links.new(c_mul.outputs["Value"], c_mix.inputs["Fac"])
    cnt.links.new(c_rl.outputs["Image"], c_mix.inputs[1])
    cnt.links.new(c_mix.outputs["Image"], c_comp.inputs["Image"])

# ------------------------------------------------------------------------------
# Photorealistic Multi-Layered Procedural PBR Materials
# ------------------------------------------------------------------------------
def make_pbr_mat(name, color, roughness=0.6, metallic=0.0, emission=None, emission_strength=0.0,
                 bump_scale=0.0, bump_strength=0.0, ao_dist=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if ao_dist > 0.0:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = ao_dist
        ao.inputs["Color"].default_value = (*color, 1.0)
        nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])
    if emission is not None and emission_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if bump_scale > 0 and bump_strength > 0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 7.0
        noise.inputs["Roughness"].default_value = 0.62
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.06
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_concrete_pbr(name, base_a=(0.39, 0.40, 0.38), base_b=(0.30, 0.31, 0.30), joint_scale=0.16):
    """Poured industrial concrete pad with expansion control joints, weathering, AO, & aggregate bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Large-scale weathering mottling
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.045
    n_macro.inputs["Detail"].default_value = 6.0
    n_macro.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    # Fine aggregate grain
    n_fine = nt.nodes.new("ShaderNodeTexNoise")
    n_fine.inputs["Scale"].default_value = 3.5
    n_fine.inputs["Detail"].default_value = 8.0
    n_fine.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_fine.inputs["Vector"])

    # Expansion control-joint grid (~6m concrete slab bays)
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = joint_scale
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Mortar Smooth"].default_value = 0.25
    brick.inputs["Color1"].default_value = (*base_a, 1.0)
    brick.inputs["Color2"].default_value = (*base_b, 1.0)
    brick.inputs["Mortar"].default_value = (0.16, 0.16, 0.15, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    # Blend macro weathering into slab color
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MULTIPLY'
    mix_col.inputs["Factor"].default_value = 0.28
    cr_w = nt.nodes.new("ShaderNodeValToRGB")
    cr_w.color_ramp.elements[0].position = 0.25
    cr_w.color_ramp.elements[0].color = (0.72, 0.71, 0.68, 1.0)
    cr_w.color_ramp.elements[1].position = 0.78
    cr_w.color_ramp.elements[1].color = (1.05, 1.04, 1.02, 1.0)
    nt.links.new(n_macro.outputs["Fac"], cr_w.inputs["Fac"])
    nt.links.new(brick.outputs["Color"], mix_col.inputs[6])
    nt.links.new(cr_w.outputs["Color"], mix_col.inputs[7])

    # Ambient occlusion contact darkening
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 5.0
    nt.links.new(mix_col.outputs[2], ao.inputs["Color"])
    nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness variation (0.74 - 0.92)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.2
    mr.inputs["From Max"].default_value = 0.8
    mr.inputs["To Min"].default_value = 0.74
    mr.inputs["To Max"].default_value = 0.92
    nt.links.new(n_macro.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # Combined bump: control joints + fine aggregate
    b_fine = nt.nodes.new("ShaderNodeBump")
    b_fine.inputs["Strength"].default_value = 0.14
    b_fine.inputs["Distance"].default_value = 0.03
    nt.links.new(n_fine.outputs["Fac"], b_fine.inputs["Height"])

    b_joint = nt.nodes.new("ShaderNodeBump")
    b_joint.inputs["Strength"].default_value = 0.25
    b_joint.inputs["Distance"].default_value = 0.02
    b_joint.invert = True
    nt.links.new(brick.outputs["Fac"], b_joint.inputs["Height"])
    nt.links.new(b_fine.outputs["Normal"], b_joint.inputs["Normal"])
    nt.links.new(b_joint.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_gravel_pbr(name):
    """Crushed limestone aggregate gravel pad with Voronoi stone facets, noise mottling & roughness."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'F1'
    vor.inputs["Scale"].default_value = 7.5
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    n_patch = nt.nodes.new("ShaderNodeTexNoise")
    n_patch.inputs["Scale"].default_value = 0.08
    n_patch.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_patch.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 18.0
    n_micro.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.22
    cr.color_ramp.elements[0].color = (0.31, 0.30, 0.27, 1.0)
    cr.color_ramp.elements[1].position = 0.78
    cr.color_ramp.elements[1].color = (0.48, 0.46, 0.42, 1.0)
    nt.links.new(n_patch.outputs["Fac"], cr.inputs["Fac"])

    mix_s = nt.nodes.new("ShaderNodeMix")
    mix_s.data_type = 'RGBA'
    mix_s.blend_type = 'MULTIPLY'
    mix_s.inputs["Factor"].default_value = 0.22
    cr_v = nt.nodes.new("ShaderNodeValToRGB")
    cr_v.color_ramp.elements[0].color = (0.72, 0.72, 0.70, 1.0)
    cr_v.color_ramp.elements[1].color = (1.10, 1.08, 1.04, 1.0)
    nt.links.new(vor.outputs["Distance"], cr_v.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], mix_s.inputs[6])
    nt.links.new(cr_v.outputs["Color"], mix_s.inputs[7])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 4.0
    nt.links.new(mix_s.outputs[2], ao.inputs["Color"])
    nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.93

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.30
    b1.inputs["Distance"].default_value = 0.05
    nt.links.new(vor.outputs["Distance"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.20
    b2.inputs["Distance"].default_value = 0.02
    nt.links.new(n_micro.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_arch_metal_panel_pbr(name, color_a, color_b, roughness=0.38, metallic=0.42, rib_scale=2.6):
    """Architectural insulated standing-seam / corrugated metal facade panels with horizontal seams & AO."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Vertical corrugated / standing-seam ribs
    wave_v = nt.nodes.new("ShaderNodeTexWave")
    wave_v.wave_type = 'BANDS'
    wave_v.bands_direction = 'DIAGONAL'
    wave_v.bands_direction = 'X'
    wave_v.wave_profile = 'SAW'
    wave_v.inputs["Scale"].default_value = rib_scale
    wave_v.inputs["Distortion"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], wave_v.inputs["Vector"])

    # Horizontal architectural panel joints + subtle panel-to-panel tonal shift
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 0.32
    brick.inputs["Brick Width"].default_value = 2.4
    brick.inputs["Row Height"].default_value = 1.15
    brick.inputs["Mortar Size"].default_value = 0.015
    brick.inputs["Mortar Smooth"].default_value = 0.15
    brick.inputs["Color1"].default_value = (*color_a, 1.0)
    brick.inputs["Color2"].default_value = (*color_b, 1.0)
    brick.inputs["Mortar"].default_value = (color_b[0] * 0.45, color_b[1] * 0.45, color_b[2] * 0.45, 1.0)
    # Map Object (X+Y, Z) so joints appear cleanly on both long and short facades
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    add_xy = nt.nodes.new("ShaderNodeMath")
    add_xy.operation = 'ADD'
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], add_xy.inputs[0])
    nt.links.new(sep.outputs["Y"], add_xy.inputs[1])
    nt.links.new(add_xy.outputs["Value"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs["Vector"], brick.inputs["Vector"])

    # Subtle micro-weathering roughness map
    n_r = nt.nodes.new("ShaderNodeTexNoise")
    n_r.inputs["Scale"].default_value = 0.25
    n_r.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], n_r.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = max(0.18, roughness - 0.08)
    mr.inputs["To Max"].default_value = min(0.75, roughness + 0.10)
    nt.links.new(n_r.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # AO darkening in architectural corners & parapet shadow lines
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 6.5
    nt.links.new(brick.outputs["Color"], ao.inputs["Color"])
    nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])

    # Chained bump: vertical corrugation ribs + crisp panel joints
    b_rib = nt.nodes.new("ShaderNodeBump")
    b_rib.inputs["Strength"].default_value = 0.24
    b_rib.inputs["Distance"].default_value = 0.04
    nt.links.new(wave_v.outputs["Fac"], b_rib.inputs["Height"])

    b_seam = nt.nodes.new("ShaderNodeBump")
    b_seam.inputs["Strength"].default_value = 0.30
    b_seam.inputs["Distance"].default_value = 0.03
    b_seam.invert = True
    nt.links.new(brick.outputs["Fac"], b_seam.inputs["Height"])
    nt.links.new(b_rib.outputs["Normal"], b_seam.inputs["Normal"])
    nt.links.new(b_seam.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_asphalt_road_pbr(name):
    """Realistic weathered asphalt road with UV-driven double-yellow centerline, white edges & aggregate bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # UV.x runs 0..1 across road width, UV.y runs in meters along road
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    # Asphalt mineral aggregate + subtle tire wear variation
    n_agg = nt.nodes.new("ShaderNodeTexNoise")
    n_agg.inputs["Scale"].default_value = 14.0
    n_agg.inputs["Detail"].default_value = 9.0
    n_agg.inputs["Roughness"].default_value = 0.75
    nt.links.new(tc.outputs["Object"], n_agg.inputs["Vector"])

    n_wear = nt.nodes.new("ShaderNodeTexNoise")
    n_wear.inputs["Scale"].default_value = 0.12
    n_wear.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], n_wear.inputs["Vector"])

    # Base dark asphalt color with slight wear mottling
    cr_asph = nt.nodes.new("ShaderNodeValToRGB")
    cr_asph.color_ramp.elements[0].position = 0.25
    cr_asph.color_ramp.elements[0].color = (0.105, 0.108, 0.112, 1.0)
    cr_asph.color_ramp.elements[1].position = 0.78
    cr_asph.color_ramp.elements[1].color = (0.175, 0.178, 0.182, 1.0)
    nt.links.new(n_wear.outputs["Fac"], cr_asph.inputs["Fac"])

    # Lane striping color ramp along UV.x (0..1)
    # White shoulders at 0.075 & 0.925, double yellow centerline around 0.485 & 0.515
    cr_lines = nt.nodes.new("ShaderNodeValToRGB")
    cr_lines.color_ramp.interpolation = 'CONSTANT'
    e = cr_lines.color_ramp.elements
    e[0].position = 0.0;   e[0].color = (0, 0, 0, 1)
    e[1].position = 0.065; e[1].color = (0.85, 0.85, 0.82, 1)
    pts = [
        (0.090, (0, 0, 0, 1)),
        (0.478, (0.82, 0.62, 0.12, 1)),
        (0.494, (0, 0, 0, 1)),
        (0.506, (0.82, 0.62, 0.12, 1)),
        (0.522, (0, 0, 0, 1)),
        (0.910, (0.85, 0.85, 0.82, 1)),
        (0.935, (0, 0, 0, 1)),
    ]
    for pos, col in pts:
        el = cr_lines.color_ramp.elements.new(pos)
        el.color = col
    nt.links.new(sep.outputs["X"], cr_lines.inputs["Fac"])

    # Mask: non-black stripe pixels blend onto asphalt
    rgb_bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(cr_lines.outputs["Color"], rgb_bw.inputs["Color"])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.05
    nt.links.new(rgb_bw.outputs["Val"], gt.inputs[0])

    # Slightly weathered paint opacity (0.78)
    mul_paint = nt.nodes.new("ShaderNodeMath")
    mul_paint.operation = 'MULTIPLY'
    mul_paint.inputs[1].default_value = 0.78
    nt.links.new(gt.outputs["Value"], mul_paint.inputs[0])

    mix_rd = nt.nodes.new("ShaderNodeMix")
    mix_rd.data_type = 'RGBA'
    nt.links.new(mul_paint.outputs["Value"], mix_rd.inputs["Factor"])
    nt.links.new(cr_asph.outputs["Color"], mix_rd.inputs[6])
    nt.links.new(cr_lines.outputs["Color"], mix_rd.inputs[7])
    nt.links.new(mix_rd.outputs[2], bsdf.inputs["Base Color"])

    # Roughness variation across asphalt
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.2
    mr.inputs["From Max"].default_value = 0.8
    mr.inputs["To Min"].default_value = 0.68
    mr.inputs["To Max"].default_value = 0.88
    nt.links.new(n_wear.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.03
    nt.links.new(n_agg.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_siding_pbr(name, color):
    """Horizontal clapboard residential siding with subtle weathering & AO."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.72
    tc = nt.nodes.new("ShaderNodeTexCoord")

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.wave_profile = 'SAW'
    wave.inputs["Scale"].default_value = 18.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 6
    ao.inputs["Distance"].default_value = 2.5
    ao.inputs["Color"].default_value = (*color, 1.0)
    nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_shingle_roof_pbr(name, color_a, color_b):
    """Architectural asphalt shingle roof with fine staggered courses & granular mineral bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22
    tc = nt.nodes.new("ShaderNodeTexCoord")

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 5.8
    brick.inputs["Brick Width"].default_value = 0.72
    brick.inputs["Row Height"].default_value = 0.22
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Mortar Smooth"].default_value = 0.20
    brick.inputs["Color1"].default_value = (*color_a, 1.0)
    brick.inputs["Color2"].default_value = (*color_b, 1.0)
    brick.inputs["Mortar"].default_value = (0.015, 0.015, 0.016, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    # Granular asphalt grit mottling
    n_grit = nt.nodes.new("ShaderNodeTexNoise")
    n_grit.inputs["Scale"].default_value = 28.0
    n_grit.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_grit.inputs["Vector"])

    mix_g = nt.nodes.new("ShaderNodeMix")
    mix_g.data_type = 'RGBA'
    mix_g.blend_type = 'MULTIPLY'
    mix_g.inputs["Factor"].default_value = 0.24
    cr_g = nt.nodes.new("ShaderNodeValToRGB")
    cr_g.color_ramp.elements[0].color = (0.72, 0.72, 0.72, 1.0)
    cr_g.color_ramp.elements[1].color = (1.12, 1.12, 1.12, 1.0)
    nt.links.new(n_grit.outputs["Fac"], cr_g.inputs["Fac"])
    nt.links.new(brick.outputs["Color"], mix_g.inputs[6])
    nt.links.new(cr_g.outputs["Color"], mix_g.inputs[7])
    nt.links.new(mix_g.outputs[2], bsdf.inputs["Base Color"])

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.22
    b1.inputs["Distance"].default_value = 0.018
    nt.links.new(brick.outputs["Fac"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.18
    b2.inputs["Distance"].default_value = 0.012
    nt.links.new(n_grit.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_foliage_pbr(name, col_dark, col_mid, col_light, roughness=0.68, sss=0.22):
    """Botanical foliage material with per-instance & crown-position color variation + sunlit SSS."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.06

    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    geom     = nt.nodes.new("ShaderNodeNewGeometry")
    noise    = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.16
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

    # Combine world noise + per-instance Random so neighboring trees vary naturally
    mix_f = nt.nodes.new("ShaderNodeMix")
    mix_f.data_type = 'FLOAT'
    mix_f.inputs["Factor"].default_value = 0.45
    nt.links.new(noise.outputs["Fac"], mix_f.inputs[2])
    nt.links.new(obj_info.outputs["Random"], mix_f.inputs[3])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.18
    cr.color_ramp.elements[0].color = (*col_dark, 1.0)
    el_m = cr.color_ramp.elements.new(0.55)
    el_m.color = (*col_mid, 1.0)
    cr.color_ramp.elements[2].position = 0.88
    cr.color_ramp.elements[2].color = (*col_light, 1.0)
    nt.links.new(mix_f.outputs[0], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])

    # Fine leaf/needle micro-bump
    n_leaf = nt.nodes.new("ShaderNodeTexNoise")
    n_leaf.inputs["Scale"].default_value = 5.5
    n_leaf.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], n_leaf.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.08
    nt.links.new(n_leaf.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def make_bark_pbr(name):
    """Furrowed Appalachian hardwood/conifer bark shader."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.92
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (4.0, 4.0, 0.8)  # Vertical bark furrows
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 3.5
    n.inputs["Detail"].default_value = 8.0
    n.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.28
    cr.color_ramp.elements[0].color = (0.09, 0.065, 0.045, 1.0)
    cr.color_ramp.elements[1].position = 0.75
    cr.color_ramp.elements[1].color = (0.20, 0.155, 0.115, 1.0)
    nt.links.new(n.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.38
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

# Instantiate all scene materials
MAT_PAD_CONC    = make_concrete_pbr("Mat_ConcretePad", (0.41, 0.42, 0.40), (0.33, 0.34, 0.32), joint_scale=0.14)
MAT_CURB_CONC   = make_concrete_pbr("Mat_ConcreteCurb", (0.50, 0.50, 0.48), (0.43, 0.43, 0.41), joint_scale=0.45)
MAT_GRAVEL_PAD  = make_gravel_pbr("Mat_GravelPad")
MAT_ASPHALT     = make_asphalt_road_pbr("Mat_AsphaltRoad")

MAT_DC_WALL     = make_arch_metal_panel_pbr("Mat_DC_ArchMetalWall", (0.64, 0.68, 0.72), (0.56, 0.60, 0.65),
                                            roughness=0.40, metallic=0.32, rib_scale=2.8)
MAT_DC_PILASTER = make_arch_metal_panel_pbr("Mat_DC_Pilaster", (0.46, 0.51, 0.57), (0.40, 0.45, 0.50),
                                            roughness=0.36, metallic=0.45, rib_scale=4.0)
MAT_DC_PARAPET  = make_pbr_mat("Mat_DC_Parapet", (0.14, 0.19, 0.27), roughness=0.32, metallic=0.58)
MAT_DC_LOUVER   = make_pbr_mat("Mat_DC_GlazingLouver", (0.05, 0.09, 0.14), roughness=0.10, metallic=0.65)
MAT_DC_ROOF     = make_pbr_mat("Mat_DC_RoofMembrane", (0.44, 0.47, 0.50), roughness=0.76, bump_scale=2.2, bump_strength=0.06, ao_dist=4.0)
MAT_DC_CHILLER  = make_pbr_mat("Mat_DC_Chiller", (0.38, 0.42, 0.46), roughness=0.38, metallic=0.62, ao_dist=3.0)
MAT_DC_FAN      = make_pbr_mat("Mat_DC_FanDark", (0.09, 0.11, 0.13), roughness=0.46, metallic=0.68)

MAT_BLOOM_BODY  = make_arch_metal_panel_pbr("Mat_Bloom_Enclosure", (0.83, 0.85, 0.87), (0.76, 0.79, 0.81),
                                            roughness=0.32, metallic=0.28, rib_scale=5.0)
MAT_BLOOM_VENT  = make_pbr_mat("Mat_Bloom_Vent", (0.16, 0.19, 0.23), roughness=0.42, metallic=0.58)
MAT_BLOOM_ROOF  = make_pbr_mat("Mat_Bloom_Roof", (0.42, 0.45, 0.48), roughness=0.52, metallic=0.30)
MAT_BLOOM_CURB  = make_pbr_mat("Mat_Bloom_PerimeterSteel", (0.18, 0.21, 0.25), roughness=0.52, metallic=0.55)
MAT_BLOOM_SKID  = make_pbr_mat("Mat_Bloom_Skid", (0.12, 0.13, 0.14), roughness=0.62, metallic=0.40)
MAT_BLOOM_YARD  = make_pbr_mat("Mat_Bloom_Yard", (0.28, 0.29, 0.27), roughness=0.88, metallic=0.02)
MAT_SWITCHGEAR  = make_pbr_mat("Mat_Switchgear", (0.26, 0.31, 0.36), roughness=0.44, metallic=0.52, ao_dist=3.0)

MAT_ENGINE_HALL   = make_arch_metal_panel_pbr("Mat_Engine_Hall", (0.52, 0.55, 0.58), (0.44, 0.47, 0.50),
                                            roughness=0.42, metallic=0.38, rib_scale=2.4)
MAT_ENGINE_ROOF   = make_pbr_mat("Mat_Engine_Roof", (0.34, 0.36, 0.39), roughness=0.58, metallic=0.34)
MAT_ENGINE_STACK  = make_pbr_mat("Mat_Engine_Stack", (0.78, 0.80, 0.82), roughness=0.24, metallic=0.86)
MAT_ENGINE_YARD   = make_pbr_mat("Mat_Engine_Yard", (0.36, 0.34, 0.28), roughness=0.90, metallic=0.02)
MAT_ENGINE_RAD    = make_pbr_mat("Mat_Engine_Radiator", (0.55, 0.57, 0.58), roughness=0.40, metallic=0.55)

MAT_BERM_GRASS  = make_foliage_pbr("Mat_Berm_MeadowGrass",
                                   (0.085, 0.165, 0.048), (0.145, 0.235, 0.072), (0.205, 0.265, 0.092),
                                   roughness=0.90, sss=0.08)
MAT_TRUNK       = make_bark_pbr("Mat_Tree_Bark")

# Multi-species Pennsylvania foliage materials
MAT_FOL_OAK     = make_foliage_pbr("Mat_Fol_RedOak",       (0.038, 0.095, 0.025), (0.078, 0.165, 0.042), (0.140, 0.225, 0.058), roughness=0.68, sss=0.24)
MAT_FOL_MAPLE   = make_foliage_pbr("Mat_Fol_SugarMaple",   (0.062, 0.125, 0.030), (0.135, 0.215, 0.050), (0.245, 0.250, 0.068), roughness=0.66, sss=0.26)
MAT_FOL_POPLAR  = make_foliage_pbr("Mat_Fol_TulipPoplar",  (0.055, 0.135, 0.035), (0.115, 0.225, 0.058), (0.185, 0.285, 0.080), roughness=0.65, sss=0.25)
MAT_FOL_RMAPLE  = make_foliage_pbr("Mat_Fol_RedMaple",     (0.058, 0.115, 0.032), (0.130, 0.195, 0.048), (0.275, 0.185, 0.058), roughness=0.68, sss=0.22)
MAT_FOL_WPINE   = make_foliage_pbr("Mat_Fol_WhitePine",    (0.025, 0.072, 0.032), (0.048, 0.118, 0.048), (0.082, 0.155, 0.065), roughness=0.76, sss=0.14)
MAT_FOL_SPRUCE  = make_foliage_pbr("Mat_Fol_NorwaySpruce", (0.018, 0.058, 0.024), (0.035, 0.095, 0.038), (0.062, 0.132, 0.050), roughness=0.78, sss=0.12)
MAT_FOL_HEMLOCK = make_foliage_pbr("Mat_Fol_Hemlock",      (0.022, 0.068, 0.036), (0.042, 0.108, 0.054), (0.075, 0.148, 0.072), roughness=0.75, sss=0.15)

# Detailed neighborhood home materials
MAT_HOME_WALLS = [
    make_siding_pbr("Mat_Home_Cream",    (0.79, 0.75, 0.67)),
    make_siding_pbr("Mat_Home_WarmGray", (0.62, 0.63, 0.61)),
    make_siding_pbr("Mat_Home_Taupe",    (0.68, 0.61, 0.52)),
    make_siding_pbr("Mat_Home_Sage",     (0.54, 0.61, 0.54)),
    make_siding_pbr("Mat_Home_SlateBlu", (0.48, 0.55, 0.63)),
    make_pbr_mat("Mat_Home_Brick",       (0.42, 0.18, 0.13), roughness=0.84, bump_scale=9.0, bump_strength=0.18, ao_dist=2.5),
]
MAT_HOME_ROOFS = [
    make_shingle_roof_pbr("Mat_Home_ShingleCharcoal", (0.042, 0.043, 0.047), (0.072, 0.073, 0.078)),
    make_shingle_roof_pbr("Mat_Home_ShingleWeathBrn", (0.068, 0.052, 0.040), (0.105, 0.082, 0.064)),
    make_shingle_roof_pbr("Mat_Home_ShingleSlate",    (0.055, 0.064, 0.074), (0.088, 0.098, 0.112)),
]
MAT_HOME_TRIM   = make_pbr_mat("Mat_Home_WhiteTrim",  (0.86, 0.86, 0.84), roughness=0.58)
MAT_HOME_FOUND  = make_pbr_mat("Mat_Home_Foundation", (0.34, 0.33, 0.31), roughness=0.88, bump_scale=6.0, bump_strength=0.14)
MAT_HOME_WIN    = make_pbr_mat("Mat_Home_WindowGlass",(0.04, 0.08, 0.12), roughness=0.06, metallic=0.15)
MAT_HOME_CHIM   = make_pbr_mat("Mat_Home_Chimney",    (0.40, 0.19, 0.14), roughness=0.86, bump_scale=8.0, bump_strength=0.16)
MAT_LANDFILL    = make_pbr_mat("Mat_Landfill_Zone",   (0.42, 0.38, 0.25), roughness=0.95, bump_scale=2.5, bump_strength=0.18)

# Top-down View 3 overlay rings (crisp, vivid, visible ONLY in View 3, no shadows!)
# Colors are the sRGB swatches used by the View 3 legend in annotate_renders.py; keep the two in sync.
def make_overlay_mat(name, srgb):
    linear = tuple(c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in srgb)
    return make_pbr_mat(name, (0.0, 0.0, 0.0), roughness=1.0, emission=linear, emission_strength=3.5)

MAT_RING_100   = make_overlay_mat("Mat_Ring_100ft", (245, 45, 38))
MAT_RING_250   = make_overlay_mat("Mat_Ring_250ft", (245, 125, 28))
MAT_RING_500   = make_overlay_mat("Mat_Ring_500ft", (245, 205, 35))
MAT_RING_1000  = make_overlay_mat("Mat_Ring_1000ft", (45, 205, 245))
MAT_RING_1500  = make_overlay_mat("Mat_Ring_1500ft", (175, 112, 245))
MAT_BLOOM_RING = make_overlay_mat("Mat_Bloom_ZoneLine", (225, 85, 165))
MAT_ENGINE_RING  = make_overlay_mat("Mat_Engine_ZoneLine", (235, 105, 55))

# ------------------------------------------------------------------------------
# 1. Build Full-Resolution Civil-Graded 3DEP Terrain + Rippled Youghiogheny River
# ------------------------------------------------------------------------------
def build_terrain_and_river():
    nx, ny = 1080, 768  # Finer terrain so the road bed stays visible between mesh samples
    bm = bmesh.new()
    verts_grid = []
    slope_vals = []

    for j in range(ny):
        v = j / (ny - 1)
        row = []
        for i in range(nx):
            u = i / (nx - 1)
            x, y = uv_to_xy(u, v)
            z = get_elev_m(u, v)
            row.append(bm.verts.new((x, y, z)))
            slope_vals.append(get_slope_mask_uv(u, v))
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

    # Store smooth civil embankment slope mask as a mesh float attribute for shader blending
    attr_slope = mesh.attributes.new(name="graded_slope", type='FLOAT', domain='POINT')
    attr_slope.data.foreach_set("value", slope_vals)

    obj = bpy.data.objects.new("USGS_3DEP_Terrain_HQ", mesh)
    link_obj(obj, COL_TERRAIN)

    # 4K Satellite Material smoothly blended with hydroseeded PA meadow turf on graded cut/fill slopes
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

    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Hydroseeded natural meadow/grass color variation for graded cut/fill embankments
    n_turf = nt.nodes.new("ShaderNodeTexNoise")
    n_turf.inputs["Scale"].default_value = 0.08
    n_turf.inputs["Detail"].default_value = 7.0
    n_turf.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_turf.inputs["Vector"])

    cr_turf = nt.nodes.new("ShaderNodeValToRGB")
    cr_turf.color_ramp.elements[0].position = 0.25
    cr_turf.color_ramp.elements[0].color = (0.095, 0.165, 0.052, 1.0)
    cr_turf.color_ramp.elements[1].position = 0.78
    cr_turf.color_ramp.elements[1].color = (0.185, 0.245, 0.085, 1.0)
    nt.links.new(n_turf.outputs["Fac"], cr_turf.inputs["Fac"])

    attr_node = nt.nodes.new("ShaderNodeAttribute")
    attr_node.attribute_name = "graded_slope"

    mix_terr = nt.nodes.new("ShaderNodeMix")
    mix_terr.data_type = 'RGBA'
    nt.links.new(attr_node.outputs["Fac"], mix_terr.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], mix_terr.inputs[6])
    nt.links.new(cr_turf.outputs["Color"], mix_terr.inputs[7])

    # Close-range grass/turf micro-detail overlay so foreground slopes in View 2 look crisp & organic
    n_grass = nt.nodes.new("ShaderNodeTexNoise")
    n_grass.inputs["Scale"].default_value = 1.65
    n_grass.inputs["Detail"].default_value = 10.0
    n_grass.inputs["Roughness"].default_value = 0.78
    nt.links.new(tc.outputs["Object"], n_grass.inputs["Vector"])

    cr_grass = nt.nodes.new("ShaderNodeValToRGB")
    cr_grass.color_ramp.elements[0].position = 0.22
    cr_grass.color_ramp.elements[0].color = (0.76, 0.80, 0.72, 1.0)
    cr_grass.color_ramp.elements[1].position = 0.80
    cr_grass.color_ramp.elements[1].color = (1.16, 1.14, 1.06, 1.0)
    nt.links.new(n_grass.outputs["Fac"], cr_grass.inputs["Fac"])

    mix_micro = nt.nodes.new("ShaderNodeMix")
    mix_micro.data_type = 'RGBA'
    mix_micro.blend_type = 'MULTIPLY'
    mix_micro.inputs["Factor"].default_value = 0.34
    nt.links.new(mix_terr.outputs[2], mix_micro.inputs[6])
    nt.links.new(cr_grass.outputs["Color"], mix_micro.inputs[7])
    nt.links.new(mix_micro.outputs[2], bsdf.inputs["Base Color"])

    # Dual-scale organic terrain + meadow micro-bump
    n_bump = nt.nodes.new("ShaderNodeTexNoise")
    n_bump.inputs["Scale"].default_value = 0.16
    n_bump.inputs["Detail"].default_value = 8.0
    n_bump.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_bump.inputs["Vector"])

    bump_macro = nt.nodes.new("ShaderNodeBump")
    bump_macro.inputs["Strength"].default_value = 0.18
    bump_macro.inputs["Distance"].default_value = 0.32
    nt.links.new(n_bump.outputs["Fac"], bump_macro.inputs["Height"])

    bump_grass = nt.nodes.new("ShaderNodeBump")
    bump_grass.inputs["Strength"].default_value = 0.26
    bump_grass.inputs["Distance"].default_value = 0.08
    nt.links.new(n_grass.outputs["Fac"], bump_grass.inputs["Height"])
    nt.links.new(bump_macro.outputs["Normal"], bump_grass.inputs["Normal"])
    nt.links.new(bump_grass.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.append(mat)

    # Reflective Youghiogheny River Water Surface with Dual-Scale Directional Ripples
    bm_w = bmesh.new()
    wnx, wny = 64, 48
    wgrid = []
    for j in range(wny):
        v = j / (wny - 1)
        row = []
        for i in range(wnx):
            u = i / (wnx - 1)
            x, y = uv_to_xy(u, v)
            z_water = get_water_z_uv(u, v)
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

    # Photorealistic river water shader: deep Appalachian teal + wind-gust roughness + dual-scale ripples
    wmat = bpy.data.materials.new("Mat_Youghiogheny_Water")
    wmat.use_nodes = True
    wnt = wmat.node_tree
    wbsdf = wnt.nodes.get("Principled BSDF")
    wbsdf.inputs["IOR"].default_value = 1.333
    if "Specular IOR Level" in wbsdf.inputs:
        wbsdf.inputs["Specular IOR Level"].default_value = 0.72
    if "Coat Weight" in wbsdf.inputs:
        wbsdf.inputs["Coat Weight"].default_value = 0.42
        wbsdf.inputs["Coat Roughness"].default_value = 0.025

    wtc = wnt.nodes.new("ShaderNodeTexCoord")

    # Subtle current color variation (deep murky river green-teal)
    wn_col = wnt.nodes.new("ShaderNodeTexNoise")
    wn_col.inputs["Scale"].default_value = 0.025
    wn_col.inputs["Detail"].default_value = 4.0
    wnt.links.new(wtc.outputs["Object"], wn_col.inputs["Vector"])
    wcr = wnt.nodes.new("ShaderNodeValToRGB")
    wcr.color_ramp.elements[0].position = 0.25
    wcr.color_ramp.elements[0].color = (0.010, 0.036, 0.034, 1.0)
    wcr.color_ramp.elements[1].position = 0.80
    wcr.color_ramp.elements[1].color = (0.024, 0.068, 0.056, 1.0)
    wnt.links.new(wn_col.outputs["Fac"], wcr.inputs["Fac"])
    wnt.links.new(wcr.outputs["Color"], wbsdf.inputs["Base Color"])

    # Wind-gust patches modulating water roughness (0.025 calm glass to 0.085 rippled)
    wmr = wnt.nodes.new("ShaderNodeMapRange")
    wmr.inputs["From Min"].default_value = 0.25
    wmr.inputs["From Max"].default_value = 0.75
    wmr.inputs["To Min"].default_value = 0.028
    wmr.inputs["To Max"].default_value = 0.088
    wnt.links.new(wn_col.outputs["Fac"], wmr.inputs["Value"])
    wnt.links.new(wmr.outputs["Result"], wbsdf.inputs["Roughness"])

    # Directional current ripples (elongated along river flow)
    wmap = wnt.nodes.new("ShaderNodeMapping")
    wmap.inputs["Scale"].default_value = (1.6, 0.65, 1.0)
    wmap.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(32.0))
    wnt.links.new(wtc.outputs["Object"], wmap.inputs["Vector"])

    wn_swell = wnt.nodes.new("ShaderNodeTexNoise")
    wn_swell.inputs["Scale"].default_value = 0.14
    wn_swell.inputs["Detail"].default_value = 5.0
    wn_swell.inputs["Roughness"].default_value = 0.55
    wnt.links.new(wmap.outputs["Vector"], wn_swell.inputs["Vector"])

    wn_cap = wnt.nodes.new("ShaderNodeTexNoise")
    wn_cap.inputs["Scale"].default_value = 0.85
    wn_cap.inputs["Detail"].default_value = 7.0
    wn_cap.inputs["Roughness"].default_value = 0.62
    wnt.links.new(wmap.outputs["Vector"], wn_cap.inputs["Vector"])

    wb_swell = wnt.nodes.new("ShaderNodeBump")
    wb_swell.inputs["Strength"].default_value = 0.095
    wb_swell.inputs["Distance"].default_value = 0.11
    wnt.links.new(wn_swell.outputs["Fac"], wb_swell.inputs["Height"])

    wb_cap = wnt.nodes.new("ShaderNodeBump")
    wb_cap.inputs["Strength"].default_value = 0.055
    wb_cap.inputs["Distance"].default_value = 0.05
    wnt.links.new(wn_cap.outputs["Fac"], wb_cap.inputs["Height"])
    wnt.links.new(wb_swell.outputs["Normal"], wb_cap.inputs["Normal"])
    wnt.links.new(wb_cap.outputs["Normal"], wbsdf.inputs["Normal"])
    wobj.data.materials.append(wmat)
    return obj

TERRAIN_OBJ = build_terrain_and_river()

# ------------------------------------------------------------------------------
# 1b. Low-Resolution Horizon Skirt (Dec 30, 2026)
# Extends the landscape for kilometers beyond the detailed 3DEP terrain so the
# background reads as continuing country instead of ending at the sky. Data:
# AWS Terrain Tiles (terrarium, USGS 3DEP / SRTM blend) elevation sampled on a
# 100 m grid + Esri World Imagery mosaic, prepared into gis/horizon/ by
# prep_horizon.py. One low-poly mesh, one material. The detailed terrain area
# is cut out with a 60 m overlap tucked 1.0 m under the detailed terrain edge.
# ------------------------------------------------------------------------------
def build_horizon_skirt():
    hdir = os.path.join(GIS_DIR, "horizon")
    meta_path = os.path.join(hdir, "horizon_meta.json")
    if not os.path.exists(meta_path):
        print("[Horizon] gis/horizon/ data missing, skipping skirt")
        return None
    with open(meta_path) as f:
        hm = json.load(f)
    elev = np.load(os.path.join(hdir, "horizon_elev.npy")).astype(np.float32)
    gh, gw = elev.shape
    x0, x1 = float(hm["x_min"]), float(hm["x_max"])
    y0, y1 = float(hm["y_min"]), float(hm["y_max"])
    sink = 1.0
    # Inner cutout: detailed terrain extent shrunk by the overlap margin
    ix = WIDTH_M / 2.0 - 60.0
    iy = HEIGHT_M / 2.0 - 60.0

    bm = bmesh.new()
    grid = []
    for j in range(gh):
        # elev row 0 is the north edge (y_max), same convention as the DEM
        y = y1 - (y1 - y0) * j / (gh - 1)
        row = []
        for i in range(gw):
            x = x0 + (x1 - x0) * i / (gw - 1)
            z = float(elev[j, i]) - sink
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    bm.verts.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for j in range(gh - 1):
        for i in range(gw - 1):
            cx = x0 + (x1 - x0) * (i + 0.5) / (gw - 1)
            cy = y1 - (y1 - y0) * (j + 0.5) / (gh - 1)
            if abs(cx) < ix and abs(cy) < iy:
                continue  # detailed terrain covers this cell
            f = bm.faces.new((grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1]))
            f.smooth = True
            uvs = [
                (i / (gw - 1), 1.0 - j / (gh - 1)),
                (i / (gw - 1), 1.0 - (j + 1) / (gh - 1)),
                ((i + 1) / (gw - 1), 1.0 - (j + 1) / (gh - 1)),
                ((i + 1) / (gw - 1), 1.0 - j / (gh - 1)),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    mesh = bpy.data.meshes.new("Horizon_Skirt_LowRes_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Horizon_Skirt_LowRes", mesh)
    link_obj(obj, COL_TERRAIN)

    mat = bpy.data.materials.new("Mat_Horizon_Satellite_LowRes")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.95
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.05
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(os.path.join(hdir, "horizon_sat.png"))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mesh.materials.append(mat)
    print(f"[Horizon] skirt built: {gw}x{gh} grid over {x1 - x0:.0f} x {y1 - y0:.0f} m")
    return obj

HORIZON_OBJ = build_horizon_skirt()

# ------------------------------------------------------------------------------
# Geometry Helpers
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

def add_finished_pad_slab(name, pad_info, pad_mat, col, curb_mat=MAT_CURB_CONC):
    """Thin beveled concrete/gravel finished slab seated cleanly atop the smoothly graded terrain."""
    cx, cy = pad_info["cx"], pad_info["cy"]
    hx, hy = pad_info["hx"], pad_info["hy"]
    z_top  = pad_info["z_pad"]
    rot    = pad_info["rot_deg"]

    bm = bmesh.new()
    # Keep the buried skirt inside the proven gap between each pad and the road edge.
    flare = 0.15
    depth = 2.2  # Tucks cleanly into the graded terrain without ever creating an exposed cliff!
    t0 = bm.verts.new((-hx, -hy, 0.0))
    t1 = bm.verts.new(( hx, -hy, 0.0))
    t2 = bm.verts.new(( hx,  hy, 0.0))
    t3 = bm.verts.new((-hx,  hy, 0.0))
    b0 = bm.verts.new((-hx - flare, -hy - flare, -depth))
    b1 = bm.verts.new(( hx + flare, -hy - flare, -depth))
    b2 = bm.verts.new(( hx + flare,  hy + flare, -depth))
    b3 = bm.verts.new((-hx - flare,  hy + flare, -depth))
    f_top = bm.faces.new((t0, t1, t2, t3))
    f_top.material_index = 0
    for fv in [(b0, b1, t1, t0), (b1, b2, t2, t1), (b2, b3, t3, t2), (b3, b0, t0, t3)]:
        f = bm.faces.new(fv)
        f.material_index = 1
        f.smooth = True

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (cx, cy, z_top)
    obj.rotation_euler = (0.0, 0.0, math.radians(rot))
    obj.data.materials.append(pad_mat)
    obj.data.materials.append(curb_mat)
    link_obj(obj, col)
    return obj

def add_cylinder(name, cx, cy, z_bottom, radius, height, mat, col, segs=24, taper=0.95):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius * taper, depth=height)
    for v in bm.verts:
        v.co.z += height * 0.5
    for f in bm.faces:
        f.smooth = True
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (cx, cy, z_bottom)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj

def build_road_with_curbs(name, uv_pts, width_m, mat, col):
    """Terrain-conforming asphalt road with proper lane-striping UVs and raised concrete curbs."""
    xy_pts = [uv_to_xy(u, v) for u, v in uv_pts]
    # Overlap neighboring segments so joints do not open into gaps.
    if len(xy_pts) >= 2:
        x0, y0 = xy_pts[0]
        x1, y1 = xy_pts[1]
        d0 = math.hypot(x1 - x0, y1 - y0) or 1.0
        xy_pts[0] = (x0 - 4.5 * (x1 - x0) / d0, y0 - 4.5 * (y1 - y0) / d0)
        xa, ya = xy_pts[-2]
        xb, yb = xy_pts[-1]
        d1 = math.hypot(xb - xa, yb - ya) or 1.0
        xy_pts[-1] = (xb + 4.5 * (xb - xa) / d1, yb + 4.5 * (yb - ya) / d1)
    dense = _densify_xy(xy_pts, 4.0)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Cross-section: [left skirt, left curb outer, left asphalt, right asphalt, right curb outer, right skirt]
    hw = width_m * 0.5
    cw = 0.55
    profile = [
        (-hw - cw - 0.8, -0.90),
        (-hw - cw,        0.52),
        (-hw,             0.46),
        ( hw,             0.46),
        ( hw + cw,        0.52),
        ( hw + cw + 0.8, -0.90),
    ]
    rings = []
    cum_len = [0.0]
    for idx in range(1, len(dense)):
        cum_len.append(cum_len[-1] + math.hypot(dense[idx][0] - dense[idx - 1][0], dense[idx][1] - dense[idx - 1][1]))

    for idx, (px, py) in enumerate(dense):
        if idx == 0:
            tx, ty = dense[1][0] - px, dense[1][1] - py
        elif idx == len(dense) - 1:
            tx, ty = px - dense[-2][0], py - dense[-2][1]
        else:
            tx, ty = dense[idx + 1][0] - dense[idx - 1][0], dense[idx + 1][1] - dense[idx - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        zc = get_elev_xy(px, py)
        ring = []
        for off, dz in profile:
            wx, wy = px + nx * off, py + ny * off
            z_g = get_elev_xy(wx, wy)
            # Blend center crown with local terrain so road stays smooth across cross-slopes
            # The corridor is already graded flat, so the deck stays a fixed height above the bed.
            wz = zc + dz + 0.10 if abs(off) <= hw + cw else z_g + dz
            ring.append(bm.verts.new((wx, wy, wz)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        v0, v1 = cum_len[i], cum_len[i + 1]
        for k in range(len(profile) - 1):
            f = bm.faces.new((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]))
            f.smooth = True
            if k == 2:  # Asphalt carriageway
                f.material_index = 0
                uvs = [(0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1)]
            else:       # Concrete curbs & shoulder skirts
                f.material_index = 1
                uvs = [(0.0, v0), (0.2, v0), (0.2, v1), (0.0, v1)]
            for lp, uv in zip(f.loops, uvs):
                lp[uv_layer].uv = uv

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    obj.data.materials.append(MAT_CURB_CONC)
    link_obj(obj, col)
    return obj

def build_ribbon(name, uv_pts, width_m, z_offset, mat, col, cast_shadow=True):
    xy_pts = [uv_to_xy(u, v) for u, v in uv_pts]
    dense = []
    for i in range(len(xy_pts) - 1):
        p0 = Vector((xy_pts[i][0], xy_pts[i][1]))
        p1 = Vector((xy_pts[i + 1][0], xy_pts[i + 1][1]))
        steps = max(2, int((p1 - p0).length / 12.0))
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
    if not cast_shadow:
        obj.visible_shadow = False
    link_obj(obj, col)
    return obj

def add_engine_yard_surface(name, uv_pts, mat, col):
    """Prepared surface for the traced NE engine yard, draped on existing grade until a grading plan arrives."""
    ring = [uv_to_xy(u, v) for u, v in uv_pts]
    dense = []
    for i in range(len(ring)):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % len(ring)]
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / 14.0))
        for s in range(steps):
            t = s / steps
            dense.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))

    from mathutils.geometry import tessellate_polygon
    outline = [Vector((x, y, 0.0)) for x, y in dense]
    triangles = [tuple(tri) for tri in tessellate_polygon([outline])]

    # Split long triangles so the grass follows the hillside instead of cutting through it.
    points = list(dense)
    refined = []
    pending = list(triangles)
    while pending:
        i0, i1, i2 = pending.pop()
        p0, p1, p2 = points[i0], points[i1], points[i2]
        edges = (
            (i0, i1, p0, p1),
            (i1, i2, p1, p2),
            (i2, i0, p2, p0),
        )
        long_edge = max(edges, key=lambda e: math.hypot(e[3][0] - e[2][0], e[3][1] - e[2][1]))
        span = math.hypot(long_edge[3][0] - long_edge[2][0], long_edge[3][1] - long_edge[2][1])
        if span > 28.0 and len(points) < 6000:
            mx = (long_edge[2][0] + long_edge[3][0]) * 0.5
            my = (long_edge[2][1] + long_edge[3][1]) * 0.5
            mid = len(points)
            points.append((mx, my))
            a, b = long_edge[0], long_edge[1]
            other = i2 if a in (i0, i1) and b in (i0, i1) else (i0 if a in (i1, i2) and b in (i1, i2) else i1)
            pending.append((a, mid, other))
            pending.append((mid, b, other))
        else:
            refined.append((i0, i1, i2))

    bm = bmesh.new()
    bm_verts = [bm.verts.new((x, y, get_elev_xy(x, y) + 0.16)) for x, y in points]
    bm.verts.ensure_lookup_table()
    for i0, i1, i2 in refined:
        try:
            face = bm.faces.new((bm_verts[i0], bm_verts[i1], bm_verts[i2]))
            face.smooth = True
        except ValueError:
            pass
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj

# ------------------------------------------------------------------------------
# 2. Internal Campus Access Roads (Asphalt + Lane Markings + Concrete Curbs)
# ------------------------------------------------------------------------------
# Prepared surface for the traced enclosed-engine yard. Grading is not issued; the surface follows existing grade.
add_engine_yard_surface("PowerGen_NE_Yard", ENGINE_YARD_UV, MAT_ENGINE_YARD, COL_ENGINE)
build_ribbon("PowerGen_NE_Yard_Edge", ENGINE_YARD_UV + [ENGINE_YARD_UV[0]], 3.2, 0.55, MAT_ENGINE_HALL, COL_ENGINE, cast_shadow=False)

for rname, rpts, rwid in ROAD_SPECS:
    build_road_with_curbs(rname, rpts, rwid, MAT_ASPHALT, COL_ROADS)

def add_road_junction_patches(col):
    """Fill every shared road joint with one asphalt pad so the network reads as continuous."""
    ends = []
    for name, uv_pts, width in ROAD_SPECS:
        xy = [uv_to_xy(u, v) for u, v in uv_pts]
        ends.append((xy[0][0], xy[0][1], width))
        ends.append((xy[-1][0], xy[-1][1], width))

    joints = []
    for i, (x, y, width) in enumerate(ends):
        hits = 1
        for j, (ox, oy, _) in enumerate(ends):
            if i != j and math.hypot(x - ox, y - oy) <= 8.0:
                hits += 1
        # Also catch a road that ends on the middle of another road.
        if hits < 2:
            for name, uv_pts, _ in ROAD_SPECS:
                xy = [uv_to_xy(u, v) for u, v in uv_pts]
                for a, b in zip(xy, xy[1:]):
                    vx, vy = b[0] - a[0], b[1] - a[1]
                    L2 = vx * vx + vy * vy or 1.0
                    t = max(0.0, min(1.0, ((x - a[0]) * vx + (y - a[1]) * vy) / L2))
                    if 0.02 < t < 0.98 and math.hypot(x - (a[0] + t * vx), y - (a[1] + t * vy)) <= 6.0:
                        hits += 1
                        break
                if hits >= 2:
                    break
        if hits >= 2 and all(math.hypot(x - jx, y - jy) > 6.0 for jx, jy, _ in joints):
            joints.append((x, y, width))

    for idx, (x, y, width) in enumerate(joints):
        radius = width * 0.72
        z = get_elev_xy(x, y) + 0.52
        bm = bmesh.new()
        center = bm.verts.new((x, y, z))
        ring = []
        for k in range(20):
            ang = (k / 20.0) * math.tau
            ring.append(bm.verts.new((x + math.cos(ang) * radius, y + math.sin(ang) * radius, z)))
        for k in range(20):
            face = bm.faces.new((center, ring[k], ring[(k + 1) % 20]))
            face.smooth = True
        mesh = bpy.data.meshes.new(f"RoadJoint_{idx:02d}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"RoadJoint_{idx:02d}", mesh)
        obj.data.materials.append(MAT_ASPHALT)
        link_obj(obj, col)
    print(f"[Roads] Added {len(joints)} junction patches", flush=True)

add_road_junction_patches(COL_ROADS)

# ------------------------------------------------------------------------------
# 3. 14 Langan Two-Story Data Center Buildings (Detailed Architectural Metal)
# ------------------------------------------------------------------------------
def build_detailed_dc(name, u, v, rot_deg):
    pad = GRADED_PADS[name]
    x, y, z0 = pad["cx"], pad["cy"], pad["z_pad"]
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    add_finished_pad_slab(name + "_Pad", pad, MAT_PAD_CONC, COL_DC)

    # Main architectural insulated metal panel shell
    add_box(name + "_Shell", x, y, z0, DC_LEN_M, DC_WID_M, DC_HEIGHT_M, rot_deg, MAT_DC_WALL, COL_DC)
    # Recessed dark horizontal glazing / acoustic louver band
    add_box(name + "_LouverBand", x, y, z0 + DC_HEIGHT_M * 0.54, DC_LEN_M + 0.45, DC_WID_M + 0.45, 2.3, rot_deg, MAT_DC_LOUVER, COL_DC)
    # Crisp dark-navy architectural parapet coping
    add_box(name + "_Parapet", x, y, z0 + DC_HEIGHT_M - 1.5, DC_LEN_M + 1.1, DC_WID_M + 1.1, 1.85, rot_deg, MAT_DC_PARAPET, COL_DC)
    # Roof membrane
    add_box(name + "_Roof", x, y, z0 + DC_HEIGHT_M + 0.12, DC_LEN_M - 2.4, DC_WID_M - 2.4, 0.35, rot_deg, MAT_DC_ROOF, COL_DC)

    # Structural architectural pilasters + admin office glass corner accent
    bm_pil = bmesh.new()
    n_bays = 10
    for b in range(n_bays + 1):
        lx = -DC_LEN_M * 0.48 + b * (DC_LEN_M * 0.96 / n_bays)
        for side in (-1, 1):
            ly = side * (DC_WID_M * 0.5 + 0.25)
            wx = x + lx * ca - ly * sa
            wy = y + lx * sa + ly * ca
            ret = bmesh.ops.create_cube(bm_pil, size=1.0)
            for vt in ret["verts"]:
                px, py, pz = vt.co.x * 1.6, vt.co.y * 0.9, (vt.co.z + 0.5) * (DC_HEIGHT_M - 0.8)
                vt.co.x = wx + px * ca - py * sa
                vt.co.y = wy + px * sa + py * ca
                vt.co.z = z0 + pz
    m_pil = bpy.data.meshes.new(name + "_Pilasters_Mesh")
    bm_pil.to_mesh(m_pil)
    bm_pil.free()
    o_pil = bpy.data.objects.new(name + "_Pilasters", m_pil)
    o_pil.data.materials.append(MAT_DC_PILASTER)
    link_obj(o_pil, COL_DC)

    # Detailed rooftop HVAC / chiller rows + fan shrouds + mechanical penthouse
    bm_ch = bmesh.new()
    bm_fn = bmesh.new()
    n_units = 8
    pitch = (DC_LEN_M * 0.82) / n_units
    for k in range(n_units):
        lx = -DC_LEN_M * 0.41 + (k + 0.5) * pitch
        ly = DC_WID_M * 0.21
        wx = x + lx * ca - ly * sa
        wy = y + lx * sa + ly * ca
        wz = z0 + DC_HEIGHT_M + 0.45
        ret = bmesh.ops.create_cube(bm_ch, size=1.0)
        for vt in ret["verts"]:
            px = vt.co.x * (pitch * 0.72)
            py = vt.co.y * (DC_WID_M * 0.26)
            pz = (vt.co.z + 0.5) * 3.1
            vt.co.x = wx + px * ca - py * sa
            vt.co.y = wy + px * sa + py * ca
            vt.co.z = wz + pz
        for foff in (-pitch * 0.18, pitch * 0.18):
            fx = wx + foff * ca
            fy = wy + foff * sa
            ret_f = bmesh.ops.create_cone(bm_fn, cap_ends=True, cap_tris=False, segments=12,
                                          radius1=2.1, radius2=2.0, depth=0.68)
            for vt in ret_f["verts"]:
                vt.co.x += fx
                vt.co.y += fy
                vt.co.z += wz + 3.42

    # Rooftop mechanical penthouse + piping rack on opposite side
    lx, ly = 0.0, -DC_WID_M * 0.24
    wx = x + lx * ca - ly * sa
    wy = y + lx * sa + ly * ca
    ret_p = bmesh.ops.create_cube(bm_ch, size=1.0)
    for vt in ret_p["verts"]:
        px = vt.co.x * (DC_LEN_M * 0.48)
        py = vt.co.y * 12.5
        pz = (vt.co.z + 0.5) * 2.6
        vt.co.x = wx + px * ca - py * sa
        vt.co.y = wy + px * sa + py * ca
        vt.co.z = z0 + DC_HEIGHT_M + 0.45 + pz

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
# 4. Bloom Energy Double-Stack Open-Air Fuel Cell Yards (~1,685 MW, ~52%)
# ------------------------------------------------------------------------------
def add_polygon_slab(name, poly, z_top, pad_mat, col, depth=2.2):
    if sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) < 0:
        poly = poly[::-1]
    bm = bmesh.new()
    top = [bm.verts.new((x, y, z_top)) for x, y in poly]
    bot = [bm.verts.new((x, y, z_top - depth)) for x, y in poly]
    cap = bm.faces.new(top)
    n = len(poly)
    for i in range(n):
        side = bm.faces.new((bot[i], bot[(i + 1) % n], top[(i + 1) % n], top[i]))
        side.material_index = 1
    bmesh.ops.triangulate(bm, faces=[cap])
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(pad_mat)
    obj.data.materials.append(MAT_CURB_CONC)
    link_obj(obj, col)
    return obj

def build_bloom_yard(prefix, yard_uv, rot_deg, _pitch):
    """Fill the traced Langan yard with open-air triple-stack fuel cells up to the labeled MW."""
    pad = GRADED_PADS[prefix]
    poly, x, y, z_pad = pad["poly"], pad["cx"], pad["cy"], pad["z_pad"]
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    add_polygon_slab(prefix + "_Pad", poly, z_pad, MAT_BLOOM_YARD, COL_BLOOM)

    # Security curb just inside the yard edge, plus a View-3-only outline floating above the trees.
    ccw = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) > 0
    for k, ((x0, y0), (x1, y1)) in enumerate(zip(poly, poly[1:] + poly[:1])):
        run = math.hypot(x1 - x0, y1 - y0)
        inward = 1.0 if ccw else -1.0
        nx, ny = -(y1 - y0) / run * inward, (x1 - x0) / run * inward
        edge_deg = math.degrees(math.atan2(y1 - y0, x1 - x0))
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        add_box(f"{prefix}_Curb{k}", mx + nx * 0.7, my + ny * 0.7, z_pad, run, 1.1, 1.9, edge_deg, MAT_BLOOM_CURB, COL_BLOOM)
        o = add_box(f"{prefix}_MapOutline{k}", mx, my, z_pad + 18.0, run + 3.4, 3.4, 0.5, edge_deg, MAT_BLOOM_RING, COL_RINGS)
        o.visible_shadow = False

    target_servers = int(round(BLOOM_YARD_MW[prefix] * 1000.0 / BLOOM_SERVER_KW))
    target_stacks = int(math.ceil(target_servers / BLOOM_LEVELS))
    inset = 6.0
    half_l, half_w = BLOOM_UNIT_LEN_M * 0.5, BLOOM_UNIT_WID_M * 0.5
    reach = max(math.hypot(px - x, py - y) for px, py in poly)

    def centers_at(col_pitch, row_pitch):
        found = []
        nc, nr = int(reach / col_pitch) + 2, int(reach / row_pitch) + 2
        for r in range(-nr, nr + 1):
            for c in range(-nc, nc + 1):
                lx, ly = c * col_pitch, r * row_pitch
                corners = [(lx + sx * half_l, ly + sy * half_w) for sx in (-1, 1) for sy in (-1, 1)]
                wxs = np.array([x + px * ca - py * sa for px, py in corners])
                wys = np.array([y + px * sa + py * ca for px, py in corners])
                if points_in_poly(wxs, wys, poly).all() and poly_edge_distance(wxs, wys, poly).min() >= inset:
                    found.append((x + lx * ca - ly * sa, y + lx * sa + ly * ca))
        return found

    # Fill the traced yard at the spacing that lands on the labeled MW. Spacing itself is a placeholder.
    lo, hi = 0.72, 1.90
    centers, used_pitch = [], None
    for _ in range(16):
        scale = (lo + hi) * 0.5
        col_pitch, row_pitch = 12.4 * scale, 3.8 * scale
        found = centers_at(col_pitch, row_pitch)
        used_pitch = (round(col_pitch, 2), round(row_pitch, 2))
        if len(found) >= target_stacks:
            centers = found
            lo = scale
        else:
            hi = scale
            if not centers:
                centers = found
    if len(centers) > target_stacks and len(centers) > int(target_stacks * 1.02):
        # Drop only the small overshoot, spaced through the yard so the field stays continuous.
        step = len(centers) / target_stacks
        centers = [centers[min(len(centers) - 1, int(i * step))] for i in range(target_stacks)]
    servers = len(centers) * BLOOM_LEVELS
    print(
        f"[Bloom] {prefix}: {len(centers)} stacks x {BLOOM_LEVELS} servers = {servers} x {BLOOM_SERVER_KW:.0f} kW "
        f"= {servers * BLOOM_SERVER_KW / 1000.0:.1f} MW; target {BLOOM_YARD_MW[prefix]:.0f} MW; pitch {used_pitch}",
        flush=True,
    )

    def add_units(sfx, parts, mat):
        """parts: (local x, local y, size x, size y, base z above pad, height) repeated at every stack."""
        bm = bmesh.new()
        for wx, wy in centers:
            for ox, oy, sx, sy, z0, height in parts:
                for vt in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
                    px, py, pz = ox + vt.co.x * sx, oy + vt.co.y * sy, (vt.co.z + 0.5) * height
                    vt.co = (wx + px * ca - py * sa, wy + px * sa + py * ca, z_pad + z0 + pz)
        mesh = bpy.data.meshes.new(prefix + sfx + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(prefix + sfx, mesh)
        obj.data.materials.append(mat)
        link_obj(obj, COL_BLOOM)

    base, gap, skid_h = 0.16, 0.42, 0.32
    add_units("_ConcStrips", [(0, 0, BLOOM_UNIT_LEN_M + 1.1, BLOOM_UNIT_WID_M + 1.0, 0, base)], MAT_PAD_CONC)
    # Full-length skid. Bloom draws the Energy Server as one long cabinet on a shared base.
    add_units("_Skids", [(0, 0, BLOOM_UNIT_LEN_M + 0.18, BLOOM_UNIT_WID_M + 0.10, base, skid_h)], MAT_BLOOM_SKID)
    body_base = base + skid_h
    add_units("_Units", [
        (0, 0, BLOOM_UNIT_LEN_M, BLOOM_UNIT_WID_M, body_base + lv * (BLOOM_LEVEL_H_M + gap), BLOOM_LEVEL_H_M)
        for lv in range(BLOOM_LEVELS)
    ], MAT_BLOOM_BODY)
    # Continuous roof caps. Module joints stay on the long faces so each server reads as one cabinet.
    add_units("_Roofs", [
        (0, 0, BLOOM_UNIT_LEN_M - 0.10, BLOOM_UNIT_WID_M - 0.08,
         body_base + lv * (BLOOM_LEVEL_H_M + gap) + BLOOM_LEVEL_H_M - 0.08, 0.10)
        for lv in range(BLOOM_LEVELS)
    ], MAT_BLOOM_ROOF)
    add_units("_StackGap", [
        (0, 0, BLOOM_UNIT_LEN_M + 0.02, BLOOM_UNIT_WID_M + 0.02,
         body_base + BLOOM_LEVEL_H_M, gap)
    ], MAT_BLOOM_VENT)
    add_units("_Frame", [
        (sx * BLOOM_UNIT_LEN_M * 0.47, sy * BLOOM_UNIT_WID_M * 0.44, 0.14, 0.14,
         body_base, BLOOM_LEVELS * BLOOM_LEVEL_H_M + (BLOOM_LEVELS - 1) * gap)
        for sx in (-1, 1) for sy in (-1, 1)
    ], MAT_BLOOM_VENT)
    # Door joints on the long faces only. Full-height cuts made each module read as a separate box.
    seam_pitch = BLOOM_UNIT_LEN_M / BLOOM_MODULES
    add_units("_ModuleSeams", [
        (-BLOOM_UNIT_LEN_M * 0.5 + seam_pitch * k, sy * (BLOOM_UNIT_WID_M * 0.5 + 0.012),
         0.028, 0.024,
         body_base + lv * (BLOOM_LEVEL_H_M + gap) + 0.18, BLOOM_LEVEL_H_M - 0.42)
        for lv in range(BLOOM_LEVELS) for k in range(1, BLOOM_MODULES) for sy in (-1.0, 1.0)
    ], MAT_BLOOM_VENT)

for name, yard_uv, rot, pitch in BLOOM_YARDS:
    # The aerial cameras look along the traced yard axis, which shows only the 4.5 ft ends.
    # Turn each server so the long cabinet face is visible. The yard outline stays as traced.
    build_bloom_yard(name, yard_uv, rot + 90.0, pitch)

# ------------------------------------------------------------------------------
# 5. Natural Gas Engine Halls (~50%)
# ------------------------------------------------------------------------------
def build_engine_hall(hall):
    pad = GRADED_PADS[hall["name"] if hall["yard"] == "ne" else CENTRAL_POWER["name"]]
    x, y, rot_deg = hall["cx"], hall["cy"], hall["rot"]
    z_pad = pad["z_pad"]
    hsx, hsy = hall["len_m"], hall["wid_m"]
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    prefix = hall["name"]

    if hall["yard"] == "ne":
        add_finished_pad_slab(prefix + "_Pad", GRADED_PADS[prefix], MAT_PAD_CONC, COL_ENGINE)

    add_box(f"{prefix}_Hall", x, y, z_pad, hsx, hsy, ENGINE_HALL_H_M, rot_deg, MAT_ENGINE_HALL, COL_ENGINE)
    add_box(f"{prefix}_Roof", x, y, z_pad + ENGINE_HALL_H_M, hsx - 1.2, hsy - 1.2, 0.55, rot_deg, MAT_ENGINE_ROOF, COL_ENGINE)
    add_box(f"{prefix}_Parapet", x, y, z_pad + ENGINE_HALL_H_M + 0.55, hsx + 0.3, hsy + 0.3, 0.7, rot_deg, MAT_ENGINE_HALL, COL_ENGINE)
    for lv in range(ENGINE_LEVELS):
        add_box(f"{prefix}_Intake_L{lv+1}", x, y, z_pad + lv * ENGINE_LEVEL_H_M + ENGINE_LEVEL_H_M * 0.62,
                hsx + 0.35, hsy + 0.35, 1.8, rot_deg, MAT_DC_LOUVER, COL_ENGINE)
    # Cleveland Brothers described remote radiators beside each G3520K package.
    # Individual radiator dimensions were not in that note, so these banks are placeholders.
    rad_x = x + sa * (hsy * 0.5 + 7.4)
    rad_y = y - ca * (hsy * 0.5 + 7.4)
    rad_n = 8 if hall["yard"] == "ne" else 12
    rad_span = hsx * 0.82
    rad_len = max(5.4, rad_span / rad_n - 1.6)
    for j in range(rad_n):
        ox = (j - (rad_n - 1) / 2.0) * (rad_span / max(rad_n, 1))
        add_box(
            f"{prefix}_Radiator_{j+1}",
            rad_x + ox * ca, rad_y + ox * sa,
            z_pad, rad_len, 6.4, 5.2,
            rot_deg, MAT_ENGINE_RAD, COL_ENGINE,
        )
        add_box(
            f"{prefix}_RadFan_{j+1}",
            rad_x + ox * ca, rad_y + ox * sa,
            z_pad + 5.2, rad_len - 0.6, 5.6, 0.35,
            rot_deg, MAT_DC_FAN, COL_ENGINE,
        )
    # Combined hall stacks. Count and diameter are placeholders; height above the roof is a placeholder.
    stack_n = 6 if hall["yard"] == "ne" else 12
    stack_base = z_pad + ENGINE_HALL_H_M + 1.25
    stack_rise = max(8.0, ENGINE_STACK_H_M - ENGINE_HALL_H_M)
    stack_r = 1.15 if hall["yard"] == "central" else 1.05
    for j in range(stack_n):
        ox = (j - (stack_n - 1) / 2.0) * (hsx / max(stack_n, 1)) * 0.72
        sx_, sy_ = x + ox * ca, y + ox * sa
        add_cylinder(f"{prefix}_Stack_{j+1}", sx_, sy_,
                     stack_base, stack_r, stack_rise,
                     MAT_ENGINE_STACK, COL_ENGINE)
        add_cylinder(f"{prefix}_StackCap_{j+1}", sx_, sy_,
                     stack_base + stack_rise, stack_r + 0.12, 0.28,
                     MAT_BLOOM_VENT, COL_ENGINE)

# Central pad slab, then the enclosed halls planned from the G3520K package size.
add_finished_pad_slab(CENTRAL_POWER["name"] + "_Pad", GRADED_PADS[CENTRAL_POWER["name"]], MAT_PAD_CONC, COL_ENGINE)
for hall in ENGINE_HALLS:
    build_engine_hall(hall)

# View-3-only outline of the traced central pad and NE yard edge
_cp = GRADED_PADS[CENTRAL_POWER["name"]]
for side in (-1, 1):
    rad = math.radians(_cp["rot_deg"])
    ox = -math.sin(rad) * side * (_cp["hy"] - 1.5)
    oy = math.cos(rad) * side * (_cp["hy"] - 1.5)
    o = add_box(f"PowerGen_Central_MapEdge{side}", _cp["cx"] + ox, _cp["cy"] + oy, _cp["z_pad"] + 20.0,
                CENTRAL_POWER["len_m"], 3.6, 0.5, _cp["rot_deg"], MAT_ENGINE_RING, COL_RINGS)
    o.visible_shadow = False

# Deed-Restricted Former Demolition Debris Landfill (preserved outside footprint)
lname = LANDFILL_SPEC[0]
add_finished_pad_slab(lname, GRADED_PADS[lname], MAT_LANDFILL, COL_LANDFILL, curb_mat=MAT_BERM_GRASS)

# ------------------------------------------------------------------------------
# 6. Realistic Multi-Species 3D Tree Prototypes (Botanical Branching + Leaf Sprays)
#    Zero primitive cones or faceted icospheres!
# ------------------------------------------------------------------------------
def add_tapered_branch(bm, p0, p1, r0, r1, segs=6):
    """Creates a smooth tapered cylindrical limb segment from p0 to p1."""
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    z_axis = vec.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.92 else Vector((1, 0, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    ring0, ring1 = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        ca, sa = math.cos(ang), math.sin(ang)
        d = x_axis * ca + y_axis * sa
        ring0.append(bm.verts.new(p0 + d * r0))
        ring1.append(bm.verts.new(p1 + d * r1))
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
        f.smooth = True
        f.material_index = 0

def add_leaf_rosette(bm, center, radius, rng, n_fronds=11):
    """Creates a fine, airy cluster of small angled botanical leaf-sprigs (photorealistic up close!)."""
    for _ in range(n_fronds):
        rot = Euler((rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(0.0, math.tau))).to_matrix()
        # Finer leaf sprig size (~0.45..0.72 of cluster radius) distributed across a 3D organic cloud
        rx = radius * rng.uniform(0.38, 0.64)
        ry = radius * rng.uniform(0.30, 0.56)
        pts = [
            Vector(( 0.0,        -ry * 0.92,  0.08 * rx)),
            Vector(( rx * 0.88,  -ry * 0.18, -0.22 * rx)),
            Vector(( rx * 0.52,   ry * 0.84,  0.18 * rx)),
            Vector((-rx * 0.55,   ry * 0.86, -0.15 * rx)),
            Vector((-rx * 0.90,  -ry * 0.16,  0.20 * rx)),
        ]
        off = Vector((rng.uniform(-0.78, 0.78), rng.uniform(-0.78, 0.78), rng.uniform(-0.60, 0.60))) * radius
        vs = [bm.verts.new(center + off + (rot @ p)) for p in pts]
        vc = bm.verts.new(center + off + (rot @ Vector((0.0, 0.0, rng.uniform(0.14, 0.34) * rx))))
        for k in range(len(vs)):
            kn = (k + 1) % len(vs)
            f = bm.faces.new((vc, vs[k], vs[kn]))
            f.smooth = True
            f.material_index = 1

def build_deciduous_prototype(name, fol_mat, height=11.0, crown_spread=0.42, crown_base=0.34, seed=1):
    """Multi-order branching Appalachian hardwood (Oak, Maple, Tulip Poplar) with fine botanical leaf sprays."""
    rng = random.Random(seed)
    bm = bmesh.new()

    # Main trunk (3 slightly curving segments up to crown split)
    p0 = Vector((0.0, 0.0, -0.4))
    p1 = Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), height * crown_base * 0.55))
    p2 = Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), height * crown_base))
    r_base = height * 0.036
    add_tapered_branch(bm, p0, p1, r_base * 1.25, r_base * 0.85, segs=6)
    add_tapered_branch(bm, p1, p2, r_base * 0.85, r_base * 0.62, segs=6)

    # Central leader continuing into upper crown
    p_top = Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), height * 0.82))
    add_tapered_branch(bm, p2, p_top, r_base * 0.58, r_base * 0.16, segs=5)

    # Primary structural limbs radiating organically + secondary sub-branches + fine foliage sprays
    n_limbs = rng.randint(6, 8)
    for i in range(n_limbs):
        ang = (math.tau * i / n_limbs) + rng.uniform(-0.32, 0.32)
        start_t = rng.uniform(0.0, 0.65)
        origin = p2.lerp(p_top, start_t)
        reach = height * crown_spread * rng.uniform(0.68, 1.08) * (1.0 - 0.35 * start_t)
        rise  = height * rng.uniform(0.18, 0.36)
        tip = origin + Vector((math.cos(ang) * reach, math.sin(ang) * reach, rise))
        add_tapered_branch(bm, origin, tip, r_base * 0.38 * (1.0 - 0.3 * start_t), r_base * 0.10, segs=5)

        add_leaf_rosette(bm, tip, height * rng.uniform(0.14, 0.19), rng, n_fronds=11)

        # 2 secondary forks per primary limb
        for sf in (-1, 1):
            sub_orig = origin.lerp(tip, rng.uniform(0.45, 0.78))
            sub_ang = ang + sf * rng.uniform(0.45, 0.95)
            sub_reach = reach * rng.uniform(0.42, 0.68)
            sub_tip = sub_orig + Vector((math.cos(sub_ang) * sub_reach, math.sin(sub_ang) * sub_reach,
                                         height * rng.uniform(0.06, 0.20)))
            add_tapered_branch(bm, sub_orig, sub_tip, r_base * 0.16, r_base * 0.06, segs=4)
            add_leaf_rosette(bm, sub_tip, height * rng.uniform(0.13, 0.18), rng, n_fronds=9)

    # Crown apex & upper-canopy fill sprays for full natural deciduous silhouette
    for k in range(10):
        ang = math.tau * k / 10.0 + rng.uniform(-0.3, 0.3)
        rad_xy = height * crown_spread * rng.uniform(0.10, 0.64)
        z_pos  = height * rng.uniform(0.64, 0.96)
        c = Vector((math.cos(ang) * rad_xy, math.sin(ang) * rad_xy, z_pos))
        add_leaf_rosette(bm, c, height * rng.uniform(0.14, 0.20), rng, n_fronds=9)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(MAT_TRUNK)
    obj.data.materials.append(fol_mat)
    link_obj(obj, COL_TREE_PROTOS)
    return obj

def build_evergreen_prototype(name, fol_mat, height=12.0, base_spread=0.30, droop=0.14, seed=10):
    """Dense tiered Pennsylvania conifer (White Pine, Norway Spruce, Hemlock) with fine needle sprays."""
    rng = random.Random(seed)
    bm = bmesh.new()

    r_base = height * 0.028
    p0 = Vector((0.0, 0.0, -0.4))
    p_mid = Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), height * 0.52))
    p_top = Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), height * 0.96))
    add_tapered_branch(bm, p0, p_mid, r_base * 1.2, r_base * 0.55, segs=6)
    add_tapered_branch(bm, p_mid, p_top, r_base * 0.55, r_base * 0.08, segs=5)

    # 11 rich irregular tiered bough whorls with multi-sprig needle fans (feathery conifer silhouette!)
    n_tiers = 11
    for t in range(n_tiers):
        frac = t / (n_tiers - 1)
        z_tier = height * (0.16 + 0.78 * frac)
        whorl_r = height * base_spread * (1.0 - 0.82 * (frac ** 1.12)) * rng.uniform(0.86, 1.14)
        n_boughs = max(4, int(round(8 - 3.5 * frac)))
        ang_offset = rng.uniform(0.0, math.tau)
        for b in range(n_boughs):
            ang = ang_offset + math.tau * b / n_boughs + rng.uniform(-0.26, 0.26)
            ca, sa = math.cos(ang), math.sin(ang)
            b_len = whorl_r * rng.uniform(0.78, 1.20)
            dz_tip = -b_len * droop * (1.0 - 0.65 * frac) + b_len * 0.14 * frac
            orig = Vector((0.0, 0.0, z_tier))
            tip  = Vector((ca * b_len, sa * b_len, z_tier + dz_tip))

            if t < 5:
                add_tapered_branch(bm, orig, orig.lerp(tip, 0.72), r_base * 0.20 * (1 - 0.4 * frac), r_base * 0.05, segs=4)

            dir_xy  = Vector((ca, sa, 0.0))
            perp_xy = Vector((-sa, ca, 0.0))
            for f_pos in (0.38, 0.68, 0.96):
                fc = orig.lerp(tip, f_pos)
                w_frond = max(0.32, b_len * 0.34 * (1.05 - 0.28 * f_pos))
                l_frond = max(0.42, b_len * 0.38)
                for tilt in (-0.34, 0.0, 0.32):
                    up_v = Vector((0.0, 0.0, 1.0)) + perp_xy * tilt
                    sub_off = perp_xy * (tilt * w_frond * 0.55) + Vector((0, 0, rng.uniform(-0.12, 0.12)))
                    c_pt = fc + sub_off
                    pts = [
                        c_pt - dir_xy * (l_frond * 0.45) + Vector((0, 0, l_frond * 0.16)),
                        c_pt + perp_xy * w_frond + Vector((0, 0, -w_frond * 0.26 + tilt * w_frond * 0.35)),
                        c_pt + dir_xy * (l_frond * 0.80) + Vector((0, 0, -l_frond * 0.16)),
                        c_pt - perp_xy * w_frond + Vector((0, 0, -w_frond * 0.26 - tilt * w_frond * 0.35)),
                    ]
                    vc = bm.verts.new(c_pt + up_v.normalized() * (w_frond * 0.24))
                    vs = [bm.verts.new(p) for p in pts]
                    for k in range(4):
                        kn = (k + 1) % 4
                        f = bm.faces.new((vc, vs[k], vs[kn]))
                        f.smooth = True
                        f.material_index = 1

    add_leaf_rosette(bm, Vector((0, 0, height * 0.96)), height * 0.065, rng, n_fronds=5)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(MAT_TRUNK)
    obj.data.materials.append(fol_mat)
    link_obj(obj, COL_TREE_PROTOS)
    return obj

# Build 7 distinct Pennsylvania tree prototypes (~10-12m nominal height; scaled via Geometry Nodes)
build_deciduous_prototype("Proto_RedOak",       MAT_FOL_OAK,     height=11.5, crown_spread=0.44, crown_base=0.34, seed=101)
build_deciduous_prototype("Proto_SugarMaple",   MAT_FOL_MAPLE,   height=10.8, crown_spread=0.40, crown_base=0.32, seed=202)
build_deciduous_prototype("Proto_TulipPoplar",  MAT_FOL_POPLAR,  height=13.0, crown_spread=0.34, crown_base=0.40, seed=303)
build_deciduous_prototype("Proto_RedMaple",     MAT_FOL_RMAPLE,  height=9.8,  crown_spread=0.38, crown_base=0.30, seed=404)
build_evergreen_prototype("Proto_WhitePine",    MAT_FOL_WPINE,   height=12.5, base_spread=0.30, droop=0.10, seed=505)
build_evergreen_prototype("Proto_NorwaySpruce", MAT_FOL_SPRUCE,  height=11.5, base_spread=0.28, droop=0.22, seed=606)
build_evergreen_prototype("Proto_Hemlock",      MAT_FOL_HEMLOCK, height=10.5, base_spread=0.31, droop=0.18, seed=707)

# ------------------------------------------------------------------------------
# 7. Proposed 20-ft High, +/- 100-ft Wide Berm + Geometry Nodes Forest Scattering
# ------------------------------------------------------------------------------
def build_gn_tree_scatter_modifier(obj, mod_name, proto_col, density_attr, dist_min, density_max,
                                   scale_min, scale_max, seed, keep_emitter_mesh=True):
    """Attaches a procedural Geometry Nodes multi-species tree scatter modifier."""
    ng = bpy.data.node_groups.new(mod_name + "_Tree", 'GeometryNodeTree')
    ng.interface.new_socket(name="Geometry", in_out='INPUT',  socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    n_in   = ng.nodes.new("NodeGroupInput")
    n_out  = ng.nodes.new("NodeGroupOutput")

    # Read vertex density attribute
    n_attr = ng.nodes.new("GeometryNodeInputNamedAttribute")
    n_attr.data_type = 'FLOAT'
    n_attr.inputs["Name"].default_value = density_attr

    # Organic clustering noise modulation (breaks up uniform grids into natural PA groves)
    n_pos  = ng.nodes.new("GeometryNodeInputPosition")
    n_nois = ng.nodes.new("ShaderNodeTexNoise")
    n_nois.inputs["Scale"].default_value = 0.014
    n_nois.inputs["Detail"].default_value = 3.0
    ng.links.new(n_pos.outputs["Position"], n_nois.inputs["Vector"])

    n_mr   = ng.nodes.new("ShaderNodeMapRange")
    n_mr.inputs["From Min"].default_value = 0.28
    n_mr.inputs["From Max"].default_value = 0.72
    n_mr.inputs["To Min"].default_value = 0.48
    n_mr.inputs["To Max"].default_value = 1.00
    ng.links.new(n_nois.outputs["Fac"], n_mr.inputs["Value"])

    n_mul  = ng.nodes.new("ShaderNodeMath")
    n_mul.operation = 'MULTIPLY'
    ng.links.new(n_attr.outputs["Attribute"], n_mul.inputs[0])
    ng.links.new(n_mr.outputs["Result"], n_mul.inputs[1])

    # Poisson Disk point distribution (prevents overlapping trunks!)
    n_dist = ng.nodes.new("GeometryNodeDistributePointsOnFaces")
    n_dist.distribute_method = 'POISSON'
    n_dist.inputs["Distance Min"].default_value = dist_min
    n_dist.inputs["Density Max"].default_value  = density_max
    n_dist.inputs["Seed"].default_value         = seed
    ng.links.new(n_in.outputs["Geometry"], n_dist.inputs["Mesh"])
    ng.links.new(n_mul.outputs["Value"],   n_dist.inputs["Density Factor"])

    # Prototype collection (Separate Children = True for multi-species Pick Instance)
    n_col  = ng.nodes.new("GeometryNodeCollectionInfo")
    n_col.inputs["Collection"].default_value        = proto_col
    n_col.inputs["Separate Children"].default_value = True
    n_col.inputs["Reset Children"].default_value    = True

    def _enabled_sock(sockets, name):
        return next(s for s in sockets if s.name == name and s.enabled)

    # Random Z rotation + slight organic trunk lean (+/- 4 deg)
    n_rz = ng.nodes.new("FunctionNodeRandomValue")
    n_rz.data_type = 'FLOAT'
    _enabled_sock(n_rz.inputs, "Min").default_value = 0.0
    _enabled_sock(n_rz.inputs, "Max").default_value = math.tau
    n_rz.inputs["Seed"].default_value = seed + 11

    n_rx = ng.nodes.new("FunctionNodeRandomValue")
    n_rx.data_type = 'FLOAT'
    _enabled_sock(n_rx.inputs, "Min").default_value = -0.07
    _enabled_sock(n_rx.inputs, "Max").default_value =  0.07
    n_rx.inputs["Seed"].default_value = seed + 23

    n_ry = ng.nodes.new("FunctionNodeRandomValue")
    n_ry.data_type = 'FLOAT'
    _enabled_sock(n_ry.inputs, "Min").default_value = -0.07
    _enabled_sock(n_ry.inputs, "Max").default_value =  0.07
    n_ry.inputs["Seed"].default_value = seed + 37

    n_rot_c = ng.nodes.new("ShaderNodeCombineXYZ")
    ng.links.new(_enabled_sock(n_rx.outputs, "Value"), n_rot_c.inputs["X"])
    ng.links.new(_enabled_sock(n_ry.outputs, "Value"), n_rot_c.inputs["Y"])
    ng.links.new(_enabled_sock(n_rz.outputs, "Value"), n_rot_c.inputs["Z"])

    # Random scale (slight natural crown width vs height variation)
    n_sc_z = ng.nodes.new("FunctionNodeRandomValue")
    n_sc_z.data_type = 'FLOAT'
    _enabled_sock(n_sc_z.inputs, "Min").default_value = scale_min
    _enabled_sock(n_sc_z.inputs, "Max").default_value = scale_max
    n_sc_z.inputs["Seed"].default_value = seed + 47

    n_sc_xy_f = ng.nodes.new("FunctionNodeRandomValue")
    n_sc_xy_f.data_type = 'FLOAT'
    _enabled_sock(n_sc_xy_f.inputs, "Min").default_value = 0.88
    _enabled_sock(n_sc_xy_f.inputs, "Max").default_value = 1.14
    n_sc_xy_f.inputs["Seed"].default_value = seed + 59

    n_sc_xy = ng.nodes.new("ShaderNodeMath")
    n_sc_xy.operation = 'MULTIPLY'
    ng.links.new(_enabled_sock(n_sc_z.outputs, "Value"),    n_sc_xy.inputs[0])
    ng.links.new(_enabled_sock(n_sc_xy_f.outputs, "Value"), n_sc_xy.inputs[1])

    n_sc_c = ng.nodes.new("ShaderNodeCombineXYZ")
    ng.links.new(n_sc_xy.outputs["Value"],             n_sc_c.inputs["X"])
    ng.links.new(n_sc_xy.outputs["Value"],             n_sc_c.inputs["Y"])
    ng.links.new(_enabled_sock(n_sc_z.outputs, "Value"), n_sc_c.inputs["Z"])

    # Random species index across all prototypes in COL_TREE_PROTOS
    n_idx = ng.nodes.new("FunctionNodeRandomValue")
    n_idx.data_type = 'INT'
    _enabled_sock(n_idx.inputs, "Min").default_value = 0
    _enabled_sock(n_idx.inputs, "Max").default_value = max(0, len(proto_col.objects) - 1)
    n_idx.inputs["Seed"].default_value = seed + 71

    # Instance prototypes onto distributed points
    n_inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
    n_inst.inputs["Pick Instance"].default_value = True
    ng.links.new(n_dist.outputs["Points"],            n_inst.inputs["Points"])
    ng.links.new(n_col.outputs["Instances"],          n_inst.inputs["Instance"])
    ng.links.new(_enabled_sock(n_idx.outputs, "Value"), n_inst.inputs["Instance Index"])
    ng.links.new(n_rot_c.outputs["Vector"],           n_inst.inputs["Rotation"])
    ng.links.new(n_sc_c.outputs["Vector"],            n_inst.inputs["Scale"])

    if keep_emitter_mesh:
        n_join = ng.nodes.new("GeometryNodeJoinGeometry")
        ng.links.new(n_in.outputs["Geometry"],    n_join.inputs["Geometry"])
        ng.links.new(n_inst.outputs["Instances"], n_join.inputs["Geometry"])
        ng.links.new(n_join.outputs["Geometry"],  n_out.inputs["Geometry"])
    else:
        ng.links.new(n_inst.outputs["Instances"], n_out.inputs["Geometry"])

    mod = obj.modifiers.new(name=mod_name, type='NODES')
    mod.node_group = ng
    return obj

def build_berm_and_gn_forest():
    # A. Smooth curved 20-ft high, +/- 100-ft wide landscaped earthen berm
    xy_pts = [uv_to_xy(u, v) for u, v in BERM_UV_PTS]
    berm_dense = []
    for i in range(len(xy_pts) - 1):
        p0 = Vector((xy_pts[i][0], xy_pts[i][1]))
        p1 = Vector((xy_pts[i + 1][0], xy_pts[i + 1][1]))
        steps = max(2, int((p1 - p0).length / 10.0))
        for s in range(steps):
            p = p0.lerp(p1, s / steps)
            berm_dense.append((p.x, p.y))
    berm_dense.append(xy_pts[-1])

    # 8-point rounded civil earthwork cross-section (tucks cleanly into hillside)
    profile = [
        (-BERM_HALF_BASE_M * 1.15, -1.80, 0.0),
        (-BERM_HALF_BASE_M * 0.80,  0.65, 0.35),
        (-BERM_HALF_CREST_M * 1.45, BERM_HEIGHT_M * 0.86, 0.85),
        (-BERM_HALF_CREST_M * 0.70, BERM_HEIGHT_M, 1.00),
        ( BERM_HALF_CREST_M * 0.70, BERM_HEIGHT_M, 1.00),
        ( BERM_HALF_CREST_M * 1.45, BERM_HEIGHT_M * 0.86, 0.85),
        ( BERM_HALF_BASE_M * 0.80,  0.65, 0.35),
        ( BERM_HALF_BASE_M * 1.15, -1.80, 0.0),
    ]
    bm = bmesh.new()
    rings = []
    berm_dens_vals = []
    for idx, (px, py) in enumerate(berm_dense):
        if idx == 0:
            tx, ty = berm_dense[1][0] - px, berm_dense[1][1] - py
        elif idx == len(berm_dense) - 1:
            tx, ty = px - berm_dense[-2][0], py - berm_dense[-2][1]
        else:
            tx, ty = berm_dense[idx + 1][0] - berm_dense[idx - 1][0], berm_dense[idx + 1][1] - berm_dense[idx - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        ring = []
        for off, dz, dens in profile:
            wx, wy = px + nx * off, py + ny * off
            ring.append(bm.verts.new((wx, wy, get_elev_xy(wx, wy) + dz)))
            berm_dens_vals.append(dens)
        rings.append(ring)

    for i in range(len(rings) - 1):
        for k in range(len(profile) - 1):
            f = bm.faces.new((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]))
            f.smooth = True

    mesh = bpy.data.meshes.new("Langan_20ft_Berm_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    attr_b = mesh.attributes.new(name="berm_tree_density", type='FLOAT', domain='POINT')
    attr_b.data.foreach_set("value", berm_dens_vals)

    berm_obj = bpy.data.objects.new("Langan_20ft_High_100ft_Wide_Berm", mesh)
    berm_obj.data.materials.append(MAT_BERM_GRASS)
    link_obj(berm_obj, COL_BERM)

    # Geometry Nodes dense multi-species screening trees on the 20-ft berm (25-34 ft placeholder scale)
    # Prototypes average ~11.2m tall -> scale 0.68..0.94 gives 7.6m..10.5m (25..34 ft)!
    build_gn_tree_scatter_modifier(
        berm_obj, "GN_Berm_Tree_Screen", COL_TREE_PROTOS, "berm_tree_density",
        dist_min=5.8, density_max=0.042, scale_min=0.68, scale_max=0.94,
        seed=101, keep_emitter_mesh=True
    )

    # B. Satellite-guided Peninsula Hills & Western Ridge Forest via Geometry Nodes
    # Load 4K satellite image pixels to match real forested hills vs cleared yards/meadows!
    sat_img = bpy.data.images.get("sat_site_3857_4k.png")
    if sat_img is None:
        sat_path = os.path.join(GIS_DIR, "sat_site_3857_4k.png")
        sat_img = bpy.data.images.load(sat_path)
    sat_w, sat_h = sat_img.size
    # Read pixels as (H, W, 4) float32 array (Blender image pixels start at bottom-left, v=0 at bottom)
    sat_px = np.empty(sat_w * sat_h * 4, dtype=np.float32)
    sat_img.pixels.foreach_get(sat_px)
    sat_rgb = sat_px.reshape((sat_h, sat_w, 4))[:, :, :3]

    # Precompute home exclusion points, road segments, and berm segments for fast vectorized masking
    home_xy = []
    for b in OSM_BLDGS:
        u, v = b["u"], b["v"]
        if modeled_home(u, v):
            home_xy.append(uv_to_xy(u, v))
    home_xy = np.array(home_xy, dtype=np.float32) if home_xy else np.zeros((0, 2), dtype=np.float32)

    road_pts = []
    for _, rpts, _ in ROAD_SPECS:
        rxy = [uv_to_xy(u, v) for u, v in rpts]
        for i in range(len(rxy) - 1):
            p0, p1 = Vector(rxy[i]), Vector(rxy[i + 1])
            steps = max(2, int((p1 - p0).length / 10.0))
            for s in range(steps + 1):
                p = p0.lerp(p1, s / steps)
                road_pts.append((p.x, p.y))
    road_pts = np.array(road_pts, dtype=np.float32)
    berm_pts_np = np.array(berm_dense, dtype=np.float32)

    # Build lightweight emitter grid matching graded terrain (220 x 156 = 34k faces, very fast GN!)
    fnx, fny = 220, 156
    u_vec = np.linspace(0.0, 1.0, fnx, dtype=np.float32)
    v_vec = np.linspace(0.0, 1.0, fny, dtype=np.float32)
    uu, vv = np.meshgrid(u_vec, v_vec)
    xx = (uu - 0.5) * WIDTH_M
    yy = (0.5 - vv) * HEIGHT_M

    # Sample satellite color at each emitter vertex (note Blender image row 0 is bottom = v=1.0)
    px_i = np.clip((uu * (sat_w - 1)).astype(np.int32), 0, sat_w - 1)
    px_j = np.clip(((1.0 - vv) * (sat_h - 1)).astype(np.int32), 0, sat_h - 1)
    rgb = sat_rgb[px_j, px_i]
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    exg = rgb[:, :, 1] - 0.5 * (rgb[:, :, 0] + rgb[:, :, 2])

    # Forest density from satellite dark-green canopy signature
    dens = np.where((lum < 0.23) & (exg > 0.055), 1.00,
           np.where((lum < 0.29) & (exg > 0.042), 0.62,
           np.where((lum < 0.35) & (exg > 0.032), 0.22, 0.0)))
    dens = dens.astype(np.float32)

    # Sample graded terrain elevation & mask out Youghiogheny River channel
    zz = np.zeros_like(xx, dtype=np.float32)
    for j in range(fny):
        for i in range(fnx):
            zz[j, i] = get_elev_m(float(uu[j, i]), float(vv[j, i]))
    z_water = 2.05 + 1.40 * (0.55 * uu + 0.45 * vv)
    dens = np.where(zz < z_water + 3.2, 0.0, dens)

    # Mask out all graded pads (+12m clearance), while BOOSTING screening trees along outer cut/fill embankment toes!
    for p in GRADED_PADS.values():
        dist = pad_outside_distance(p, xx, yy)
        # Clear pad interior + perimeter service aisle
        dens = np.where(dist < 13.0, 0.0, dens)
        # Lush screening tree belt along outer graded embankment slopes (softens transitions in View 2 & View 4!)
        if p["kind"] in ("bloom", "dc", "engine"):
            belt = (dist >= 15.0) & (dist <= 46.0) & (zz > z_water + 4.5)
            dens = np.where(belt, np.maximum(dens, 0.88), dens)

    # Mask out 20-ft berm footprint (berm has its own dedicated GN scatter)
    pts_flat = np.stack([xx.ravel(), yy.ravel()], axis=1)
    d2_berm = np.min(((pts_flat[:, None, :] - berm_pts_np[None, :, :]) ** 2).sum(axis=2), axis=1).reshape(xx.shape)
    dens = np.where(d2_berm < (BERM_HALF_BASE_M * 1.15) ** 2, 0.0, dens)

    # Mask out campus access roads (+11m clearance)
    d2_road = np.min(((pts_flat[:, None, :] - road_pts[None, :, :]) ** 2).sum(axis=2), axis=1).reshape(xx.shape)
    dens = np.where(d2_road < 12.0 ** 2, 0.0, dens)

    # The sketch shows the northeast block as the enclosed-engine yard, not remaining woods.
    # The scatter grid is coarse, so clear a margin past the traced edge as well as the interior.
    engine_yard_xy = [uv_to_xy(u, v) for u, v in ENGINE_YARD_UV]
    engine_clear = points_in_poly(xx, yy, engine_yard_xy) | (poly_edge_distance(xx, yy, engine_yard_xy) < 24.0)
    dens = np.where(engine_clear, 0.0, dens)

    # Mask out residential home yards (+13m around every OSM home, keeping neighborhood shade trees between houses)
    if len(home_xy) > 0:
        # Chunked distance check to keep RAM tiny
        min_d2_home = np.full(len(pts_flat), 1e12, dtype=np.float32)
        chunk = 128
        for s in range(0, len(home_xy), chunk):
            sub = home_xy[s:s + chunk]
            d2 = np.min(((pts_flat[:, None, :] - sub[None, :, :]) ** 2).sum(axis=2), axis=1)
            min_d2_home = np.minimum(min_d2_home, d2)
        dens = np.where(min_d2_home.reshape(xx.shape) < 13.5 ** 2, 0.0, dens)

    # Sightline clearance from 26 Oak Drive toward DC_10
    c2_x, c2_y = uv_to_xy(VIEW2_CAM_U, VIEW2_CAM_V)
    t2_x, t2_y = uv_to_xy(VIEW2_TGT_U, VIEW2_TGT_V)
    v2_dx, v2_dy = t2_x - c2_x, t2_y - c2_y
    v2_len = math.hypot(v2_dx, v2_dy)
    ux_c2, uy_c2 = v2_dx / v2_len, v2_dy / v2_len
    rx_c2 = xx - c2_x
    ry_c2 = yy - c2_y
    dist_c2 = np.sqrt(rx_c2 * rx_c2 + ry_c2 * ry_c2)
    along_c2 = rx_c2 * ux_c2 + ry_c2 * uy_c2
    perp_c2  = np.abs(-rx_c2 * uy_c2 + ry_c2 * ux_c2)
    # Keep the closest house and the sightline open in front of the lens
    in_c2_clear = (dist_c2 < 52.0) | ((along_c2 > 0.0) & (along_c2 < 190.0) & (perp_c2 < along_c2 * 0.28 + 16.0))
    dens = np.where(in_c2_clear, 0.0, dens)

    # Slightly thin distant outer edges (beyond peninsula & immediate hills) so total instance count stays crisp & fast
    edge_fade = np.clip((np.minimum(np.minimum(uu, 1.0 - uu), np.minimum(vv, 1.0 - vv)) - 0.02) / 0.06, 0.0, 1.0)
    dens *= edge_fade

    # Build emitter mesh for Geometry Nodes forest scatter
    bm_f = bmesh.new()
    fgrid = []
    for j in range(fny):
        row = []
        for i in range(fnx):
            row.append(bm_f.verts.new((float(xx[j, i]), float(yy[j, i]), float(zz[j, i]) - 0.25)))
        fgrid.append(row)
    for j in range(fny - 1):
        for i in range(fnx - 1):
            bm_f.faces.new((fgrid[j][i], fgrid[j + 1][i], fgrid[j + 1][i + 1], fgrid[j][i + 1]))

    fmesh = bpy.data.meshes.new("Peninsula_Forest_Emitter_Mesh")
    bm_f.to_mesh(fmesh)
    bm_f.free()
    attr_f = fmesh.attributes.new(name="tree_density", type='FLOAT', domain='POINT')
    attr_f.data.foreach_set("value", dens.ravel().tolist())

    forest_obj = bpy.data.objects.new("Peninsula_Hills_Forest_GN", fmesh)
    link_obj(forest_obj, COL_BERM)

    # Geometry Nodes peninsula & ridge forest scatter (Poisson disk ~10.5m spacing -> ~7,500-9,500 trees!)
    build_gn_tree_scatter_modifier(
        forest_obj, "GN_Peninsula_Forest_Scatter", COL_TREE_PROTOS, "tree_density",
        dist_min=10.5, density_max=0.011, scale_min=0.82, scale_max=1.42,
        seed=404, keep_emitter_mesh=False
    )
    return berm_obj, forest_obj

BERM_OBJ, FOREST_OBJ = build_berm_and_gn_forest()

# ------------------------------------------------------------------------------
# 8. Detailed OSM Residential Homes (Clapboard Siding, Gable/Hip Shingle Roofs,
#    Window Trim/Glazing, Foundations, Chimneys & Foreground Porches)
# ------------------------------------------------------------------------------
def add_gable_roof_to_bmesh(bm_roof, bm_trim, x, y, z_eave, sx, sy, ridge_h, ca, sa):
    """True pitched gable roof with eaves overhang & crisp white fascia trim."""
    oh = 0.65
    hx, hy = sx * 0.5 + oh, sy * 0.5 + oh
    pts_local = [
        (-hx, -hy, 0.0), ( hx, -hy, 0.0), ( hx,  hy, 0.0), (-hx,  hy, 0.0),  # 0..3 eaves
        (-hx,  0.0, ridge_h), ( hx,  0.0, ridge_h),                          # 4..5 ridge
    ]
    def to_w(p):
        return (x + p[0] * ca - p[1] * sa, y + p[0] * sa + p[1] * ca, z_eave + p[2])

    vs = [bm_roof.verts.new(to_w(p)) for p in pts_local]
    # Two pitched roof slopes + two gable ends + soffit underside
    bm_roof.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm_roof.faces.new((vs[2], vs[3], vs[4], vs[5]))
    bm_roof.faces.new((vs[0], vs[4], vs[3]))
    bm_roof.faces.new((vs[1], vs[2], vs[5]))
    bm_roof.faces.new((vs[3], vs[2], vs[1], vs[0]))

    # Thin white fascia trim along eaves
    for side in (-1, 1):
        ret = bmesh.ops.create_cube(bm_trim, size=1.0)
        for vt in ret["verts"]:
            px = vt.co.x * (sx + oh * 2.05)
            py = side * (hy + 0.05) + vt.co.y * 0.14
            pz = vt.co.z * 0.28
            vt.co.x = x + px * ca - py * sa
            vt.co.y = y + px * sa + py * ca
            vt.co.z = z_eave - 0.05 + pz

def add_hip_roof_to_bmesh(bm_roof, bm_trim, x, y, z_eave, sx, sy, ridge_h, ca, sa):
    """Architectural hip roof with eaves overhang & white fascia trim."""
    oh = 0.65
    hx, hy = sx * 0.5 + oh, sy * 0.5 + oh
    rx = max(0.8, hx - hy * 0.72)
    pts_local = [
        (-hx, -hy, 0.0), ( hx, -hy, 0.0), ( hx,  hy, 0.0), (-hx,  hy, 0.0),
        (-rx, 0.0, ridge_h), ( rx, 0.0, ridge_h),
    ]
    def to_w(p):
        return (x + p[0] * ca - p[1] * sa, y + p[0] * sa + p[1] * ca, z_eave + p[2])

    vs = [bm_roof.verts.new(to_w(p)) for p in pts_local]
    bm_roof.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm_roof.faces.new((vs[2], vs[3], vs[4], vs[5]))
    bm_roof.faces.new((vs[0], vs[4], vs[3]))
    bm_roof.faces.new((vs[1], vs[2], vs[5]))
    bm_roof.faces.new((vs[3], vs[2], vs[1], vs[0]))

    for side in (-1, 1):
        ret = bmesh.ops.create_cube(bm_trim, size=1.0)
        for vt in ret["verts"]:
            px = vt.co.x * (sx + oh * 2.05)
            py = side * (hy + 0.05) + vt.co.y * 0.14
            pz = vt.co.z * 0.28
            vt.co.x = x + px * ca - py * sa
            vt.co.y = y + px * sa + py * ca
            vt.co.z = z_eave - 0.05 + pz

def build_nearby_homes():
    rng = random.Random(77)
    bm_walls = [bmesh.new() for _ in MAT_HOME_WALLS]
    bm_roofs = [bmesh.new() for _ in MAT_HOME_ROOFS]
    bm_trim  = bmesh.new()
    bm_found = bmesh.new()
    bm_win   = bmesh.new()
    bm_chim  = bmesh.new()
    count = 0

    for b in OSM_BLDGS:
        u, v = b["u"], b["v"]
        if not modeled_home(u, v):
            continue
        x, y = uv_to_xy(u, v)
        z = get_elev_m(u, v)
        w_idx = rng.randint(0, len(bm_walls) - 1)
        r_idx = rng.randint(0, len(bm_roofs) - 1)
        sx = rng.uniform(11.0, 15.0)
        sy = rng.uniform(8.2, 11.2)
        sh = rng.uniform(5.6, 7.0)       # ~25 ft total with pitched roof (placeholder)
        ridge_h = rng.uniform(2.6, 3.6)
        rot = rng.uniform(-0.38, 0.38)
        ca, sa = math.cos(rot), math.sin(rot)

        # Embedded concrete/block foundation skirt (zero floating corners on PA slopes)
        ret_f = bmesh.ops.create_cube(bm_found, size=1.0)
        for vt in ret_f["verts"]:
            px, py = vt.co.x * (sx + 0.15), vt.co.y * (sy + 0.15)
            vt.co.x = x + px * ca - py * sa
            vt.co.y = y + px * sa + py * ca
            vt.co.z = z - 3.6 + (vt.co.z + 0.5) * 4.4

        # Main clapboard/brick house body
        ret = bmesh.ops.create_cube(bm_walls[w_idx], size=1.0)
        for vt in ret["verts"]:
            px, py = vt.co.x * sx, vt.co.y * sy
            vt.co.x = x + px * ca - py * sa
            vt.co.y = y + px * sa + py * ca
            vt.co.z = z + 0.65 + (vt.co.z + 0.5) * (sh - 0.65)

        # Varied gable & hip architectural shingle roofs with overhangs & white fascia
        if rng.random() < 0.62:
            add_gable_roof_to_bmesh(bm_roofs[r_idx], bm_trim, x, y, z + sh, sx, sy, ridge_h, ca, sa)
        else:
            add_hip_roof_to_bmesh(bm_roofs[r_idx], bm_trim, x, y, z + sh, sx, sy, ridge_h, ca, sa)

        # Brick chimney on ~65% of homes
        if rng.random() < 0.65:
            chx = rng.choice([-1, 1]) * sx * 0.28
            chy = rng.choice([-1, 1]) * sy * 0.22
            ret_ch = bmesh.ops.create_cube(bm_chim, size=1.0)
            for vt in ret_ch["verts"]:
                px, py = chx + vt.co.x * 0.95, chy + vt.co.y * 0.95
                vt.co.x = x + px * ca - py * sa
                vt.co.y = y + px * sa + py * ca
                vt.co.z = z + sh * 0.7 + (vt.co.z + 0.5) * (ridge_h + 1.9)

        # Detailed multi-window facades + white trim + attached garage/porch for foreground western ridge homes
        near_sightline = (0.24 <= u <= 0.355 and 0.28 <= v <= 0.58) or (0.37 <= u <= 0.42 and 0.15 <= v <= 0.22)
        if near_sightline:
            for story_z in (z + 2.3, z + sh - 1.55):
                for wx_f in (-0.30, 0.0, 0.30):
                    for side in (-1, 1):
                        # White window frame
                        ret_fr = bmesh.ops.create_cube(bm_trim, size=1.0)
                        for vt in ret_fr["verts"]:
                            px = wx_f * sx + vt.co.x * 1.45
                            py = side * (sy * 0.5 + 0.04) + vt.co.y * 0.14
                            vt.co.x = x + px * ca - py * sa
                            vt.co.y = y + px * sa + py * ca
                            vt.co.z = story_z + vt.co.z * 1.48
                        # Reflective window glass pane
                        ret_gl = bmesh.ops.create_cube(bm_win, size=1.0)
                        for vt in ret_gl["verts"]:
                            px = wx_f * sx + vt.co.x * 1.18
                            py = side * (sy * 0.5 + 0.08) + vt.co.y * 0.10
                            vt.co.x = x + px * ca - py * sa
                            vt.co.y = y + px * sa + py * ca
                            vt.co.z = story_z + vt.co.z * 1.22
            # End-wall windows (so View 2 foreground home shows crisp side facade detail!)
            for side_x in (-1, 1):
                for wy_f in (-0.24, 0.24):
                    ret_gl = bmesh.ops.create_cube(bm_win, size=1.0)
                    for vt in ret_gl["verts"]:
                        px = side_x * (sx * 0.5 + 0.07) + vt.co.x * 0.10
                        py = wy_f * sy + vt.co.y * 1.18
                        vt.co.x = x + px * ca - py * sa
                        vt.co.y = y + px * sa + py * ca
                        vt.co.z = z + sh - 1.55 + vt.co.z * 1.22
                    ret_fr = bmesh.ops.create_cube(bm_trim, size=1.0)
                    for vt in ret_fr["verts"]:
                        px = side_x * (sx * 0.5 + 0.03) + vt.co.x * 0.14
                        py = wy_f * sy + vt.co.y * 1.45
                        vt.co.x = x + px * ca - py * sa
                        vt.co.y = y + px * sa + py * ca
                        vt.co.z = z + sh - 1.55 + vt.co.z * 1.48
        count += 1

    for idx, (bmm, mat) in enumerate(zip(bm_walls, MAT_HOME_WALLS)):
        m = bpy.data.meshes.new(f"OSM_Homes_Wall_{idx}_Mesh")
        bmm.to_mesh(m); bmm.free()
        o = bpy.data.objects.new(f"OSM_Homes_Wall_{idx}", m)
        o.data.materials.append(mat)
        link_obj(o, COL_HOMES)

    for idx, (bmm, mat) in enumerate(zip(bm_roofs, MAT_HOME_ROOFS)):
        m = bpy.data.meshes.new(f"OSM_Homes_Roof_{idx}_Mesh")
        bmm.to_mesh(m); bmm.free()
        o = bpy.data.objects.new(f"OSM_Homes_Roof_{idx}", m)
        o.data.materials.append(mat)
        link_obj(o, COL_HOMES)

    for name, bmm, mat in [
        ("OSM_Homes_Trim",       bm_trim,  MAT_HOME_TRIM),
        ("OSM_Homes_Foundation", bm_found, MAT_HOME_FOUND),
        ("OSM_Homes_Windows",    bm_win,   MAT_HOME_WIN),
        ("OSM_Homes_Chimneys",   bm_chim,  MAT_HOME_CHIM),
    ]:
        m = bpy.data.meshes.new(name + "_Mesh")
        bmm.to_mesh(m); bmm.free()
        o = bpy.data.objects.new(name, m)
        o.data.materials.append(mat)
        link_obj(o, COL_HOMES)

    print(f"[Homes] Built {count} detailed OSM residential homes")

build_nearby_homes()

# ------------------------------------------------------------------------------
# 9. Illustrative Distance-Ring & Setback Overlays (View 3 Top-Down Only)
#    Elevated cleanly above 3D tree canopy & shadow-disabled so View 3 stays crisp
# ------------------------------------------------------------------------------
def build_terrain_ring(name, center_u, center_v, radius_ft, width_m, mat, segs=220):
    cx, cy = uv_to_xy(center_u, center_v)
    r_m = radius_ft * FT_TO_M
    bm = bmesh.new()
    inner_v, outer_v = [], []
    for k in range(segs):
        ang = math.tau * k / segs
        ca, sa = math.cos(ang), math.sin(ang)
        xi, yi = cx + (r_m - width_m * 0.5) * ca, cy + (r_m - width_m * 0.5) * sa
        xo, yo = cx + (r_m + width_m * 0.5) * ca, cy + (r_m + width_m * 0.5) * sa
        inner_v.append(bm.verts.new((xi, yi, get_elev_xy(xi, yi) + 22.0)))
        outer_v.append(bm.verts.new((xo, yo, get_elev_xy(xo, yo) + 22.0)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((inner_v[k], outer_v[k], outer_v[kn], inner_v[kn]))
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    obj.visible_shadow = False
    link_obj(obj, COL_RINGS)

RING_CENTER_U, RING_CENTER_V = 0.455, 0.455
build_terrain_ring("Ring_100ft_Setback",    RING_CENTER_U, RING_CENTER_V,  100.0, 5.2, MAT_RING_100)
build_terrain_ring("Ring_250ft_Zone",       RING_CENTER_U, RING_CENTER_V,  250.0, 6.2, MAT_RING_250)
build_terrain_ring("Ring_500ft_Zone",       RING_CENTER_U, RING_CENTER_V,  500.0, 7.6, MAT_RING_500)
build_terrain_ring("Ring_1000ft_NoiseMax",  RING_CENTER_U, RING_CENTER_V, 1000.0, 9.6, MAT_RING_1000)
build_terrain_ring("Ring_1500ft_LanganBuf", RING_CENTER_U, RING_CENTER_V, 1500.0, 8.6, MAT_RING_1500)

build_ribbon("Western_Property_Line", PROPERTY_LINE_UV, 6.8, 22.0, MAT_RING_100, COL_RINGS, cast_shadow=False)

# ------------------------------------------------------------------------------
# 10. Cameras (Exact Community Package Framing)
# ------------------------------------------------------------------------------
def make_camera(name, loc_xyz, target_xyz, lens_mm=34.0, ortho=False, ortho_scale=3100.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.clip_start = 1.0
    cam_data.clip_end = 30000.0  # far enough for the low-res horizon skirt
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

# Cam 1: Aerial overview pulled back far enough to keep the northeast engine yard,
# both Bloom yards, the central power building, the berm, and the river horseshoe in frame.
cam1 = make_camera("Cam_01_Aerial_Overview",
                   (-1750.0, -1450.0, 1180.0),
                   (180.0, 80.0, 50.0),
                   lens_mm=32.0)

# Cam 2: Nearest home to a data center building on the data center side of
# the river. 26 Oak Drive, Buena Vista, is 1,807 ft from the DC_10 wall.
c2_x, c2_y = uv_to_xy(VIEW2_CAM_U, VIEW2_CAM_V)
c2_z = get_elev_m(VIEW2_CAM_U, VIEW2_CAM_V)
t2_x, t2_y = uv_to_xy(VIEW2_TGT_U, VIEW2_TGT_V)
t2_z = get_elev_m(VIEW2_TGT_U, VIEW2_TGT_V)
cam2 = make_camera("Cam_02_Nearest_Home_Sightline",
                   (c2_x, c2_y, c2_z + 14.0),
                   (t2_x, t2_y, t2_z + 8.0),
                   lens_mm=28.0)

# Cam 3: Georeferenced Top-Down Orthographic Map View
# Frame chosen so the campus and the Oak Drive neighborhood read cleanly.
c3_x, c3_y = uv_to_xy(0.51, 0.44)
cam3 = make_camera("Cam_03_Noise_Contours_TopDown",
                   (c3_x, c3_y, cz_site + 2600.0),
                   (c3_x, c3_y, cz_site),
                   ortho=True, ortho_scale=3100.0)

# Cam 4: Power close-up. Pulled back and aimed between the Bloom yards, the central
# engine building, and the near edge of the northeast engine halls.
c4_x, c4_y = uv_to_xy(0.28, 0.68)
c4_z = get_elev_m(0.28, 0.68)
t4_x, t4_y = uv_to_xy(0.58, 0.40)
t4_z = get_elev_m(0.58, 0.40)
cam4 = make_camera("Cam_04_Power_and_Berm_Closeup",
                   (c4_x, c4_y, c4_z + 340.0),
                   (t4_x, t4_y, t4_z + 10.0),
                   lens_mm=32.0)

scene.camera = cam1
blend_path = os.path.join(BASE_DIR, os.environ.get("HENDERSON_BLEND", "elizabeth_twp_datacenter.blend"))
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("[Blend] Saved upgraded 4K Metal/GN scene:", blend_path)

# ------------------------------------------------------------------------------
# 11. Export Clean .glb & .fbx for Twinmotion Drone Flythrough (exports/)
# ------------------------------------------------------------------------------
def export_twinmotion_assets():
    """Exports clean GLB (with GPU-instanced GN trees) & Twinmotion-ready FBX (site + berm)."""
    prev_rings_vp = COL_RINGS.hide_viewport
    prev_rings_rd = COL_RINGS.hide_render
    COL_RINGS.hide_viewport = True
    COL_RINGS.hide_render   = True
    COL_TREE_PROTOS.hide_viewport = True
    COL_TREE_PROTOS.hide_render   = True

    # 1. Clean .glb (includes packed 4K satellite image, PBR materials, cameras & GPU-instanced GN trees!)
    glb_path = os.path.join(EXPORT_DIR, "elizabeth_twp_datacenter.glb")
    print(f"[Export] Writing Twinmotion GLB: {glb_path}")
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_visible=True,
        export_apply=False,
        export_gn_mesh=True,
        export_gpu_instances=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_cameras=True,
        export_lights=False,
        export_yup=True,
    )
    print(f"[Export] GLB saved ({os.path.getsize(glb_path) / (1024*1024):.1f} MB)")

    # 2. Clean .fbx for Twinmotion (site terrain, river, roads, buildings, power yards, berm, OSM homes & cameras;
    #    hide GN scatter forest emitter during FBX export so Twinmotion can cleanly paint native SpeedTree forest
    #    without a massive unrealized/exploded mesh, while keeping the 20-ft berm earthwork intact!)
    prev_forest_vp = FOREST_OBJ.hide_viewport
    FOREST_OBJ.hide_viewport = True
    # Temporarily disable GN modifier on berm for clean earthwork mesh in FBX (GLB already carries all instanced trees)
    berm_mod = BERM_OBJ.modifiers.get("GN_Berm_Tree_Screen")
    prev_berm_mod = berm_mod.show_viewport if berm_mod else True
    if berm_mod:
        berm_mod.show_viewport = False

    fbx_path = os.path.join(EXPORT_DIR, "elizabeth_twp_datacenter.fbx")
    print(f"[Export] Writing Twinmotion FBX: {fbx_path}")

    # Blender's FBX exporter only embeds image textures wired directly to Principled BSDF Base Color;
    # temporarily bypass the procedural turf/grass blend nodes on the terrain material during FBX export.
    sat_mat = bpy.data.materials.get("Mat_ESRI_Satellite_4K")
    saved_base_from = None
    if sat_mat and sat_mat.use_nodes:
        nt_s = sat_mat.node_tree
        bsdf_s = nt_s.nodes.get("Principled BSDF")
        tex_s = next((n for n in nt_s.nodes if n.type == 'TEX_IMAGE'), None)
        if bsdf_s and tex_s and bsdf_s.inputs["Base Color"].links:
            saved_base_from = bsdf_s.inputs["Base Color"].links[0].from_socket
            nt_s.links.new(tex_s.outputs["Color"], bsdf_s.inputs["Base Color"])

    try:
        bpy.ops.export_scene.fbx(
            filepath=fbx_path,
            use_visible=True,
            object_types={'MESH', 'CAMERA'},
            use_mesh_modifiers=True,
            mesh_smooth_type='FACE',
            path_mode='COPY',
            embed_textures=True,
            bake_anim=False,
            apply_scale_options='FBX_SCALE_ALL',
            axis_forward='-Z',
            axis_up='Y',
        )
    finally:
        if sat_mat and sat_mat.use_nodes and saved_base_from is not None:
            nt_s = sat_mat.node_tree
            bsdf_s = nt_s.nodes.get("Principled BSDF")
            if bsdf_s:
                nt_s.links.new(saved_base_from, bsdf_s.inputs["Base Color"])
    print(f"[Export] FBX saved ({os.path.getsize(fbx_path) / (1024*1024):.1f} MB)")

    # Restore exact visibility & modifiers
    if berm_mod:
        berm_mod.show_viewport = prev_berm_mod
    FOREST_OBJ.hide_viewport = prev_forest_vp
    COL_RINGS.hide_viewport  = prev_rings_vp
    COL_RINGS.hide_render    = prev_rings_rd

if not CLI["skip_export"]:
    export_twinmotion_assets()

# ------------------------------------------------------------------------------
# 12. Render All 4 Views at 4K UHD (3840x2160)
# ------------------------------------------------------------------------------
ALL_RENDERS = [
    (1, "raw_01_aerial_overview_hq.png",        cam1, False, 0.19),
    (2, "raw_02_nearest_home_sightline_hq.png", cam2, False, 0.14),
    (3, "raw_03_noise_contours_topdown_hq.png", cam3, False, 0.00),  # Dec 29, 2026: rings off; View 3 acoustics are the modeled radiating field composited by annotate_renders.py,
    (4, "raw_04_power_and_berm_closeup_hq.png", cam4, False, 0.16),
]

if not CLI["skip_render"]:
    for view_id, fname, cam, show_rings, haze_fac in ALL_RENDERS:
        if view_id not in CLI["views"]:
            continue
        COL_RINGS.hide_render = not show_rings
        c_mul.inputs[1].default_value = haze_fac
        scene.camera = cam
        out_path = os.path.join(RENDER_DIR, fname)
        scene.render.filepath = out_path
        print(f"[Render] View {view_id} ({CLI['res_x']}x{CLI['res_y']}, {scene.cycles.samples} samples, rings={show_rings}) -> {fname}", flush=True)
        _t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        _dt = time.perf_counter() - _t0
        print(f"[Render] Finished View {view_id} in {_dt:.1f}s: {out_path}", flush=True)

COL_RINGS.hide_render = False
c_mul.inputs[1].default_value = 0.18
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("ALL 4K BUILDS, EXPORTS & RENDERS COMPLETE")
