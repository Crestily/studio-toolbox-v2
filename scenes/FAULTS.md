# Fault notes: what was measured, what was struck off, and what the frame can see

Written on branch cheek-surface. Numbers are from the head at 4ae84d98 unless stated.

## The standing frame specification was wrong, and it is corrected here

The record said "the standing frame is 6M as of 06:44". That frame cannot be rendered.
At 800x800 with ss=2 the render gate refuses a 6M point budget on this box: it estimates
2110 MB peak against 1406 MB available and caps the budget at about 773k. And 773k points
can only hold 2.12 px pitch at 800x800 ss=2, which the same gate refuses against its own
1.5x relaxation limit. So the two limits cannot both be satisfied at that resolution.

What the frames we have actually are: 800x800 at ss=1, point budget about 1.15M for the
whole head (gate report at 13:30: demand 499,829 points at 0.90 px against a 477,824 budget,
pitch relaxed to 0.97 px), i.e. about 1 px pitch and about 0.26 mm/px on a full front view.
Quote that, not 6M. Three decisions were taken today against the 6M figure.

## Forehead corduroy: measured, parked, not a fault under the delivered light

- Pitch 6.6 to 7.9 mm, bands horizontal (left to right across the forehead, stacked vertically),
  measured on a raking-light close-up at 0.158 mm/px: 2D FFT peaks at 41.7 and 50.0 px, and crest
  gaps of 37 to 44 px down three columns. It is NOT vertical ridges down the forehead.
- Depth 0.016 mm of relief at 7.0 mm pitch, from a true raycast depth map of the forehead
  (0.1 mm sampling, 99.9 per cent of the grid filled by triangle intersection, not nearest vertex).
- Light test: under the standing key light the forehead high-pass is 0.49 luma rms, 0.19 per cent
  contrast, below the 2 to 4 per cent at which texture reads. Under a raking light the same patch
  is 1.12 luma rms and 18.6 luma peak to peak, 7.3 per cent. Shadow off does not remove the bands,
  so it is not shadow acne; the point budget at 0.9 px pitch is far finer than the bands.
- It is the forehead, not the vault: the same raycast on the crown (z 58 to 95) gives 0.0003 mm at
  7.4 mm pitch, fifty times weaker. That is what rules out a uniform grid artifact as the cause.
  The temples are dominated by the temporal fossa rim and the ear edge and were not isolated.
- Two candidate owners, neither proved. (1) The coarse cull block of the surface-nets extractor:
  4h = 6.4 mm at h 1.6, coarse 4, the default at the single fillet_fuse call, no env knob. Closest
  to the measured pitch, but a block artifact should be uniform over the vault and the crown is
  fifty times smoother. (2) The vertex-normal field: area-weighted normals wobble 0.9 to 4.3 deg
  rms along z, which a raking light would also show as bands, and the two were not separated.
- What would settle it: build coarse=2 at that call. If the pitch halves to about 3.2 mm the block
  is the owner and the fix is one argument. If it does not move, shade one frame from the field's
  analytic gradient instead of area-weighted triangles. Neither has been run.

## The ear: three masses, three carves, four posts (read at 13:47, cheek off)

- Helix upper E((+-75, +40, +2), r 10, 14, 26 mm) fillet 4; rim lower E((+-75, +41, -16), r 10, 15, 18)
  fillet 4; lobe E((+-74, +42, -32), r 7, 11, 13) fillet 4.
- Concha front carve r 7, 9, 20 at 3.5 mm; concha rear r 5.5, 7.5, 17 at 3.5 mm; canal recess r 4, 4, 4.5.
- Antihelix as four post masses: stem r 3.2, 3.2, 10.5; superior crus r 3, 3, 7.5; inferior crus r 3, 3, 7;
  tragus r 3.4, 4.2, 5.8, all at 2.5 mm fillet.
- The rim is not a thing. At z +4 the delivered surface is the helix's own surface at y +28 (0.94 mm inside
  it) and at y +52 (0.16 mm), but 6.2 and 6.3 mm inside it at y +36 and y +44, where the concha carve has
  cut through the helix. So the rim alternates between a mass's own surface and a carve's wall.
- The bowl has no owner at all. Down y +38 the surface sits 4.4 to 10.1 mm inside the nearest mass: carve
  wall plus fillet blend, the same condition as the cheek panel.
- Constraint for any one-surface ear: a 2 to 3 mm helix roll in a 1.6 mm cell is 1.2 to 1.9 cells, the
  wall-against-cell failure that killed the lid sheet. A swept ear needs the refine to reach it, or a
  larger minimum feature than the eye's.
