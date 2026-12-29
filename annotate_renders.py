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
    p1 = os.path.join(RENDER_DIR, "raw_01_aerial_overview_hq.png")
    if os.path.exists(p1):
        im1 = Image.open(p1)
        st1 = AnnotatorStyle(im1.size[0])
        im1 = draw_header_footer(
            im1, st1,
            "HENDERSON ROAD DATA CENTER CONCEPT  |  AERIAL 3D OVERVIEW",
            "Elizabeth Township, Allegheny County, PA (40.286 N, 79.794 W)  |  USGS 3DEP Elevation + 4K Satellite + Langan Dec 21/22 Plan",
            "CONCEPTUAL PLACEHOLDERS:",
            "Data center height 65 ft. Bloom yards follow the Langan double-stack labels, about 18.5 ft. Engine halls are enclosed G3520K buildings; hall and stack heights are placeholders. Berm trees 25-34 ft."
        )
        ov1 = Image.new("RGBA", im1.size, (0, 0, 0, 0))
        d1 = ImageDraw.Draw(ov1)
        draw_callout(d1, st1, (70, 175),    (589, 663),  "Youghiogheny River", "Horseshoe peninsula (~725 ft elev.)", accent=(75, 205, 200, 255))
        draw_callout(d1, st1, (1320, 145),  (1215, 518), "Enclosed Natural Gas Engines (~50%)", "Langan NE +/-109 ac + central 10 ac building; not turbines", accent=(245, 125, 75, 255))
        draw_callout(d1, st1, (1760, 315),  (1816, 555), "14 Two-Story Data Centers (3,248 MW)", "154,655 sf baseplate, 232 MW ea, 65 ft building height", accent=(120, 195, 255, 255))
        draw_callout(d1, st1, (64, 920),    (1007, 755), "Bloom Energy Fuel Cells (~1,685 MW / ~52%)", "Langan double stack, open-air, north 25.6 ac + south 17 ac", accent=(235, 115, 185, 255))
        draw_callout(d1, st1, (70, 1120),   (901, 902),  "Proposed 10-ft High, +/-100-ft Wide Berm", "Langan western buffer + multi-species tree screen", accent=(120, 215, 125, 255))
        draw_callout(d1, st1, (1910, 1110), (1553, 558), "Deed Restricted / Former Landfill", "Preserved outside data center footprint", accent=(235, 195, 115, 255))
        draw_north_arrow(d1, st1, 2475, 185, angle_deg=38, label="N")
        im1 = Image.alpha_composite(im1, ov1)
        out1 = os.path.join(RENDER_DIR, "01_aerial_overview_hq.png")
        im1.convert("RGB").save(out1, optimize=True)
        print(f"[Annotate] Saved {out1} ({im1.size[0]}x{im1.size[1]})")

    # --------------------------------------------------------------------------
    # VIEW 2: 02_nearest_home_sightline_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p2 = os.path.join(RENDER_DIR, "raw_02_nearest_home_sightline_hq.png")
    if os.path.exists(p2):
        im2 = Image.open(p2)
        st2 = AnnotatorStyle(im2.size[0])
        im2 = draw_header_footer(
            im2, st2,
            "COMMUNITY SIGHTLINE VIEW  |  FROM THE CLOSEST HOME TO A DATA CENTER",
            "North bank of the Youghiogheny, with 101 Railroad Street Rear in the foreground, looking south toward DC-02. Measured 1,566 ft from that house to the building wall.",
            "HEIGHTS & DISTANCES:",
            "Data center height 65 ft. Fuel cells follow the Langan double-stack label, about 18.5 ft. Engine hall and stack heights are placeholders. True 1:1 USGS vertical scale."
        )
        ov2 = Image.new("RGBA", im2.size, (0, 0, 0, 0))
        d2 = ImageDraw.Draw(ov2)
        draw_callout(d2, st2, (64, 300),    (798, 455),  "Two-Story Data Center Rooflines", "65 ft building height, confirmed by the developer", accent=(120, 195, 255, 255))
        draw_callout(d2, st2, (1560, 250),  (1280, 495), "DC-02 Building Wall", "1,566 ft from 101 Railroad Street Rear", accent=(120, 195, 255, 255))
        draw_callout(d2, st2, (64, 700),    (1000, 862), "Youghiogheny River", "101 Railroad Street Rear is across the river from DC-02", accent=(75, 205, 200, 255))
        draw_callout(d2, st2, (64, 1120),   (618, 1000), "North-Bank Homes", "Railroad Street Rear, South Versailles Township", accent=(245, 172, 48, 255))
        draw_callout(d2, st2, (1680, 1120), (1480, 980), "101 Railroad Street Rear", "Closest measured home to a data center building", accent=(245, 172, 48, 255))
        im2 = Image.alpha_composite(im2, ov2)
        out2 = os.path.join(RENDER_DIR, "02_nearest_home_sightline_hq.png")
        im2.convert("RGB").save(out2, optimize=True)
        print(f"[Annotate] Saved {out2} ({im2.size[0]}x{im2.size[1]})")

    # --------------------------------------------------------------------------
    # VIEW 3: 03_noise_contours_topdown_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p3 = os.path.join(RENDER_DIR, "raw_03_noise_contours_topdown_hq.png")
    if os.path.exists(p3):
        im3 = Image.open(p3)
        W3, _ = im3.size
        st3 = AnnotatorStyle(W3)
        im3 = draw_header_footer(
            im3, st3,
            "GEOREFERENCED TOP-DOWN PLAN  |  SETBACKS & ILLUSTRATIVE DISTANCE ZONES",
            "Orthographic 1:1 Scale (EPSG:3857)  |  Nearby OSM homes, Langan property line, illustrative rings & 1,500-ft buffer",
            "ACOUSTIC NOTE:",
            "Rings show ILLUSTRATIVE DISTANCE / NOISE-DISSIPATION ZONES ONLY (100 / 250 / 500 / 1,000 / 1,500 ft). NO CERTIFIED dBA VALUES. Pending licensed acoustic study."
        )
        ov3 = Image.new("RGBA", im3.size, (0, 0, 0, 0))
        d3 = ImageDraw.Draw(ov3)
        draw_legend(d3, st3, 38, 126, "ILLUSTRATIVE ZONES (PENDING ACOUSTIC STUDY)", [
            ((245, 45, 38, 255),   "100 ft Inner Ring  /  Langan Property Line"),
            ((245, 125, 28, 255),  "250 ft Illustrative Distance Ring"),
            ((245, 205, 35, 255),  "500 ft Illustrative Distance Ring"),
            ((45, 205, 245, 255),  "1,000 ft Illustrative Noise-Dissipation Limit"),
            ((175, 112, 245, 255), "1,500 ft Langan Residential Buffer Reference"),
            ((225, 85, 165, 255),  "Bloom Energy Fuel Cells (~1,685 MW, ~52%)"),
            ((235, 105, 55, 255),  "Natural Gas Engine Halls (~50%)"),
            ((115, 210, 120, 255), "Langan 10-ft H / 100-ft W Berm + Trees"),
        ])
        draw_callout(d3, st3, (70, 1080),   (526, 1186), "Closest Home to the Parcel Line", "385 Henderson Road, about 89 ft from the house to the county parcel", accent=(245, 172, 48, 255))
        draw_callout(d3, st3, (70, 210),    (921, 130),  "101 Railroad Street Rear", "Closest measured home to a data center: 1,566 ft to the DC-02 wall", accent=(245, 172, 48, 255))
        draw_callout(d3, st3, (1900, 136),  (1778, 394), "NE Enclosed Engines (+/-109 ac)", "G3520K engines in buildings; layout is not on the sketch", accent=(245, 125, 75, 255))
        draw_callout(d3, st3, (1940, 1080), (1940, 1002),"14 Data Center Buildings", "3,248 MW total (Langan Dec 21/22)", accent=(120, 195, 255, 255))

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
        out3 = os.path.join(RENDER_DIR, "03_noise_contours_topdown_hq.png")
        im3.convert("RGB").save(out3, optimize=True)
        print(f"[Annotate] Saved {out3} ({im3.size[0]}x{im3.size[1]})")

    # --------------------------------------------------------------------------
    # VIEW 4: 04_power_and_berm_closeup_hq.png (4K UHD 3840x2160)
    # --------------------------------------------------------------------------
    p4 = os.path.join(RENDER_DIR, "raw_04_power_and_berm_closeup_hq.png")
    if os.path.exists(p4):
        im4 = Image.open(p4)
        st4 = AnnotatorStyle(im4.size[0])
        im4 = draw_header_footer(
            im4, st4,
            "POWER GENERATION & BERM CLOSE-UP  |  BLOOM FUEL CELLS & NATURAL GAS ENGINES",
            "Oblique 3D Architectural Detail  |  3-4 GW Concept Split: ~1,685 MW Open-Air Bloom Fuel Cells + Enclosed Natural Gas Engines",
            "CONCEPTUAL PLACEHOLDERS:",
            "Bloom double stack per Langan, about 18.5 ft. Engine halls use Cat G3520K package size; hall and stack heights are placeholders. DC height 65 ft. Berm per Langan."
        )
        ov4 = Image.new("RGBA", im4.size, (0, 0, 0, 0))
        d4 = ImageDraw.Draw(ov4)
        draw_callout(d4, st4, (64, 175),    (866, 907),  "Bloom Energy North Yard (+/-1,005 MW)", "+/-25.6 ac open-air double stack, about 18.5 ft", accent=(235, 115, 185, 255))
        draw_callout(d4, st4, (64, 1140),   (584, 1222), "Langan 10-ft High / 100-ft Wide Berm", "Western residential earthwork + organic tree screen", accent=(120, 215, 125, 255))
        draw_callout(d4, st4, (790, 155),   (1211, 614), "NE Enclosed Engines (+/-109 ac)", "G3520K packages in 3-level halls; hall layout is a placeholder", accent=(245, 125, 75, 255))
        draw_callout(d4, st4, (1680, 250),  (1380, 860), "Central Power Gen Building (+/-10 ac)", "Building envelope follows the Langan pad; height is a placeholder", accent=(245, 125, 75, 255))
        draw_callout(d4, st4, (1845, 500),  (2180, 676), "Two-Story Data Center Buildings", "154,655 sf baseplate, 65 ft building height", accent=(120, 195, 255, 255))
        draw_callout(d4, st4, (1130, 1290), (1600, 1034),"Bloom South Yard (+/-680 MW)", "+/-17 ac open-air double stack, about 18.5 ft", accent=(235, 115, 185, 255))
        im4 = Image.alpha_composite(im4, ov4)
        out4 = os.path.join(RENDER_DIR, "04_power_and_berm_closeup_hq.png")
        im4.convert("RGB").save(out4, optimize=True)
        print(f"[Annotate] Saved {out4} ({im4.size[0]}x{im4.size[1]})")

if __name__ == "__main__":
    process_all_views()
    print("All 4K annotated community renders saved successfully!")
