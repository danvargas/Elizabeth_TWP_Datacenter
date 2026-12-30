# Option 2 Layout Extraction Report

**Deliverable:** `gis/langan_layout_opt2.json` (same field shapes as `gis/langan_layout.json`)
**Source:** `inputs/langan_cad/Files/2026-12-21 - Henderson Road - Updated Concept Sketch.pdf`, page 2 (Option 2), vector layer extracted with PyMuPDF.
**Date:** Dec 30, 2026. No Option 1 files were modified; `build_scene.py` was not touched; Blender was not run.

## Method

1. **Vector extraction.** The sketch's plan graphics are native vector paths, not just raster. On each page: 14 orange fills (data center buildings) + 14 yellow fills (equipment yards) that touch edge-to-edge, 2 (page 1) / 3 (page 2) magenta fills (Bloom yards), 1 red fill (central power building), 1 dark-green fill (NE engine yard), 1 teal fill (berm corridor), red-stroke outlines (deed-restricted site, landfill, substation), and one large bright-green outline path (site/buffer boundary). Each DC pad = union of one orange + one yellow quad; pad geometry = the union's minimum rotated rectangle.
2. **Calibration (PDF points -> site u/v).** A full similarity transform fitted by least squares on the 14 page-1 pad centers against the known Option 1 JSON centers:
   - Scale: **1.73929 m/pt**, isotropic (x: 1.739285, y: 1.739251). Note this is not the printed scale bar (1" = 400 ft would be 1.69333 m/pt); the site frame was evidently georeferenced to the basemap, not the bar.
   - Frame rotation: **-0.436 deg** (the site frame is rotated 0.436 deg relative to the PDF page).
   - Affine: `u = 4.267008e-04*x + 3.235783e-06*y - 0.011537862`, `v = -4.570022e-06*x + 6.009039e-04*y - 0.052654627`.
   - Scene rotation convention (verified on all 14): `rot = (-ang_pdf - frame_rotation) mod 180`.
3. **Per-feature methods** are listed under each feature below. Rounding mirrors Option 1 (u/v 5 dp, rot/pad 2 dp).

## Calibration validation (page 1 vectors vs Option 1 JSON)

| Check | Result |
|---|---|
| DC center residuals (14 buildings) | **mean 0.09 m, max 0.18 m** |
| Rotation reproduction | within **0.02 deg** on all 14 |
| Pad length reproduction | 224.38 m extracted vs 224.89-225.06 m in JSON (systematically ~0.6 m / 0.27% under) |
| Pad width reproduction | 108.28 m vs 108.52-108.75 m (~0.3 m / 0.25% under) |
| Power building center | exact match (0.51045, 0.48569 vs JSON 0.51045, 0.48569) |
| Berm centerline method vs Option 1 hand trace | mean 1.0 pt (1.7 m), max 4.8 pt (8.3 m) |

The small, uniform pad-size shortfall (~0.25%) indicates the original trace was taken a hair outside the vector fill edges (or included the 0.64 pt same-color stroke). Option 2 pads use pure vector geometry (224.38 x 108.28 m), so Option 2 pads sit ~0.6 m inside Option 1's traced pads. Immaterial for grading/rendering, but noted so the two files are not mixed unknowingly.

## What Option 2 contains

### Data centers (14)
All 14 pads measure 224.38 x 108.28 m (identical drawing block, two orientation families: rot 44.03 and 134.03; Option 1's families were 41.03 / 131.04 / 19.02 / 1.03, so Option 2's campus grid is rotated ~3 deg relative to Option 1 and rearranged). Named DC_01..DC_14 north to south, rows clustered at dv < 0.008 with the eastern building first in a row, matching Option 1's naming pattern.

| Name | u | v | rot | | Name | u | v | rot |
|---|---|---|---|---|---|---|---|---|
| DC_01 | 0.52976 | 0.28112 | 44.03 | | DC_08 | 0.58336 | 0.48425 | 44.03 |
| DC_02 | 0.55138 | 0.31198 | 44.03 | | DC_09 | 0.75779 | 0.51758 | 134.03 |
| DC_03 | 0.50783 | 0.34261 | 134.03 | | DC_10 | 0.69189 | 0.51590 | 44.03 |
| DC_04 | 0.58392 | 0.35957 | 44.03 | | DC_11 | 0.60458 | 0.51450 | 44.03 |
| DC_05 | 0.56198 | 0.42114 | 134.03 | | DC_12 | 0.71342 | 0.54669 | 44.03 |
| DC_06 | 0.54062 | 0.45118 | 134.03 | | DC_13 | 0.62538 | 0.54501 | 44.03 |
| DC_07 | 0.67075 | 0.48370 | 44.03 | | DC_14 | 0.73436 | 0.57703 | 44.03 |

### Bloom yards (3 on Option 2, vs 2 on Option 1)
Page 2 splits the south yard in two. Names carry the labeled capacities. Yard polygons are the raw magenta vector rings; rot = minimum-rotated-rectangle long axis in scene convention; u/v = polygon centroid (informational only: build_scene reads name, yard_uv, rot, unit_pitch_m). unit_pitch_m is scaled from Option 1's north yard by relative area-per-MW (build_scene ignores this field and searches pitch itself).

| Yard | Label | Extracted area | Delta |
|---|---|---|---|
| Bloom_North_832MW | +/- 832 MW, +/- 22 ac | 22.9 ac | +4.1% |
| Bloom_South_554MW | +/- 554 MW, +/- 15 ac | 15.4 ac | +2.7% |
| Bloom_Southeast_324MW | +/- 324 MW, +/- 8 ac | 8.8 ac | +10.0% |

Same-direction bias exists on page 1 (labels 25.6 / 17 ac vs vector areas 27.2 / 18.4 ac, +6% / +8%), so the extracted polygons are consistent with how the plan was drawn; the labels are the rounded "+/-" figures. Total Bloom: 1,710 MW (Option 1: 1,685 MW).

**Build blocker to fix later (not done here):** `build_scene.py` hardcodes `BLOOM_YARD_MW = {"Bloom_North_1005MW": 1005.0, "Bloom_South_680MW": 680.0}` and looks yards up by name. An Option 2 build needs three entries added (832 / 554 / 324) or it will KeyError. The JSON itself is drop-in compatible in shape.

### Central power building
Red square, center (0.50974, 0.49258) — about 20 m south of its Option 1 position. Measured side 206.63 m (page-1 vectors measure the same 206.6 m; Option 1's JSON carries a nominal 204.3 m, ~1.1% smaller — the measured value was used here). rot 43.44, aligned with Option 2's 44.03 deg building family (page 1: vector rot 40.44 vs JSON 39.21, aligned with its 41.03 family).

### NE engine yard ("POWER GENERATION", enclosed engines)
Dark-green vector polygon, 10 unique vertices, extracted area **118.3 ac vs the +/- 112 ac label (+5.6%)** — the same +5.6% by which page 1's vector polygon (115.1 ac) exceeds its 109 ac label, so the drawing convention is consistent. Caveats vs Option 1's file:
- Option 1's `yard_uv` has 43 points and encloses 107.1 ac: it was traced from the raster at higher fidelity and sits slightly inside the vector fill. Option 2's `yard_uv` is the 10-vertex vector ring (valid, non-self-intersecting). The two yards are not point-for-point comparable.
- `rot` = 132.86 from the yard polygon's PCA axis. On page 1 the same method gives 123.12 vs JSON's 124.04 (0.9 deg off); the minimum-rectangle method was worse (128.38, 4.3 deg off), so PCA was kept.
- `u`/`v` = polygon area centroid; `len_m`/`wid_m` = the yard's minimum-rectangle envelope (1,432.9 x 433.8 m). Option 1's 740 x 126 m matches no yard geometry I could find (it looks like a nominal hall-spine spec). These four fields are unused by build_scene, which reads only `yard_uv` and `rot` from `engine`. `units: 5` and the name were carried over from Option 1.

### Landfill (former demolition debris, deed restricted)
The red-stroke outline is **identical on both pages** (minimum rect 165.7 x 149.2 m on each). Option 1's JSON rect (132.7 x 121.1 m) is an inscribed fit at 0.80-0.81x the outline's minimum rect; applying the same 0.805 factor gives **133.4 x 120.1 m at (0.71950, 0.45192), rot -56.1**. The ~3 deg rot difference vs Option 1's -59.1 mirrors the same delta between the vector minimum rect and Option 1's hand-fitted rect on page 1.

### Berm
The teal berm-corridor polygon is **byte-identical on both pages** (the berm did not move between options). `berm_uv` = corridor centerline from horizontal cross-section midpoints, 19 points, north to south. Method validated on page 1 against Option 1's hand-traced centerline (mean 1.7 m, max 8.3 m).

### Property line
The bright-green site outline path is **identical on both pages** (flattened paths match to < 0.5 pt end to end). `property_line_uv` = the same western segment Option 1 uses (a ribbon in build_scene), resampled at the same 14 arc-length fractions of the outline. It sits exactly on the drawn line; Option 1's hand-traced points sit up to ~6 pt off it, so expect sub-11 m differences from Option 1's file at the segment ends, less elsewhere.

### Roads — the one incomplete feature
Page 2's roads are only partly vector. I extracted the **5 coarse gray centerline strokes** actually drawn on page 2 (stroke color 0.588 gray, width 3.75-6 pt, named `Road_O2_01..05`, width_m 7.6 as in Option 1):
- Road_O2_01: NE diagonal along the engine yard's SW edge, (0.560, 0.271) -> (0.723, 0.503)
- Road_O2_02: short SW segment, (0.378, 0.792) -> (0.402, 0.611)
- Road_O2_03: SE campus diagonal, (0.551, 0.375) -> (0.721, 0.621)
- Road_O2_04: southern access road from Henderson Rd, (0.260, 0.733) -> (0.572, 0.470)
- Road_O2_05: western N-S campus road, (0.542, 0.236) -> (0.424, 0.638)

**Reusing Option 1's roads is not defensible for the campus interior.** Option 1's 44 segments were raster-traced (with a building-clearance filter, per its `report` block) and thread between Option 1's pads; Option 2's pads sit in different positions, so a number of Option 1 segments would cross Option 2 pads and corrupt pad grading and engine-hall fitting. The perimeter/access alignments are separately drawn on page 2 and are included above. A full Option 2 road network equivalent to Option 1's would need a raster trace of page 2 (the interior streets exist only in the aerial underlay), which is a separate pass. Until then, an Option 2 build will grade and route with these 5 main roads only.

## Dimension-line validation (task item 4b)

Both dimension lines were located in the vector layer (line segments + arrowheads) on page 2.

**Dimension 1: stated 2,188'-3" (2,188.25 ft)**
- Line endpoints (west tick PDF 765.8, 693.2; east tick PDF 1154.1, 640.6): endpoint-to-endpoint **2,236 ft (+2.2%)** — the drawn line slightly overshoots its measured points, as CAD dimensions placed on a scaled graphic often do.
- West tick -> target pad: the east tick lands exactly on the NW corner of the pad named **DC_03** here (point-to-polygon distance 0.0 ft), and the west tick sits **2,184 ft** from that pad: **-0.2% vs the stated 2,188'-3"**. The dimension is reproduced.
- West tick in site frame: **u 0.3175, v 0.3604**. Note: the task brief placed the Rischitelli parcel at approx u 0.37-0.40, v 0.19-0.21; in the calibrated frame the dimension's west end — which the plan's parcel labels put at the June S. Rischitelli lot on Lexington Dr — is at (0.3175, 0.3604). The brief's band does not match the calibrated frame.
- Nearest OSM building point to that pad within the Lexington Dr cluster: lat 40.29072, lon -79.80251 at **2,094 ft** point-to-pad. OSM entries are points (roughly house centers), not footprints, so a point can sit ~90 ft closer than the dimension's parcel-line tick; the tick-to-pad figure (2,184 ft) is the one that reproduces Langan's number.

**Dimension 2: stated 2,232'-4" (2,232.33 ft)**
- **Correction:** the second dimension reads **2,232'-4"**, per the PDF text layer and confirmed on a 300-DPI crop. (It was previously read visually as 2,282'-4"; the leading digits are partly covered by the road/berm graphic, which caused the misread.)
- Line endpoints (PDF 839.2, 842.1 -> 1236.4, 819.3): **2,270 ft (+1.7%)**. East tick lands on pad **DC_06** (0.0 ft). West tick (u 0.3493, v 0.4495) -> DC_06 pad: **2,179 ft (-2.4%)**. Nearest OSM home point to DC_06: lat 40.28776, lon -79.80164 at 2,293 ft (+2.7%). Reproduced within ~2.5%.

Both dimensions check out against the extracted geometry well inside the 5% tolerance, and both east ticks land exactly on pad corners, which independently confirms the calibration and the pad extraction.

## Other notes

- The plan also carries two more dimensions on page 2 (2,744'-10" NE and 2,482'-3" E, with rotated "REQUIRED ... 30" setback text nearby); they were not part of the ask and were not validated.
- MuPDF reports a missing xref object (14071 0 R) in this PDF; all pages, drawings, and text extracted completely despite it (the same warning appears with pdftoppm). One small stormwater image may be the missing object; it does not affect any layout feature.
- `report` key inside the JSON summarizes provenance and flags the roads and BLOOM_YARD_MW caveats for whoever builds Option 2.
- A consumption simulation of every read `build_scene.py` performs on the layout (DC list/pads, bloom yards, engine yard_uv/rot, power, landfill, berm, property line, roads) passes on the new file: 14 unique DCs, all coordinates in [0, 1], all polygons valid.
