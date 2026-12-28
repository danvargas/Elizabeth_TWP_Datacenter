import os
import math
from PIL import Image, ImageDraw, ImageFont

RENDER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "renders")

def load_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()

# Scaled cleanly for 2560x1440 (2K QHD) town-hall presentation slides
F_TITLE = load_font(30, bold=True)
F_SUB   = load_font(18, bold=False)
F_BADGE = load_font(16, bold=True)
F_CALL  = load_font(20, bold=True)
F_CALLS = load_font(16, bold=False)
F_LEG   = load_font(18, bold=True)
F_LEGS  = load_font(16, bold=False)
F_FOOT  = load_font(16, bold=False)
F_FOOTB = load_font(16, bold=True)

GLASS_BAR   = (12, 19, 30, 212)
GLASS_PANEL = (12, 19, 30, 192)
BORDER      = (110, 140, 175, 190)
AMBER       = (245, 172, 48, 255)
AMBER_BG    = (168, 96, 14, 215)
WHITE       = (248, 250, 252, 255)
MUTED       = (205, 216, 228, 255)

def draw_header_footer(im, title, subtitle, footer_bold, footer_rest):
    W, H = im.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Sleek translucent top bar
    d.rectangle([0, 0, W, 94], fill=GLASS_BAR)
    d.line([(0, 94), (W, 94)], fill=BORDER, width=2)
    d.text((38, 16), title, font=F_TITLE, fill=WHITE)
    d.text((38, 56), subtitle, font=F_SUB, fill=MUTED)

    # Refined pill badge top-right
    badge_txt = "CONCEPTUAL ILLUSTRATION  |  PLACEHOLDER HEIGHTS"
    bb = d.textbbox((0, 0), badge_txt, font=F_BADGE)
    bw = bb[2] - bb[0] + 32
    bh = 38
    bx = W - bw - 36
    by = 28
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=19, fill=AMBER_BG, outline=AMBER, width=2)
    d.text((bx + 16, by + 9), badge_txt, font=F_BADGE, fill=WHITE)

    # Tasteful slim bottom disclaimer footer
    d.rectangle([0, H - 56, W, H], fill=GLASS_BAR)
    d.line([(0, H - 56), (W, H - 56)], fill=BORDER, width=2)
    d.text((38, H - 38), footer_bold, font=F_FOOTB, fill=AMBER)
    fb_w = d.textbbox((0, 0), footer_bold, font=F_FOOTB)[2]
    d.text((38 + fb_w + 12, H - 38), footer_rest, font=F_FOOT, fill=MUTED)

    return Image.alpha_composite(im.convert("RGBA"), overlay)

def draw_callout(d, box_xy, target_xy, title, sub="", accent=(110, 195, 255, 255)):
    bx, by = box_xy
    tx, ty = target_xy
    tb1 = d.textbbox((0, 0), title, font=F_CALL)
    w1, h1 = tb1[2] - tb1[0], tb1[3] - tb1[1]
    w2, h2 = 0, 0
    if sub:
        tb2 = d.textbbox((0, 0), sub, font=F_CALLS)
        w2, h2 = tb2[2] - tb2[0], tb2[3] - tb2[1]
    pad_x, pad_y = 16, 10
    bw = max(w1, w2) + pad_x * 2
    bh = h1 + (h2 + 6 if sub else 0) + pad_y * 2

    ax = max(bx, min(bx + bw, tx))
    ay = max(by, min(by + bh, ty))

    # Thin crisp leader line with subtle shadow + clean pin
    d.line([(ax, ay), (tx, ty)], fill=(0, 0, 0, 150), width=5)
    d.line([(ax, ay), (tx, ty)], fill=accent, width=2)
    d.ellipse([tx - 6, ty - 6, tx + 6, ty + 6], fill=accent, outline=(10, 15, 22, 235), width=2)

    # Clean glass pill with left accent stripe
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=8, fill=GLASS_PANEL, outline=(255, 255, 255, 55), width=1)
    d.rounded_rectangle([bx, by, bx + 5, by + bh], radius=3, fill=accent)
    d.text((bx + pad_x + 2, by + pad_y - 1), title, font=F_CALL, fill=WHITE)
    if sub:
        d.text((bx + pad_x + 2, by + pad_y + h1 + 5), sub, font=F_CALLS, fill=MUTED)

