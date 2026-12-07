"""Field operators: the four that make anything other than a face possible, plus the blends they compose with.

A mass in this tree is a callable f(P) -> signed distance (negative inside) carrying .bmin/.bmax, and everything
downstream (mass1.fillet_fuse, skin1.fillet_union, core41's smooth subtraction) works on exactly that. So the
four operators below need no new machinery: they are the lines that were never written.

  cut(a, b)          d = max(a, -b)                      subtract b from a, sharp edge
  smooth_cut(a, b, k) d = -smin(-a, b, k)                the same with a rolled rim of radius k
  mirror_x(f)        p.x = |p.x - x0| + x0               one half becomes the whole
  repeat(f, period)  p = mod(p - origin, s) - s/2        one cell becomes a lattice
  sweep(path, radius) length(p - closest_on_path(p)) - r  a cord along any curve (mass1.tube, same field)

Composition is the point: every one of these returns a field with the same contract, so they nest in any order
and feed fillet_union, fillet_fuse, carve and post without a special case anywhere.

BOUNDS ARE PART OF THE CONTRACT. mass1.fillet_fuse sizes the meshing grid from bmin/bmax, so an operator that
loses them silently meshes the wrong volume. repeat() is infinite by construction and cannot be bounded by its
own field: pass count= to clamp it to a finite lattice, or intersect it with a box yourself.
"""
import numpy as np
import mass1


def _bbox(f, pad=0.0):
    return np.asarray(f.bmin, float) - pad, np.asarray(f.bmax, float) + pad


def _wrap(g, bmin, bmax):
    g.bmin = np.asarray(bmin, float); g.bmax = np.asarray(bmax, float)
    return g


def sphere(c, r):
    """The simplest field, here so the operators below can be tested without a scene."""
    c = np.asarray(c, float); r = float(r)
    def f(P):
        return np.linalg.norm(np.asarray(P, float) - c, axis=1) - r
    f.bmin = c - r - 1e-6; f.bmax = c + r + 1e-6
    return f


def box(c, half):
    c = np.asarray(c, float); h = np.asarray(half, float)
    def f(P):
        q = np.abs(np.asarray(P, float) - c) - h
        out = np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(1), 0.0)
        return out
    f.bmin = c - h - 1e-6; f.bmax = c + h + 1e-6
    return f


def cut(a, b):
    """d = max(a, -b): the hole, the slot, the opening. Sharp by construction."""
    def f(P):
        return np.maximum(a(P), -b(P))
    bmin, _ = _bbox(a); _, bmax = _bbox(a)
    return _wrap(f, bmin, bmax)


def smooth_cut(a, b, k):
    """The same subtraction with a rolled rim of radius k, so the hole has a lip instead of a knife edge."""
    import core41 as C
    def f(P):
        return -C._smin(-a(P), b(P), k)
    bmin, _ = _bbox(a, k); _, bmax = _bbox(a, k)
    return _wrap(f, bmin, bmax)


def union(*fs):
    def f(P):
        out = fs[0](P)
        for g in fs[1:]: out = np.minimum(out, g(P))
        return out
    bmin = np.min([_bbox(g)[0] for g in fs], 0); bmax = np.max([_bbox(g)[1] for g in fs], 0)
    return _wrap(f, bmin, bmax)


def smooth_union(a, b, k):
    """skin1.fillet_union is this tree's rounded union: use it so a weld is the same weld everywhere."""
    import skin1
    def f(P):
        return skin1.fillet_union(a(P), b(P), k)
    bmin = np.minimum(*[_bbox(a)[0], _bbox(b)[0]]) - k; bmax = np.maximum(*[_bbox(a)[1], _bbox(b)[1]]) + k
    return _wrap(f, bmin, bmax)


def mirror_x(f, x0=0.0):
    """p.x = |p.x - x0| + x0. One half becomes the whole, and it is exact: the field is evaluated on the folded
    coordinate, so there is no seam to blend and nothing to match up."""
    x0 = float(x0)
    def g(P):
        Q = np.asarray(P, float).copy(); Q[:, 0] = np.abs(Q[:, 0] - x0) + x0
        return f(Q)
    bmin, bmax = _bbox(f)
    bmin = bmin.copy(); bmin[0] = 2 * x0 - bmax[0]
    return _wrap(g, bmin, bmax)


def repeat(f, period, count=None, origin=(0.0, 0.0, 0.0)):
    """p = mod(p - origin, s) - s/2: one cell becomes a lattice. With count=(nx,ny,nz) the field is clamped to that
    finite lattice, which is what a mesher needs; without it the field is infinite and only usable for a point query."""
    s = np.asarray(period, float); o = np.asarray(origin, float)
    def g(P):
        Q = np.asarray(P, float)
        W = (Q - o + 0.5 * s) % s - 0.5 * s + o
        d = f(W)
        if count is not None:
            c = np.asarray(count, float)
            lo = o - 0.5 * s; hi = lo + c * s
            q = np.maximum(lo - Q, Q - hi)
            d = np.maximum(d, np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(1), 0.0))
        return d
    bmin, bmax = _bbox(f)
    if count is None:
        bmin = np.full(3, -np.inf); bmax = np.full(3, np.inf)
    else:
        c = np.asarray(count, float); lo = o - 0.5 * s; bmin = lo; bmax = lo + c * s
    return _wrap(g, bmin, bmax)


def sweep(path, radius):
    """d = length(p - closest_on_path(p)) - r. This is mass1.tube, named in the same vocabulary as the rest: the
    path is any polyline, and radius may be one value per point."""
    return mass1.tube(path, radius)
