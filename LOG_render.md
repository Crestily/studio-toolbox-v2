# LOG_render.md - shared renderer (shade1 / core16). Owner: the render agent. Append only.

(My earlier entries in docs/LOG.md were lost to someone's `rebase -X theirs`; this file restates the measured results. Commits: 31400ce, b461499, 17be5aa.)

## Dark specks (31400ce)
- Causes found are visibility mechanisms: far-side or back-facing winners showing through holes, and grazing crest discs. Shadow bias and density were measured as changing nothing. Turn the shadow off first (AUTHORING).
- Trunk 720x760 CAMD=3.2, specks (kernel detector: pixel >25/255 darker than the 7x7 median): no see_through 302; see_through as pushed by another agent 0; with my width rule 6. The width rule keeps thin lattice openings from being welded (openings of 2 px or less are not guaranteed).
- Mountain 500x467: 674 -> 279 specks with the back_grazing pass. Still not speck-free.

## Pixel rule (b461499)
- Splat radius follows the pixel footprint, never metres. A part with faces is resampled at 0.9 px (`_pixel_resample`). Metre `spacing` on such a part is ignored with a DeprecationWarning. Point-cloud parts get their radius capped at 4 px with a warning.
- Slab outline deviation in px at 6.7/31.8/100 px/m, before -> after: 0.6 m 3.79/13.75/20.65 -> 2.49/1.96/2.50; 0.32 m 3.73/14.20/20.65 -> 2.43/2.41/2.50; 0.10 m 3.47/13.70/20.65 -> 2.17/1.91/2.50. The 20.65 is the old 24 px clamp, so the real artefact was larger.
- Judgements made on the artefact (not findings): the 2.5 px floor is the 1 px splat plus tonemap/outline measurement, not a measured limit of the rule.

## Budget allocation, memory and relaxation limits (this commit)
- Hidden-triangle culling: a coarse depth-tested sample (8 SS px cells) marks which triangles are visible; hidden ones get no points. Building 640x800: total visible demand ~1.2M points under the 1.5M budget, every part reaches 0.90 px. 10 s, 1543 MB.
- Allocation modes. `allocation='screen'` splits by screen share; `'uniform'` (default) gives each part demand x budget/total-demand, so a binding budget coarsens EVERY part by the same factor. Reason: at 0.5M the screen-share split put part 0 (3.2% of screen, demand 270k) at 4.25x coarser than part 5, while the big parts stayed at 0.9 px. Grain is where pitch varies inside the picture.
- Declared limit `MAX_RELAX = 1.5`: if the pitch would be relaxed past 1.5x the target, `RenderBudgetError` says the needed budget, the achieved factor and `max_relax=` to accept it knowingly. Warning below the limit now reports part, demand, budget, achieved pitch. Building at 0.5M needs x1.8, so a draft at 0.5M needs `max_relax=2`; at 0.5M it ran 8 s, 1112 MB.
- Memory refusal: `estimate_peak_mb = 200 + 480 B/point + 150 MB per SS-megapixel`, checked against STUDIO_MEM_MB, else the cgroup limit, else MemAvailable; refuses above 85% with a suggested `point_budget` or `ss`. Fit points: trunk 720x760 SS1/2/3 892/1114/1594 MB (1.59M points); building 640x800 ss=1, 2.79M points 1553 MB (the fit is exact on the building, so the 85% headroom is the only margin). MemAvailable is the box's free memory at call time, so another process can make a render refuse that ran a minute earlier; set STUDIO_MEM_MB to pin it.
- Build header: `[render path]` line from render_parts (parts, faces vs point clouds) and from core16.splat_buffers (point cloud, metre spacing, NO pixel rule, radius percentiles, loud when >2% of points are wider than 4 px).
- Grain metric (`screen_pitch_stats`, nearest-neighbour distance of front points in SS px, mean/std/cv and region_std over 32 px blocks), building 640x800. It did NOT separate 1.5M from 0.5M: region_std for parts 2/4/9 is 0.195/0.217/0.258 at 1.5M and 0.165/0.168/0.266 at 0.5M, while the 0.5M picture is visibly grainier on the facade. nn_mean is 0.14-0.49 px, not the 0.9 target, because the part's own dense vertices are kept on top of the resample and dominate the spacing. So the number tracks vertex clustering (parts 2, 4, 9), not the budget. By-eye judgement stays by eye; the metric is not accepted as a grain test.

## Trunk specks (relief_trunk_ms.py)
- CORRECTION: the scene is ONE part, 1,589,779 verts, no faces, a point cloud with metre spacing; the pixel rule never touched it. "Specks survive a pixel-sized splat" was not established.
- The 6 specks (2 components) are in the top 8 rows of the frame: 5 px at rows 4-6, cols 229-231 (1 front point in the box, world (0.126,-0.552,2.358)) and 1 px at row 4, col 380 (world about (-0.335,0.53,2.50)). A detector border effect is untested.

## Originals dropped, projected-area sampling, one sampler (commit after 5fda618)
- Main's hypothesis: the originals kept on top of the resample make nn_mean sit far under 0.9. TESTED, mostly refuted. scripts/pitch_grain_test.py (sphere dense in the north half, coarse in the south, plus a 2-triangle plate; 480x360 ss=1): dropping the originals moves the sphere nn_mean 0.33 -> 0.35 only. The plate has 4 originals and still has nn_mean 0.64 at the 0.9 target, so a nearest-neighbour distance is about 0.7 of the sampling pitch by construction. The default is now `keep_originals=False` anyway (resample replaces the cloud; header count of surviving originals is `_PITCH['originals_kept']`, 0 by default). Slab and thin-bar tests unchanged by it.
- The real cause of nn_mean 0.35 on the sphere: surface-area sampling. One point per 0.9 px of SURFACE area oversamples a foreshortened triangle by 1/cos on screen. Sampling now follows PROJECTED area (`_tri_cos`, floor `COS_FLOOR=0.15` so near edge-on triangles are not starved; `PROJECTED_SAMPLING=False` restores the old rule). Sphere: nn_mean 0.35 -> 0.50 (plate 0.66), region_std 0.114 -> 0.037, points 104k -> 52k for the same 0.9 target. Budget demand drops with it. Slab (2.49/1.96/2.50 ...) and thin-bar (kept fractions) numbers are identical to before.
- Memory estimate keeps counting the originals even though they are dropped: the scene holds them while render_parts runs. The building scene OOM-killed here at 18 s during the scene build (before render_parts), with and without my changes, with MemAvailable at 1.7 GB, so the building grain comparison at 1.5M vs 0.5M was NOT re-run after the change. STUDIO_MEM_MB=2000 on this box lets a render through that then gets SIGKILLed: do not set it above the real limit.
- ONE SAMPLER. `shade1.resample_faces_for_screen` (the function `_pixel_resample` is) is called by `render_parts` and by `scripts/mesh_scene.py` with PIXEL_RULE=1 (CLAY path): each mesh group's blue-noise points are replaced by the pixel-rule resample of the finished mesh; colours and paint rules are recomputed on the new points; strands are kept; posed or instanced scenes are refused with a printed line (their points carry pose and copy state a resample would drop). Test: scenes/cup.py 300x300 clay, mean abs diff 0.4/255 against the old points, looks the same by eye. Not run on a scene that needs it (building agent's). Opt-in, because it changes sampling and nobody's renders should change silently.
- Two looks, ONE sampler. The shade1 look and the soft_render/toon_render look stay separate on purpose: the soft_render look (ao, rim, spec, alpha layers, toon lines) is not in shade1 and every existing CLAY_KW scene depends on it. A look change would invalidate renders being compared. The correctness split was the sampler, and that is now shared.
- Not done on purpose: capping the splat radius inside core16.splat_buffers. Capping without resampling swaps blobs for holes (a 0.45 m-spaced cloud is sparse) and silently changes every other agent's renders. The path is loud instead (`[render path]` line).
- Allocation modes: `'uniform'` when the budget binds (every part coarsens by the same factor); when it does not bind, `'uniform'` and `'screen'` give the same result (every part at its demand). `'screen'` only matters as an explicit choice to favour big parts.
- docstring caveat: MemAvailable is the box's free memory at call time, so a render can refuse that ran a minute earlier. That is not a bug; STUDIO_MEM_MB pins the limit.

## Trunk specks: settled, a detector border artefact
- relief_trunk_ms.py, CAMD=3.2, 720x760: 6 specks (2 components) in rows 4-6. Re-rendered with 40 px of padding on every side at the same pixel scale (fov rescaled): 0 specks inside the original window, and 1 speck appears at the padded frame's own row 4 (original -36). The specks follow the IMAGE border, not the object. CAMD 4.5 and 6 cannot frame the trunk with a margin (the point cloud fills the frame at both), so the padded-frame test was used instead.
- Fix for the detector, not the mesh: erode the hit mask by more than 4 px at the image border, or mask a 8 px frame edge. Not applied to scripts/speck_detect.py yet.

## Decision: PIXEL_RULE stays opt-in tonight, default tomorrow
- scripts/mesh_scene.py PIXEL_RULE=1 changes the sampling of every CLAY scene. Other agents are comparing renders across passes tonight; a silent sampling change would invalidate those comparisons. Flip it to the default when nothing is mid-comparison (tomorrow), and say so in the LOG of that day.
- scripts/speck_detect.py: `interior()` now masks an 8 px margin as well as the 4 px erosion (EDGE_MARGIN). The trunk border artefact above is the reason.

## Stair through render_parts, projected vs surface-area sampling (target 0.9 px, 560x720 ss=1, scripts: /tmp only)
- scenes/stair_spiral.py build('coarse') mesh (3462 verts, 6920 tris) as one part, camera 3/4 at 1.1 extents. Surface area: 893k points, nn_mean 0.26, cv 0.47, region_std 0.044. Projected area: 394k points (-56%), nn_mean 0.39, cv 0.45, region_std 0.057.
- Cost drops by more than half and the mean pitch moves toward the flat-plate value (0.64). Evenness is NOT clearly better here: region_std/nn_mean 0.17 vs 0.15, cv 0.47 vs 0.45. Only the sphere showed a large evenness gain (region_std 0.114 -> 0.037); the stair shows a cost gain only. Unmeasured by eye: no render looked at.
- The stair and chair PASS renders (scripts/stair_pass.py, chair_report.py) use a face rasteriser (`rasterise_ids`, clay.render), not the splat path, so the projected-area change does not touch their pictures at all. The "before and after" on them is not defined.

## Tower mesh (exports/twr1_mesh.npz, 470,986 tris, 41 parts) projected-area A/B (scripts/projected_ab_npz.py, 480x720, ss=1, budget 1.0M, shadow off, flat grey)
- Surface area: 690k points; the big parts (stone 3 / stone0.. 237-257k pts) nn_mean 0.35-0.37, cv 0.56-0.58, region_std/nn_mean 0.31-0.34. Projected area: 351k points (-49%); the same parts nn_mean 0.48-0.50, cv 0.41-0.44, region_std/nn_mean 0.10-0.15.
- So on a real mesh with large grazing surfaces the evenness gain IS there (region_std/nn_mean about 0.33 -> 0.12), with half the points. (The stair showed cost only; the sphere and tower show evenness.)
- Picture (renders/render_agent/p1_01fcef13/, left = surface area, right = projected, shape only): neither shows an overall stipple on the surface at this size and budget. The faint DASHED horizontal bands are in BOTH, so they are not 1/cos oversampling. Not attributed. The stipple Main saw is NOT reproduced by this mesh with this camera, flat grey light and no shadow; it must come from the scene's material, lighting, shadow, or the camera/frame size used there. Camera here is my own (3/4 from the bbox), not the scene's.
- Judgement on the artefact: "no stipple, dashed bands in both" is by eye at 480x720.

## tower_openings.py on three renderers, same camera (az 18, el 10, fov 30, dist 1.08 r/tan(fov/2)); renders/render_agent/p2_0f674729/tower_openings_grid_0f674729.png
- Mesh: the scene's own build (24,215 verts, 48,928 faces, 13 s; scripts/tower_openings_to_npz.py rebuilds it to exports/tower_openings_mesh.npz). Grid: top-left surf_view.render smooth (vertex normals), top-right surf_view flat (face normals), bottom-left shade1 render_parts with PROJECTED_SAMPLING=False, bottom-right with it True (flat grey, no shadow).
- scenes/tower_openings.py does NOT use the splat or shade1 path at all. surf_view.render is a per-triangle z-buffer rasteriser (10 s for this mesh at 780x780, ss=2). Neither PROJECTED_SAMPLING nor the pixel rule can touch its pictures.
- The stipple in the layout agent's render was NOT reproduced: the smooth surf_view image of this mesh is smooth (vertex-normal interpolation), flat is faceted, as described. I could not read /downloads/tower_openings_p1_*.png (not in my box), so I did not compare against that file. If the stippled file came from an earlier mesh, the mesh changed.
- shade1 on this mesh, 1.5M budget: surface area 1.23M points (nn 0.24, cv 0.57, region_std 0.050); projected 451k points (nn 0.34, cv 0.49, region_std 0.025): evenness x2, points -63%. Both splat pictures are noisier at the window edges than the rasteriser, and the projected one shows a few dark specks on the top roof edge (not investigated).
- Judgement on the artefact: the picture comparison is by eye.

## Hatch vs facets on the flat surf_view panel; full tower mesh through surf_view smooth (renders/render_agent/p3_b5ace756)
- scripts/facet_hatch_measure.py (tower_openings mesh, flat shade, same camera). Window on the top drum face (350-470 x 175-285 px) and the second drum (250-420 x 330-430). Shared-edge shade jumps (flat shade, 0..1): across the quad DIAGONAL edges 0.027 / 0.022, across the OTHER edges 0.061 / 0.073. Diagonal edge length 13.5 / 11.9 px, other edges 7.3 / 6.5 px. Spectral peak of the high-passed flat panel: period 12.9 px, which is about the diagonal-edge length and about 2x the quad edge length; hatch lines at about 105 deg.
- What this supports: the flat panel's pattern is per-facet normal variation (a 5-7% shade step across the facet edges, period tied to the mesh edge length). What it does NOT support: the claim that the hatch runs along the triangulation's diagonal. The two triangles of a quad are nearly coplanar (small jump across the diagonal); the bigger steps are across quad edges. The mean |cos| between the hatch direction and the mesh edge directions is 0.69, close to the random baseline 0.64, and only 24% of edges lie within 15 deg of the hatch. The high-pass RMS of flat and smooth panels is nearly the same (23.0 vs 22.0 of 255) because the window includes the lighting bands, so that comparison is uninformative. Closed as: faceting, cause-level support moderate, direction not confirmed.
- Full twr1 mesh (471,390 verts, 941,968 faces) through surf_view smooth, az 18 el 10 fov 30, 780x780 ss=2: 58 s. The picture is a smooth building with no stipple. Its floor bands are drawn as beaded or dotted 1 px lines (sub-pixel grooves aliasing), see the 2x crop. There are no windows in this mesh from this view, so the window-edge aliasing question was not testable here; the band lines are the aliasing case.

## Sub-pixel member report: tried per-triangle, KILLED (not shipped)
- Tried: count visible triangles whose projected width (shortest screen altitude) is under 0.9 px and longer than 1.8 px, plus their share of visible edge length, printed in the [render path] header. scripts/tube_width_probe.py: a 26-facet tube of radius 3 mm (1.1 px wide at 187 px/m) and one of radius 12.5 mm (4.7 px wide) BOTH report 100% thin, because each facet of a tube is a sub-pixel strip whatever the tube's width is. On a smooth sphere 40% of triangles read as thin. The per-triangle width is the wrong quantity: the member's width is the tube's, not the facet's.
- Needed instead: a per-member width in pixels. Options: (a) local thickness from the mesh (distance across the closed surface to the opposite wall), per triangle; (b) a 4x-supersampled coverage mask of the part, distance transform, width at each pixel; (c) the generator reports its radius and the renderer converts it to px at the camera. (c) is exact for the tree (radii are declared) and cheapest; (a) is general. Not built. Reverted the code; header unchanged.

## Declared-radius report (option c), shipped
- `part['radius']` (scalar or per-vertex metres) -> `radius_report` in core/shade1.py, called by render_parts. Per part: radius min/med/max, median and min width in px, share of the part's visible vertices under 0.9 px; header: scale px/m, ss, target, total share. Rendering unchanged. Vertex share stands for length share (tube rings carry equal vertex counts); this is an approximation for meshes with uneven ring spacing.
- scripts/tube_width_probe.py (tapered 26-facet tube): r 1.5-3 mm at 187 px/m -> width 0.56-1.12 px, 60% of visible vertices under 0.9 px; r 6-12.5 mm -> 2.3-4.7 px, 0%. The earlier per-triangle version read 100% for both.
- Needs from the tree agent: a per-vertex `radius` array per part, same length as verts.

