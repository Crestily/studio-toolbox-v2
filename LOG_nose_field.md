# Field nose (scenes/nose_field.py): measured, failed, dropped

Date: 2026-12-06. Branch nose-proportions. Nothing pushed; local commits only.

## What it was
The five nose masses were replaced by one scalar field: sum of the five ellipsoid
fields, and the face surface displaced along its own normal by that field, so the
nose would grow out of the face instead of being a fused-on solid. Two transports
were tried.

## Results (head_norms.py, and the seam band metric)
| transport | nose_breadth | nose_over_ipd | front y | band kappa jump / dihedral med / p95 / max |
|---|---|---|---|---|
| ray transport (be0b0933) | 23.84 | 0.385 | -104.4 | 0.095 / 7.01 / 96.37 / 179.9 |
| grad transport (f77f56af) | 11.03 | 0.178 | -98.6 | - |

Target was nose_breadth 36.77 and nose_over_ipd 0.593, band 0.048 / 5.45 / 30.84 / 84.0.
Both transports collapse the nose: it is narrower and shorter than the mass nose,
and the seam band is worse, not better.

## Debug of the transport direction (the one fix tried)
The ten largest vertex moves are 35.0 mm, which is the clamp value, with |cos|
between the move direction and the vertex normal of 0.3 to 0.9. A displacement
along the normal cannot have |cos| below 1, so those vertices are not moving
along their normal at all: they are vertices inside the nose volume moving
toward the nearest exit, which on this head is the back of the mass. The field
is being sampled in the interior and the transport is finding the wrong exit.

## The one fix, and why it did not save it
Restricting the displacement to vertices outside the mass (dl > 0.0) left the
result identical: nose_breadth 11.03, nose_over_ipd 0.178, front y -98.6. The
interior vertices were not the cause of the collapse. Per instruction, no
further iteration: the field nose is dropped here, nose_field.py stays in the
tree as a documented failure, and the mouth (head_masses.py) is the active work.

## Carry-forward, not fixed
scripts/pins.py refuses the push because scripts/check_face_csr.py crashes with
IndexError: index 308299 is out of bounds for axis 0 with size 303930 at line 103.
The first commit that hits this is 0a1e20cb (nose alar fix). expected_red.txt and
check_face_csr.py are not to be touched; the pin is red for the rest of this
branch until someone fixes the index.

## Instrument fault 7: the head cache ignored the bisection knobs (16:08)

What it was: `HM.head()`'s cache key named h, ears, ASYM, EARF and CRANIUM but not MSC_HEAD_OFF or MSC_NOSE_OFF, so setting a knob returned the unmodified mesh from cache.

How it was caught: a crease probe returned byte-identical tables for default, MSC_NOSE_OFF=crease and MSC_NOSE_OFF=all, and the third run returned in 275 ms, which is a cache load and not a build.

What it invalidates: every bisection through HM.head() that varied a knob. The cranium variants are sound (CRANIUM was in the key). scripts/test_nose_maxilla_g2.py does not read a knob at all, so the G2 result is unaffected. scripts/measure_flank_band.py and the MSC_HEAD_OFF / MSC_NOSE_OFF sweeps behind d1e3840e and 56dca002 are the ones to re-run before anything rests on them.

Fixed in 3027fc70; verified by default vs MSC_NOSE_OFF=masses, which now differ by 18 mm at the ala (y -106.05 -> -87.64 at x 12, z -18).

Second trap found in the same probe: `MSC_NOSE_OFF=all` is a no-op. The module tests for the specific tokens (masses, nostril, groove, crease, bridges) and never for 'all', so a run with =all silently measures the unmodified head. Not yet fixed.

## A form judged on clay is not judged (16:08)

The lid bulks pushed 12.5 mm forward looked like progress on the clay sheet - the ball's outline was gone and the eye read as a slot between two lid masses. The render lane shaded the same commit and it read as goggles: two tubes standing proud of the face, further forward than the brow. Clay has no specular and no colour, so a tube reads as a slot until it catches light. From here, any claim about how a form READS comes off a shaded frame; clay is for measuring and for locating surfaces only.

Reverted in 6fe39742.

## Ear numbers, for the run that builds it (16:08)

55-65 mm tall, 30-35 mm wide, ear plane about 20 degrees off the skull. Two runs: forms (helix rim, antihelix with crura, concha bowl, tragus, lobe), then the root blend and the angle. After the cranium, before the orbital rim sweep.

## The lid sheet: how to build it from mass primitives (plan, not yet built)

The lid has to be a curtain over the globe, not a ring round a hole. `head_masses` builds from ellipsoid fields fused by `mass1.fillet_fuse`, so the sheet is a set of concentric rings of small spheres at a constant distance from the globe CENTRE, one ring per angular step out from the margin:

- innermost ring = the margin. Stand-off 0.5 mm (centre at R + 2.3 with r 1.8 mm), so the margin is a near-sharp edge where the surface rolls under, not a tube.
- each ring further out steps the stand-off up (R + 0.5 -> R + 2.5 mm) and the sphere radius up, so the lid thickens from the margin back toward the orbital rim. That thickness gradient is what makes the margin read as an edge.
- the rings are not concentric circles. The margin curve is the existing one (canthus, caruncle, plica); the almond asymmetry comes from offsetting the rings' centre: the upper lid's high point sits about a third of the way from the inner corner, the outer corner is higher than the inner, the inner corner is sharper.
- the aperture is what is LEFT when the carve is applied, not the thing that is carved. Nothing inside the margin curve gets rings.
- the outermost ring has to tuck UNDER the brow mass and the cheek mass so the sheet has no terminating edge anywhere except at the margin. If a ring's outer boundary is visible, that is a new crease.
- the whole thing must sit BEHIND the brow ridge in y. The brow front is at y -84; anything on the lid in front of that reads as a goggle.

Judge every iteration on a shaded 400x400 frame, never clay. The 12.5 mm push looked like progress in clay and read as goggles in shade.

## What resolution the face can hold: h and the 1/h^3 cost (16:48)

The head is meshed at h = 1.6 mm. A feature needs about two cells to exist, so nothing sharper than roughly
1.6-2.5 mm can appear on this face - lid margin, vermilion border, nostril rim, lash line. At 800x800 across a
150 mm head one pixel is about 0.19 mm, so 2.5 mm is about 13 pixels: the mesh floor is visible at the size we
judge at.

What a 0.5 mm margin would cost. It needs h about 0.25 mm, six and a bit times finer. The cost is the field
grid, which scales as 1/h^3. The head's bounding box is about 0.15 x 0.20 x 0.22 m = 0.0066 m^3:

  h = 1.6 mm   0.0066 / (1.6e-3)^3  =  1.6 million cells
  h = 0.25 mm  0.0066 / (2.5e-4)^3  =  426 million cells   ->  260x

Build is about 100 s at h 1.6 mm, so order 7 hours at 0.25 mm, and the float32 field alone is about 1.7 GB
before meshing. A true 0.5 mm margin is therefore not available at this mesher, and the correct answer is a
carve: a rim cut is sharp to within one cell (1.6 mm) and costs nothing.

## The speckle is not the lid and not the eyeball (16:50)

Grey patches above and outboard of each eye. Three tests:
- outer lid rings stepped back 2.8 mm per ring: patches unmoved, opening shrank.
- four rings instead of six, stopping at the orbital rim: patches unmoved.
- the whole eyeball PARTS entry hidden: patches STILL there, same places.

So it is in the head mesh, not in the lid placement and not in the eyeball part. Next suspects: a sliver of the
lid sheet or the brow/temple junction poking through the surface, or a shading artefact at grazing incidence.
Do not keep changing the lid to chase it.

## The mesh floor is one limit, seen four ways (17:00)

At h = 1.6 mm nothing on this face can be sharper than about a cell and a half. The same limit showed up as:
- the lid margin: a carved rim measures 1.5 mm of planar front (one cell), a rolled rim about 2.5 mm;
- the mouth slit that punched a hole because a carve thinner than 2 cells cannot exist;
- the fillet_fuse refusal of carve rims under 2 cells (3.2 mm);
- the philtrum columns reading as beads until the chain was dense enough to be continuous.

So anything finer than about 1.5 mm is a mesh-resolution decision, not a modelling one. A 0.5 mm margin
needs h about 0.25 mm, which is 260x the field cells, order 7 hours and 1.7 GB - see the h entry above.

## Temple speckle: four tests, all negative (17:11)

Grey facets above and outboard of each eye, now obvious under the three-point rig. Ruled out, one variable at a
time, all on shaded 500x500 front frames with the same camera:

  1. lid sheet rings not built          MSC_NO_LID_SHEET=1     patches unchanged
  2. brow ridge not built               MSC_HEAD_OFF=brow      patches unchanged
  3. temple mass not built              MSC_HEAD_OFF=temple    patches unchanged
  4. eyeball PARTS entry hidden         (earlier)              patches unchanged
  5. one frontal light, no shadow       MSC_FLATLIGHT=1        patches still visible, fainter

Test 5 is the one that matters: a pure shading artefact would disappear under a single frontal light, and these
do not, so they are geometry - a facet or sliver in the fused head surface. Everything I have removed so far is
a candidate mass, so the next suspects are the CARVES rather than the masses: the aperture carve's rim, or the
mouth-corner hollow, leaving a sliver where the carve meets the surface. Bisect the carve list next, not the mass
list. All five switches are in the tree now so that bisect is cheap.

  6. aperture slot carve not applied  MSC_NO_EYE_CARVE=1    patches unchanged (eye closes to a mound, patches stay)

Six negatives now: lid sheet, brow, temple, eyeball part, flat light, aperture carve. So it is not a carve either,
at least not that one. The remaining suspects are the carves that run ACROSS the temple region - the vault width
profile and the zygomatic region carves - or a genuine facet in the fused surface where three masses meet with
fillet radii too small to blend at h 1.6 mm.

The location is the clue that has not been used yet: the band runs outboard of each eye and stops around x 40-46.
Bisect by the CARVE'S EXTENT next - change one carve's x range and see whether the band's outer end follows - or
turn the rim light off and watch whether the patches flip hard (a carve wall facet would) or barely move (a
surface sliver would not).

## The patches are not a seam and not the body: the renderer culls grazing triangles (17:30)

Two of the six negatives above were INERT. `MSC_NO_LID_SHEET` and `MSC_NO_EYE_CARVE` were read inside
`head_masses._head`, but the switches were not in either cache key, so both tests served a cached full mesh and
returned the same 578 px to the pixel. They proved nothing. Both are now module constants in `head_masses.py` and
both keys (head and skin_face) carry them; with the switches live, no-lid gives 417 px against 578, so the lid
sheet is a contributor and not the cause.

The body has no seam, and no hole of any kind:

    skin_face mesh   169,072 verts / 338,158 faces
    edges used once (boundary)                     0
    edges used three or more times (non-manifold)  0
    undirected edges whose two faces are wound the same way (inconsistent winding)  0

A closed, consistently wound mesh cannot show background through itself. So the magenta patches were never the
surface; they are pixels the renderer never filled. `render_parts` hands each part to `_pixel_resample` with
`tri_mask=_VIS[part]`, and `_VIS` is the per-triangle visibility mask built by `_demand_and_cover` from a coarse
z-buffer plus a slack term. A triangle that fails that test is dropped from the resample, so no sample lands on
its pixels, so the pixel keeps the background. Near a grazing edge the coarse depth and the fine depth differ by
more than the slack, and the triangles that lose are still the frontmost surface.

Measured at 800x800, ss 1, front and three-quarter, on this mesh, changing nothing but that mask:

    mask as shipped                        578 px / 21 patches   262 px / 6 patches
    mask dilated one face ring              38 px /  5 patches   -
    mask dilated two face rings              0 px              11 px / 1 patch
    mask dropped (budget 1.1 M)              0 px               0 px

Dilation costs nothing: the allocation stays at 422,315 points for the front view and the resampler does not
refuse. Dropping the mask needs 909,098 points, 2.15x, because it resamples every back-facing triangle too.
So the fix is in `core/shade1.py`, not in the body, and it belongs to the render lane: either dilate `vis[i]` by
two face rings before it becomes `tri_mask`, or widen the `slack` term in `_demand_and_cover`. I have not touched
`shade1.py`. The pictures in `sheet_seam_v1.png` were rendered with the two-ring dilation applied at runtime.

The lesson, again, and worse this time: a defect's colour was read as "the background, so a hole", and the hole
was then assumed to be in the body. The next question after "what colour is it" is "which stage wrote that
colour", and a mesh can be asked directly whether it is closed. That check takes a second and settles it.

## RULE: a bisect switch is not live until it has shown two different numbers (17:33)

A switch that does not change what it claims to change returns a result that looks exactly like evidence. Twice
today that produced a false negative and both times it was believed: the ring normalisation that scaled every
sample to a constant radius, so every aperture was a circle whatever the parameters said, and the two switches
that were read in `head_masses` but were not in its cache key, so the mesh came back unchanged and 578 px
matched 578 px to the pixel.

The rule, for every switch and every measurement, not just these: before a negative counts, prove the switch is
live by running it and showing two different numbers. `MSC_BG` proved itself the moment the patches turned
magenta. `MSC_NO_LID_SHEET` proved itself when 417 stopped being 578. A switch whose on and off give the same
reading has told you nothing about the thing you removed - only that you did not remove it.

Corollary for caches: every switch that changes the result belongs in EVERY cache key on the path, and a switch
missing from one key is invisible until someone compares two numbers that should have differed.

## Lips as masses (17:38)

Four features, each a volume, none of them a carve except the sulcus:

  lower lip crest          3.4 -> 4.5 mm radius (front 8 mm proud of the muzzle)
  lower lip corners        z +2.2 mm -> -2.2 mm (down), pull-back 8 -> 10 mm
  upper lip crest          3.2 -> 3.9 mm, lobes fall 2.4 mm into the corner, bow peaks 1.8 mm with a 1.6 mm dip
  lip tube fillet          4.0 -> 2.5 mm, so the seam where the two crests meet (upper bottom -56.9, lower top
                           -56.7 mm) is the union's own concave crease - the wet line - instead of a 4 mm blend
                           that is wider than the seam and fills it
  philtrum columns         front y now runs BACK as the column rises (-0.0946 + 0.0046 t, was -0.0946 - 0.0104 t)
                           and r tapers to nothing at both ends (1.2 + 1.0 sin pi t). The two beads on the lip were
                           the column tops standing 16 mm proud of the subnasale floor
  mentolabial sulcus       carve at z -73.5 mm, 26 x 8.4 mm, 3.8 mm fillet: a trough, which is the one thing a
                           carve can make, with the lip above it a mass so the two do not fight

Gates unchanged: mouth_over_nose 1.41, all nine PASS.

WHAT IS STILL WRONG, from the shaded frames:
  1. The upper lip is only 5 mm proud of the subnasale plane (front -93.5 against a floor at -88.5), so it reads as
     one continuous plane from the nose down to the wet line. No vermilion border, no bow. It needs to stand about
     8.5 mm proud, i.e. front -97 mm.
  2. The lower lip's border reads as a bright rim all the way round - a pad stuck on - because the tube's edge is a
     convex fillet everywhere. A border needs the surface to turn concave at the edge, which means the sulcus has to
     meet the lip's underside directly instead of standing 3 mm below it.
  3. The wet line is straight and runs the full width of the mouth. It should curve down at the corners.
  4. Three-quarter: the mouth reads as a plate, for the same reason as 1 - the upper lip has no depth of its own.

## Lips 2: the border is a step, not a shape (17:44)

The upper lip was 5 mm proud of the subnasale plane (front -93.5 against a floor at -88.5), which is why it read as one
continuous plane from the nose to the wet line: a border cannot be the edge of something that has no depth. Front is now
-97.0 mm and the skin above and below it is untouched, so the border is the step that is left between them. Measured on
the shaded front frame, with the pixel scale calibrated on the 62.0 mm interpupillary distance (0.2588 mm/px):

  commissure to commissure, 734b58d4      51.0 mm
  commissure to commissure, this commit   50.2 mm   (the constructed tube span did not change: +-29.5 mm before and after)
  wet line, corner drop below its centre  5.8 mm at 734b58d4, level (0.0) before it

So the mouth did not narrow, and the line already falls at the corners. My "the wet line should fall" was wrong, and the
10 mm pull-back cannot hold it up because it moves the corner in y, not z; the height of the line is set by the crest
radii and by the 2.2 / 2.4 mm z terms. The crest fall was left as it was.

Still wrong: the lower lip's border is a bright rim all the way round - a pad - because the tube's edge is convex
everywhere; the sulcus sits 3 mm below the lip's underside instead of meeting it, so the surface never turns concave at
the lip's edge. The philtrum's lower end still shows as a small bump at the top-left of the upper lip.

## +7 mm of mandible, and what it does not buy (17:56)

Moved a position, not made a form: the chin is 7 mm further forward and still a smooth curve from the lower lip into the
neck, because a chin is a mental protuberance, a labiomental sulcus above it and a jaw angle behind it, and none of those
is a translation. Fifth time today that the same lesson has arrived - lips, eye, temple, chin - so it goes in as the rule:
a mass placed is not a form made until the surface around it turns where the form ends.

  mandible body y        -36 -> -43 mm (7 mm forward), nothing else moved
  pogonion              -84.2 -> -91.6 mm, i.e. 10.8 -> 3.2 mm behind the lower lip (normal 3-4)
  upper lip             -97.0 -> -92.0 mm constructed, level with the subnasale at -95.3 measured
  lower lip             -95.0 -> -94.8 mm, 0.3 mm behind the upper lip
  philtrum columns      back 4.6 mm with the lip, or they become the most anterior thing on the face

Gates after the move: all nine PASS, mouth_over_nose 1.41 unchanged (the move is in y; every gate measures a width or a
height, which is exactly why none of them saw the muzzle).

## Pad and philtrum (18:00), and a gate that has stopped working

  mentolabial sulcus   top -69.3 -> -66.0 mm, which is the lower lip's own lower edge, and 7 mm further forward, so the
                       skin under the lip is behind the lip's edge by more than the 2.5 mm fillet and the join turns
                       inward instead of staying convex all the way round
  philtrum columns     lower ends start at z -49.5 mm instead of -46.0, inside the lip, so they are buried rather than
                       ending 3 mm above the lip's top edge at 1.2 mm radius

GATE: 8 of 9 PASS. mouth_over_nose returns nan, and it is an instrument failure of exactly the kind this log now has a
rule for. The detector asks, column by column, for a z that sits >= 1.2 mm behind the crest with a crest on both sides,
in the band z -72..-44. Two things broke it: the mentolabial sulcus I added in 734b58d4 sits inside that band and is the
deeper hollow, and the crease between the lips is now shallower than 1.2 mm because the two crests meet. Neither the band
nor the threshold has been changed, because changing a gate until it passes is how a gate stops meaning anything. The
independent measure is the rendered frame: commissure to commissure 50.2 mm calibrated on the 62.0 mm IPD, over a nose
breadth of 37.05 mm = 1.36, just under the 1.4-1.6 PREFERENCE band. That is a real number and it is low, and it is
recorded here as a value, not as a pass.

NOSE, PROFILE MEASURES (first time measured from the side):
  tip projection, subnasale to pronasale horizontally   19.26 mm   (Farkas adult male 18-20 mm: NORMAL)
  subnasale-to-tip line                                 30.3 deg from vertical, 59.7 from horizontal
  dorsum against the straight root-to-tip line          -5.3 mm behind it at z 17, +2.3 mm in front of it at z 4
The projection is not the fault. The fault is that the dorsum is not a line: it is scooped above and humped below, which
is what reads as an old man's nose. A clinical dorsum deviates under about 1.5 mm from the chord. The nasion landmark in
my measurement is not trustworthy yet - it lands on the band edge at z 32, which is the forehead - so the angle quoted
is the subnasale-to-tip line, not a nasion-to-tip chord.

## Mouth width, and three instruments that do not measure a mouth (18:08)

GEOMETRY: the lip tubes went from +-29.5 to +-31.4 mm a side and the corner hollow with them. The crest radii were not
touched, so the crease runs 1.9 mm further out each side before the fillet can no longer bridge the gap between the two
crests. Model, from the axes and radii: the gap between the upper crest's lower envelope and the lower crest's upper
envelope exceeds the 2.5 mm fillet at xn 0.87, so the line ends at x 27.3 mm = 54.6 mm across, against the 53.5 mm
target. The same model on the previous state gives 51.3 mm, and the frame measured 50.2 mm there, so the model is worth
1.1 mm. It is a model, not a measurement, and it is labelled as one.

DETECTOR: still red, and I could not fix it in this run. Three formulations, all wrong:
  1. slit >= 1.2 mm behind the crests in a z band - the original. It measures the deepest hollow in the band, which was
     the mouth until a sulcus was put in the band, and now returns nan.
  2. crease between the two crests, depth = p[crease] - min(crest). Runs away to the band edge: beyond the commissure the
     cheek's own concavity is 3.5-5 mm deep, deeper than the mouth's 0.8-1.2 mm, so the last x that passes is the edge.
  3. protrusion of the crease against the skin above and below it. The reference rows are themselves lip, so the sign
     comes out negative everywhere.
And the two image instruments disagree with each other on the same frame (45.3 mm against 73.0 mm), which is the proof
that neither is measuring the mouth. Gate stays red until there is an instrument that agrees with itself.

PAD: the bright band under the lower lip is not the sulcus. The sulcus is now 3.5 mm below it and the band is still
there, and it is not the under-fill light either - the band survives with that light removed (sheet, lower panel). It is
the convex join where the lower lip's tube meets the muzzle, narrowed by dropping the tube fillet from 2.5 to 1.5 mm and
not removed by it. A union of two masses has a convex join by construction; the fix is for the muzzle below the lip to sit
behind the lip's edge by more than the fillet, and that is a change to the muzzle, not to the lip.

## The lips are displacements, and the rim was the carve (18:14)

Both lips are now a displacement of the muzzle's own surface instead of tubes joined to it. Amplitude peaks on the crest
and falls to zero at the vermilion border, at the commissures and below, along the vertex normal, so there is no join
anywhere: the border is where the displacement reaches zero and its curvature is whatever the falloff makes it.

  lower lip   5.5 mm peak, crest z -61.2 mm falling 2.2 mm at the corners, sigma_z 3.8 mm, +-31.4 mm
  upper lip   4.8 mm peak, crest z -53.0 mm with the 1.8 mm bow, sigma_z 2.9 mm, +-31.1 mm (tighter, so the two swells
              do not merge across the mouth line)

THE RIM WAS THE CARVE, AND I HAD IT WRONG. With the lips as displacements the bright crescent under the lower lip was
still there, and it survived moving the sulcus down. Removing the mentolabial sulcus carve entirely removes it: the
sheet's lower panel is the same frame with only that carve gone. So the band was never the lip-to-muzzle join - it was
the sulcus's own convex rim, which a carve always has. Two conclusions, both worth keeping:

  1. My "it is not the sulcus" was wrong twice. The first test moved the sulcus 3.5 mm and the band stayed, which I read
     as the sulcus not being the cause; moving a rim does not remove a rim. The test that settles it is deleting, not
     moving.
  2. The primitive change was still right and is still needed: with the tube in place the lip had a convex join AND a
     carve rim, and removing either one alone left the other. Both had to go.

