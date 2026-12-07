#!/usr/bin/env python3
"""scripts/face_mask.py CACHE [...]: the whole-head p50 is 88% cranium and forehead, so it cannot see a face improve.

This quotes the turn-rate p50 over the FACE only: the front of the head, from the brow ridge down to the menton, out to
just past the zygomatic. Every bound comes from form_terms(), which measures those landmarks off the head itself, so the
mask is a rule and not a rectangle drawn by hand. One number, a whole-face claim, and it is not a region table.

usage: python3 scripts/face_mask.py /tmp/head_cache_x.npz [...]
"""
import sys, numpy as np
sys.path[:0] = ['/downloads/stv2/core', '/downloads/stv2/scenes', '/downloads/stv2']
import head_masses as HM

def rate(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.sort(E, 1)
    fi = np.concatenate([np.arange(len(F))] * 3)
    key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; o = np.argsort(key); key = key[o]; fi = fi[o]
    same = key[1:] == key[:-1]; k0 = key[:-1][same]; f0 = fi[:-1][same]; f1 = fi[1:][same]
    ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1) / np.maximum(np.linalg.norm(fn[f0], axis=1) * np.linalg.norm(fn[f1], axis=1), 1e-30), -1, 1)))
    L = np.linalg.norm(V[k0 // len(V)] - V[k0 % len(V)], axis=1) * 1e3
    r = ang / np.maximum(L, 1e-9)
    best = np.zeros(len(V)); np.maximum.at(best, k0 // len(V), r); np.maximum.at(best, k0 % len(V), r)
    return best

for p in sys.argv[1:]:
    d = np.load(p); V = d['V'].astype(float); F = d['F']
    T = {t[5]: t for t in HM.form_terms(V)}
    z_brow = T['brow ridge'][2]; z_ment = T['menton'][2]
    x_zyg = max(abs(T['zygomatic +1'][0]), abs(T['zygomatic -1'][0]))
    best = rate(V, F)
    m = (best > 0) & (V[:, 1] < 0) & (V[:, 2] < z_brow) & (V[:, 2] > z_ment) & (np.abs(V[:, 0]) < 1.20 * x_zyg)
    print('%-34s verts %6d   face-mask verts %6d (%.0f%% of the surface)   FACE p50 %5.1f   p90 %5.1f   | whole-head p50 %4.1f' % (
        p.split('/')[-1], len(V), m.sum(), 100.0 * m.sum() / (best > 0).sum(), np.percentile(best[m], 50), np.percentile(best[m], 90), np.percentile(best[best > 0], 50)))
