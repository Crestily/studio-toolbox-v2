"""Curve-driven groove and ridge on a built surface: the crease operator.

Transferred from the implicit-field SVG engine's groove-and-ridge operator (crease.py, 167 lines, parked weeks
ago). The geometry is that file's and the two rules below are that file's, kept because each one cost it a bug.
The application is different: there, the tube is subtracted from the FIELD as smax(d, -tube, kg); here the same
tube is applied to the MESH as a displacement.

WHY THE MESH. fillet_fuse refuses a carved rim thinner than two cells of h, which is 3.2 mm at h 1.6, and every
crease a face needs is 1 to 3 percent of head height deep: a 0.3 mm lid crease or a 0.8 mm vermilion border
cannot have a 3.2 mm rim. The geometry does not care how it is applied. A point at distance rho from the tube's
axis is cut by max(0, r - rho) along the normal, which IS the tube's cap, and the rim is the circle rho = r,
where the depth reaches zero with a vertical tangent. That is the turn a zero-radius fillet could not make.

THE TWO RULES.
  1. The tube radius comes from the MAXIMUM depth and the depth profile is carried by the AXIS OFFSET, never by
     r: r = (D^2 + (W/2)^2) / (2D) diverges as D -> 0, and a profile applied through r gave that engine a 1.2 m
     tube that cut slabs through a whole face.
  2. The path is resampled by ARCLENGTH (about 10 mm), not by chord: a chord between seated points cuts below a
     convex surface and pokes out of a concave one, and the groove came out 2 to 4x too deep.

A BRUSH STROKE IS A CREASE. One function takes a path, a width, a depth and a strength; a stroke is a short
path. There is no separate brush code and there should not be.
"""
import numpy as np

def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def catmull_rom(ctrl, sub=12, closed=False):
    P = np.asarray(ctrl, float)
    if closed:
        # A CLOSED BORDER HAS NO ENDS. The lid margin is a closed loop (measured on the real head: the sharpest
        # border on the whole head at 50.1 deg, 60 verts a side), so the curve is wrapped instead of duplicated
        # and the seam is just another sample - there is nothing there to taper.
        P = np.vstack([P[-1], P, P[0], P[1]])
    if len(P) < 3: return P.copy()
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(len(Q) - 3):
        p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        for t in np.linspace(0.0, 1.0, sub, endpoint=False):
            t2 = t * t; t3 = t2 * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(Q[-2])
    return np.array(out)

def resample(pts, spacing=0.010, closed=False):
    d = np.asarray(pts, float)
    if len(d) < 2: return d
    if closed: d = np.vstack([d, d[:1]])
    seg = np.linalg.norm(np.diff(d, axis=0), axis=1)
    n = max(3, int(np.ceil(seg.sum() / max(spacing, 1e-4))) + 1)
    u = np.concatenate([[0.0], np.cumsum(seg)]); u /= max(u[-1], 1e-12)
    want = np.linspace(0.0, 1.0, n)
    return np.stack([np.interp(want, u, d[:, k]) for k in range(3)], 1)

def mesh_normals(V, F):
    a = V[F[:, 1]] - V[F[:, 0]]; b = V[F[:, 2]] - V[F[:, 0]]
    fn = np.cross(a, b)
    N = np.zeros_like(V)
    for j in range(3):
        for k in range(3):
            N[:, k] += np.bincount(F[:, j], weights=fn[:, k], minlength=len(V))
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.maximum(ln, 1e-12)

def seat(V, N, pts, k=1):
    """A curve is a landmark, not a typed-in offset: walk each point onto the nearest surface vertex and take
    that vertex's normal."""
    from scipy.spatial import cKDTree
    T = cKDTree(V)
    _, idx = T.query(np.asarray(pts, float), k=k)
    idx = np.atleast_1d(idx)
    return V[idx], N[idx]

def tube_geom(depth, width):
    D = np.maximum(np.asarray(depth, float), 2e-4); W = np.asarray(width, float)
    r = (D * D + 0.25 * W * W) / (2.0 * D)
    return r, r - D