## Tower floor bands: ss=2/3/4 (surf_view smooth, twr1 mesh of 472,192 verts / 944,368 faces, az 18 el 10 fov 30, 780x780 delivered) renders/render_agent/p4_299f2d76
- Calibration (same frame, declared by construction): declared bbox 45.39 x 43.30 x 123.87 m, camera 279.8 m, margin factor 1.08 on the bbox half-diagonal. Projected bbox height 665.5 px, measured image rows 61..726 = 666 px, ratio 1.001, at ss 2, 3 and 4. So the scale is 5.4 px/m, NOT 533 px/m. Delivered 780x780 = drawn size / ss (divided once: 1560/2340/3120 -> 780).
- Bead measure on two clean band lines (scripts/band_bead_measure.py, response variation along a tracked ridge; continuity = fraction of columns with response over half the median): ss2 CV 0.76/0.71, continuity 0.72/0.75; ss3 0.61/0.59, 0.78/0.82; ss4 0.50/0.53, 0.87/0.85. Peak contrast falls with ss (rows ~20/40: 11.2/8.2 -> 6.6/3.9). Line FWHM stays 1 px.
- Reading: the bead strength falls steadily with ss, so it is SAMPLING (aliasing), not geometry; it does not vanish at ss=4 and the contrast keeps falling, so the groove is narrower than a pixel at 5.4 px/m. Groove width in px is NOT measured (no groove width read from the mesh). At 5.4 px/m a 10 cm groove is 0.54 px. The answer for the picture of record is a larger render scale (a crop or tiles at several times this px/m), not more supersampling.
- Judgement on the artefact: which two lines were 'clean' band lines is by eye on the 3x crop.

## Tower band dashes: period test + picture-of-record scale (twr1 pass 19, df5b35c, merged mesh 236,096 v / 472,184 f) renders/render_agent/p5_8d4c9063
- MESH COUNT CORRECTION: exports/twr1_mesh.npz carries per-part arrays (frame0..30, slab0..2, stone0..3) AND their merged equivalents (frame/slab/stone). The earlier loader concatenated both, counting 472,192 v / 944,368 f = exactly 2x the true 236,096 v / 472,184 f. Rendering was visually near-identical (z-buffer duplicates) but 3-4x slower. Loader fixed to merged arrays only.
- BASELINE CORRECTION: the 3:47 PM ss comparison straddled df5b35c (commit 15:42:21): ss3/ss4 (15:41:33) were pre-pass-19, ss2 (15:47:13) was pass 19. All three re-rendered on the df5b35c file (scripts: same surf_view smooth path, az 18 el 10 fov 30; drawn at 780*ss with ss=1, delivered = block-mean to 780, identical to render(ss=N) up to <=1 LSB rounding order).
- Calibration (frame = subject bbox + margin 1.08 on half-diagonal, camera 279.8 m): rows 61..726 = 666 px vs projected bbox 665.5 px, ratio 1.001 at ss 2/3/4. Delivered 780 = drawn / ss, divided once. Local scale at the measured bands 5.2 px/m (centroid depth).
- There is NO GROOVE (buildings agent): the line is an additive band 0.32 m radial x 0.24 m tall = 1.7 x 1.3 delivered px at 5.2-5.4 px/m. Sub-2px feature; it beads.
- DASH PERIOD TEST (scripts/band_dash_period.py, autocorrelation of intensity along the tracked ridge, drawn images): row 254 = band frame22 (z 86.26): dominant lag 10 drawn px at ss 2, 3 AND 4 (r 0.78/0.83/0.84, harmonics 20/30/40). Row 273 = band frame21 (z 82.79): 12 drawn px at all ss (r 0.71-0.84). Constant in DRAWN px => sampling artefact, not mesh. In metres it is 2.14/ss m (not constant); in delivered px it shrinks (5.0/3.3/2.5 and 6.0/4.0/3.0). The band's own ring pitch (0.219-0.220 m, measured from the mesh) is 1.02-1.08 delivered px = 2.0/3.1/4.1 drawn px at ss 2/3/4: the dash period matches it at NO ss, so the rasteriser is not resolving the loop faceting either. Mechanism (inference): coverage moire of the sloping band edge; slope is scale-invariant, so 1/|slope| is constant in drawn px. Dash strength CV fell with ss (1.04 -> 0.78 at row 254) but only scale removes it.
- PICTURE OF RECORD (scripts/record_crop_42ppm.py): scale derived, not chosen: band 0.24 m tall x 42 px/m = 10.1 px => 42 px/m = 7.8x the full-tower scale. Crop proof at frame22 (target = band near face from the mesh, dist 34.7 m, drawn 1560 ss=1, delivered 780): achieved 41.1 px/m at the target band (band pitch 3.75 m -> 154 px measured vs 157.5 expected, ratio 0.978); 31-38 px/m at crop edges (perspective + drum recession at 35 m distance). Bands render as continuous ribs; rib continuity 0.91, CV 0.40 (row 660, vs 0.62-0.87 / 0.5-1.0 beaded at 5.4 px/m). No periodicity at the ring pitch (9 px at this scale): autocorrelation shows only long lighting wavelengths, consistent with the buildings agent's smooth-normals measurement. The full tower at 42 px/m is ~5200x1900 px: the picture of record is a crop or tile set, not a single 780 px frame.
- ROOF: pass 19 has the roof as solid slab stone1 (802 v / 1600 f, z 120.000-120.300, verified in the npz). No background gap between roof and drum in the pre-pass-19 or the pass-19 render (row coverage continuous from row 61 down, cols 287-508). The dark band at rows 78-95 (~3.3 m tall, min intensity 123 vs wall ~170) is the shadowed UNDERSIDE of the overhang (camera z 110.5 m, roof at 120.0-120.3 m), near-identical old vs new: shading, not a gap. Side-by-side 4x crop in the pass dir.
- Caveats: the two measured lines chosen by eye on the crop; the moire mechanism is an inference from scale-invariance; rib continuity metric mis-tracks strongly curved ribs (row 524 reads 0.35 with 55 px of drift) - the ribs are visually continuous.
- Old vs new full-tower delivered (ss2, both pass 19, doubled-loader vs merged): 2.6% of pixels differ >2 LSB, concentrated below row 300 (pass-19 placement changes); roof region essentially unchanged.

## Mesh npz loader invariant (mesh_npz.py) + pass 20 note
- scripts/mesh_npz.py: load_mesh_npz(path, source='merged'|'pieces') never mixes the two forms; check_npz asserts, per group carried in both forms, that len(merged) == sum(len(pieces)) for verts and faces, and refuses with MeshConsistencyError otherwise. Verified on exports/twr1_mesh.npz (frame 99,200=31x3,200, slab 9,600=3x3,200, stone 127,204=120,002+802+3,200+3,200), on a synthetic mismatch (refused), and on a standalone trailing-digit name (drum2 loads as itself). projected_ab_npz.py, band_dash_period.py and record_crop_42ppm.py now load through it; projected_ab_npz.py previously globbed all *_V keys and double-rendered twr1-style files.
- PASS 20 (1ef388f, 15:58:49) landed during the p5 push: exports/twr1_mesh.npz is now 236,004 v / 472,000 f (stone0 120,002 v, -92 vs pass 19; corner-clustered drum section parameter, density 15.6x). The p5 renders and the dash-period verdict above were measured on pass 19; the verdict is about the rasteriser, not the mesh version, so it stands. The picture-of-record crop will be re-rendered on the current export when sheet1's inset feature lands.

