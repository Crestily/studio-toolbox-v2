"""Masses: oriented superellipsoid solids as signed fields (negative inside), for fuse()/carve. General, no object names.
ellipsoid(center, radii, euler_deg=(0,0,0), power=2)  radii along the local x,y,z; rotated by yaw(z), pitch(x), roll(y) in degrees.
Carries .bmin/.bmax. Distance is first-order (scaled by the smallest radius), good for smooth-min fillets up to ~its radius."""
import numpy as np

def rot(euler_deg):
    a, b, c = np.radians(euler_deg)
    Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    Ry = np.array([[np.cos(c), 0, np.sin(c)], [0, 1, 0], [-np.sin(c), 0, np.cos(c)]])
    return Rz @ Rx @ Ry

def ellipsoid(center, radii, euler_deg=(0, 0, 0), power=2.0, taper=None, prof=None, bend=None, bulge=None):
    """An ellipsoid or superellipsoid, with two optional SHAPE terms that give the mass a curvature profile of its own.

    prof=(axis, k): the two radii perpendicular to `axis` scale along it as 1 + k * p[axis]/r[axis], clipped. This is a
    mass that is fat at one end and tight at the other - a wedge - where `taper` only ever scaled one radius by another
    axis. bend=(axis, shift_axis, amp): the cross-section centre at `axis` shifts along `shift_axis` by amp * t^2, t
    being the normalised axial coordinate, so the mass is curved along its own length instead of straight. Both default
    to None and the code path is the old one when they are, so the default build is byte-identical."""
    c = np.asarray(center, float); r0 = np.asarray(radii, float); r = r0; R = rot(euler_deg); m = r0.min()
    def f(P):
        p = ((np.asarray(P) - c) @ R)
        r = r0
        if bend is not None:                               # bend=(axis, shift_axis, amp): the axis curves, t^2 in the normalised coordinate
            ba, sa, amp = bend
            t = np.clip(p[:, ba] / r0[ba], -2.0, 2.0)
            p = p.copy(); p[:, sa] = p[:, sa] - amp * t * t
        if prof is not None:                               # prof=(axis, k): the perpendicular radii scale along the axis
            pa, k = prof
            t = np.clip(p[:, pa] / r0[pa], -2.0, 2.0)
            sc = np.clip(1.0 + k * t, 0.25, 2.0)
            r = np.tile(r0, (len(p), 1))
            for ax in range(3):
                if ax != pa: r[:, ax] = r0[ax] * sc
        if bulge is not None:
            # bulge=(axis, k): the perpendicular radii scale by k*(1 - t^2) along the axis, so the change is ZERO at both
            # ends of the mass - exactly where it meets its neighbours - and largest in the middle. This is the
            # distance-from-join form of a shape term: the displacement has no border of its own to land on, because it
            # vanishes where the surface already turns. prof is a wedge and does the opposite: it is largest AT the joins.
            pa, k = bulge
            t = np.clip(p[:, pa] / r0[pa], -1.0, 1.0)
            sc = np.clip(1.0 + k * (1.0 - t * t), 0.25, 2.0)
            r = np.tile(r0, (len(p), 1))
            for ax in range(3):
                if ax != pa: r[:, ax] = r0[ax] * sc
        if taper is not None:                              # taper=(src, dst, k): radius along dst scales by 1 + k * p[src]/r[src]
            sa, da, k = taper; r = np.tile(r0, (len(p), 1)); r[:, da] = r0[da] * np.clip(1 + k * p[:, sa] / r0[sa], 0.25, 2.0)
        if power == 2.0 and taper is None:                                  # iq's ellipsoid distance bound: much closer to a true distance than |q|-1
            k0 = np.linalg.norm(p / r, axis=1); k1 = np.linalg.norm(p / (r * r), axis=1)
            return np.where(k1 > 1e-12, k0 * (k0 - 1.0) / np.maximum(k1, 1e-12), -r.min())
        q = np.abs(p / r)
        if power == 2.0: return ((q ** 2).sum(1) ** 0.5 - 1.0) * m
        return ((q ** power).sum(1) ** (1.0 / power) - 1.0) * m
    _grow = 1.0
    if taper is not None: _grow = max(_grow, 1.4)
    if prof is not None: _grow = max(_grow, 1.0 + abs(prof[1]))
    if bulge is not None: _grow = max(_grow, 1.0 + abs(bulge[1]))
    ext = np.abs(R) @ r0 * _grow
    if bend is not None:
        _b = np.zeros(3); _b[bend[1]] = abs(bend[2]) * 2.0; ext = ext + _b
    f.bmin = c - ext - 1e-3; f.bmax = c + ext + 1e-3
    return f


