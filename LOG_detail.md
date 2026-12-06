# LOG_detail: the meso detail knobs (MSC_AGE / MSC_DETAIL) and the depth-over-width law. Append only.

## Dec 6, PAUSE POINT: MSC_DETAIL built and measured; frames NOT rendered
**Where I stopped.** `scenes/skin_face.py` now has MSC_DETAIL (default 1.0), depth = amp * MSC_DETAIL * AGE^1.4, width
unchanged at sigma * (1 + 1.2 (1 - AGE)), and DETAIL is in the skinface cache key beside AGE, HM.CRANIUM, ASYM and EARF.
`scripts/detail_norms.py` is new and runs in 1.3 s on a warm head cache. The four A/B/C/D frames the user asked for were
NOT rendered: the project was paused before that step. Nothing was deleted, and `scenes/head_masses.py` was not touched.

**What is measured, and it is the point of the knob.** depth/width for the eight meso features, read off the ops the scene
itself builds, at the 800x800 face frame (0.296 mm/px, so the 3 px width floor is 0.89 mm and no feature is under it; the
ratio is the binding condition on this face). Rule: peak normal turn >= 21.8 deg, which is the 0.2 depth/width rule for a
Gaussian groove.

  feature            A .45/1.0        B .45/3.0        C .85/1.0        D 1.0/1.0
  forehead ridge     0.123  10.9d     0.369  30.1d     0.300  25.2d     0.376  30.6d
  glabella frown     0.061   7.1d     0.184  20.4d     0.210  23.0d     0.311  32.2d
  nasolabial fold    0.093  10.6d     0.279  29.4d     0.318  32.8d     0.472  43.6d
  crow's feet        0.058   6.6d     0.173  19.2d     0.197  21.7d     0.292  30.5d
  lower lid bag      0.052   6.0d     0.157  17.6d     0.179  19.9d     0.265  28.2d
  upper lid fold     0.058   6.7d     0.174  19.3d     0.198  21.8d     0.294  30.7d
  lip lines          0.044   3.9d     0.131  11.6d     0.106   9.5d     0.133  11.8d
  marionette line    0.070   8.0d     0.209  22.9d     0.239  25.8d     0.354  35.6d

  A: 0 of 8 pass. B: 3 of 8 (forehead, nasolabial, marionette), none over-built. C: 5 of 8 (forehead, glabella,
  nasolabial, upper lid, marionette). D: 7 of 8, and two of those over 0.3 (nasolabial 0.472, marionette 0.354).
  So DETAIL 3.0 at AGE 0.45 buys a readable young face for the three big folds and still leaves five small-amplitude
  features under: their authored amplitudes span 0.3 mm (lip lines) to 5.0 mm (nasolabial), a factor of 16, and one global
  multiplier cannot close a 16x spread. DETAIL 3.0 is right for the big folds; the lid features and the glabella need about
  1.3 to 1.5x on their own amplitudes on top, and lip lines need to stop being a ridge at all (they peak at 0.087 at any
  AGE and any DETAIL: dead by construction, so the vermilion has to come out of the mass transition, as docs/LOG_msc1.md
  already concluded).
  D over-builds: the nasolabial at 0.472 is 2.4x the threshold and its rim lip stands +2.5 mm 8 mm out from a 5 mm groove,
  which is what makes it read engraved rather than like skin. C is the value already shown to the user.

**Why the knob exists, in one sentence.** AGE was doing two jobs (depth up, width up as it falls), so the young end was
empty rather than young: at 0.45 every fold is 0.05 to 0.12 of its own width, and a young face with readable detail could
not be expressed at all. DETAIL makes depth independent of softness, so AGE 0.45 gives wide soft creases and DETAIL 3.0
makes them deep enough to read.

**Next step.** Render A, B, C, D at 800x800 ss2 clay with the same camera and lights (A and B at 0.45/1.0 and 0.45/3.0,
C 0.85/1.0, D 1.0/1.0), plus the forehead (x 250-550, y 80-280) and nasolabial (x 200-600, y 430-690) 2x crops of B and C,
and record wall clock. Then decide DETAIL's default with the user's eye on B, not on D.
Note for whoever renders: the frames the user saw at 0.45 and 0.85 were made at 74515462, before MSC_CRANIUM=D shipped, so
the head under these frames is a different cranium and the two sets are not directly comparable.

**Not done, on purpose.** No change to the AGE default (still 0.45), no change to any amplitude, no push of anything to
`studio-toolbox` (Crets's original, read-only), and `scripts/head_norms.py` was left alone: it is the head-profile lane's
landmark-width check against published norms, a different quantity from this one, which is why the law lives in
`scripts/detail_norms.py` instead of being bolted onto a file another lane owns.
