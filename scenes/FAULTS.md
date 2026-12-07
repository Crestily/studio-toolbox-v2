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

## The lid ring is 3 mm asymmetric between the two eyes (found 13:50, one-line fix)

The mirror instrument's median went to exactly 0.0000 at 4ae84d98 but its tail grew (p99 1.12 -> 2.92, max 3.93 -> 5.58).
Located: 9,928 of 188,263 vertices (5.3%) are over 1 mm from their own mirror, all in one band, x +-20..45 mm,
y -75..-80, z +15..26: the eye and lid band. Not an extraction artifact - the field itself is one-sided there.
D(+30,-75,+20) = +3.273 mm against D(-30,-75,+20) = +6.647; at +-35,+20, +2.960 against +5.690.

Owner: the lid ring chain. Corresponding ring spheres sit at (+45.4,-76.2,+27.1) r 3.3 and (-46.6,-77.8,+25.7) r 2.8,
1.2 mm apart in x, 1.6 in y, 1.4 in z. The neighbouring owners are exactly symmetric (brow own +1.13 both sides,
infraorbital rise +1.10 both sides), so the vault is not the cause.

Cause: in all three lid branches (ladder, sheet, tube) the ring is placed with
    _dx = _A * np.cos(_t) - 0.0015
and that 1.5 mm is in WORLD x, not the eye's own frame. eye_center(s) = s * 0.031 is symmetric, so the constant
moves the right lid 1.5 mm toward the midline and the left lid 1.5 mm away: 3 mm between the lids. Fix: - s * 0.0015,
or drop it. Not changed on this branch.

Visible: yes. Symmetric-light flip test (two mirrored key lights, frame folded and differenced): eye band mean 6.56 luma
(2.6%), p90 11.0 (4.3%); brow 4.72; cheek 3.65; forehead 1.30 (noise floor). The brightest features in the difference
image are two rings around the eyes. The eye band is five times the forehead and above the 2-4% at which form reads.
This belongs above the corduroy and above the ear on the fault list: it is one line and it is at the eyes.

## Refine cost, for any future ear build

Level 2 is a 0.43 mm cell, so a 2-3 mm helix roll is 4.7 to 7 cells there: the ear needs no finer level than the eye.
It needs a refine BOX over the ears, 2 x about 60 x 40 mm against the eye's 2 x about 30 x 30 mm, 2.7x the area.
Measured with the field cached: refine 0 builds in 4.0 s (163,057 verts), refine 2 in about 15.5 s (188,263 verts).
So the eye's refine costs about 11.5 s and 25,206 verts; at 2.7x the area expect about 30 s and 65-70k verts, an ear
build of about 45 s instead of 15.5 s.

## INSTRUMENTS LIE, entry 7: a cache that returns before evaluating (Dec 7, 14:23)