def fillet_fuse(fields, radii, h=0.0025, carve=None, coarse=4, post=None, min_rim_cells=2.0, slabs=1, workdir=None, term=None):
    """Union fields in order with skin1.fillet_union (exact rounded union, adds material only in the crease, no seam) and
    mesh. radii[i] is the fillet radius where fields[i] joins the union of fields[:i] (radii[0] unused). carve=[(field, k)] subtracts
    with a rounded rim (core41 smooth subtraction); k=0 subtracts with a plain max, which makes a crease rather than a rim. Returns (V, F)."""
    import skin1, core41 as C
    from core12 import mesh_extract
    for i, (cf, ck) in enumerate(carve or []):      # a carved opening needs a rolled rim of at least two cells: a thinner rim is two sheets the mesher cannot separate
        if 0 < ck < min_rim_cells * h: raise ValueError('carve %d: rim radius %.2f mm is under %.1f cells of h=%.2f mm (%.2f mm). A carved opening needs a rolled rim of at least two cells. k=0 is a SHARP subtraction, a crease and not a rim, and this gate does not apply to it.' % (i, ck * 1e3, min_rim_cells, h * 1e3, min_rim_cells * h * 1e3))
    def d(Q):
        out = fields[0](Q)
        for f, r in zip(fields[1:], radii[1:]): out = skin1.fillet_union(out, f(Q), r)
        for cf, ck in (carve or []): out = np.maximum(out, -cf(Q)) if ck <= 0 else -C._smin(-out, cf(Q), ck)   # k=0: a plain max, a crease at whatever cell the mesher uses
        for pf, pr in (post or []): out = skin1.fillet_union(out, pf(Q), pr)      # masses added after the carve (ridges inside a bowl)
        if term is not None: out = out + term(Q)   # ONE global curvature term on the finished surface, not one per mass
        return out
    kmax = max(radii)
    allf = list(fields) + [p for p, _ in (post or [])]
    bmin = np.min([f.bmin for f in allf], 0) - kmax; bmax = np.max([f.bmax for f in allf], 0) + kmax
    # GRID PHASE: put a grid NODE exactly on x = 0. The masses are mirror-symmetric about x = 0, but the bounding box put
    # the extraction origin off it, so the two halves were sampled at different phases and the DELIVERED surface came out
    # 0.584 mm asymmetric in the median (p90 0.824, max 3.93) everywhere, including the back of the cranium where no
    # mirrored mass exists. Proved on a sphere: symmetric box 0.0000 mm, the same sphere through an off-grid box 0.308 mm.
    # Snapping the x origin to a multiple of h costs at most one cell of window and makes the halves identical.
    import os as _os
    if _os.environ.get('MSC_GRID_X0', '1') == '1':
        bmin = np.array(bmin, float); bmax = np.array(bmax, float)
        bmin[0] = np.floor(bmin[0] / h) * h
        bmax[0] = bmin[0] + np.ceil((bmax[0] - bmin[0]) / h) * h
    if slabs > 1:                                   # same mesh as the whole grid, peak memory divided by slabs (core/slab1.py, test_slab1.py)
        from slab1 import mesh_extract_slabs
        V, F = mesh_extract_slabs(d, bmin, bmax, h=h, coarse=coarse, slabs=slabs, workdir=workdir)
    else:
        r = mesh_extract(d, bmin, bmax, h=h, coarse=coarse)
        V, F = np.asarray(r[0], float), np.asarray(r[1], int)
    V, F, _ = C.fix_pinch(V, F, field=d)
    return V, F


def shell(center, radii, thickness, euler_deg=(0, 0, 0), power=2.0):
    """A HOLLOW ellipsoid: the set of points within `thickness/2` of the ellipsoid's own surface.

    A sheet is a shell. Every time this project has built a surface out of samples - a ring of spheres, ten rings of tubes -
    the samples' union left a seam at every join, and the seam is where the surface folded. A shell has no joins: the
    surface is one iso-surface by construction, and the primitive is exact enough for the mesher because the distance to
    the ellipsoid is already a good distance, so |d| - t/2 is a good distance to the shell.

    thickness is the FULL wall thickness; the wall's mid-surface is the ellipsoid itself."""
    f0 = ellipsoid(center, radii, euler_deg, power=power)
    t = float(thickness)
    def f(P):
        return np.abs(f0(P)) - 0.5 * t
    c = np.asarray(center, float)
    f.bmin = np.asarray(f0.bmin) - t; f.bmax = np.asarray(f0.bmax) + t
    return f


