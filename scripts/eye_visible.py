#!/usr/bin/env python3
"""scripts/eye_visible.py CACHE: how much of the eyeball is actually showing, and how much of that is white.

The front frame says sclera with no lid over it and an iris floating in each eye. That is measurable from the mesh without a
renderer: sample the globe, and a sample is VISIBLE when no skin vertex in front of it at the same (x,z) sits nearer the
camera. Then split by the iris angle the eye module uses, so the answer is "X mm2 of globe showing, Y percent of it white
around the iris" rather than an opinion about a picture.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import head_masses as HM
d = np.load(sys.argv[1]); V = d['V'].astype(float)
R = HM.EYE_R
u = np.linspace(-1, 1, 141); X, Z = np.meshgrid(u, u)
X, Z = X.ravel(), Z.ravel(); rr = X * X + Z * Z; ok = rr <= 1.0
X, Z = X[ok], Z[ok]; Y = -np.sqrt(np.maximum(1 - X * X - Z * Z, 0))
for s in (1, -1):
    c = np.array(HM.eye_center(s), float)
    P = np.stack([c[0] + R * X, c[1] + R * Y, c[2] + R * Z], 1)
    vis = np.zeros(len(P), bool)
    for i, p in enumerate(P):
        m = (np.abs(V[:, 0] - p[0]) < 0.0007) & (np.abs(V[:, 2] - p[2]) < 0.0007)
        vis[i] = (not m.any()) or (V[m, 1].min() > p[1] + 1e-6)
    dA = (2 * R / 140) ** 2 / np.maximum(np.abs(Y), 0.15) * 1e6
    ang = np.degrees(np.arccos(np.clip(-Y, -1, 1)))          # angle from the gaze axis (-y)
    iris = ang < np.degrees(0.51)
    tot = dA.sum()
    print('eye %+d: globe %.1f mm2 | VISIBLE %.1f mm2 (%.0f%% of the globe) | of that, iris %.1f mm2 and WHITE %.1f mm2 (%.0f%% of what shows)' % (
        s, tot, dA[vis].sum(), 100 * dA[vis].sum() / tot, dA[vis & iris].sum(), dA[vis & ~iris].sum(),
        100 * dA[vis & ~iris].sum() / max(dA[vis].sum(), 1e-9)))
    zs = P[vis][:, 2]
    print('        visible z range %.1f to %.1f mm (%.1f mm tall), gaze-axis angle of the rim %.0f to %.0f deg, iris is %.0f deg' % (
        zs.min() * 1e3, zs.max() * 1e3, (zs.max() - zs.min()) * 1e3, ang[vis].min(), ang[vis].max(), np.degrees(0.51)))