core/slab1.py keys a resume directory on the extraction plan only - h, coarse, pad, slabs, axis, bmin,
bmax and the owned-cell edges - and nothing about the field. When every chunk exists it returns before
any field evaluation, so a warm MSC_SLABDIR serves the PREVIOUS geometry, in every region at once,
silently. Measured twice on one warm directory: MSC_EAR_ONE flipped 1 -> 0 stitched the ear's chunks
in 14.4 s and reported the ear (width 50.1, max|x| 85.1 against the shipped ear's 48.9 / 85.3), and
MSC_ALA_SCALE=1.6 returned the same mesh with the same vertex count.

The consequence is not a stale number, it is an unsupported one: any measurement whose only support is
"it built in 15 seconds" is now unsupported, because a stitch is fast and computes nothing. Do not
re-derive them; treat the class as known.

Fixed in commit 0cde9100: the slab workdir is MSC_SLABDIR/<head cache key>, so a code or flag change
gets its own directory. The cost is a full re-evaluation after every edit, which is the point.

## THE CHEEK LINE: a field read, Dec 7 14:52, on the lane's head d6a5c1a1

Method: all 451 fields the build passes to the fuser, no shortlist, evaluated on the union's own zero level
set by bisection along +y from in front of the face. 442 samples over x 38-62 mm and z -56 to +12 mm, 369 of
them landing on the surface.

WHO OWNS IT. Buccal c(+27,-40,-34) r(20,32,30) from the jaw to z -28; zygomatic c(+46,-48,-8) r(22,28,18)
from z -27 to z +2; temporal c(+60,-38,+20) r(14,30,34) from z +7 up. Two owner changes, at z -27 and at
z +4 to +7. Neither is where the break is.

BLEND, NOT HANDOVER. 286 of 369 surface samples sit more than 0.5 mm inside the nearest mass: median 2.28 mm,
p90 4.90, max 7.20. Along the break's diagonal own distance is 4.25 mm at the jaw, 3.0-4.6 through the
buccal, peaks at 5.54 at z -27, falls to 0.12-0.18 only in a narrow band at z -12 to -7, then climbs to
1.79 at z -2.6, 3.26 at z +2.3 and 2.79 at z +7.1. One short stretch of that line has a mass on it; the rest
is blend material with a mass 2 to 5.5 mm behind it.

THE CORNER IS TWO SURFACES AND NEITHER REACHES THE SURFACE. The infraorbital rise is c(+31,-73,+6)
r(20,13.5,8.5); the lid ring is a chain of 4.3 mm balls, c(+49,-73,+10) and c(+51,-73,+13) in this window.
At x 52-54, z +6 to +10 the delivered surface is 0.8 to 2.9 mm outside the nearest of them. So the corner
break at 11.4 deg per 0.5 mm is the tangent break at the EDGE OF THE BLEND that bridges them, not a step
between two surfaces that both arrive.

CONSEQUENCE FOR THE BUILD. The cheek mass from CHEEK.md (centre z -10, rz 50.3) reaches the mid-cheek, where
the zygomatic already owns the surface at z -12 to -7. It does not reach x 52-54 z +6 to +12. Expect the
2-4 deg run to fall and the corner break to survive. The corner needs either a mass that reaches that window
or the rise and the ring made one swept surface, the way the eyelid margin is one swept roll.

## THE OUTER CORNER IS A CLIFF, NOT A GAP (Dec 7 14:58, field read on d6a5c1a1)

Measured the surface itself, not only the ownership. The orbital rim's face at x 45-52 mm sits at y -78 to -81 mm.
Between x 52 and x 54 the surface falls away to y -69 mm: 9 to 12 mm of depth over about 2 mm of x. The 11.4 deg
break at x 53.5, z 9 is on the edge of that cliff.

The lid ring's chain ends before it: outermost balls c(48.9,-73.0,9.9), c(51.4,-73.0,13.2), c(53.0,-73.0,16.8),
c(53.5,-73.0,20.5), all 4.3 mm radius. None crosses x 53.2. So the blend is not bridging a gap between two masses,
it is draping a cliff no mass crosses.

Two designs tested numerically (body added to the 451-field union, surface re-solved):
1. Ring's chain continued at its own depth, y -73.6, 4.3-4.5 mm, buried in the rise: own distance falls toward
   zero but the surface comes FORWARD 8.7 mm at x 53.5, z 11 - the no-bulge constraint broken.
2. Ring's roll swept along the rim's own surface, (45,-81,2) to (51.8,-78,14) at 4.3 mm, then over the cliff with
   radii tapering to 3.0: own distance stays 2.9 to 1.7 mm at x 54-56 (still blend) and the canthus still comes
   forward 8.9 mm.

CONCLUSION: the corner cannot be fixed by extending the ring. A 4.3 mm roll cannot turn through a 2 mm cliff without
standing proud of the temple or leaving the blend to span it. The turn needs a surface that owns it: a mass that
reaches the cliff (CHEEK.md's rz 50.3 centred at z -10 does not), a temple/zygomatic-arch mass brought forward
(changes the outer-eye silhouette, needs a decision), or accepting the edge as the orbital rim's outer crease and
making it consistent instead of fading in and out.

INSTRUMENT CAVEAT: the field tangent probe here reads 48-55 deg per 0.5 mm on the cliff where the mesh vertex-normal
probe reads 11-14. Different instruments on the same surface (field differentiated at 0.4 mm against vertex normals
on a 1.2 mm grid). Both agree on the position and on the discontinuity; neither number should be quoted against the
other.
