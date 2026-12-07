# junction1: one general junction operator, and what the measurement said about the nose seam

## What was built
`core/junction1.py`. Subject-agnostic: fields in, blend width in metres, continuity class in, one field or one mesh out.
Nothing in it knows a nose from an eye. `junction(fields, k, order, region=)` folds two or more fields; `mesh(...)`
meshes the result through the same core12 mesh_extract and core41 fix_pinch the rest of core uses; `seam_report(V, F,
fields)` measures the result.

The continuity class is the blend function, not a hope. With t = clip(0.5 + 0.5 (b-a)/k):
  G0  order 0:  min(a, b)                          a crease
  G1  order 1:  b + (a-b) t - k t (1-t)            C1 in the field
  G2  order 2:  b + (a-b) w - k w (1-w), w = t^3 (10 - 15 t + 6 t^2)
All three put k/4 of material into the crease at the centre of the blend, so the class is the only thing that changes.

## Two things the first drafts got wrong, both found by the measurement
- THE SEAM IS WHERE THE TWO FIELDS ARE EQUAL, NOT WHERE BOTH ARE NEAR ZERO. On a blended junction the surface sits
  k/4 outside the two original surfaces, so both fields read about +k/4 there and a near-zero test finds no seam at all:
  the first run reported G1 and G2 as having no seams.
- ORDER 2 WAS FIRST WRITTEN AS -16 k t^3 (1-t)^3. It is C2 at the ends and it measured WORSE than G1 - 5-14 deg median
  against 2-6 - because that profile puts all its material in the middle of the blend and turns the surface sharply
  there. A C2 weight has to SPREAD across the blend and still have vanishing first and second derivatives at both ends;
  the quintic smoothstep does, and w(1-w) inherits the zeros because w' = 0 there. After the fix G2 measures 1.9-6.3 deg
  against G1's 1.8-5.7: equal, not better.

## The measurement, on the five nose masses at h 1.6 mm, k 8 mm (max / p95 / median dihedral on the seam edges, width mm)
                       upper|lower bridge      lower bridge|tip      tip|ala
  today fillet_fuse     15.7 / 9.9 / 1.6         12.2 / 11.0 / 3.4     15.1 / 12.0 / 4.1
  junction1 G0          66.4 / 50.0 / 20.6       155.7 / 78.2 / 22.6   58.8 / 52.9 / 27.2
  junction1 G1          18.5 / 10.1 / 1.8        11.6 / 8.2 / 3.2      15.7 / 12.5 / 5.2
  junction1 G2          19.0 / 11.9 / 1.9        14.8 / 11.7 / 4.2     18.4 / 17.1 / 6.3

## THE FINDING THAT MATTERS MORE THAN THE OPERATOR
THE EXISTING FUSION IS ALREADY G1 AT THESE FIVE SEAMS. `mass1.fillet_fuse` (the exact rounded union) measures 1.6-4.1
deg median across all six seams - the same as junction1's G1 and G2, and nothing like the G0 crease's 20-57 deg. So the
hard seam and the "balls stuck on" reading in the after frame are NOT the dihedral step at these five junctions: a
junction operator, however continuous, has nothing to fix here. The ring the picture shows is somewhere else - the next
candidates, in order, are the nose masses against the maxilla/cheek mass in `head_masses.head()` (a different fusion at a
different radius, not in this test), the alar crease carve, and the bridge wedges against the brow mass. Measure those
the same way before touching the fusion: `seam_report` takes any field list.

## Not done in this run
The head render with junction1 wired in, and the 2x nose crop. Wiring it into `head()` means the nose masses leave the
single `fillet_fuse` call and are pre-fused, which changes the body the carves are applied to - not something to land
unmeasured at the end of a run.

## The nose-to-maxilla line: a wider radius does NOT heal it (measured, then reverted)
The flank of the nose against the cheek, sampled in the band z -55..-15 mm, y < -80 mm, on the full head at h 1.6 mm:
kappa median 0.066 1/mm on the nose flank against 0.019 on the cheek - a jump of 0.048, three to seven times the jumps
at the five interior seams (0.007-0.024) - and the dihedral on the flank edges has median 5.45 deg, p95 30.8, max 84.0,
against 1.6-4.1 median inside. So this seam is NOT smooth, unlike the five inside the nose.
Widening the blend radius there - the bridge masses' fillet into the union, 8 -> 16 mm and 12 -> 22 mm - moved the jump
from 0.048 to 0.046 1/mm and the median dihedral from 5.45 to 4.70 deg, with p95 getting worse (30.8 -> 35.0). The line
in the render is unchanged. A positional fillet is not what is missing at this seam; the radius change was reverted.
