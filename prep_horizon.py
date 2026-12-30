"""Prepare low-resolution horizon skirt data for build_scene.py (Dec 30, 2026).

Downloads free tiles and writes gis/horizon/:
  horizon_elev.npy  float32 local-frame z (m above scene Z_BASE), row 0 = north
  horizon_sat.png   Esri World Imagery mosaic over the same extent, row 0 = north
  horizon_meta.json local-frame extent + grid shape

Elevation: AWS Terrain Tiles (terrarium encoding, USGS 3DEP / SRTM blend), z12.
Imagery:   Esri World Imagery, z14, downscaled.
Extent:    local x +/-11,000 m, y +/-9,000 m around the site center
           (detailed terrain is 4,076 x 2,894 m), so the skirt reaches about
           9 km west/east and 7.5 km north/south past the detailed edge.
"""
import json, math, os, sys, urllib.request
import numpy as np
from PIL import Image

BASE = os.path.dirname(os.path.abspath(__file__))
GIS = os.path.join(BASE, "gis")
OUT = os.path.join(GIS, "horizon")
os.makedirs(OUT, exist_ok=True)

meta = json.load(open(os.path.join(GIS, "site_meta.json")))
SCALE = meta["width_m"] / (meta["xmax_3857"] - meta["xmin_3857"])
CX = (meta["xmin_3857"] + meta["xmax_3857"]) / 2.0
CY = (meta["ymin_3857"] + meta["ymax_3857"]) / 2.0
Z_BASE = float(np.load(os.path.join(GIS, "dem_elev_m.npy")).min())

X0, X1, Y0, Y1 = -11000.0, 11000.0, -9000.0, 9000.0
MX0, MX1 = CX + X0 / SCALE, CX + X1 / SCALE
MY0, MY1 = CY + Y0 / SCALE, CY + Y1 / SCALE

R = 6378137.0
def merc_to_lon(mx): return math.degrees(mx / R)
def merc_to_lat(my): return math.degrees(2 * math.atan(math.exp(my / R)) - math.pi / 2)

def world_px(lon, lat, zoom):
    n = 256 * (2 ** zoom)
    px = (lon + 180.0) / 360.0 * n
    latr = math.radians(lat)
    py = (1.0 - math.log(math.tan(latr) + 1 / math.cos(latr)) / math.pi) / 2.0 * n
    return px, py

CORNERS = [(merc_to_lon(MX0), merc_to_lat(MY1)), (merc_to_lon(MX1), merc_to_lat(MY0))]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "henderson-horizon-prep/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def mosaic(zoom, url_fn, label):
    (lon0, lat0), (lon1, lat1) = CORNERS
    px0, py0 = world_px(lon0, lat0, zoom)   # NW corner
    px1, py1 = world_px(lon1, lat1, zoom)   # SE corner
    tx0, ty0 = int(px0 // 256), int(py0 // 256)
    tx1, ty1 = int(px1 // 256), int(py1 // 256)
    nx, ny = tx1 - tx0 + 1, ty1 - ty0 + 1
    print(f"[{label}] zoom {zoom}: {nx} x {ny} tiles")
    mos = Image.new("RGB", (nx * 256, ny * 256))
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            try:
                data = fetch(url_fn(zoom, tx, ty))
            except Exception as e:
                print(f"[{label}] tile {tx},{ty} failed: {e}")
                continue
            from io import BytesIO
            mos.paste(Image.open(BytesIO(data)).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    crop_box = (int(px0 - tx0 * 256), int(py0 - ty0 * 256), int(px1 - tx0 * 256), int(py1 - ty0 * 256))
    return mos.crop(crop_box)

# --- elevation: terrarium z12 ---
terr = mosaic(12, lambda z, x, y: f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png", "terrarium")
t = np.asarray(terr).astype(np.float32)
elev_abs = t[:, :, 0] * 256.0 + t[:, :, 1] + t[:, :, 2] / 256.0 - 32768.0
GW, GH = 220, 180
elev_img = Image.fromarray(elev_abs, mode="F").resize((GW, GH), Image.BILINEAR)
elev_local = (np.asarray(elev_img, dtype=np.float32) - Z_BASE)
np.save(os.path.join(OUT, "horizon_elev.npy"), elev_local)
print(f"[terrarium] elev grid {GW}x{GH}, abs range {elev_abs.min():.0f}..{elev_abs.max():.0f} m")

# --- imagery: Esri World Imagery z14 ---
sat = mosaic(14, lambda z, x, y: f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", "esri")
sat = sat.resize((2048, 1676), Image.LANCZOS)
sat.save(os.path.join(OUT, "horizon_sat.png"), optimize=True)
print(f"[esri] sat texture {sat.size}")

with open(os.path.join(OUT, "horizon_meta.json"), "w") as f:
    json.dump({"x_min": X0, "x_max": X1, "y_min": Y0, "y_max": Y1,
               "grid_w": GW, "grid_h": GH, "z_base": Z_BASE,
               "sources": "AWS Terrain Tiles terrarium z12 (USGS 3DEP/SRTM); Esri World Imagery z14"},
              f, indent=1)
print("[horizon] done ->", OUT)
