# Instrument faults: the ones that failed toward a clean-looking answer

A fault in an instrument is dangerous in proportion to how little it changes the output. The three
below all produced a plausible number or a plausible picture, so nothing prompted a second look. Every
one was found by comparing two things that should have agreed, and disagreeing.

## The cache key that was missing an input (Dec 6)
`scenes/skin_face.py` cached the built skin on the bytes of skin_face.py and head_masses.py plus
`scenecache.code_stamp()` plus the layer list. It did not include the environment value that selects
the head. Two different head meshes - temple 148.0 mm and 136.1 mm, 153,183 and 154,384 vertices -
rendered BYTE-IDENTICAL frames, because both processes loaded the same cached skin.

It was caught only because the mesh disagreed with the picture: the measurement said the temple had
moved 12 mm and the image had not moved at all. Had the mesh not been measured first, the conclusion
would have been "the carve does nothing", and the next hour would have been spent making it deeper.

The rule: an input that changes the result belongs in the key, including environment variables. A
hand-kept list of inputs is a list of the inputs someone remembered.

## Ear to ear read as cheekbone to cheekbone (Dec 6)
`head_norms.py` first measured widths in z bands. The band -30..0 mm returned 157.7 mm and was read as
bizygomatic. The widest point in that band sits at y = +12 mm, which is the helix. The head's ears
reach x = +-79 mm, wider than any part of the skull at that height, so every width measured in a bare
z band below +35 mm was measuring the ears.

The corrected instrument takes every width below z +35 mm from points in FRONT of the ear (y < -20 mm).
A landmark measured through another landmark is not a measurement, and the number it produces is
plausible, which is the whole problem.

## The band narrower than the population spread (Dec 6)
`head_norms.py` first banded bigonial breadth at 92-108 mm, which fails a normal 108.8 mm head. The
published norm is 105 +- 8. A band tighter than the spread of the population it describes is a
preference wearing a norm's clothes, and it turns a check into an enforcer of taste.

Every band in `scripts/head_norms.py` now carries its source and is labelled NORM, PREFERENCE or RULE.

## Open, and not trusted yet: the AO depth test (Dec 6)
`scripts/ao_depth_check.py` renders a plate with grooves of increasing depth and reports the luminance
drop in the groove band. As written it reports a drop of 0.1 to 0.8 levels across depths 0.09 to
1.44 mm, which is a NULL result and is not evidence either way: the band placement assumes the groove
projects to the image centre row, which a tilted camera does not guarantee. Until the band is placed
from the groove's own geometry rather than from the image centre, this test says nothing about
whether `shade1._ssao` clips at depth. Read the function (hemisphere taps against the depth buffer, no
reference plane through the sample point) and do not treat that reading as the measurement.