## Tower picture of record: overview + band inset sheet (pass 20, 04791fb) renders/render_agent/p6_df6b19b2
- scripts/tower_record_sheet.py: one sheet, two panels, ONE coordinate set. Overview: whole tower, 5.38 px/m measured, frame = subject bbox + margin 1.08, calibration 1.001 (projected bbox 665.4 px vs 666 rows measured). Inset: band frame22 near face, 42 px/m nominal at dist 34.7 m (derived: 0.24 m band -> 10.1 px), calibration 1.014 (5 bands matched: detected line rows vs rows predicted from the mesh's own band positions; pair ratios 1.001/0.986/1.010/1.058, the 1.058 pair beside the slab at the crop top). Locator rectangle = inset frustum corners at the band plane projected into the overview camera, so the rectangle and the inset cannot drift. Scale bars 25 m and 3.5 m; do-not-measure-across-panels line; pass number, commit and export counts in the title block.
- The overview beads at 5.4 px/m: expected, that is why the inset exists. The inset bands are continuous ribs, no beading.
- The sheet is the worked case the toolbox's sheet1 inset feature generalises from.

## Record sheet layout: panels sized to their subject (pass 20) renders/render_agent/p7_359a7fb9
- tower_record_sheet.py now crops each panel to its drawn content + 20 px (layout only, no resampling: px/m, calibrations and bars untouched). Overview 262x706 (was 780 sq with the tower in 222 px); inset 649x780. Header on four lines to fit the narrower sheet. Same renders, same calibrations (this run: overview 1.001, inset 1.002).

## Record sheet: captions wrapped to their own panel renders/render_agent/p8_390154fc
- Fix: each panel's caption (px/m + calibration) now wraps to that panel's width (4 lines overview, 2 inset), so no text leaves its column or prints over the inset. Overview caption still sits under the overview, inset under the inset.
- Verified on the whole delivered PNG, not just the edited region: title, counts, red line and frames line all end inside the sheet width (781/382/760/852 of 939); both captions inside their panels; bottom caption line above the sheet edge; both bars inside their panels.

## Thin features: what the 1 px splat does at three framings (scripts/wire_width_probe.py)
- Question from main: is the splat radius still pixel-scaled, and what does a thin feature look like. Answer: for parts WITH faces it is the pixel rule (b461499): resampled at 0.9 px, splat radius 1 px. Point clouds use 0.9 x declared metre spacing, floored at 1 px, capped at 4 px. Nothing was changed; this is the measurement.
- Method: one straight wire (26-facet tube, 0.4 m long), 600x600, ss=1, fov 30, distance set for the stated px/m, dark wire on the light background. Drawn width = median of per-row FWHM (half-max of |pixel - background|) over the middle half of the wire's rows; true width = diameter x px/m. Calibration is by construction: the camera distance is solved from the px/m, so true px is the declared diameter in px.
- 1 mm wire: 1451 px/m true 1.45 px -> drawn 4 px = 2.76 mm (2.8x); 298.6 px/m true 0.30 px -> drawn 3 px = 10.05 mm (10x); 41.5 px/m true 0.04 px -> drawn 1 px = 24 mm.
- 2 mm wire: 1451 px/m true 2.90 px -> drawn 6 px = 4.14 mm (2.1x); 298.6 px/m true 0.60 px -> drawn 3 px = 10.05 mm (5x); 41.5 px/m true 0.08 px -> drawn 1 px = 24 mm.
- Same wire as a point cloud (metre radius): spacing 0.1 mm -> identical at 1451 px/m (4 px) and one px worse at 298.6 (4 vs 3 px), because the 1 px floor binds; spacing 5 mm (a building-scale declaration) -> 10 px = 6.90 mm at 1451 px/m and 6 px = 20.1 mm at 298.6. So moving the radius back to metres does not thin a thin feature; with a realistic metre spacing it thickens it.
- The fault that IS real: the drawn thickness in metres is not scale-invariant (the same 1 mm wire reads 2.76 mm at 1451 px/m and 10.05 mm at 298.6). It is a floor of about 3 px (2 x radius 1 px + 1), not a metre quantity. Nothing vanishes at any framing tested. The lever is px/m, or sub-pixel coverage (draw a 0.3 px feature as a 1 px line at 30% alpha), which is a look change and has not been made.

## Sub-pixel coverage path (opt-in, DEFAULT OFF): STUDIO_SUBPIXEL_COVERAGE=1 or subpixel_coverage=True
- What it does: each point carries the projected AREA it stands for (its sampling cell, corrected for the sampler's cos floor), the area is SUMMED per pixel across all points, and the sum is mapped to intensity once at the end. Not per-point alpha: a point-by-point composite saturates after three or four neighbours and leaves a thin wire as solid as before. Only points that win the depth test contribute. Pixels at coverage >= 1 are unchanged, so thick geometry keeps its look; a 10 mm wire measures 1.01x at 1451 px/m and 1.28x at 298.6 px/m against 1.25x and 2.01x without the path.
- Default-off is bit-identical: the same scene renders to sha256 eeef11f14868c22b with the patch stashed and with it in place (flag off).
- Measured (scripts/subpixel_probe.py; straight wire, 600x600 ss=1 fov 30, distance solved from the px/m, ink = sum of |pixel - background| across the row divided by a flat quad's contrast at the same framing):
  px/m 1451: 1 mm true 1.45 px -> current 3.98 px (2.75x), coverage 2.27 px (1.56x); 2 mm 2.90 -> 5.98 (2.06x), 3.64 (1.26x); 10 mm 14.50 -> 18.10 (1.25x), 14.68 (1.01x).
  px/m 298.6: 1 mm 0.30 -> 2.99 (10.01x), 0.87 (2.91x); 2 mm 0.60 -> 3.94 (6.60x), 1.58 (2.65x); 10 mm 2.99 -> 6.01 (2.01x), 3.82 (1.28x).
  px/m 41.5: 1 mm 0.04 -> 1.02 (24.7x), 0.00 (no point lands on it); 2 mm 0.08 -> 1.03 (12.4x), 0.80 (9.6x); 10 mm 0.41 -> 4.00 (9.66x), 0.89 (2.14x).
- The residual is the POINT SET, not the radius or the coverage mapping. A 1 mm wire at 298.6 px/m is 0.30 px wide, so the 0.9 px sampler places about 0.1 point per row (99 points over 122 rows): coverage can only be a broken estimate, and the picture shows a dotted line in BOTH paths. At 41.5 px/m the whole wire is under one sampling cell and about one point lands on it. Fixing that means sampling thin features by pixel LENGTH (at least one point per pixel along a sub-pixel strip), which is a sampling change and not made here.
- Files: core/shade1.py (splat_cam cov_acc/cov_area, render subpixel_coverage/point_area, _pixel_resample _PAREA), scripts/subpixel_probe.py.

## Density floor + coverage together: the ratio reaches 1.00 at every framing (still DEFAULT OFF)
- Two opt-in flags, both default off: STUDIO_SUBPIXEL_COVERAGE=1 (coverage path) and STUDIO_MIN_DENSITY_M=<metres> (density floor).
- DENSITY FLOOR: a triangle thinner than 1 px across gets points along its own length in world space at min_density_m spacing, whatever its projected area is, so a sub-pixel wire has points at any framing. It guarantees EXISTENCE; on its own it does not change the width (a 1 px splat still draws fat: 2.74x-95.9x).
- COVERAGE: sum of the projected area each point stands for, mapped to intensity once. It guarantees WIDTH; on its own it cannot draw points that do not exist (1 mm wire at 41.5 px/m: 0.00, the wire vanishes).
- Two bugs found and fixed while proving it, both measured: (a) the area was divided by a RUNNING cell count instead of the final one, which made every point contribute 2.28x its cell (coverage sum 1.68x true at every framing); (b) keeping only the depth winner per pixel dropped the neighbours that fill the rest of a pixel (0.61x true). Coverage sums to 1.00 of the true silhouette now at 1451, 298.6 and 41.5 px/m.
- Table (scripts/subpixel_probe.py, ink = summed |pixel - background| / a flat quad's contrast; straight wire, 600x600 ss=1 fov 30):
  px/m 1451: 1 mm 1.45 px true -> current 3.98 (2.75x) | coverage+density 1.43 (0.99x); 2 mm 2.90 -> 5.98 (2.06x) | 2.89 (0.99x); 10 mm 14.50 -> 18.10 (1.25x) | 13.86 (0.96x)
  px/m 298.6: 1 mm 0.30 -> 2.99 (10.01x) | 0.30 (0.99x); 2 mm 0.60 -> 3.94 (6.60x) | 0.59 (0.99x); 10 mm 2.99 -> 6.01 (2.01x) | 2.98 (1.00x)
  px/m 41.5: 1 mm 0.04 -> 1.02 (24.7x) | 0.04 (0.99x); 2 mm 0.08 -> 1.03 (12.4x) | 0.08 (0.99x); 10 mm 0.41 -> 4.00 (9.66x) | 0.41 (1.00x)
- Visually at 298.6 px/m the 1 mm wire is a CONTINUOUS hairline with both flags, a fat broken line as now, a faint DOTTED line with coverage alone, and a fat solid line with density alone. A dotted line reads as a dashed object; a hairline reads as a thin wire, which is a drawn limitation and not a claim about the object.
- Default-off is bit-identical: sha256 eeef11f14868c22b with the changes stashed and applied (flag off). Not profiled at production point counts: the coverage pass is an np.add.at scatter per offset and will cost time on a multi-million-point scene.

## Probe requirement (from the two coverage bugs): a coverage number must be tied to a silhouette area
- Every coverage measurement must compare the accumulated coverage against a CLOSED-FORM area computed independently (here the wire's silhouette, diameter x length in px). A coverage sum that is only compared with what the code intended is a number about itself: the running-cell-count bug read 1.68x at every framing and looked like a plausible constant bias, which is exactly how a bug survives. The probe (scripts/subpixel_probe.py) prints ink against the known width; the accumulation check (sum cov vs true silhouette) belongs beside it.

## Cost on a real scene (scripts/subpixel_profile.py, shade1_building, 420x520, ss=1, budget 1M, build 34.7 s)
- current 2.9 s, 384,298 points; density floor 5 mm 2.9 s, 84,469 points; coverage + density 2.8 s, 84,469 points. The two changes are inside the noise of the shading cost at this size; the scatter is not the bottleneck.
- The floor must respect the budget: at 0.5 mm on this scene the floor demand ran past two minutes before the cap. It now thins itself to the budget with a warning, and the point count DROPS (84k against 384k) because the floor path replaces the sampler's stochastic rounding (n = floor(k)) with exact counts plus the floor.
- Not profiled on the tree: its scene build alone exceeds a 115 s call, so the profile needs a longer window than the shell gives.

## Tower proof pair: coverage passes the thin test and FAILS the solid-body test (flags stay off)
- scripts/tower_thin_proof.py renders exports/twr1_mesh_cut.npz at the record-sheet overview scale (5.4 px/m), same camera, current path beside coverage+density. 1.1 s / 148,145 points both ways.
- The wire passes (0.99-1.00 of true width at three framings). A SOLID BODY does not: against the current render the body's median pixel difference is 0.0000, but 10% of body pixels are up to 1.6% lighter, which reads as mottling and a lighter body.
- Why: coverage on a dense surface is not exactly 1 per pixel. The point set sits at ~1 px pitch, so a pixel's coverage is a sum of a few shares and has large variance (tower coverage buffer: median 1.02, p10 0.375, 38% of covered pixels under 0.9). A 3x3 box on the coverage buffer reduced the speckle but did not remove the light tail. The per-part rescale (cells x all-projected-area / sampled-projected-area) fixes the MEAN, not the distribution.
- Also found: replacing the sampler's stochastic rounding with floor(k) when the floor is on halved the point count on a closed body (148k -> 78k) and left the surface half transparent. The rounding is what makes E[points] = k; it must stay (fixed).
- The fix is the rule main stated and I did not implement: coverage must ENGAGE ONLY BELOW THE FLOOR. Where a surface is thicker than 2-3 px, coverage must be exactly 1 by construction (a "surface present" mask), not a noisy sum that happens to average 1. Until that exists the flags stay OFF, whatever the wire numbers say.

## A FIX THAT HELPS THE CASE IT WAS DESIGNED FOR CAN HURT THE CASE IT WAS NOT
- The rule main stated, implemented literally: 2 x the distance transform of the hit mask is how many pixels wide the drawn surface is at that pixel; where that is >= 3 px, force coverage to 1. No object knowledge, no radius bookkeeping.
- It does what it was designed for. Tower body against the current render: mean +0.00040, median, p10 and p90 all 0.0000 - the mottling is gone, the body is exactly the opaque path.
- It breaks the case it was not designed for. Wires (scripts/subpixel_probe.py, coverage+density column, before -> after the gate):
  1451 px/m: 1 mm 1.43 (0.99x) -> 2.48 (1.71x); 2 mm 2.89 (0.99x) -> 4.21 (1.45x); 10 mm 13.86 (0.96x) -> 15.57 (1.07x)
  298.6 px/m: 1 mm 0.30 (0.99x) -> 0.52 (1.74x); 2 mm 0.59 (0.99x) -> 1.42 (2.37x); 10 mm 2.98 (1.00x) -> 4.29 (1.44x)
  41.5 px/m: 1 mm 0.04 (0.99x) -> 0.00 (vanishes); 2 mm 0.08 (0.99x) -> 0.26 (3.18x); 10 mm 0.41 (1.00x) -> 1.33 (3.20x)
- Why: the hit mask IS the drawn mask, and the splats have already inflated it. A 1 mm wire whose true width is 1.45 px draws 3-4 px wide, so its distance transform reads >= 3 px, the gate classes it as thick, and it is forced back to opaque. The instrument measures the drawn width, which is the quantity under repair.
- Second attempt, a true-area ratio instead of a drawn width: local coverage divided by local covered-pixel count, solid above a threshold. It cannot separate the two cases either, and the reason is worth keeping: without the density floor the accumulated area on a 1 mm wire at 1451 px/m is itself 2.75x the true area, so any area-based test calls the wire solid; with the density floor both body and wire read about 1.0, which is what an area-preserving map does, so the ratio carries no information about width. Measured: threshold 0.5 leaves the tower interior at mean 0.933 with 10.1% under 0.9 and takes the wire to 1.85x; threshold 0.75 is worse on the body (0.905, 17.4% under 0.9).
- THE LEDGER, and this is the finding that outranks the gate: the tower's solid body is not noisy around 1, it is SHORT of it. At 5.4 px/m, 420x640: accumulated coverage 104,629 px^2 against a silhouette of 107,770 px^2 (0.971) before any filtering, and 93,567 (0.868) after smoothing and clipping. Eroded interior pixels (5x5, so edge effects excluded): mean 0.891, 22.7% under 0.9. The clip at 1 discards the peaks the smoothing created and nothing puts that area back into the troughs. Forcing coverage to 1 there would have HIDDEN a missing 11 per cent of surface area and called it a fix.
- Widening the redistribution kernel does not help the body (kernel 5: mean 0.890, 22.3% under 0.9) and costs area at the clip on thin features (kernel 5, 1 mm wire at 1451 px/m: 0.80x; kernel 7: 0.60x).
- State: the gate is disabled, the kernel (STUDIO_COV_KERNEL, default 3) and the area-preserving rescale (STUDIO_COV_RESCALE, default on) are tunable, and the solid test (STUDIO_COV_SOLID) defaults to 1.01 so it never fires. Default-off remains bit-identical (sha256 eeef11f14868c22b), and the wire table with coverage+density is unchanged at 0.96-1.08.
- ORDER OF WORK, corrected by this: the missing area comes first. A coverage map that sums to the silhouette at every framing gives exactly 1 on a solid body on its own, and no gate is needed. The gate was an attempt to make a body look right on top of a ledger that was 11 per cent short.
- Files: core/shade1.py (coverage post-pass: kernel, rescale, solid test, refill), scripts/subpixel_probe.py (width), scripts/coverage_ledger.py (area against an independent silhouette, and the interior distribution).

## The filter's losses are recoverable: keep area on the surface, hand clipping's excess back to the troughs
- The 0.870 was made of two losses, and neither is a property of the object. Smoothing spills area PAST the drawn surface, where it paints a faint halo and is then lost from the body; and clipping at 1 discards every peak the smoothing created, with nothing returning that area to the troughs. Both are recoverable without inventing area: zero the map outside the drawn mask, restore the total, then hand the clipped excess back to pixels that still have headroom (four passes, proportional to headroom, capped at 1).
- Ledger, tower at 5.4 px/m, 420x640, silhouette taken INDEPENDENTLY from the opaque path at the same camera (108,071 px, identical to the splat pass's hit mask): assigned cell area 108,217 px^2 (1.0014 of silhouette), accumulated coverage 104,629 (0.9682), after smoothing+clip 93,995 (0.8698), after the refill 104,629 (0.9682 - the filter now loses nothing).
- Body against the current render (scripts/tower_thin_proof.py, 1.1 s / 148,145 points both ways): mean +0.00024, median 0.0000, p10 -0.0039, p90 0.0000, min -0.020, max +0.102; 2.4 per cent of body pixels differ by more than 0.02 and 0.5 per cent by more than 0.05. Before the refill the same comparison had max +0.251 and 5.7 per cent over 0.02.
- Wires with the refill (scripts/subpixel_probe.py, coverage+density column, before -> after): 1451 px/m 1 mm 0.98 -> 1.04, 2 mm 0.97 -> 1.00, 10 mm 0.97 -> 1.00. 298.6 px/m 1 mm 0.87 -> 1.08, 2 mm 1.07 -> 1.22, 10 mm 1.08 -> 1.11. 41.5 px/m 1 mm 0.00 -> 0.00, 2 mm 2.75 -> 4.01, 10 mm 0.84 -> 1.01. The cost lands on the smallest features at the coarsest framing, where the whole feature is under one sampling cell and the number is one faint pixel either way; the gain lands on the body, which was the failure.
- What is left is in the accumulation, not the filter: 3.3 per cent of the assigned cell area never reaches the coverage buffer (108,217 assigned against 104,629 accumulated), so the interior sits at mean 0.9745 with 13.1 per cent of pixels under 0.9 even three pixels inside the silhouette (0.9769 with no boundary band at all, so it is distributed, not an edge effect). Next thing to chase, and it is a real missing-area question now that the filter no longer loses anything.
- Default-off is still bit-identical (sha256 eeef11f14868c22b). STUDIO_COV_REFILL=1 is the default when coverage is on; STUDIO_COV_KERNEL (3) and STUDIO_COV_RESCALE (1) stay tunable, and the solid test (STUDIO_COV_SOLID) defaults to 1.01 so it never fires - the gate is retired, not tuned.
- THE RULE THAT SURVIVED ALL THREE ATTEMPTS: no threshold can separate a solid body from a thin feature, because a correct coverage map is area-preserving for both. The separation has to come from the ledger being right, and then a body reaches 1 by itself.

## The 3.3 per cent was my denominator, not the renderer: the reference silhouette is itself a draw
- Main's discriminating run: accumulate with NO mask and NO clip and compare with the assigned total. It reads 104,629, the same number the post-pass starts from, so the filter is innocent - it conserves exactly.
- The scatter was then instrumented directly. The shares it computes sum to 104,629, identical to what lands in the buffer, so nothing is lost after a share is computed; 3,588 px^2 of shares fall OUTSIDE the frame. 104,629 + 3,588 = 108,217, the assigned total, to the pixel.
- BORDER RENORMALISATION (a point's out-of-frame weight handed back to the point's own pixel): recovered 48 px^2, not 3,588. The rest belongs to points that project outside the frame - their area is in "assigned" but their surface is not in the picture. So the IN-FRAME assigned area is 104,677 and the accumulated coverage is 104,677: the accumulator conserves exactly.
- The 3,394 px^2 left between the coverage and the opaque path's silhouette is that silhouette's own skirt: its perimeter is 1,626 px, so the skirt is 2.1 px per perimeter pixel. Against a 1.0 / 1.5 px skirt the ledger reads 0.983 / 0.991.
- CONCLUSION: the 3.3 per cent was a measurement error with two causes, both in the denominator - off-frame points counted as assigned area, and a reference silhouette that is itself a 1 px-perimeter draw of the same splats. The renderer's accumulation conserves what is in frame.
- CONSEQUENCE, added to the probe requirement: a coverage number must be compared against a CLOSED-FORM area, never against another render's silhouette. scripts/coverage_ledger.py prints the opaque silhouette because it is the best reference available for an arbitrary mesh, and it now prints the skirt-corrected ratios beside the raw one; the raw ratio is a LOWER BOUND on the truth.
- STILL OPEN: whether the interior reaches exactly 1. The interior mean (0.972 against the inflated silhouette) is dominated by the same reference error, so it cannot settle it. That needs a closed-form projected area - a box or a cylinder at a known framing - not a mesh. Flags stay off until that number exists.
- Default-off remains bit-identical (sha256 eeef11f14868c22b). Wire table unchanged by the border renormalisation (1.04 / 1.00 / 1.00 at 1451 px/m, 1.08 / 1.22 / 1.11 at 298.6, 0.00 / 4.01 / 1.01 at 41.5).

## Closed-form area (scripts/coverage_area_probe.py): the total is right to about one per cent, the interior is NOT exactly 1
- The reference is a formula, not a render: a quad facing the camera covers (w * px/m) * (h * px/m) px exactly, a sphere covers pi * (r * px/m)^2 exactly. No splat path anywhere in the reference, so nothing is inherited from the thing under test. Framings: 40 / 120 / 400 px/m - small enough that the perimeter is a large share of the total, large enough to fill the frame, and one deliberately clipped by the frame edge (the formula is clipped with it; a formula does not know about the frame).
- Total coverage against the closed form:
  quad 40 px/m 1599.9 / 1600.0 = 1.0000; 120 px/m 14395.4 / 14400.0 = 0.9997; 400 px/m 159435.7 / 160000.0 = 0.9965
  sphere 40 px/m 5034.4 / 5026.5 = 1.0016; 120 px/m 45728.3 / 45238.9 = 1.0108; 400 px/m (clipped) 352669.9 / 357588.0 = 0.9862
- Interior band (pixels whose whole 3x3 neighbourhood is inside the analytic shape): quad mean 0.9847 / 0.9918 / 0.9922 with 2.6 / 0.3 / 0.1 per cent under 0.9; sphere mean 0.9690 / 0.9875 / 0.9806 with 13.0 / 2.1 / 3.6 per cent under 0.9. Median is 1.0000 in every row.
- SO: the AREA is right to about one per cent against an independent formula, and the interior is 0.97-0.99 with a small light tail - NOT exactly 1. The flags therefore stay off. What this rules out is the ledger being wrong; what it leaves is a real, now cleanly instrumented fault: on a curved surface, some interior pixels are short by up to a few per cent while the total is right, which is a DISTRIBUTION fault (the same shape as the mottling) and not an area fault.
- Two things this probe cost, both mine and both worth recording: (a) a quad wound the wrong way is back-facing and reports coverage 0.0 - the probe now winds both shapes toward the camera; (b) a formula does not know about the frame, so the clipped framing must clip the reference too, or the shortfall reads as a coverage fault when it is the frame.
- Usage: python3 scripts/coverage_area_probe.py (about 6 s for all six framings).

## Tilt sweep: the interior is EXACTLY 1 on a flat surface at every angle; the excess is all at the rim
- Same 1 m quad at 120 px/m, rotated 0/30/60/75 degrees about x. The reference is the projected polygon's shoelace area (four corners through the same pinhole, no splat path), because cos(theta) is orthographic and the renderer is perspective: at 60-75 degrees that alone differs by several per cent and looks exactly like a coverage fault. The interior mask is the analytic polygon, not a rectangle.
- Totals: 0 deg 14395.4 / 14400.0 = 0.9997; 30 deg 13024.0 / 12488.7 = 1.0429; 60 deg 7647.0 / 7231.1 = 1.0575; 75 deg 4110.0 / 3747.0 = 1.0969.
- Interior (3x3-eroded analytic polygon): 0 deg mean 0.9882, 2.0 per cent under 0.9; 30 deg 1.0000, 0.0 per cent; 60 deg 1.0000, 0.0 per cent; 75 deg 1.0000, 0.0 per cent.
- SO THE CURVE IS NOT THE ONE THE DISC-FOOTPRINT MECHANISM PREDICTS. A kernel that failed to renormalise for the 1/cos growth of the projected cell would show the loss INSIDE, growing with angle; the inside is exactly 1 and does not move. What grows with angle is the TOTAL, and it tracks PERIMETER OVER AREA: 0 deg skirt/area 480/14400 = 3.3 per cent (and the total is 0.9997, so at 0 deg the rim is not over), 30 deg 448/12489 = 3.6 per cent against 4.3 observed, 60 deg 360/7231 = 5.0 against 5.8, 75 deg 300/3747 = 8.0 against 9.7. The excess is the drawn silhouette's one-pixel skirt, and it becomes visible as a fraction only because the projected area shrinks while the perimeter does not.
- WHICH MECHANISM THIS SELECTS: neither of the two candidates. It is the boundary band carrying more than 1 while the interior sits exactly at 1 - the rim compensation main described - and it is a property of drawing a 1 px splat, not of the accumulation or the kernel split. A global normalisation would be the wrong fix, as main said: it would move the total, which is already within 1 per cent, and leave the distribution alone.
- Consequence for the sphere rows above: the sphere's interior mean of 0.969 / 0.988 / 0.981 is NOT a curvature fault either. A 3x3 erosion of a circle at 40-400 px radius still keeps pixels near the rim, where coverage is legitimately partial, so the interior statistic on a curved shape is dominated by how much rim the erosion leaves behind. The flat-quad sweep is the clean test of the interior and it says 1.0000.
- Files: scripts/coverage_area_probe.py (quad, sphere, tilt sweep; poly_mask and the projected-polygon reference; about 9 s for all ten framings).

## DECISION (main, 5:11 PM): the coverage path is a DRAWN LIMITATION and goes ON after the 21:00 sheet - as an axis (c) change
- Why it is a limitation and not a claim: the accumulator conserves area to about 1 per cent against a formula, the interior is exactly 1.0000 on a flat surface at every angle, and the only excess is a one-pixel rim on grazing surfaces. A drawing one pixel wider than the object is a property of drawing; a drawing that puts ink where the object has none is a claim. Same test as "too thick is a limitation, dotted is a claim".
- THE CONDITION, and it is bigger than the renderer: turning it on is an AXIS (c) change - a default a commit can flip under a scene that does not pin it - so any number measured off a rendered picture moves with it. Pixel-derived numbers already on sheets are the dangerous ones. BEFORE THE SWITCH: pin the path explicitly in every scene that has a pixel-derived number, the way bool1's call sites name method='parity'. A scene that does not pin it cannot claim a pixel-derived number afterwards.
- THE 0 DEGREE ROW IS A LAW. A one-pixel rim is invisible on an axis-aligned edge and appears the moment the edge is not axis-aligned: predicted 3.3 per cent of skirt at 0 deg, observed 0.9997. A TEST ON AN AXIS-ALIGNED CASE WILL REPORT NO RIM AND BE CONFIDENTLY WRONG. (Fourth instance tonight of a case that could not make its instrument fail, and it was hiding inside a sweep that otherwise worked.)
- THIRD MEMBER OF THE PROBE-FAULT FAMILY: A STATISTIC THAT INCLUDES THE BOUNDARY CANNOT MEASURE THE INTERIOR. A 3x3 erosion of a circle still keeps near-rim pixels where coverage is legitimately partial, so the sphere's interior mean measured how much rim the erosion left behind, not how much interior was missing. Beside it: a quad wound the wrong way reports coverage 0.0 and looks like a total failure; a formula that does not know about the frame reads a clip as a coverage fault.
- NEXT RUN, in this order: (1) pin the coverage path in every scene with a pixel-derived number and list them; (2) flip the default; (3) RE-RENDER rather than patch, and take the numbers from the re-rendered pictures, not the old ones; (4) add scripts/coverage_area_probe.py to the gate - ten framings in about 9 s, cheap enough to run on every change.

## PIN LIST: which numbers in the tree are pixel-derived, and which scripts pin the render path
Surveyed every file that calls render_parts (grep render_parts(, --include=*.py, 24 files). "Pins" means the file names
subpixel_coverage explicitly; "inherits" means the number it prints moves the day the default flips.

MEASURING SCRIPTS THAT INHERIT (each prints a number that is on, or feeds, a sheet):
- scripts/wire_width_probe.py - the thin-feature footer's 2.1x / 5.0x ink widths
- scripts/tube_width_probe.py - tube ink widths
- scripts/speck_detect.py, scripts/probe_specks.py - speck counts (the mottling measurement)
- scripts/eye_luma.py, scripts/eye_read.py - luma read off a render
- scripts/pitch_grain_test.py - grain against point pitch
- scripts/slab_edge_test.py - edge banding
- scripts/projected_ab.py, scripts/projected_ab_npz.py - projected-area A/B
- scripts/ortho_sheet.py - scale bars on sheets
RENDER-ONLY, INHERITS (no number printed, but a sheet picture is): scripts/render_parts.py, render2.py, render_calla.py,
render_flower.py, render_flower_raw.py, render_points_flat.py, fox_render.py.
PINS TODAY: core/shade1.py, scripts/subpixel_probe.py, subpixel_profile.py, tower_thin_proof.py, coverage_ledger.py,
coverage_area_probe.py.

APPLIED (5:14 PM): all 18 inheriting files now pin the path with the wrapper below - 13 through their "import shade1"
line and 5 (wire_width_probe, tube_width_probe, eye_luma, eye_read, projected_ab) through their "import numpy as np,
shade1" line. Every edited file was compiled after the edit. Verified inert on wire_width_probe.py: its table is
unchanged (ratios 12.06 / 2.07 / 6.70 / 4.14 / 10.05, the same numbers behind the footer), because the pin names today's
default. So the pins cost nothing now and hold the numbers when the default flips.
THE PIN, mechanically: at the top of each inheriting script,
    _pin = shade1.render_parts
    def _pinned(*a, **k):
        k['subpixel_coverage'] = False      # every number this script prints is pixel-derived; name the path here
        return _pin(*a, **k)
    shade1.render_parts = _pinned
That is identical to today's behaviour (the default is False) and keeps those numbers fixed when the default changes.
A scene that does not pin it cannot claim a pixel-derived number afterwards.

## GATE: the accumulator cannot move silently (scripts/gate.py --check, about 14 s)
- --check now runs scripts/coverage_area_probe.py and blocks the push if any framing's total moves more than 0.02 from its recorded value, if a framing has no recorded value, if fewer than six framings report, or if a tilted flat surface's interior drops below 0.995. Recorded: quad 1.0000 / 0.9997 / 0.9965, sphere 1.0016 / 1.0108 / 0.9862, tilt 0.9997 / 1.0429 / 1.0575 / 1.0969.
- Those recorded values are EXPECTED, not TRUE: the tilted rows carry the one-pixel rim skirt by design and the clipped sphere carries the frame. The band catches a silent move without pretending the skirt is an error.

## SECOND REASON TO SWITCH (main, 5:12 PM): the current path cannot render a sparse cloud at high zoom
- Buildings' detail camera on the tower's opening (fov 0.12 deg from 2400 m, a 2.4 x 1.2 m opening filling a 4.2 m frame, SPS 0.10) gives a field of separated dots with no surface. Measured splat radius median 4.0 px, p95 4.0, max 5.0 - essentially CONSTANT - while the point spacing at that magnification is 21 px. The radius is capped, and a cap cannot fill a cloud five times coarser than itself.
- The cap is right in the regime it was written for (unbounded splats swallow thin features, which is the 2.1x / 5.0x widening in the footer) and wrong in the other - the same shape as the rim, correct in one regime and wrong in the other.
- STATED BOUND: the current path cannot render a subject whose point spacing exceeds about eight splat radii. That is a bound on what ANY render in this tree can show, not just the tower's opening.
- THE ACCEPTANCE TEST after the switch: a detail render at high zoom on a sparse cloud (21 px spacing, 4 px cap). A synthetic quad at 120 px/m cannot distinguish the two paths, because there the splat already matches the spacing. If the coverage path fills that frame it is working; if it does not, the cap is still binding somewhere in the assignment.

## Saved point sets (core/scenecache.py, scripts/cache_scene.py): measurement is no longer gated on the build
- Why: the tree's scene build alone exceeds a single shell call, so every measurement on it pays the build twice over. The point set is the expensive artefact and it is pure data.
- WHAT IT DOES: build once, save the parts (verts, normals, colours, faces, spacing, radius, opacity, and any other array on a part) plus names/info/camera/module to .scenecache/, then reload in about a quarter of a second. Cache key is the scene module's own BYTES plus the camera position, clay, and every STUDIO_* variable, so a changed scene rebuilds instead of reloading a stale cloud - the failure mode this must not have is measuring an artefact that no longer matches its scene.
- TWO SHAPES SUPPORTED: a module with assemble(cam_pos, clay) that builds on demand, and a module that builds at IMPORT time into a module-level PARTS (shade1_building is the second). The import-time one is exactly the case the cache exists for.
- THE KEY IS COMPUTED WITHOUT IMPORTING THE MODULE (importlib.util.find_spec reads the path without executing it). That is the whole trick: for an import-time build, importing IS the build, so a cache that imported first would save nothing. find_cached(module) finds the newest entry by name, so a measurement can reload a build it never runs.
- Measured on shade1_building: build 48 s (import-time), 12 parts, 1,323,347 points; reload through find_cached + load 0.24 s with no import. That is the ratio the tree work needs.
- The cache directory is gitignored: derived data, reproducible from the scene plus the key.
- NEXT: build the tree's point set (the build exceeds one call, so it needs a background run), then profile current / density floor / coverage+density on the saved artefact at real point counts.

## The tree profile: UNMEASURED, and that is the report
- The tree's build does not fit a call (a 112 s attempt was killed mid-build; no artefact, no cache entry), and a detached job cannot outlive a call in this sandbox (the runtime terminates the children when bash returns), so the saved point set cannot be produced here.
- The cost knob does not exist either: scenes/shade1_tree.py pays its build in VOXEL EXTRACTION HEIGHT (mesh_extract, h=rg['h'] per region) over trunk and twigs, not in a point budget. Reducing it reduces RESOLUTION, so a cost ratio measured at "40 and 60 per cent" would be a ratio across two geometries, not a ratio at two counts. A KNOB THAT CHANGES THE ARTEFACT IS NOT A COST KNOB, and a cost measured across two artefacts is the cost of neither.
- So the tree is stated as unmeasured. What IS measured at production point count is the BUILDING (scripts/subpixel_profile.py): current 2.9 s / 384,298 points, density floor 5 mm 2.9 s / 84,469 points, coverage+density 2.8 s / 84,469 points. That is the building at production count, and the tree is explicitly absent from it.
- THE ANSWER FOR THE TREE is a per-region checkpoint inside tree5's extraction, so the meshes can be built and saved across several calls; core/scenecache.py already saves and reloads a set of named parts, so the work is small on the scene owner's side. Owner: the file's own docstring names "the tree agent" as the owner of scenes/tree5.py; git history does not separate agents (the commits are under the shared studio-agent identity), so the owner cannot be named from the repository alone.

## The bit-identical guard, per region (the unit the checkpoint already keys on)
- The whole-tree uncached build is what does not fit a call; each REGION's mesh_extract does. So the proof is per region: build a region uncached, hash its vv/ff/nn bytes, then build that same region with STUDIO_REGION_CACHE=1 and hash again, one region per call. If every region matches, the assembled result matches BY CONSTRUCTION, because the concatenation order is the list order and the enumerate does not change it. This is stronger than hashing the whole tree: it says WHICH region broke, not only that something did.
- Region list (tree5.EXTRACT): trunk = three regions at h 0.011 (base), 0.045 (mid), 0.050 (crown); leafcard = one at h 0.022; twigs comes prebuilt; leaves are instanced. WATCH THE h 0.011 BASE FIRST: it is the finest and the likeliest to be the expensive one. If it does not fit a call either, the region granularity is still too coarse and the split has to go one level deeper - which is a fact worth having on its own.
- The checkpoint itself is in scenes/shade1_tree.py (loop over enumerate(regions), keyed (name, region index)) and core/scenecache.py (region_cached, off unless STUDIO_REGION_CACHE=1; with it off it is exactly the original call). tree5 is untouched: it is the scored scene and touching it would move its numbers.
- NOTHING MAY USE THE CACHE FOR A MEASUREMENT UNTIL THE REGION HASHES MATCH.

## Density cannot produce a bright patch (a property of the opaque 1 px splat path)
- In an opaque 1 px splat path, coverage is capped at 1 and a pixel's colour is the WINNING POINT's shaded colour. Adding points can only fill gaps; missing points can only darken. So point density is incapable of producing a BRIGHTER patch - as a property of the path, not as an observation about one image. A bright patch is a normal, a facet or a light; density shows as dark specks.
- Measured on the buildings builder's p64 reveal view (229 px/m, 3.4 m frame, 3.14 M points, splat 1.0 px, 22 deg off the wall normal; 640x640; local deviation = |pixel - 3x3 median|): bright patch left mean 197.5, local-dev 0.29, 1.85 per cent of pixels over 4; right 168.6 / 0.41 / 2.45 per cent; sill away from the corner 174.1 / 0.78 / 3.82 per cent; jamb face 171.0 / 0.18 / 0.68 per cent; recess back face 144.6 / 0.01 / 0.00 per cent; wall above 145.8 / 0.00 / 0.00 per cent. The patches are BRIGHTER and SMOOTHER than the sill beside them; speckle would be darker and rougher on both counts.
- ANSWERED (buildings builder, geometry): NO FACET at either corner - true 90 degree joins, zero chamfer-like faces, by a test that could have failed. What is there is a TRIANGULATION DEFECT on the mesh side: faces spanning the sill/jamb edge whose three vertex normals spread 87 to 90 degrees, so the interpolated normal sweeps past dot(n,L) = 0.707 partway across a face and part of it is brighter than a horizontal sill can be. Brightness from shading, as the coverage argument said it had to be - and the bright patches were never the renderer's.
- CORRECTION TO MY OWN FRAMING: the brightness is ONE BAND along the sill's LOWER EDGE with two maxima (image x about 140, and x about 300-440), not two corner patches. The two boxes I measured were the maxima of a single band.
- SO THE RIM CARRIES BOTH DEFECTS AT ONCE, SAME PIXELS, DIFFERENT CAUSES, DIFFERENT FILES: the dots are the renderer's (a 1 px splat on a non-axis-aligned rim, mine) and the brightness is the mesh's (normals spread across a spanning face, theirs). Fix either one and the edge still looks wrong. Any future report on this view must say which of the two it is reporting.

## ACCEPTANCE BASELINE for the reveal view, to be beaten after the flip
- Dotted rim, counted as dark specks (deviation < -6 from a 5-wide median along the line): sill front edge row 462 = 32 specks at a MEDIAN PITCH OF 3.0 px; rows 461/463 = 23 and 31 specks at 3.5 and 3.0 px. Left jamb vertical edge (cols 87-88) = 6-8 specks at 3-9 px pitch; right jamb vertical edge (col 511) = 9 specks at 3.5 px. Recess back face and wall: ZERO specks.
- BOTH A HORIZONTAL AND A VERTICAL EDGE DOT AT ABOUT THE SAME PITCH, which is what a 1 px splat does and is a stronger statement about the radius than either edge alone: anything that dotted one and not the other would not be the splat.
- Number to beat after the flip: zero specks on row 462 and on both jamb edges, with the back face and wall staying at zero throughout.
- WHY THE PITCH IS IN THE BASELINE: THE PITCH IS THE SAMPLER'S, THE WIDTH IS THE SPLAT'S. At 229 px/m a 3 px pitch is 13 mm between adjacent points at the rim. A larger splat leaves the pitch at 3 px and merges the dots into a line; more points shrink the pitch and merge them the other way. Both take the speck count to zero, and only the pitch says which was done.

## Standing reporting rule (main, 6:31 PM): every report that says a gate is green NAMES WHICH GATE
- scripts/gate.py --check (mine) covers the npz exports and the render-path invariant - the ten-framing coverage probe. scripts/pins.py (the toolbox builder's) covers a 19-file pin set of python tests. The two green lines are about different sets of files and neither covers the other's, so a green line that does not name its gate gets quoted later as if it covered work it never touched.
- Same for verification: a report that says a body is verified names the check that verified it.
- My record on 5b03a19, with the gate named: scripts/gate.py --check - 1 export opened, 1596 committed blobs checked and none broken, render path invariant green (10 framings, totals within 2 per cent, tilted interiors at 1).

## Shading pre-flight: the numbers are printed BEFORE anything is allocated, and a refusal names the requirement
- Fault reported from another agent's run: deck4/deck5 at 5.18 M resampled points against a 6 M budget died with EXIT 2 and only a UserWarning on stderr, while runs at 1.57 M against 3 M and 2.03 M against a 1 M part budget COMPLETED. So the kill correlates with the TOTAL resampled count, not with any single part's budget - and the per-part warning fires on runs that SUCCEED (the pitch was relaxed and the render finished), so reading stderr alone gives the reverse of what happened.
- Two things were true and both are now fixed in core/shade1.py:
  (a) NO PRE-FLIGHT. render_parts now prints, before any allocation:
      shade1 pre-flight: DEMAND <n> points across <k> parts against a <budget> budget (<pct> of the budget); ALLOCATED <m>; largest <part> allocated <x>; frame <W>x<H> ss=<ss>
  The DEMAND comes from _demand_and_cover (stashed per call), so a run that dies leaves the number it wanted, not only the number it was given.
  (b) A REFUSAL WAS ONLY A TRACEBACK. The per-part budget refusal and the memory refusal now PRINT their numbers to stderr before raising ("shade1 REFUSED: ..."), so the requirement is on the record even when the exception is caught or the process is killed afterwards.
- PROVED on a scene in this checkout (exports/twr1_mesh_cut.npz, 420x640 ss=1), same code path, two budgets:
  budget 10,000   -> pre-flight "DEMAND 152284 ... (1523% of the budget); ALLOCATED 10001", then "REFUSED: part 0: demand 152284 points at 0.90 px exceeds its budget 10001; pitch relaxed to 3.69 px (x4.10, limit x1.50). A part needs budget >= 152284 to hold 0.90 px."
  budget 1,500,000 -> pre-flight "DEMAND 152284 ... (10% of the budget); ALLOCATED 152285", then COMPLETED.
- NOT REPRODUCED HERE: deck4 and deck5 are not in this checkout (no scene of either name, and there is no exit(2) anywhere in the repository), so the two settings that died cannot be re-run from my tree - the refusal proof above uses a scene I have. Whoever owns deck4/deck5 should re-run those two exact settings; with the pre-flight in place the log will carry the demand number even if the process still dies.
- A refusal names the requirement; an exit 2 names nothing. And exit 2 with nothing but a UserWarning was never an error path - it is a crash wearing one.

## The scene cache now has TWO keys: a CUT key that decides the build and a DRAW key that is only reported
- Fault, stated as a law by the parent: A CACHE KEYED MORE BROADLY THAN ITS SUBJECT IS A CACHE THAT NEVER HITS, AND ITS COST IS PAID BY WHOEVER EDITS LAST. core/scenecache.py held one key over the module bytes, the core stamp, the camera position, clay and every STUDIO_* variable, and it keyed the POINT SET with it. The point set is what the CUT computes; the camera is how it is drawn. So a camera move, or a look knob, threw away an unchanged mesh and paid for a full rebuild: measured on shade1_building, build 48 s / 1,323,347 points against reload 0.24 s.
- Now: CUT KEY = module bytes + the core stamp (commit, core hash, repair flag) + the STUDIO_* env, plus a camera axis and a clay axis ONLY WHERE THE BUILD CAN READ THEM. DRAW KEY = camera + clay + the STUDIO_* env, recorded beside every entry and printed on every reload. A draw-only change reloads; a cut change rebuilds.
- WHICH AXES BELONG IN THE CUT KEY IS READ FROM THE SOURCE, NOT GUESSED, with ast, without importing (for a module that builds at import, importing it IS the build):
    no assemble()          -> builds at import, before any camera exists, so the mesh cannot depend on one: no camera axis
    assemble() names cam_pos -> the mesh can depend on the camera: axis kept (scenes/calla.py culls back-facing faces against cam_pos, so this is not hypothetical)
    unreadable source      -> both axes stay in the cut key, conservatively
  MESH_USES_CAM = True in a module forces the camera axis back in for a build that reaches the camera some way ast cannot see. The declaration can only ADD caution, never remove it, so a stale declaration cannot serve a mesh cut for a camera that is no longer in use.
- A MISS NAMES WHICH KEY MOVED. On a cut miss: "scenecache: CUT KEY MOVED: code ef2bec1/ef240dbf -> ef2bec1/ffffffff, module bytes 3f2a -> 9c11, cam (0.4, 0.55, 1.85) -> (1.3, 1.45, 2.75)". On a reload whose camera has moved: "draw key 05a8c6cb (DRAW KEY MOVED since the build: cam (0.4, 0.55, 1.85) -> (1.3, 1.45, 2.75))". The header now carries both keys on both paths, so a render whose point set predates its camera says so out loud.
- PROVED (core/test_scenecache_key.py, 8 new assertions, 0.16 s, in the pin set): an import-time module has no camera axis in its cut key; a module whose assemble() names cam_pos keeps it; two cameras give ONE cut key and TWO draw keys; a draw-only camera change RELOADS with the build counter still at 1 and the header naming the moved axis with both values; a cut change rebuilds with the camera held still (two cache entries) and the miss names the code axis. Also demonstrated end to end on scenes/shade1_test_tube: cam A BUILT, cam B RELOADED 0.00 s with DRAW KEY MOVED, cam B again unchanged.
- STILL OVER-KEYED, NAMED: every STUDIO_* variable is in the cut key, so a render knob still rebuilds the point set. A knob cannot be attributed to the build or the draw without instrumenting the build's own reads of os.environ, and guessing which ones reach it would be the same fault in the other direction (a key narrower than its subject serves a stale mesh). That is the next axis, not a claim that this one is closed.
- COST: entries written before this carry the old key, so each scene rebuilds once under the new one. On scenes/shade1_building that rebuild currently fails inside core/bool1.union_many (21 boundary edges at level 7, first bad edge near [-3.71, -18.22, 63.49]) - a defect in code that changed tonight and not in this cache, so the building's old point set is unreachable and its next measurement needs that defect cleared first. Reported, not touched.

## A cache that outlives the code that made it hides the build breaking, and the cut key now carries only the knobs the build reads
- The law, stated by the parent and earned by the split above on its first day: A CACHE THAT OUTLIVES THE CODE THAT MADE IT HIDES THE BUILD BREAKING. scenes/shade1_building has been unable to rebuild since before the key change (core/bool1.union_many, 21 boundary edges at level 7), and the old key was hiding it: the point set cached at 17:18 was served to every caller under a key broad enough that nobody ever asked whether the code underneath still produced one. The failure surfaces on the first cache MISS, which is why it looks like the key change caused it. It did not; it is the key change working. A narrower key is not only faster, it is the only thing in this system that ever asks whether the old result is still true.
- WHICH STUDIO_* VARIABLES BELONG IN THE CUT KEY IS NOW MEASURED, NOT GUESSED FROM THEIR NAMES. During a build, core/scenecache.py patches os._Environ and os.getenv and records every variable the build reads, with the file that read it. A knob the build never reads cannot change the mesh, so it stays out of the cut key; a knob it does read stays in, whatever it is called. Attributing a knob by name would be the same fault in the other direction: a key narrower than its subject, serving a stale mesh.
  - The reading file decides whether a read is a build input. numpy and the import machinery read their own variables (SCIPY_DEVICE, PYTHONDOCS, SOURCE_DATE_EPOCH, _PYTHON_SYSCONFIGDATA_NAME ...); those are the interpreter's environment, not anyone's geometry, so reads made from inside the Python installation are ignored. The test is where the read happened, not what it is called.
  - THE PREFIX IS NOT THE BOUNDARY, and this tree proved it: scenes/shade1_test_tube.py reads TEST_VARIANT and its mesh changes with it (16 points raw, 6505 blue). A key that globs only STUDIO_* was already narrower than its subject before tonight. Non-STUDIO_ names read by this tree are now carried in the cut key and named in the log line.
  - Evidence about another build is not evidence about this one: only entries whose commit and core hash match the running code contribute reads, so a variable recorded by code that has since been replaced does not stay in the cut key for ever.
  - No evidence keeps every variable in. A build the cache could not watch (the module was imported before build_or_load ran, which is the scripts/cache_scene.py shape) records nothing, so the cut key carries every STUDIO_* variable. No evidence is not evidence of absence.
- PROVED, core/test_scenecache_key.py (32 assertions, 17 of them new tonight, 0.37 s, in the pin set): a variable the build reads is recorded on the entry and changing it rebuilds; a render knob the build never reads does NOT rebuild but moves the draw key; an unwatched build keeps every variable in the cut key; a non-STUDIO_ build input is carried and said out loud, and changing it rebuilds. Also on a real scene, three separate processes (an import-time module cannot be re-imported inside one):
    TEST_VARIANT=raw STUDIO_COV_KERNEL=3  -> BUILT 6337097c9757ce34, 16 points, "the build read 0 of 1 STUDIO_* variables; the build also read TEST_VARIANT"
    TEST_VARIANT=raw STUDIO_COV_KERNEL=5  -> RELOADED 6337097c9757ce34 in 0.00 s, "DRAW KEY MOVED since the build: env STUDIO_COV_KERNEL=3 -> STUDIO_COV_KERNEL=5"
    TEST_VARIANT=blue STUDIO_COV_KERNEL=5 -> BUILT c1dff31151dd5046, 6505 points (a build input, so a rebuild)
- STILL NOT COVERED, NAMED: a variable read only on a code path no recorded build has taken yet is not in the cut key, because the read set comes from builds that have actually run. A change of code drops all evidence (the code stamp no longer matches), which rebuilds and re-records. And every narrowing invites what the last one found: when a scene cannot rebuild after a key change, the first question is whether the old cache was covering for it, not whether the key is wrong.
- ALSO WORTH KEEPING, from the pre-flight above: stderr ending on a warning means an exception left no message of its own, so the last line written was whatever happened to be last. An exit 2 with nothing but a UserWarning is a crash wearing a warning, and the fix is to print the numbers before the thing that raises.

## The read set is a UNION across builds of one code state, and a rebuild that cannot be watched keeps the evidence it inherited
- Two laws from this round, both earned here: A KEY NARROWER THAN ITS SUBJECT IS WORSE THAN A KEY THAT IS TOO BROAD (too broad costs time and is felt immediately; too narrow costs correctness and is felt months later by whoever trusts the picture), and A RECORDER THAT REPORTS WHAT IT SAW, NOT WHAT IT EXPECTED TO SEE, IS THE ONLY THING THAT FINDS THE CASES YOUR MODEL MISSED. The TEST_VARIANT case was found by instrumenting os._Environ and os.getenv and writing down every read; every hand-written list of "the variables that matter" would have had STUDIO_ in it and TEST_VARIANT out of it, for exactly the reason the list existed.
- THE UNION, AND WHY IT IS A UNION. A build can take one path through its code under one knob and another path under another. If the second build's read set replaced the first's, the key would forget the first path, and switching back would serve the second path's mesh: not one bad render, a permanent stale serve. So an entry keeps every variable any watched build of the SAME code state has been seen to read (same commit and core hash; another code state's reads are not evidence here). Proved in the pin: a module whose assemble() reads PIN_PATH_B with a flag absent and PIN_PATH_A with it present, both builds under the same key, unions to {PIN_FLAG, PIN_PATH_A, PIN_PATH_B}, and switching back to the first path still moves the cut key.
- AND THE HOLE THE UNION EXPOSED, which is worth more than the union itself: a build the cache cannot watch was ERASING the evidence. A forced rebuild, or any rebuild in a process where the module was already imported, saved env_reads=None and marked the entry unwatched - so one re-run of a scene silently widened the key back to every variable and undid the narrowing. Now an unwatched rebuild carries the watched build's read set forward for the same code state. Found by a pin that failed, not by reading the code.
- THE INSTRUMENT HAS A LIMIT AND IT IS STATED, NOT DISCOVERED LATER: an import-time module runs its body once per process, so a second path through it cannot be observed in-process at all. Reads are recorded for import-time builds only on the run that imports them; every later rebuild in that process inherits the earlier set. A path taken only on a process's first build of a new code state is recorded then.
- The build line now prints the cut key's env contents, not only a count: "scenecache: the build read 0 of 1 STUDIO_* variables (none); the build also read TEST_VARIANT" followed by "scenecache: cut key env: TEST_VARIANT=raw", so what the key contains is visible rather than inferred.
- Pin: 34 assertions, 0.57 s, green. Gate scripts/gate.py --check green on 5df5f1b and on the commit after it (1 npz export, 1640 blobs, render-path invariant 10 framings).

## Two laws about evidence and about tests, both from the cache work above
- EVIDENCE THAT CAN BE ERASED BY NOT OBSERVING IS NOT EVIDENCE. The read set was a fact about the code state, but it was stored by whichever process happened to watch the build, so a later unwatched run reset it to empty and silently widened the key back to every STUDIO_* variable. Any recorded fact that a later silent run can reset to empty must be CARRIED FORWARD by default and only ever WIDENED by a new observation, never narrowed by a missing one. The failure this prevents is invisible by construction: the scene builds, the render looks right, and the key is broad again with nothing printed to say so.
- A TEST WRITTEN TO PROVE A FEATURE OFTEN FINDS A SECOND FAULT BESIDE IT, AND IT FINDS IT BECAUSE THE TEST HAS TO SET UP THE FEATURE'S WORLD RATHER THAN ITS LOGIC. The pin above was written to prove the union; it failed on the ERASURE instead - the union code was correct and the save path was wrong, which no amount of reading the union would have shown. Write the pin even when the feature is obviously right, and set it up through the paths a real caller takes.
- Tonight's pattern, worth stating as a method rather than a coincidence: three faults were caught by a test or a control and none by reasoning about the code - the fan-grid parity, the moving control endpoints, and this one. The distinguishing test is what settles a cause; a reading of the code only proposes one.

## The variant prefix is explicit: one resolver, a STUDIO_-prefixed key is not a variant, and the test can fail
- The fault this closes, found by the cache recorder and not by reasoning: a variant is a MESH input (scenes/shade1_test_tube.py builds 16 points at TEST_VARIANT=raw and 6505 at blue), while STUDIO_* is the RENDERER's namespace, read by the render path and globbed by every cache key. A variant expressed as a STUDIO_* variable is a mesh input the variant path never reads, so the scene renders its default while the key moves: a picture nobody can explain, produced by a key that should not have been able to read it.
- core/variant1.py is now the one place a variant is read, and the boundary is explicit in three rules, each with a test that FAILS when the rule is broken:
    1. ONE NAME. resolve() reads the name it is given and nothing else. A STUDIO_-prefixed twin (STUDIO_VARIANT, STUDIO_TEST_VARIANT) is not read; if one is set it is named on stderr as IGNORED with both values. Reading the twin to report it deliberately puts that name in the cache's cut key: a build under a mistaken twin moves once and says why, instead of serving a mesh nobody can explain.
    2. A STUDIO_ NAME IS REFUSED. resolve('STUDIO_TEST_VARIANT') raises, naming the prefix as a renderer knob. A resolver that quietly accepted it would put the variant where the mesh path never looks.
    3. A VALUE OUTSIDE THE DECLARED SET IS REFUSED, naming the value and the set, so a typo ('blu') cannot render as a silent third thing.
- THE TEST CAN FAIL, and it was made to prove it: with the resolver deliberately broken to read the STUDIO_ twin, core/test_variant1.py goes RED on three assertions; restored, it is green. A test that stays green against a broken resolver is worse than no test.
- AND IT IS ENFORCED, NOT JUST OFFERED: the pin scans core/ and scenes/ and fails if any module outside core/variant1.py reads a variant inline. Proved by putting one inline read back into scenes/shade1_test_wall.py: the pin named the file and went red.
- Demonstrated three ways on scenes/shade1_test_tube.py (separate processes, own cache dir):
    TEST_VARIANT=blue                  -> BUILT 6505 points
    STUDIO_TEST_VARIANT=blue (alone)   -> "variant1: IGNORED STUDIO_TEST_VARIANT='blue' ... TEST_VARIANT='raw' is what this build uses", BUILT 16 points
    TEST_VARIANT=blu                   -> REFUSED: "TEST_VARIANT='blu' is not one of ('raw', 'blue')"
- WHAT IT DOES NOT COVER: enforcement is a scan for direct environ reads of the variant names it knows (TEST_VARIANT); a variant passed in as a function argument, or read under a name not in that list, is outside it. Two scenes used to read it inline (shade1_test_tube, shade1_test_wall); both now resolve through core/variant1.py. The resolver does not make a wrong variant impossible, it makes a wrongly NAMED one loud.

## The environment namespace, audited: three names carry two meanings, and every mesh input is in the cut key
- THE HAZARD IS NOT AN ENV READ OUTSIDE SOME BOUNDARY, IT IS ONE NAME READ IN TWO PLACES WITH TWO MEANINGS. A render knob and a mesh input sharing a name is a declared parameter silently overridden by whoever writes it, and whichever side wins, the other one lies about what it is.
- AUDITED BY READING CALL SITES (scripts/env_audit.py, ast over core/ and scenes/): 519 env read sites, 402 distinct names, 51 names read in more than one file. The render path is CLEAN: core/shade1.py reads no non-STUDIO_ variable at all, so no mesh input is read by the renderer and no renderer knob is read by a scene.
- THREE MEANING COLLISIONS, each one name read as a FLAG in one file and as a NUMBER in another, both readings live:
    FOV      flag  scenes/branch1_tree.py:44   (attractors behind the tip do not vote; '0'/'1')
             number scenes/mountain_render.py:79, scenes/spiral_solid.py:114   (camera field of view, degrees: 36, 17)
             today: FOV=1 sets the mesh flag True AND gives the camera a 1-degree field; FOV=36 leaves the mesh flag False. Whichever module runs wins its own reading and neither knows about the other.
    SIDE     flag  scenes/clear1.py:7   (which side a clearance sweep pushes, int, '-1')
             number scenes/eagle_nest.py:201 (which blade is above), scenes/mountain_build2.py:13 (a scale, 0.80)
             today: a value set for the numeric side CRASHES the flag side - clear1 does int('0.8'), which raises.
    SPACING  flag  scenes/flower_legend.py:172 ('grid' = a spacing MODE)
             number scenes/relief_trunk.py:7 (0.018 m), scenes/spiral_solid.py:109 (None)
             today: SPACING=grid makes relief_trunk float('grid') raise; SPACING=0.018 silently changes flower_legend's mode test to False.
  None of the three is on the render path, so none is the render-knob-vs-mesh-input collision. They are the same fault one level down: one name, two meanings, in two scenes that share a process.
- EVERY MESH INPUT IS IN THE CUT KEY, PROVED PER NAME, NOT ARGUED. core/test_env_audit.py builds a module that reads exactly the 378 non-STUDIO_ names the scenes read (a watched build, so all 378 are recorded), then changes each name's value in turn and requires the cut key to move: 378 of 378 proved, none missing, none skipped. Demonstrated able to fail by dropping MASSING from the key on purpose: the pin named MASSING and went red.
- The pin also refuses a NEW meaning collision: the triaged set is asserted exactly ({FOV, SIDE, SPACING}), so a fourth one stops the push and gets read rather than joining a list nobody looks at.
- NOT DONE, and it needs a run of its own: the new pin has no baseline entry in scripts/pin_state.json. `pins.py --record` runs the whole gate set (~118 s) and the call window cuts it before it writes, twice tonight. The pin is green and in scripts/pins.txt, so the gate is not blocked; the baseline needs one `pins.py --record` in a window that can hold it.

## The gate's unit planner refuses this tree, and the refusal is about ESTIMATES, not one unsplittable test
- Measured tonight, from scripts/pin_state.json and two timed runs: the whole pin set is 90.8 s over 21 pins, and the largest single pin is core/test_slab1_seam.py at 79.0 s - and that one is ALREADY phase-split (::a 21.8 s, ::b 13.8 s, ::c 13.5 s, with the union line proving the sites executed across phases are neither added nor dropped). Every other pin is under 6 s. NO PIN COSTS 122 s ALONE, so the unit planner's floor here is not a single test that cannot fit the window.
- What the planner reported on this tree: "pin1~151s pin2~122s pin3~156s pin4~154s pin5~154s pin6~152s (budget 85s, window 118s)" - about 890 s of estimated work against ~91 s measured. The set in scope is 27 pins; the recorded baseline holds 21. Six pins, the new ones among them, have no measurement, and the planner estimates those conservatively. A WORK UNIT MUST FIT THE WINDOW THAT RUNS IT IN THE WORST CASE, and an unknown pin's worst case has to be measured rather than assumed, or every push waits behind a number nobody took.
- The fix is therefore a baseline (pins.py --record), not a bound and not a forced run: the full set measures ~100-116 s, which is right at the edge of one call window - two attempts tonight were cut at 110 s and 118 s before the state was written, with the run reaching the last files. Until that record lands, the new pins are green and in scripts/pins.txt, and the gate refuses to stamp the tree.
- The bound was NOT raised and STUDIO_ALLOW_OVERSIZE was NOT used: a unit killed by its window reports UNOBSERVED, not green, and a gate reported green without a verdict is the failure this whole evening has been about.


---

# LOG_render: the splat radius follows the measured pitch, not the declared spacing

Branch `render-instrument`. Only `core/shade1.py` changed. `scenes/skin_face.py` and `scenes/head_masses.py` untouched.

## What was wrong

`render_parts` sized a point-cloud splat from the scene's declared `spacing` and then clamped it to `max_splat_px = 4.0`.
On the face scene the declaration is 1.0 mm while `sample_points` is called at 0.0005 m, so the declaration is twice the
sampling the scene actually asks for, and the radius came out at 6.4 ss px and clamped to 4.

The diagnostic beside it printed `100.0% of a point-cloud part has spacing wider than 4.0 px at its depth` - a comparison
of the DECLARATION against a cap derived from the same declaration. It never looked at a point, and its advice
("resample those points") would have added points to a cloud that already had more than the disc needed.

## What it does now

`STUDIO_SPLAT_PITCH=measured` (default): radius = min(declared, measured local pitch x 0.9), floor 3 ss px, ceiling 4.
`STUDIO_SPLAT_PITCH=declared` reproduces the old behaviour exactly, so the two frames are one build with one switch.

`pitch_map_px` measures density per 16 px tile from the FRONT points only (back points project inside the front and
would read the surface twice as dense), calibrated by 0.85 against the exact nearest-neighbour distance measured on this
cloud. `pitch_px` gives the exact figure on a 250k subsample with the 1/sqrt(density) correction; it is printed beside
the map so the two can be compared on any scene.

The floor is 3 because it was measured, not reasoned: radius 2 leaves hundreds of dark specks (pixels whose only
coverage is a back-surface point, so they read as unlit skin), radius 3 leaves a handful at the lid margin, radius 4 is
clean and 1.33x coarser. Radius 1 cannot tile at all - the kernel keeps dx^2+dy^2 <= rr^2+0.5, which at rr=1 is a plus
of five pixels with the diagonals dropped.

## Numbers, face scene, 800x800 ss=2, 0.308 mm per display px, 1,377,094 points

| | radius | disc | wall-clock |
| declared (old) | 4.0 ss px | 4.00 display px = 1.23 mm | 12.9 s |
| measured (new) | 3.0 ss px | 3.00 display px = 0.92 mm | 13.9 s |

## Correction to an earlier report

An earlier note said the renderer threw away 5.4x of the geometry because the cloud is "sampled at 0.37 display px".
That number came from nearest-neighbour distance on the PROJECTED cloud, which is quantised to integer splat pixels and
mixes front points with back points and the two eyeballs, so it reads far finer than the visible surface. The honest
comparison is declaration (1.0 mm) against sampling (0.5 mm), a factor of two, and the disc ends up about twice the
point pitch, not five times. The gain available from this fault is 1.33x, not 5.4x.

## Shadow acne caps the radius at 4 (measured, 800x800 ss2, radius 3, face-pixel census)

| build | dark px | blobs |
| radius 3 as is | 322 | 163 |
| radius 3, every back-facing point removed | 265 | 155 |
| radius 3, shadows off | 130 | 90 |
| radius 3, shadow bias x2 | 361 | 162 |
| radius 3, shadow bias x3 | 379 | 167 |
| radius 3, shadow bias x2, shadow_res 2048 | 366 | 164 |
| radius 4 (old) | 139 | 110 |

The extra dark pixels at radius 3 are the shadow term, not coverage: shadows off removes 57% of them and culling the
back surface removes 13%. Neither the bias nor the map resolution moves them the right way - all three settings are
worse than bias x1 - so the radius floor stays at 4 and the lever is density and the shadow map's architecture, not
the disc. `STUDIO_SHADOW_BIAS` and `STUDIO_SPLAT_FLOOR` exist for the next experiment.

## The pin that was red on main was a bug in the pin

`scripts/check_face_csr.py` line 103 named two triangles as constants, 5917 and 308299, and the mesh carries 303,680
faces, so the pin raised IndexError on a valid mesh and never reached its verdict. Red on main since 3c671201 and it
blocked the gate; the mesh was fine the whole time.

The pair is found from the FACE ARRAY now: the busiest vertex (620, ten faces) and its first and last face. Same
subject - two triangles that share a vertex must both be listed for it - with no constant tied to the mesh size, and
the busiest vertex is the harder case than any particular pair.

The pin still fails when the CSR is broken. Loaded the checker, swapped its `csr()` for a broken one, ran it:
- the original fault, np.tile where np.repeat was needed: FAIL on the spot checks (8 of 8), FAIL on the pair-by-pair
  membership comparison (first disagreement at pair 1), FAIL on the busiest vertex (10 faces, one wrong), exit 1.
- a membership hole, the busiest vertex keeping its count with one face replaced: FAIL on the pair-by-pair
  comparison (CSR lists face 455 where the faces say 452), FAIL on the busiest vertex (9 faces in the CSR, 10 in the
  face array), exit 1.
On the valid mesh: four PASS, ALL OK, exit 0, 16.0 s.

## Nose proportions applied from the other lane's patch

Applied /downloads/nose-proportions-13603cab.patch (283 lines, three files) from the repo root. Two files applied
clean; scenes/skin_face.py conflicted on the one cache-key line because this branch carries MSC_DETAIL there. Resolved
by keeping both: str(AGE) + str(DETAIL) + HM.CRANIUM + ASYM + EARF + sorted(HM.NOSE_OFF) + sorted(HM.HEAD_OFF).

head_norms on the patched tree: nose_breadth 36.77 mm (band 34-38), nose_over_ipd 0.59 (0.54-0.62), all eight rows
PASS, FAILED: none, exit 0. Before the patch: 49.29 mm and 0.80, two FAILs.

Frames front and three-quarter at 800x800 ss2, radius 4, exposure 1.0. The width is right and the two-balls look is
gone. The patch leaves a defect: a dark notch/crack at the left nostril and a slit under the nose, visible in both
views, and the alar wing reads pinched rather than rolled. Not fixed here.

## Lips patch (cumulative from main) applied on top of the nose patch

/nose-proportions-8265d6e5.patch is cut from cb4ac751 against main and is CUMULATIVE: it carries the earlier nose
change again plus the lips volumes, the mouth_width redefinition and scripts/philtrum_profile.py. Applying it straight
onto the branch failed in scenes/head_masses.py (the nose hunks were already applied) and in core/junction1.py
(already present). Resolved by reverting scenes/head_masses.py to b2965a0b first and applying the patch on top; the
patch's core/junction1.py is byte-identical to the one already on the branch, so nothing was lost. scenes/skin_face.py
needed no change: this branch's cache key already carries everything the patch's key adds, plus DETAIL.

head_norms on the patched tree: nine rows PASS, FAILED none, exit 0. nose_breadth 36.77, nose_over_ipd 0.59,
mouth_over_nose 1.41 against a 1.4-1.6 band - inside by 0.01, so at the edge.

The lips now read as volumes but they read as two proud horizontal bars that do not wrap the muzzle: the corners end
hard, the upper lip sits forward of the philtrum, and in the three-quarter the mouth projects like a beak. Present,
not right. The nose notch at the left nostril is unchanged.

## Eye/lid patch (3a070a6e) and the two ways of applying it

/nose-proportions-3a070a6e.patch is cut from 74e257a6 against main and carries the widened fissure with canthal
tissue, the lid margin swept at a constant distance from the globe, the sliver fix and the upper lid crease moved off
the cheek.

APPLYING IT WRONG, ONCE, AND WHY. First attempt used `git apply --3way` straight onto c4d728fb and hand-resolved the
conflicts in favour of "ours" (commit 08871820). Three hunks conflicted: the two lip-tube curvature constants (the
patch's base has 0.0080 and 0.0075 where c4d728fb had 0.0030 and 0.0026) and the skin_face mesh cache key (the patch's
base has no DETAIL). Keeping "ours" produced a mixed tree - the lane's new eyes on an older mouth - and the beak fix
that lane had landed was not in it. Frames from 08871820 are not comparable to anything after it.

THE PROCEDURE THAT WORKS, for every cumulative patch from the geometry lane: revert scenes/head_masses.py to b2965a0b,
then apply the patch on top (commit 70b1e174). That reproduces the tree the patch was cut from, so that lane's
head_masses.py lands whole. scenes/skin_face.py still conflicted on one token, DETAIL in the cache key; the key keeps
DETAIL and takes the rest of the patch. Do not hand-resolve geometry hunks in that file.

head_norms on 70b1e174: nine rows PASS, FAILED none, exit 0 - head_breadth 150.09, bizygomatic 142.91, bigonial
108.84, nose_breadth 36.77, nose_over_ipd 0.59, crown_chin 221.89, mouth_over_nose 1.41, temple 136.13. Identical to
the mixed tree: the lips changed and no landmark did.

Frames: the fissure is wider and the canthi are closed with tissue, so no socket wall shows between the lid edge and
the globe; the lid margin follows the ball. Both irises sit high and lateral, so he reads as looking up and away. That
is not eyes.py - scenes/eyes.py centres the iris on the eye's own -Y axis, dead ahead - it is the globe sitting low and
medial under an aperture that is high and lateral, which is head_masses. The upper lid still meets the brow in a shelf.

## The close-up speckle: a complete negative result on the producer side

SYMPTOM. At the 2x lid close-up (target 0.031,-0.073,0.0205, 800x800 ss2, floor 4) the skin carries scattered single
and few-pixel dark specks: 22,423 dark pixels, 3.66% of the drawn surface, against 388 with shadows off. The full face
at the same settings has 161, 0.05%. It only bites in close-up.

WHAT WAS TRIED, all measured the same way (dark = luminance below the 5x5 median by 0.06, inside the drawn surface):

  producer                                   dark px   notes
  splat map, 1024, constant bias x1           22,423   the original
  splat map, 1024, bias x4                    20,994
  splat map, 1024, bias x16                   19,524   24 mm of bias bought 13%
  splat map 2048 / 4096                       22,415 / 22,221
  splat map, frustum fitted to the camera     22,161   + receiver-plane gradient bias
  MESH-RASTERISED map, fitted frustum         22,496   502,408 faces, 14 s a frame

CONCLUSION. Four producers - splat at three resolutions, splat with the frustum fitted to the camera, and a true
triangle rasteriser over the whole caster mesh - all land within 1.5% of each other. The shadow map is not where the
error is. Bias is not either: 24 mm of it changed almost nothing, so this is not a depth-precision problem at all. The
error is on the RECEIVER side: the depth a shading point is compared against, or the term itself, is wrong for a
scattered set of points and right for the rest. Parked here by the parent's call; the receiver is a bigger job.

WHERE TO START IF SOMEONE PICKS IT UP. The specks are also plainly visible as grey dots over the whole cheek and
forehead, not only near the lid, so this is not a lid-specific occluder. Instrument the composited pixels, not the
shading points: find which of the failing pixels have a shadow-visibility below 1 and compare their point depth
against the map depth at the same texel. The machinery to build either map is in core/shade1.py: _shadow_map (splat,
takes `fit`), _shadow_map_mesh and _mesh_rast_max (rasteriser, takes `fit`), and render(shadow_mesh=[(V,F),...]) to
switch producers.

## Catchlight (commit 1c6dfaf3)

The key light's mirror direction on the cornea lands under the upper lid, so a 0.15-roughness eyeball rendered as a
flat painted disc with no highlight. core/shade1.py now adds two small sources at a fixed ANGULAR offset from the lens
- about 12 deg up and right for the main one, dimmer and lower left for the second - because a lamp at a fixed world
position cannot stay near the lens axis at every focal length. Weighted by (0.30 - rough)/0.30, so skin at 0.55 gets
none of it and the cornea at 0.15 gets it whole. It peaks at 0.89 over 61 shading points on the corneal bulge and lands
0.6 mm right and 0.9 mm up of the globe centre. At 800x800 full face the cornea is a handful of pixels, so it reads in
the close-up and not in the front frame; that is a resolution fact, not a shading fault. Judged at 2x.

## Eye material and two-lobe specular (commit on 70b1e174)

_eye_material in core/shade1.py. The globe is the only wet surface in a head, so roughness under 0.30 finds it. Each
globe is split by x, its centre is a least-squares sphere fit over its own points, and its gaze axis is the direction of
the points the scene already painted as iris (albedo luminance under 0.35). Everything is then an angle from that axis,
so nothing is hard-coded to a position and it follows the mesh:

  angle from axis     treatment
  < 0.18              pupil, untouched
  0.18 - 0.30         collarette, +45% luminance
  0.30 - 0.51         iris base with a nine-lobe azimuth striation, +-10%
  ~0.475              limbal ring, 62% darker
  > 0.51              sclera: warm off-white (x0.93, x0.93, x0.93 of the scene's 0.74/0.66/0.63), minus 42% toward
                      the corners and 22% under the upper lid, with a warm tint rising at the corners

Specular is two lobes now: a broad one at 16% of the tight lobe's power carrying 55% of the energy, plus the original
tight lobe. One lobe over the whole face is what read as clay.

NOT DONE, and it is the biggest item left: skin COLOUR ZONES. The face is still one beige. The plan, because the next
run should not rediscover it: the scene knows where the mouth is - scenes/skin_face.py already writes the lip region as
Region(S(0, -0.056), EX, (0.020, 0.02, 0.013), 'cos') and S(x, z) gives the front-most surface point at (x, z) - so
the zones want to be built there, from the same (x, z) frame, gated on a forward-facing normal, and handed to
core/shade1.py as a new `zones` kwarg of per-point masks with a tint and a strength. Cheeks and nose tip are a broad
falloff around the same anchors; sockets, nasolabial folds and the brow line can come from the ambient occlusion factor
that shade() already computes. Nothing there needs a texture map.

## 16:27 - adaptive splat density: the 2x speckle is a density problem and the renderer already had the fix

Camera-adaptive spacing was implemented and measured rather than designed: `render_parts` already resamples any part
that carries faces at the projected pixel footprint (0.9 ss px) and ignores that part's metre spacing. The face part
in `scenes/skin_face.py` is pre-sampled to a 1.27M point cloud at a fixed 0.5 mm and passes no faces, so the pixel rule
never applied to it. Feeding the same camera the same geometry as a mesh part isolates the whole effect.

800x800, ss=2, eye-disc census (`/tmp/base.py` mask), wall clock = `render_parts` only, commit b4e2a345:

| path | view | shadow | dark px | face px | wall |
|---|---|---|---|---|---|
| cloud (shipped) | 2x | ON | 24196 | 604663 | 13.1 s |
| cloud (shipped) | 2x | OFF | 1032 | 607627 | 12.1 s |
| pixel rule (mesh) | 2x | ON | 298 | 610200 | 13.2 s |
| pixel rule (mesh) | 2x | OFF | 141 | 609391 | 12.2 s |
| cloud (shipped) | full | ON | 631 | 326094 | 12.8 s |
| cloud (shipped) | full | OFF | 598 | 326094 | 12.0 s |
| pixel rule (mesh) | full | ON | 703 | 323147 | 13.0 s |
| pixel rule (mesh) | full | OFF | 600 | 323147 | 11.9 s |

2x: 24,196 -> 298 (81x fewer); shadow-added dark pixels 23,164 -> 157. Cost: +0.1 s at 2x, +0.2 s at full face.
Full face: 631 -> 703, i.e. not improved, because at full face the cloud is already denser (its points measure 0.66 ss px
apart) than the 1.0 px resample the budget relaxes to. The full-face residual is shadow-map bias, not density.

Unseparated: the mesh splat is 1 px while a cloud splat follows the measured pitch up to a 4 px ceiling, so part of the
81x is radius, not placement. Not worth a run now that the count is below the shadow-off count.

Shipping it is a scene change, not a renderer change: `scenes/skin_face.py` must pass `verts=m.R.V, faces=m.R.F` for the
face instead of the sampled cloud. `_vertex_normals` in `shade1` now derives normals from the faces, so those two keys
are the whole edit. Frames: `ad_lid2x_pair.png` (2x, cloud | mesh), `ad_face_pair.png`, `ad_cheek_pair.png`.

## 16:32 - memory headroom, ss, and a refusal that names the way out

The mesh face part (168k verts instead of a 1.27M cloud) drops the 800x800 ss2 estimate from 1,900 MB to 1,397 MB.
Memory model: 200 MB base + 480 B/point + 150 MB per megapixel of framebuffer (x ss^2). Box MemAvailable has swung
1.41-1.78 GB today; at 1,616 MB the allowance (85%) is 1,373 MB.

| frame | ss | points | estimate | verdict |
|---|---|---|---|---|
| 800x800 | 2 | 1.5M | 1,397 MB | passes, 24 MB inside the allowance |
| 800x800 | 3 | ~0.9M (demand) | 1,602 MB | over by 230 MB |
| 800x800 | 3 | 1.5M | 1,877 MB | over by 500 MB |
| 1200x1200 | 2 | 1.5M | ~1,900 MB | does not fit |
| 1600x1600 | 1 | 1.5M | 1,397 MB | fits |
| 1600x1600 | 2 | 1.5M | 2,549 MB | framebuffer alone 1,736 MB: never fits |

Decision: ss stays at 2 for shipped frames. ss3 spends the new headroom on pixels before a point exists (864 MB of
framebuffer against 384 MB at ss2). 1600 at ss1 is available whenever a big frame is needed; 1600 at ss2 never was.

`_check_memory` (ab24612e) now separates the frame term from the point term, names which is the limit, and prints the
largest square side that fits at this ss and the largest ss that fits at this frame. The side figure holds the point
count fixed, so it is a floor rather than the true maximum.

Harness trap worth remembering: render2.py drops `faces` under --no-densify, so a --no-densify run silently tests the
old point-cloud path. The render-path line ("N parts, K with faces") is the tell; check it before believing a
before-and-after on the face part.

Next: curvature-driven roughness (per-point curvature carried through `_pixel_resample`), then the key's inverse-square
falloff. If the face still reads as clay after both, the lever is the light - three-point with a warm bounce off the
chest - not another material term.

## 16:34 - the sclera darkening is an angle from the gaze axis, not the lid margin

`_eye_material` multiplies sclera albedo by `1 - 0.42*horiz^2 - 0.22*vert^1.5` with a warm tint proportional to `horiz`,
where horiz/vert are components of the unit radius about the gaze axis. There is no lid, depth or occlusion term in it.
At 2 mm of visible sclera outside a 5.95 mm iris radius (7.95 mm from the axis on a 12.2 mm globe) that is 0.82 brightness
times about (1.00, 0.90, 0.80) tint, falling further toward the canthi. So at a narrow aperture the entire visible white is
the shaded end of the ramp: the ring is trimmed by the shader, not by the lid. The geometry lane must not read a narrow
opening from these frames, and a wider margin will read as a wider ring at 74% brightness rather than a brighter one.

Planned fix (after the specular work): drive the sclera term by distance to the lid's occluding margin - a KD-tree over the
lid part's vertices gives "how close to the margin" directly - and keep only a small axis term for the globe's own limb.
Corner darkening then falls out for free, because the canthi are where lid meets lid.

## 16:56 - curvature roughness and point lights: both real, both small

Landed ed6ef015, neither changes shipped frames until the scene's LIGHTS list gets a `pos` (their file).

`_curvature_rough`: per-vertex |grad n| = mean neighbour normal change / mean edge length (1/m), normalised inside the
part by its own 15th/85th percentiles, then rough x (1.25 flat .. 0.70 curved). Runs on parts with faces before the
resample so the values interpolate onto pixel samples. `STUDIO_CURV_ROUGH=0` disables, `STUDIO_CURV_STRENGTH` scales.
Face: |grad n| percentiles 0.5 / 14.3 1/m, roughness 0.39..0.69, wall 14.3 s vs 13.9 s. Frame effect: max luminance
change 0.004, mean 0.0000. Working, but nearly invisible, because a single soft key at 0.55 roughness has almost no
specular amplitude to modulate.

Point lights: a light may carry `pos` (metres) and `ref` (distance at which intensity is as declared); direction and
1/d^2 are evaluated per pixel. Directional lights keep the old path bit for bit (max |diff| 0.0 on the front frame
before/after). Cheek-to-cheek ratio at y=470: directional 0.99, pos 0.55 m 0.97, pos 0.35 m 0.95. The closer key is
visibly better (deeper nose shadow, far cheek separates) but a falloff across 0.15 m is only a few percent.

Shapes this needed in shade(): `Hv = L[None,None,:] + Vv`, `ndh/vdh = (Nx*Hv).sum(2)` assumed a (3,) light direction;
they now broadcast. The transmission pass hands in a Px that is (1,1,N,3) against Nx (H,W,3), so the point-light
direction is built on `np.broadcast_shapes(Px.shape, Nx.shape)`.

Conclusion, agreeing with the parent's call: the next real lever is the light, not another shader term. Three-point
with a warm bounce off the chest, key at 0.35 m with a falloff, fill at half intensity, bounce from below-front.

## 17:01 - three-point rig and an S-curve in the tonemap

Built in the driver, not the scene file, so the geometry lane's LIGHTS list stays untouched while they work on the lips.

| light | type | position / direction | colour | intensity | shadow |
|---|---|---|---|---|---|
| key | point, ref 0.35 m | (0.1242, -0.2584, 0.2129) | (1.00, 0.95, 0.88) | 1.0 | yes |
| fill | point, ref 0.45 m | (-0.3372, -0.2991, 0.0723) | (0.72, 0.80, 1.00) | 0.16 | no |
| rim | DIRECTIONAL | dir (0.10, 0.95, 0.22) | (1.00, 0.96, 0.92) | 1.4 | no |
| bounce | point, ref 0.30 m | (0.0000, -0.1621, -0.2586) | (1.00, 0.80, 0.62) | 0.30 | no |

The rim has to be directional. Tried as a point at 0.5 m behind and above at 0.9, 2.2 and 3.2 intensity: at head scale it
lights the crown, never the silhouette. Directional at 1.4 gives the edge at once.

Ambient matters as much as the lights: sky/ground at their defaults fill in every shadow the rig makes, so the rig only
appears with sky (0.16, 0.18, 0.22), ground (0.14, 0.13, 0.13) and bg (0.30, 0.32, 0.36).

Tone: `tonemap(contrast=...)` (35290131) blends the ACES output toward its own smoothstep; default 0.0 is bit-identical.
The shipped-looking frame uses contrast 0.45 and exposure 0.85 x the scene's. Without it every frame sat in a narrow band
of middles - no true darks, no highlight but the catchlight.

Wall clock 15.8 s a frame at 800x800 ss2, unchanged by the rig. Result: the head reads as a solid object in space; the
remaining clay is geometry (lids, mouth) and the sclera ramp, not lighting. Frames: rig_final_pair.png, rig_v6_pair.png.

## 17:42 - mask dilation, normal offset, and the sclera term

MASK DILATION (ea10df25): `_dilate_faces(vis, faces, rings=2)` grows the per-triangle visibility mask by two face rings
before it becomes `tri_mask`. A triangle that loses the coarse (8 SS px) visibility test gets no sample, so its pixels
keep the background and read as grey specks along every grazing edge.

| view | bg pinholes before -> after (ss2) | dark census before -> after (ss2) | ss1 pinholes |
|---|---|---|---|
| front | 116 -> 3 | 496 -> 365 | 64 -> 2 |
| three | 17 -> 4 | 523 -> 469 | 23 -> 4 |

Cost: pre-flight demand unchanged (computed from the undilated mask), but the resample covers 11% more triangles, so
the pitch relaxes 1.00 -> 1.06 px at the 1.5M budget. Wall clock unchanged.

NORMAL OFFSET (cfcbbff2): bias gains 2 map texels x max(N.L). Front dark census 365 -> 363, i.e. nothing, and the
reason is worth keeping: with shadows off entirely the front view is 337 dark and only 99 pixels differ from the
shadow-on frame. The whole shadow term is 26 net dark pixels; the ~337 floor is real detail (nostril edges, lid crease,
mouth corners, ear folds) that a median-of-5 census counts. There is no acne left to remove at these views, so no PCF
radius was added - it would only soften the lid edge.

SCLERA (same commit): darkening is now the distance from each sclera point to the nearest skin vertex of the lid
(KD-tree over skin within 35 mm of the globe centre), smoothstepped over 6 mm, with the old axis ramp as the fallback
when no lid geometry is present. The white is no longer trimmed by an angle that knows nothing about the lid; the canthi
follow from the same fact. Front dark census 363 -> 355.

## RULE: a measure whose floor is made of the subject is not a quality instrument

The dark-pixel census counts pixels below their own 5x5 median by 0.06. On this face its floor is about 340 pixels on
the front view at 800x800 ss2, and the floor is the face itself: nostril edges, the lid crease, the mouth corners, the
ear folds are all legitimately darker than their neighbourhood. Proof: with shadows off entirely the front view is 337
dark, with shadows on 363, and only 99 pixels differ between the two frames. The whole shadow term is worth 26 net dark
pixels against a floor of 337.

So a count of 350 and a count of 500 are not "nearly clean" and "dirty": they are 10 and 160 above a floor nobody had
measured. Every number quoted from this census before 17:42 - including the ones shown to Crets - was measuring the
distance above an unknown floor. Use it as a DIFFERENCE between two frames that differ in one thing, never as an
absolute quality score, and always report the shadow-off floor beside it.

This is the eighth instrument on this job to return a plausible number for an adjacent quantity. The shape is the same
each time: the number is real, it is just answering a slightly different question than the one being asked.

## 17:43 - renderer closed; what the next run owes

Renderer work is closed for this pass. Mask pinholes, acne, sclera, three-point rig, tonemap, curvature roughness and the
point-light falloff are all landed; the census is parked with its floor rule above. The picture is limited by the form
and by the 1.6 mm mesh floor, which is a geometry decision.

Owed when the lips land: the current head rendered at the SAME framing as Crets's own sculpt, side by side, so the two
pictures can be judged by eye. The old sculpt frame is gone from /downloads - do not go looking for it by name. The
parent will supply a fresh frame or a re-send; if neither arrives, match the camera to the existing 800x800 front frame
and put the two pictures together at that framing rather than waiting.

The driver that produced today's frames: /tmp/meas.py (rig + tonemap + pinhole/dark census, MSC_VIEW and SS from the
environment, SHADOW=0 for the shadow-off floor), /tmp/rig.py (the three-point rig alone), /tmp/pair2.py (plain scene
frame through the scene's own LIGHTS).

## 19:10 - per-part visibility test: measured, no effect, reverted

Their tree applies cleanly on a worktree of e9c2dae9; my renderer copied over it; measured with NO dilation.

| visibility test | pinholes | visible face triangles | demand |
|---|---|---|---|
| global cell depth (shipped) | 119 in 14 patches | 102,848 | 423,751 |
| per-part cell depth | 119 in 14 patches | 102,848 | 423,751 |

Frame difference between the two: 0 pixels. The scene has ONE part carrying faces (the face); the eyes are point clouds
and never enter the visibility pass, so per-part and global are the same array by construction. The competition the
hypothesis named does not exist in this scene.

THE CAUSE THAT SURVIVES: within one part, an 8 SS px cell spans a range of depths, and at grazing incidence that range is
tens of pixels because both ends of the cell are the same continuous surface seen edge-on. The test compares against the
cell MINIMUM, so the far end of the cell fails and is dropped. That is why the defect is a patch, not a speckle, and why
two rings closed a thin one and left a wide one with a rim.

First repair attempt - allow the cell's own depth range for that part - did not finish inside 110 s: keeping the far end
of every grazing cell adds a large number of triangles and the allocation follows. Needs a cap, and a cap needs a
measurement. Reverted; only STUDIO_VIS_RINGS (19721795) remains.

Practical: at 800x800 ss2 their geometry did not finish a front render inside 105 s here, where our tree takes 17 s.
ss1 is 5 s. Worth understanding before anyone waits on a frame that never lands.

## 19:11 - two facts established tonight, and the fix to try first

FACT ONE: the scene has exactly ONE part carrying faces. The face is the only caster; the eyes are point clouds and never
enter the visibility pass. So any "two parts competing for one cell depth" story is false for this scene, and per-part
minimums are the same array as the global minimum. That is why the per-part test was a measured no-op.

FACT TWO: the defect is intra-part and comes from the depth range a single 8 SS px cell spans at grazing incidence. That
explains where the patches sit - temple, jaw edge, around the eye, beside the nose - because those are the places the
surface turns away from the camera, and the eye region is the steepest thing on the head.

THE FIX TO TRY FIRST, before any capped range: make the CELL adaptive instead of the range capped. A cell whose depth
range is inside the slack is unambiguous and keeps its single test. A cell whose range exceeds the slack is the only
place the test is lying, so subdivide it and test the children, recursively, until each child is within slack or until
the cell reaches the resample resolution (0.9 SS px). The cost is then proportional to how much of the frame is actually
grazing - a thin band around the silhouette and the joins - rather than to the whole frame, and nothing is "kept" the way
the uncapped range test kept the far end of every grazing cell and blew the budget.

Fallback if that still costs too much: capped range test, with the cap chosen by pinhole count against added triangles
rather than by feel. Either way the judge is the same three numbers: pinholes closed, frame otherwise unchanged, point
count and pitch reported.

## 19:18 - ss2 works; what tomorrow owes

render2.py now passes `point_budget` (--point-budget / STUDIO_POINT_BUDGET, default 1.30M) and `max_relax`
(--max-relax / STUDIO_MAX_RELAX, default 1.8), as two separate flags on purpose: a budget that silently changes the
pitch hides a decision. At 800x800 ss2 on the geometry lane's tree, point_budget 1.30M relaxes the pitch to 1.61 SS px
and renders in 18 s; at 1.5M it thrashes for over 100 s. Demand at ss2 is 3.78M points (8.9x the ss1 demand, not 4x), and
3.78M points at 480 B is 1.73 GB before the framebuffer, so full-pitch ss2 does not exist on this box.

The ss2 frame is CLEAN of speckle. A coarse cell is 8 SS px = 8 display px at ss1 and 4 at ss2, so at the same world size
it spans half the depth range at grazing incidence and drops far fewer triangles. The visibility test is still wrong in
principle and the adaptive cell is still the correct fix, but it is not standing between us and a face: do it as a
correctness fix, after the eye work.

TOMORROW, in order:
1. SCLERA RATIO from a photograph: sclera against the same face's lit cheek in the same light. Name the photograph, state
   the ratio, then the term in shade1. The sclera is currently the brightest thing in the frame and that makes every other
   material decision unreadable. It is the highest-value item on the list.
2. IRIS AND PUPIL built for the size they are seen: a 12.2 mm iris is 47 display px at 800x800 whole-head.
   CORRECTION 00:28 - this line used to say 39 display px, and 39 was wrong by 20 per cent. Measured scale is
   3.863 px/mm: the eye centres sit at x = +/-31 mm, 62 mm apart, and span 239.5 px between the two iris centres
   in mk_before_front.png, so the frame is 207 mm wide at 800 px. The iris is 12.20 mm from R = 12.5 mm and the
   0.51 rad iris angle, and it measures 46-51 px in the frame; 47 is the number. 39 px would be a 10.1 mm iris,
   or this iris in a 250 mm frame.
   Any striation or collarette that cannot survive 47 px is detail we pay for and never see. Prove it with a crop
   of the render, not with a close-up. Pupil edge soft enough to read at 47 px, and dark but not absolute.
3. The adaptive cell test, as a correctness fix.

## Standing operating point: 800x800 ss2

`800x800, ss=2, point_budget=1200000` is the standing point for a front frame on this box, 17.0 s. At the
library default of 1.5M points the same frame is REFUSED, not slow: estimated peak 1397 MB against 1263 MB
(85 per cent of 1486 MB). The refusal names the way out, and 1.20M is it. Use it; do not discover it again.

## Standing operating point, corrected 00:41

800x800 ss2 now needs point_budget 1150000, not 1200000: available memory on this box fell from 1486 MB to
1472 MB, so the 1.20M frame is refused and the refusal names 1181286 as the ceiling. The standing point is a
moving number, not a constant - read the refusal when it comes rather than trusting this line.

## Eye, 00:40-00:42: three material changes, each measured on the same 800x800 frame

All ratios are sclera / cheek in the same frame, cheek patch (500,390)-(540,430) at Y 0.5964 throughout.
- pupil 0.18 -> 0.1203 rad in scenes/eyes.py: 4.48 mm at 37 per cent of the iris (41 per cent apparent, the
  cornea push) became 3.0 mm at 27 per cent. Edge is now a ramp in _eye_material, 0.055 rad wide, albedo
  0.070 to the iris, with the pupil's angular edge read from the scene's darkest vertices rather than assumed.
- lid-distance floor 0.55 -> 0.68: temporal crescent 0.801 -> 0.884 of cheek. The photograph gives 0.88.
- wet shadow weight STUDIO_SHADOW_WET 1.0 (the globe keeps the key its lid blocks; skin keeps its shadow):
  nasal crescent 0.439 -> 0.779 of cheek. Shadow-off was 0.787, the photograph 0.83. 0.90 gives 0.741.
The nasal crescent's whole remaining gap was the lid's shadow on the globe, not the albedo: shadow-off moved
it from 0.439 to 0.787 and did not move the temporal crescent at all.
Still open, measured but not changed: the catchlight core is 7 px and its half-max footprint 18 px against a
13 px pupil, so it covers the pupil; and the limbal ring is 0.045 rad (2.2 px) at 0.62 depth, which reads as a
drawn circle rather than a gradient.

## Cell test: the plan, written before the code

The visibility pass decides per CELL whether a point is hidden, using the cell's depth range. A cell whose depth
range is wider than the slack can hide a point that is actually in front. The fix, in order:
1. When a cell's depth range exceeds the slack, SUBDIVIDE that cell rather than accepting or rejecting it, to a
   depth limit (four levels, then stop).
2. At the depth limit, fall back to the CAPPED RANGE TEST: use the nearest quarter of the cell's range instead of
   the whole range, so the test errs toward visible rather than toward a hole. A hole is the failure mode that
   reads; a missed occlusion is the one that does not.
3. Prove it with the two frames that already disagree: the front view's pinhole count and the three-quarter view's
   dark-pixel census, before and after, at the same 1.15M point budget.
Do not start this with less than a clear half hour: it changes the pass every frame goes through, and a half-done
version is worse than none.

## 284264d8 - UNGATED on purpose, at Main's direction, feature branch only

Pushed to Crestily/studio-toolbox-v2, branch render-instrument, 00:49. The commit message says "UNGAINED NOTE";
that is a typo for UNGATED. The tree is right, the word is wrong, and this line is the corrected record.

## Tooling gap: commit.sh has no ungated push path

--push refuses when the gate stamp belongs to an earlier commit ("the gate stamped commit X and HEAD is Y"), and
--allow-drift only clears tree drift inside a stamped commit. There is no --ungated flag, so an agent that
legitimately needs to push without a stamp has to go AROUND the guard with a plain git push rather than THROUGH it.
A guard should not be the thing that forces that choice. The fix, when the box is quiet and not before the muzzle
work: `--ungated --reason "<why>"` writing the reason into the commit or an adjacent record, so the bypass is
logged instead of invisible.

## Merge trial, 00:49: render-instrument 284264d8 <- nose-proportions c4c2270c

Scratch worktree /tmp/mrg, detached at 284264d8, `git merge --no-commit --no-ff c4c2270c`. NOT RESOLVED, at
Main's direction: conflicts are routed by hand, not settled at 1am. Two conflicts:
- LOG_nose_field.md, add/add: both lanes created the file. Log only, no code.
- scenes/skin_face.py, content: the geometry lane's file, and render-instrument also carries changes to it (the
  DETAIL / cache-key work), so the two lanes meet there and not in the shader.
Everything else auto-merged, including core/shade1.py, scenes/eyes.py and scripts/render2.py.

## Forehead bands: pitch test, 01:40 (geometry tip b8839c42)

The question: are the horizontal bands on the forehead a resampling pattern from the row-aligned sample grid.
Method: the same tree at three point budgets, so the relaxed pitch changes and nothing else does. Frames
mk_geo_tip_front (pb 1.10M), mk_geo_pb1230000_front, mk_geo_pb800000_front, all 800x800 ss2, this lane's light rig.

- pb 1100000 -> pitch 1.23 px
- pb 1230000 -> pitch 1.16 px
- pb 800000  -> pitch 1.44 px (needs max_relax 1.65; at 1.60 the x1.60 ratio hits the limit exactly and is refused)
- pb 1400000 -> REFUSED: estimated peak 1359 MB against 1512 MB available. The ceiling at 800x800 ss2 is about
  1238655, so 1.16 px is the finest pitch this box can render at this frame size.

Row-mean luminance residual from a degree-4 fit, box (340,150)-(510,265), 115 rows:

| pitch | rms | % of mean 0.5656 | largest periodic component |
| 1.16 px | 0.00440 | 0.78 | 0.00269 at 38.3 px |
| 1.23 px | 0.00442 | 0.78 | 0.00269 at 38.3 px |
| 1.44 px | 0.00443 | 0.78 | 0.00270 at 38.3 px |

The frames DO differ between budgets (mean absolute difference 0.0006 to 0.0008, max 0.35 to 0.40 in 0-1
units), so the pitch change reached the render. The row structure is simply not sensitive to it: the period
does not move with the pitch, so this is not the resampling grid.

What the metric actually sees: the residual is a smooth three-cycle wave, amplitude about 0.011 in Y, roughly
1 per cent of the mean, not fine striping. A row-aligned striation would appear in a row-mean FFT at its own
amplitude, so "no row-aligned striation above about 0.0005" is a real statement and "the bands are a 38 px
stripe pattern" is not what this measures. The 38.3 px figure is the largest surviving component of a
low-frequency undulation across the forehead, about 9 mm of surface.

### Two measurements of two different objects

Both of these are true and they are not in conflict:

- The geometry lane measured the forehead SURFACE: 0.26 mm rms against a smooth fit, largest FFT peak
  0.003 mm, no periodic component. That says the sampled height field is smooth.
- This measures the PICTURE: 0.78 per cent row-mean residual at a 38.3 px period. That says what the eye
  receives after lighting, shading and tonemap.

A surface can be smooth to a quarter of a millimetre and still be lit into visible bands when the thing
producing the bands is the shading rather than the height. Worth remembering as a rule: a geometry metric
and a picture metric disagreeing is a signal that they are answering different questions, not that one is
wrong. Second time tonight (the first was the iris diameter: 39 px computed from a wrong eye-centre span
against 47 px measured on the frame).

Cross-tree caveat: the earlier 0.00079 rms figure for the same box on render-instrument 284264d8 was
rendered with that tree's own lights. Different trees carry different light rigs, so that 5x difference is
a difference between two pictures, not a measurement of the geometry.

## Cell test, 05:40: built, measured, NOT KEPT

The plan above was implemented in core/shade1.py `_demand_and_cover` and measured on the two frames it named.
Tree is back at HEAD (284264d8) with the experiment saved at /tmp/shade1_cell_instr.py, because the result is
negative and a change that costs a third of the pitch for nothing should not sit in the renderer overnight.

What was built, exactly as planned plus two corrections the measurements forced:
- Every coarse sample point now keeps its full-res SS pixel, so it can be re-binned into a finer cell.
- A cell whose depth RANGE (max minus min over all parts) exceeds the per-point slack is subdivided, up to four
  levels (8, 4, 2, 1 SS px); at each level every point in the cell is accumulated, not only the ambiguous ones.
- At the depth limit, the fallback is the nearest quarter of the remaining range, capped: the quarter applies
  only when the range is within 4 slacks of the slack. Without that cap a silhouette cell one SS pixel wide still
  spans the whole depth of the head, and a quarter of a 200 mm range is 50 mm of the near half of the head
  admitted for nothing.

DEMAND, which is what this costs. Front view part 0: 1871390 points at 0.90 px before, 3536966 after, +89 per
cent. Three-quarter: 2582091 before, 4213884 after, +63 per cent. The subdivision admits geometry the coarse test
was culling, and that geometry takes budget from the front of the face.

THE TWO PROOF FRAMES, all at 800x800 ss2, holes and dark pixels from the same metric throughout:

| view | code | pitch | bg holes | dark pixels (patches) |
| front | HEAD | 1.23 px | 0 | 233 (17) |
| front | HEAD | 1.74 px | 0 | 268 (20) |
| front | cell test | 1.66 px | 0 | 276 (17) |
| three | HEAD | 1.48 px | 0 | 350 (23) |
| three | HEAD | 1.99 px | 0 | 400 (19) |
| three | cell test | 1.89 px | 0 | 416 (22) |

The middle row of each block is the control: the same HEAD code at a coarser budget, so the pitch effect is
separated from the fix effect. Read across, the dark census follows the PITCH (233 -> 268, 350 -> 400) and the
cell test adds nothing at matched pitch: 276 against 268 on the front at a FINER pitch, 416 against 400 on the
three-quarter at a finer pitch. Holes are zero in every configuration, so the front view cannot demonstrate this
fix at all: there is no hole for it to remove.

Why the fix does not show: the failure it targets is a visible point culled by a nearer surface that shares its
coarse cell, and the frame's evidence for that is grey specks along grazing edges, which the two-ring dilation
already covers. A whole-frame dark census cannot see the difference, and the fix's cost is paid everywhere.
If this is worth another attempt, the metric has to be the specks along grazing edges, counted where the surface
normal turns past about 70 degrees, not the whole frame.

Box note: available memory fell from 1713 MB to 1441 MB between 01:40 and 05:40, so the three-quarter view at
1.15M points was refused ("estimated peak 1237 MB against 1441 MB"). The 3/4 comparisons above run at 1.05M.

## The pin gate can complete now (06:00), and the command is here so it is not re-derived

At 05:30 the stamp attempt on nose-proportions c4c2270c died at group 2 of 12 on scripts/check_face_csr.py,
RED with IndexError. Two separate faults, both fixed by the geometry lane at 65fba1df (their branch tip, pushed
ungated):

1. The pin hardcoded triangles 5917 and 308299 and asserted they share a vertex. On nose-proportions they no
   longer do; on origin/main b2965a0b the second index does not exist at all (303680 faces). The check now takes
   the first vertex with two or more faces and asserts the CSR lists both, so it follows the mesh.
2. The script built the symmetric head itself at h 0.0016, which does not fit a call cap and is not resumable,
   so on this box the test could never run at all. It now takes --cache. Measured here at 05:31: the build is
   58.0 s of a 118 s window (162206 verts, 324468 faces, cell 0.0016 m), so it does fit in one call on a quiet
   box, but with a cache the whole test is 0.2 s and the question stops mattering.

The command that produces the verdict:

    python3 scripts/check_face_csr.py --cache /tmp/head_cache_df6842dc.npz

ALL OK: membership agrees with brute force at every spot-checked vertex and on every vertex pair by pair, face
counts agree on every vertex (0 of 144087 disagree), and the spot check uses triangles 0 and 48023, which share
vertex 0 with 6 faces meeting there, found at run time.

The stamped run, when someone wants it, is still the same two commands in order on nose-proportions:
`bash scripts/commit.sh --gates` until every unit has run, then `bash scripts/commit.sh --push`. Do not call a
gate green until a run has printed ALL OK for every unit.

## The dashed silhouette at 6M: radius 1 cannot tile, and the floor never applied

Symptom, from Main at 06:49: at a 6M point budget the frame carries a dashed dark line following the silhouette;
absent at 1.1M, which instead has a chewed lower-lip edge.

CAUSE, found in the radius rule and not in the shading. `rv_decl = ceil(0.9 * sp / pxm)` where sp is the
SAMPLER'S OWN PITCH for a mesh (scale_px * pixel footprint), not an authored softness. At scale_px 0.9 that is
ceil(0.81) = 1, so the 6M frame is drawn entirely with radius-1 kernels. A radius-1 kernel keeps only
dx^2 + dy^2 <= 1.5, which is a PLUS: the four diagonal neighbours are outside it, so a plus cannot tile a plane.
The pixels it misses are then filled by the hole pass from a neighbour, and at a grazing edge that neighbour is
often a back-facing or shadowed sample - a dark dash. At 1.1M scale_px is 1.23, rv_decl is 2, the diagonals are
inside 4.5, and the discs meet.

The floor that was supposed to prevent this (STUDIO_SPLAT_FLOOR, default 4, with its own measured note above)
never applied at ANY pitch, because `rv = np.minimum(rv_decl, ...)` capped the result at rv_decl, which is 2 at
1.1M and 1 at 6M. The floor has been dead code since the radius started following the measured pitch.

FIX: the tiling floor is 2 (the smallest disc whose diagonals are covered) and it now wins over a ceiling that is
only the sampler's pitch. One line plus the comment; STUDIO_SPLAT_FLOOR still raises it.

REPRODUCED AT 800x800, because a 6M frame cannot be rendered on this box: 6M points at 800x800 ss2 needs about
3.1 GB of peak and the box has 1.4 GB available, so the refusal is a hard stop, not a slow render. The condition
was forced instead with STUDIO_SPLAT_FLOOR=1, which reproduces the radius the 6M frame gets:

| radius | face px | dark px (patches) | silhouette |
| 1 ss px (the 6M condition) | 324392 | 339 (21) | notched, dotted, dark teeth along the edge |
| 2 ss px (after the fix)    | 324708 | 256 (21) | clean edge |
| 4 ss px (knob, not default)| 326530 | 202 (19) | cleanest, but the head is about 2 px fatter a side |

At the standing 1.1M point the frame is UNCHANGED (radius 2 before and after, 233 dark in 17 patches), so this
carries no regression at the operating point. At a fine pitch (600x600, pb 1.1M, pitch 0.97 px, the same radius-1
condition) the fix takes dark from 275 to 227 and adds 726 px of silhouette coverage.

Ruled out along the way, measured, so nobody re-derives it: the shadow bias is NOT the mechanism. STUDIO_SHADOW_BIAS
1.35 on the radius-1 frame moves dark from 275 to 272, i.e. nothing. Shadow off moves 275 to 189, so the shadow
term owns about a third of the dark pixels at a fine pitch, but tightening or loosening the bias does not touch
them.

NOT VERIFIED ON A REAL 6M FRAME. The radius is now 2 there by construction, which is the condition measured above,
but nobody has seen a 6M frame with this change. The check, when a box that can host it is free: render at pb 6M
and look at the jaw and temple silhouette at 1:1; if the dashes are still there, the next suspect is the hole
fill taking a back-facing neighbour, not the radius.

## Grazing-surface speckle at 6M: the fill-source rule is inert, the disc's one depth is the suspect

From the geometry lane's real 6M render of df47c8b2, same 5x5-median instrument: jaw silhouette rms 0.0104 ->
0.0057 (px over 6/255 296 -> 153, the radius fix working) and nose sidewall rms 0.0130 -> 0.0175 (px over 6/255
494 -> 1056, the radius fix making it WORSE). Main's instruction: make a hole take its depth and vertex from a
front-facing neighbour, searching outward if the nearest is back-facing, and measure both boxes.

BUILT AND MEASURED, AND IT IS INERT. The fill now searches its window twice - front-facing samples only first, then
any sample for whatever is left, so a hole is never left open. At 800x800 pb 1.15M: jaw dark 339 -> 339 at radius
1 and 256 -> 256 at radius 2; nose sidewall px over 6/255 55 -> 55 and 58 -> 58, rms identical to three decimals.
Cost: 40 per cent wall time (8.7 -> 12.3 s). Reverted.

Why: away from the silhouette `frontv` is true for essentially every sample, so the fill almost never had a
back-facing neighbour to reject. The rule only fires within a pixel or two of the silhouette, which is exactly the
region the radius fix already cleaned. The fill source is not what makes the sidewall speckle.

THE INSTRUMENT CANNOT SEE THE FAULT HERE. Same boxes, same method: 1.15M gives 55-58 px over 6/255 on the sidewall,
the 6M frames give 494-1056. Eighteen times apart. Nothing at a budget this box can render reproduces it, so no fix
for it can be verified here.

WHAT THE TWO NUMBERS SAY. The sidewall got worse with a BIGGER disc while the silhouette got better. That is disc
size, not fill source: a disc carries one depth, and on a near edge-on surface the disc stands for a tilted patch,
so a wider disc wins pixels it does not own and hands them a vertex whose normal is wrong there - dark on a nose
sidewall. The surfel renderer's answer is to give the disc a PLANE: compare z*c/(c + (sc/Hf)*(dx*a - dy*b)) with
a = n.rt, b = n.up, c = n.fw at each covered pixel instead of the point's own depth.

BUILT BEHIND STUDIO_SPLAT_PLANE=1, DEFAULT OFF. At 800x800 pb 1.15M with the flag on: sidewall 58 -> 60 px over
6/255, jaw 7 -> 7, rms unchanged, so no regression and no visible effect at a budget that cannot show the fault.
The default path is byte-identical to df47c8b2 in behaviour. It is UNVERIFIED at 6M; the A/B is two renders on a
box that can host 6M, one with the flag and one without, on the same boxes.

## Interpolated normal: nothing to switch, and jittered accumulation

Main's next candidate was "shade with the triangle's interpolated normal rather than the vertex normal". There is no
such switch to build: a mesh part goes through _pixel_resample with keep_originals False, and every point's normal
is barycentrically interpolated from its triangle (nv = ww*n0 + uu*n1 + vv2*n2, core/shade1.py line 1383). The
renderer has been shading with interpolated normals all along, so that A/B is a null by construction, not by
measurement. The only vertex-normal samples anywhere are point clouds, which have no triangles to interpolate.

So the remaining candidate is the pragmatic one Main pre-approved: JITTERED ACCUMULATION, built as
STUDIO_SPLAT_JITTER=N (default 1 = the deterministic frame, bit-identical - pass 1 uses zero jitter). Each pass moves
the whole R2 sampling sequence, so the points land in different places inside the same triangles and the
who-won-this-pixel speckle is averaged in linear light instead of repeated identically. It cannot hide a model
fault: it is the same surface sampled more times, with nothing smoothed across it.

MEASURED, 600x600 ss2 pb 620k, pitch 1.19 px (the box is down to 1128 MB available now, so N>1 at 800x800 is refused
on memory - it was 1713 MB at 01:40 and 1441 at 06:40):

| passes | wall | dark px (patches) |
| 1 | 10.7 s | 241 (18) |
| 4 | 43.2 s | 208 (16) |

14 per cent fewer dark pixels for 4x the time. That is the honest number at a condition where the speckle is mild; at
6M, where the fault is 18x larger, the reduction should be proportionally larger, but nobody has run it there and this
box cannot.

## The memory gate: an audit line, and one re-read before it refuses

Main asked what was eating the box's memory, because available read 1713 MB at 01:40, 1441 at 06:40 and 1128 at 07:15,
and at 07:16 the gate refused an 800x800 N>1 frame with "estimated peak 1237 MB ... exceeds 85% of the 1128 MB available".

It is not a leak. Measured: available was 1686 MB and flat within 1 MB across 60 s idle, then 1679 before a full
600x600 render and 1706 after it, and flat again for 30 s. No process on the box holds more than 7 MB RSS (the agent
runtime), and /tmp is on /dev/root, not tmpfs, so the ~4.8 GB of git worktrees there cost disk and no RAM at all. The
three readings were three samples of a quantity that swings about half a gigabyte with page-cache churn from renders
and comes back within minutes. Same frame, same estimate, one hour apart: 1237 MB against 85% of 1128 MB = refused at
07:16; 1237 MB against 85% of 1604 MB = passes at 07:25. The estimate did not change, the box did.

So the gate was not wrong about arithmetic, it was wrong about what a single reading of MemAvailable means. Two changes,
both to core/shade1.py only (no pixel path touched):

1. EVERY CALL PRINTS WHAT IT READ, pass or refuse:
   `shade1 MEM GATE: need 1237 MB (275690 original + 1150001 resampled points, 800x800 ss=2) against an allowance of
   1363 MB (85% of 1604 MB read from /proc/meminfo MemAvailable) -> pass`
   A refusal can now be checked against the box instead of taken on trust, and _mem_limit_mb_src() records where the
   number came from (STUDIO_MEM_MB, a cgroup file, or /proc/meminfo).
2. A REFUSAL IS NOT FINAL ON THE FIRST READING. The gate waits once (STUDIO_MEM_RETRY_WAIT seconds, default 20) and
   re-reads before it refuses, and both readings appear in the error. The wait happens only for a live reading (/proc,
   /sys); when the limit is a fixed argument or STUDIO_MEM_MB, re-reading a constant settles nothing, so it refuses at
   once. A gate that refuses work it could have done is worse than no gate; one that refuses silently is worse than both.

Verified on the three paths: pass (audit line above), live reading over allowance (two readings, refusal naming the
points as the limit and the largest budget and side that fit), fixed STUDIO_MEM_MB=300 (no re-read, refusal naming the
frame as the limit). The refusal message keeps the way-out computation it already had.

## STUDIO_SPLAT_JITTER now defaults to 4: the delivered frame is the measured frame

Main's call, and the reason is consistency rather than speed. The geometry lane measures and delivers frames; a good
instrument left behind an env var gets forgotten on one side of a comparison, and a frame rendered at N=1 measured
against a frame at N=4 is a comparison of two instruments whose difference is exactly the speckle the jitter removes.
N=1 stays available as the fast look, it just stops being the default.

Verified at 400x400 ss1 pb 300k (cheap, because the question is which path ran, not how good the frame is):

| run | wall | face px | dark px | dark patches | md5 |
| N=1 | 2.0 s | 82621 | 505 | 40 | e8085211... (twice, identical) |
| N=1 again | 2.1 s | 82621 | 505 | 40 | e8085211... |
| default, no env | 8.6 s | 82702 | 381 | 28 | 8732617e... |

So N=1 is still bit-identical run to run (the deterministic path is intact), the default now really runs four passes
(4.3x the wall at this size), and the default frame carries 25 per cent fewer dark pixels and 12 fewer dark patches
than the N=1 frame of the same scene. Main's two notes for later: the curve flattened between 4 and 8, so cleaner than
4 means a better footprint rather than more passes; and the nose column barely moves under jitter, because that error
is the model's and no splat improvement will fix it.
