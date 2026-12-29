# Elizabeth Township data center 3D renders

Private project files for the Henderson Road (Fiore Property) data center concept in Elizabeth Township, Allegheny County, PA.

These images are community illustrations. Data center building height is 65 ft, confirmed by the developer on December 28, 2026. Tree heights, engine-hall heights, and the distance rings remain placeholders until final CAD, survey, and acoustic data arrive. They are not stamped engineering or zoning filings.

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

1. `renders/01_aerial_overview_hq.png` — aerial overview of the campus, including the northeast engine yard
2. `renders/02_nearest_home_sightline_hq.png` — north-bank sightline with 101 Railroad Street Rear in the foreground, the closest measured home to a data center building (1,566 ft to the DC-02 wall)
3. `renders/03_noise_contours_topdown_hq.png` — top-down plan with illustrative distance rings
4. `renders/04_power_and_berm_closeup_hq.png` — power yards, data halls, and the berm

## Power equipment assumptions

Updated December 28, 2026 from the Langan sketch Zach Jordan re-sent that morning, the developer notes, and the Caterpillar package note.

Zach's December 28 share was checked again on the evening of December 28. The live Langan link still contains only the existing survey CAD and the same December 21/22 concept sketch, in a full PDF and a reduced PDF. The December 22 link still contains only that concept sketch. No later email from Zach adds a proposed CAD plan, grading plan, or equipment layout. He said Langan is only starting to move the sketch into proposed CAD. The sketch has two variations. Zach asked which one is preferred, and no reply in the project email picks one. The model follows variation 1, the sheet already traced for this campus. Variation 2 shows three Bloom yards at about 832 MW, 554 MW, and 324 MW, and a northeast power area of about 112 acres.

| Item | What the sources say | What the model shows |
| --- | --- | --- |
| Fuel cells | Variation 1 labels both yards "DOUBLE STACK FUEL CELLS": north about 1,005 MW on 25.6 acres, south about 680 MW on 17 acres. Tim Hendricks later proposed stacking 3 high outdoors. | Open-air double stacks inside the traced yards, sized to those MW labels. Each stack is two Bloom Energy Server 6.5 units at 325 kW, drawn as one long cabinet on a shared skid. Bloom's February 2026 sheet lists one server at 29'5" x 4'4" x 8'2". The 2024 sheet also lists a stacked-ready server at 34'2" x 4'6" x 9'3". The model uses that stacked-ready footprint and shows two servers one above the other, about 18.5 ft, because Bloom has not published an assembled two-high elevation. Row spacing is a placeholder. |
| Engines | Variation 1 labels the northeast yard "POWER GENERATION (ENCLOSED ENGINES)" at about 109 acres and the center area "POWER GENERATION BUILDING" at about 10 acres. Tim said the project uses engines, not turbines, and proposed 3 levels in buildings. Cleveland Brothers described Caterpillar G3520K packages at 2.5 MW, about 504 in x 148 in, with remote radiators and 12 ft side clearance. | The central building follows the traced 10-acre envelope, with placeholder roof stacks and remote radiator banks. The northeast yard follows the traced reserved area. About half of that traced yard is below 860 ft on the USGS elevation model, falling toward the river, so the enclosed halls stay on the upper bench until a grading plan arrives. Halls are sized from the G3520K package and show 3 intake bands, roof stacks, and remote radiator banks. Hall height, stack height, and radiator size are placeholders. |
| Data center buildings | 65 ft building height | 65 ft shell. Rooftop chillers are shown above the roof and are not part of the confirmed building height |

The survey CAD is existing conditions. It is not a proposed power-generation plan. The drawing is AutoCAD 2018, and this environment cannot read that survey file, so terrain stays on the USGS elevation model already used for the renders.

## Open the scene

1. Install Blender 4.3 or newer.
2. Open `elizabeth_twp_datacenter.blend`.

To rebuild the scene from the scripts, run `build_scene.py` inside Blender. The scripts read files from this project folder, including on a Mac, so keep the folder layout unchanged.

The layout in `gis/langan_layout.json` follows the Langan concept sketch. Campus roads stay clear of the data-center pads, equipment yards, Bloom yards, power buildings, the engine-hall pad, and the 10-foot berm. The Blender file, the four stills in `renders/`, the Twinmotion exports in `exports/`, and `Henderson_Road_Data_Center_3D_Visuals_Package.pdf` were rebuilt from that layout. The `.glb` uses Draco mesh compression. If Twinmotion does not open that file, use the `.fbx`.
