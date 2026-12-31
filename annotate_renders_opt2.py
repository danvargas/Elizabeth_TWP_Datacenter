import os
import math
from PIL import Image, ImageDraw, ImageFont

# Portable paths (works identically on macOS M3 Pro & Linux)
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(BASE_DIR, "renders")

def load_font(size, bold=False):
    size = max(10, int(round(size)))
    if bold:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()

GLASS_BAR   = (12, 19, 30, 214)
GLASS_PANEL = (12, 19, 30, 196)
BORDER      = (110, 140, 175, 192)
AMBER       = (245, 172, 48, 255)
AMBER_BG    = (168, 96, 14, 218)
WHITE       = (248, 250, 252, 255)
MUTED       = (205, 216, 228, 255)

class AnnotatorStyle:
    """Resolution-adaptive styling (exact 1.5x scale at 4K 3840x2160, 1.0x at 2K 2560x1440)."""
    def __init__(self, width):
        self.s = width / 2560.0
        self.f_title = load_font(30 * self.s, bold=True)
        self.f_sub   = load_font(18 * self.s, bold=False)
        self.f_badge = load_font(16 * self.s, bold=True)
        self.f_call  = load_font(20 * self.s, bold=True)
        self.f_calls = load_font(16 * self.s, bold=False)
        self.f_leg   = load_font(18 * self.s, bold=True)
        self.f_legs  = load_font(16 * self.s, bold=False)
        self.f_foot  = load_font(16 * self.s, bold=False)
        self.f_footb = load_font(16 * self.s, bold=True)

    def px(self, val):
        return int(round(val * self.s))

    def pt(self, xy):
        return (self.px(xy[0]), self.px(xy[1]))

def draw_header_footer(im, st, title, subtitle, footer_bold, footer_rest):
    W, H = im.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    top_h = st.px(94)
    bw_line = max(2, st.px(2))

    # Translucent top presentation bar
    d.rectangle([0, 0, W, top_h], fill=GLASS_BAR)
    d.line([(0, top_h), (W, top_h)], fill=BORDER, width=bw_line)
    d.text((st.px(38), st.px(16)), title, font=st.f_title, fill=WHITE)
    d.text((st.px(38), st.px(56)), subtitle, font=st.f_sub, fill=MUTED)

    # Top-right placeholder badge
    badge_txt = "CONCEPTUAL ILLUSTRATION  |  PLACEHOLDER HEIGHTS"
    bb = d.textbbox((0, 0), badge_txt, font=st.f_badge)
    bw = (bb[2] - bb[0]) + st.px(32)
    bh = st.px(38)
    bx = W - bw - st.px(36)
    by = st.px(28)
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=st.px(19), fill=AMBER_BG, outline=AMBER, width=bw_line)
    d.text((bx + st.px(16), by + st.px(9)), badge_txt, font=st.f_badge, fill=WHITE)

    # Slim bottom disclaimer footer
    bot_h = st.px(56)
    d.rectangle([0, H - bot_h, W, H], fill=GLASS_BAR)
    d.line([(0, H - bot_h), (W, H - bot_h)], fill=BORDER, width=bw_line)
    d.text((st.px(38), H - st.px(38)), footer_bold, font=st.f_footb, fill=AMBER)
    fb_w = d.textbbox((0, 0), footer_bold, font=st.f_footb)[2]
    d.text((st.px(38) + fb_w + st.px(12), H - st.px(38)), footer_rest, font=st.f_foot, fill=MUTED)

    return Image.alpha_composite(im.convert("RGBA"), overlay)

