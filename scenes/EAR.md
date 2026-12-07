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

## Refine cost

Level 2 at `MSC_EAR_REFINE_R=18` (36 mm around the rim features): faces 318,856 ->
448,004, verts 159,411 -> 223,985 (cell 0.40 mm), then the build is SIGKILLed
(exit 137) inside the lid refine. Memory ceiling, not time. `MSC_EAR_REFINE=0`
completes in 14.6 s. The alternation number above is therefore quoted at the base
cell (0.80 mm), not at a refined cell.
