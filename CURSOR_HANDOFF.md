# Elizabeth Township (Henderson Road) 3D Data Center Render Package - Cursor Handoff

## Project Goal
Create photorealistic, community-facing 3D illustrations (4K stills and optional 20 to 30-second drone flythrough) of Tim Hendricks's proposed Henderson Road (Fiore Property) data center campus in Elizabeth Township, Allegheny County, PA (40.286 N, 79.794 W), using real USGS 3DEP topography, 4K satellite imagery, OpenStreetMap residential footprints, and Langan's December 21/22, 2026 concept layout.

These visuals are for community illustration (not official stamped acoustic or zoning engineering filings). Always keep placeholder heights and illustrative distance rings clearly noted until Langan provides final CAD/survey data.

## Workspace Contents
- `elizabeth_twp_datacenter.blend` (31 MB): Blender 4.3.2 scene (9 organized collections, packed 4K ESRI satellite imagery, Cycles + AgX + Nishita golden-hour sky).
- `build_scene.py`: Full procedural Blender Python script that builds the terrain mesh, Youghiogheny River water plane, 14 data center buildings, Bloom Energy yards, enclosed natural-gas engine halls, 20-ft berm (raised from 10 ft Dec 30, 2026 at Tim Hendricks's request), trees, roads, nearby OSM homes, and 4 cameras.
- `annotate_renders.py`: Pillow post-processing script that adds clean presentation headers, callout labels, north arrow, scale bar, and placeholder footers onto the raw renders.
- `gis/`:
  - `dem_3dep_3857.tif` & `dem_elev_m.npy`: Real USGS 3DEP float32 DEM (426x600 grid, 4,076 m x 2,894 m extent, elevations 724.3 ft to 1,204.3 ft).
  - `sat_site_3857_4k.png`: Georeferenced 4096x2909 ESRI World Imagery tile (EPSG:3857).
  - `osm_buildings.json`: 1,008 real OpenStreetMap building centroids. The model places the western, southern, and Oak Drive homes, all on the data center side of the Youghiogheny River; north-bank (across-river) homes were removed Dec 30, 2026. View 2 now sits at 26 Oak Drive, Buena Vista, 1,807 ft from the DC_10 wall.
  - `site_meta.json`: Exact EPSG:3857 and lat/lon bounding box and ground scale factors.
- `inputs/`:
  - `2026-12-21 - Henderson Road - Updated Concept Sketch - reduced.pdf`: Langan 2-page 36x24 in concept sketch (2 layout variations).
  - `langan_concept_1_image004.png` & `langan_concept_2_image005.png`: High-res previews of both variations.
  - `Developer_letter.pdf`: Elizabeth Township Manager Tammy Firda's letter (escrow and environmental review requests).
- `renders/`: Current 4K UHD (3840x2160) annotated Cycles renders (`01_aerial_overview_hq.png` through `04_power_and_berm_closeup_hq.png`).

## Verified Langan Concept Specs (Dec 21/22, 2026)
- **Site:** 549-acre former Fiore / U.S. Steel landfill inside the Youghiogheny River horseshoe bend, Henderson Road, Elizabeth Township, PA.
- **Data Center Buildings:** 14 two-story buildings, 154,655 sq ft baseplate / 309,310 sq ft total each, 232 MW per building (3,248 MW / ~3.25 GW total).
- **Bloom Energy Fuel Cells (~52%):** +/- 1,005 MW (+/- 25.6 acres north yard) + +/- 680 MW (+/- 17 acres south yard) = ~1,685 MW. The Langan sketch labels these yards double stack. Tim Hendricks later proposed 3 high; the sketch Zach re-sent was not revised.
- **Power Generation (~50%):** Variation 1 labels Enclosed Engines (+/- 109 acres NE plateau) + Power Generation Building (+/- 10 acres central). Variation 2 is the alternate sheet in the same PDF and is not the layout traced here.
- **Berms & Setbacks:** Proposed 20-ft high (raised from the Langan 10-ft sketch height on Dec 30, 2026), +/- 100-ft wide berm along western residential edge, landscape buffer, 1,500-ft residential buffer / data center setback, assumed 100-ft property-line setback, existing 100-year FEMA floodplain, stormwater areas, and deed-restricted former demolition debris landfill (preserved outside footprint).

## Placeholder Manifest (Update Once Tim / Langan Send Specs)
> Updated Dec 28, 2026: Tim confirmed natural gas engines, not turbines, in 3-level buildings. The Langan sketch still labels the fuel cells double stack. See the README for what the model follows.

1. **Data center building height (Z):** 65 ft, confirmed by Tim Hendricks on Dec 28, 2026. Rooftop chillers remain modeled above the roof as equipment placeholders.
2. **Bloom Energy fuel cells:** Modeled as the Langan double stack of long Bloom Energy Server cabinets on a shared skid. Bloom's February 2026 sheet lists one server at 8'2"; the 2024 sheet lists 9'3" for one stacked-ready server. The model shows two stacked-ready servers, about 18.5 ft, because an assembled two-high elevation was not published. Row spacing is a placeholder. The developer later proposed 3 high.
3. **Natural-gas engine halls & stacks:** The central building follows the Langan 10-acre envelope. Northeast halls are placeholder enclosed buildings sized from the G3520K package, with remote radiator banks, and kept inside the traced yard on ground at or above about 860 ft because that yard drops toward the river on the USGS model. Hall height, stack height, radiator size, and building arrangement are placeholders.
4. **Berm screening trees & site grading:** berm height is 20 ft (Langan sketch said 10 ft; Tim Hendricks directed 20 ft on Dec 30, 2026); tree heights (25 to 34 ft) and cut/fill pad grading are placeholders pending civil grading CAD.
5. **Nearby residential homes:** Real OSM centroids, placeholder 25 ft pitched-roof house massing.
6. **Noise contour rings (View 3):** 100 / 250 / 500 / 1,000 / 1,500 ft rings are illustrative distance zones only with no certified dBA values pending a licensed acoustic study.

## Next Steps on MacBook Pro M3 Pro
1. **Switch Blender Cycles to Apple Silicon Metal GPU** (`cycles.device = 'GPU'` with `METAL` backend in `build_scene.py`, plus hardware ray tracing) so 4K renders run 5x to 10x faster.
2. **Upgrade Visual Realism:**
   - Replace procedural cone/icosphere trees with realistic 3D deciduous/evergreen tree assets (Poly Haven / BlenderKit) scattered across the peninsula hills and berm via Geometry Nodes.
   - Add PBR materials (concrete, corrugated metal siding, gravel pads, asphalt roads, detailed residential houses) and refined water ripples on the Youghiogheny River.
   - Alternatively, export `elizabeth_twp_datacenter.blend` as `.glb` or `.fbx` for **Twinmotion** to paint dense photorealistic Pennsylvania forest cover and render 4K stills plus a 20 to 30-second drone flythrough video.
3. **Swap in Real Langan CAD/XYZ Data:** Once Tim Hendricks replies with DWG/DXF/GeoJSON files, parcel coordinates, building/stack heights, and acoustic contours, update the exact parameters at the top of `build_scene.py` and re-run.