def _resample_pair(P, Nn, spacing, closed):
    """Resample a curve AND its normals on the same parameter. Resampling the normals on their own arclength is
    wrong: a unit-normal array is 0.05 mm long, so it came back with 3 samples against the curve's 43."""
    P = np.asarray(P, float); Nn = np.asarray(Nn, float)
    if closed: P = np.vstack([P, P[:1]]); Nn = np.vstack([Nn, Nn[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    u = np.concatenate([[0.0], np.cumsum(seg)]); u = u / max(u[-1], 1e-12)
    n = max(3, int(np.ceil(seg.sum() / max(spacing, 1e-4))) + 1)
    want = np.linspace(0.0, 1.0, n)
    S = np.stack([np.interp(want, u, P[:, k]) for k in range(3)], 1)
    Nn2 = np.stack([np.interp(want, u, Nn[:, k]) for k in range(3)], 1)
    Nn2 = Nn2 / np.maximum(np.linalg.norm(Nn2, axis=1, keepdims=True), 1e-12)
    return S, Nn2

def _dist_to_polyline(P, A, B, AB, L2):
    out = np.full(len(P), np.inf)
    for a, ab, l2 in zip(A, AB, L2):
        t = np.clip(((P - a) @ ab) / l2, 0.0, 1.0)
        out = np.minimum(out, np.linalg.norm(P - (a + t[:, None] * ab), axis=1))
    return out

def _axis(S, N, r, prof, outward):
    e = r - prof
    return S + (N * e[:, None] if outward else -N * e[:, None])

def crease(V, N, ctrl, width=0.004, depth=0.0, ridge=0.0, ridge_ctrl=None, ridge_width=None,
           spacing=0.010, taper=0.25, sub=12, seat_pts=True, closed=False, normals=None):
    """One call: a path, a width, a depth, a strength. depth > 0 cuts a groove, ridge > 0 raises a roll, both
    together give the pair (a groove with a ridge beside it). Returns the displaced vertices.

    normals: pass the surface normal at each control point when it is KNOWN analytically (the lid loop comes off the
    mass field, so its normal is grad U). Seating by nearest vertex is wrong near a hole: a point 1.8 mm outside the
    aperture rim is nearer the tunnel wall than the skin, so the seat drags the curve into the hole - measured, the
    lid loop came back 29.3 x 13.6 mm from a 25.6 x 10.2 mm curve, with single-point jumps of 5.4 mm."""
    V = np.asarray(V, float)
    out = V.copy()
    if depth and depth > 0:
        P = resample(catmull_rom(ctrl, sub, closed), spacing, closed)
        if normals is not None:
            S, Nn = _resample_pair(ctrl, normals, spacing, closed)
        elif seat_pts:
            S, Nn = seat(V, N, P)
        else:
            S, Nn = P, np.tile(N[np.argmin(np.linalg.norm(V - P[0], axis=1))], (len(P), 1))
        u = np.linspace(0.0, 1.0, len(S))
        tp = np.ones(len(S)) if closed else smoothstep(0.0, taper, u) * smoothstep(0.0, taper, 1.0 - u)
        D0 = float(depth); r, _ = tube_geom(D0, width)
        ax = _axis(S, Nn, r, D0 * tp, outward=True)
        A, B = ax[:-1], ax[1:]; AB = B - A; L2 = np.maximum((AB * AB).sum(1), 1e-18)
        rho = _dist_to_polyline(V, A, B, AB, L2)
        # THE DEPTH IS THE CONTRACT. Where the surface curves toward the axis faster than the tube radius (the
        # canthi), rho drops and the raw cut would go past D - measured, a 0.70 mm groove cut 2.31 mm into the
        # inner canthus. The rim is where cut reaches zero (rho = r) and is untouched; only the interior is capped.
        cut = np.minimum(np.maximum(0.0, r - rho), D0)
        out = out - N * cut[:, None]
    if ridge and ridge > 0:
        P = resample(catmull_rom(ridge_ctrl if ridge_ctrl is not None else ctrl, sub, closed), spacing, closed)
        S, Nn = seat(V, N, P) if seat_pts else (P, N[:len(P)])
        u = np.linspace(0.0, 1.0, len(S))
        tp = np.ones(len(S)) if closed else smoothstep(0.0, taper, u) * smoothstep(0.0, taper, 1.0 - u)
        H0 = float(ridge); Wr = ridge_width if ridge_width else width
        r, _ = tube_geom(H0, Wr)
        ax = _axis(S, Nn, r, H0 * tp, outward=False)
        A, B = ax[:-1], ax[1:]; AB = B - A; L2 = np.maximum((AB * AB).sum(1), 1e-18)
        rho = _dist_to_polyline(V, A, B, AB, L2)
        lift = np.maximum(0.0, r - rho)
        out = out + N * lift[:, None]
    return out
