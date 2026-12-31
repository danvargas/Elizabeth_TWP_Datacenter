import os
from PIL import Image, ImageDraw, ImageFont

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(BASE_DIR, "renders")
OUT_PDF    = os.path.join(BASE_DIR, "Henderson_Road_Data_Center_3D_Visuals_Package_Opt2.pdf")

# 16:9 4K widescreen canvas (3840x2160 @ 240 DPI -> 16 in x 9 in crisp presentation deck)
W, H = 3840, 2160
DPI  = 240

BG_DARK   = (12, 19, 30)
CARD_BG   = (20, 31, 48)
CARD_ALT  = (26, 39, 58)
BORDER    = (88, 118, 152)
AMBER     = (245, 172, 48)
AMBER_BG  = (138, 78, 12)
BLUE_ACC  = (110, 195, 255)
GREEN_ACC = (120, 215, 125)
PINK_ACC  = (235, 115, 185)
ORANGE_ACC= (245, 125, 75)
WHITE     = (248, 250, 252)
MUTED     = (196, 209, 224)

def load_font(size, bold=False):
    cands = ([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ] if bold else [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ])
    for c in cands:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, int(round(size)))
            except Exception:
                continue
    return ImageFont.load_default()

def wrap_text(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def make_cover_page(hero_path):
    page = Image.new("RGB", (W, H), BG_DARK)
    d = ImageDraw.Draw(page)

    # Subtle hero background banner along top third with dark gradient scrim
    if os.path.exists(hero_path):
        hero = Image.open(hero_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        # Crop upper-middle scenic band & blend softly into dark navy background
        scrim = Image.new("RGBA", (W, H), (12, 19, 30, 218))
        page = Image.alpha_composite(hero.convert("RGBA"), scrim).convert("RGB")
        d = ImageDraw.Draw(page)

    # Top accent bar
    d.rectangle([0, 0, W, 14], fill=AMBER)

    f_kicker = load_font(34, bold=True)
    f_title  = load_font(86, bold=True)
    f_sub    = load_font(40, bold=False)
    f_badge  = load_font(28, bold=True)
    f_h2     = load_font(38, bold=True)
    f_body   = load_font(30, bold=False)
    f_bodyb  = load_font(30, bold=True)
    f_foot   = load_font(26, bold=False)
    f_footb  = load_font(26, bold=True)

    # Header block
    d.text((140, 110), "COMMUNITY 3D VISUALIZATION PACKAGE  |  OPTION 2  |  PREPARED FOR TIM HENDRICKS", font=f_kicker, fill=AMBER)
    d.text((140, 175), "Henderson Road Data Center Concept (Option 2)", font=f_title, fill=WHITE)
    d.text((140, 285), "Elizabeth Township, Allegheny County, PA (40.286° N, 79.794° W)  |  Former Fiore / U.S. Steel Peninsula", font=f_sub, fill=MUTED)

    # Top-right badge
    btxt = "CONCEPTUAL ILLUSTRATION  |  PLACEHOLDER HEIGHTS"
    bb = d.textbbox((0, 0), btxt, font=f_badge)
    bw = (bb[2] - bb[0]) + 56
    bx = W - bw - 140
    d.rounded_rectangle([bx, 112, bx + bw, 174], radius=31, fill=AMBER_BG, outline=AMBER, width=3)
    d.text((bx + 28, 128), btxt, font=f_badge, fill=WHITE)

    d.line([(140, 365), (W - 140, 365)], fill=BORDER, width=3)

    # Left Card: Verified Langan Dec 21/22 Concept Specs + Data Sources
    lx, ly, lw, lh = 140, 415, 1720, 1120
    d.rounded_rectangle([lx, ly, lx + lw, ly + lh], radius=22, fill=CARD_BG, outline=BORDER, width=3)
    d.rounded_rectangle([lx, ly, lx + 12, ly + lh], radius=6, fill=BLUE_ACC)
    d.text((lx + 54, ly + 42), "VERIFIED LANGAN CONCEPT LAYOUT & REAL GIS DATA", font=f_h2, fill=WHITE)
    d.line([(lx + 54, ly + 105), (lx + lw - 54, ly + 105)], fill=BORDER, width=2)

    specs = [
        ("Site & Topography:", "549-acre peninsula inside the Youghiogheny River horseshoe bend, modeled at true 1:1 vertical scale from real USGS 3DEP float32 DEM elevation and 4K ESRI World Imagery."),
        ("14 Two-Story Data Centers:", "2,450,000 sq ft total floor area and 232 MW per building, 3,248 MW (~3.25 GW) total campus load per Langan Dec 21/22, 2026 concept plan, Option 2 (sketch page 2)."),
        ("Bloom Energy Fuel Cells (~53%):", "+/-832 MW (+/-22 ac north yard) + +/-554 MW (+/-15 ac south yard) + +/-324 MW (+/-8 ac southeast yard) = ~1,710 MW. Langan labels these yards double-stack fuel cells. Modeled as open-air triple stacks of Bloom Energy Server 6.5 cabinets per developer direction (Dec 28), about 27.8 ft."),
        ("Natural Gas Engines (~47%):", "Enclosed engines, not turbines. Option 2 labels a northeast yard (+/-118 ac) and a central power generation building (+/-10 ac). The model follows that sheet. Northeast halls stay on the upper bench because the traced yard drops toward the river and no grading plan has been issued. Zach's Dec 28 share did not add a proposed equipment plan."),
        ("Berms, Buffers & Neighborhood:", "Proposed 20-ft high, +/-100-ft wide landscaped berm + multi-species tree screen along western edge (raised from the 10-ft Langan label at developer request, Dec 30), 1,500-ft residential buffer, nearby OpenStreetMap homes including Lexington Drive and Oak Drive on the data center side of the river, and preserved deed-restricted former landfill."),
    ]
    cy = ly + 140
    for head, desc in specs:
        d.text((lx + 54, cy), head, font=f_bodyb, fill=BLUE_ACC)
        cy += 42
        for ln in wrap_text(d, desc, f_body, lw - 115):
            d.text((lx + 54, cy), ln, font=f_body, fill=MUTED)
            cy += 40
        cy += 26

    # Right Card: Placeholder Manifest & Next-Step Inputs Needed from Langan
    rx, ry, rw, rh = 1940, 415, 1760, 1120
    d.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=22, fill=CARD_BG, outline=BORDER, width=3)
    d.rounded_rectangle([rx, ry, rx + 12, ry + rh], radius=6, fill=AMBER)
    d.text((rx + 54, ry + 42), "PLACEHOLDER MANIFEST (PENDING FINAL CAD / SURVEY)", font=f_h2, fill=WHITE)
    d.line([(rx + 54, ry + 105), (rx + rw - 54, ry + 105)], fill=BORDER, width=2)

    placeholders = [
        ("1. Data Center Heights:", "65 ft building height, confirmed by the developer on Dec 28, 2026. Rooftop chillers are modeled above the roof as equipment placeholders."),
        ("2. Bloom Energy Units:", "Modeled as the developer-directed triple stack of Bloom Energy Server 6.5 cabinets (Dec 28), about 27.8 ft. The 2024 sheet lists 9'3\" for one stacked-ready server and the Langan label is double stack; the February 2026 sheet lists the single-server size only. Spacing is a placeholder."),
        ("3. Engine Halls & Stacks:", "The central building follows the Langan 10-acre envelope. Northeast halls sit on the upper part of the traced yard and are sized from the Caterpillar G3520K package, with placeholder remote radiators. Hall layout, hall height, stack height, and radiator size are placeholders. Langan has not issued a proposed equipment plan or grading plan."),
        ("4. Berm Trees & Grading:", "20-ft berm height per developer direction (Dec 30), width per Langan; 25-34 ft screening trees and smooth 3:1 pad cut/fill slopes are conceptual pending civil grading CAD."),
        ("5. Nearby Homes:", "Real OpenStreetMap centroids with placeholder ~25 ft pitched-roof suburban massing."),
        ("6. Acoustic Distance Rings (View 3):", "Modeled dBA bands and 100 / 500 / 1,000 ft distance arcs are an ILLUSTRATIVE planning model from published anchor figures, NOT measured values and NOT a licensed acoustic study."),
    ]
    cy = ry + 140
    for head, desc in placeholders:
        d.text((rx + 54, cy), head, font=f_bodyb, fill=AMBER)
        cy += 40
        for ln in wrap_text(d, desc, f_body, rw - 115):
            d.text((rx + 54, cy), ln, font=f_body, fill=MUTED)
            cy += 38
        cy += 22

    # Bottom Index Strip showing the 4 included 4K plates
    iy = 1585
    d.rounded_rectangle([140, iy, W - 140, iy + 390], radius=22, fill=CARD_ALT, outline=BORDER, width=3)
    d.text((194, iy + 34), "INCLUDED 4K UHD PLATES (3840 × 2160  |  RENDERED IN BLENDER CYCLES)", font=f_h2, fill=WHITE)
    plates = [
        ("PLATE 1  (Page 2)", "Aerial 3D Overview",            "SW drone vantage across Youghiogheny River horseshoe & full campus", BLUE_ACC),
        ("PLATE 2  (Page 3)", "Community Sightline View",      "Lexington Drive at the Rischitelli parcel, Mount Vernon, looking toward DC-03 (2,188 ft)",   GREEN_ACC),
        ("PLATE 3  (Page 4)", "Georeferenced Top-Down Plan",   "1:1 orthographic setbacks, nearby homes & illustrative acoustic model",    PINK_ACC),
        ("PLATE 4  (Page 5)", "Power Gen & Berm Close-Up",     "Bloom fuel cells (~53%), gas engines (~47%) & 20-ft berm detail",  ORANGE_ACC),
    ]
    cw = (W - 280 - 108 - 90) // 4
    for idx, (tag, ptitle, pdesc, acc) in enumerate(plates):
        px = 194 + idx * (cw + 30)
        py = iy + 106
        d.rounded_rectangle([px, py, px + cw, py + 245], radius=14, fill=CARD_BG, outline=BORDER, width=2)
        d.rounded_rectangle([px, py, px + cw, py + 8], radius=4, fill=acc)
        d.text((px + 24, py + 26), tag, font=load_font(24, bold=True), fill=acc)
        d.text((px + 24, py + 64), ptitle, font=load_font(30, bold=True), fill=WHITE)
        dy = py + 114
        for ln in wrap_text(d, pdesc, load_font(25, bold=False), cw - 48):
            d.text((px + 24, dy), ln, font=load_font(25, bold=False), fill=MUTED)
            dy += 34

    # Footer bar
    d.rectangle([0, H - 90, W, H], fill=(8, 14, 22))
    d.line([(0, H - 90), (W, H - 90)], fill=BORDER, width=2)
    fb = "COMMUNITY ILLUSTRATION NOTICE:"
    fr = "For public visualization & conceptual review only (not an official stamped zoning, grading, or acoustic filing). Model updates immediately upon receipt of Langan DWG/DXF/GeoJSON & acoustic contours."
    d.text((140, H - 60), fb, font=f_footb, fill=AMBER)
    fb_w = d.textbbox((0, 0), fb, font=f_footb)[2]
    d.text((140 + fb_w + 16, H - 60), fr, font=f_foot, fill=MUTED)

    return page

def main():
    render_files = [
        "01_aerial_overview_opt2.png",
        "02_nearest_home_sightline_opt2.png",
        "03_noise_contours_topdown_opt2.png",
        "04_power_and_berm_closeup_opt2.png",
    ]
    paths = [os.path.join(RENDER_DIR, f) for f in render_files]
    for p in paths:
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing render: {p}")

    raw_hero = os.path.join(RENDER_DIR, "raw_01_aerial_overview_opt2_hq.png")
    cover = make_cover_page(raw_hero if os.path.exists(raw_hero) else paths[0])
    # Save cover preview PNG for quick visual verification
    cover_preview = os.path.join(RENDER_DIR, "00_cover_preview_opt2.png")
    cover.resize((1920, 1080), Image.Resampling.LANCZOS).save(cover_preview, optimize=True)

    plates = [Image.open(p).convert("RGB") for p in paths]
    # Ensure exact 4K 3840x2160 across all pages
    plates = [im if im.size == (W, H) else im.resize((W, H), Image.Resampling.LANCZOS) for im in plates]

    # Save crisp 4K 5-page landscape PDF (high-quality JPEG compression keeps file clean & email/Drive-ready)
    cover.save(
        OUT_PDF,
        "PDF",
        resolution=DPI,
        save_all=True,
        append_images=plates,
        quality=92,
        subsampling=0,
        title="Henderson Road Data Center Concept, Option 2 - 4K 3D Community Illustration Package",
        author="Elizabeth Township 3D Visualization",
    )
    sz_mb = os.path.getsize(OUT_PDF) / (1024 * 1024)
    print(f"[PDF] Saved 5-page 4K presentation PDF -> {OUT_PDF} ({sz_mb:.2f} MB)")

if __name__ == "__main__":
    main()
