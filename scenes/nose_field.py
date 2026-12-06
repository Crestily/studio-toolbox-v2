#!/usr/bin/env python3
"""scenes/nose_field.py: the nose GROWN OUT OF the face surface instead of welded onto it.

The five nose masses are not fused into the head here. They become one scalar field, and every vertex of the face -
built with the nose masses switched off - is displaced along its own normal until it reaches that field's surface.
The nose is then a rise in the same surface as the cheek, with no seam to blend, because there is no join.

    d(P) = clamp(-f_target(P), 0, MAX_RISE)      f_target = G2 union of the five masses, minus the carves
    V'   = V + n * d(V)

The carves survive because they are subtracted from the target field before the displacement: the nostril slit, the
alar groove and the wing fold are shapes of the surface the face is pulled onto, not decals applied afterwards. The
alar crease is deliberately smaller than in head_masses.py (radii 1.8 x 5.0 x 7.0 mm against 3.0 x 7.0 x 9.0) because
at the old size it read as a dent in the wing rather than a fold.

Proportions are pinned by the masses themselves, which are unchanged: nose breadth 36.77 mm and nose over IPD 0.593
were measured on a surface built from exactly these five ellipsoids.

This file is a scene module for scripts/render2.py: it exposes PARTS, CAM, LIGHTS, ENV, EXPOSURE, and build() returns
(V, F) for measurement. scenes/head_masses.py is untouched and the old path reverts in one line.
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']

_prev = os.environ.get('MSC_NOSE_OFF', '')
os.environ['MSC_NOSE_OFF'] = ','.join(sorted(set(_prev.split(',')) | {'masses'})) if _prev else 'masses'
import head_masses as HM            # reads NOSE_OFF at import, so the switch has to be set before this line
if _prev:
    os.environ['MSC_NOSE_OFF'] = _prev
else:
    os.environ.pop('MSC_NOSE_OFF', None)

import mass1, junction1 as J
import core41 as C
from mass1 import ellipsoid as E

MAX_RISE = 0.035          # m: the displacement is clamped so a vertex can never be dragged past the nose
K_BLEND = 0.010           # m: the G2 blend width between the five masses
CREASE_SCALE = float(os.environ.get('MSC_FIELD_CREASE', '0.60'))   # 1.0 = the head's own alar crease size


def nose_masses(nx=0.0):
    """The five masses, in head_masses.py's own numbers."""
    return [E((nx, -0.0705, 0.002), (0.0075, 0.016, 0.018), (-12, 0, 0), power=3.2),
            E((nx, -0.091, -0.012), (0.010, 0.016, 0.020), (-14, 0, 0), power=3.2),
            E((nx, -0.099, -0.026), (0.0135, 0.014, 0.0125)),
            E((nx + 0.0118, -0.094, -0.031), (0.0068, 0.0105, 0.0092), (0, 0, 15)),
            E((nx - 0.0118, -0.094, -0.031), (0.0068, 0.0105, 0.0092), (0, 0, -15))]


def target_field(nx=0.0):
    """The surface the face is pulled onto: the five masses as one G2 field, then the carves subtracted from it."""
    masses = nose_masses(nx)
    base = J.junction(masses, K_BLEND, order=2)
    carves = [E((nx + s * 0.0078, -0.0955, -0.0385), (0.0028, 0.0085, 0.0060), (0, 0, s * 30)) for s in (1, -1)]
    carves += [E((nx + s * 0.0125, -0.089, -0.0325), (0.0014, 0.0060, 0.0060), (0, 0, s * 25)) for s in (1, -1)]
    carves += [E((nx + s * 0.0205, -0.0885, -0.0290), (0.0030 * CREASE_SCALE, 0.0070 * CREASE_SCALE, 0.0090 * CREASE_SCALE), (0, 0, s * 12)) for s in (1, -1)]

    def f(P):
        out = base(P)
        for c in carves:
            out = -C._smin(-out, c(P), 0.0035)
        return out
    return f


