#!/usr/bin/env python3
"""scripts/turnrate_spectrum.py CACHE: is the surface's curvature a FORM or a TEXTURE?

The turn-rate median alone cannot tell them apart: a surface corrugated at 5 mm and a surface that carries real
anatomical relief can both read 6 or 16 deg/mm. What separates them is whether the turning REPEATS at a fixed
distance. This computes the spatial autocorrelation of the per-vertex turn rate as a function of distance between
vertices, so a periodic term shows a peak or a trough at its own wavelength and a form does not.

usage: python3 scripts/turnrate_spectrum.py /tmp/head_cache_x.npz [max_mm]
"""
import sys, numpy as np
from scipy.spatial import cKDTree
p = sys.argv[1] if len(sys.argv) > 1 else '/tmp/head_cache_df6842dc.npz'
RMAX = float(sys.argv[2]) if len(sys.argv) > 2 else 12.0
d = np.load(p); V = d['V'].astype(float); F = d['F']
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
fi = np.concatenate([np.arange(len(F))] * 3)
key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; o = np.argsort(key); key = key[o]; fi = fi[o]
same = key[1:] == key[:-1]; k0 = key[:-1][same]; f0 = fi[:-1][same]; f1 = fi[1:][same]
ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1) / np.maximum(np.linalg.norm(fn[f0], axis=1) * np.linalg.norm(fn[f1], axis=1), 1e-30), -1, 1)))
L = np.linalg.norm(V[k0 // len(V)] - V[k0 % len(V)], axis=1) * 1e3
rate = ang / np.maximum(L, 1e-9)
best = np.zeros(len(V)); np.maximum.at(best, k0 // len(V), rate); np.maximum.at(best, k0 % len(V), rate)
m = best > 0
T = cKDTree(V[m]); r = np.log(np.maximum(best[m], 1e-6)); r = r - r.mean()
pairs = T.query_pairs(RMAX * 1e-3, output_type='ndarray')
dist = np.linalg.norm(V[m][pairs[:, 0]] - V[m][pairs[:, 1]], axis=1) * 1e3
prod = r[pairs[:, 0]] * r[pairs[:, 1]]
print('%s  verts %d, pairs %d' % (p, m.sum(), len(pairs)))
print('  distance mm   mean(r_i*r_j)/var(r)   pairs')
var = (r * r).mean()
for lo in np.arange(0.0, RMAX, 1.0):
    sel = (dist >= lo) & (dist < lo + 1.0)
    if sel.sum() < 200: continue
    print('  %4.1f - %4.1f   %+7.3f            %d' % (lo, lo + 1, prod[sel].mean() / var, sel.sum()))
