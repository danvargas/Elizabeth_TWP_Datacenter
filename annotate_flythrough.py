import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw, ImageFont

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(BASE_DIR, "renders")
IN_DIR     = os.path.join(RENDER_DIR, "flythrough_frames")
OUT_DIR    = os.path.join(RENDER_DIR, "flythrough_frames_hud")

GLASS_BAR   = (12, 19, 30, 206)
GLASS_PANEL = (12, 19, 30, 192)
BORDER      = (110, 140, 175, 185)
AMBER       = (245, 172, 48, 255)
AMBER_BG    = (168, 96, 14, 215)
WHITE       = (248, 250, 252, 255)
MUTED       = (205, 216, 228, 255)

CHAPTERS = [
    (0.00, 0.20, "YOUGHIOGHENY RIVER PENINSULA",          "549-acre former Fiore property  |  Elizabeth Township, PA", (75, 205, 200, 255)),
    (0.20, 0.42, "WESTERN RIDGE & 10-FT LANDSCAPED BERM", "Mount Vernon homes + +/-100-ft wide berm & tree screen",    (120, 215, 125, 255)),
    (0.42, 0.62, "BLOOM FUEL CELLS & CENTRAL POWER GEN",  "~1,685 MW Bloom, open-air 3 high + natural gas engine halls",    (235, 115, 185, 255)),
    (0.62, 0.84, "14 TWO-STORY DATA CENTERS (3,248 MW)",  "154,655 sf baseplate ea + NE Enclosed Engines (+/-109 ac)", (120, 195, 255, 255)),
    (0.84, 1.01, "FULL HORSESHOE CAMPUS OVERVIEW",        "Deed-restricted landfill preserved  |  Langan Dec 21/22",   (245, 172, 48, 255)),
]

def load_font(size, bold=False):
    size = max(10, int(round(size)))
    cands = ([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ] if bold else [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ])
    for c in cands:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()

def build_static_hud(W, H):
    s = W / 1920.0
    px = lambda v: int(round(v * s))
    f_title = load_font(22 * s, bold=True)
    f_sub   = load_font(13.5 * s, bold=False)
    f_badge = load_font(12 * s, bold=True)
    f_foot  = load_font(12 * s, bold=False)
    f_footb = load_font(12 * s, bold=True)

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    top_h = px(68)
    d.rectangle([0, 0, W, top_h], fill=GLASS_BAR)
    d.line([(0, top_h), (W, top_h)], fill=BORDER, width=max(1, px(2)))
    d.text((px(28), px(11)), "HENDERSON ROAD DATA CENTER CONCEPT  |  3D DRONE FLYTHROUGH", font=f_title, fill=WHITE)
    d.text((px(28), px(40)), "Elizabeth Township, Allegheny County, PA (40.286 N, 79.794 W)  |  USGS 3DEP + 4K Satellite + Langan Dec 21/22 Plan", font=f_sub, fill=MUTED)

    badge_txt = "CONCEPTUAL ILLUSTRATION  |  PLACEHOLDER HEIGHTS"
    bb = d.textbbox((0, 0), badge_txt, font=f_badge)
    bw = (bb[2] - bb[0]) + px(24)
    bh = px(28)
    bx = W - bw - px(28)
    by = px(20)
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=px(14), fill=AMBER_BG, outline=AMBER, width=max(1, px(2)))
    d.text((bx + px(12), by + px(6)), badge_txt, font=f_badge, fill=WHITE)

    bot_h = px(42)
    d.rectangle([0, H - bot_h, W, H], fill=GLASS_BAR)
    d.line([(0, H - bot_h), (W, H - bot_h)], fill=BORDER, width=max(1, px(2)))
    fb = "CONCEPTUAL PLACEHOLDERS:"
    fr = "DC 65 ft (developer confirmed Dec 28), fuel cells 3 high 28 ft, engine halls 60 ft / stacks 90 ft, berm trees 25-34 ft. 10-ft berm & footprints per Langan Dec 21/22 plan."
    d.text((px(28), H - px(29)), fb, font=f_footb, fill=AMBER)
    fb_w = d.textbbox((0, 0), fb, font=f_footb)[2]
    d.text((px(28) + fb_w + px(8), H - px(29)), fr, font=f_foot, fill=MUTED)
    return ov

def build_chapter_card(W, H, title, sub, accent, alpha_scale):
    if alpha_scale <= 0.02:
        return None
    s = W / 1920.0
    px = lambda v: int(round(v * s))
    f_ct = load_font(16 * s, bold=True)
    f_cs = load_font(13 * s, bold=False)

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    tb1 = d.textbbox((0, 0), title, font=f_ct)
    tb2 = d.textbbox((0, 0), sub, font=f_cs)
    w1, h1 = tb1[2] - tb1[0], tb1[3] - tb1[1]
    w2, h2 = tb2[2] - tb2[0], tb2[3] - tb2[1]
    pad_x, pad_y = px(16), px(10)
    bw = max(w1, w2) + pad_x * 2 + px(6)
    bh = h1 + h2 + px(6) + pad_y * 2
    bx = W - bw - px(28)
    by = H - px(42) - bh - px(18)

    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=px(8), fill=GLASS_PANEL, outline=(255, 255, 255, 58), width=1)
    d.rounded_rectangle([bx, by, bx + px(5), by + bh], radius=px(3), fill=accent)
    d.text((bx + pad_x + px(4), by + pad_y - px(1)), title, font=f_ct, fill=WHITE)
    d.text((bx + pad_x + px(4), by + pad_y + h1 + px(5)), sub, font=f_cs, fill=MUTED)

    if alpha_scale < 0.999:
        r, g, b, a = ov.split()
        a = a.point(lambda v: int(v * alpha_scale))
        ov = Image.merge("RGBA", (r, g, b, a))
    return ov

_STATIC_HUD = None
_TOTAL = 1

def _init_worker(W, H, total):
    global _STATIC_HUD, _TOTAL
    _STATIC_HUD = build_static_hud(W, H)
    _TOTAL = total

def _process_one(args):
    idx, fname = args
    in_p  = os.path.join(IN_DIR, fname)
    out_p = os.path.join(OUT_DIR, fname)
    im = Image.open(in_p).convert("RGBA")
    W, H = im.size
    out = Image.alpha_composite(im, _STATIC_HUD)

    t = idx / max(1, _TOTAL - 1)
    for t0, t1, title, sub, acc in CHAPTERS:
        if t0 <= t < t1:
            fade_w = 0.025
            a = min(1.0, (t - t0) / fade_w, (t1 - t) / fade_w)
            card = build_chapter_card(W, H, title, sub, acc, max(0.0, a))
            if card is not None:
                out = Image.alpha_composite(out, card)
            break

    out.convert("RGB").save(out_p, compress_level=3)
    return fname

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    files = sorted([f for f in os.listdir(IN_DIR) if f.startswith("frame_") and f.endswith(".png")])
    if not files:
        print(f"[HUD] No frames found in {IN_DIR}", file=sys.stderr)
        sys.exit(1)
    sample = Image.open(os.path.join(IN_DIR, files[0]))
    W, H = sample.size
    t0 = time.perf_counter()
    workers = min(8, os.cpu_count() or 4)
    print(f"[HUD] Compositing town-hall HUD onto {len(files)} frames ({W}x{H}) using {workers} workers...")
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(W, H, len(files))) as ex:
        list(ex.map(_process_one, enumerate(files), chunksize=8))
    print(f"[HUD] Done in {time.perf_counter() - t0:.1f}s -> {OUT_DIR}")

if __name__ == "__main__":
    main()
