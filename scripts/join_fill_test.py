#!/usr/bin/env python3
"""scripts/join_fill_test.py CACHE [amp_mm ...]: the distance-from-join rule measured on an EXISTING mesh, no rebuild.

The parent's acceptance test is the upper lip: 13.7 deg/mm, unchanged across two builds of the per-mass wedge, because a
mass's own boundary is where a per-mass term must vanish and the lip's seam is the boundary between two masses. This
applies head_masses._join_fill to a loaded mesh at several amplitudes and reports the upper lip p50 each time, plus the
face-mask p50 and the whole head, so an amplitude can be chosen before anything is built.
"""
import sys, os, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import mass1
_cap = {}
_orig = mass1.fillet_fuse
def _spy(fields, radii, **kw):
    _cap['F'] = list(fields)
    return _orig(fields, radii, **kw)
mass1.fillet_fuse = _spy
import head_masses as HM
try: HM._head(0.01)
except Exception: pass
finally: mass1.fillet_fuse = _orig
J = _cap['F']

p = sys.argv[1]
amps = [float(a) / 1000.0 for a in sys.argv[2:]] or [0.0, 0.02e-3, 0.05e-3, 0.10e-3, 0.20e-3]
L = float(os.environ.get('MSC_JOINL', '4.0')) / 1000.0
JM = float(os.environ.get('MSC_JOIN_MM', '2.0'))
d = np.load(p); V0 = d['V'].astype(float); F = d['F']

def rate(V):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
    fi = np.concatenate([np.arange(len(F))] * 3)
    key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; o = np.argsort(key); key = key[o]; fi = fi[o]
    same = key[1:] == key[:-1]; k0 = key[:-1][same]; f0 = fi[:-1][same]; f1 = fi[1:][same]
    ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1) / np.maximum(np.linalg.norm(fn[f0], axis=1) * np.linalg.norm(fn[f1], axis=1), 1e-30), -1, 1)))
    Lg = np.linalg.norm(V[k0 // len(V)] - V[k0 % len(V)], axis=1) * 1e3
    r = ang / np.maximum(Lg, 1e-9)
    best = np.zeros(len(V)); np.maximum.at(best, k0 // len(V), r); np.maximum.at(best, k0 % len(V), r)
    return best

def mask(V, best):
    T = {t[5]: t for t in HM.form_terms(V)}
    m = (best > 0) & (V[:, 1] < 0) & (V[:, 2] < T['brow ridge'][2]) & (V[:, 2] > T['menton'][2]) & (np.abs(V[:, 0]) < 1.20 * max(abs(T['zygomatic +1'][0]), abs(T['zygomatic -1'][0])))
    return m

LIP = ((-0.020, 0.020), (-0.105, -0.080), (-0.062, -0.048))
CHEEK = ((0.030, 0.062), (-0.095, -0.060), (-0.020, 0.010))
BROW = ((-0.030, 0.030), (-0.090, -0.055), (0.022, 0.042))
_ec = HM.eye_center(1)
EYE = ((_ec[0] - 0.013, _ec[0] + 0.013), (_ec[1] - 0.016, _ec[1] + 0.004), (_ec[2] - 0.011, _ec[2] + 0.011))
def reg(V, best, box):
    (xr, yr, zr) = box
    return (V[:, 0] >= xr[0]) & (V[:, 0] <= xr[1]) & (V[:, 1] >= yr[0]) & (V[:, 1] <= yr[1]) & (V[:, 2] >= zr[0]) & (V[:, 2] <= zr[1]) & (best > 0)

print('join_mm %.1f' % JM); print('amp_mm   L_mm   UPPER LIP p50   |  eye p50  |  brow p50  |  cheek p50  |  FACE p50')
for a in amps:
    V = V0 if a == 0 else HM._join_fill(V0.copy(), F, J, amp=a, L=L, join_mm=JM)
    b = rate(V); fm = mask(V, b)
    print('%6.3f  %5.1f   %11.1f  |  %7.1f  |  %8.1f  |  %8.1f  |  %8.1f' % (
        a * 1e3, L * 1e3, np.percentile(b[reg(V, b, LIP)], 50),
        np.percentile(b[reg(V, b, EYE)], 50), np.percentile(b[reg(V, b, BROW)], 50),
        np.percentile(b[reg(V, b, CHEEK)], 50), np.percentile(b[fm], 50)))
