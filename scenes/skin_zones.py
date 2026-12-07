"""Material zones for the face: where the vermilion is, where the nose tip and the cheeks are, where the sockets and the
brow sit, and how wet each of those is. Colour and roughness, nothing else - no geometry, no texture map.

READ-ONLY ON THE GEOMETRY. This file adds nothing to scenes/skin_face.py and imports nothing from it: the anchors are
found in the point cloud it is handed, so it cannot drift out of step with the mesh and cannot conflict with a patch to
that file. The macro surface is recovered from the cloud itself - the front-most point in each 2 mm (x, z) cell, then a
median filter over the grid, which removes the lips, the nose and the brow ridges and leaves the muzzle behind them. A
point's height above that surface is what says "lip" rather than "somewhere below the nose", and it moves with the mesh
because it is measured on the mesh.

usage:
    import skin_zones as SZ
    parts = SZ.apply(parts)          # tints colours and varies roughness in place on copies
    masks = SZ.masks(P, N)           # the weights themselves, for a diagnostic frame
"""
import numpy as np
from scipy import ndimage

X0, X1, Z0, Z1, CELL = -0.095, 0.095, -0.135, 0.125, 0.002


def _macro_surface(P, smooth=9):
    """Front-most y in each (x, z) cell, median-filtered: the muzzle without the lips, the nose or the brow on it."""
    nx = int((X1 - X0) / CELL) + 1
    nz = int((Z1 - Z0) / CELL) + 1
    ix = np.clip(((P[:, 0] - X0) / CELL).astype(np.int64), 0, nx - 1)
    iz = np.clip(((P[:, 2] - Z0) / CELL).astype(np.int64), 0, nz - 1)
    front = np.full((nx, nz), np.inf)
    np.minimum.at(front, (ix, iz), P[:, 1])
    fin = np.isfinite(front)
    if not fin.any():
        return np.full(len(P), np.nan)
    fill = np.where(fin, front, np.nanmedian(front[fin]))
    sm = ndimage.median_filter(fill, smooth)
    return sm[ix, iz]


def _soft(d, r):
    """1 at d = 0, 0 at d >= r, smooth in between."""
    t = np.clip(d / max(r, 1e-9), 0.0, 1.0)
    return 1.0 - t * t * (3.0 - 2.0 * t)


def _grid_of(P, N):
    """(x, z) grids of the two things the zones need: how far the surface stands proud of the macro surface, and how
    much of it faces the camera. Built on the grid rather than per point because a per-point threshold on a sampled
    cloud crosses the point noise and combs the mask - visible as horizontal streaks along the lip. On the grid the
    masks are smooth by construction, and every zone below is an (x, z) region anyway."""
    nx = int((X1 - X0) / CELL) + 1
    nz = int((Z1 - Z0) / CELL) + 1
    ix = np.clip(((P[:, 0] - X0) / CELL).astype(np.int64), 0, nx - 1)
    iz = np.clip(((P[:, 2] - Z0) / CELL).astype(np.int64), 0, nz - 1)
    mac = _macro_surface(P)
    dy = np.clip(mac - P[:, 1], -0.02, 0.02)
    fwd = np.clip(-N[:, 1], 0.0, 1.0)
    proud = np.full((nx, nz), -1.0)
    face = np.zeros((nx, nz))
    np.maximum.at(proud, (ix, iz), dy)
    np.maximum.at(face, (ix, iz), fwd)
    proud = ndimage.uniform_filter(proud, 3)
    face = ndimage.uniform_filter(face, 3)
    return (ix, iz, proud[ix, iz], face[ix, iz])