def draw_callout(d, st, box_xy, target_xy, title, sub="", accent=(110, 195, 255, 255)):
    bx, by = st.pt(box_xy)
    tx, ty = st.pt(target_xy)
    tb1 = d.textbbox((0, 0), title, font=st.f_call)
    w1, h1 = tb1[2] - tb1[0], tb1[3] - tb1[1]
    w2, h2 = 0, 0
    if sub:
        tb2 = d.textbbox((0, 0), sub, font=st.f_calls)
        w2, h2 = tb2[2] - tb2[0], tb2[3] - tb2[1]
    pad_x, pad_y = st.px(16), st.px(10)
    bw = max(w1, w2) + pad_x * 2
    bh = h1 + (h2 + st.px(6) if sub else 0) + pad_y * 2

    ax = max(bx, min(bx + bw, tx))
    ay = max(by, min(by + bh, ty))

    # Crisp leader line with subtle shadow + pin
    d.line([(ax, ay), (tx, ty)], fill=(0, 0, 0, 155), width=max(3, st.px(5)))
    d.line([(ax, ay), (tx, ty)], fill=accent, width=max(2, st.px(2)))
    pr = st.px(6)
    d.ellipse([tx - pr, ty - pr, tx + pr, ty + pr], fill=accent, outline=(10, 15, 22, 235), width=max(2, st.px(2)))

    # Glass pill with left accent stripe
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=st.px(8), fill=GLASS_PANEL, outline=(255, 255, 255, 58), width=max(1, st.px(1)))
    d.rounded_rectangle([bx, by, bx + st.px(5), by + bh], radius=st.px(3), fill=accent)
    d.text((bx + pad_x + st.px(2), by + pad_y - st.px(1)), title, font=st.f_call, fill=WHITE)
    if sub:
        d.text((bx + pad_x + st.px(2), by + pad_y + h1 + st.px(5)), sub, font=st.f_calls, fill=MUTED)

def draw_north_arrow(d, st, cx_ref, cy_ref, angle_deg=0, label="N"):
    cx, cy = st.pt((cx_ref, cy_ref))
    r = st.px(32)
    pad = st.px(8)
    d.ellipse([cx - r - pad, cy - r - pad, cx + r + pad, cy + r + pad],
              fill=GLASS_PANEL, outline=BORDER, width=max(2, st.px(2)))
    rad = math.radians(angle_deg)
    tx, ty = cx + math.sin(rad) * (r - st.px(5)), cy - math.cos(rad) * (r - st.px(5))
    bx, by = cx - math.sin(rad) * (r - st.px(9)), cy + math.cos(rad) * (r - st.px(9))
    w_arm = st.px(10)
    lx, ly = cx - math.cos(rad) * w_arm, cy - math.sin(rad) * w_arm
    rx, ry = cx + math.cos(rad) * w_arm, cy + math.sin(rad) * w_arm
    d.polygon([(tx, ty), (lx, ly), (cx, cy), (rx, ry)], fill=AMBER)
    d.polygon([(bx, by), (lx, ly), (cx, cy), (rx, ry)], fill=MUTED)
    d.text((cx - st.px(7), cy - r - st.px(30)), label, font=st.f_call, fill=WHITE)

def draw_legend(d, st, x_ref, y_ref, title, items):
    x, y = st.pt((x_ref, y_ref))
    row_h = st.px(30)
    w = max([d.textbbox((0, 0), t, font=st.f_legs)[2] for _, t in items] +
            [d.textbbox((0, 0), title, font=st.f_leg)[2]]) + st.px(72)
    h = st.px(48) + len(items) * row_h + st.px(14)
    d.rounded_rectangle([x, y, x + w, y + h], radius=st.px(10), fill=GLASS_PANEL, outline=BORDER, width=max(1, st.px(1)))
    d.text((x + st.px(18), y + st.px(13)), title, font=st.f_leg, fill=WHITE)
    d.line([(x + st.px(16), y + st.px(42)), (x + w - st.px(16), y + st.px(42))], fill=BORDER, width=max(1, st.px(1)))
    for idx, (col, txt) in enumerate(items):
        ry = y + st.px(52) + idx * row_h
        d.rounded_rectangle([x + st.px(18), ry + st.px(3), x + st.px(40), ry + st.px(20)],
                            radius=st.px(3), fill=col, outline=WHITE, width=max(1, st.px(1)))
        d.text((x + st.px(52), ry), txt, font=st.f_legs, fill=WHITE)

