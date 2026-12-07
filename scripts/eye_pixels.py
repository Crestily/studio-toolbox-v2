#!/usr/bin/env python3
"""scripts/eye_pixels.py CACHE [yaw]: how many pixels of SCLERA and IRIS the camera actually sees.

The colour test on a normal frame cannot tell sclera from bright skin - it reported 6436 "white" pixels in a 100x100
window, which is most of the window and therefore mostly skin. So this renders the real scene with the eyeball parts
made emissive and flat-coloured: sclera magenta, iris green, pupil blue, every other part a dark grey that still
occludes. The counts are then exactly the sclera and iris the camera sees with the lids in place, and nothing else can
contribute to them. Same camera, same size, same point budget as the standing frames.
"""
import os, sys, importlib.util
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes', ROOT]
os.environ['MSC_CACHE'] = sys.argv[1]
if len(sys.argv) > 2: os.environ['MSC_VIEW'] = sys.argv[2]
spec = importlib.util.spec_from_file_location('hf', ROOT + '/scenes/head_from_cache.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
SCL, IRI, PUP = np.array([0.74, 0.66, 0.63]), np.array([0.30, 0.20, 0.12]), np.array([0.02, 0.02, 0.02])
parts = []
for p in m.PARTS:
    q = dict(p); C = np.asarray(p.get('colors', (0.7, 0.7, 0.7)), float)
    C = np.broadcast_to(C, (len(p['verts']), 3)).copy()
    near = lambda c: np.abs(C - c).max(1) < 0.02
    is_iris, is_pup = near(IRI), near(PUP)
    if is_iris.any():
        C[:] = [1.0, 0.0, 1.0]; C[is_iris] = [0.0, 1.0, 0.0]; C[is_pup] = [0.0, 0.0, 1.0]
        q['colors'] = C; q['emissive'] = 0.0; q['rough'] = 0.35
    else:
        q['colors'] = np.full((len(C), 3), 0.05); q['emissive'] = 0.0
    parts.append(q)
import shade1
kw = dict(m.ENV); kw['bg'] = (0.5, 0.5, 0.5)
lin, _ = shade1.render_parts(parts, m.CAM, 800, 800, ss=1, lights=m.LIGHTS, return_linear=True,
                             point_budget=1100000, subpixel_coverage=False, **kw)
a = np.clip(lin, 0, 1); print('render max R %.3f G %.3f B %.3f | bright px %d' % (a[...,0].max(), a[...,1].max(), a[...,2].max(), int((a.max(2) > 0.3).sum())))
R, G, B = a[..., 0], a[..., 1], a[..., 2]
scl = (R > 0.02) & (B > 0.02) & (G < 0.45 * np.maximum(R, B))
iri = (G > 0.02) & (R < 0.45 * G) & (B < 0.45 * G)
pup = (B > 0.02) & (R < 0.45 * B) & (G < 0.45 * B)
for nm, mk in (('R', slice(400, 800)), ('L', slice(0, 400))):
    s, i2, p2 = scl[:, mk], iri[:, mk], pup[:, mk]
    ys = np.where(s.any(1))[0]
    print('eye %s: sclera %5d px | iris %4d px | pupil %3d px | sclera+iris %5d px | sclera z-extent %s px | white share %.0f%%' % (
        nm, s.sum(), i2.sum(), p2.sum(), s.sum() + i2.sum(), (int(ys.max() - ys.min() + 1) if len(ys) else 0),
        100.0 * s.sum() / max(s.sum() + i2.sum(), 1)))