The sulcus is not rebuilt for now. The chin mass is already 10 mm behind the lip's front, so the hollow is the falloff of
the swelling, not a cut - and that is the only form of it that cannot have a rim.

## RULE: to prove something is not the cause, delete it; do not move it (18:16)

Moving a rim does not remove a rim. I moved the mentolabial sulcus 7 mm forward and 3.5 mm clear of the lip, the bright
band under the lip stayed, and I read that as evidence that the sulcus was not the cause. Deleting the carve removed the
band in one render. A moved fault looks exactly like an absent fault.

The second half of the lesson: with the tube in place the lip had TWO independent faults - a convex join where the tube
met the muzzle and a convex rim from the sulcus carve - and removing either one alone left the other visible. That is why
six passes looked like one stubborn fault. When a fault survives a fix that should have killed it, the next question is
not "why did the fix fail" but "is there a second fault".

## Dorsum: the curve is the input now (18:19)

First attempt was to move the two crested wedges onto the nasion-tip chord. It made both measures worse - tip projection
19.26 -> 22.7 mm, outside the Farkas band, and the deviation from the chord 5.3 -> 7.95 mm - which is the lip lesson
again: a curvature fault is not fixed by moving the masses that make the curve. Reverted.

The dorsum is now a chain of 13 spheres whose FRONT lies on the nasion-tip chord by construction, radius 4 mm at the root
to 9 mm at the tip, so the straight line is the input rather than something the union is asked to produce. The two crested
wedges are gone; the tip ball, the alae and the columella are untouched, so projection does not move.

  front y   z 30 -93.1   z 18 -100.8   z 6 -107.3   z -6 -114.0     (3.1-4.1 mm per 6 mm of height, i.e. straight)
  deviation from the nasion-tip chord     5.3 -> 2.63 mm, and what is left is at the tip, not on the dorsum
  tip projection                          19.26 -> 19.7 mm, inside Farkas 18-20
  nasion landmark fixed                   local max of the front profile between z 8 and 34 mm, not the band edge:
                                          nasion y -90.7 mm at z 30 mm

GATE: mouth_over_nose now returns 1.20 instead of nan, and 1.20 is WRONG - it is 44 mm, and the mouth is about 54. The
detector has found a slit in the middle of the mouth only. A wrong number that looks like a value is worse than nan, and
it is the same detector: it is still measuring the deepest hollow in a band. The model that was going to replace it was
derived for tube lips and the lips are displacements now, so the model has to be re-derived before it can be the
instrument. Gate stays red.

## Dorsum width, measured before and after (18:22)

Width of the ridge, taken as twice the largest |x| within 3 mm of the front line at that height:

  z (mm)     30 root   18 upper   0 middle   -8 lower   -14 tip
  before       12.0       11.1       12.4       14.5       14.3
  after        12.3       13.5       13.9       14.7       15.2
  front y     -94.0     -101.0     -111.6     -114.4     -114.8   (unchanged within 0.2 mm)

So the blade was not as narrow as it looked - the root was already 12.0 mm against a 12-15 target - and what read as a
blade was the CROSS-SECTION: a 4 mm half-round ridge at the root, whose sides fall away steeply, rather than a wide flat
dorsum. The chain now grows an extra 2.2 mm of radius through the middle (sin pi t), which widens the upper and middle
dorsum by 2.4 and 1.5 mm without touching the front line or the tip. Widening was done in x and z only; every front y
value is within 0.2 mm of where it was, so the straightness is intact.

## Philtrum as a falloff, and what the mandible is made of (18:26)

PHILTRUM: two chains of 2.2 mm spheres are under the mesh floor (1.6 mm cells, 2.5 mm clean roll), so they could only ever
read as bumps sitting on the surface. They are now two ridges in the surface itself, 1.6 mm proud, 8 mm apart, dying to
zero at the nose base, at the vermilion border and sideways (sin pi t taper x gaussian lateral). The lower lip's falloff
is also tighter, 3.8 -> 3.3 mm, so the valley between the two crests is a crease rather than a smooth dip.

WHAT THE MANDIBLE IS MADE OF, asked before building anything on it, as instructed:
  mandible body   one ellipsoid, (36, 50, 41) mm at y -43 mm, rotated -16 deg, fillet 0.026
  jaw angles      one ellipsoid a side, (11, 34, 22) mm at x +-31 mm, fillet 0.020
  masseter fill   one ellipsoid a side, (11, 30, 30) mm, fillet 0.030
  neck            mass1.column, a swept profile, fillet 0.030 into the head
  chin            NOTHING OF ITS OWN. The chin is the front of the mandible body ellipsoid.
So the answer to "will it fight me" is yes, and for a reason that is measurable: the blends between the mandible, the
masseter fill and the neck are 20-30 mm radii, and the jaw angle is only about 25 mm of turn. A fillet wider than the
form it is blending does not soften the form, it deletes it. There is no jawline because there is no edge left to be one.
The chin has no form because it is the end of an ellipsoid, which has no menton, no protuberance and no labiomental
sulcus. Both are the falloff problem again: the chin and the jaw angle have to be displacements of the mandible's own
surface, and the fillet between mandible and neck has to come down under about 8 mm before a jaw angle can exist at all.

## RULE: a fillet wider than the form it blends does not soften the form, it deletes it (18:28)

The mandible answered a question nobody had asked. Every blend on this head, with the form's own size beside it:

  cranium                 the base mass, fillet 0
  maxilla / midface       44 x 46 x 44 mm, fillet 30 mm          ok
  mandible body           36 x 50 x 41 mm, fillet 26 mm          ok in x, 1.6x its own half-depth in y
  jaw angle               11 x 34 x 22 mm, fillet 20 mm          1.8x its narrowest - DELETED
  brow ridge              depth 14 mm, fillet 22 mm             1.6x - DELETED as a ridge
  zygomatic               22 mm wide, fillet 32 mm               1.5x - DELETED as an edge
  buccal / masseter fill  11 x 30 x 30 mm, fillet 30 mm          2.7x - DELETED
  neck                    column, fillet 30 mm into the head     the jaw-to-throat turn - DELETED
  temple                  14 mm, fillet 12 mm                    0.86x - survives, barely
  ear helix               10-14 mm, fillet 4 mm                  ok
  ear antihelix           3.2 mm, fillet 3 mm                    0.94x - DELETED
  lid rings               1.8 mm, fillet 2 mm                     1.1x - deleted, and deliberately: the sheet is the lid
  forehead-to-crown plane carve  90 x 60 x 55 mm, fillet 30 mm   ok

Six blends on the cranium, the cheek, the jaw and the ear are wider than the form they are blending, and every one of them
is a feature that "does not read": the egg, the shelf, the missing cheekbone edge, the missing jaw, the blob ear. The
cranium is an egg because a 30 mm blend on the plane carve removes the plane change; the ear is a blob because its
antihelix is 3.2 mm under a 3 mm blend. This is one fault, not five.

## Jaw fillet: 8, 6, 4 mm (18:33)

`MSC_JAW_FILLET` drives the mandible body and both jaw-angle blends (26 and 20 mm before this). Rendered at 800x800, same rig,
`sheet_jaw_fillet.png`.

  8 mm  the angle is a bulge. The lower border rolls up into the ramus with no corner. Pillow jaw.
  6 mm  the angle reads: there is a corner where the jaw turns to the ramus, the lower border is an edge, and the cheek
        plane above it is separate. No crease above the border.
  4 mm  sharper angle, but a hard crease appears along the mandible's upper border and the masseter region steps out as a
        plane with a visible edge in the side view. The extra sharpness is bought by exposing the next fault up.

Read: 6 mm. The angle is present and nothing above it is stepped. What is still wrong at 6: the masseter/buccal fill is
still at 30 mm on an 11 mm form, so the jaw's upper border is still a pillow even with the angle correct - that is the next
one off the audit list, not a reason to move the jaw fillet further.

## RULE: the calibration test for a blend (18:43)

Find the number where the form appears, then go back one step, and prove the rejected step by showing the crease.
Run three times now, once per blend, and it has not missed:

  jaw     8 pillow / 6 corner / 4 crease on the mandible's upper border      -> 6
  brow    12 clean / 10 hard line at the lateral end / 8 crease with a step   -> 12
  dorsum  13-sphere chain: 5.3 -> 2.63 mm deviation, no crease at either end

The step back is not caution, it is the measurement: a blend that shows the form at N already has its crease at N-2, and the
crease is the next fault up wearing the current fault's clothes. A number chosen at the first appearance is always one step
into the fault.

Recorded as what came out right on this head: at jaw 6, brow 12 the lower third reads as a head - the jaw angle is present,
the lower border is an edge, and the turn into the ramus is a corner rather than a roll.

## Zygomatic 32 -> 20, buccal-masseter 30 -> 16 (18:52)

The zygomatic alone, 24 / 20 / 16 on a 22 x 28 x 18 mm mass:
  24 - cheek is one convex ball, no lower edge.
  20 - a faint lower edge appears; the form is present but the ball is unchanged in silhouette.
  16 - the edge is a line and the form is a lump with a border, not a plane with a turn. The cheek in profile is still a sphere.
So the zygomatic alone does not pass the test at any of the three: the number that shows a form is also the number that shows a lump.

The pair, zygomatic 20 with buccal-masseter 16 (from 30):
  The cheek flattens. In the three-quarter the cheekbone is a broad low form with a turn at its lower edge and a plane above it;
  in profile the mass is no longer a sphere and the hollow behind it starts to read. This is the first frame where the cheek is
  a plane rather than a ball.
What it costs: the buccal fill now shows its own lower edge as a line running down toward the jaw. That is the second ball
arriving next door - the fill is doing the work the mandible and the maxilla should do where they meet. Narrowing it further
tunes the edge; it does not remove the need. It goes on the field list with the brow and the zygomatic.

## Antihelix and the neck (18:58)

Antihelix at 2.5 mm (from 3, the mesh floor is 2.5): it does not read. Side by side at 800x800 the ear is the same piece of dough at both
numbers - no Y ridge, no crus, only the concha bowl faintly. A 3.2 mm ridge under a 3 mm blend at the mesh floor has nowhere to
exist: the fillet is as wide as the form, so the form is the blend. THE EAR NEEDS A FIELD, not a number. It goes on the field list
with the brow, the zygomatic and the buccal fill.

Neck into the throat at 16 mm (from 30): the jaw-to-throat turn is back. At 30 the underside of the mandible ran into the neck as
one long slope with no submandibular line; at 16 there is a line under the jaw, the throat is a separate surface, and the shadow
under the jaw lands where it should. 16 mm on a neck column 35 mm across is the number; the test that found it was the same one.

## For tomorrow: the zygomatic's POSITION is in question, not only its blend

At zygomatic 20 with the buccal at 16 the three-quarter is right and the front is gaunt - a shelf with a shadowed hollow under it
rather than a broad slope. A form that reads correct from the three-quarter and hollow from the front is in the wrong place, not
the wrong radius: too far forward or too far lateral. The field version has to answer where the zygomatic sits on the maxilla
before it answers how wide the falloff is.

## The same rule, sixth hat (19:00)

A falloff that dies inside the form it is shaping is a mass with a softer edge - the chin's lateral death at 19.5 mm inside a 40 mm
chin made a bright pad with a rim, not a chin. The border of a displacement must land where the surface already turns.

## A section that never changes is a primitive, not a body part (19:35)

Measured on the built mesh, at every 10 mm band from the jaw to the chest: the neck's breadth is 97.98 mm at z -70, at z -100, at z -160, at
z -190. It does not change by a tenth of a millimetre over 120 mm of height. That is not a neck with a bad radius, it is a column of constant
section pushed up into a jaw.

The cranium is the same fault in a different shape: 150.1 mm at z 40-60, 147.1 at 60-80, 133.4 at 80-100, a smooth ellipsoid with no turn in it
anywhere. No temporal line, no occipital, no mastoid, no plane change.

The rule: a body part's section CHANGES along its length. A neck flares into the trapezius and narrows under the jaw; a skull turns at the
temporal line and again at the occipital; a jaw's section at the angle is not its section at the chin. A form whose section is the same at both
ends is a primitive wearing a name, and no fillet, radius or blend can fix it, because the thing that is missing is variation, not smoothness.

This predicts where the remaining faults are: the neck (measured, 0.0 mm of change over 120 mm), the cranium (no turn from brow to occiput), and
anything else on the head whose cross-section is identical at both ends. It is the same shape of error as the blend rule - a form whose only
distinction from its neighbour is the falloff - and it belongs beside it.

## The ear's POSITION, measured before any bowl (19:38)

References, all on the same built mesh, head depth taken glabella (-92 mm) to occiput (+102 mm) = 194 mm:

  ear leading edge (tragus front)     y  -7.2 mm   = 44% of head depth from the glabella
  ear trailing edge                   y +24.0 mm   = 60%
  jaw angle rear pole (mandible)      y +30.0 mm
  outer canthus                       y -73 mm, x 43.5 mm
  ear top                             z +28 mm   (brow ridge centre z 30, top 43)
  ear bottom                          z -45 mm   (nose base / subnasale z -45)

So the vertical placement is already right by the stated test - top at the brow, bottom at the nose base - and the ear-to-canthus distance (66 mm)
is right too. The fault is the ear against the BACK of the head: the pinna's front edge sits at 44% of the head's depth, and a real ear's front edge
sits at 60-62%. The head behind the ear is 78 mm deep where it should be about 45. That is the whole of "too far forward", and it is a translation,
not a shape.

Ear size, same measurement: 73 mm tall (z 28 to -45) and 28 mm front-to-back. A male ear is 60-65 x 30-35. So it is 8-13 mm too tall and 2-7 mm
too narrow - which is the bowl step, after the position.

## The ear's bowl: two constructions tried, both fail, and why (19:29)

The ear after the position move is a flat leaf: 73 mm tall, 28 mm deep, 10 mm standing proud of the skull. It has a rim and a shallow dimple.
A bowl needs a WALL around a FLOOR, and the ear has no floor because the plate it is carved into is only 10 mm proud of the skull.

Attempt A - one deep concha: a single carve 26 x 38 mm, cutting from x 77 out, 8 mm into the plate, plus a shallower rear bowl, plus the ear
shortened at the lobe to 63 mm tall. Result: the carve eats the rim's outer face, and because the carve's own fillet rolls 3.5 mm on each side of
an 18 mm wide depression, what is left is a dish. The ear reads as a pillow with a dent. The rim is gone, and a bowl with no rim is a dent.

Attempt B - the helix as a rolled bead, added back after the carve: three posts along the ear's top, back and back-low edge, 3.8 mm beads with a
3.0 mm blend, so the concha sits between a rolled helix outside and the antihelix inside. Result: the beads read as BEADS. Three lumps stuck on the
outside of the ear, each with its own edge, because a post is a displacement of the surface it sits on and a bead has no length.

The reason both fail is not the numbers, it is the construction. The ear's OUTLINE is three overlapping ellipsoids, so its silhouette is a blob;
an ear's silhouette is a spiral, with the helix starting at the tragus, running up over the top, down the back and into the lobe. No carve can put
a spiral outline on a blob, and no post can make a rolled edge out of three beads. The fillet is again as wide as the form: 3.5 mm of blend around
an 11 mm depression is the depression.

So the ear goes on the FIELD LIST with the brow, the zygomatic, the buccal fill and the antihelix - and it goes there as one item, not four: the
pinna needs a swept surface of its own (an outline curve plus a rim roll plus a bowl), not another ellipsoid and not another carve. The position
move stands and is committed (10c8246b); the shape waits for the field.

## The chin: it had no mass of its own, and its border was the mandible's own edge (19:35)

Two tests, one build each, both at 800x800 ss1 front and profile.

TEST 1 - the mandible's superellipse exponent, 2.6 -> 2.2 (MSC_JAW_POWER). Hypothesis: the "flat-bottomed pad with a hard border" is the
superellipse's own edge. Result: the border softens and the pad stays, and the jaw angle and the masseter region change with it. A change that
moves the jaw to soften the chin is not the chin. Reverted.

TEST 2 - a mental protuberance with a mass of its own: an ellipsoid 34 x 32 x 30 mm at y -80, z -72, fillet 14 mm (MSC_CHIN_FILET). This is the
whole finding written down: until now the chin WAS the front of the mandible body, so its border could only ever be the superellipse's edge, and a
displacement cannot change a base form's edge. With a mass standing on the mandible, the border of the chin is the border of the MASS, and at a
14 mm fillet it lands where the mandible already turns under to the submandibular surface. Result: the pad's rim is gone from the front, the chin
is a rounded form that turns into the jaw at the sides, and in profile the under-chin turn is smooth instead of a corner. Depth was not touched:
the boss adds 3 mm at the pogonion and the rest is blend.

## The neck: width and section in one pass (19:40)

Measured before: 97.98 mm at every band from z -70 to z -190, a constant section, the column.

After (MSC_NECK_HW 56, MSC_NECK_HD 54, and the section now runs as a table from under the jaw to the base of the visible neck):

  z band        breadth    change
  -70..-60      116.76      -
  -80..-70      117.46      +0.69
  -90..-80      118.12      +0.66
  -100..-90     118.78      +0.66
  -110..-100    119.55      +0.77
  -120..-110    120.22      +0.66
  -140..-130    121.54      +1.32
  -160..-150    122.97      +1.43
  -170..-160    123.64      +0.66