def process_all_views():
    # --------------------------------------------------------------------------
    # VIEW 1: 01_aerial_overview_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p1 = os.path.join(RENDER_DIR, "raw_01_aerial_overview_opt2_hq.png")
    if os.path.exists(p1):
        im1 = Image.open(p1)
        st1 = AnnotatorStyle(im1.size[0])
        im1 = draw_header_footer(
            im1, st1,
            "OPTION 2  |  HENDERSON ROAD DATA CENTER CONCEPT  |  AERIAL 3D OVERVIEW",
            "Elizabeth Township, Allegheny County, PA (40.286 N, 79.794 W)  |  USGS 3DEP Elevation + 4K Satellite + Langan Dec 21/22 Plan, Option 2 (Sketch Page 2)",
            "CONCEPTUAL PLACEHOLDERS:",
            "Data center height 65 ft. Bloom yards triple-stacked per developer direction (Dec 28), about 27.8 ft. Engine halls are enclosed G3520K buildings; hall and stack heights are placeholders. Berm trees 25-34 ft."
        )
        ov1 = Image.new("RGBA", im1.size, (0, 0, 0, 0))
        d1 = ImageDraw.Draw(ov1)
        draw_callout(d1, st1, (70, 175),    (540, 687),  "Youghiogheny River", "Horseshoe peninsula (~725 ft elev.)", accent=(75, 205, 200, 255))
        draw_callout(d1, st1, (1320, 145),  (1133, 517), "Enclosed Natural Gas Engines (~47%)", "Langan NE +/-118 ac + central 10 ac building; not turbines", accent=(245, 125, 75, 255))
        draw_callout(d1, st1, (1760, 315),  (1546, 603), "14 Two-Story Data Centers (3,248 MW)", "Option 2 concept: 2,450,000 sf total, 232 MW ea, 65 ft building height", accent=(120, 195, 255, 255))
        draw_callout(d1, st1, (64, 920),    (975, 773),  "Bloom Energy Fuel Cells (~1,710 MW / ~53%)", "Triple stack, open-air: north 832 MW + south 554 MW + southeast 324 MW", accent=(235, 115, 185, 255))
        draw_callout(d1, st1, (70, 1120),   (780, 621),  "Proposed 20-ft High, +/-100-ft Wide Berm", "Western buffer + multi-species tree screen; raised from 10 ft at developer request (Dec 30)", accent=(120, 215, 125, 255))
        draw_callout(d1, st1, (1910, 1110), (1553, 558), "Deed Restricted / Former Landfill", "Preserved outside data center footprint", accent=(235, 195, 115, 255))
        draw_north_arrow(d1, st1, 2475, 185, angle_deg=38, label="N")
        im1 = Image.alpha_composite(im1, ov1)
        out1 = os.path.join(RENDER_DIR, "01_aerial_overview_opt2.png")
        im1.convert("RGB").save(out1, optimize=True)
        print(f"[Annotate] Saved {out1} ({im1.size[0]}x{im1.size[1]})")

    # --------------------------------------------------------------------------
    # VIEW 2: 02_nearest_home_sightline_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p2 = os.path.join(RENDER_DIR, "raw_02_nearest_home_sightline_opt2_hq.png")
    if os.path.exists(p2):
        im2 = Image.open(p2)
        st2 = AnnotatorStyle(im2.size[0])
        im2 = draw_header_footer(
            im2, st2,
            "OPTION 2  |  COMMUNITY SIGHTLINE VIEW  |  FROM THE CLOSEST HOME TO A DATA CENTER",
            "Lexington Drive, Mount Vernon (Elizabeth Township), looking east toward DC-03. Rischitelli parcel to the DC-03 corner: 2,188 ft (Langan dimension).",
            "HEIGHTS & DISTANCES:",
            "Data center height 65 ft. Fuel cells triple-stacked per developer direction (Dec 28), about 27.8 ft. Engine hall and stack heights are placeholders. True 1:1 USGS vertical scale. Homes in this view are all on the data center side of the Youghiogheny River."
        )
        ov2 = Image.new("RGBA", im2.size, (0, 0, 0, 0))
        d2 = ImageDraw.Draw(ov2)
        draw_callout(d2, st2, (64, 300),    (1318, 679), "Two-Story Data Center Rooflines", "65 ft building height, confirmed by the developer", accent=(120, 195, 255, 255))
        draw_callout(d2, st2, (1560, 250),  (1318, 710), "DC-03 Building Wall", "2,188 ft from the Rischitelli parcel on Lexington Drive", accent=(120, 195, 255, 255))
        draw_callout(d2, st2, (64, 700),    (1231, 847), "Proposed 20-ft Berm + Tree Screen", "Western buffer between Lexington Drive and the campus", accent=(75, 205, 200, 255))
        draw_callout(d2, st2, (1680, 1120), (1280, 1250), "Rischitelli Parcel, Lexington Drive (Camera Position)", "Closest home to a data center on the data center side of the river; view from its yard", accent=(245, 172, 48, 255))
        im2 = Image.alpha_composite(im2, ov2)
        out2 = os.path.join(RENDER_DIR, "02_nearest_home_sightline_opt2.png")
        im2.convert("RGB").save(out2, optimize=True)
        print(f"[Annotate] Saved {out2} ({im2.size[0]}x{im2.size[1]})")
    # --------------------------------------------------------------------------
    # VIEW 3: 03_noise_contours_topdown_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p3 = os.path.join(RENDER_DIR, "raw_03_noise_contours_topdown_opt2_hq.png")
    if os.path.exists(p3):
        import json as _json
        im3 = Image.open(p3).convert("RGBA")
        W3, H3 = im3.size
        st3 = AnnotatorStyle(W3)

        # Dec 29, 2026: radiating acoustic field + surveyed parcel boundary.
        # View 3 ortho frame (build_scene.py cam3): center world (40.76, 86.82) m,
        # 3100 m across the frame width.
        _CX, _CY, _FW = 40.76, 173.64, 3100.0  # git cam3 center uv (0.51, 0.44), Dec 29, 2026
        _FH = _FW * H3 / W3
        def _w2p(wx, wy):
            return ((wx - (_CX - _FW / 2)) / _FW * W3, ((_CY + _FH / 2) - wy) / _FH * H3)

        _stats = {"loudest_home_dba": 61.6, "median_home_dba": 54.4,
                  "loudest_western_home_dba": 60.5,
                  "westward_table_ft": {"100": 70.9, "250": 69.3, "500": 67.3,
                                        "750": 65.6, "1000": 64.1, "1500": 61.7}}
        _sp = os.path.join(RENDER_DIR, "acoustic_stats_opt2.json")
        if os.path.exists(_sp):
            try:
                _stats.update(_json.load(open(_sp)))
            except Exception:
                pass

        _heat = os.path.join(RENDER_DIR, "acoustic_field_opt2_03.png")
        if os.path.exists(_heat):
            _hov = Image.open(_heat).convert("RGBA")
            if _hov.size != im3.size:
                _hov = _hov.resize(im3.size)
            im3 = Image.alpha_composite(im3, _hov)

        _geo = Image.new("RGBA", im3.size, (0, 0, 0, 0))
        _gd = ImageDraw.Draw(_geo)
        # Surveyed parcel boundary: EPSG:3857 (reprojected from the EPSG:2272
        # survey DWG) converted to scene-local meters via site_meta extents.
        _gj = os.path.join(RENDER_DIR, "survey_boundary_3857.geojson")
        if os.path.exists(_gj):
            try:
                _feats = _json.load(open(_gj))["features"]
                _mcx, _mcy, _mf = -8882627.445, 4907663.62, 4076.0 / 5343.33
                for _f in _feats:
                    _pts = [_w2p((p[0] - _mcx) * _mf, (p[1] - _mcy) * _mf)
                            for p in _f["geometry"]["coordinates"]]
                    if _f["properties"].get("closed") and len(_pts) > 2:
                        _pts = _pts + [_pts[0]]
                    if len(_pts) > 1:
                        _gd.line(_pts, fill=(0, 229, 255, 70), width=max(3, W3 // 640))
                        _gd.line(_pts, fill=(170, 242, 255, 235), width=max(1, W3 // 1280))
            except Exception:
                pass
        # Dashed distance arcs from the engine hall pad SW edge midpoint (546, 527) m
        _acx, _acy = _w2p(*_stats.get("arc_center_xy", [546.0, 527.0]))
        for _ft in (100, 500, 1000):
            _r = _ft * 0.3048 / _FW * W3
            for _a0 in range(0, 360, 6):
                _a1 = math.radians(_a0)
                _a2 = math.radians(_a0 + 3)
                _gd.line([(_acx + _r * math.cos(_a1), _acy - _r * math.sin(_a1)),
                          (_acx + _r * math.cos(_a2), _acy - _r * math.sin(_a2))],
                         fill=(255, 255, 255, 170), width=max(1, W3 // 1280))
        im3 = Image.alpha_composite(im3, _geo)

        _tbl = _stats["westward_table_ft"]
        im3 = draw_header_footer(
            im3, st3,
            "OPTION 2  |  GEOREFERENCED TOP-DOWN PLAN  |  ILLUSTRATIVE ACOUSTIC RADIATION MODEL",
            "Modeled sound field (free-field spreading, minus 6 dB per doubling)  |  Surveyed parcel boundary (Langan)  |  555 OSM homes in scene, data center side of the river only",
            "ACOUSTIC MODEL (ILLUSTRATIVE):",
            "Modeled, NOT measured, NOT a licensed acoustic study. Engine halls loudest (Cat G3520K, anchor approx 75 dBA at 23 ft per drawing GAC1NBE008-A, halls enclosed). No terrain shielding, ground or weather effects. Engine halls westward: 100 ft %.1f, 500 ft %.1f, 1,000 ft %.1f dBA. Loudest western home approx %.1f dBA." % (_tbl["100"], _tbl["500"], _tbl["1000"], _stats["loudest_western_home_dba"])
        )
        ov3 = Image.new("RGBA", im3.size, (0, 0, 0, 0))
        d3 = ImageDraw.Draw(ov3)
        draw_legend(d3, st3, 38, 126, "MODELED SOUND LEVELS (dBA, ILLUSTRATIVE)", [
            ((214, 48, 49, 255),   "85+ dBA: at the engine halls (loudest source)"),
            ((242, 145, 44, 255),  "75 dBA band"),
            ((249, 184, 64, 255),  "70 dBA band"),
            ((197, 224, 120, 255), "60 dBA band"),
            ((110, 190, 170, 255), "50 dBA band"),
            ((170, 242, 255, 255), "Surveyed parcel boundary (Langan survey)"),
            ((255, 255, 255, 255), "Dashed arcs: 100 / 500 / 1,000 ft from engine halls"),
        ])
        draw_callout(d3, st3, (70, 1165),   (380, 950),  "Nearest Homes (Lexington Drive / Mount Vernon)", "Modeled approx %.1f dBA at loudest western home" % _stats["loudest_western_home_dba"], accent=(245, 172, 48, 255))
        draw_callout(d3, st3, (1900, 136),  (1840, 400), "NE Engine Halls (+/-118 ac)", "Loudest source, Cat G3520K gensets in halls", accent=(245, 125, 75, 255))
        draw_callout(d3, st3, (1940, 1080), (2080, 944), "14 Data Center Buildings", "3,248 MW total (Langan Dec 21/22, Option 2)", accent=(120, 195, 255, 255))

        # Exact orthographic scale bar for ortho_scale=3100m across full width W3
        sb_x, sb_y = st3.pt((2215, 1295))
        px_1000ft = int(round(304.8 / 3100.0 * W3))
        d3.rounded_rectangle([sb_x - st3.px(20), sb_y - st3.px(42), sb_x + px_1000ft + st3.px(26), sb_y + st3.px(26)],
                             radius=st3.px(8), fill=GLASS_PANEL, outline=BORDER, width=max(1, st3.px(1)))
        d3.rectangle([sb_x, sb_y, sb_x + px_1000ft // 2, sb_y + st3.px(11)], fill=WHITE)
        d3.rectangle([sb_x + px_1000ft // 2, sb_y, sb_x + px_1000ft, sb_y + st3.px(11)], fill=AMBER)
        d3.text((sb_x - st3.px(2), sb_y - st3.px(30)), "0", font=st3.f_calls, fill=WHITE)
        d3.text((sb_x + px_1000ft // 2 - st3.px(22), sb_y - st3.px(30)), "500 ft", font=st3.f_calls, fill=WHITE)
        d3.text((sb_x + px_1000ft - st3.px(44), sb_y - st3.px(30)), "1,000 ft", font=st3.f_calls, fill=WHITE)

        draw_north_arrow(d3, st3, 2475, 185, angle_deg=0, label="N")
        im3 = Image.alpha_composite(im3, ov3)
        out3 = os.path.join(RENDER_DIR, "03_noise_contours_topdown_opt2.png")
        im3.convert("RGB").save(out3, optimize=True)
        print(f"[Annotate] Saved {out3} ({im3.size[0]}x{im3.size[1]})")


    # --------------------------------------------------------------------------
    # VIEW 4: 04_power_and_berm_closeup_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p4 = os.path.join(RENDER_DIR, "raw_04_power_and_berm_closeup_opt2_hq.png")
    if os.path.exists(p4):
        im4 = Image.open(p4)
        st4 = AnnotatorStyle(im4.size[0])
        im4 = draw_header_footer(
            im4, st4,
            "OPTION 2  |  POWER GENERATION & BERM CLOSE-UP  |  BLOOM FUEL CELLS & NATURAL GAS ENGINES",
            "Oblique 3D Architectural Detail  |  3-4 GW Concept Split: ~1,710 MW Open-Air Bloom Fuel Cells + Enclosed Natural Gas Engines",
            "CONCEPTUAL PLACEHOLDERS:",
            "Bloom triple stack per developer direction (Dec 28), about 27.8 ft. Engine halls use Cat G3520K package size; hall and stack heights are placeholders. DC height 65 ft. Berm 20 ft per developer direction (Dec 30), width per Langan."
        )
        ov4 = Image.new("RGBA", im4.size, (0, 0, 0, 0))
        d4 = ImageDraw.Draw(ov4)
        draw_callout(d4, st4, (64, 175),    (866, 907),  "Bloom Energy North Yard (+/-832 MW)", "+/-22 ac open-air triple stack, about 27.8 ft", accent=(235, 115, 185, 255))
        draw_callout(d4, st4, (64, 1140),   (584, 1222), "20-ft High / 100-ft Wide Berm", "Western residential earthwork + organic tree screen; raised from 10 ft (Dec 30)", accent=(120, 215, 125, 255))
        draw_callout(d4, st4, (790, 155),   (1150, 600), "NE Enclosed Engines (+/-118 ac)", "G3520K packages in 3-level halls; hall layout is a placeholder", accent=(245, 125, 75, 255))
        draw_callout(d4, st4, (1680, 250),  (1380, 860), "Central Power Gen Building (+/-10 ac)", "Building envelope follows the Langan pad; height is a placeholder", accent=(245, 125, 75, 255))
        draw_callout(d4, st4, (1845, 500),  (2180, 676), "Two-Story Data Center Buildings", "Option 2 concept: 2,450,000 sf total, 65 ft building height", accent=(120, 195, 255, 255))
        draw_callout(d4, st4, (1130, 1290), (1520, 1050),"Bloom South Yard (+/-554 MW)", "+/-15 ac open-air triple stack, about 27.8 ft", accent=(235, 115, 185, 255))
        draw_callout(d4, st4, (1900, 1290), (2030, 990), "Bloom Southeast Yard (+/-324 MW)", "+/-8 ac open-air triple stack, about 27.8 ft", accent=(235, 115, 185, 255))
        im4 = Image.alpha_composite(im4, ov4)
        out4 = os.path.join(RENDER_DIR, "04_power_and_berm_closeup_opt2.png")
        im4.convert("RGB").save(out4, optimize=True)
        print(f"[Annotate] Saved {out4} ({im4.size[0]}x{im4.size[1]})")

if __name__ == "__main__":
    process_all_views()
    print("All 4K annotated community renders saved successfully!")
