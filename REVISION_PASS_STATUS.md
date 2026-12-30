# Revision pass status, Dec 30, 2026 (subagent run, stopped at Mac console paste)

## Done on the VM (all py_compile clean)
- build_scene.py: BERM_HEIGHT_M 10 ft -> 20 ft; collection/object/mesh renamed to 20ft;
  modeled_home drops the across-river north box; VIEW2 constants moved to 26 Oak Drive
  (u 0.39883, v 0.55444) targeting DC_10 (u 0.56297, v 0.53219), 1,807 ft to the wall;
  camera clip_end 15000 -> 30000; new build_horizon_skirt() + gis/horizon data
  (AWS terrarium z12 elevation, 100 m grid; Esri World Imagery z14 texture;
  extent local x +/-11,000 m, y +/-9,000 m; prep_horizon.py reproduces it).
- annotate_renders.py: berm text 20 ft in Views 1/2/4; View 2 fully rewritten for
  26 Oak Drive / DC-10; View 3 subtitle "555 OSM homes in scene, data center side of
  the river only"; Mount Vernon callout renamed "Oak Drive / Mount Vernon".
- renders/acoustic_stats.json recomputed over same-side homes only (839 homes):
  loudest home 60.5 dBA (was 61.6 across-river, excluded), median 54.0 (was 54.4),
  loudest western home unchanged 60.5, westward table unchanged. Model unchanged.
- run_git_recover.py: berm object name updated to Langan_20ft_High_100ft_Wide_Berm.
- run_git_build2.py (new): execs build_scene.py with --skip-export --skip-render.
- CURSOR_HANDOFF.md updated (20 ft berm, river-side homes, 26 Oak Drive).

## Synced to the Mac (byte counts verified)
build_scene.py, annotate_renders.py, run_git_recover.py, run_git_build2.py,
prep_horizon.py, CURSOR_HANDOFF.md, gis/horizon/{horizon_elev.npy,
horizon_sat.png, horizon_meta.json} in /Users/DanielVargas/Desktop/elizabeth-twp-git/

## Revision pass COMPLETE Dec 30, 2026, about 3:00pm ET
- Build finished clean (GIT BUILD2 COMPLETE about 2:33pm ET): 555 same-side homes, horizon skirt, both Bloom yards, blend saved. Recover finished clean (GIT RECOVER COMPLETE just before 2:59pm ET): GLB 139.0 MB, FBX 60.1 MB, 4 raw 4K stills (each about 85-107 s on the Metal GPU). Daniel pasted both exec lines himself; Alfred's pastes stay refused unless his real cursor is over the console.
- Annotate + PDF rebuilt on the VM. One fix after visual verification: View 2 callouts. DC-10 wall and rooflines leaders had floated in sky, and the two home callouts pointed at trees (the camera sits AT 26 Oak Drive, so no house is in frame). Retargeted from grounded points on the raw: wall (1334, 648), rooflines (640, 612), berm slope (950, 1030), and the 26 Oak Drive callout became "26 Oak Drive (Camera Position)" aimed at the foreground yard (1280, 1250); the Oak Drive Homes callout was dropped; subtitle shortened so it clears the badge, river-side sentence moved to the footer. Re-verified visually: all four leaders land on their subjects.
- Final PDF: Henderson_Road_Data_Center_3D_Visuals_Package.pdf, 5 pages, 13.09 MB (overwrote the Dec 29 PDF of the same name in work_git). All 4 annotated stills, the PDF, and the fixed annotate_renders.py were pushed back to the Mac git project folder.
- Minor, accepted: View 4 has a thin pale-blue sliver along the top-right horizon (reads as distant haze/water, not a void); View 3 footer is slightly tight at the right edge. Flythrough not touched in this pass.
- Next step is Daniel's: send the revised renders to Tim and Zach (per the Dec 30 Langan call). Zach's CAD draft is due to Tim and Daniel Mon Jan 4, 2027.

## Run launched Dec 30, 2026, about 2:13pm ET
Daniel set Mac computer control to always allow and pasted the run_git_build2.py
exec line into the console himself. Early log verified: engines placed (626 Cat
G3520K packages, shortfall 0), roads graded (max grade 8.0%), Cycles on METAL
GPU (Apple M3 Pro), 3840x2160 at 128 samples, horizon skirt built (220x180 grid
over 22,000 x 18,000 m), Bloom north yard placed (1,031 stacks, 1,005.2 MW).
A watcher polls git_build2.log and launches run_git_recover.py on completion.
Audience note from the Dec 30 Langan call: renders are for the township
commissioners ahead of rezoning, not public consumption at this stage.

## Earlier stop (superseded)
Blender 5.2.2 is open on the Mac with the Python Console already converted in the
main area, but every console paste was refused with keyboard_focus_unavailable:
the Blender window is covered by Safari (Teams "Henderson Road | Dial in") and
Messages while Daniel is actively typing on the Mac (a raise request was refused
for the same reason). Per the Dec 29 lesson, the paste lands when Daniel parks
his physical cursor over the console or the window is uncovered.

## To finish (in order)
1. In the Blender console, paste:
   exec(open('/Users/DanielVargas/Desktop/elizabeth-twp-git/run_git_build2.py').read())
   Wait for git_build2.log to end with GIT BUILD2 COMPLETE.
2. Paste: exec(open('/Users/DanielVargas/Desktop/elizabeth-twp-git/run_git_recover.py').read())
   Wait for git_recover.log GIT RECOVER COMPLETE (exports + 4 raw 4K stills).
3. Copy renders/raw_0*.png from the Mac to the VM work_git/renders/ (files.upload).
4. On the VM: python3 annotate_renders.py, then check View 2 callout targets against
   the new framing and adjust if needed, re-run annotation.
5. python3 build_pdf_package.py; verify all 4 views full-res (berm height, View 2
   same-side framing, horizon in Views 1/2/4, roads clear of buildings).
