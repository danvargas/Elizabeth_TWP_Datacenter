"""Illustrative acoustic radiation field for View 3, OPTION 2 layout.

Adapted Dec 30, 2026 from acoustic_field_git.py (Option 1). The Option 1
version hardcodes Option 1 source positions; this version builds every
source from gis/langan_layout_opt2.json so the field and the home stats
match Option 2 geometry:

- DC rooftop chiller plants at each Option 2 DC pad center/rotation.
- NE engine halls: same stylized 5-hall cluster as Option 1 (anchor
  84 dBA @10 m per hall), centered on the Option 2 engine yard centroid,
  aligned to the yard axis (rot 132.86, line direction -47.14 deg).
- Central power halls at the Option 2 power pad (anchor 82).
- Bloom yards at the Option 2 yard centroids/rotations, source spread
  0.6 x the traced yard polygon extents (Option 1 used hand-shrunk
  spreads of about 0.55-0.68 x its polygon extents), anchor 68.

Home stats are computed over data-center-side-of-the-river homes only,
classified by a DEM water-mask flood fill (land connected to the site
component). The classifier plus the Option 1 source set reproduces the
published Option 1 dBA stats exactly (loudest 60.5 dBA, median 54.0 dBA,
loudest western 60.5 dBA) with 842 same-side homes vs the published 839
(a 3-home classification nuance that moves no stat by 0.1 dB); see the
VALIDATION printout when run.

Model: distributed point sources, free-field spherical spreading
(-6 dB per doubling), energetic summation. Planning assumptions only.
NOT a licensed acoustic study.
"""
import json, math, os
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = os.path.dirname(os.path.abspath(__file__))
W_M, H_M = 4076.0, 2894.3
def uv_to_xy(u, v): return ((u - 0.5) * W_M, (0.5 - v) * H_M)

CX, CY = uv_to_xy(0.51, 0.44)  # git cam3 frame (Dec 29, 2026)
FRAME_W, FRAME_H = 3100.0, 3100.0 * 2160.0 / 3840.0
IMG_W, IMG_H = 3840, 2160

LAYOUT = json.load(open(os.path.join(BASE, "gis", "langan_layout_opt2.json")))

def rot_pt(cx, cy, lx, ly, rot_deg):
    r = math.radians(rot_deg)
    return (cx + lx * math.cos(r) - ly * math.sin(r),
            cy + lx * math.sin(r) + ly * math.cos(r))

POINTS = []
def add_grid(cx, cy, rot, xs, ys, total_L10, group, calib=6.0, points=None):
    n = len(xs) * len(ys)
    lp = total_L10 - 10.0 * math.log10(n) + calib
    for lx in xs:
        for ly in ys:
            x, y = rot_pt(cx, cy, lx, ly, rot)
            (POINTS if points is None else points).append((x, y, lp, group))

# --- Option 2 sources, layout-driven ---
# NE engine halls: 5-hall cluster on the Option 2 engine yard axis
_eng = LAYOUT["engine"]
ecx, ecy = uv_to_xy(_eng["u"], _eng["v"])
_line_rot = _eng["rot"] - 180.0  # 132.86 -> -47.14 deg line direction
for k in (-304.0, -152.0, 0.0, 152.0, 304.0):
    hx, hy = rot_pt(ecx, ecy, k, 0.0, _line_rot)
    add_grid(hx, hy, _line_rot, (-52.0, 0.0, 52.0), (-95.0, 0.0, 95.0), 84.0, "engine hall NE")
# Central power halls: anchor 82
_pow = LAYOUT["power"]
pcx, pcy = uv_to_xy(_pow["u"], _pow["v"])
for k in (-42.5, 42.5):
    hx, hy = rot_pt(pcx, pcy, k, 0.0, _pow["rot"])
    add_grid(hx, hy, _pow["rot"], (-22.0, 22.0), (-38.0, 0.0, 38.0), 82.0, "engine hall central")
# DC rooftop chiller plants: anchor 76 per building
for dc in LAYOUT["dc"]:
    cx, cy = uv_to_xy(dc["u"], dc["v"])
    add_grid(cx, cy, dc["rot"], (-48.0, 48.0), (-22.0, 22.0), 76.0, "DC chiller plant", calib=4.0)
# Bloom yards: anchor 68, spread 0.6 x traced polygon extents
for b in LAYOUT["bloom"]:
    cx, cy = uv_to_xy(b["u"], b["v"])
    r = math.radians(b["rot"]); ca, sa = math.cos(r), math.sin(r)
    loc = []
    for u, v in b["yard_uv"]:
        x, y = uv_to_xy(u, v)
        dx, dy = x - cx, y - cy
        loc.append((dx * ca + dy * sa, -dx * sa + dy * ca))
    lm = (max(p[0] for p in loc) - min(p[0] for p in loc)) * 0.6
    wm = (max(p[1] for p in loc) - min(p[1] for p in loc)) * 0.6
    add_grid(cx, cy, b["rot"], (-lm / 4, lm / 4), (-wm / 4, wm / 4), 68.0, "Bloom yard", calib=5.0)
    print(f"[Bloom] {b['name']}: spread {lm:.0f} x {wm:.0f} m")

