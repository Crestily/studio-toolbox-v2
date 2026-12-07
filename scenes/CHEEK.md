# MSC_CHEEK: the cheek mass, what it is and what it is not

Flag, default 0 (the shipped head). One ellipsoid replaces the zygomatic+buccal pair.
Knobs: MSC_CHEEK_CX/CY/CZ (centre, mm), MSC_CHEEK_RX/RY/RZ (radii, mm), MSC_CHEEK_FILLET (mm).
All in the head cache key. Measured with scripts/head_norms.py measure() on the built mesh;
the mouth landmark is unreadable with the cheek on (the mass covers the region the script reads),
so measure the mouth with MSC_CHEEK=0.

## The solved set, not yet built

  cx 30, cy -28, cz -10, rx 40, ry 48, rz 50.3, fillet 14

Predicted: bizygomatic 142.9 (in band, +0.4 against the shipped 142.5) and bigonial 100.3.
rx 40 is measured. rz 50.3 is arithmetic and untested: it is rz 51 minus the correction for the
1.75 mm the delivered union sits proud of the mass's own surface where the fillet meets the
mandible. Without that term the arithmetic predicts 99.5 and the mesh delivers 103.9.

## The three sets that were built, and what each one proved

  set                     bizygomatic        bigonial            what it proved
  shipped a8a4d397        142.5              100.3               baseline
  cz -32, r 42/48/55      145.6 (+3.1)        99.1 (-1.2)        a centre at -32 puts the jaw on the
                                                                 mass's flank at full width; the panel
                                                                 sat across a near pole and read as a
                                                                 dome with a highlight in the middle
  cz -10, r 42/48/55      145.2 (+2.7)       107.9 (+7.6)        the centre moved the equator into the
                                                                 bizygomatic band (so rx sets that
                                                                 number) and left the gonial band out
                                                                 on the taper; the upper-rim step at
                                                                 x+45 closed, the one at x+54 did not
  cz -10, r 40/48/51      142.9 (+0.4)       103.9 (+3.6)        rx sets bizygomatic exactly as the
                                                                 ellipsoid says; rz 51 is 1.75 mm of
                                                                 proud short at the mandible

Three failures, each explained by the ellipsoid rather than by taste. Width at height z is
cx + rx*sqrt(1-((z-cz)/rz)^2). bizygomatic is read over z -30..-5, which contains the equator at
cz -10, so it is set by rx alone. bigonial is read over z -75..-55, whose top edge is 45 mm below
the centre, so it is set by rz alone.

## What no cheek mass fixes

The upper-rim step at x +54 is 5.7 mm of surface depth across 4 mm of z, and it is identical at
rx 42 and rx 40, in the same place. It is not the cheek. It is the handover from the infraorbital
rise to the lid ring, which the cheek mass never covered, and it needs an owner on the lid side.
A fillet moves where a plane sits, not whether it is a plane: you cannot fillet out of a gap, only
fill it with something that has its own shape.
