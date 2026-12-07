#!/usr/bin/env python3
"""scripts/eye_aperture.py CACHE: what the eye actually shows, in millimetres.

The front frame says the eyes are the worst thing on the face: sclera with no lid over it and an iris floating in each. Those
are measurable. The aperture is a hole in the skin, so its rim is the mesh's boundary loop - height and width come from the
loop itself, not from a typed constant. The iris diameter and the eyeball radius come from the eye module. A fissure height
against an iris diameter tells you how much sclera is showing above and below the iris, which is what "floating" means.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
d = np.load(sys.argv[1]); V = d['V'].astype(float); F = d['F']
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]
u, c = np.unique(key, return_counts=True)
bnd = u[c == 1]
bv = np.unique(np.concatenate([bnd // len(V), bnd % len(V)]))
import head_masses as HM
for s in (1, -1):
    ec = np.array(HM.eye_center(s), float)
    m = np.linalg.norm(V[bv] - ec, axis=1) < 0.030
    P = V[bv][m]
    if len(P) < 8:
        print('eye %+d: no boundary loop within 30 mm (%d boundary verts)' % (s, len(P))); continue
    print('eye %+d aperture rim: %d verts | height %.1f mm (z %.1f to %.1f) | width %.1f mm (x %.1f to %.1f) | rim to globe centre %.1f to %.1f mm' % (
        s, len(P), (P[:, 2].max() - P[:, 2].min()) * 1e3, P[:, 2].min() * 1e3, P[:, 2].max() * 1e3,
        (P[:, 0].max() - P[:, 0].min()) * 1e3, P[:, 0].min() * 1e3, P[:, 0].max() * 1e3,
        np.linalg.norm(P - ec, axis=1).min() * 1e3, np.linalg.norm(P - ec, axis=1).max() * 1e3))
print('EYE_R (globe radius) %.2f mm -> globe diameter %.2f mm' % (HM.EYE_R * 1e3, 2 * HM.EYE_R * 1e3))
import eyes as EY
src = open('/downloads/stv2/scenes/eyes.py').read()
for ln in src.splitlines():
    if 'iris' in ln.lower() and ('=' in ln) and not ln.strip().startswith('#'):
        print('  eyes.py: ' + ln.strip()[:150])
