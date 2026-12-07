#!/usr/bin/env python3
"""scripts/lip_diagnosis.py CACHE: WHERE the upper lip's 13.7 deg/mm actually is.

The parent's acceptance test for the distance-from-join rule is the upper lip. A rule that adds material at joins can only
help if the lip's turning IS at a join. This splits the upper-lip region into vertices at a mass join and vertices inside a
mass, reports both p50s, the share of the lip's total turning that sits at joins, and the z of the worst decile - so the
seam, the vermilion border and the crest can be told apart instead of guessed at.
"""
import sys, os, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import mass1
_cap = {}; _orig = mass1.fillet_fuse
def _spy(fields, radii, **kw):
    _cap['F'] = list(fields); return _orig(fields, radii, **kw)
mass1.fillet_fuse = _spy
import head_masses as HM
try: HM._head(0.01)
except Exception: pass
finally: mass1.fillet_fuse = _orig
J = _cap['F']
p = sys.argv[1]; d = np.load(p); V = d['V'].astype(float); F = d['F']
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
fi = np.concatenate([np.arange(len(F))] * 3)
key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; o = np.argsort(key); key = key[o]; fi = fi[o]
same = key[1:] == key[:-1]; k0 = key[:-1][same]; f0 = fi[:-1][same]; f1 = fi[1:][same]
ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1) / np.maximum(np.linalg.norm(fn[f0], axis=1) * np.linalg.norm(fn[f1], axis=1), 1e-30), -1, 1)))
Lg = np.linalg.norm(V[k0 // len(V)] - V[k0 % len(V)], axis=1) * 1e3
r = ang / np.maximum(Lg, 1e-9); best = np.zeros(len(V))
np.maximum.at(best, k0 // len(V), r); np.maximum.at(best, k0 % len(V), r)
d1 = np.full(len(V), np.inf); d2 = np.full(len(V), np.inf)
for it in J:
    f = it[0] if isinstance(it, (tuple, list)) else it
    a = np.abs(np.asarray(f(V), float)); upd = a < d1
    d2 = np.where(upd, d1, np.minimum(d2, a)); d1 = np.where(upd, a, d1)
jm = d2 < 2.0e-3
REGS = {
 'upper lip': ((-0.020, 0.020), (-0.105, -0.080), (-0.062, -0.048)),
 'cheek +1':  ((0.030, 0.062), (-0.095, -0.060), (-0.020, 0.010)),
 'nose':      ((-0.016, 0.016), (-0.110, -0.075), (-0.040, 0.010)),
 'chin':      ((-0.022, 0.022), (-0.105, -0.080), (-0.090, -0.070)),
 'brow':      ((-0.030, 0.030), (-0.090, -0.055), (0.022, 0.042)),
}
_ec = HM.eye_center(1)
REGS['eye +1'] = ((_ec[0] - 0.013, _ec[0] + 0.013), (_ec[1] - 0.016, _ec[1] + 0.004), (_ec[2] - 0.011, _ec[2] + 0.011))
NAME = sys.argv[2] if len(sys.argv) > 2 else 'upper lip'
(xr, yr, zr) = REGS[NAME]
m = (V[:, 0] >= xr[0]) & (V[:, 0] <= xr[1]) & (V[:, 1] >= yr[0]) & (V[:, 1] <= yr[1]) & (V[:, 2] >= zr[0]) & (V[:, 2] <= zr[1]) & (best > 0)
tot = best[m].sum()
print('%s: %d verts, p50 %.1f, p90 %.1f' % (NAME, m.sum(), np.percentile(best[m], 50), np.percentile(best[m], 90)))
print('  at a mass join  : %4d verts (%.0f%%), p50 %5.1f, share of the lip turning %.1f%%' % (
    (m & jm).sum(), 100.0 * (m & jm).sum() / m.sum(), np.percentile(best[m & jm], 50) if (m & jm).any() else -1, 100.0 * best[m & jm].sum() / tot))
print('  inside a mass   : %4d verts (%.0f%%), p50 %5.1f, share of the lip turning %.1f%%' % (
    (m & ~jm).sum(), 100.0 * (m & ~jm).sum() / m.sum(), np.percentile(best[m & ~jm], 50), 100.0 * best[m & ~jm].sum() / tot))
hot = m & (best >= np.percentile(best[m], 90))
print('  worst decile: z from %.1f to %.1f mm (crest z about -53), |y| median %.1f mm, %.0f%% of it at a join' % (
    V[hot, 2].min() * 1e3, V[hot, 2].max() * 1e3, np.median(-V[hot, 1]) * 1e3, 100.0 * jm[hot].sum() / hot.sum()))
for lo, hi in ((0.0, 1.0), (1.0, 2.0), (2.0, 3.0), (3.0, 5.0), (5.0, 9.0)):
    s = m & (d2 * 1e3 >= lo) & (d2 * 1e3 < hi)
    if s.sum() >= 20: print('  distance to the nearest other mass %3.0f-%3.0f mm: %4d verts, p50 %5.1f' % (lo, hi, s.sum(), np.percentile(best[s], 50)))
