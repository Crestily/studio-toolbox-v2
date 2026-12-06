#!/usr/bin/env python3
"""scripts/detail_norms.py: does each meso fold turn the surface enough to READ?

THE LAW. A surface feature reads when it turns the normal far enough over enough pixels. For a narrow
feature that reduces to depth over width: about 0.2 for a Gaussian groove, which is a peak slope of
about 0.40, or a normal turn of about 22 degrees across the feature. Under that the eye reads a smooth
surface with a shading gradient, not a crease, and no amount of lighting fixes it. Separately, nothing
narrower than about 3 pixels is usable at the frame it is drawn in, whatever its depth.

WHAT THIS MEASURES. Every meso feature the scene builds, read off the ops the scene itself creates:
aniso1.ridge and aniso1.fold are wrapped before scenes/skin_face.py calls them, so the depth and the
width are the numbers the build will use and a change to a constant in skin_face.py moves this report
without anyone editing a table here. The pixel width comes from the scene's own camera and the frame
it is rendered at (800x800 by default, the size every face frame in the logs was made at).

COLUMNS. depth is peak-to-trough in mm (fold: the Gaussian depth; ridge: amp, which is crest minus
trough). width is the full width at half maximum for a fold and half a wavelength for a periodic ridge.
depth/width is the ratio the 0.2 rule is stated in. turn is the peak slope as an angle, which is the
quantity the two feature kinds share: 0.858*depth/sigma for a fold, pi*amp/wavelength for a ridge.
px is the feature's width in the rendered frame.

WHY THIS IS NOT IN scripts/head_norms.py. head_norms.py measures landmark WIDTHS against published
anthropometric norms (head breadth, bizygomatic, bigonial, nose breadth) and belongs to the head-profile
lane. This measures a shading quantity on the meso layer. Two questions, two thresholds, two files: one
file with both is a file where a nose-breadth band and a crease threshold are edited by whoever is passing.

WHAT IT CANNOT SEE, stated here rather than discovered later. It reads the AUTHORED field, not the
meso layer as it lands on the mesh: the displacement is evaluated per vertex and the mesh's own cell
(h 1.2 to 4.5 mm here) attenuates anything near its limit, so a feature that passes here can still be
sampled away. It says nothing about colour, about where the light comes from, or about whether the
crease is in the right place anatomically. It answers one question: is this deep enough, over enough
width, to read.

Exit 1 when any feature misses, so a change that flattens the face fails loudly.
usage: python3 scripts/detail_norms.py [--age A] [--detail D] [--px N] [--json]
"""
import sys, os, json, math

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SLOPE_MIN = 0.40          # tan(21.8 deg): the 0.2 depth/width rule for a Gaussian groove
PX_MIN = 3.0              # nothing narrower than three pixels is usable
RATIO_MIN = 0.20          # the same rule stated as depth/width, for the fold rows
FWHM_K = 2.355            # Gaussian: FWHM = 2.355 sigma

# The order scenes/skin_face.py builds them in. Refused rather than guessed when the count moves.
NAMES = ['forehead ridge', 'glabella frown', 'nasolabial fold', "crow's feet",
         'lower lid bag', 'upper lid fold', 'lip lines', 'marionette line']
KINDS = ['ridge', 'fold', 'fold', 'fold', 'fold', 'fold', 'ridge', 'fold']


