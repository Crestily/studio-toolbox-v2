"""junction1: ONE junction operator for two or more signed fields, with the continuity class as a parameter.

Nothing in this file knows what the solids are. It takes fields f(P) -> signed distance (negative inside, .bmin/.bmax
optional), a blend width in metres, and a continuity class, and returns one field or one mesh. The seam, the blend
width and the falloff are arguments, never assumptions about a nose, an eye or a face.

THE CONTINUITY CLASS IS A PROPERTY OF THE BLEND FUNCTION, NOT A HOPE. For two fields a and b with width k,

    t = clip(0.5 + 0.5 (b - a) / k, 0, 1)          the position across the blend, 0 deep in b, 1 deep in a
    order 0 (G0):  min(a, b)                        a crease: the field has a corner and the surface has a ring
    order 1 (G1):  b + (a - b) t - k t (1 - t)      iq's polynomial smooth-min: C1 in the field
    order 2 (G2):  b + (a - b) t - 16 k t^3 (1-t)^3 C2 in the field: every derivative of the offset term up to the
                                                    second vanishes at t = 0 and t = 1, so no curvature step either
All three put the same amount of material into the crease at the centre of the blend (k/4 at t = 0.5), so the only thing
that changes between them is how the surface gets there: that is what makes the class comparable instead of confounded.

WHY A C2 FIELD IS THE RIGHT HANDLE FOR A VISIBLE RING. A crease ring is a step in the surface normal. On a field whose
zero set is meshed at cell h, the normal step is the field's gradient step; a C1 field removes the step in the value of
the gradient and leaves a step in its derivative, which at h comparable to k still shows as a line where the shading
changes slope. Order 2 removes that too. The measurement in seam_report() is the check: a ring shows as an angle
between the two sides, and if it does not, the measurement is what is wrong, not the seam.

USAGE
    import junction1 as J
    f = J.junction([m1, m2, m3], k=0.008, order=2)          # one field
    V, F = J.mesh([m1, m2, m3], k=0.008, order=2, h=0.0016) # one mesh
    rep = J.seam_report(V, F, [m1, m2, m3], band=0.0006)    # per seam: angle across it, width of the transition

HONEST LIMITS
- The fields should be close to signed distance near the junction. An ellipsoid bound (mass1.ellipsoid) is first order
  and good to about its smallest radius, which is what the fillet widths here are chosen against.
- k below two cells of h is refused rather than meshed: a blend narrower than the mesh is a crease with a nicer name.
- seam_report measures a MESH, so it reports what the mesher produced, not what the field promised. That is the point:
  the two are allowed to disagree and the disagreement is the finding.
"""
import numpy as np


