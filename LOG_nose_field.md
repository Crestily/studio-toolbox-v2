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