def main():
    argv = sys.argv[1:]
    def arg(name, default=None):
        if name in argv:
            return argv[argv.index(name) + 1]
        return default
    # the scene reads these at import, so they must be set before it is imported
    if arg('--age') is not None: os.environ['MSC_AGE'] = arg('--age')
    if arg('--detail') is not None: os.environ['MSC_DETAIL'] = arg('--detail')
    PX = int(arg('--px', '800'))

    sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
    import numpy as np
    import aniso1 as A
    import cam as CAMMOD

    rec = []
    _r, _f = A.ridge, A.fold
    def ridge(amp, wavelength, sharp=2.0, phase=0.0, axis=1, jitter=None):
        rec.append(('ridge', float(amp), float(wavelength), None)); return _r(amp, wavelength, sharp, phase, axis, jitter)
    def fold(depth, lip=0.35, sigma=None):
        rec.append(('fold', float(depth), None, float(sigma))); return _f(depth, lip, sigma)
    A.ridge, A.fold = ridge, fold
    import skin_face as S
    rec.clear()          # the module builds the regions at import on a cache miss; count only the call below
    S.meso_regions()
    A.ridge, A.fold = _r, _f

    order, n = [], {}
    for r in rec:
        if r not in order: order.append(r)
        n[r] = n.get(r, 0) + 1
    if len(order) != len(NAMES) or [o[0] for o in order] != KINDS:
        print('REFUSED: the scene now builds %d distinct meso ops in the order %s, and this report names %d in the order %s. '
              'The names would be attached to the wrong features, so nothing is reported. Update NAMES and KINDS together.'
              % (len(order), [o[0] for o in order], len(NAMES), KINDS))
        return 2

    # mm per pixel from the scene's own camera, at the frame the face is rendered at
    pos, tgt, fov = S.CAM['pos'], S.CAM['target'], S.CAM['fov']
    dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(pos, tgt)))
    sc = 2.0 * math.tan(math.radians(fov) / 2.0)
    mm_px = sc * dist * 1000.0 / PX

    rows, bad = [], []
    for i, r in enumerate(order):
        if r[0] == 'ridge':
            _, amp, wl, _ = r
            depth, width = amp, wl / 2.0
            slope = math.pi * amp / wl
            kind_txt = 'ridge'
        else:
            _, d, _, sg = r
            depth, width = d, FWHM_K * sg
            slope = 0.858 * d / sg
            kind_txt = 'fold'
        ratio = depth / width
        turn = math.degrees(math.atan(slope))
        wpx = width * 1000.0 / mm_px
        ok = (slope >= SLOPE_MIN) and (wpx >= PX_MIN)
        if not ok: bad.append(NAMES[i])
        rows.append(dict(feature=NAMES[i], kind=kind_txt, n=n[r], depth_mm=depth * 1e3, width_mm=width * 1e3,
                         ratio=ratio, turn_deg=turn, width_px=wpx, verdict='PASS' if ok else 'FAIL'))

    out = dict(age=S.AGE, detail=S.DETAIL, px=PX, mm_per_px=mm_px, ratio_min=RATIO_MIN,
               slope_min=SLOPE_MIN, px_min=PX_MIN, rows=rows, failed=bad)
    if '--json' in argv:
        print(json.dumps(out, indent=1)); return 1 if bad else 0

    print('MSC_AGE %.2f  MSC_DETAIL %.2f   frame %dx%d  %.3f mm/px   width floor %.2f mm (%.1f px)'
          % (S.AGE, S.DETAIL, PX, PX, mm_px, PX_MIN * mm_px, PX_MIN))
    print('%-17s %-5s %-2s %8s %8s %7s %7s %7s  %s' % ('feature', 'kind', 'n', 'depth', 'width', 'd/w', 'turn', 'px', 'verdict'))
    for r in rows:
        print('%-17s %-5s %-2d %6.2fmm %6.2fmm %7.3f %6.1f%s %7.1f  %s'
              % (r['feature'], r['kind'], r['n'], r['depth_mm'], r['width_mm'], r['ratio'], r['turn_deg'], 'd', r['width_px'], r['verdict']))
    print('\nrule: turn >= %.1f deg (slope %.2f, the 0.2 depth/width rule) and width >= %.0f px' % (math.degrees(math.atan(SLOPE_MIN)), SLOPE_MIN, PX_MIN))
    print('FAILED: ' + (', '.join(bad) if bad else 'none'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
