#!/usr/bin/env python3
"""scripts/curv_step.py CACHE [CACHE...]: the STEP in turn rate across a join - the discontinuity measure.

Crets's specification at 03:45 is about hard edges: one thing sticking out, another sinking in, edges poking out. The
turn-rate level cannot see that: a hard edge and a smooth blend can carry the same amount of turning. What separates
them is the JUMP. For every mesh edge whose two endpoints are owned by different masses (the owning mass is the one
whose field is nearest zero at that vertex), this reports |rate_a - rate_b| in deg/mm: a flat plate meeting a wall has
a large step, a blend has a small one. It also reports the turn-rate gradient over ALL edges, p90, which catches an
abrupt change anywhere rather than only at a join.

usage: python3 scripts/curv_step.py /tmp/head_cache_x.npz [...]
"""
import sys, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import mass1
_cap = {}
_orig = mass1.fillet_fuse
def _spy(fields, radii, **kw):
    _cap['F'] = list(fields); return _orig(fields, radii, **kw)
mass1.fillet_fuse = _spy
import head_masses as HM
try: HM._head(0.01)
except Exception: pass
finally: mass1.fillet_fuse = _orig
fields = _cap.get('F')
if not fields: raise SystemExit('no mass list captured')

for p in sys.argv[1:]:
    d = np.load(p); V = d['V'].astype(float); F = d['F']
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
    fi = np.concatenate([np.arange(len(F))] * 3)
    key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; o = np.argsort(key); key = key[o]; fi = fi[o]
    same = key[1:] == key[:-1]; k0 = key[:-1][same]; f0 = fi[:-1][same]; f1 = fi[1:][same]
    ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1) / np.maximum(np.linalg.norm(fn[f0], axis=1) * np.linalg.norm(fn[f1], axis=1), 1e-30), -1, 1)))
    a = k0 // len(V); b = k0 % len(V)
    L = np.linalg.norm(V[a] - V[b], axis=1) * 1e3
    rate = ang / np.maximum(L, 1e-9)
    best = np.zeros(len(V)); np.maximum.at(best, a, rate); np.maximum.at(best, b, rate)
    owner = np.full(len(V), -1)
    CH = 6000
    for i in range(0, len(V), CH):
        Q = V[i:i + CH]; A = np.empty((len(Q), len(fields)))
        for j, f in enumerate(fields):
            try: A[:, j] = np.abs(f(Q))
            except Exception: A[:, j] = np.inf
        owner[i:i + CH] = np.argmin(A, axis=1)
    cross = owner[a] != owner[b]
    m = (best[a] > 0) & (best[b] > 0)
    step = np.abs(best[a] - best[b])
    grad = step / np.maximum(L, 1e-9)
    print('\n%s  verts %d' % (p, len(V)))
    print('  join-crossing edges %d of %d (%.1f%%)' % ((cross & m).sum(), m.sum(), 100.0 * (cross & m).sum() / max(m.sum(), 1)))
    print('  STEP across a join, |drate| deg/mm:  median %.2f   p90 %.2f   p99 %.2f   max %.1f' % (
        np.median(step[cross & m]), np.percentile(step[cross & m], 90), np.percentile(step[cross & m], 99), step[cross & m].max()))
    print('  step per mm at a join:               median %.2f   p90 %.2f' % (np.median(grad[cross & m]), np.percentile(grad[cross & m], 90)))
    print('  gradient over all edges deg/mm/mm:   median %.2f   p90 %.2f' % (np.median(grad[m]), np.percentile(grad[m], 90)))
