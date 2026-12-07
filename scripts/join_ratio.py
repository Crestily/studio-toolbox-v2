#!/usr/bin/env python3
"""scripts/join_ratio.py CACHE [join_mm]: how much of the surface's turning happens AT THE JOINS between masses?

Crets's own sentence is the target: "we nead 1 surfance not 400 surfance and part". The measurable form of that is the
share of the surface's total turning that happens where two masses meet, against the share that happens inside a mass.
A head built of flat plates with hard joins puts most of its turning at the joins. A head that is one surface puts it
inside. A periodic texture puts it everywhere at once, which raises the inside share without lowering the join share -
so both numbers are reported, and the ratio is the headline, not the median turn rate.

The join test needs the mass list, and the mass list is h-independent, so it is captured by calling the head builder at
a coarse h (a few seconds) instead of the real one, then every mass's field is evaluated on the vertices of the mesh
whose cache is passed in. A vertex is at a join when a SECOND mass's own boundary lies within join_mm of it.

usage: python3 scripts/join_ratio.py /tmp/head_cache_x.npz [join_mm=2.0]
"""
import sys, os, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import mass1
_cap = {}
_orig = mass1.fillet_fuse
def _spy(fields, radii, **kw):
    _cap['F'] = list(fields); _cap['R'] = list(radii)
    return _orig(fields, radii, **kw)
mass1.fillet_fuse = _spy
import head_masses as HM
try:
    HM._head(0.01)
except Exception as e:
    print('coarse build raised %s (the field list is captured before it runs)' % type(e).__name__)
finally:
    mass1.fillet_fuse = _orig
fields = _cap.get('F')
if not fields:
    raise SystemExit('the mass list was not captured: fillet_fuse was never called')
print('masses captured: %d' % len(fields))

p = sys.argv[1] if len(sys.argv) > 1 else '/tmp/head_cache_df6842dc.npz'
JOIN = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
d = np.load(p); V = d['V'].astype(float); F = d['F']
# turn rate, same estimator as the region table
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
fi = np.concatenate([np.arange(len(F))] * 3)
key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; o = np.argsort(key); key = key[o]; fi = fi[o]
same = key[1:] == key[:-1]; k0 = key[:-1][same]; f0 = fi[:-1][same]; f1 = fi[1:][same]
ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1) / np.maximum(np.linalg.norm(fn[f0], axis=1) * np.linalg.norm(fn[f1], axis=1), 1e-30), -1, 1)))
L = np.linalg.norm(V[k0 // len(V)] - V[k0 % len(V)], axis=1) * 1e3
rate = ang / np.maximum(L, 1e-9)
best = np.zeros(len(V)); np.maximum.at(best, k0 // len(V), rate); np.maximum.at(best, k0 % len(V), rate)
# |field| of every mass on every vertex, in chunks
second = np.full(len(V), np.inf)
first = np.full(len(V), np.inf)
CH = 6000
for i in range(0, len(V), CH):
    Q = V[i:i + CH]
    A = np.empty((len(Q), len(fields)))
    for j, f in enumerate(fields):
        try: A[:, j] = np.abs(f(Q))
        except Exception: A[:, j] = np.inf
    A.sort(axis=1)
    first[i:i + CH] = A[:, 0]; second[i:i + CH] = A[:, 1]
join = second < JOIN * 1e-3
m = best > 0
tot = best[m].sum(); jn = best[join & m].sum()
print('\n%s' % p)
print('  vertices %d, turning vertices %d' % (len(V), m.sum()))
print('  at a join (a second mass boundary within %.1f mm): %d verts, %.1f%% of the surface' % (JOIN, (join & m).sum(), 100.0 * (join & m).sum() / max(m.sum(), 1)))
print('  TURN SHARE AT JOINS: %.1f%% of all turning' % (100.0 * jn / max(tot, 1e-12)))
print('  median turn inside a mass %.1f deg/mm, at a join %.1f deg/mm' % (np.median(best[m & ~join]), np.median(best[m & join])))
print('  (footnote) whole-head p50 %.1f deg/mm' % np.percentile(best[m], 50))