print("point sources:", len(POINTS))

def level_at(px, py, groups=None, points=None):
    tot = 0.0
    for x, y, lp, g in (POINTS if points is None else points):
        if groups and g not in groups:
            continue
        d = math.sqrt((px - x) ** 2 + (py - y) ** 2 + 625.0)
        tot += 10.0 ** ((lp - 20.0 * math.log10(d / 10.0)) / 10.0)
    return 10.0 * math.log10(tot)

# --- same-side-of-river home classification (DEM water-mask flood fill) ---
DEM = np.load(os.path.join(BASE, "gis", "dem_elev_m.npy")).astype(np.float32)
DH, DW = DEM.shape
_water_thr = float(np.nanmin(DEM)) + 4.0
_land = np.isfinite(DEM) & (DEM > _water_thr)
_labels, _n = ndimage.label(_land)
_site_px = _labels[int(round(0.44 * (DH - 1))), int(round(0.51 * (DW - 1)))]
def same_side(u, v):
    return _labels[int(round(v * (DH - 1))), int(round(u * (DW - 1)))] == _site_px

homes = json.load(open(os.path.join(BASE, "gis", "osm_buildings.json")))
same_homes = [h for h in homes if same_side(h["u"], h["v"])]
print(f"homes: {len(homes)} total, {len(same_homes)} on the data center side of the river")