def masks(P, N):
    """Weight in [0,1] per point for each zone. P, N: (n,3) positions and normals of the skin cloud."""
    P = np.asarray(P, float); N = np.asarray(N, float)
    x, z = P[:, 0], P[:, 2]
    _, _, proud, fwd = _grid_of(P, N)
    out = {}

    # the band is ASYMMETRIC: it stops 5 mm above the mouth line, because the philtrum ridge stands proud too and a
    # symmetric band paints a red streak from the upper lip up to the nose
    band = _soft(np.maximum(0.0, np.maximum(z + 0.0485, -(z + 0.0685))), 0.004) * _soft(np.maximum(0.0, np.abs(x) - 0.030), 0.007)
    out['lip'] = _soft(np.maximum(0.0, 0.0011 - proud), 0.0011) * band * fwd
    nb = _soft(np.maximum(0.0, np.abs(z + 0.029) - 0.010), 0.005) * _soft(np.maximum(0.0, np.abs(x) - 0.021), 0.006)
    out['nose'] = _soft(np.maximum(0.0, 0.0020 - proud), 0.0022) * nb * fwd
    ch = np.zeros(len(P))
    for _s in (1, -1):
        d = np.sqrt(((np.abs(x) - 0.040) / 0.028) ** 2 + ((z + 0.004) / 0.024) ** 2)
        ch = np.maximum(ch, _soft(d, 1.0))
    out['cheek'] = ch * fwd
    sk = np.zeros(len(P))
    eye_x = []
    for _s in (1, -1):
        sel = (np.sign(x) == _s) & (z > 0.0) & (z < 0.045) & (fwd > 0.3)
        if sel.sum() > 50:
            eye_x.append(float(np.median(x[sel])))
    if len(eye_x) == 2:
        for ex in eye_x:
            d = np.sqrt(((x - ex) / 0.020) ** 2 + ((z - 0.0205) / 0.014) ** 2)
            sk = np.maximum(sk, _soft(d, 1.15))
    out['socket'] = sk * fwd
    br = np.zeros(len(P))
    for _s in (1, -1):
        d = np.sqrt(((np.abs(x) - 0.030) / 0.026) ** 2 + ((z - 0.0365) / 0.006) ** 2)
        br = np.maximum(br, _soft(d, 1.0))
    out['brow'] = br * fwd
    return out


# WHAT EACH ZONE DOES. Colour is a multiplier on the scene's own skin albedo, so it moves if that changes; roughness is
# the value the shader gets, so the lips and the nose tip catch a tight bright highlight and the cheek next to them
# stays matte. Wet-on-the-lips, dry-everywhere-else is most of what separates skin from clay.
TINT = {'lip': (1.00, 0.46, 0.44), 'nose': (1.06, 0.86, 0.82), 'cheek': (1.08, 0.80, 0.76),
        'socket': (0.78, 0.74, 0.79), 'brow': (0.34, 0.29, 0.27)}
ROUGH = {'lip': 0.32, 'nose': 0.36, 'cheek': 0.60, 'socket': 0.62, 'brow': 0.58}
STRENGTH = {'lip': 1.0, 'nose': 0.9, 'cheek': 0.9, 'socket': 0.85, 'brow': 0.95}


def apply(parts, verbose=False):
    """Return parts with the skin part's colours tinted and its roughness varied. Other parts are untouched."""
    out = []
    for p in parts:
        q = dict(p)
        P = np.asarray(p['verts'], float); N = np.asarray(p['normals'], float)
        C = np.asarray(p.get('colors', (0.7, 0.7, 0.7)), float)
        if C.ndim == 1:
            C = np.broadcast_to(C, (len(P), 3)).copy()
        R = p.get('rough', 0.55)
        R = np.broadcast_to(np.asarray(R, float), (len(P),)).astype(float).copy()
        # only the skin: a part that is mostly wet (an eye) is not skin and keeps its own material
        if float(np.median(R)) < 0.30 or len(P) < 500:
            out.append(q); continue
        m = masks(P, N)
        tint = np.ones_like(C)
        for k, w in m.items():
            s = (w * STRENGTH[k])[:, None]
            tint = tint * (1.0 + s * (np.asarray(TINT[k]) - 1.0))
            R = R + (w * STRENGTH[k]) * (ROUGH[k] - R)
        q['colors'] = np.clip(C * tint, 0.0, 1.0)
        q['rough'] = R
        if verbose:
            print('[zones] ' + '  '.join('%s %.1f%%' % (k, 100.0 * float((w > 0.5).mean())) for k, w in m.items()))
        out.append(q)
    return out
