# Ear: one-surface build (MSC_EAR_ONE)

Flag: `MSC_EAR_ONE` (default 0). Off in every shipped frame. Build:
`MSC_EAR_ONE=1 MSC_EAR_REFINE=0 MSC_SLABS=2 MSC_SLABDIR=/tmp/scE3` -> 16.2 s, 187,794 verts.

## The four numbers

1. RIM CONTINUITY (15 probe points around the helix arc, own distance, own body):
   shipped: median +6.18 mm, range +0.97 .. +19.81 mm, ownership alternating between
   bodies around the arc.
   one-surface: median -0.00 mm, range -2.42 .. +0.25 mm, **all 15 points on one body**
   (the 3.0 mm-fillet helix tube). Alternation gone, not reduced.
2. BOWL OWNER DISTANCE (6 points inside the concha):
   shipped 4.4 .. 10.1 mm. one-surface 0.00 .. 0.01 mm on 5 of 6 points (all on the
   concha plate, c(+67,+38,-6) r(5,11,13)), the 6th on the antihelix at 0.00.
   The concha is now a shape, not a gap.
3. POSTS: antihelix is three 1.6 mm tubes (stem + superior crus + inferior crus,
   fillet 2.0) fused as folds; tragus is one ellipsoid. No balls left in the field.
4. SILHOUETTE (bbox, |x|>68 mm and y>5 mm):
   shipped y 22.9..71.8 (width 48.9), z -44.8..43.8 (height 88.6), max|x| 85.3
   new     y 15.7..71.8 (width 56.1, **+7.2 mm wider**), z -38.8..43.8 (height 82.6,
   -6.0), max|x| 79.9 (**5.4 mm less proud**).
   The ear grew front-to-back and lost projection. Not acceptable as shipped.

## What the frames show (ear_pair_side / ear_pair_three, 1:1 + 3x crops)

The numbers pass and the construction does not. The helix is a closed tube whose
outer wall never merges into the head surface, so from three-quarter the rim reads
as a free-standing hoop with background visible through its lower half, and a dark
seam runs the full rear edge of the rim where the tube meets the plate. From the
side it reads as an ear; from three-quarter it reads as a ring.

Next attempt must attach the helix to the vault instead of standing it off: extend
the tube ends into the surface (or loft the rim onto the vault), and pull the rim's
rear arc in by ~7 mm so the width returns to 48.9.

## ATTEMPT 2 (the roll that grows out of the head)

Rim points are now (dx, dy, dz): the roll is an OPEN sweep whose first and last points sit 22 mm
inboard, i.e. buried in the vault, so it has no free edge. A second closed roll (the scapha) runs
4 mm inboard of the rim at the rim's own inner wall, and a lobule fills behind the lower rim.

SILHOUETTE, now matched to the shipped ear: y 21.7..71.8 (width 50.1), z -45.6..43.8 (height 89.4),
max|x| 85.1, against shipped 48.9 / 88.6 / 85.3. Width +1.2, height +0.8, projection -0.2 mm.
NOTE the width that had grown was at the FRONT of the ear (y 22.9 -> 15.7), not the rear (71.8 both
builds), so the fix pulls the front arc back, not the rear.

ATTACHMENT PROBE (the instrument the first attempt was missing): for each rim point, is there solid
material within 0.15 mm of the roll's inner wall?
  8 of 14 attached, 4 buried at the two ends, 2 OPEN at the top of the helix: (+5,+27) 3.14 mm and
  (-3,+22) 4.76 mm. The profile frame shows those two as a dark hole at the top of the rim.
BACKGROUND PIXELS inside the ear's screen box (the other form of the same question):
  profile         shipped 8,001 / 59,428 (13.5%)   new 7,987 / 61,088 (13.1%)
  three-quarter   shipped 2,954 / 28,785 (10.3%)   new 5,706 / 35,305 (16.2%)
So the hoop is closed in profile and still open from three-quarter: the seam runs down the ear's
front edge, and the top hole is the two open rim points above.
BOWL unchanged and still a bowl: owner distance 0.00..0.73 mm (was 4.4..10.1), concha depth 7.8 mm
(rim crest 85.3 minus bowl floor 77.5) against 7.9 mm on attempt 1. Attaching the rim did not
shallow the concha.
STILL WRONG: the two open rim points at the top; a dark seam along the front edge in the
three-quarter; the lobule reads as a separate ball, not a lobe.

## Refine cost

DO NOT TAKE REFINE LEVEL 2 ON THIS BOX. Measured twice: `MSC_EAR_REFINE=2` with
`MSC_EAR_REFINE_R=18` takes faces 318,856 -> 448,004 and verts 159,411 -> 223,985 and is then
SIGKILLed (exit code 137) inside the lid refine. Memory, not time: `MSC_EAR_REFINE=0` finishes in
14.6 s. Quote every ear number at the base cell, 0.80 mm, and say so.

## Build trap: the slab cache is not in the head cache key

`MSC_SLABDIR` chunks are reused by their own key. A build can print a fresh head-cache key, a real
15.6 s build time and the same vertex count while serving SLABS BUILT FROM THE OLD EAR. Two
attempts were measured as identical because of this. Use a fresh `MSC_SLABDIR` after any geometry
edit, or the numbers describe the previous build.

## Refine cost

Level 2 at `MSC_EAR_REFINE_R=18` (36 mm around the rim features): faces 318,856 ->
448,004, verts 159,411 -> 223,985 (cell 0.40 mm), then the build is SIGKILLed
(exit 137) inside the lid refine. Memory ceiling, not time. `MSC_EAR_REFINE=0`
completes in 14.6 s. The alternation number above is therefore quoted at the base
cell (0.80 mm), not at a refined cell.

## ATTEMPT 3: the lobule is the roll's end, the ends are buried

Three changes, one build: the roll's radius grows to 5.2 mm over its last three points before it buries, so the
lobe IS the end of the helix and the separate lobule ellipsoid is gone; the front two points dive in at dx 0.0 and
-12 mm instead of 2.0 and -8; the scapha roll runs at 5.0 mm instead of 3.5.

SILHOUETTE: width 49.7, height 88.2, max|x| 85.1 against shipped 48.9 / 88.6 / 85.3. All three within 0.8 mm.
ATTACHMENT: 7 of 14 rim points have solid material within 0.15 mm of the roll's inner wall, 7 are buried at the
ends, **0 open** (attempt 2 had 2 open, at the top of the helix, 3.14 and 4.76 mm).
BOWL: owner distance 0.00..0.73 mm, concha depth 7.8 mm, unchanged.
BACKGROUND in the ear's screen box: profile 7,833 / 59,878 (13.1%) against shipped 13.5%; three-quarter
5,546 / 34,542 (16.1%) against 10.3%. The three-quarter box is 113 px wide against the shipped ear's 94, so this
number is biased by box size and is not a like-for-like hole count.

STILL WRONG, and the frame shows it: a deep shadowed pit at the top of the helix. It is NOT background - the
darkest pixels there are warm (mean 90,74,64, darkest 33,21,15) where the background is neutral (76,81,91) and the
shipped ear's darkest 400 px in the same box are background (78,81,89). So the surface is closed and the geometry
behind it is a cavity, not a hole: the scapha's top, the plate and the rim leave a pit about one cell wide that
reads as a black almond at 1:1. A thin dark seam also still runs down the ear's front edge in three-quarter.