def home_stats(points):
    lv = []
    for h in same_homes:
        hx, hy = uv_to_xy(h["u"], h["v"])
        lv.append((level_at(hx, hy, points=points), h["u"], h["v"]))
    lv.sort(reverse=True)
    med = sorted(l for l, _, _ in lv)
    west = [l for l, u, v in lv if 0.14 <= u <= 0.42 and 0.24 <= v <= 0.68]
    return lv[0][0], med[len(med) // 2], max(west)

# --- VALIDATION: Option 1 hardcoded sources from acoustic_field_git.py ---
P1 = []
def add1(cx, cy, rot, xs, ys, total_L10, group, calib=6.0):
    add_grid(cx, cy, rot, xs, ys, total_L10, group, calib=calib, points=P1)
_pcx, _pcy = uv_to_xy(0.660, 0.285)
for k in (-304.0, -152.0, 0.0, 152.0, 304.0):
    hx, hy = rot_pt(_pcx, _pcy, k, 0.0, -48.0)
    add1(hx, hy, -48.0, (-52.0, 0.0, 52.0), (-95.0, 0.0, 95.0), 84.0, "engine hall NE")
_pcx, _pcy = uv_to_xy(0.502, 0.478)
for k in (-42.5, 42.5):
    hx, hy = rot_pt(_pcx, _pcy, k, 0.0, 43.0)
    add1(hx, hy, 43.0, (-22.0, 22.0), (-38.0, 0.0, 38.0), 82.0, "engine hall central")
_DC1 = [(0.500, 0.280, 43.0), (0.528, 0.312, 43.0), (0.556, 0.344, 43.0),
        (0.548, 0.402, 43.0), (0.576, 0.434, 43.0), (0.604, 0.466, 43.0),
        (0.556, 0.538, 16.0), (0.608, 0.522, 16.0), (0.568, 0.580, 16.0),
        (0.620, 0.564, 16.0), (0.695, 0.552, 0.0), (0.748, 0.552, 0.0),
        (0.695, 0.594, 0.0), (0.748, 0.594, 0.0)]
for u, v, rot in _DC1:
    cx, cy = uv_to_xy(u, v)
    add1(cx, cy, rot, (-48.0, 48.0), (-22.0, 22.0), 76.0, "DC chiller plant", calib=4.0)
for u, v, lm, wm, rot in [(0.448, 0.390, 330.0, 185.0, 43.0), (0.446, 0.555, 260.0, 155.0, 28.0)]:
    cx, cy = uv_to_xy(u, v)
    add1(cx, cy, rot, (-lm / 4, lm / 4), (-wm / 4, wm / 4), 68.0, "Bloom yard", calib=5.0)
_l1, _m1, _w1 = home_stats(P1)
print(f"VALIDATION vs published Option 1 stats (839 homes, loudest 60.5, median 54.0, western 60.5):")
print(f"  recomputed Option 1: {len(same_homes)} homes, loudest {_l1:.1f}, median {_m1:.1f}, western {_w1:.1f}")

# --- Option 2 stats ---
loud, med, west_loud = home_stats(POINTS)
print(f"Option 2: loudest home {loud:.1f} dBA, median {med:.1f} dBA, loudest western home {west_loud:.1f} dBA")

# Westward dissipation from the westernmost NE hall toward the Rischitelli parcel
hall_w = rot_pt(ecx, ecy, -304.0, 0.0, _line_rot)
target = uv_to_xy(0.3175, 0.3604)
dx, dy = target[0] - hall_w[0], target[1] - hall_w[1]
n = math.hypot(dx, dy); ux, uy = dx / n, dy / n
FT = 0.3048
table = {}
for ft in (100, 250, 500, 750, 1000, 1500):
    d = ft * FT
    table[str(ft)] = round(level_at(hall_w[0] + ux * d, hall_w[1] + uy * d,
                                    groups=("engine hall NE",)), 1)
print("engine-hall westward dissipation (toward Lexington Drive):", table)
print("arc center (westernmost NE hall) xy:", [round(hall_w[0], 1), round(hall_w[1], 1)])

stats = {"loudest_home_dba": round(loud, 1),
         "median_home_dba": round(med, 1),
         "westward_table_ft": table,
         "loudest_western_home_dba": round(west_loud, 1),
         "homes_scope": "data center side of the Youghiogheny River only (Dec 30, 2026)",
         "same_side_homes": len(same_homes),
         "layout": "gis/langan_layout_opt2.json (Option 2)",
         "arc_center_xy": [round(hall_w[0], 1), round(hall_w[1], 1)]}
json.dump(stats, open(os.path.join(BASE, "renders", "acoustic_stats_opt2.json"), "w"), indent=1)
print("stats saved -> renders/acoustic_stats_opt2.json")

# --- field overlay raster (same banding as Option 1) ---
GW, GH = IMG_W // 2, IMG_H // 2
xs = CX - FRAME_W / 2 + (np.arange(GW) + 0.5) * (FRAME_W / GW)
ys = CY + FRAME_H / 2 - (np.arange(GH) + 0.5) * (FRAME_H / GH)
XX, YY = np.meshgrid(xs, ys)
energy = np.zeros((GH, GW), dtype=np.float32)
for x, y, lp, g in POINTS:
    d = np.sqrt((XX - x) ** 2 + (YY - y) ** 2 + 625.0)
    energy += 10.0 ** ((lp - 20.0 * np.log10(d / 10.0)) / 10.0)
field = (10.0 * np.log10(energy)).astype(np.float32)
def box_blur(a, r=5):
    k = 2 * r + 1
    a = np.pad(a, r, mode="edge")
    for axis in (0, 1):
        a = np.apply_along_axis(lambda m: np.convolve(m, np.ones(k) / k, mode="same"), axis, a)
    return a[r:-r, r:-r]
field = box_blur(box_blur(field)).astype(np.float32)
print("field range: %.1f .. %.1f dBA" % (field.min(), field.max()))

BANDS = [
    (85, (214, 48, 49)), (80, (230, 97, 43)), (75, (242, 145, 44)),
    (70, (249, 184, 64)), (65, (252, 217, 102)), (60, (197, 224, 120)),
    (55, (140, 203, 133)), (50, (110, 190, 170)), (45, (100, 180, 200)),
]
img = Image.fromarray(field, mode="F").resize((IMG_W, IMG_H), Image.BICUBIC)
F = np.asarray(img, dtype=np.float32)
rgba = np.zeros((IMG_H, IMG_W, 4), dtype=np.uint8)
for lo, rgb in reversed(BANDS):
    m = F >= lo
    rgba[..., 0] = np.where(m, rgb[0], rgba[..., 0])
    rgba[..., 1] = np.where(m, rgb[1], rgba[..., 1])
    rgba[..., 2] = np.where(m, rgb[2], rgba[..., 2])
alpha = np.clip((F - 42.0) / 38.0, 0.0, 1.0) * 175.0
rgba[..., 3] = alpha.astype(np.uint8)
overlay = Image.fromarray(rgba, mode="RGBA")
band_idx = np.floor(F / 5.0)
edge = np.zeros((IMG_H, IMG_W), dtype=bool)
edge[:-1, :] |= band_idx[:-1, :] != band_idx[1:, :]
edge[:, :-1] |= band_idx[:, :-1] != band_idx[:, 1:]
edge &= F >= 45.0
sa = np.zeros((IMG_H, IMG_W, 4), dtype=np.uint8)
sa[..., 3] = np.where(edge, 110, 0)
overlay = Image.alpha_composite(overlay, Image.fromarray(sa, mode="RGBA"))
overlay.save(os.path.join(BASE, "renders", "acoustic_field_opt2_03.png"))
print("overlay saved -> renders/acoustic_field_opt2_03.png")