def draw_north_arrow(d, cx, cy, angle_deg=0, label="N"):
    r = 32
    d.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=GLASS_PANEL, outline=BORDER, width=2)
    rad = math.radians(angle_deg)
    tx, ty = cx + math.sin(rad) * (r - 5), cy - math.cos(rad) * (r - 5)
    bx, by = cx - math.sin(rad) * (r - 9), cy + math.cos(rad) * (r - 9)
    lx, ly = cx - math.cos(rad) * 10, cy - math.sin(rad) * 10
    rx, ry = cx + math.cos(rad) * 10, cy + math.sin(rad) * 10
    d.polygon([(tx, ty), (lx, ly), (cx, cy), (rx, ry)], fill=AMBER)
    d.polygon([(bx, by), (lx, ly), (cx, cy), (rx, ry)], fill=MUTED)
    d.text((cx - 7, cy - r - 30), label, font=F_CALL, fill=WHITE)

def draw_legend(d, x, y, title, items):
    row_h = 30
    w = max([d.textbbox((0, 0), t, font=F_LEGS)[2] for _, t in items] + [d.textbbox((0, 0), title, font=F_LEG)[2]]) + 70
    h = 48 + len(items) * row_h + 14
    d.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=GLASS_PANEL, outline=BORDER, width=1)
    d.text((x + 18, y + 13), title, font=F_LEG, fill=WHITE)
    d.line([(x + 16, y + 42), (x + w - 16, y + 42)], fill=BORDER, width=1)
    for idx, (col, txt) in enumerate(items):
        ry = y + 52 + idx * row_h
        d.rounded_rectangle([x + 18, ry + 3, x + 40, ry + 20], radius=3, fill=col, outline=WHITE, width=1)
        d.text((x + 52, ry), txt, font=F_LEGS, fill=WHITE)

# ------------------------------------------------------------------------------
# VIEW 1: 01_aerial_overview_hq.png (2560x1440)
# ------------------------------------------------------------------------------
im1 = Image.open(os.path.join(RENDER_DIR, "raw_01_aerial_overview_hq.png"))
im1 = draw_header_footer(
    im1,
    "HENDERSON ROAD DATA CENTER CONCEPT  |  AERIAL 3D OVERVIEW",
    "Elizabeth Township, Allegheny County, PA (40.286 N, 79.794 W)  |  USGS 3DEP Elevation + 4K Satellite + Langan Dec 21/22 Plan",
    "CONCEPTUAL PLACEHOLDERS:",
    "Building heights (45 ft 2-story), Bloom units (14 ft), turbine halls (65 ft) & stacks (110 ft), berm trees (25-34 ft). Footprints & 10-ft berm per Langan Dec 21/22 plan."
)
ov1 = Image.new("RGBA", im1.size, (0, 0, 0, 0))
d1 = ImageDraw.Draw(ov1)

draw_callout(d1, (70, 175),   (310, 725),  "Youghiogheny River", "Horseshoe peninsula (~725 ft elev.)", accent=(75, 205, 200, 255))
draw_callout(d1, (1320, 145), (1200, 515), "Gas Turbines / Enclosed Engines (~50%)", "Langan NE +/-109 ac + Central 10 ac (placeholder heights)", accent=(245, 125, 75, 255))
draw_callout(d1, (1760, 315), (1950, 610), "14 Two-Story Data Centers (3,248 MW)", "154,655 sf baseplate, 232 MW ea (placeholder 45 ft H)", accent=(120, 195, 255, 255))
draw_callout(d1, (64, 920),   (660, 885),  "Bloom Energy Fuel Cells (~1,685 MW / ~52%)", "North 25.6 ac + South 17 ac double-stack (placeholder 14 ft H)", accent=(235, 115, 185, 255))
draw_callout(d1, (70, 1120),  (885, 1170), "Proposed 10-ft High, +/-100-ft Wide Berm", "Langan western buffer + multi-species tree screen", accent=(120, 215, 125, 255))
draw_callout(d1, (1910, 1110),(1710, 665), "Deed Restricted / Former Landfill", "Preserved outside data center footprint", accent=(235, 195, 115, 255))

draw_north_arrow(d1, 2475, 185, angle_deg=38, label="N")
im1 = Image.alpha_composite(im1, ov1)
im1.convert("RGB").save(os.path.join(RENDER_DIR, "01_aerial_overview_hq.png"), optimize=True)

