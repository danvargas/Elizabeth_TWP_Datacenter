# Elizabeth Township data center 3D renders

Private project files for the Henderson Road (Fiore Property) data center concept in Elizabeth Township, Allegheny County, PA.

These images are community illustrations. Building heights, tree heights, and the distance rings are placeholders until final CAD, survey, and acoustic data arrive. They are not stamped engineering or zoning filings.

## What is in this repo

- `renders/` — the four current presentation stills
- `elizabeth_twp_datacenter.blend` — the Blender scene
- `build_scene.py` — rebuilds the scene from the map data
- `annotate_renders.py` — adds titles, callouts, and footers to the raw renders
- `gis/` — elevation, satellite imagery, nearby building locations, and the traced Langan layout
- `gis/langan_layout.json` — data-center pads, Bloom yards, power areas, the engine yard, the berm, and campus roads traced from the Langan concept sketch
- `render_flythrough.py`, `annotate_flythrough.py`, `build_pdf_package.py` — optional flythrough and PDF helpers
- `inputs/` — concept sketches and the township letter used as source material
- `CURSOR_HANDOFF.md` — the original handoff notes, including placeholder values and next steps

## Current renders

1. `renders/01_aerial_overview_hq.png` — aerial overview of the campus
2. `renders/02_nearest_home_sightline_hq.png` — view from the nearest western ridge homes
3. `renders/03_noise_contours_topdown_hq.png` — top-down plan with illustrative distance rings
4. `renders/04_power_and_berm_closeup_hq.png` — power yards, data halls, and the berm

## Open the scene

1. Install Blender 4.3 or newer.
2. Open `elizabeth_twp_datacenter.blend`.

To rebuild the scene from the scripts, run `build_scene.py` inside Blender. The scripts read files from this project folder, including on a Mac, so keep the folder layout unchanged.

The layout in `gis/langan_layout.json` follows the Langan concept sketch. Campus roads stay clear of the data-center pads, equipment yards, Bloom yards, power buildings, the engine-hall pad, and the 10-foot berm. The Blender file, the four stills in `renders/`, the Twinmotion exports in `exports/`, and `Henderson_Road_Data_Center_3D_Visuals_Package.pdf` were rebuilt from that layout.
