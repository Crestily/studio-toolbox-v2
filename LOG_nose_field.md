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