# ------------------------------------------------------------------------------
# VIEW 2: 02_nearest_home_sightline_hq.png (2560x1440)
# ------------------------------------------------------------------------------
im2 = Image.open(os.path.join(RENDER_DIR, "raw_02_nearest_home_sightline_hq.png"))
im2 = draw_header_footer(
    im2,
    "COMMUNITY SIGHTLINE VIEW  |  FROM WESTERN RIDGE HOMES",
    "Eye-Level / 2nd-Story Neighborhood Vantage (Mount Vernon / Henderson Rd) Looking ESE Across Berm Toward Campus",
    "CONCEPTUAL PLACEHOLDERS:",
    "DC height 45 ft, Bloom double-stack 14 ft, turbine halls 65 ft / stacks 110 ft, screening trees 25-34 ft. Berm (10 ft H) per Langan plan. True 1:1 USGS vertical scale."
)
ov2 = Image.new("RGBA", im2.size, (0, 0, 0, 0))
d2 = ImageDraw.Draw(ov2)

draw_callout(d2, (64, 300),   (780, 760),  "Bloom Energy Fuel Cell Yard (~52%)", "North yard +/-1,005 MW (placeholder 14 ft H)", accent=(235, 115, 185, 255))
draw_callout(d2, (1480, 265), (1505, 650), "Central Power Gen & Stacks (~50%)", "Placeholder: 65 ft acoustic halls / 110 ft stacks", accent=(245, 125, 75, 255))
draw_callout(d2, (1860, 420), (1950, 685), "Two-Story Data Center Rooflines", "Placeholder: 45 ft height + rooftop chillers", accent=(120, 195, 255, 255))
draw_callout(d2, (1420, 1130),(1755, 895), "Proposed 10-ft Berm + Tree Screen", "Langan 10-ft H / 100-ft W landscaped buffer", accent=(120, 215, 125, 255))
draw_callout(d2, (72, 765),   (220, 1110), "Nearest Western Ridge Homes", "Real OSM neighborhood edge (~100 ft property setback)", accent=(245, 172, 48, 255))

im2 = Image.alpha_composite(im2, ov2)
im2.convert("RGB").save(os.path.join(RENDER_DIR, "02_nearest_home_sightline_hq.png"), optimize=True)

# ------------------------------------------------------------------------------
# VIEW 3: 03_noise_contours_topdown_hq.png (2560x1440)
# ------------------------------------------------------------------------------
im3 = Image.open(os.path.join(RENDER_DIR, "raw_03_noise_contours_topdown_hq.png"))
im3 = draw_header_footer(
    im3,
    "GEOREFERENCED TOP-DOWN PLAN  |  SETBACKS & ILLUSTRATIVE DISTANCE ZONES",
    "Orthographic 1:1 Scale (EPSG:3857)  |  534 OSM Homes, 100-ft Setback, 1,000-ft Radiating Rings & Langan 1,500-ft Buffer",
    "ACOUSTIC NOTE:",
    "Rings show ILLUSTRATIVE DISTANCE / NOISE-DISSIPATION ZONES ONLY (100 / 250 / 500 / 1,000 / 1,500 ft). NO CERTIFIED dBA VALUES. Pending licensed acoustic study."
)
ov3 = Image.new("RGBA", im3.size, (0, 0, 0, 0))
d3 = ImageDraw.Draw(ov3)

draw_legend(d3, 38, 126, "ILLUSTRATIVE ZONES (PENDING ACOUSTIC STUDY)", [
    ((245, 45, 38, 255),   "100 ft Setback / Inner Ring & Property Line"),
    ((245, 125, 28, 255),  "250 ft Illustrative Distance Ring"),
    ((245, 205, 35, 255),  "500 ft Illustrative Distance Ring"),
    ((45, 205, 245, 255),  "1,000 ft Illustrative Noise-Dissipation Limit"),
    ((175, 112, 245, 255), "1,500 ft Langan Residential Buffer Reference"),
    ((225, 85, 165, 255),  "Bloom Energy Fuel Cells (~1,685 MW, ~52%)"),
    ((235, 105, 55, 255),  "Gas Turbines / Enclosed Engines (~50%)"),
    ((115, 210, 120, 255), "Langan 10-ft H / 100-ft W Berm + Trees"),
])

