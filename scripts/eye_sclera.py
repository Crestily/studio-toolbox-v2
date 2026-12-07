#!/usr/bin/env python3
"""scripts/eye_sclera.py CACHE: how much of the globe the front camera can actually see, in mm2, from the MESH.

This replaces the nearest-vertex test in eye_visible.py, which reported 91 percent of the globe visible on every build
including the committed head and was therefore measuring nothing. Here the skin is a depth map in (x, z) at 0.2 mm: for
every cell, the nearest skin vertex in y. The globe is analytic. A cell shows eyeball when the globe's front surface is in
front of the skin at that cell. Then the visible cells are split by the iris angle the eye module uses, so the answer is
"X mm2 of globe showing, Y percent of it white around the iris", which is the thing the front frame is complaining about.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import head_masses as HM
CELL = 0.0002
d = np.load(sys.argv[1]); V = d['V'].astype(float)
for s in (1, -1):
    c = np.array(HM.eye_center(s), float); R = HM.EYE_R
    m = (np.abs(V[:, 0] - c[0]) < 0.022) & (np.abs(V[:, 2] - c[2]) < 0.022)
    P = V[m]
    nx = int(0.044 / CELL); nz = nx
    i = np.clip(((P[:, 0] - c[0]) / CELL + nx / 2).astype(int), 0, nx - 1)
    k = np.clip(((P[:, 2] - c[2]) / CELL + nz / 2).astype(int), 0, nz - 1)
    skin = np.full(nx * nz, np.inf)
    np.minimum.at(skin, i * nz + k, P[:, 1]); skin = skin.reshape(nx, nz)
    X, Z = np.meshgrid((np.arange(nx) - nx / 2) * CELL, (np.arange(nz) - nz / 2) * CELL, indexing='ij')
    r2 = X * X + Z * Z; inside = r2 < R * R
    Yg = -np.sqrt(np.maximum(R * R - r2, 0.0)) + c[1]
    vis = inside & (Yg < skin)
    ang = np.degrees(np.arccos(np.clip(np.sqrt(np.maximum(R * R - r2, 0)) / R, -1, 1)))
    iris = ang < np.degrees(0.51)
    a = CELL * CELL * 1e6
    zv = Z[vis]
    print('eye %+d: globe VISIBLE %6.1f mm2 (%.0f%% of the hemisphere) | iris %6.1f mm2 | WHITE %6.1f mm2 (%.0f%% of what shows) | visible z span %.1f mm' % (
        s, vis.sum() * a, 100.0 * vis.sum() / inside.sum(), (vis & iris).sum() * a, (vis & ~iris).sum() * a,
        100.0 * (vis & ~iris).sum() / max(vis.sum(), 1), (zv.max() - zv.min()) * 1e3 if vis.any() else 0.0))