def column(zs, hw, hd, yc, xc=None):
    """A swept elliptical section along a straight vertical spine: half-width hw(z), half-depth hd(z), centre depth yc(z), given as tables over z
    (linearly interpolated, so put the shape in the table). Closed by a flat cut at min(zs) and max(zs). Returns a field with bmin/bmax.
    This is the neck-into-shoulders tool: shoulders are the section changing quickly, not a mass added at the base."""
    zs = np.asarray(zs, float); o = np.argsort(zs); zs = zs[o]; hw = np.asarray(hw, float)[o]; hd = np.asarray(hd, float)[o]; yc = np.asarray(yc, float)[o]
    def f(P):
        P = np.asarray(P); z = P[:, 2]
        w = np.interp(z, zs, hw); d = np.interp(z, zs, hd); y = np.interp(z, zs, yc)
        p = np.stack([P[:, 0] / w, (P[:, 1] - y) / d], 1); q = np.stack([P[:, 0] / w ** 2, (P[:, 1] - y) / d ** 2], 1)
        k0 = np.linalg.norm(p, axis=1); k1 = np.maximum(np.linalg.norm(q, axis=1), 1e-12)
        r = np.where(k0 > 1e-9, k0 * (k0 - 1.0) / k1, -np.minimum(w, d))                 # iq distance bound in the section plane
        return np.maximum(r, np.maximum(zs[0] - z, z - zs[-1]))
    wmax = hw.max(); dmax = hd.max()
    f.bmin = np.array([-wmax, (yc - hd).min(), zs[0]]) - 1e-3; f.bmax = np.array([wmax, (yc + hd).max(), zs[-1]]) + 1e-3
    return f


def tube(points, radius, closed=False):
    """Capsule chain: distance to a polyline minus radius. A rolled edge or a cord of tissue, closed form, so the mesher resolves its diameter
    (about 1.2 cells) and not two sheets. Returns a field with bmin/bmax.

    RADIUS IS A SCALAR OR ONE VALUE PER POINT. A capsule chain with one radius ends in hemispherical caps, so a cord that has to taper to
    nothing at its ends - a lip's crest into its corners, a rim into its root - could only be approximated by unioning constant-radius
    chains. With one radius per point the radius is interpolated along each segment and the taper is in the primitive. The scalar path is
    the original code, unchanged, so every existing caller gets the same field it had."""
    P = np.asarray(points, float)
    if closed: P = np.vstack([P, P[:1]])
    A, B = P[:-1], P[1:]; AB = B - A; L2 = np.maximum((AB * AB).sum(1), 1e-18)
    if np.ndim(radius) > 0:
        rr = np.asarray(radius, float).ravel()
        if rr.size == len(P) - 1: rr = np.append(rr, rr[-1])
        if rr.size != len(P): raise ValueError('tube: radius must be a scalar or one value per point (%d given, %d points)' % (rr.size, len(P)))
        if closed: rr = np.append(rr, rr[0])
        RA, RB = rr[:-1], rr[1:]
        def f(Q):
            Q = np.asarray(Q); out = np.full(len(Q), np.inf)
            for a, ab, l2, ra, rb in zip(A, AB, L2, RA, RB):
                t = np.clip(((Q - a) @ ab) / l2, 0, 1)
                out = np.minimum(out, np.sqrt(((Q - (a + t[:, None] * ab)) ** 2).sum(1)) - (ra + t * (rb - ra)))
            return out
        f.bmin = P.min(0) - rr.max() - 1e-3; f.bmax = P.max(0) + rr.max() + 1e-3
        return f
    def f(Q):
        Q = np.asarray(Q); d2 = np.full(len(Q), np.inf)
        for a, ab, l2 in zip(A, AB, L2):
            t = np.clip(((Q - a) @ ab) / l2, 0, 1); d2 = np.minimum(d2, ((Q - (a + t[:, None] * ab)) ** 2).sum(1))
        return np.sqrt(d2) - radius
    f.bmin = P.min(0) - radius - 1e-3; f.bmax = P.max(0) + radius + 1e-3
    return f