draw_callout(d3, (70, 1165),   (475, 880),  "Nearest Homes (Mount Vernon)", "Real OSM footprints along western ridge", accent=(245, 172, 48, 255))
draw_callout(d3, (1900, 136),  (1835, 360), "NE Enclosed Engines (+/-109 ac)", "Gas turbine / engine power generation yard", accent=(245, 125, 75, 255))
draw_callout(d3, (1940, 1080), (2055, 955), "14 Data Center Buildings", "3,248 MW total (Langan Dec 21/22)", accent=(120, 195, 255, 255))

# Scale bar for ortho_scale=3100m across 2560px -> 1000 ft = 304.8 m = 251.7 px
sb_x, sb_y = 2215, 1295
px_1000ft = int(round(304.8 / 3100.0 * 2560.0))
d3.rounded_rectangle([sb_x - 20, sb_y - 42, sb_x + px_1000ft + 26, sb_y + 26], radius=8, fill=GLASS_PANEL, outline=BORDER, width=1)
d3.rectangle([sb_x, sb_y, sb_x + px_1000ft // 2, sb_y + 11], fill=WHITE)
d3.rectangle([sb_x + px_1000ft // 2, sb_y, sb_x + px_1000ft, sb_y + 11], fill=AMBER)
d3.text((sb_x - 2, sb_y - 30), "0", font=F_CALLS, fill=WHITE)
d3.text((sb_x + px_1000ft // 2 - 22, sb_y - 30), "500 ft", font=F_CALLS, fill=WHITE)
d3.text((sb_x + px_1000ft - 44, sb_y - 30), "1,000 ft", font=F_CALLS, fill=WHITE)

draw_north_arrow(d3, 2475, 185, angle_deg=0, label="N")
im3 = Image.alpha_composite(im3, ov3)
im3.convert("RGB").save(os.path.join(RENDER_DIR, "03_noise_contours_topdown_hq.png"), optimize=True)

# ------------------------------------------------------------------------------
# VIEW 4: 04_power_and_berm_closeup_hq.png (2560x1440)
# ------------------------------------------------------------------------------
im4 = Image.open(os.path.join(RENDER_DIR, "raw_04_power_and_berm_closeup_hq.png"))
im4 = draw_header_footer(
    im4,
    "POWER GENERATION & BERM CLOSE-UP  |  BLOOM FUEL CELLS vs. GAS TURBINES",
    "Oblique 3D Architectural Detail  |  3-4 GW Concept Split: ~1,685 MW Bloom Double-Stack Fuel Cells + Enclosed Gas Turbines",
    "CONCEPTUAL PLACEHOLDERS:",
    "Bloom double-stack (14 ft) & row spacing, turbine halls (65 ft) & stacks (110 ft), DC height (45 ft), trees (25-34 ft). Site layout & 10-ft berm per Langan Dec 21/22."
)
ov4 = Image.new("RGBA", im4.size, (0, 0, 0, 0))
d4 = ImageDraw.Draw(ov4)

draw_callout(d4, (64, 175),   (455, 840),  "Bloom Energy North Yard (+/-1,005 MW)", "+/-25.6 ac modular double-stack arrays (placeholder 14 ft H)", accent=(235, 115, 185, 255))
draw_callout(d4, (64, 1140),  (215, 1300), "Langan 10-ft High / 100-ft Wide Berm", "Western residential earthwork + organic tree screen", accent=(120, 215, 125, 255))
draw_callout(d4, (790, 155),  (1280, 505), "NE Gas Turbines / Enclosed Engines (+/-109 ac)", "50% Power Gen yard (placeholder: 65 ft halls, 110 ft stacks)", accent=(245, 125, 75, 255))
draw_callout(d4, (1765, 295), (1500, 865), "Central Power Gen Building (+/-10 ac)", "Langan central power pad + acoustic halls & stacks", accent=(245, 125, 75, 255))
draw_callout(d4, (1845, 550), (2215, 835), "Two-Story Data Center Buildings", "154,655 sf baseplate, rooftop chillers (placeholder 45 ft H)", accent=(120, 195, 255, 255))
draw_callout(d4, (1815, 1165),(1705, 1175),"Bloom South Yard (+/-680 MW)", "+/-17 ac modular double-stack arrays", accent=(235, 115, 185, 255))

im4 = Image.alpha_composite(im4, ov4)
im4.convert("RGB").save(os.path.join(RENDER_DIR, "04_power_and_berm_closeup_hq.png"), optimize=True)

print("All 4 HQ 2K QHD annotated PNGs saved successfully!")