def smooth(d, F, iters=2, lam=0.30):
    """Laplacian smoothing of the displacement over the mesh's own 1-ring. A displacement FIELD is allowed to be
    smoothed where a surface is not: it is the height the face is pulled by, and rays that graze a carve rim or an alar
    edge produce single-vertex spikes (measured: dihedral max 179.9 deg before this, i.e. folds) that no amount of field
    continuity prevents, because the crossing distance itself jumps there."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=len(d)).astype(float)
    for _ in range(iters):
        acc = np.zeros_like(d); np.add.at(acc, e[:, 0], d[e[:, 1]])
        d = (1 - lam) * d + lam * acc / np.maximum(deg, 1)
    return d


def _grad(f, P, eps=1e-4):
    g = np.zeros_like(P)
    for i in range(3):
        dP = np.zeros(3); dP[i] = eps
        g[:, i] = (f(P + dP) - f(P - dP)) / (2 * eps)
    return g


def build(h=0.0016, n_samples=40, steps=12, mode=None):
    """Two transports, because the first one does not work and the second is the honest one.

    mode='ray': march each vertex along its own normal to the first crossing. It cannot grow a lateral flare - a cheek
    vertex beside the wing has a normal pointing sideways and the wing is medial to it - so the nose came out 23.8 mm
    wide against 36.77.
    mode='grad' (default): the union field IS a signed distance, so the closest point on the nose surface is
    P - f(P) grad f / |grad f|. Every vertex within reach is pulled straight onto the nose, whichever way that is, and
    the reach fades out by REACH so the nose still merges into the cheek instead of ending on a step.
    """
    mode = mode or os.environ.get('MSC_FIELD_MODE', 'grad')
    if mode == 'grad':
        return _build_grad(h)
    return _build_ray(h, n_samples, steps)


def _build_grad(h=0.0016):
    V, F = HM.head(h=h)
    f = target_field()
    box = (V[:, 1] < -0.060) & (np.abs(V[:, 0]) < 0.050) & (V[:, 2] > -0.070) & (V[:, 2] < 0.020)
    idx = np.nonzero(box)[0]
    Vb = V[idx]
    f0 = f(Vb)
    g = _grad(f, Vb)
    gl = np.linalg.norm(g, axis=1, keepdims=True)
    dirn = -g / np.maximum(gl, 1e-12)   # ONLY points outside the nose move, and they move along -grad
    # THE FIELD IS NOT A DISTANCE. mass1.ellipsoid returns the ellipsoid BOUND, which is a lower bound: on this nose it
    # reported 14 mm where the true gap is 28, so a displacement of f moved the face half as far as it should and the
    # nose came out short. One Newton step divides it out: the true distance is about f / |grad f|.
    dl = f0 / np.maximum(gl[:, 0], 1e-12)
    REACH = 0.050
    # A POINT INSIDE THE NOSE IS NOT DISPLACED AT ALL. Its nearest exit is often the BACK of the mass, so moving it
    # to the surface pushes it deeper into the head: that is why 6,322 vertices moved 35 mm and the front of the head
    # went backwards. Only points outside the nose are pulled onto it.
    w = np.clip((REACH - dl) / 0.012, 0.0, 1.0) * (dl > 0.0)
    d = np.clip(dl, 0.0, MAX_RISE) * w
    V2 = V.copy(); V2[idx] = Vb + dirn * d[:, None]
    return V2, F


def _build_ray(h=0.0016, n_samples=40, steps=12):
    """The face with the nose masses off, displaced onto the nose field. Returns (V, F).

    THE DISPLACEMENT IS THE FIRST CROSSING ALONG THE NORMAL, not a sample and not the far side. Sampling the field at the
    vertex gives zero almost everywhere, because a point on the face is OUTSIDE the nose masses; and probing only at the
    far end of the ray misses the nose entirely, because the ray leaves it again on the other side (that version
    measured a nose breadth of 12.32 mm). So the normal is marched in n_samples steps to the FIRST sample inside the
    nose, and bisected inside that interval.
    """
    V, F = HM.head(h=h)
    n = J.vertex_normals(V, F)
    f = target_field()
    # ONLY THE VERTICES NEAR THE NOSE ARE MARCHED. The nose lives in a box 90 mm wide by 70 mm tall in front of y -70 mm;
    # every vertex outside it is outside every mass on every ray, so the march there buys a guaranteed zero at the cost
    # of the whole mesh. At h 0.8 mm that difference is the difference between running and being killed for memory.
    box = (V[:, 1] < -0.070) & (np.abs(V[:, 0]) < 0.045) & (V[:, 2] > -0.060) & (V[:, 2] < 0.010)
    idx = np.nonzero(box)[0]
    Vb, nb = V[idx], n[idx]
    ts = np.linspace(0.0, MAX_RISE, n_samples)
    vals = np.stack([f(Vb + t * nb) for t in ts])                # (samples, verts in the box)
    hit = vals < 0.0
    first = np.argmax(hit, axis=0)                                # 0 when nothing is hit
    any_hit = hit.any(axis=0)
    lo = ts[np.maximum(first - 1, 0)]
    hi = ts[first]
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        inside = f(Vb + mid[:, None] * nb) < 0.0
        hi = np.where(inside, mid, hi); lo = np.where(inside, lo, mid)
    d = np.zeros(len(V)); d[idx] = np.where(any_hit, hi, 0.0)
    d = smooth(d, F)
    return V + n * d[:, None], F


if __name__ == '__main__':
    V, F = build()
    print('field nose: %d verts %d faces, max rise %.1f mm' % (len(V), len(F), MAX_RISE * 1e3))
    np.savez('/tmp/nose_field.npz', V=V, F=F)

else:
    import multiscale1 as M
    _V, _F = build()
    _PV, _PN = M.sample_points(_V, _F, 0.0005)
    PARTS = [dict(verts=_PV, normals=_PN, colors=(0.72, 0.60, 0.52), spacing=0.0010, rough=0.55)]
    _c = lambda az, el=0.0, d=0.62: (d * np.sin(az) * np.cos(el), -d * np.cos(az) * np.cos(el), d * np.sin(el))
    VIEW = os.environ.get('MSC_VIEW', 'front')
    _az = dict(front=0.0, three=0.7, side=1.45)[VIEW]
    CAM = dict(pos=_c(_az, 0.05), target=(0, -0.01, 0.0), fov=22)
    LIGHTS = [dict(dir=(0.35, -0.7, 0.6), color=(1.0, 0.97, 0.92), intensity=1.0, shadow=True),
              dict(dir=(-0.6, -0.4, 0.2), color=(0.7, 0.7, 0.75), intensity=0.35, shadow=False)]
    ENV = {}; EXPOSURE = 1.0