The section changes now, and the width is in band: 117 under the jaw against bigonial 108.8 (the neck SHOULD be wider than the jaw at the
mandible's angle - the sternocleidomastoids are), and 124 at the base before the shoulder flare.

The first attempt at this was wrong and is worth recording: I drove the taper off the existing t variable, which is the SHOULDER blend and is 0
across the whole visible neck, so the build came out 111.98 mm at every band - a wider column, still a column. The band table caught it in one
line, which is the argument for the table: it does not care what the code intended.

What is still wrong, and it is the parent's point about the border: this is a TAPERED TUBE. The section changes, but the neck is still one
swept primitive, so its border where it meets the jaw is the tube's border and its border at the base is the tube's end. A neck is the
sternocleidomastoids as masses, a trapezius as a mass, and a mastoid process at the top. The taper is the right measurement and the wrong
construction, and it is the same sentence as the chin: a form's border is the border of what it is built out of.

## The cranium as it stands, measured, for the occipital and the temporal line (19:42)

Baseline before any of that work, cranium only (the z 20-40 band is excluded: the ears sit in it and make it 168.5 across, which is the ear
measurement, not the skull):

  z band       breadth    depth (y front..back)
  40..60        150.09     187.0  (-85.0 .. 102.0)
  60..80        147.09     178.1  (-77.8 .. 100.3)
  80..100       133.41     160.2  (-67.6 ..  92.6)
  100..120      100.77     127.5  (-53.4 ..  74.1)

Breadth falls 150 -> 101 and depth 187 -> 128 over 60 mm of height with no inflection anywhere: every band is the same ellipse scaled, which is
the egg stated as a table. What a skull has and this does not: a parietal boss (a local maximum of breadth at z 70-90, then a fall), a temporal
line running from the lateral orbital rim up and back across the frontal and parietal, a squamous temporal that is flatter than the vault above
it, and an occipital that TURNS - a plane change at the lambdoid, not a continuation of the curve.

The test for each, in the same form as the ear's iris test: the temporal line must be visible as a shadow edge in the three-quarter at ss2 with
the key light where the rig puts it, and the occipital must make the back of the head meet the neck at an angle rather than a tangent.

## The facial thirds rule, and the one it replaces (19:42)

RULE, with its basis: the facial thirds are trichion to glabella, glabella to subnasale, subnasale to menton, and they are equal. Within the lower
third, subnasale to stomion is about ONE THIRD and stomion to menton about TWO THIRDS. This is the standard cephalometric reading.

THIS REPLACES an earlier instruction that had it the other way round (two thirds above the mouth, one third below). The earlier version was
backwards and is withdrawn. Nobody should read the old one later; build to the one in this entry.

Measured on this head against the rule:

  lower third (subnasale -45.0 to menton -106.2)     61.2 mm
  subnasale -> stomion                                9.5 mm   (target ~20.4)
  stomion -> menton                                  51.7 mm   (target ~40.8)
  ratio                                              0.16 : 0.84

And the upper lip is COMPRESSED, not only misplaced. Measured separately on the midline profile:

  subnasale -45.0 -> upper vermilion border -51.5    6.5 mm   (target 13-15 for the philtrum alone)
  vermilion border -51.5 -> stomion -55.0            3.5 mm   (target 7-8 for the upper lip's height)

So moving the mouth down 11 mm is necessary and not sufficient: the philtrum is 6.5 mm where it should be 13-15, and the upper lip is 3.5 mm
where it should be 7-8. The muzzle itself has to gain height between the subnasale and the stomion, or the mouth arrives at the right ratio with
no philtrum above it.

## The muzzle: the position is solved, the form is not (01:00)

Four builds, each rendered at 800x800 ss2 front and profile and measured on the midline. Numbers, then the finding.

  build                              subnasale->stomion  stomion->menton  philtrum  upper lip
  target                                    20.4              40.8          13-15      7-8
  base c4c2270c                              9.5              51.7            6.5      3.5
  T1  mouth complex down 10.3 mm            21.0              40.2           17.0      4.0
  T2  + upper lip crest +2.8 mm, sz 4.2    21.0              40.2           13.0      8.0
  T3  + chin boss -72 -> -86                (T2 held)
  T4  + premaxilla mass 38x26x30, fillet 12 (T2 held)

T2 hits all four targets to the millimetre and it looks WORSE than the baseline. The lips read as a flat wide band: they are swells of the
surface, and at the right height that surface is the flat front of the mandible and the maxilla's lower face, so a 5 mm Gaussian is a plate
with no crest line. T3 fixes the crowding under the mouth and makes the chin a ball on the jaw's front. T4 gives the muzzle a raised platform
with a PANEL EDGE down each cheek where the premaxilla's own border dies on the maxilla - rule 3, on the mass I added to fix rule 3.

So: the mouth's POSITION is a tuning job and it is solved (T2's numbers). The mouth's FORM is a rule-3 rebuild. A lip is a rolled body with a
crest line, a vermilion border and a corner that turns into the cheek; a displacement of the alveolar face can only inherit that face's border.
The mouth's form goes on the field list with the ear, the brow, the zygomatic, the buccal fill and the neck's masses - and it goes with the
premaxilla, because the two are the same rebuild.

Nothing from this section is committed. The tree stays at c4c2270c; the four builds are in the sheet and the diff is kept outside the repo.

## THE LIP'S REQUIRED POSITION - a specification, not a build (01:00)

These numbers are the spec for any lip, whatever it is built out of. They were hit by build T2 and T2 is retired because its FORM failed, not
its position. Measured from c4c2270c, on the midline, 0.5 mm steps:

  subnasale -> stomion        20.4 mm   (one third of the lower third)
  stomion -> menton           40.8 mm   (two thirds of the lower third)
  philtrum (subnasale -> upper vermilion border)   13-15 mm
  upper lip (vermilion border -> stomion)           7-8 mm
  the mouth complex moves DOWN 10.3 mm from c4c2270c (upper lip crest +2.8 mm on top of that, vertical sigma 4.2 mm)

The swell is RETIRED as a way of making a lip. It can hit these numbers - T2 did, exactly - and the form it makes is a plate, because a
displacement of the alveolar face inherits that face's border. A lip is a rolled body: a crest line, a vermilion border, and a corner that
turns into the cheek. Its edge has to land on an anatomical boundary (the vermilion border, the corner, the nose-lip junction), never on a
fade in the middle of the cheek - and any mass it sits on has the same obligation (T4's premaxilla died in the open and read as a panel).

## The chin pogonion, and a tool that made the search possible (01:45)

**CORRECTION (01:52). The chin boss was NOT dead, and the first version of this section said it was.** Measured by turning it off: with the boss off the midline is -93.8, -92.3, -88.2, -80.3 at z -66/-78/-86/-94; with it on it is -99.29, -98.77, -94.26, -83.74. It added 5.5, 6.5, 6.1 and 3.4 mm. So it was live, and what it did was add nearly the SAME amount along the whole profile, which translates the surface instead of shaping it, with its 14 mm blend spreading that translation up into the sulcus rather than down at the pogonion.

**Two different failures, two different tests.** (1) A mass that adds less than its own radius to the surface is not a form; it is a deleted mass still in the source (119 of 449 tonight). (2) A mass that adds the same amount everywhere is not a form either; it is a move, which is the T3 finding in a new form. Only a mass whose addition VARIES along the surface shapes it.

**The probe.** A full build is 110-120 s on this box and does not fit inside one shell call, so parameter searches were being run one build at a time. Patch `mass1.fillet_fuse` to capture the `fields`/`radii` list and return a dummy mesh, then the same union can be evaluated directly at any point: 0.3 s per parameter set instead of 120 s. Front surface at the midline is found by bisection on y. Everything below is that probe; the mesh is only needed for the picture.

Midline frontmost y in mm, z from -48 to -108 at 1 mm:

| z | tip b8839c42 | chin (0,-86,-88) r 17/12/15 blend 12 | change |
|---|---|---|---|
| -66 | -99.29 | -94.34 | +4.95 (back) |
| -78 | -98.77 | -98.40 | +0.37 |
| -86 | -94.26 | -99.09 | -4.83 (forward) |
| -94 | -83.74 | -97.37 | -13.63 |
| -100 | -69.91 | -93.38 | -23.47 |

The tip receded monotonically: 5.0 mm of recession from z -66 to -86, then a plunge. The new curve's most forward point is z -86/-88 and it recedes both ways from there: 4.8 mm back to the sulcus at -66, 5.7 mm back to the menton at -100. The menton filling by 23.5 mm at z -100 is the same fault seen lower: the buried boss left the whole under-chin empty.

**The frame says ball, not chin, and the frame wins.** In three-quarter and profile the mass reads as a sphere hung on the front of the jaw, with its own silhouette and a crease around it. The probe measures the MIDLINE and cannot see a lateral border, so a correct midline curve and a ball are the same reading to it. This is the same failure as the lip, the ear and the brow: the numbers are right where they are measured and the border is wrong where they are not. Not committed.

**Mass audit (the same test applied to every mass in the face).** For each mass, remove it from the union and measure the largest displacement it leaves at the surface. 119 of 449 masses add less than 0.05 mm; 191 add less than 0.5 mm.
- Three concentric chains of spheres around each eye (radii 3.3, 3.8, 4.3 mm at y -73 to -76, ~24 spheres each) add 0.00 mm. They are inside the lid and shape nothing.
- A chain across the brow at y -73 mm adds 0.00 mm.
- The lip roll (b8839c42, 23 spheres a lip) adds 0.26-1.65 mm on the upper (mean 0.50) and 0.37-2.32 mm on the lower (mean 0.84). The "roll" is a half-millimetre bulge, which is why it reads as two sausages laid on the face: it has no crest of its own to be a roll of.

**Rule.** A mass that adds less than its own radius to the surface is not a form; it is a mass in the source that the surface never meets. Audit before tuning.

## The lip as a tapered tube: a form at the wrong size, and a step is not a border (01:52)

One tapered capsule chain a lip (`mass1.tube` with a radius per point, commit e8f04b46), crest placed on the face's own evaluated front surface (the union so far, bisected at 29 points along each crest), radius falling to zero at the corners.

Measured at the crest, upper lip: adds 2.3 mm at x 0, 2.1 at x 8, 1.7 at x 16, 0.0 at x 21. Lower: 2.7, 2.7, 1.9, 0.0. The committed roll added a mean of 0.50 mm (upper) and 0.84 (lower), so this is the first lip that is a form rather than a bulge, and the cut-off cylinders at the corners are gone.

Two builds: radii 2.4/2.8 half-width 21 with the crest ON the surface (stands 2.3-2.7 mm proud), then 1.7/2.1 half-width 19 with the crest 0.4 mm behind it (stands ~1.3 mm). Both still read as two pads laid on the face. The subtler one is quieter and still a pad.

**A STEP IS NOT A BORDER.** The join was sharp (fillet 0), on the reasoning that a zero-radius join is a curvature discontinuity and therefore the vermilion border. It is a discontinuity, and it renders as a STEP: in profile the upper lip steps out of the muzzle with a hard rim. A cylinder meeting a nearly flat muzzle at a shallow angle can only STOP at the surface, it cannot TURN it, and a border is a turn.
**DESIGN REQUIREMENT FOR THE CREASE OPERATOR, from this frame:** it cannot be "the fillet radius goes to zero along a path". It has to control the surface's CURVATURE along the path, so the surface turns at the join instead of ending on it. A zero-radius join looks like the right answer on paper and this frame is the evidence that it is not.

## THE LID MARGIN, AS ONE CREASE ON THE APERTURE LOOP (h 1.7)

**The loop is built, not found.** The mesh cannot give the margin: 0 boundary edges and 0 boundary verts, and the
dihedral search near each eye returns 105-128 edges over 40 deg spread over 29 x 27 x 17 mm with a 1310 mm "loop" -
noise. So `lid_loop()` takes the curve where the eye-slot ellipsoid (radii 13/32/5 mm, 6 deg pitch) crosses the
SKIN, and the skin is the union of the masses BEFORE the carve (J). Front is -y: u=0 is air, u=+1 is solid, one
crossing per azimuth, bisected. Measured, both sides: aperture 25.56 x 10.16 / 25.56 x 10.18 mm, loop 63.1 / 61.9
mm, centre (31.0, -82.7, 20.5) and (-31.0, -82.9, 20.5) mm, u 0.125-0.225 / 0.125-0.175. That is the number
Crets asked for: the margin runs on a 25.6 x 10.2 mm closed ellipse 63 mm around, at y -82.7 mm, 20.5 mm above the
mouth plane's origin.

**Two instrument faults found on the way, both fixed, both in crease_field.py.**
1. SEAT-BY-NEAREST-VERTEX IS WRONG AT A HOLE. A control point 1.7 mm outside the aperture rim is nearer the tunnel
   wall than the skin, so seating dragged the curve into the hole: a 25.6 x 10.2 mm loop came back 29.3 x 13.6 mm
   with single-point jumps of 5.4 mm, and the tube axis wandered with it. `crease(..., normals=)` now takes the
   true surface normal (grad U of the mass union), and the curve and its normals are resampled on ONE parameter
   (`_resample_pair`); resampling normals on their own arclength gave 3 samples against the curve's 43.
2. THE DEPTH IS THE CONTRACT. With the axis on the true normal, the canthi still curve toward the axis faster than
   the tube radius, and the raw cut reached 2.31 mm for a 0.70 mm groove. The cut is now capped at D. The rim
   (where cut reaches 0, rho = r) is untouched, so capping changes the interior, not the border.

**The groove.** Width 3.4 mm, depth 0.70 mm, centreline 1.7 mm outside the rim = W/2, so the groove's INNER RIM
lands on the aperture edge and the surface turns there. One operator, one loop, per eye, closed. 373 of 144,087
verts move; the deepest vertex moves exactly 0.700 mm.

**What it does and does not do.** Dihedral within 16 mm of each eye, edges over 50 deg: 35 -> 43 (side +1) and
40 -> 45 (side -1); over 60 deg: 19 -> 30 and 13 -> 28. So the turn is real but mostly 40-60 deg, under the 50.1
deg floor the border measurement set for the lid margin on a real head. In the 800 px ss1 front frame 872 pixels
change by more than 12/255, all inside the eye band (x 236-564, y 296-376); the three-quarter frame changes 292
pixels with a maximum of 32/255. The margin lands as a groove on the outer half of the aperture and at the outer
canthus it reads as a diagonal scratch. The upper lid edge is unchanged in the frame: a 3.4 mm groove on a 1.7 mm
mesh is two cells, and the surface above the aperture is a lid MASS, so a groove beside it does not turn it.

**And the reason a crease cannot finish this job.** The aperture is a window cut through a wall with the ball
behind it, not a lid resting on a ball: the sclera shows all the way round the iris, which means the margin sits
millimetres off the globe. A groove along the rim cannot close that gap. The lid has to become a mass that wraps
the ball, and then the crease is the border of that mass. That is the next item, not this one.

## THE BORDER TARGET IS A TURN RATE, AND THE MESH CANNOT HOLD IT (03:26)

Crets sent a real scan (309 x 243 x 236 mm, median edge 0.421 mm) and the turning rate is the border metric: normal
change in degrees per millimetre, per-vertex max over incident edges. p50 14.4, p90 57.8, p99 188.6, p99.5 278.0.
A real border is a turn of about 200 deg/mm, so at h the turn has to happen inside about one cell.

MEASURED ON A FLAT PLATE, h 0.2 mm, 20 x 20 mm, same metric, four crease settings:
  D 0.70 mm  W 3.40 mm  ->  p50 0  p90 14  p99 76  max 163 deg/mm      a groove, not a border
  D 0.40 mm  W 1.60 mm  ->  p50 0  p90  0  p99 92  max 186 deg/mm
  D 0.30 mm  W 0.90 mm  ->  p50 0  p90  0  p99 135 max 234 deg/mm     the target
  D 0.25 mm  W 0.70 mm  ->  p50 0  p90  0  p99 172 max 295 deg/mm
So the operator reaches border scale, but only at W 0.7-0.9 mm, which is a fold a fifth the width of the 3.4 mm
groove. Defaults are now D 0.30 mm, W 0.90 mm, centreline 0.45 mm outside the rim (= W/2, so the inner rim lands
on the aperture edge).

MEASURED ON THE HEAD at h 1.7 mm, the same call: 35 of 144,087 verts move, 0.300 mm maximum, and the turn rate
within 16 mm of each eye does not change - before p99 58 / max 125, after p99 58 / max 125 (side +1), 63 / 120
both sides -1. A 0.9 mm fold is half a cell at h 1.7, so the margin cannot exist at this tessellation whatever the
knob. The wall is h, not the operator: h has to be 0.4 mm or less, which is 18x the verts of the 144k build and
this box cannot mesh it (110 s at 144k).
The wider variant stays on record as the only version that changes the frame: D 0.70 / W 3.40 moved 373 verts,
changed 872 px in the 800 px front frame, and reads as a diagonal scratch at the outer canthus, not a margin.

## THE LID IS A MASS ON THE BALL, AND WHY A CARVE ALONE CANNOT MAKE IT (03:29)

Measured on the committed build (h 1.7): eyeball R 12.5 mm at (+-31.0, -73.0, 20.5), cornea apex y -87.0, lid loop
at y -82.7 / -82.9. Distance from each rim point to the ball surface: min -2.26 mm, mean +1.07, max +4.45 (side +1);
min -1.57, mean +1.27, max +4.45 (side -1). The globe stands 4.34 mm PROUD of the opening. So the aperture edge
floats up to 4.4 mm off the ball at the canthi and buries 2.3 mm into it at the top and bottom. A lid margin is the
one curve on a face that lies ON the globe, so this opening is a hole in a wall, not a lid.

THE SHAPE CONSTRAINT, worked out before touching the code. The fissure is 25.56 x 10.16 mm on a 25 mm ball. A curve
that wide cannot lie on that sphere except as a LENS: the canthi are at the equator (half-width 12.78 against
R 12.5, so just past it, where the height is zero) and the centre is 5.08 mm tall, which is 11.4 mm forward of the
equator plane. That is geometrically consistent - a lens, not an ellipse floating in front of the ball - and it is
why a carve cannot make it: the eye slot is a 13 x 32 x 5 mm tube through the skin, so its rim is wherever the SKIN
happens to be, and the skin is 1 to 4.4 mm off the ball.

THE CONSTRUCTION THAT FOLLOWS: the lid has to be a ROLL ON THE SPHERE - a tube of radius about 1.2 mm whose
centreline is the fissure curve at radius R + clearance, fused to the skin - and then the slot carve cuts its inner
half, so the edge that survives is the intersection of the roll with the ball's sphere and the gap is the clearance,
everywhere. mass1.tube already does tapered capsule chains (it is what the lip tube used), so no new primitive is
needed. Two things to measure before committing: the rim-to-ball gap (want 0 +- 0.2 mm all the way round, measured
by the same probe as above) and the number of head verts inside the ball (the reason the slot's y half-axis went
from 20 to 32 mm was 6,130 of 24,933 verts buried at h 0.4; that count must stay at 0).

## THE LID ROLL: IT REACHES THE BALL, AND IT TEARS AT h 1.7 (03:33, FAILED, OFF BY DEFAULT)

Built as described above: a capsule chain of radius 1.2 mm whose centreline is the fissure lens at radius R + 0.2 mm,
fused to the skin at 1.2 mm of fillet, with the eye slot cutting its inner half. MSC_LIDROLL=1, default 0, so the
committed face is unchanged.

WHAT IT FIXED. Distance from the fissure curve to the nearest surface vertex, and that vertex's distance to the ball:
  before: min -2.26  mean +1.07  max +4.45 (side +1);  min -1.57  mean +1.27  max +4.45 (side -1)
  after:  min -1.33  mean -0.11  max +1.07 (side +1);  min -1.54  mean -0.11  max +0.62 (side -1)
The mean goes from +1.07 / +1.27 mm off the ball to -0.11 mm, i.e. the margin now sits ON the sphere, and the spread
drops from 6.7 mm to 2.4 mm. The construction is right.

WHAT IT BROKE, and why it is not committed as the face. 459 (side +1) and 418 (side -1) head verts end up INSIDE the
ball, and the 800 px frame shows the upper lid torn: a serrated notch with speckled holes above the iris. The roll is
1.2 mm = 0.7 cells at h 1.7, and the slot (26 x 10 mm, half-axes 13 and 5.0) is NARROWER than the lens at its top
and bottom (5.08), so the slot does not cut the roll's inner half cleanly there - it eats through it in patches. Two
fixes to try next, in this order: widen the slot's z half-axis to 5.3 mm so it cuts the roll everywhere, and raise the
roll radius to 2.5 mm (1.5 cells) so the mesh can hold it. If neither reads at h 1.7, the lid mass is the SECOND
piece of evidence that h is the wall, not the operator.

## THE WALL IS THE GRID, AND HERE IS ITS PRICE ON THIS BOX (03:36)

Crets's question is ultra quality at ultra speed. The three symptoms - a border under one cell cannot exist, a feature
under one cell gets eaten in patches, every look costs a full mesh - are one cause: the field is SAMPLED into a grid
and everything downstream is a property of the grid. Measured, on this box, 1 CPU, numpy, the committed union of 451
masses:

FIELD THROUGHPUT. 100,000 points through the whole union: 4.83 s = 20,711 evaluations/s. Cost is linear in the field
count, measured at 100k points: 1 field 0.010 s (10.4M/s), 5 fields 0.047 s (2.1M/s), 20 fields 0.211 s (473k/s),
100 fields 1.050 s (95k/s), 451 fields 4.454 s (22.5k/s).

DIRECT RAY EVALUATION AT 800 x 800 = 640,000 rays, no mesh, no point cache, the whole union every step:
   32 steps/ray  20.5 M evaluations  912 s  (15.2 min)
   64 steps/ray  41.0 M evaluations 1824 s  (30.4 min)
  128 steps/ray  81.9 M evaluations 3648 s  (60.8 min)
So a naive ray march of the full union is 15 to 61 minutes a view against 4 s a view today. It is not the answer by
itself. The same table per field count says what IS: a per-ray cull to 10-20 fields brings a view to 20-43 s at 32
steps and 40-86 s at 64 - and then the border has no h at all, because it is evaluated where the ray is.

AN ANALYTIC CREASE IS FREE. A 40-capsule distance-to-curve term (the crease as a term in the field, not a displacement
in a mesh) costs 0.266 s per 100,000 points, 5.8% of one union evaluation; throughput 20,644 vs 21,845 evaluations/s.
So a border carried in the field is exact at any resolution and costs nothing. The mesh path cannot use that: it
samples the field, so the crease is quantised by h whatever it costs. That is the whole difference.

## THE CULL WORKS AND THE TRACER LIES: WHAT IS MEASURED SO FAR (03:50)

scripts/raymarch_boxes.py, raymarch_rayfields.py, raymarch_trace.py, raymarch_shade.py. 800 x 800, the committed
union of 451 masses, no mesh, no point cache, same camera as scenes/skin_face.py.

THE CULL, MEASURED. Per-field bounding boxes from a 44^3 sample of each field (3.7 s). Slab test of 640,000 camera
rays against all 451 boxes: fields a ray can reach - median 1, mean 2.95, p10 0, p90 8, p99 14, max 20; 73.9% of
rays hit at least one box. So the cull leaves about THREE fields per ray instead of 451, which is the whole
argument: the cost is the field count, and a ray only ever sees the handful of masses in front of it.

TIMING AT 800 x 800, one view: ray->field lists 35.8 s; march 58.7 s at mean 18.3 steps (max step 3 mm, 60-step
cap, 39,400 rays hit the cap); normals by central differences 2.2 s. Total 97 s for one field-only view, no build.
With the analytic crease term (56 capsules on the lid loop) the march alone went 18.3 -> 53.0 s in the earlier
no-bisection run, i.e. the crease costs about 3x the march and the full crease frame did not fit a 120 s call.

WHAT IS WRONG WITH THE FRAME, so nobody mistakes it for the head. The image is NOT the committed face: it shows
flat panels across the cheeks and temples whose edges are axis-aligned in the image, i.e. BOX FACES being shaded as
surfaces, and the head reads far coarser than the mesh render. Two faults found, neither fixed:
1. THE BOXES ARE SAMPLED, NOT ANALYTIC. A 44^3 grid is 7.9 mm, so any mass thinner than a cell gets a degenerate or
   wrong box and drops out of the cull entirely. The boxes must come from the primitive parameters (centre, radii,
   tube polyline), which means mass1.E has to expose them.
2. FALSE HITS AT BOX ENTRY. Starting each ray 6 mm before its first box entry changed the hit count by 0.2%
   (331,879 -> 331,075), so the panels are not the start position. Next test: colour the frame by the step index and
   by |d| at the hit, which will show whether the hit is a box face or a fillet_union of a partial subset being
   negative where the true union is positive (a partial union ADDS material in creases, so it can read inside).
3. The 451-field Python loop costs about 1.1 s per step and dominates the march; an inverted index would cut it.

Honest status: the cull's numbers are the finding and they are good; the tracer is not yet producing a frame that
can be shown as the head. Do not present the current PNG as the committed face.

## WHERE THE TURNING IS MISSING, BY REGION (03:53)

Per-vertex max turn rate in deg/mm on the committed head (scripts/turnrate_regions.py), same metric as the scan:

  region          verts    p50    p90    max
  upper lip         442   11.5   32.6  121.6
  nose             2343    7.2   27.6  161.4
  chin              698    4.6   30.4  170.6
  brow              770    4.4   17.1  145.7
  cheek +1          622    3.8   14.0   31.2
  forehead          377    2.3    4.3    9.2
  cranium          5491    2.1    3.5    8.3
  whole head     144087    1.2    6.6  170.6

THE CORRECTION THIS MAKES TO MY OWN CLAIM. The scan's median is 14.4 deg/mm. Our FEATURE regions are at 4 to 11, i.e.
1.3x to 3.5x short, not 13x. The 13x gap in the whole-head median is an AREA effect: our head is mostly cranium (2.1)
and forehead (2.3), and a real head's area is mostly face and features. So "each mass is a flat blob" is wrong as
stated; the true statement is that the large smooth areas carry almost no turning (2.1 to 3.8 deg/mm) and the
features are within a factor of three. The cheek, at 3.8 with a p90 of 14, is the flattest area Crets is looking at.

THE CURVATURE TEST, defined for the next run. Take the cheek mass, add a curvature term (a ripple of amplitude A and
wavelength L as a field term), rebuild, and measure this table's cheek row before and after. Claim to test: p50 on the
cheek goes from 3.8 to about 10 deg/mm with no change at any join. A at 0.35 mm and L at 5 mm gives a turn of roughly
2*atan(2*pi*A/L)/L = 2*atan(0.44)/5 = 9.4 deg/mm, which is the number to aim at; at h 1.7 a 5 mm ripple is 2.9 cells,
so it is representable and the test is honest on the existing path.

## 03:58 THE CURVATURE TEST, ONE MASS (canary): the field carries it, the mesh does not

The question the parent set at 03:51: take one mass, give it a curvature term, measure the turn rate across it before
and after, and see whether the median goes from about 1 to about 10 deg/mm without touching any join. One build on
tip 0b3e1c26, no tracer, no mesh change other than the rebuild. Env-gated (`MSC_CURV=1`, A `MSC_CURV_A` default
0.35 mm, L `MSC_CURV_L` default 5.0 mm), default rebuild untouched.

WHAT WAS BUILT. The buccal fill mass (the flat area under the cheekbone, the worst-shaped region at 3.8 deg/mm) had a
sinusoid added to its own distance field: `_curv(f, cz, L, A)` returns `f(P) + A*sin(2*pi*(z-cz)/L)`, with bmin/bmax
widened by A so the analytic box stays a bound. That is a curvature carried by the FIELD, inside one mass, with every
join in the head untouched.

MEASURED, same metric as the region table (per-vertex max over incident edges, deg/mm), h 1.7, 144,104 verts (+17
against the committed 144,087), build 115.8 s against 108.8 s default:

  region        before p50 / p90   after p50 / p90
  buccal +1        2.1 / 7.1          4.4 / 11.1      <- the mass the term was applied to
  cheek +1         3.8 / 14.0         4.2 / 14.0      <- the region the published table uses (front-lateral, mostly other masses)
  whole head       1.2 / 6.6          1.2 / 7.2

So: the mass's own median doubled, 2.1 -> 4.4. Not 10.

WHY IT STOPPED AT 4.4, and this is the finding. The term itself is worth more than that: for A 0.35 mm, L 5 mm the
slope-based turn is 2*atan(2*pi*A/L)/L = 9.5 deg/mm and the crest curvature A*(2*pi/L)^2 = 0.553 /mm = 31.7 deg/mm, so
the FIELD asks for 9.5 to 31.7 and the MESH delivers 4.4. The amplitude is 0.35 mm against 1.7 mm cells: 0.2 cells.
The mesher cannot hold a 0.7 mm peak-to-peak wave, and it smooths most of it away - the same wall as the lid fold,
reached from a different direction. Only 17 verts were added in the whole head.

WHAT THAT MEANS. A curvature term is a property of the field and can be applied to every mass by one rule. Whether the
MESH can show it is a separate question with a separate answer: at h 1.7 the answer is no for anything smaller than
about one cell of displacement. The whole-head p50 will not reach 14.4 deg/mm by adding terms at h 1.7, because a real
head's median turn implies a curvature radius of about 4 mm and 1.7 mm cells cannot represent a 4 mm radius form
reliably. That is evidence for the resolution decision, not a failure of the operator.

## 04:01 THE WHOLE-HEAD TERM, AND THE BUILD CAP

`MSC_CURV_ALL=1` adds ONE curvature term to the finished union (`mass1.fillet_fuse(..., term=)`, a new optional
argument; `term=None` is the old behaviour, so the default rebuild is untouched). It is one term per field evaluation
instead of one per mass: 451 field evals on 200k points cost 1.11 s plain and 3.62 s with a per-mass ripple, so a
per-mass version of the whole head is 3.25x the field time and roughly 300 s, while one term on the union is about 2
percent.

MEASURED, and it is a hard limit on this box: the whole-head build with the term was killed at the 119 s call cap. The
default build is 108.8 s, the cheek variant 115.8 s, so the term plus mesher variance goes past 120 s. Detached builds
do not survive either - `setsid nohup` returns "detached child processes were terminated after bash returned". So on
this box a build longer than one call cannot be run at all, and any h finer than the current one will be far past the
cap. That is the third independent piece of evidence for the resolution decision and the first one that is about the
machine rather than the surface.

## 04:06 THE RESUMABLE BUILD ALREADY EXISTED; IT WAS NOT WIRED IN

Parent order at 04:03: stop squeezing under the call cap, build a mesh that checkpoints and resumes across calls. It is
already in the tree. `core/slab1.py: mesh_extract_slabs(..., workdir=...)` writes each slab's chunk (merge keys, vertex
positions, faces in chunk-local index space) as the slab finishes and READS a chunk that is already there instead of
recomputing it, and it carries a plan identity (`plan.json`: h, coarse, pad, slabs, axis, bounds, a hash of the owned
cell list) that REFUSES a workdir belonging to another plan rather than stitching it. `mass1.fillet_fuse` already
passes `slabs=` and `workdir=` through to it.

What was missing was one line in `scenes/head_masses.py`: it passed `slabs` but never a workdir, so every build was
all-or-nothing. Now it passes `workdir` from `MSC_SLABDIR` when set; `MSC_SLABS` still defaults to 1, so the default
rebuild is untouched and byte-identical.

MEASURED on the whole-head global-term build at h 1.7, 10 slabs, killed at the 119 s cap: slabs 0, 1 and 2 completed
and were written (139 KB, 670 KB, 938 KB), so about 40 s a slab and about 400 s for the whole head in four calls, with
a kill costing one slab rather than the build. Slabs do not make the build faster - the cost is field evaluation and
every slab still evaluates its own cells - they make it RESUMABLE, which is the thing that was asked for. It also makes
the price of resolution measurable rather than extrapolated: halving h multiplies the slab count by about eight.

## 04:24 THE WHOLE-HEAD TERM: p50 1.2 -> 6.4, AND WHY THAT NUMBER IS NOT THE ANSWER

The build finished through the resumable path: 10 slabs, stitched with "no field evaluated" in 3.9 s, 148,767 verts
against the committed 144,087 (+4,680, 3.2%). One global term on the finished union (MSC_CURV_ALL, A 0.35 mm, L 5 mm,
a crossed sinusoid in x and z).

  region          committed p50/p90   with the term p50/p90
  brow               4.4 / 17.1          8.2 / 28.8
  cheek +1           3.8 / 14.0          9.5 / 23.7
  nose               7.2 / 27.6         10.2 / 40.8
  upper lip         11.5 / 32.6         17.3 / 52.0
  chin               4.6 / 30.4          9.3 / 41.0
  forehead           2.3 / 4.3          11.9 / 40.6
  cranium            2.1 / 3.5           7.6 / 19.7
  WHOLE HEAD         1.2 / 6.6           6.4 / 21.7

So one term, applied once, moves the whole-head median by 5.3x, from 1.2 to 6.4 against the scan's 16.0 at the same
1.7 mm ruler. Two things follow, and the second matters more.

FIRST, A CORRECTION TO MY OWN 03:58 INFERENCE. I said the mesh at h 1.7 cannot represent mm-scale curvature and that
no operator would move the median toward 14.4. Measured, that is too strong: h 1.7 holds a 5 mm-wavelength term and
delivers 6.4 deg/mm, where the term's own crest curvature is 31.7 deg/mm - about 20% of the term, but enough for a 5x
move. The per-mass cheek ripple failed for its own reasons (one mass of 451, 0.35 mm on a small area, and a phase that
happened to sit where the mass was already turning), not because the instrument refuses curvature at this cell size.

SECOND, AND THIS IS THE REAL RESULT: the frame shows a fine dimple texture over the whole head, not a face. Every join
that was there before is still there - the cheek plane's edge, the zygomatic patch, the lip tubes - and the surface
between them now ripples at 5 mm because a periodic term is a TEXTURE, not form. The turn-rate median rose because the
surface got corrugated. So the median turn rate is not a sufficient criterion: a corduroy head passes it. Any criterion
that replaces it has to distinguish curvature that belongs to a form from curvature that repeats, which means a
companion number - the autocorrelation of the turn rate at the term's own wavelength, or the ratio of turning inside
masses to turning at their joins - before the p50 is quoted as progress again.

Commits: 84fae864 (slab workdir wired through), plus this one (the cache key no longer depends on how the mesh was
built, and scenes/head_from_cache.py renders a stated cache so a frame can be reproduced without a build).

## 04:25 A COMPANION NUMBER, BECAUSE THE MEDIAN CAN BE GAMED: THE CORRELATION LENGTH OF THE TURN RATE

`scripts/turnrate_spectrum.py` computes the spatial autocorrelation of the per-vertex turn rate against the distance
between vertices. A surface whose turning repeats at a small fixed scale loses correlation almost immediately; a
surface whose turning belongs to large forms keeps it. Measured on the two heads:

  distance mm     committed (p50 1.2)     global term (p50 6.4)
  0 - 1               +0.898                  +0.940
  1 - 2               +0.813                  +0.626
  2 - 3               +0.725                  +0.377
  3 - 4               +0.700                  +0.408
  4 - 5               +0.671                  +0.307
  5 - 6               +0.660                  +0.375
  8 - 9               +0.638                  +0.319
  10 - 11             +0.649                  +0.325

The committed head keeps 0.64 at 11 mm: its turning is a large-scale property (a few flat regions and their joins).
The corduroy head is down to 0.31 by 4 mm: its turning is a 2 mm property. So the pair of numbers - level AND
correlation length - separates the two surfaces that the median alone calls a 5x improvement. A face should read a high
level with a correlation length of order 5 to 15 mm: form at anatomical scale, not a ripple at 2 mm and not a plateau
that never decays. The scan's correlation length is the missing reference and it needs the scan arrays, which are not
on this box.

## 04:26 THE JOIN RATIO, BUILT AND MEASURED - AND IT DOES NOT CATCH THE CORDUROY EITHER

`scripts/join_ratio.py`: captures the 451 mass fields (they are h-independent, so they are captured by a coarse build
that raises on the rim gate after the capture), evaluates every mass's own |field| on the vertices of a stated mesh, and
calls a vertex AT A JOIN when a SECOND mass's boundary lies within 2 mm of it. Then the share of the surface's total
turning that happens at those vertices.

  committed head (p50 1.2): joins are 2.4% of the surface and carry 10.7% of all turning;
                            median turn inside a mass 1.1 deg/mm, at a join 9.0 deg/mm
  corduroy head  (p50 6.4): joins are 2.3% of the surface and carry 3.9% of all turning;
                            median turn inside a mass 6.3 deg/mm, at a join 12.0 deg/mm

The join ratio does what it was built to do as a description - it says where the turning is - but it does NOT separate
the two heads in the direction that was expected. The corduroy's inside median rises 5.7x while its join median rises
only 1.3x, so the join SHARE falls from 10.7% to 3.9%. Read alone, that reads as "becoming one surface", and it is the
opposite of the truth. The reason is arithmetic: the joins are 2.3% of the surface, so a term that adds turning
everywhere is always dominated by the interior.

WHAT DOES SEPARATE THEM is the correlation length (04:25): the committed head holds 0.64 of its turn-rate correlation at
11 mm, the corduroy is down to 0.31 by 4 mm. So the criterion needs all three, and any one of them alone can be passed
by a texture:
  level        whole-head p50, the thing being raised
  where        turn share at joins, which must not collapse
  whether      correlation length, which must stay of anatomical scale (5 to 15 mm), not 2 mm

## 04:29 THE FORM TERM AS A RULE: PARAMETERS MEASURED OFF THE HEAD, NOT TYPED

The parent's condition on the landmark term: every parameter must come from the head's own measured geometry, and the
term must be built as the shape the primitive will take - a list of (position, amplitude, width) applied by one loop.
`scenes/head_masses.py: form_terms(V)` derives that list from the mesh; nothing in it is a value chosen by eye for this
head. Amplitudes are 1.2% of the chin-to-crown height, widths 9% of the face width, signs are anatomy (brow, cheekbones,
chin and menton are swells; the nasion and the temples are hollows).

THREE ATTEMPTS, because the first two measured the neck instead of the face, and the numbers say so:
  attempt 1, bands from the mesh's own z range: brow reported at y -114.8 mm, z -12.0 (that is the nose tip), nasion at
    x -163.7, symphysis at z -284.1 (that is the neck). Cause: the mesh carries the neck to z -310 mm, so 0.6 H of the
    whole range is still the face's middle.
  attempt 2, the face as the front 30 mm of the mesh: brow 0.4 / -88.8 / 34.9 and nasion -7.5 / -84.9 / 10.1 are right,
    but the symphysis landed at y -112.3, z -29.7, which is the nose, because the "lower" band was a fraction of a height
    the neck had stretched.
  attempt 3, anchored on the EYE LINE (a landmark this head already carries as a number) with anatomical offsets:
    brow ridge     0.4 / -94.4 /  28.8   A +2.60  sg 10.4   frontmost midline 8-30 mm above the eye line
    nasion dip   -15.0 / -80.9 /  13.5   A -2.60  sg  8.3   least-forward midline, 12 mm below to 8 mm above
    zygomatic +1  56.5 / -75.9 /  20.3   A +2.60  sg 10.4   widest front vertex, 30 mm below to 8 mm above
    zygomatic -1 -59.2 / -75.9 /  20.3   A +2.60  sg 10.4
    symphysis      0.4 / -111.5 / -71.2  A +2.60  sg 10.4   frontmost midline 0-30 mm above the lowest front vertex
    menton         0.4 / -74.9 / -97.9   A +1.56  sg  7.3   lowest front vertex within 20 mm of the symphysis
    temple +1     50.7 / -75.2 /  33.2   A -1.56  sg 10.4   widest front vertex 12-45 mm above the eye line
    temple -1    -53.4 / -75.2 /  33.1   A -1.56  sg 10.4

STILL WRONG IN TWO PLACES, and the reason is a fact about this head rather than about the rule: the "symphysis" lands at
y -111.5, z -71.2, which is the LOWER LIP, because on this head the lip stands further forward than the chin does - so
"frontmost in the chin band" measures the lip. And the "zygomatic" lands at z +20.3, near the eye line rather than the
cheekbone, because the widest point of the front 40 mm is the temporal region, not the malar. Both are fixable by
measuring the chin from the mandible's own surface and the malar from a narrower depth band; both are left as they are
until the next run, because a term placed on the lip would be a term placed by accident.

## 04:29 A FOURTH ATTEMPT THAT FAILED, AND WHY IT IS RECORDED

The cleanest possible rule would need no offsets at all: the midline profile y(z) of the face has forward peaks and
recesses in anatomical order - menton, chin, lower lip, upper lip, subnasale, nose tip, nasion, brow ridge - so the
landmarks could be read off its extrema. Tried it: peak detection with a 1.5 mm prominence on a 1 mm midline grid
returned every landmark between z -8 and -25 mm at y -114 mm, which is the nose tip four times over. The profile over
this head is not clean enough at 1 mm for prominence-based detection (the lips are the most forward feature and the chin
sits behind them), so the extrema approach needs a profile taken along the surface's own arc length rather than a z
grid before it can work. Reverted to the eye-line-anchored version (e8bf33b5), which produced a table with six of eight
landmarks anatomically plausible. Recorded so the next run does not spend the same fifteen minutes on it.

## 04:29 THE LANDMARK RULE, CORRECTED: ALL EIGHT NOW PLAUSIBLE, NONE TYPED FOR THIS HEAD

Two bands were wrong for a measured reason, and both fixes are proportions of the chin-to-eye height rather than values
picked by eye:

  symphysis   was the LOWER LIP (y -111.5, z -71.2) because this head's lip protrudes past its chin. Now the frontmost
              midline vertex in the bottom 18% of the chin-to-eye height: 5.5 / -105.6 / -76.6.
  zygomatic   was the TEMPORAL region (z +20.3, above the eye line) because it took the widest point of the whole front
              band. Now the widest front vertex in the lower half of the eye-to-chin height: +52.2 / -74.9 / +7.6 and
              -55.4 / -75.5 / +8.6.

Full table, amplitude 1.2% of the chin-to-crown height, width 9% of the face width:
  brow ridge    0.4 /  -94.4 /  28.8  +2.60     frontmost midline, 8-30 mm above the eye line
  nasion dip  -15.0 /  -80.9 /  13.5  -2.60     least-forward midline, 12 mm below to 8 mm above
  zygomatic  +-52.2 / -74.9 /  +7.6  +2.60     widest front vertex, lower half of the eye-to-chin height
  zygomatic  -55.4 /  -75.5 /  +8.6  +2.60
  symphysis     5.5 / -105.6 / -76.6  +2.60     frontmost midline, bottom 18% of the chin-to-eye height
  menton        0.4 /  -74.9 / -97.9  +1.56     lowest front vertex within 20 mm of the symphysis
  temple      +-51.0 / -75.2 / +33.2  -1.56     widest front vertex, 12-45 mm above the eye line

The nasion's x is -15.0 mm because the midline strip is +-15 mm and the least-forward vertex in it sits at the strip's
edge; the recess is narrow, so the position is right in z and slightly left in x. Noted rather than tuned.

## 04:31 TWO FAULTS FOUND BY RUNNING IT, BOTH OF THE KIND THAT WOULD HAVE LIED QUIETLY

1. THE FORM TERM HAD NO PARAMETERS AT BUILD TIME. `form_terms(V)` measures the landmarks on a mesh, and the term is
   applied to a field that exists before that mesh does, so `_FORM_CACHE[0]` was None and the term raised. Fixed by
   deriving the terms from the TERM-FREE build of the same head first (it is cached, so it costs a load), with a
   `_DERIVING` flag to stop the recursion.

2. SLAB CHUNKS WERE REUSED ACROSS DIFFERENT FIELDS. slab1's plan identity carries the grid - h, coarse, pad, slabs,
   axis, bounds - and not the field, so five chunks built at 04:25 with a TYPED-IN landmark table were stitched straight
   into a build of the MEASURED table at 04:29: same grid, different surface, no error. That is the exact failure the
   plan gate was written to prevent, one level up from where it looks. Fixed by putting a hash of the term's own
   parameters in the workdir path, so a different term cannot see another term's chunks. The stale directory is kept at
   /tmp/slab_form_stale_typed_term rather than deleted.

## 04:36 A THIRD FAULT, AND THE WORST OF THE THREE: THE TERM-FREE BUILD WAS SAVING ITSELF UNDER THE TERM'S KEY

Deriving the form term's parameters needs the term-free build of the same head. That build was made by calling `head()`
from inside `_head()`, so it computed the SAME cache key as the term build (the key names the term but not "this is the
derivation build") and wrote the TERM-FREE mesh to it. Any run killed between that write and the end of the term build
leaves a cache that claims to be the form head and is the committed head. Measured: `HM.head()` with MSC_FORM=1 returned
144,087 verts in 0.1 s, which is the committed head's vertex count, from a file named for the form build.

Fixed by putting `_DERIVING` in the cache key, so the derivation build has its own cache (and is reused on later runs,
which is the point). Both poisoned caches were deleted rather than trusted. This is the third fault tonight that would
have failed silently rather than loudly, and all three came from the same shape: a cache key that names what you changed
and not how the thing was made.

## 04:41 THE FORM TERM MEASURED: IT IS REAL IN THE FIELD AND INVISIBLE IN THE FRAME, AND THAT IS THE ANSWER

Built through the resumable path (10 slabs, four calls), 144,193 verts against 144,087. Cache
/tmp/head_cache_5bd55f4f.npz. The term is the measured eight-landmark table, amplitudes 1.2% of the chin-to-crown
height (2.6 mm), widths 9% of the face width (10.4 mm).

THE THREE NUMBERS, quoted together as agreed:
                     committed      corduroy      form term
  whole-head p50        1.2           6.4            1.2
  turn share at joins   10.7%         3.9%          11.0%
  correlation           0.64 @11mm    0.31 @4mm      0.66 @5mm
  max turn rate         170.6         474.9          338.9

So the form term behaves like FORM and not like a texture: the join share holds (11.0% against 10.7%, where the corduroy
collapsed to 3.9%) and the correlation stays anatomical (0.66 at 5 mm, where the corduroy fell to 0.31 at 4 mm). The tail
of the distribution doubles, 170.6 to 338.9: the swells create real local turning. The median does not move at all.

WHAT IT ACTUALLY DISPLACED, measured by the front surface's y at eight points, before -> after, mm:
  zygomatic +x  -3.31    temple +x  +2.82 (inward)    menton  -3.17
  brow midline  -0.93    nasion     -0.25             symphysis +0.02
  cheek mid      0.00    cranium     0.00
The symphysis term moved nothing: it is placed at y -105.6, which is the LIP's front, so it pushes the lip and not the
chin, even though its z (-76.6) is the chin's height. The landmark rule needs the chin measured in y as well as z.

AND THE FRAME IS VISUALLY UNCHANGED at 800 px three-quarter. That is the finding, and it answers the parent's binary
question: form at anatomical scale does NOT show at h 1.7 - but not because the cells are too coarse. The displacement is
there (3.3 mm at the malar) and the mesh carries it; it is invisible because the surface it is added to is wrong by an
order of magnitude more. A 3 mm swell on a flat cheek plate whose own boundary is 10-20 mm off cannot read as a
cheekbone. The base form is the binding constraint, not the resolution, and the primitive is the thing that changes the
base form.

## 04:43 THE PROFILE FRAME, AND THE NUMBER THE THREE-QUARTER VIEW WAS HIDING

`MSC_VIEW=o_side` (near-orthographic side, 800 px, same rig): /downloads/msc/profile_committed_new.png. The profile
shows at a glance what the three-quarter could not: the lips stand 16.0 mm forward of the chin (midline front surface
y -111.47 mm at z -70, -95.48 mm at z -85, -84.35 mm at z -95), the cheek is a flat plate with a hard edge, the forehead
is a flat slope with no brow ridge above it, and the ear is a small tube. Those are profile facts, and they are the
defects the primitive has to remove.

SYMPHYSIS FIXED: the band is the bottom 10% of the chin-to-eye height, not 18% (18% still caught the lip's underside).
The landmark is now 0.35 / -93.97 / -86.31, which sits on the chin's own front (the surface there is y -95.48).

Y-BLINDNESS, asked and answered: only the symphysis was affected. The brow ridge and the nasion are also chosen by their
y, but they are midline surface points, so their y IS the surface. The zygomatic and the temple are chosen by max |x| and
the menton by min z, so none of them can be fooled by a feature that protrudes in front of the band they live in.

## 04:55 THE PRIMITIVE, FIRST BUILD: THE RULE IS ONE RULE BUT IT IS THE WRONG UNITS

MSC_PRIM=1 gives every mass the two shape terms from its OWN radii: the axis is its longest radius, the perpendicular
direction it bends along is its second-longest, prof k 0.35 (a 35% taper along the axis) and bend amplitude 0.6 of its
smallest radius. One rule, no table, no per-mass tuning. Built through the resumable path (10 slabs), 148,204 verts.

THE THREE NUMBERS:
                     committed     corduroy     form term    PRIMITIVE
  whole-head p50        1.2          6.4           1.2          1.2
  turn share at joins   10.7%        3.9%         11.0%        15.8%
  correlation           0.64@11      0.31@4        0.66@5       0.70@4-6
  max turn rate         170.6        474.9         338.9        349.9
  p90                   6.6         21.7           6.6          8.3
Region p50, committed -> primitive: brow 4.4 -> 7.7, chin 4.6 -> 8.9, cheek 3.8 -> 6.1, upper lip 11.5 -> 16.3,
nose 7.2 -> 6.9, forehead 2.3 -> 2.6, cranium 2.1 -> 1.7, buccal 2.1 -> 2.6.

WHAT THE FRAMES SHOW, and they disagree with each other in a useful way. Three-quarter: the flat cheek plate is gone, the
cheek is a curved surface and the plate's hard boundary has softened; that is the first time a change has addressed
Crets's actual complaint. Profile: the cranium has become BOXY with a flat facet across the top and hard corners at the
occiput, and the ear reads broken. So the same rule that fixed the cheek damaged the vault.

WHY, and it is a units error rather than a tuning error: the taper is a FRACTION of each mass's own axis, so on the
cranium (70 mm radius) 35% is a 25 mm change and on a 5 mm mass it is 1.7 mm. A form term should be a fixed DISTANCE at
the surface, not a fraction of the primitive: k = d / r_axis with d about 3 mm gives the cranium 4% and a 5 mm mass 60%.
That is the next build, and it is one line.

## 04:57 THE RULE, THIRD FORM: min(distance, fraction) - AND THE PRIM PARAMETERS NOW KEY THE CHUNKS

Parent's addition at 04:55, taken as given: a pure fixed distance wrecks the small masses (3 mm on a 5 mm mass is 60%),
and the ear is a compound of small masses, which is why it broke. So the taper distance is min(PRIM_D 3 mm,
PRIM_FRAC 0.18 * the mass's own axis) and the bend is min(PRIM_DB 2 mm, 0.18 * axis): a 70 mm cranium gets the fixed
distance, a 5 mm mass gets 0.9 mm, and nothing is asked to deform by more than a fifth of its own size.

AND A FAULT CAUGHT BEFORE IT BIT: the chunk signature covered the FORM and CURV terms but not the PRIM parameters, so the
three slabs built at 04:55 with the uncapped rule would have been stitched silently into a build of the capped one. The
signature now covers PRIM_D, PRIM_DB and PRIM_FRAC, and the uncapped directory is deleted rather than left to be found
later. That is the fourth fault of the night in the same family: a key that names some of the inputs.

## 05:06 RULE v3 (CAPPED) MEASURED: SAFE AND NEARLY INERT, SO THE USEFUL SETTING IS BETWEEN v1 AND v3

  rule                                   verts     p50   joins   join band   corr      p90    max
  committed                              144,087   1.2   10.7%    2.2%      0.64@11   6.6    170.6
  v1  35% of axis, uncapped              148,204   1.2   15.8%    4.0%      0.70@4-6  8.3    349.9
  v3  min(3 mm, 18% of axis)             144,346   1.2   11.5%    2.7%      0.67@5-6  6.8    254.5

Region p50 committed -> v3: brow 4.4 -> 4.5, chin 4.6 -> 4.7, cheek 3.8 -> 3.9, upper lip 11.5 -> 13.7, nose 7.2 -> 6.9,
forehead 2.3 -> 2.4, cranium 2.1 -> 2.1.

The frames say the same thing the numbers do: v3's three-quarter view is the committed head with the cheek plate back, and
its ear and vault are intact. v1 removed the cheek plate and broke the vault and the ear. The effect that fixed the cheek
was the over-strong taper, so the useful setting is between them: v4 tests PRIM_FRAC 0.25 with PRIM_D 4 mm, with the ear
and the vault facet as the acceptance test. If 0.25 boxes the vault, the next rule is a taper scaled by the DISTANCE FROM
THE JOIN rather than by the mass's own size, which is a different rule and should be tested rather than argued.

## 05:07 THE FOURTH NUMBER, MEASURED RETROSPECTIVELY ON THREE CACHES: IT DOES NOT TRACK THE WIN EITHER

`scripts/curv_step.py`: the owning mass of each vertex is the one whose |field| is nearest zero there; an edge whose two
endpoints have different owners crosses a join. The STEP is |rate_a - rate_b| across such an edge - a flat plate meeting
a wall has a large step, a blend a small one - and the gradient column is the same difference per mm, over all edges.

  head         verts    crossing edges   STEP median   p90     p99     max    gradient p90
  committed   144,087   2.7% of edges      2.00      16.44   58.08   159.7      1.90
  v1 (35%)    148,204   3.2%               2.23      18.64   75.11   277.8      2.29
  v3 (capped) 144,346   2.7%               2.12      18.89   61.83   172.7      1.94

So the step does NOT fall on v1 - it RISES, by every column. By this measure v1 made the joins worse, which is the
opposite of what the eye said about the cheek. The step therefore does not register the win either, and the honest
reading is that v1's improvement was not at a join at all: bending every mass gave the CHEEK ITSELF curvature, and that
is exactly what the region table already showed - cheek p50 3.8 -> 6.1, brow 4.4 -> 7.7, chin 4.6 -> 8.9 on v1.

WHICH CORRECTS THE PREMISE OF THE QUESTION: the criterion did register the win, in the region rows, and the row that was
quoted as the headline was the whole-head p50, which cannot see it because 88% of the head is cranium and forehead where
nothing changed. So the fourth number is worth keeping as a join-discontinuity measure - it is the direct numeric form of
"hard edges" - but the fix to the reporting is not another number, it is quoting the region rows rather than the
whole-head p50.

## 05:09 THE FACE-MASK p50: ONE NUMBER, AND IT SEPARATES THE HEADS THE WAY THE EYE DOES

`scripts/face_mask.py`. The whole-head p50 is 88% cranium and forehead, so it cannot see a face improve - and Crets has
explicitly rejected a region-by-region table. The mask is the front of the head from the brow ridge down to the menton,
out to 1.2x the zygomatic half-width, every bound taken from form_terms()'s own measured landmarks, so it is a rule and
not a rectangle drawn by hand. It covers 14-15% of the surface.

  head                 FACE p50   FACE p90   whole-head p50
  committed              3.3        17.9          1.2
  v1 (35%, uncapped)     4.4        21.9          1.2     <- the build whose cheek the eye says improved
  v3 (min(3 mm, 18%))    3.4        19.0          1.2

So the face mask ranks them the way the frames do: v1 +33% over committed, v3 +3%. It is one number, it is a whole-face
claim, and it does not ask Crets to read a table of body parts. This is the headline from now on, with the four
whole-head numbers underneath as the check that nothing outside the face was wrecked.

## 05:15 PRIMITIVE v4 (min(4 mm, 25%)): THE SCALAR IS SATURATED. IT BUYS NOTHING AND BREAKS NOTHING.

Two builds on the scalar, as limited. v4 = 144,110 verts, cache 6e90fb44, slab dir /tmp/slab_prim4.

  measure                  committed   v1 (35% uncapped)   v3 (min 3mm,18%)   v4 (min 4mm,25%)
  FACE p50 (headline)        3.3            4.4                3.4                3.4
  FACE p90                  17.9           21.9               19.0               19.0
  whole-head p50             1.2            1.2                1.2                1.2
  turn share at joins       10.7%          15.8%              11.5%              11.7%
  join band share            2.2%           4.0%               2.7%               2.7%
  corr length              0.64@11mm      0.70@4-6mm         0.67@5-6mm         0.659 still rising at 11 mm
  step across join (median)  2.00           2.23               2.12               2.02
  cheek +1 p50               3.5 (v1)       -                  3.9                3.5
  upper lip p50              -              -                  13.7               13.7
  nose p50                   -              -                   6.9                7.1

Doubling the cap from 18%/3 mm to 25%/4 mm moved the face p50 by 0.0, the join band by 0.0, and the nose 0.2 the wrong
way. The cheek improved 3.9 -> 3.5 and nothing else did. So the primitive's displacement is no longer what sets the
surface's turn anywhere it matters: the cap is inert in both directions - no gain, no damage - and the ear survived it,
which settles the parent's test (the cap is not what was breaking the ear; v1's uncapped 35% was).

The eye agrees: v4's three-quarter is the best of the night and the vault is not boxy. What is still wrong is not a
number the cap can reach - the cheek mass still ends on a visible plate edge, and that edge is set by where the
primitive's border lands relative to the surface's own turn, not by how far it displaces.

## 05:17 THE DISTANCE-FROM-JOIN RULE, BUILT AND MEASURED ON THE LIP: THE LIP IS NOT A JOIN FAULT

Two pieces built, both env-gated and off by default (`core/mass1.py` bulge=, `scenes/head_masses.py` MSC_PRIM_BULGE /
MSC_JOINFILL / MSC_JOINL), both in the cache key. Then measured on the existing v4 mesh, no rebuild
(`scripts/join_fill_test.py`), because a rule that cannot move the lip does not deserve a 9-minute build.

  amp (mm)   upper lip p50   cheek p50   FACE p50
   0.000         13.7           3.5         3.4
   0.020         13.5           3.6         3.4
   0.050         13.4           3.6         3.4
   0.100         13.5           3.6         3.4
   0.200         13.7           3.6         3.4
   0.400         13.8           3.6         3.4

Inert, and not because the amplitude is wrong: 0.4 mm of added material at every join on the head moves the lip by 0.1
and the cheek by 0.1 the wrong way. So I asked where the lip's turning actually is (`scripts/lip_diagnosis.py`):

  upper lip: 441 verts, p50 13.7
    at a mass join   22 verts (5%),  p50 25.4,  9.0% of the lip's turning
    inside a mass   419 verts (95%), p50 13.3, 91.0% of the lip's turning
    worst decile z -62.0 to -51.0 mm (crest about -53), |y| median 99.6 mm
    by distance to the nearest other mass: 2-3 mm p50 19.9, 3-5 mm p50 21.5, 5-9 mm p50 7.9

91% of the lip's turning is INSIDE the lip mass, 3 to 5 mm from any neighbour, at the crest and the vermilion rim. There is
no join to dissolve there. The lip is a construction fault: two pads stacked will always have a rim, and the fix is one
mass with a vermilion boundary, not a rule about joins. That is the answer the parent asked for before more builds went
into the rule, and it means the distance-from-join rule is NOT the mechanism for the lip or (at 0.1 deg/mm) for the cheek.

## 05:18 THE CHEEK PROBE: NOT CONSTRUCTION. ITS TURNING SITS 1 TO 3 mm FROM A NEIGHBOUR'S BOUNDARY, AND THE JOIN FILL IS THE WRONG SHAPE OF MECHANISM

Same probe, four regions, v4 mesh (`scripts/lip_diagnosis.py CACHE REGION`):

  region      verts   p50   at a join (verts / share of turning)   p50 by distance to the nearest other mass
  upper lip     441  13.7    5% /  9.0%     2-3 mm 19.9, 3-5 mm 21.5, 5-9 mm 7.9   <- turning is OUT, inside the mass
  nose         2367   7.1   15% / 16.5%     0-1 mm 7.9, 1-2 mm 6.5, 2-3 mm 7.3, 3-5 mm 7.9, 5-9 mm 6.8  <- flat: a slab
  cheek +1      610   3.5    6% / 14.0%     1-2 mm 8.7, 2-3 mm 9.3, 3-5 mm 4.7, 5-9 mm 3.0   <- turning is AT the boundary
  chin          720   4.6    3% / 13.5%     2-3 mm 28.6, 3-5 mm 4.5, 5-9 mm 3.8   <- a hard edge 2-3 mm out
  brow          769   4.5   30% / 39.6%     0-1 mm 8.4, 1-2 mm 5.8, 2-3 mm 5.2, 3-5 mm 4.0  <- genuinely at joins

So it is not one pattern. The lip and the nose are construction faults: the lip turns 3 to 5 mm out at its own crest and rim,
the nose turns the same everywhere (6.5 to 7.9 at every distance), which is what a slab looks like. The cheek, the chin and
the brow turn within 1 to 3 mm of a neighbour's boundary and fall away cleanly beyond that - they are BLEND-WIDTH faults, and
the cheek's turning sits just outside the 2 mm band the join test uses, which is why the fill looked inert there.

Checked whether widening the rule fixes that: band 4 mm with L 6 mm, and band 3 mm with L 8 mm, amplitudes to 0.8 mm.
Cheek 3.5 -> 3.6 / 3.7 at every amplitude, face p50 3.4 -> 3.3. So the mechanism itself is wrong for a boundary fault: adding
material along the normal at a crease adds curvature of its own instead of removing the crease. The turn at a rounded union
is set by the fillet radius (about 1/r, and h is 1.7 mm), so the lever for the cheek, chin and brow is the FILLET RADIUS on
the masses that join there, not a shape term and not a construction rebuild.

## 05:26 FILLET BUILD: THE BLEND WIDTH IS THE LEVER, AND IT BOUGHT FOUR REGIONS WITHOUT TAKING A FEATURE

Primitive identical to v4 (min(4 mm, 25%)), only the blend radii changed: zygomatic 20 -> 24 mm, buccal 16 -> 20, chin 14
-> 18, brow 12 -> 14. 143,987 verts, cache 6444b610, slabs /tmp/slab_fil1.

  measure                     v4       fil1     change
  FACE p50 (headline)         3.4       3.2     -0.2
  FACE p90                   19.0      19.1      flat
  whole-head p50              1.2       1.2      flat
  turn share at joins        11.7%     11.0%    -0.7
  eye +1 p50                 10.9       9.7     -1.2  (-11%)
  cheek +1 p50                3.5       3.2     -0.3
  cheek +1 p90               13.5      11.1     -2.4  (-18%)
  brow p50                    4.5       4.5      flat
  brow p90                   19.6      15.5     -4.1  (-21%)
  chin p50                    4.6       4.6      flat
  chin p90                   31.1      32.7     +1.6  worse
  upper lip p50              13.7      13.5     -0.2
  upper lip p90              38.0      68.8     WORSE, max 278 (was 245)
  nose p50                    7.1       7.1      flat

Eye join share 77.4% -> 75.7%, brow 39.6% -> 37.6%, cheek 14.0% -> 11.5%.

My own read of the two frames against v4: the cheek's plate edge is genuinely reduced - the diagonal crease across the cheek
is much fainter and the boundary into the jaw is smoother - and the malar swell is STILL READABLE as a rounded mass, so this
did not buy smoothness by deleting the feature. The brow ridge survives at 4.5 with a 21% drop in p90. The chin did not
improve and its p90 got worse; the chin-to-neck ramp is unchanged. The upper lip got a new sharp thing at the left mouth
corner: p90 68.8 against 38.0 and max 278 against 245. That is a regression and it is at the lip, which is the construction
fault we already knew about - the wider chin blend has changed the crease where the lip meets it.

Also: the slab signature now includes the fillet radii. It did not, and a chunk built at 20 mm zygomatic blends would have
been reused for one built at 24 mm. Fifth silent cache-key fault prevented.

## 05:32 CHIN REVERTED TO 14: THE LIP REGRESSION WAS THE CHIN BLEND, AND THE REST OF THE FILLET GAIN IS KEPT

zygomatic 24, buccal 20, brow 14, chin back to its default 14. 143,989 verts, cache c83915ae, slabs /tmp/slab_fil2.

  measure                  v4     fil1 (chin 18)   fil2 (chin 14)
  FACE p50                 3.4        3.2              3.2
  upper lip p50           13.7       13.5             13.9
  upper lip p90           38.0       68.8             38.0     <- recovered exactly
  upper lip max          245         278               99.2
  chin p50                 4.6        4.6              4.6
  chin p90                31.1       32.7             31.1     <- recovered exactly
  cheek +1 p50             3.5        3.2              3.2
  cheek +1 p90            13.5       11.1             11.1
  brow p90                19.6       15.5             15.5

So the lip's p90 blow-up was the wider chin blend and nothing else: reverting the chin puts the lip back to 38.0 and its max
from 278 to 99.2, and the chin's own p90 back to 31.1, while the cheek, brow and face numbers keep the whole gain. That is a
clean attribution rather than a coincidence: the lip meets the chin at the corner, so a wider chin blend changed the crease
there and did nothing else anywhere.

This is the configuration to keep: zyg 24, buc 20, brow 14, chin 14. Blend lever now closed - three scalars, three tenths.

## 05:37 THE MOUTH AS ONE MASS: THE UPPER LIP p50 FALLS 13.9 -> 7.9, THE FIRST REAL DROP ON THE WORST NUMBER

`_mouth_one` in scenes/head_masses.py, env MSC_MOUTH1. One swell over the whole mouth (A 6.0 mm, half width 23 mm, sigma
11 mm) with the mouth line cut into it as a GROOVE (1.8 mm deep, sigma 1.9 mm) instead of an upper pad and a lower pad with
a seam between them. Width taper (1-u^2)^2 so the mouth ends in the cheek at the corners. It is a post-pass on V, so the
slabs are unchanged and the build is 5.4 s against the fil2 chunk set.

  measure                  fil2 (two pads)    mouth1 (one mass)
  FACE p50                      3.2                 3.1
  FACE p90                     19.1                18.2
  upper lip p50                13.9                 7.9     -43%
  upper lip p90                38.0                37.8
  upper lip max                99.2               113.0
  chin p50                      4.6                 3.9
  chin p90                     31.1                34.8     worse, max 152 -> 214
  cheek / brow / nose      3.2 / 4.5 / 7.1     unchanged

So building the part as one surface moves the number by 6.0 where three scalars moved it by 0.1 or 0.2 each. The two lenses
in the close-up are the upper and lower parts of ONE body divided by a valley, not two pads with rims.

What is still wrong with it, from the frames: the vermilion border has no ridge. With MOUTH1 there is no LIP_CREST entry, so
CREASE does nothing and the mouth reads as a soft two-lens pillow rather than lips. The border is the swell's own falloff,
which is smooth by construction. That is the next piece: a crease along the vermilion outline on the one body.

## 05:38 THE BORDER ON THE ONE BODY: THE LIP p50 GOES BACK UP TO 11.8, AND THAT IS THE METRIC WORKING AS DESIGNED

A crease along the upper and lower vermilion border, on the surface the one swell just made (MSC_MOUTH_BORDER, 1.2 mm deep,
3.0 mm wide, curve rising 4.5 mm at the corners and dipping 1.6 mm at the philtrum).

  upper lip p50   13.9 (two pads)  ->  7.9 (one body, no border)  ->  11.8 (one body + border)
  FACE p50         3.2             ->  3.1                        ->  3.1

The number rises because a vermilion border IS a place where the surface turns: that is what a border is. So the lip p50
cannot be driven to zero without deleting the border, and the target is not the minimum - it is one continuous body with a
border that reads. This is the first version of this mouth that has a border ridge and a mouth line as a valley in the same
continuous surface. Judging it by p50 alone would prefer the featureless pillow.

## 05:40 MOUTH PROPORTIONS ON THE ONE BODY: WIDER, UPPER AND LOWER LIP BODIES, PHILTRUM AS A GROOVE

MSC_MOUTH_HW 27 mm, MSC_MOUTH_AUP 3.4 (upper lip extra body at z -55), MSC_MOUTH_ALO 2.6 (lower lip extra at z -73),
MSC_MOUTH_PHIL 2.8 (philtrum groove 2.2 mm half width, from the nose base z -38 to the upper border z -53), border crease
1.2 mm. Cache 42146299. FACE p50 3.1, upper lip p50 13.8 / p90 46.7.

From the front, which is the frame Crets will judge: the mouth is wider, both lips have body, the border ridge runs along the
top of the upper lip with a shallow bow, and the philtrum is a groove descending from the nose base rather than a notch in the
lip. Still wrong from the front: the mouth sits slightly high and small for the lower face, the lower lip is thinner than the
upper where a real lower lip is fuller, and the corners are still soft.

## 05:55 IT IS THE PRIMITIVE. MSC_PRIM IS WHAT OPENED THE EYE AND WHAT MADE THE NOSE A SLAB.

f030f8ca's commit message is "eyes: the lid is a sheet over the globe with an almond margin, not a ring round a hole", and
that sheet is STILL in HEAD at scenes/head_masses.py:508 - rings of small ellipsoids draped over the globe with the lid's
inner surface 0.4 mm clear of the ball, plus caruncle, plica and canthus masses. It was never removed. The lid-margin work
after f030f8ca (b17e0a22, 7d51424f, f7ca0192) added a crease and a roll on top of it; it did not delete the sheet.

So why do the frames show a bare ring? Because MSC_PRIM applies its wedge and bend to EVERY mass built through the E wrapper,
and the lid sheet is a compound of 1-3 mm masses with a 0.4 mm clearance to the ball. A shape term of 18% of a 2 mm mass's
own axis is 0.36 mm - the same order as the clearance - so the primitive pulls the lid off the eyeball. Same class as the
ear breaking at 35% in v1.

MEASURED, everything identical except MSC_PRIM: cache ff57ee3e (PRIM 0, zyg 24, buc 20, brow 14, one-mass mouth, all mouth
proportions). Front frame /downloads/msc/np_front_new.png against /downloads/msc/m4_front_new.png (PRIM 1, same everything
else). With PRIM off the upper lid comes down over the top of each iris, the sclera shrinks to a slit, and the eye is almond
shaped; the nose tip is round instead of a slab; the cheek has a plane change instead of a plate rim. With PRIM on, bare
white rings and a slab nose.

That also re-reads the eye probe: 77% of the eye's turning at a join was not a property of the lid's construction, it was the
skin/ball boundary of a lid that had been pulled off the ball.

NEXT: threshold the primitive to form masses (say smallest radius above 4-5 mm) and leave detail masses - lid sheet rings,
caruncle, plica, canthi, nostril and ear details, lip tubes - out of it. One build, then re-measure the cheek (which is what
the primitive was for) and the eye (which it broke).

## 05:56 THE CHEWED LIP BORDER IS THE RENDERER, NOT THE MESH: the densified front frame has a clean border

Same cache (42146299), same camera, same 800 px, two render settings: /downloads/msc/m4_front_new.png with --no-densify (the
standing setting) and /downloads/msc/m4_front_dens_new.png densified at a 3M point budget. In the densified frame the lower
lip's border is a clean rim with no scalloping, the socket rings are smooth, and the nose is smooth; in the standing frame the
same border is chewed. So the scallop is the point-splat path under-sampling a high-curvature rim, not the crease meeting a
mesh that cannot hold it. The eyelid crease can go ahead at a smaller radius without inheriting this.

The densified path has its own artifact - blue-grey speckle along the silhouette and a few stray points - so it is a
diagnostic setting, not a replacement for the standing three. But it settles the question: mesh holds the border, render was
losing it.

## 05:58 check_face_csr.py: the stale pin is replaced with a pair found at run time - CODE COMPLETE, NOT YET RUN GREEN

Block 4 of scripts/check_face_csr.py named triangles 5917 and 308299. That pair stopped sharing a vertex when the mesh
changed, so the check went red on a correct mesh - and it was red on main too, which is why nothing in the repo can be
stamped. It now takes the first vertex with two or more faces, names the two triangles that meet there, and asserts that the
CSR lists both for that vertex. It follows the mesh instead of a memory of it, and it is NOT in expected_red.txt: a pin that
names indices from one mesh is a bug in the test, and registering it would bury the next real regression with it.

Not verified: the script builds the symmetric head at h 0.0016 itself, and that build does not fit in a 110 s call and has no
resumable path (the default configuration never uses MSC_SLABDIR, so a killed run loses everything). Three attempts timed out
inside the build, never reaching a check. So the edit is syntax-checked and reviewed, and the next run has to run it to green.
The real fix for the gate is to let this script take a cache path or a coarser h, which is also what keeps the pin gate from
ever completing on this box.

## 06:00 check_face_csr.py IS GREEN: ALL OK in 0.2 s

Added --cache so the test can take a (V, F) pair instead of building the head. It is exact on any mesh - the test is about
the index, not the head - and that is what lets it run at all: the self-build never fit a call cap, which is why the pin gate
has never completed on this box and every push tonight was ungated.

  python3 scripts/check_face_csr.py --cache /tmp/head_cache_df6842dc.npz
  PASS the CSR agrees with brute force in MEMBERSHIP at every spot-checked vertex [0 of 8 disagree]
  PASS the CSR agrees with brute force in MEMBERSHIP on every vertex, pair by pair
  PASS the face counts agree on every vertex [0 of 144087 vertices disagree]
  triangles 0 and 48023 share vertex 0 (found at run time; 6 faces meet there)
  PASS two triangles that share a vertex are both listed for it by the CSR
  VERDICT: the index agrees with brute force
  ALL OK  (0.2 s)

The stale pin is gone, the run-time pair is in, and nothing was added to expected_red.txt.

## 06:23 - the eye: there is no lid, and the globe stands proud of a bowl

New instruments, both in `scripts/`. `eye_sclera.py` builds a 0.2 mm depth map of the skin in (x, z) round the eye and
compares it with the analytic globe: how much of the ball the front camera can see, in mm2, and how much of that is
white round the iris. `eye_pixels.py` renders the scene with the eyeball parts emissive and flat-coloured (sclera
magenta, iris green, pupil blue) so the count cannot include skin.

| build | globe visible | of the hemisphere | white round iris | visible z span |
|---|---|---|---|---|
| committed df6842dc | 484.7 mm2 | 99 % | 76 % | 24.6 mm |
| mouth config 42146299 | 484.7 | 99 % | 76 % | 24.6 |
| PRIM=0 ff57ee3e | 484.7 | 99 % | 76 % | 24.6 |
| eyes back 3 mm (new, /tmp/head_cache_eye3.npz) | 486.2 | 99 % | 76 % | 24.6 |

The visible z span is 24.6 mm against a 25 mm ball: the skin does not occlude the globe anywhere. It cannot, because
the skin around the socket sits at y -0.083 to -0.084 at 13-18 mm from the eye centre while the globe's front is at
y -0.0855. The ball is in front of the face by about 2 mm at the rim and 3 mm at the centre, and the socket is a bowl
wider than the ball, so the whole front hemisphere shows. Moving both eyes back 3 mm (new gate MSC_EYE_Y, keyed) changes
the visible area by 1.5 mm2 and the frame not at all. Not kept.

The mouth fix does not transfer as a setting. What the eye is missing is LID GEOMETRY: an upper and a lower lid that
come forward over the globe, meet at a margin that sits ON the ball, and leave an aperture the size of the fissure
(LID_FA 12.78 / LID_FB 5.08 mm) rather than a bowl. The crop docs/EYE_before_after.png is the evidence: a ball with an
iris facing the camera and no lid above or below it.

`eye_pixels.py` is not trustworthy yet: it renders the globe with zero pixels on every cache, which the depth map and
the frame both contradict, so its part recolouring or its emissive handling is wrong. Do not quote its numbers until
that is fixed. The depth-map number needs no such caveat.

## 06:18 - the lid now rides the globe: sclera 724/702 px -> 32/56 px

The lid sheet was a FLAT ring at a constant 8 mm in front of the globe's CENTRE, which is 4.5 mm BEHIND the ball's front
surface, so the lid lived inside the head and the ball showed whole. It now rides the eyeball's own surface (including
the cornea's 12 percent bump at its radius) and holds LID_CLR in front of it, then steps back per ring to drape into the
brow and cheek. The eye-slot carve also came down from a 5.0 mm half-height to 3.8 mm: at 5.0 it was wider than the top
margin at 4.0 mm and was cutting the upper lid off entirely, which is why the top of the ball had nothing over it.

Both gated: MSC_LID_BALL=1, MSC_SLOT_Z=3.8. Keyed. Cache /tmp/head_cache_lid1.npz, 143756 verts.

Measured on the front frame with a hue test that can tell sclera from skin (sclera is neutral, blue within 13 of red;
skin is warm, blue 25-45 below red), 110 x 80 px window at each eye:

| | sclera px R / L | sclera vertical extent | iris px R / L | iris vertical extent |
|---|---|---|---|---|
| committed m4 | 724 / 702 | 45 / 53 px | 1420 / 1441 | 50 / 49 px |
| lid rides globe | 32 / 56 | 22 / 23 px | 891 / 845 | 42 / 36 px |

Sclera down 96 and 92 percent, its vertical extent halved: the bare ball is gone from the front. Iris down 37 and 41
percent, its height down 8 and 13 px, which is the lids cutting the iris top and bottom the way a real eye does.

What is wrong now, in the same frame: the aperture is a LETTERBOX. The upper and lower lids are flat plates meeting the
ball at a hard straight rim, the corners are two white triangles of sclera, and there is no lid fold above or lid roll
below. The ball-in-a-bowl fault is replaced by a slot-with-hard-rims fault, which is the next build: the margin has to
be a rolled edge that turns back on itself, and the corners have to close.

## 06:26 - the margin's own roll is the aperture edge: iris 1185 -> 1520 px, and a beaded margin

The eye-slot carve was still deciding the aperture, and it is a straight tube, so the edge it cut was a straight rim. The
margin ring has moved out (centre 5.8 mm above the axis, 7.8 below, roll radius 1.8 mm, so its INNER edge is the
fissure's 4.0 / 6.0 mm) and the carve has come in to a 2.0 mm half-height, where it cuts socket wall and nothing else.
Gated MSC_LID_BU / MSC_LID_BD / MSC_SLOT_Z, keyed. Cache /tmp/head_cache_lid2.npz, 143658 verts. Exact mask numbers:

| build | sclera px R / L | iris px R / L | pupil | white share |
|---|---|---|---|---|
| committed | 2700 / 2687 | 1750 / 1746 | 487 / 490 | 61 % |
| lid rides globe, carve 3.8 (lid1) | 1662 / 1524 | 1185 / 1112 | 487 / 490 | 58 % |
| margin is the edge, carve 2.0 (lid2) | 1709 / 1824 | 1520 / 1500 | 487 / 490 | 53 % |

The pupil is identical in all three, which is the check that the mask is measuring geometry and not light.

What lid2 gets right: the aperture is the lid's own rolled edge, the iris is cut by both lids the way a real eye is cut,
and the white share of what shows is down from 61 to 53 percent. What it gets wrong, from the frame: the margin is BEADED.
The sheet is 30 spheres per ring at 1.8-4.3 mm radius and the rings are 2.2 mm apart, so the edge reads as a row of
little balls and the lid surface above it is lumpy. That is the same class of fault as the lower lip's chewed border and
it is the next thing to fix in the lid: more samples round the ring, a smaller radial step, and a roll that turns back
on itself rather than stopping.

## 06:33 - mesh or render, per fault, and the margin as one continuous roll

The parent's question was whether each fine-edge fault is mesh or render, because a standing 800 px frame throws geometry
away (splat radius capped) and a fault that disappears at a bigger budget is the renderer's, not the mesh's. Same cache
(/tmp/head_cache_lid2.npz), same camera, 1.1M points against 6M:

- LOWER LIP BORDER: RENDER. Speckle and holes at 1.1M, smooth and continuous at 6M. The lip mesh is clean. Building lip
  geometry to fix the chewed border would have been a build on the wrong object.
- LID MARGIN: MESH, with a little render on top. The iris's upper edge is stepped at 1.1M AND still stepped at 6M, so the
  scallops are geometry: 30 spheres at 1.8 mm radius every 1.9 mm is a beaded edge by construction.

Consequence: every standing frame tonight is slightly pessimistic about fine edges, so fine-edge defects read off them are
suspect. The gross faults (plates, slab, corduroy, bare ball) are far above that scale and unaffected.

THE CONTINUOUS VERSION FIRST, as ordered. core/mass1.py has the primitive: `tube(points, radius, closed=True)` is a
closed capsule chain with a radius per point. The margin is now one continuous roll swept along the margin curve - 96
points, 1.6 mm over the iris, 1.9 mm at the corners - instead of a ring of 30 balls. Gate MSC_LID_TUBE, keyed.

lid4 (tube replacing the margin ring, cache /tmp/head_cache_lid4.npz, 143487 verts): the beaded edge is GONE - the iris is
cut by a continuous curve instead of a row of scallops - but the aperture opened up (sclera 1709/1824 -> 2233/2186, iris
1520/1500 -> 1430/1379, white share 53 -> 61 percent) and a row of white PINHOLES appeared above the margin, which the
densified frame shows as a cluster of dots. Both are the same cause: the sphere rings started at k=1, so the sheet's
first ring no longer overlapped the roll and left a gap.

lid5 (rings start at k=0 again, so the tube sits over the beaded ring and hides it): building. If it lands, its numbers
go in the next section. Slabs are resumable in /tmp/slab_lid5.

## 06:44 - lid5: the continuous roll works, and one row of pinholes is left

Rings start at k=0 again, so the tube sits over the beaded ring and hides it, and the roll is the visible edge.
Cache /tmp/head_cache_lid5.npz, 143707 verts. Exact mask, same camera and window:

| build | sclera px R / L | iris px R / L | pupil | white share |
|---|---|---|---|---|
| committed | 2700 / 2687 | 1750 / 1746 | 487 / 490 | 61 % |
| lid1 sheet rides the globe | 1662 / 1524 | 1185 / 1112 | 487 / 490 | 58 % |
| lid2 margin is the aperture edge (beads) | 1709 / 1824 | 1520 / 1500 | 487 / 490 | 53 % |
| lid4 tube replaces the ring (pinholes) | 2233 / 2186 | 1430 / 1379 | 487 / 490 | 61 % |
| lid5 tube OVER the ring | 1547 / 1571 | 1396 / 1373 | 487 / 490 | 53 % |

lid5 is the best eye of the night on sclera and ties lid2 on white share, and the margin is now a continuous curve: the
iris's upper edge is cut by one smooth line instead of a row of scallops, which is visible in both the standing frame and
the densified one.

WHAT IS STILL WRONG: a short row of PINHOLES above the margin, between the roll and the first sheet ring, small but
present in the densified frame. That is a gap between two masses that are supposed to be one surface - the same class of
fault one level down, and the next thing to close: either the tube's radius grows to meet the first ring, or the first
ring's radius grows to meet the tube, or the roll and the first ring become one swept band with a cross-section instead
of two chains that nearly touch.

Kept configuration for the eye is now MSC_LID_BALL=1 MSC_SLOT_Z=2.0 MSC_LID_BU=5.8 MSC_LID_BD=7.8 MSC_LID_TUBE=1.

## 06:49 - the sheet as a swept band (building), and the whole frame at 6M

LID_TUBE=2 makes EVERY ring of the lid sheet a closed capsule chain of its own, so the sheet is continuous both ways
round - along the margin (the roll) and outward across the drape. That is the fix for the pinhole row, which was the gaps
between sphere rings; only a continuous ring can close them. Building, 4 of 10 slabs in /tmp/slab_lid6, resumable.

THE WHOLE FRONT FRAME AT 6M (now the standing setting, by the parent's decision: 4.0 s against 3.3 s), faults in the
order a stranger notices them:

1. NOSE - the dominant fault. A long slab, a hard crease line down each side instead of a sidewall that turns, no alar
   crease, too wide. The width is also an objective failure: nose_breadth 49.29 against the 34-38 band, nose_over_ipd
   0.80 against 0.54-0.62, the only two real failures in head_norms.
2. EYES - they read as eyes now. Left: the sheet's outer edge is a hard ridge across the brow, no fold above the lid, a
   pinhole row on one side, and a shallow socket so the eye sits on the face rather than in it.
3. CHEEKS - flat plates with a hard rim from the nose wing to the jaw, and a hollow under each cheekbone.
4. FOREHEAD - corduroy still present, fainter at 6M.
5. MOUTH - reads as lips; no philtrum groove from the front; a faint seam at the lower lip's left corner.
6. JAW AND EARS - hard jawline ridge, head too long and narrow, ears are stuck-on discs.

Estimate given to the parent: five or six builds, 1.5 to 2.5 hours if each lands first time, so not before the 08:00
handover. Target for 08:00: the nose as one surface at the right width, which removes the largest fault and one of the
two objective proportion failures.

## 07:00 - the dorsum as one swept chain: no visible change, and the nose's proportions are already in band

NOSE_TUBE replaces the thirteen-sphere dorsum chain with one capsule chain (25 points, radius 4.0 to 9.0 mm along the
same chord). Cache /tmp/head_cache_nose1.npz, 143586 verts. Result: INVISIBLE. Nose front -114.1 mm on both builds, the
6M frames are indistinguishable, so the chain was already smooth at those radii and the hard crease line down each side
of the nose is NOT the chain. Gate kept, default off. The crease is the nose-to-cheek join or a carve's edge; not yet
measured which.

THE PROPORTIONS ARE IN BAND, measured at the alar level (z -0.036 to -0.026, y < -0.090): alar breadth 36.8 mm, and
against the 62 mm interpupillary distance nose_over_ipd 0.593. The 34-38 band and the 0.54-0.62 band both hold. head_norms'
49.29 and 0.80 were measured on an older geometry; the alar masses moved since. So the nose is a FORM problem now, not a
proportion problem.

ALSO: the 6M splat artifact is not confined to the outer silhouette. It shows as grey-blue blobs along the nose's
sidewall, well inside the frame, wherever the surface is nearly edge-on. Consistent with the survey lane's radius-1
plus-kernel diagnosis.

## 07:12 - the shoulder: the crease softens from p90 39.3 to 26.6, and it is not there yet

Turn rate in deg/mm, same regions, same instrument, on the two builds:

| region | nose1 (13-sphere dorsum) | nose2 (rolled shoulders) |
|---|---|---|
| sidewall |x| 12-20 mm | p50 8.2  p90 39.3  max 143.4 | p50 5.9  p90 26.6  max 143.4 |
| nose-cheek join |x| 18-26 | p50 4.1  p90 14.3  max 46.5 | identical |
| cheek beside |x| 26-40 | p50 3.1  p90 10.7  max 48.2 | identical |
| forehead (reference) | p50 2.2  p90 4.1  max 5.9 | identical |

The shoulder moved the sidewall and nothing else - the three control regions are identical to the digit, which is the
check that the probe is measuring the change and not the build. p90 fell 32 percent, p50 28 percent. But 26.6 is still
1.9 times the join and 6.5 times the forehead, so by the parent's own criterion (a real nose sits near the join's 14.3,
a flattened nose near the forehead's 4) this is progress, not the win. The max 143.4 is UNCHANGED, so a cliff survives
somewhere inside that band - the shoulder covered the dorsum's lateral edge but not the alar crease carve's own edge.

In the frame the crease reads softer and the nose reads wider and rounder, which is the shape of the next question: the
shoulders add width, so the alar breadth has to be re-measured against the 34-38 band before this can be kept.

## 07:14 - the plane disc is a null result, and the alar crease is a CLIFF, not a fold

THE A/B, current head (cache nose2), 6M, same camera, flag unset against STUDIO_SPLAT_PLANE=1, render-instrument
146be7bb:

| | jaw box rms | jaw dark px | nose box rms | nose px over 6/255 |
|---|---|---|---|---|
| flag off | 0.0065 | 162 | 0.0164 | 1023 |
| flag on | 0.0072 | 180 | 0.0169 | 1043 |

NULL, and very slightly worse on both. Wall time identical at 5.4 s, so the plane costs nothing to run but buys nothing.
At 1:1 the two frames are indistinguishable and the speckle is still above both eyes, on the lower lip and along the nose
sidewall. So the plane disc does not fix the interior speckle; the survey lane's own fallback - the shading normal at the
winning pixel rather than its depth - is the next candidate and it is a separate build.

THE Z-SPLIT of the sidewall band on nose2 (|x| 12-20 mm, y -0.105..-0.080):

| z slice | n | p50 | p90 | max |
|---|---|---|---|---|
| -0.034..-0.026 | 300 | 13.4 | 68.3 | 143.4 |
| -0.026..-0.018 | 252 | 8.6 | 21.2 | 39.1 |
| -0.018..-0.010 | 126 | 2.3 | 7.5 | 20.5 |
| -0.010..-0.002 | 121 | 2.3 | 4.1 | 14.3 |
| -0.002..+0.006 | 183 | 3.1 | 9.5 | 21.1 |
| +0.006..+0.014 | 189 | 5.1 | 14.2 | 27.2 |

The 143.4 lives in the BOTTOM slice only, z -0.034..-0.026, which is the alar crease zone; the slice above it peaks at
39.1. The hot vertex is at x -15.8, y -88.1, z -30.7 mm.

FOLD OR CLIFF, by dihedral ANGLE rather than per-mm rate, in that band (1391 edges): p50 7.5, p90 39.9, p99 89.1, max
156.7 degrees, on an edge 1.79 mm long. Edges over 45 degrees: 112; over 60: 62; over 90: 14. A real alar crease is a fold
of 20-40 degrees over a millimetre or two. 157 degrees across a single 1.8 mm edge is the surface folding back on itself.
So it is a CLIFF, and the fix the split names is the carve's edge: the alar crease carve (E at x +-20.5 mm, z -0.029,
radii 3 x 7 x 9 mm, fillet 3.5) has to become a GROOVE INSIDE the surface instead of a cut through it.

## 07:34 - the ala fillet is not the cause: at 4.5 mm the fold MOVES from the left to the right

The pair, same environment both sides (see the recovered environment note below), h 1.7 mm, alar band edges
|x| 12-20 mm, y -105..-80, z -34..-14, split by side:

| build | side | n | p50 | p90 | p99 | max | >45 | >60 | >90 |
|---|---|---|---|---|---|---|---|---|---|
| fillet 7 (baseline) | LEFT | 951 | 6.2 | 30.4 | 92.9 | 156.7 | 57 | 35 | 10 |
| fillet 7 (baseline) | RIGHT | 917 | 6.6 | 22.5 | 71.8 | 93.0 | 41 | 21 | 3 |
| fillet 4.5 | LEFT | 898 | 6.0 | 27.9 | 79.0 | 145.6 | 52 | 28 | 4 |
| fillet 4.5 | RIGHT | 888 | 6.4 | 25.9 | 73.7 | 147.2 | 37 | 21 | 1 |

Left max 156.7 -> 145.6, over 90: 10 -> 4. Right max 93.0 -> 147.2, p90 22.5 -> 25.9. The fold did not go
away; it moved. Both sides now sit at 145-147 degrees, which is the same cliff at the same junction, and the
margin that decides which side folds is just the nose's 0.45 mm offset. So the fillet radius is NOT the cause
and 3 mm would only move the margin again. Alar breadth 36.8 -> 36.5 mm, nose_over_ipd 0.593 -> 0.588, both
in band; nose_x untouched at 0.45 mm.

What this rules out: a blend radius is a parameter of a blend between two parts, and the cliff is the junction
itself. The named next build is the construction change that has won every time tonight - the ala and the
sidewall as ONE swept surface, the way the mouth became one mass and the lid margin became one roll.

THE RECOVERED ENVIRONMENT (was missing from my notes, needed for any comparable build):
MSC_H=0.0017 MSC_PRIM=1 MSC_PRIM_FRAC=0.25 MSC_PRIM_D=0.004 MSC_ZYG_FILLET=24 MSC_BUC_FILLET=20
MSC_BROW_FILLET=14 MSC_MOUTH1=1 MSC_MOUTH_BORDER=1.2 MSC_MOUTH_HW=27 MSC_MOUTH_AUP=3.4 MSC_MOUTH_ALO=2.6
MSC_MOUTH_PHIL=2.8 MSC_LID_BALL=1 MSC_SLOT_Z=2.0 MSC_LID_BU=5.8 MSC_LID_BD=7.8 MSC_LID_TUBE=1
MSC_NOSE_WALL=1 MSC_SLABS=10 MSC_SLABDIR=/tmp/slab_<name>
With it the baseline hits all ten cached slabs and returns the identical 144,083 vertices with no field
evaluated, so the baseline is free. A full build is ten minutes here and must be sliced into 105-second calls;
MSC_SLABDIR is what makes it resumable (without it workdir is None and nothing is kept).

## 07:40 - the sweep build, and the check the dihedral table cannot make

MSC_ALA_ONE=1 (default off): the ala ellipsoid is not added at all. After the fuse, _ala_one() displaces the surface
along the vertex normal by ALAR_A * exp(-((q - ALAR_Q0)/ALAR_W)^2), q being the ala's own normalised ellipsoid radius,
peak 3 mm at q 0.55 with width 0.55. The falloff is a tail in radius, so its border lands on surface that is already
smooth: there is no junction to blend. The alar crease stays a groove cut inside the swell - the mouth-line pattern.

THE CHECK THE DIHEDRAL TABLE CANNOT MAKE (parent, 07:38): a normal-direction swell is purely ADDITIVE, it can push
surface out but never undercut. A real ala reads as a wing partly through the shadow line UNDER it, where the wing
overhangs the nostril sill. If the swell fills that in, the crease table reads excellent and the ala becomes a bulb -
a soft nose instead of a defined one, and the probe cannot see it. So every frame of this build is read for the dark
line under the wing, and if it is gone the answer is NOT more amplitude: it is keeping a groove under the wing as
well as the crease in front of it.

## 07:48 - the sweep fixes the left crease, costs the under-wing shadow, and moves the fold to the wing's rear boundary

SWEEP (MSC_ALA_ONE=1, ala as a swell of the sidewall, 3 mm at q 0.55, width 0.55). Dihedral, alar band, both sides:

| build | side | n | p50 | p90 | p99 | max | >45 | >60 | >90 |
|---|---|---|---|---|---|---|---|---|---|
| baseline | LEFT | 951 | 6.2 | 30.4 | 92.9 | 156.7 | 57 | 35 | 10 |
| baseline | RIGHT | 917 | 6.6 | 22.5 | 71.8 | 93.0 | 41 | 21 | 3 |
| sweep | LEFT | 543 | 5.2 | 16.1 | 30.8 | 41.1 | 0 | 0 | 0 |
| sweep | RIGHT | 689 | 6.4 | 20.2 | 58.0 | 176.4 | 8 | 7 | 7 |

The left is FIXED and inside the band a real alar crease lives in (41.1 max, nothing over 45). Alar breadth fell
36.8 -> 32.7 mm and nose_over_ipd 0.593 -> 0.527, both OUT of band: the swell is too small, a shape loss.

THE FRAME CONTRADICTS THE TABLE, and the frame wins. At 1:1 the under-wing shadow line is gone on both sides and
the lower nose reads as a rounded pad with two dimple nostrils - the bulb failure an additive normal-direction
swell produces. Left max 41.1 with the picture worse than the baseline is the standing proof that the dihedral
table cannot be the acceptance test alone; every build from here gets a 1:1 read as well as a table.

THE RIGHT FOLD HAS MOVED, so it is not the baseline junction and not a margin being crossed:

    baseline RIGHT  93.0 deg 1.97 mm (16.2,-89.8,-28.2) | 92.8 2.01 mm (15.5,-88.7,-31.0)
    sweep    RIGHT 176.4 deg 0.94 mm (14.0,-84.4,-29.5) | 176.3 0.90 mm (13.2,-84.7,-32.6)

5 mm further back in y, 2 mm inboard, edges half the length. That is the ala ellipsoid's REAR boundary (back edge
y -83.5): the swell's Gaussian tail meeting the surface behind the wing, i.e. two features colliding, not a
junction. Fix is the TAIL (narrow ALAR_W), not the amplitude and not the peak.

THE SILL GROOVE (MSC_ALAR_SILL, default off) WAS CUT IN THE WRONG PLACE - my error. Placed at y -91..-95 under the
nostrils; the fold and the missing shadow are at y -84.6. Table identical to the sweep on the right (same 176.4 at
the same vertex, the groove never reaches it) and the 1:1 frame unchanged. The groove idea is untested, not
disproved: the definition line belongs at the wing's lower REAR boundary, y -85..-88, |x| 12..16.

ORDER FROM HERE: narrow the tail, then cut the definition line at the rear boundary, then recover breadth to
34-38 mm / 0.54-0.62. nose_x stays 0.45 mm throughout.

## 08:10-08:50 - the swell's last five levers, the mass at three sizes, and the undercut that had to be cut in the SDF

All numbers per side, dihedral, band |x| 12-20, y -105..-80, z -34..-14, ipd 62.06.

### The swell cannot buy the last half millimetre, in any direction
Baseline of the whole series is the bare sidewall with the swell: 33.5 mm, 0.539, LEFT 35.4 with no edge over 60.

    A     lateral width x   LEFT max / >60 / >90   breadth / ratio
    3.6   1.30              85.4 / 2 / 0            33.4 / 0.539
    3.6   1.55              94.7 / 2 / 1            33.5 / 0.539
    4.2   1.30              99.5 / 4 / 1            34.6 / 0.558
    4.2   1.55             112.4 / 4 / 1            34.6 / 0.558
    4.5   1.30             105.8 / 6 / 1            35.2 / 0.567
    4.5   1.55             120.6 / 6 / 1            35.2 / 0.568

Anisotropy is a null on breadth (1.30 and 1.55 identical to two decimals) and negative on the step at every
amplitude. Combined with the earlier isotropic sweep (width 0.55-0.70, peak 0.65/0.75, centre shift 1.2/2.0 mm),
that is five independent levers, all flat on breadth. Breadth is capped by the underlying surface; the border
step's height is set by amplitude alone.

### The ala mass folds at every size, and smaller is worse
     MSC_ALA_SCALE   breadth / ratio   LEFT max / >90   RIGHT max / >90
     1.00 (base7)    36.8 / 0.593      156.7 / 10       93.0 / 3
     0.80            34.4 / 0.555      147.2 / 6        142.0 / 1
     0.65            33.1 / 0.533      169.4 / 12        81.5 / 0

0.65 is under band AND folds harder than 0.80. The fold is the junction, not the mass's size: a smaller wing
leaves a sharper corner against the same wall.

### A mesh-space groove and roll cannot make an undercut - the operator, not the placement
The junction line was extracted from the mesh itself (edges over 45 deg in the band): 35 edges left, 34 right,
spanning 10.8 and 10.4 mm. Groove and roll were cut along that line with crease_field at 0.6 mm spacing.

     variant on the 0.80 mass         LEFT max / >90    RIGHT max / >90
     baseline                         147.2 / 6         142.0 / 1
     roll 0.6 h, 2.5 w                125.9 / 4         142.0 / 2
     roll 1.0 h, 2.5 w                129.6 / 6         142.0 / 5
     roll 1.0 h, 4.0 w                161.6 / 4         179.5 / 17
     groove 2.5 w 0.8 d + roll 1.0    152.3 / 11        166.9 / 13
     groove 4.0 w 0.8 d + roll 1.0    141.4 / 6         144.7 / 4
     groove 5.5 w 0.8 d + roll 1.0    142.1 / 4         131.7 / 2
     groove 5.5 w 1.4 d + roll 1.0    160.7 / 10        174.5 / 11

No setting brings the over-90 count below four on either side. THE REASON IS THE OPERATOR: a mesh-space carve
displaces vertices along their normals, so it can only push the existing surface in or out. It cannot make a
surface turn back under itself, and it cannot remove a discontinuity that is already there - only add a second
one beside it. Same structure as the additive swell: a normal-direction operator cannot soften a junction.

Two harness failures, both caught before they were reported as results: the first used crease_field's ridge,
whose lift is uncapped, so a 1.2 mm setting lifted vertices 11 mm; the second wrote the unmodified mesh and
returned the baseline as the result for eleven variants (caught only because the numbers were identical to two
decimals across all of them). The table above is the third version, lift capped, mesh written back.

### The undercut, cut in the SDF at the junction: MSC_AUC
An SDF carve removes material in three dimensions, so it can leave a surface that turns back under itself.
New env block in scenes/head_masses.py, default off: MSC_AUC, MSC_AUC_CX/CY/CZ (14.5 / -86.5 / -30.5 mm),
MSC_AUC_RX/RY/RZ (2.0 / 4.0 / 3.0 mm), MSC_AUC_FILLET (0), MSC_AUC_ROT (25 deg about x). The old groove at
y -89 is skipped when AUC is on. A 1.0 mm fillet is refused by mass1.fillet_fuse's own gate (a rim needs two
cells of h, 3.4 mm at h 1.7), so the carve is SHARP: k=0 is a crease, not a rim, and that gate does not apply.

Built on MSC_ALA_SCALE=0.80, h 1.7:

     config                       breadth / ratio   LEFT max / >45 / >60 / >90   RIGHT max / >45 / >60 / >90
     ala 0.80, no carve           34.4 / 0.555      147.2 / 35 / 24 / 6           142.0 / 34 / 19 / 1
     ala 0.80 + undercut carve    34.8 / 0.561      156.1 / 26 / 15 / 6            92.1 / 22 / 5 / 1

Right side 142.0 -> 92.1 with the over-60 count 19 -> 5. Left max up 8.9 deg but its over-45 count 35 -> 26 and
over-60 24 -> 15: the left step got shorter and more localised, not sharper. Breadth 34.4 -> 34.8, still in band.

THE PICTURE, 1:1 at 6M, jitter 4, crop (325,480)-(425,580) upscaled 6x: in the baseline the wing's outer edge is
a soft grey wash with no boundary; with the carve there is a lit roll down the wing's outer edge and a shadow
inboard of it, and the wing reads as a flange for the first time. That is the thing six swell builds could not
produce. Speckle is present in both frames, so both are measurement frames, not frames for Crets.

STILL WRONG: the left junction still steps at 156 deg (the carve relieved the right side far more than the
left, which is the 0.45 mm nose_x offset deciding which side crosses at a marginal junction); the dorsum still
reads as a slab; the tip and the alae are still separate balls. Next: the grid phase fix, then the lid.

## 09:00 - the grid phase fix: the delivered face is now exactly mirror-symmetric

Cause, as the survey lane found it: the extraction's bounding box put the grid origin off x = 0, so the two halves were
sampled at different phases. Fix in core/mass1.py (MSC_GRID_X0, default 1): snap the x origin to a multiple of h and
extend bmax to the next multiple, so a grid NODE sits exactly on x = 0. Costs at most one cell of window: the grid went
233 -> 237 in x.

Measured by mirroring every vertex through x = 0 and taking its nearest neighbour:

    build                        median      p90       p99      max
    before (auc.npz)             0.570 mm    0.816 mm  1.422    6.141
    after  (grid.npz)            0.000 mm    0.010 mm  1.408    6.104

The median and p90 collapse to zero, so the extraction is symmetric. The p99 and max do not move, and that is the
correct outcome: they are the DESIGN's own asymmetry - nose_x 0.45 mm and whatever else is authored asymmetric - not
sampling. Two days of bilateral comparisons were being read through a 0.57 mm phase error.

The nose on the same build (MSC_AUC and ALA_SCALE 0.80 now default): breadth 34.8 mm, ratio 0.561, LEFT max 178.0 with
6 edges over 90, RIGHT max 61.3 with 0 over 90 and 1 over 60. The right junction is now clean, which is the undercut
plus a symmetric sampling; the left at 178.0 is therefore design, not extraction, and is the next thing to look at -
most likely the 0.45 mm nose_x offset crossing a marginal junction on one side only.

## 09:16 - the lid: a mesh-space ridge is a null; moving the SHEET is what turns the surface

First the null, third instance of the same operator lesson. A ridge behind the margin was cut in the mesh at three
heights (0.4 / 0.7 / 1.0 mm, 2.0 mm wide, on two loop geometries): 124 to 175 vertices moved, maximum displacement
0.69 to 1.00 mm, and the 1:1 frame is indistinguishable from the baseline. A normal-direction ridge on a flat sheet
cannot make a surface that comes forward over an aperture.

The build that did change the read, on the symmetric baseline, is four parameters and no new geometry:
MSC_LID_D 0.3 -> 0.55 mm (margin crease depth), MSC_LID_W 0.9 -> 1.6 mm (crease width),
MSC_LID_RIDGE 0 -> 0.5 mm with MSC_LID_RW 1.6 mm (a roll behind the crease, so the fold has an upper edge),
MSC_LID_CLR 0.2 -> 0.45 mm (the lid sheet stands proud of the ball, which is the part that overhangs).

Lid box, |x| 18-44, y -85..-60, z 5-36, per-edge dihedral:

    build        n      p50    p90    p99    max      >25    >45
    baseline     5893   8.0    32.8   75.1   176.7     980    291
    lid build    5896   8.4    37.0   80.5   176.8    1124    398

More turning in the lid region, the maximum unchanged: a crease and a roll cut in, nothing sharpened at the extreme.
At 1:1 (6M, jitter 12) the upper lid now reads as a surface with a crease above it, and its edge casts a shadow onto
the ball that the baseline does not. The lower lid gains the same structure.

STILL WRONG, and it is the instrument rather than the geometry: the iris edge and the lower lid carry dashes that
survive jitter 12 (jitter 16 at 6M does not finish inside a 112 s call, so it needs two slices or 12M at jitter 8).
Both lid frames are measurement-only until that is resolved.

The lid build is /tmp/lid.npz, 143,979 vertices. The four values are NOT yet defaults - they wait on a judgement of
the frame.

## 09:22 - the iris-edge dashes are the eyeball's colour boundary, not speckle and not coincidence

The eyeball is ONE icosphere with per-vertex colour (eyes.py::eyeball: sclera / iris / pupil assigned by angle), so
there is no second surface at the iris boundary to z-fight. The stipple is the colour step following a level-6 vertex
grid. At level 7 on the same mesh, same camera, same crop, jitter 8, the iris edge is a clean circle.

Level 8 is refused by the renderer before allocating: 1.5M eye points plus the scene's 474k against a 1329 MB ceiling
at 800x800. Level 7 is the affordable fix and is now the default in scenes/eyes.py.

The dashes on the SKIN (above the upper lid, along the lower lid) are unchanged at level 7 and unchanged between
jitter 8 and jitter 12, so they are a different cause: either grazing speckle or the lid margin roll interpenetrating
the ball. The roll's centreline sits at EYE_R + LID_CLR = 12.7 mm with a 1.2 mm radius, so its inner face is 1.0 mm
inside the ball - the overlap is real. Separating the two needs a build with the roll pushed out 0.1 mm.

## 09:39 - the LoG is the wrong instrument for the lid fold, and the upper-band stipple is in the baseline

Controlled pair: baseline build and the lid build, both at eyeball level 7, same camera, same crop, 6M jitter 8. The
only difference between the two frames is the lid parameters.

    scale    upper lid band max / p99 / mean        lower lid band max / p99 / mean
    sigma 2  0.0503 / 0.0304 / 0.0040               0.0396 / 0.0245 / 0.0026
             0.0505 / 0.0305 / 0.0039               0.0407 / 0.0248 / 0.0026
    sigma 4  0.0099 / 0.0080 / 0.0013               0.0098 / 0.0066 / 0.0011
             0.0101 / 0.0080 / 0.0013               0.0090 / 0.0061 / 0.0011
    sigma 6  0.0049 / 0.0042 / 0.0006               0.0031 / 0.0022 / 0.0006
             0.0050 / 0.0042 / 0.0006               0.0026 / 0.0023 / 0.0006

The LoG does not move at any scale, and the lower band goes slightly down at 4 px. The frames are NOT identical: mean
absolute difference 0.84 grey levels over the eye crop, p99 11, max 119, 453 px over 8. So the lid change is real in
the pixels and invisible to the LoG. It measures how strong a line is; the change is an overhanging surface shading
the ball, which is a gradient and an occlusion, not a new edge. Do not use the LoG to judge the fold.

Related caution: the LoG's maximum in the upper band sits in the stipple band, which is noise, so the survey's 0.096
"strongest line on the face" figure was probably measuring that noise rather than the lid.

The upper-band stipple itself, measured four ways: baseline 429 px over threshold (rms 5.53), lid build 527 (5.43),
12M points 424 (5.22), ball pushed back 1 mm 494 (6.46). It is in the baseline, so it is not the lid, not the lid
roll overlapping the ball, not the point budget and not the jitter. Known fault, unresolved; the lever is mesh
resolution in that band (pitch coarser than the feature), same argument as the pores.

## 09:54 - the lid crease was starved by the cell size; density in the band fixes the picture and still not the LoG

Measured first, before changing anything. Edge length on the delivered mesh:

    band          edges   median   p90    p99    max
    eye band       5897   1.70 mm  2.32   2.57   3.05
    lid margin     2096   1.64 mm  2.21   2.57   2.84

The crease is 1.6 mm wide against a 1.70 mm median edge, so the groove was narrower than one edge and the mesh
averaged it into a wash. That is the same arithmetic that refused the 1.0 mm rolled fillet on the ala at 08:47.

Fix: MSC_LID_REFINE (default 0, =2 tested) calls refine1.refine around the TRUE lid_loop rim before the margin crease
is cut - two 1-to-4 passes, cell 1.7 to 0.43 mm, radius 10 mm, local to the band. Faces 288,145 -> 366,268, verts
144,049 -> 183,112. Note refine1 refuses an unsound mesh by default and this one has 2 boundary edges and 1
non-manifold edge from the extraction, so it runs with allow_unsound=True and the defect is pre-existing, not new.

    scale    upper-band LoG max / p99 / mean, baseline -> refined      frame diff vs baseline
    sigma 2  0.0503 / 0.0304 / 0.0040 -> 0.0503 / 0.0299 / 0.0041     mean 1.06, p99 14, max 131, 670 px > 8
    sigma 4  0.0099 / 0.0080 / 0.0013 -> 0.0100 / 0.0079 / 0.0013     (coarse crease was 0.84 / 11 / 119 / 453)
    sigma 6  0.0049 / 0.0042 / 0.0006 -> 0.0050 / 0.0043 / 0.0006

Density bought 26 per cent more pixel change and nothing in the LoG, so the crease WAS starved (the geometry was the
problem) AND the LoG is not the instrument for it. At 1:1 the upper lid now has a crease above it running from the
inner corner over the lid, the surface above the crease comes forward, and the lower lid has a line.

The stipple band is unchanged by density (rms 6.00 -> 5.97, 509 -> 571 px over 6), so it remains its own fault.

## 10:30 The lid drape as a swept band, and the seam map

THE DRAPE IS NOW A SWEPT BAND. The lid sheet was six rings of thirty separate ellipsoids with radii running 1.8 to 4.3 mm
against a 0.45 mm clearance, so every ring stood about a millimetre proud of the sheet: a lattice of 180 blobs, and a
lattice cannot carry a continuous feature. The rings are now closed continuous tubes, 48 samples, 10 rings, 1.0 mm
radial step, band radius 0.62 mm so consecutive rings overlap by 0.24 mm, thinning from the margin roll's 1.6 mm over
the first three rings (MSC_LID_TUBE=2, MSC_LID_TUBE_R, MSC_LID_TUBE_TAU). Clearance held at LID_CLR.

  radial height profile at the eye centre, z 22 to 34 mm (front surface y, mm, 0.8 mm bins):
    blobs   -77.6 -81.9 -80.2 -86.8 -86.4 -85.0 -83.8 -82.7 -81.7 -80.5 ...
    swept   -76.9 -82.9 -82.3 -81.9 -81.4 -80.9 -84.2 -83.2 -82.2 -81.3 ...
  The blob build jumps 6.6 mm backward between z 26.0 and 26.5 and wanders after; the swept band is monotone from
  24.5 to 33.5. Refinement cannot manufacture that collapse.
  Frame, identical 4x crop and filter, upper band: rms 1.67 -> 1.30, pixels over 6: 1522 -> 1024.
  Lower band unchanged: 1.21 -> 1.21, 544 -> 599. Boundary edges within 30 mm of the eye centre 8 -> 6, none closer
  than 10 mm, so the seam at the rim holds.

TWO INSTRUMENTS RETIRED, BOTH AGAINST A KNOWN NULL. (1) The LoG is flat at sigma 2, 4 and 6 across a lid change that
moves the frame by 0.84 to 1.06 grey levels. (2) The vertex-normal-versus-one-ring-average table is invalid in the
refined eye band: the same region reads 10.18 on the unrefined baseline and 5.81 on the refined build, a factor of two
from refinement alone, so at 0.43 mm cells it measures triangle-scale normal noise, not the surface.

THE LOWER LID IS NOT THE DRAPE. Its radial profile is identical between the two builds to 0.1 mm across 20 bins, and
its frame numbers do not move, so the drape's lower rings are buried in the cheek and the skin under the lower lid is
the head mass's own surface. Cell size is not the explanation either: local edge length there is 0.44 mm median, the
same as the upper band.

THE SEAM MAP. One measurement per edge: the angle between the two face normals either side of every mesh edge
(525,759 two-face edges). 58,816 over 5 deg, 16,251 over 20, 8,600 over 30, 1,745 over 60. Clusters over 25 deg:
n=2274 at (34.2,-79.3,22.2) median 40.3; n=835 at (-31.3,-80.9,25.6) 38.0; n=630 at (-43.7,-73.8,20.9) 40.5;
n=569 at (37.1,-61.3,22.5) 41.6; n=419 at (-30.6,-67.5,18.5) 49.8; n=371 at (0,-100.8,-60.5) 44.8 (nose base);
n=339 at (-0.1,-103.1,-72.0) 45.2 (nostril sill); n=324 at (133.8,35.2,-284.7) 37.5 (shoulder).
The visible rims are one line: the orbital rim from the temple across the upper cheek, plus the nose base.

  region                 edges   median   p90    p99    max    >25deg  >40deg
  skin under lower lid    1665     0.54  10.53  19.77   21.9       0       0
  lower lid margin        2739     0.00  17.07  38.60  149.6     138      22
  skin above upper lid    4024     0.00   7.24  25.99  174.4      41      20
  orbital rim / temple   27525     0.04  23.91  84.33  178.3    2605    1222
  cheek                    771     1.38   3.85   5.78    7.2       0       0
  forehead                3624     1.57   3.26   5.00    8.1       0       0

So the lower-lid stipple is not on a seam and not on a crease: no edge under the lower lid is sharper than 21.9 deg.
Neither is the forehead corduroy (8.1 deg maximum). Only the lid margins and the orbital rim are seams. The remaining
stipple has to be answered by shading, not by fusion.

## The lid stipple, parked (Dec 7, 11:13)

WHAT IT IS. Two faults summed, and the box metric has been counting both as one.

1. Bleed off the aperture rim. Eye-labelled pixels sit on the lid a pixel or two outside the visible eye, joined to
   the aperture by one-pixel chains. Hiding the eyeball parts removes them, so they are the globe's points winning the
   depth test where the lid is grazing and thin in points.
2. The eye material's own albedo. The material pass darkens the iris and limbal ring and warms the sclera, so every
   eye pixel that does win a speck of lid is far more visible than a flat grey ball would be. With the material off
   and nothing else changed, the same boxes read 186 px upper and 130 lower against 388 and 303.

THE RE-BASED NUMBERS. Same crop (455,265)-(625,435), same 6M build, boxes upper (470,295,620,345), lower
(470,355,600,400), 5x5 median residual, rms and count over 6 grey levels:

  frame                                        upper        lower      aperture vs no-eyes
  shipping build (material on)              4.87 / 388   4.73 / 303          4773
  eye material OFF (pure depth bleed)       5.53 / 186   3.30 / 130          3888

Every earlier reading of this box - 1001 px, the 321 that survived hiding the ball, the 295 with the geometric mask -
was taken with the material on, so each is a reading of the two faults summed. The honest upper-band bleed figure is
186, not 388.

ELIMINATED, each by measurement on the same crop:

  relief layers OFF (MSC_LAYERS=none)          null
  flat light (MSC_FLATLIGHT=1)                 null
  coverage forced solid                        null
  curvature roughness OFF                      null
  density halved to 1.8 points/pixel           upper worse 1.30 -> 2.28, lower unmoved
  cell size / lid refinement                   stipple unchanged (6.00 -> 5.97 rms)
  hole fill after compositing                  filled 2 px of 7,500: the specks are not holes
  geometric foreground protection              295 / 7 but aperture 4,773 -> 21,589, rejected
  per-part depth bias 0.5 mm                   829 / 635, aperture 4,506, rejected
  isolated-pixel repair on part labels         346 / 332, aperture 4,759: only 145 of 6,239 eye pixels are
                                               disconnected islands, the specks hang off the rim
  lid clearance 0.9 mm                         399 / 299, aperture 4,679, and a lid floating 0.9 mm off the globe

The pixel rule is why density tests were void: the renderer allocates 0.9 points per pixel, and this frame demands
about 481,000 points against a 6,000,000 budget. Budget comparisons measure nothing here.

STATE. The isolated-pixel repair and the geometric protection exist only in the renderer worktree at /tmp/ri, not
committed. Committed and defaulted off: the per-part depth_bias in core/shade1.py and the hole fill in
scripts/render2.py. Builds: /tmp/band.npz (shipping), /tmp/clr9.npz (0.9 mm clearance). Frames under /downloads/msc/:
base_eye_new.png, nomat_eye_new.png, iso2_eye_new.png, clr9_eye_new.png, noeyes_eye_new.png.

NOT DONE, and the first thing when this is picked up: the compositor-side repair that would actually reach these
pixels is a conditional erosion of the aperture fringe (an eye pixel whose 3x3 is majority skin gives way to the skin
vertex), not a connectivity test. That was not built. The trade is one or two pixels of aperture rim for the specks,
and the aperture count has to stay near 4,773.

## The vault fillet is inert (Dec 7, 11:40)

The orbital rim's ledge sits where the vault mass meets the brow's 14 mm blend, and the vault is added with fillet 0.
Putting a radius on it changes nothing: mass1.fillet_fuse unions with skin1.fillet_union over radii[1:], and its
docstring says "radii[0] unused", because the first field is the base and has nothing to blend against. The vault is
field 0.

Proof, both ways. A capture harness on _head() reads the radius that actually reaches the fusion: MSC_VAULT_FILLET=0
gives 0.0000 at index 0, =10 gives 0.0100, =16 gives 0.0160. And the meshes: /tmp/fil10.npz and /tmp/fil16.npz are
identical byte for byte, md5 bbc304a8ba1b1d6285494d7258056757, 175,173 vertices, 350,394 faces.

So the rim numbers quoted at 11:31 (2,274 -> 1,301 largest cluster, 7,962 -> 7,747 in the box) are NOT the fillet and
are void as a fillet result. They are a difference between the shipping build /tmp/band.npz (175,231 v) and the current
code (175,173 v), and it is confined to one region: 5,975 vertices, bbox x -51.8..50.1, y -89.0..-55.9, z 7.0..34.3,
centroid (1.9, -78.9, 22.0), max displacement 1.34 mm. That is the orbital rim band and nothing else. Not yet
attributed; the candidates are the vault's own radii under the MSC_VAULT branch and an env difference between the two
sessions. Rebuild the baseline with today's exact env before quoting a rim number again.

A CACHE FAULT CAUGHT IN THE ACT, the sixth of the family the file already warns about twice. The whole-build cache key
(/tmp/head_cache_<key>.npz) did not name MSC_VAULT_FILLET, so the 16 mm attempt returned the 10 mm mesh in 156 ms with
no slabs built. The knob was then dropped rather than committed inert: while the vault is field 0 there is no input for
the key to name, and a dead knob in a builder is how the next person loses an afternoon. When the vault is reordered so
its radius is used, the value goes into the cache key in the same commit that adds the knob - not after. The slab
signature likewise does not carry the fillet radii of masses outside its payload list; a fresh MSC_SLABDIR is what has
kept that from biting so far.

WHAT A REAL BLEND NEEDS, for the decision: add the vault later in the union so radii[i] is used, or move the mass so
the step is smaller, or lower the brow's 14 mm. Each changes the surface at the rim; none is a radius to keep turning.

## The orbital rim is the brow, not the vault (Dec 7, 12:31)

The 11:03 attribution was made against a shortlist of large masses and a shortlist cannot find an owner. Every field in
the union was evaluated at the ledge point and at the point 2 mm above it - all 115 of them:

  P1 (x 40, y -65.2, z 20)   minimum BROW 3.40 mm   vault 14.87 mm
  P2 (x 40, y -73.8, z 22)   minimum BROW 2.56 mm   vault 21.36 mm

The brow is head_masses.py:434, E((0,-0.070,0.030), (0.046,0.014,0.013)) with BROW_F 14 mm. It owns the ledge and the
shelf above it. The vault owns neither and is 15 and 21 mm away, so no taper on that field can reach the surface there,
and moving the vault would not touch the ledge.

The 40 degree turn is therefore the brow's own fillet: its front reaches y -92 at the ledge where the surrounding
surface is at -80, and the 14 mm blend is what turns between the two. Candidate fixes are all on the brow - its ry
(14 mm, lowered from 22 for the nasion), its z, or its fillet - and none is authorised.

## The mouth corner is sub-cell (Dec 7, 12:31)

Dihedral along the upper vermilion border, max within 0.6 mm of each sample every 4.1 mm: 11.6 deg at the left corner,
60 to 95 through the body of the border, 13.3 at the right corner. The border stops at both ends, as suspected.

The reason it cannot turn is resolution: at the commissure the six nearest vertices are 4.19 to 4.51 mm away and the
local median edge is 4.48 mm. A mouth corner is about a millimetre across and the mesh there is 4.5 mm, so the corner
is smaller than one cell - the same finding as the lid crease at 1.7 mm cells, which only became visible at 0.43 mm.

First step is therefore a local refine at the commissure, then the dihedral re-read. A shape change may not be needed.

## LAW (verbatim, parent, Dec 7 12:31): never attribute a surface from a shortlist of the obvious candidates; evaluate every field, and let the minimum tell you

The 11:03 attribution of the ledge to the vault was made by comparing the masses near the point that looked big enough
to own it. A shortlist cannot find an owner: it can only return one of its own members. Evaluating all 115 fields at the
ledge moved the owner from the vault, 14.87 mm away, to the brow at 3.40 mm - a field the shortlist never contained.

The rule, for every attribution from now on: list no candidates. Evaluate every field in the union at the point, order
them by signed distance, and let the minimum name the owner. The second and third matter too - the gap between them is
a fact about the junction, and a 3 mm first-to-second gap says the surface there is one field's, not a blend.

An attribution is a measurement, so it carries the same duty as any other: point the instrument at an answer that is
known before trusting it on an answer that is not. A shortlist has no known-null.

## The commissure refine: the ends do not come up, and the taper is why (Dec 7, 12:35)

MSC_CORNER_REFINE=2 refines around the upper border crease's own two ends before the crease is cut - the lid's operator
applied at the mouth corner, to 0.43 mm. Density within 4 mm of the crease end: 28 vertices and a 1.69 mm median edge
before, 309 / 337 vertices and 0.43 mm after. The refine lands exactly where it was asked to, so the read below is a
read of the corner at four times the density.

Dihedral along the same curve, same instrument on every mesh (max within 0.6 mm of each of the 15 samples, every
4.1 mm):

                       left end   right end   body max   body median-of-max
  shipping (m31)         17.0       13.3       151.9        70.5
  0.43 mm refine         13.5       14.4       168.8        70.3

The ends do not come up. Density was not the fault, so this is a real null and not an instrument failure.

The cause is the operator's own taper. crease_field.crease fades the depth by smoothstep(0, taper, u) * smoothstep(0,
taper, 1-u) at taper 0.25, so over the last quarter of the curve - 6 mm of a 49 mm border - the depth goes to zero by
construction. A groove whose depth goes to zero has no wall to turn, at any resolution. Proven by changing only the
taper at the refined corner (MSC_MOUTH_BTAPER 0.25 -> 0.06, a 3 mm fade):

  taper 0.06             67.8       25.8       168.8        75.1

The left end now sits inside the body's family; the right end rises to 25.8 and does not reach it. The outermost bin
(|x| 24.7) stays low at both corners under every setting, because that is where the curve stops: a groove must end
somewhere, and its last vertex cannot turn.

CORRECTION to the 12:31 entry: the 4.48 mm there was the distance from the commissure point to its six nearest
vertices, not the local edge length. The local median edge at the crease end is 1.69 mm, the base cell. What that
number did find is that the corner point had no vertex within 4.2 mm of it - the corner itself was unsampled - which
is what the refine fixed. The edge length was never 4.48 mm.

Also: this instrument reports 17.0 at the left end on the shipping mesh where the 12:31 read gave 11.6. The bin edges
differ between the two scripts; every row above comes from the one script, so the rows are comparable to each other and
the 11.6 is not comparable to them.

STILL WRONG after the refine: the refine put a 168.8 deg spike at x -17.6 (16 edges over 20 deg, against 45.0 and 7
before) - a sliver in the transition stitching, not shape, and it is there at both tapers. And the two corners are
asymmetric at the same taper, 67.8 against 25.8, so the border does not meet its two commissures the same way.

## The brow argument: extent, not depth and not z - and the ledge's own surface is the lid (Dec 7, 12:36)

Argued from the two curves that set a ridge's height, not from a candidate list. The brow's front line and the vault's
surface at the same height, measured at x 0, 8, 16, 24, 32, 36, 40, 44:

  x mm            0      8     16     24     32     36     40     44
  brow front y  -84.0  -83.9 -83.1  -81.9  -80.1  -78.7  -76.9  -74.1
  vault  front y -80.2  ...   -74.6   ...   -58.6   ...   -47.7  -41.6
  ridge height    2.8    3.7   6.4   11.0   16.7   19.8   22.7   24.9

The brow's front recedes 7.1 mm from the midline to x 44. The bone at the same height recedes 32.5 mm to x 40. A ridge's
height is the gap between those two curves, so the ridge GROWS to the outside - 2.8 mm at the midline, where a real
supraorbital ridge is 3 to 6 mm, and 22.7 mm at x 40, four to seven times a real one. That is the opposite of a brow:
heavy over the inner orbit, fading into the temporal crest.

Which of the three, by measurement rather than by preference:

  z:  the brow's centre moved up 6 mm changes the height at x 40 from 22.7 to 22.1 - 0.6 mm. Inert.
  ry: the depth sets the midline height, which is already right at 2.8 mm; lowering it flattens the part that is correct.
  rx: the extent alone moves the lateral end. rx 46 -> 40 takes x 40 from 22.7 to 16.9 and x 36 from 19.8 to 17.6,
      midline unchanged at 2.8. rx 36 takes x 36 from 19.8 to 12.7, midline unchanged.

So the extent is the fault, and even rx 36 leaves 12.7 mm at x 36 - twice a real ridge - because the deeper cause is
that one ellipsoid's front line is nearly flat in x while the bone curves away under it. The construction fix is a brow
whose depth falls off in x faster than the vault does, not a narrower ellipse with the same flat front.

CORRECTION, and it has to land before any build: at x 40 the visible surface is not the brow. The surface point
(40, -81.6, 20) is 0.83 mm from the lid mass (field 80) and the brow is 8.06 mm behind it; at (40, -81.8, 30) the lid
stands 4.9 mm in front of the brow's own front at -76.9. The brow was the minimum at P1 only because P1 sits at y -65.2,
16 mm inside the surface. So the ledge at x 40 is the lid mass's outer end with the brow's buried front behind it, and
the 14 mm blend between them is what turns. Shortening the brow's extent moves the back of that step forward and
reduces it; it does not remove the lid's own overhang.

Second fault in the same box, unfixed and not yet attributed: the 8 x 12 mm box at x 40, z 20 carries 949 edges over 35
deg, most of them at 172 to 179 deg, centred on x 41 to 44 at the lateral canthus. That is a near-folded lid margin,
not a soft turn, and it may be what reads as the ledge.

## The lateral-canthus fold is a junction between the lid-margin balls and the brow's 14 mm fillet (Dec 7, 12:37)

All 60 highest-dihedral edges in the x 40, z 20 box were attributed by evaluating every field at each edge midpoint.
The nearest pair, counted over those 60: fields 82 and 83, 32 times; the brow (field 6) with 82, 10 times; the brow with
15, 7 times; 82 with 89, 4 times. The two most folded edges:

  178.9 deg at (41.4, -72.6, 24.5)   brow #6 +0.91 mm   #82 +1.43 mm   #83 +1.97 mm
  176.5 deg at (43.1, -72.6, 16.8)   #82 -0.35 mm      #83 +1.68 mm   #89 +2.70 mm

Fields 80, 81 and 82 are 2 mm-radius masses whose own minima sit at the lid margin, (41.9, -80.0, 18.1) and (20.0,
-75.0, 13.8): they are the lid-margin ball chain. The fold is where that chain meets the brow's 14 mm blend, and the
midpoints sit 0.9 to 1.4 mm OUTSIDE every field's own surface - the surface there is the fillet's, not any mass's. So
the fold is made by the blend, the same way the vault blend added surface at the rim rather than removing the turn: a
14 mm blend radius meeting a 2 mm ball has no form to blend and doubles the surface back.

That is a junction fault, and it is the same rule as the fillet that deleted the form it was wider than.

## The lateral-canthus fold, attributed over every field, and it is the lid's ten rings (Dec 7, 12:38)

Global census on the shipping mesh: 525,589 edges, 6,221 over 35 deg, 554 over 100 deg, 252 over 150 deg. The eight
largest fold clusters are all at the two canthi - (41.9, -72.8, 16.7) 39 edges, (-36.6, -77.1, 14.7) 32, (41.7, -72.3,
24.2) 27, (-42.8, -78.1, 22.5) 25, (-38.0, -64.6, 18.8) 17, (36.0, -79.5, 29.2) 16, (41.2, -77.5, 25.9) 15, (-37.9,
-62.6, 18.6) 12. Bilateral and symmetric, so it is construction, not an accident of one build.

Every folded edge in the canthus box was attributed, all 1,455 of them over 35 deg, by evaluating all 107 fields at each
edge midpoint. Nearest field: brow #6 461, #82 384, #83 211, #80 144, #15 136, #11 56, #89 22, #81 11, #84 10, #85 12,
vault #0 8. Nearest PAIR: 82/83 176 and 83/82 145 (12 and 10 per cent), 6/82 143, 80/81 135, 6/15 126, 6/83 113,
15/6 88, 82/11 57, 82/80 56, 82/89 53.

The folded midpoints sit a median 0.87 mm outside the nearest field's own surface, and the first-to-second gap is a
median 1.36 mm with a tenth of them within 0.17 mm. So most of the folded surface is the blend's, not any mass's, and
the tenth with a 0.17 mm gap are true union seams.

Fields 80 to 99 are the lid's tube chains: ten closed capsule rings per eye, each added with a 2 mm fillet radius. Their
own surface is exposed by 34 to 115 of 300 sample points each, and four of the twenty are fully buried. So the eye margin
and its drape are still ten separate rings plus the margin roll, and the fold is where those rings meet each other and
the brow.

THE MECHANISM. Consecutive rings sit LID_STEP 1.0 mm apart across the canthus and LID_BSTEP 0.7 mm apart over the top,
and each tube has LID_TUBE_R 0.62 mm, so the rings lap by 0.24 mm at the canthus and 0.54 mm over the top. The margin
ellipse's radius of curvature at its end is about B^2/A = 2.6 mm, against a 1.0 mm ring spacing: at the canthus the
groove between two rings is turned back on itself faster than the lap can bridge, so the seam folds instead of forming a
valley. Measured by region, the same seam is a valley and a fold in different places: edges over 35 / 100 deg are
879 / 108 at the outer canthus, 108 / 29 over the upper lid, 181 / 11 at the inner canthus, 3 / 2 under the lower lid.

FIX ARGUMENT. A 2 mm fillet is already passed to the union for each ring and it cannot help: two tubes of radius 0.62 mm
lapping by 0.24 mm have no room for a blend, so the seam is a knife edge by construction. Two routes. (1) One swept sheet
for the drape, its cross-section swept once instead of ten rings, which is the construction answer this project has now
reached five times and the only one that removes the seam. (2) A ring-overlap test first, LID_TUBE_R 0.62 -> 0.90, one
knob and one build, which does not remove the seam but shows whether the lap is the cause by cutting the fold count. My
reading is (2) is worth one build as the proof and (1) is the fix.

## The one-surface drape, built: it fixes the lid and breaks the canthus (Dec 7, 12:47)

MSC_LID_SHEET=1 replaces the ten tube rings with one ellipsoid over the same footprint: 22.0 x 0.62 x 13.1 mm at y -72.6,
1.24 mm thick, same clearance and same thickness as the ladder, one change. Both sheet knobs are in the cache key in the
same commit (2b179f48); 136 env vars, none missing.

CENSUS, same boxes, same instrument:

                            over 35 deg      over 100 deg
  global m31 / sheet        6221 / 6097      554 / 487
  outer canthus             879 / 798        108 / 67
  inner canthus             181 / 182        11 / 7
  upper lid                 108 / 2          29 / 0
  lower lid                 3 / 4            2 / 2

The ring seam over the upper lid is gone: 108 to 2 and 29 to 0. The outer canthus fold is cut by 38 per cent and not
removed, and the inner canthus and the lower lid do not move.

THE FRAME SAYS WHY, and it is worse than the numbers: at the outer canthus the sheet's own edge is now an exposed rim
behind the lid, reading as a hard pale plate, and there is a pinhole at the corner where background shows through. The
flat lens replaced the wrong part of the ladder. The ladder's outer rings lie flat at y -LID_CLR, but its inner rings
ride the eyeball to y -85.6, and THOSE are what close the aperture's rim against the ball. Removing them opened the
corner, and the lens's edge became a visible rim.

So the sheet has to be a shell ON the ball, radius R + clearance, not a flat lens. mass1 has no shell primitive: it has
ellipsoid, tube and column, and prof/bulge only scale radii. The next build is either a shell term in mass1 (radius
R + clr with a thickness, exact) or an ellipsoid concentric with the globe whose front is cut back to R + clr, and it
must keep the rings' ball-riding behaviour or the corner opens again.

The result stands as measured: one surface fixes the seam where the surface is flat and exposes a rim where it is not.

## RULE: a flat wall thinner than a cell is not built at all; a rounded one of the same size survives (Dec 7, 12:51)

Measured on the lid drape, three meshes at h 1.7 mm. Ten tube rings of 0.62 mm radius: folds 487 over 100 deg. One flat
lens 1.24 mm thick: 2652. One shell with a 1.24 mm wall: 2652-class, 13035 edges over 35 deg.

The wall and the tube are the same thickness. The tube survives because a capsule is curved, so marching cubes still has
a curved iso-surface to place vertices on; a flat wall has no curvature to hang a surface on and aliases into slivers.
So the cell-size rule has a second half, and it is the half that decides whether a sheet can exist at all:

  a FEATURE thinner than a cell must be ROUNDED to survive; a FLAT one thinner than a cell is not built at all.

Consequence for every sheet in this head: a sheet is a flat thing by nature, so a sheet's thickness is a fuse-density
requirement before it is a shape decision. At h 1.7 mm nothing flat under about 2 cells (3.4 mm) will come out; at
0.43 mm the floor is about 0.9 mm. The refine runs after the fuse and cannot rescue what the fuse never resolved.

## The shell term: built, measured, and it is sub-cell - sheet parked at 0, the ladder stays (Dec 7, 12:50)

mass1.shell(center, radii, thickness) is new: the set of points within thickness/2 of an ellipsoid's surface, |d| - t/2
with d the ellipsoid's own distance. Tested on its own before any build: wall 11.9 to 13.1 mm for a 12.5 mm radius and a
1.24 mm wall, centre +11.9 mm (the hollow), zero at both faces. Exact enough for the mesher.

MSC_LID_SHEET=2 builds the drape as one shell with the ladder's footprint and the globe's depth, mid-surface at
EYE_R + LID_CLR on the y axis so the inner edge sits at radius plus clearance and not at a fixed y:
22.0 x 12.7 x 13.1 mm, wall 1.24 mm. Census, same boxes, same instrument:

                     over 35 deg            over 100 deg
  m31 / sheet1 / sheet2       m31 / sheet1 / sheet2
  global            6221 / 6097 / 13035     554 / 487 / 2652
  outer canthus      879 / 798 / 990        108 / 67 / 191
  inner canthus      181 / 182 / 447         11 / 7 / 83
  upper lid          108 / 2 / 177           29 / 0 / 37
  lower lid          3 / 4 / 1               2 / 2 / 0

Worse than both, everywhere. The reason is the wall against the cell: 1.24 mm at h 1.7 mm is less than one cell, and a
flat wall thinner than a cell aliases into a mess. The ladder's tubes were the same diameter and survived because a
capsule is rounded, so marching cubes still finds its iso-surface; a flat wall has no curvature to hang the surface on.
The lid refine to 0.43 mm runs AFTER the fuse, so it cannot rescue a wall the fuse already failed to resolve.

THE PINHOLE, counted directly as background-coloured pixels inside the eye box, flat background 127/127/127, within 12
levels of it: m31 5 px, sheet v1 22 px. So the lens quadrupled the pinhole. That is the number that would have made the
frame unshippable whatever the fold census said.

DECISION, per the timebox: sheet parked. MSC_LID_SHEET defaults to 0 and no shipping env sets it, so the ladder is the
line and the shipping mesh is unchanged. The shell primitive stays in mass1 because the fault is the wall thickness
against the cell, not the primitive: a shell is still the right form for a lid, and it will resolve at a cell finer than
its wall, which is a density question for the fuse and not a shape question.

Next: the nose. Do not build it in this run.

## The nose read: the dorsum is a straight line of spheres, and the tip and alae are three balls on the end (Dec 7, 12:52)

Every field evaluated at seven probe points on the shipping mesh, no shortlist. The front surface of the nose at those
points belongs to five different fields:

  probe                              owner (+mm)        next
  tip        (4.3, -116.2, -12.1)    #30 +1.57          #29 +3.42
  dorsum z -5  (0.8, -114.4, -5.1)   #29 +2.70          #28 +2.89   <- 0.19 mm gap
  dorsum z -15 (0.9, -115.9, -15.1)  #29 +2.39          #30 +3.98
  dorsum z -25 (0.8, -113.7, -24.0)  #32 +0.94          #29 +5.85
  dorsum z -35 (0.9, -109.7, -34.0)  #32 -0.04          #35 +13.11
  ala right  (15.1, -103.6, -27.3)   #33 +1.86          #32 +2.10   <- 0.24 mm gap
  ala left  (-14.9, -103.5, -27.3)   #34 +1.70          #32 +2.29   <- 0.59 mm gap

What the source says those fields are. Fields 27 to 31 are consecutive members of a chain of 13 spheres, and the chain's
front points lie ON a straight chord by construction - head_masses.py line 481, nasion y -90.5 mm at z 30 to tip y
-114.0 at z -12, with the comment "the front lies on the nasion-tip chord by construction, so there is no curve to get
wrong - the line is the input". So the dorsum is a slab because it is literally a straight line of spheres. Field 32 is
the tip ball, E((nx, -0.099, -0.026), (0.0135, 0.014, 0.0125)) with a 10 mm fillet. Fields 33 and 34 are the alae, each
E at +-11.8 mm with ALA_F 7 mm - a fillet wider than the form's own smallest radius, 6.8 mm, which is the mode that
deletes a form.

So the frame's two reads are two facts, not one: the dorsum is a separate mass with a flat front by construction, and
the tip and the two alae are three ellipsoids stuck on the end of it. The near-ties at the dorsum (0.19 mm) and at each
ala (0.24 and 0.59 mm) are the seams where those parts meet, and a seam with a 0.2 mm gap is a junction, not a blend.

THE ONE-SURFACE VERSION, and the code already has half of it. NOSE_TUBE=1 makes the dorsum one swept capsule chain
instead of 13 spheres, and NOSE_WALL=1 (already on in the shipping env) gives the rolled shoulder. What is missing is the
tip and the alae: they must be part of the same swept form rather than three balls with a 7 mm fillet. That is the build
to argue next, and it is the same move as the mouth and the lid margin at the scale where it shows.

## The nose as one surface, first build: one field owns the whole front, and the base is now a notch (Dec 7, 13:01)

MSC_NOSE_ONE=1 continues the dorsum's swept chain past the tip and out into each ala on the SAME polyline: nasion to tip
(r 4 to 9 mm), under the tip, base, right ala, back through the base, left ala (r 6.8 mm at the ala points, keeping the
old outer extent of 11.8 + 6.8 = 18.6 mm a side). The tip ball and the two ala ellipsoids are not built. One knob, one
build, everything else as shipping.

JUNCTION GAPS, first-to-second field distance at the same probes (before -> after):

  tip            1.85 -> 2.81 mm
  dorsum z -5    0.19 -> 2.04 mm
  dorsum z -15   (0.19-class) -> 1.88 mm
  dorsum z -25   5.85 -> 8.11 mm
  ala right      0.24 -> 11.01 mm
  ala left       0.59 -> 11.01 mm

And the owner: field #17 owns the tip, all three dorsum probes and both alae. One mass owns the whole front of the nose.
The alar gaps of 11 mm mean no second surface is anywhere near the wing.

SEAM CENSUS, nose box |x| < 26, y < -80, z -55..12:

  over 35 deg  350 -> 231
  over 100 deg  17 -> 4
  over 150 deg  12 -> 2
  max          178.0 -> 151.9

PROFILE, midline front y against the nasion-tip chord: z -5 dev -4.32 -> -3.98, z -15 dev -0.22 -> -0.10. The dorsum is
still a straight line, 4 mm proud of the chord at the tip's own swell and 0.1 mm off it in the middle. The tip does not
yet stand proud of the dorsum in profile, which is the next shape question and not a junction question.

THE FRAME IS WRONG AT THE BASE, and the numbers do not see it. The wings read as two horizontal lobes with a notch
between them at the columella, because the chain's return leg passes through the base and both alae are the ENDS of the
chain, so each wing ends in a hemispherical cap - the ball again, in a new place. The dorsum and tip are right; the base
is not.

Next: the chain must pass THROUGH each ala and continue, or the ala must be the middle of the chain and not its end. And
the alar breadth must be re-measured with head_norms (34.8 mm before), which did not fit in this run - the 51.8 mm in the
quick box is cheek-dominated and identical between the two builds, so it says nothing.

## The nose chain through the ala: breadth back in band, the notch stays (Dec 7, 13:16)

The chain now goes out through each ala past its widest point and turns UP and IN to a 3.5 mm root at the alar crease,
(15.5, -90.5, -25), so it disappears into the cheek instead of closing on itself. The ala radius drops 6.8 to 5.8 mm.

  build                    nose_breadth   seams >35 / >100   front by z (-5, -10, -15, -20, -25)
  m31 (13 spheres+balls)   34.8           350 / 17            -114.4 -116.0 -115.9 -114.9 -113.7
  n1  (chain, ala = end)   36.8           231 /  4            -114.1 -115.9 -115.8 -114.7 -113.1
  n3  (chain through ala)  35.0           266 /  4            -114.1 -115.9 -115.8 -114.7 -113.1

Breadth is back: 36.8 to 35.0 against 34.8, in band. The seam count sits between the two, 266 against 350, and the
>100 count stays at 4.

PROFILE, corrected sign: more negative y is further FORWARD, so the 13:01 "-4.0 mm at z -5" was 4 mm in front of the
chord, not behind it. The real profile fault is different and the table shows it: the frontmost point of the nose is at
z -10 in all three builds, and the tip at z -5 is 1.8 mm BEHIND it. The ridge peaks above the tip, so the nose has no
tip prominence - it is a straight run that ends. That is a shape fault in the chain's radii, not in its path.

THE DARK REGION UNDER THE COLUMELLA is not a hole this build made: the same box holds 1,691 background pixels on m31 and
1,699 on n3, and both meshes carry the same 8 boundary edges and 4 non-manifold edges, which are pre-existing. It is the
nostril openings plus the shadow of the notch.

STILL WRONG: the notch between the wings at the base persists, and the wings read as flaps standing off the dorsum
rather than as the end of one roll. Better than n1, not right.

INSTRUMENT NOTE: the close-up camera (MSC_CPOS/MSC_FOV) did not finish inside this run - the renderer's pixel rule scales
with depth, so a close-up at fov 12 demands far more points than the standing frame. The nose crops here are 3x crops of
the standing 800 x 800 frame, which is not the same instrument.