def smin(a, b, k, order=2):
    """Two fields, one blend of width k and the requested continuity class. order 0 = min (G0), 1 = G1, 2 = G2."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    if k <= 0 or order <= 0:
        return np.minimum(a, b)
    t = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    if order == 1:
        return b + (a - b) * t - k * t * (1.0 - t)
    # ORDER 2 IS A C2 WEIGHT, NOT A STEEPER OFFSET. The first draft used -16 k t^3 (1-t)^3, which is C2 at the ends but
    # concentrates all of its material in the middle of the blend: measured, it turned the surface by 5-14 deg at the seam
    # against G1's 2-6, i.e. the C2 junction was WORSE than the C1 one. The weight has to spread across the whole blend
    # and still have vanishing first AND second derivatives at both ends: the quintic smoothstep does, and the correction
    # w (1 - w) inherits those zeros because w' = 0 there. Same k/4 of material at the centre as order 1.
    w = t ** 3 * (10.0 - 15.0 * t + 6.0 * t * t)
    return b + (a - b) * w - k * w * (1.0 - w)


def junction(fields, k, order=2, region=None, min_cells=None, h=None):
    """Fold two or more fields into one with the same blend width and continuity class at every seam.

    fields : list of callables P -> signed distance (negative inside). Two or more.
    k      : blend width in metres, the caller's number, applied to every seam.
    order  : 0 G0 (crease), 1 G1, 2 G2.
    region : optional callable P -> bool array. Where it is False the fields are plain min-ed, so a junction can be
             confined to part of a body without a second operator.
    min_cells/h: if both given, k under min_cells * h is refused: a blend the grid cannot carry is a crease.
    """
    if len(fields) < 2:
        raise ValueError('junction needs two or more fields, got %d' % len(fields))
    if min_cells is not None and h is not None and 0 < k < min_cells * h:
        raise ValueError('blend width %.3f mm is under %.1f cells of h=%.3f mm (%.3f mm): a blend narrower than the mesh '
                         'is a crease with a nicer name' % (k * 1e3, min_cells, h * 1e3, min_cells * h * 1e3))

    def f(P):
        P = np.asarray(P, float)
        out = fields[0](P)
        for g in fields[1:]:
            v = smin(out, g(P), k, order)
            if region is not None:
                m = np.asarray(region(P), bool)
                v = np.where(m, v, np.minimum(out, g(P)))
            out = v
        return out
    if all(hasattr(g, 'bmin') for g in fields):
        f.bmin = np.min([g.bmin for g in fields], 0) - k
        f.bmax = np.max([g.bmax for g in fields], 0) + k
    return f


def mesh(fields, k, order=2, h=0.0016, coarse=4, region=None, min_cells=2.0):
    """junction() and mesh it: the same mesher and the same pinch repair the rest of core uses."""
    import core12, core41 as C
    f = junction(fields, k, order=order, region=region, min_cells=min_cells, h=h)
    r = core12.mesh_extract(f, f.bmin, f.bmax, h=h, coarse=coarse)
    V, F = np.asarray(r[0], float), np.asarray(r[1], int)
    V, F, _ = C.fix_pinch(V, F, field=f)
    return V, F


def face_normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    L = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(L, 1e-20)


def dihedral_deg(V, F):
    """Per-edge dihedral angle in degrees, and the two faces of each edge."""
    from collections import defaultdict
    n = face_normals(V, F)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    fi = np.concatenate([np.arange(len(F))] * 3)
    key = np.sort(e, axis=1)
    order = np.lexsort((key[:, 1], key[:, 0]))
    key, fi = key[order], fi[order]
    same = np.all(key[1:] == key[:-1], axis=1)
    pairs = np.nonzero(same)[0]
    f0, f1 = fi[pairs], fi[pairs + 1]
    cosang = np.clip((n[f0] * n[f1]).sum(1), -1, 1)
    return np.degrees(np.arccos(cosang)), key[pairs], f0, f1


def vertex_normals(V, F):
    n = face_normals(V, F)
    vn = np.zeros_like(V)
    for c in range(3):
        np.add.at(vn, F[:, c], n)
    L = np.linalg.norm(vn, axis=1, keepdims=True)
    return vn / np.maximum(L, 1e-20)


def vertex_curvature(V, F, vn=None):
    """Per-vertex |curvature| in 1/mm, from the EDGE angle: kappa = dihedral_radians / edge_length, median over the
    1-ring. The vertex-normal form (2 n.e / |e|^2) was tried first and is noise-dominated at this cell: it reported
    2e4 to 5e4 1/mm on a surface whose radii are tens of mm, because a 0.05 rad wobble in a vertex normal over a
    1.6 mm edge is indistinguishable from real curvature. Face normals over an edge are not noisy in that way."""
    dh, key, f0, f1 = dihedral_deg(V, F)
    L = np.linalg.norm(V[key[:, 0]] - V[key[:, 1]], axis=1)
    ok = L > 1e-12
    ke = np.zeros(len(key)); ke[ok] = np.radians(dh[ok]) / L[ok] * 1e-3   # rad/m -> 1/mm
    from collections import defaultdict
    acc = defaultdict(list)
    for i, (a, b) in enumerate(key):
        acc[a].append(ke[i]); acc[b].append(ke[i])
    return np.array([np.median(acc[i]) if acc[i] else 0.0 for i in range(len(V))])


def seam_report(V, F, fields, band=0.0006, shoulder_mm=6.0, step_mm=0.5):
    """Per seam, measured on the mesh: the angle the surface turns ACROSS the seam, and the width over which it turns.

    A seam is the set of vertices where two of the fields are both within `band` of zero and are the two nearest
    fields: that is the junction line by the fields' own definition, not by a guess from the picture.
    jump_deg  : the angle between the mean normal of the faces on field i's side of the seam and field j's side.
                A crease is tens of degrees here; a G2 junction is a few.
    width_mm  : the distance from the seam over which the normal turns through 90 per cent of that angle. A crease
                turns it in one cell; a blend spreads it over its width.
    """
    V = np.asarray(V, float); F = np.asarray(F, int)
    D = np.stack([np.asarray(f(V), float) for f in fields])          # fields x verts
    order = np.argsort(D, axis=0)
    i0, i1 = order[0], order[1]
    ar = np.arange(len(V))
    # THE SEAM IS WHERE THE TWO FIELDS ARE EQUAL, not where both are near zero: on a blended junction the surface sits
    # k/4 OUTSIDE the two original surfaces, so both fields read about +k/4 there and a near-zero test finds nothing at
    # all. Equality of the two nearest fields is the seam by the fields' own definition, on a crease and on a blend alike.
    on = (np.abs(D[i0, ar] - D[i1, ar]) < band) & (i0 != i1)
    n = face_normals(V, F)
    vn = vertex_normals(V, F)
    cen = V[F].mean(1)
    Dc = np.stack([np.asarray(f(cen), float) for f in fields])
    oc = np.argsort(Dc, axis=0)
    out = {}
    h_cells = float(np.median(np.linalg.norm(V[F[:, 1]] - V[F[:, 0]], axis=1)))
    oc_full = order[0]
    dh, key, f0, f1 = dihedral_deg(V, F)
    emid = V[key].mean(1)
    for a, b in sorted({(min(p, q), max(p, q)) for p, q in zip(i0[on], i1[on])}):
        sv = np.nonzero(on & (((i0 == a) & (i1 == b)) | ((i0 == b) & (i1 == a))))[0]
        if len(sv) < 4:
            out[(a, b)] = dict(n=int(len(sv)), note='too few seam vertices to measure')
            continue
        # THE EDGES THAT STRADDLE THE SEAM: both of their faces have these two fields as their nearest pair. The angle
        # between those two faces is the local step in the surface, which is what a crease ring IS. Averaging the
        # normals of the whole two sides instead measures the total turning across the blend, which grows with the
        # blend and reports a wider G2 as a worse junction - the mistake this function made in its first draft.
        pairf = ((oc[0] == a) & (oc[1] == b)) | ((oc[0] == b) & (oc[1] == a))
        # THE STEP IS MEASURED ON THE SEAM EDGES THEMSELVES: both endpoints on the seam locus. A crease turns tens of
        # degrees across one edge there; a blend turns a few. Widening the set to every edge in the junction's
        # neighbourhood instead catches slivers and outliers far from the seam, which is how a G2 came out at 176 deg.
        inseam = np.zeros(len(V), bool); inseam[sv] = True
        m = inseam[key[:, 0]] & inseam[key[:, 1]]
        if m.sum() < 3:
            out[(a, b)] = dict(n=int(len(sv)), note='no edges run along the seam')
            continue
        jump = float(dh[m].max()); med = float(np.median(dh[m])); p95 = float(np.percentile(dh[m], 95))
        # THE WIDTH: how far from the seam the surface is still turning by more than a tenth of that step.
        band_m = pairf[f0] & pairf[f1]
        dmid = np.min(np.linalg.norm(emid[:, None, :] - V[sv][None, :, :], axis=2), axis=1)
        wide = float(dmid[band_m & (dh > 0.1 * max(jump, 1e-9))].max() * 1e3) if jump > 0 else 0.0
        # CURVATURE, because a dihedral cannot tell G1 from G2: both have a continuous normal, and a curvature step
        # shows as a hard highlight on a surface whose normals never jump. Sampled either side of the seam within two
        # cells and reported as the jump between the two medians, in 1/mm.
        kap = vertex_curvature(V, F, vn)
        dvs = np.min(np.linalg.norm(V[:, None, :] - V[sv][None, :, :], axis=2), axis=1)
        near2 = dvs <= 2.0 * h_cells
        sa = near2 & ((oc_full == a)); sb = near2 & ((oc_full == b))
        ka = float(np.median(kap[sa])) if sa.sum() >= 5 else float('nan')
        kb = float(np.median(kap[sb])) if sb.sum() >= 5 else float('nan')
        ksum = abs(ka - kb) if (ka == ka and kb == kb) else float('nan')
        out[(a, b)] = dict(n=int(len(sv)), max_deg=round(jump, 2), p95_deg=round(p95, 2), median_deg=round(med, 2),
                           width_mm=round(wide, 2), kappa_a=None if ka != ka else round(ka, 3),
                           kappa_b=None if kb != kb else round(kb, 3), kappa_jump=None if ksum != ksum else round(ksum, 3))
    return out
