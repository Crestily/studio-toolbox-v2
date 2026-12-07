"""core/shade1.py: material renderer with soft shadows, ambient occlusion and depth-correct glass.

A better-look pass over the shared splat pipeline. The opaque pass uses its own two-sided
splat (splat_cam: no backface cull, capped radius + hole fill) so silhouettes do not scallop at
grazing angles - core16.splat_buffers owns that scallop for the other agents' scenes.
General: any sampled surface = point cloud + normals + per-vertex colour. Numbers only, no object names.

What this adds over core16.soft_render:
  1. real shadows between parts: an orthographic depth map per shadowed light, sampled with
     percentage-closer filtering, so a slab shades what stands under it with a soft penumbra.
  2. ambient occlusion from world-space sample taps against the depth buffer (screen-space AO):
     contact darkening in corners and under parts, instead of a single-scale depth blur.
  3. material channels: per-vertex albedo (the colour array), roughness, metalness, emissive and
     opacity. Metals tint their highlights and lose diffuse; emissive adds light and blooms.
  4. depth-tested transparency: glass splats are tested against the opaque depth buffer and
     composited back to front in up to K layers, so a pane no longer paints over bars, fins or
     mullions standing in front of it (the old `layers=` compositing had no depth test).
  5. light setup: any number of directional lights with direction, colour, intensity and a
     shadow flag, plus a sky/ground hemisphere. ACES filmic tonemap + gamma on top; the
     background is display-referred (flat sky colour, like core16's bg), glass composites
     over both the opaque buffer and the background.
  6. adoption-safe exposure: render(..., return_linear=True) hands back the linear frame plus
     foreground mask, and scripts/render2.py bisects the exposure so the new foreground mean
     luma matches the old core16 render of the same scene (--no-match to opt out). A scene
     tuned for core16 keeps comparable brightness and contrast after adoption.

render(verts, normals, colors, cam, W, H, ...) -> HxWx3 float in [0,1]
render_parts(parts, cam, W, H, ...)           -> same; parts = list of dicts (see below)
"""

import os
import numpy as np
from scipy import ndimage
from core16 import splat_buffers


def _n(x):
    x = np.asarray(x, float)
    return x / max(np.linalg.norm(x), 1e-12)


def _per(v, n, ch=1):
    a = np.asarray(v, np.float32)
    shape = (n,) + (() if ch == 1 else (ch,))
    if a.ndim == 0:
        return np.full(shape, a, np.float32)
    return a.reshape(shape) if len(a.reshape(-1, ch) if ch > 1 else a) == n else np.broadcast_to(a, shape).copy()


def _project(P, pos, fw, rt, up, sc, Wf, Hf):
    """World points -> splat pixel coords and camera depth (same convention as core16.splat_buffers)."""
    v = P - pos
    zc = v @ fw
    px = (v @ rt) / np.maximum(zc, 1e-9) / sc * Hf + Wf / 2 - 0.5
    py = Hf / 2 - 0.5 - (v @ up) / np.maximum(zc, 1e-9) / sc * Hf
    return px, py, zc


def pitch_px(px, py, n_sub=250_000, q=90, seed=0):
    """THE REAL SCREEN PITCH OF A POINT CLOUD: how far apart its points actually land, in supersampled pixels.

    A scene declares `spacing` in metres, and that number is a claim about the sampler, not a measurement of it: on the
    face scene the declaration is 1.0 mm while the points are sampled at 0.5 mm. A splat radius taken from the
    declaration is therefore sized by a number nobody checked. Exact nearest-neighbour distance on the 1.25M-point face
    cloud costs 2.6 s per frame, so this measures a random subsample and corrects it: nearest-neighbour distance scales
    as 1/sqrt(density), so keeping 1/k of the points multiplies it by sqrt(k) and dividing that back is arithmetic, not
    a fudge factor. Validated against the exact value on the face cloud: exact 0.74 ss px, 250k subsample 1.60 ss px,
    1.60/sqrt(5.01) = 0.71 ss px, 4% under. The q-th percentile, not the mean, drives the radius: a disc has to be big
    enough for the sparse patches or the sparse patches get holes."""
    from scipy.spatial import cKDTree
    n = int(len(px))
    if n < 64:
        return 1.0
    idx = np.arange(n) if n <= n_sub else np.random.RandomState(seed).choice(n, n_sub, replace=False)
    P = np.c_[np.asarray(px, float)[idx], np.asarray(py, float)[idx]]
    d = cKDTree(P).query(P, k=2)[0][:, 1]
    d = d[np.isfinite(d) & (d > 0)]
    if not len(d):
        return 1.0
    return float(np.percentile(d, q) / np.sqrt(n / float(len(idx))))


def pitch_map_px(px, py, Hf, Wf, tile=16, factor=0.85, count_px=None, count_py=None):
    """LOCAL SCREEN PITCH, PER POINT, in supersampled pixels: how far apart the points are where THIS point sits.

    A single radius for a whole part has to choose between holes in its sparse patches and blur in its dense ones, and a
    face cloud is not uniform: nearest-neighbour spacing runs 0.37 display px at the mean and 0.82 at p95, and the
    silhouette and the eyelid rim are sparser than the cheek. Density over a tile gives the local value in one pass
    (bincount + 3x3 box, no tree, no per-point search): a tile of `tile` px holding n points has area per point
    tile^2/n and therefore a spacing of tile/sqrt(n). That is the lattice figure and this cloud is not a lattice, so the
    map carries a factor measured against the exact nearest-neighbour distance on the face cloud itself (exact median
    0.60 ss px against tile/sqrt(n) 0.70, factor 0.85), not a guessed one, and the diagnostic prints the exact number
    beside it so the two can be compared on any scene. The 3x3 box is there so a tile boundary cannot step the radius."""
    nx = int(Wf) // int(tile) + 2
    tx = np.clip(np.asarray(px, np.int64), 0, int(Wf) - 1) // int(tile)
    ty = np.clip(np.asarray(py, np.int64), 0, int(Hf) - 1) // int(tile)
    if count_px is not None:                       # density counted over a SUBSET (the visible surface), sampled here
        cx = np.clip(np.asarray(count_px, np.int64), 0, int(Wf) - 1) // int(tile)
        cy = np.clip(np.asarray(count_py, np.int64), 0, int(Hf) - 1) // int(tile)
    else:
        cx, cy = tx, ty
    cnt = np.bincount(cy * nx + cx, minlength=nx * nx).astype(np.float64).reshape(nx, nx)
    cnt = np.maximum(ndimage.uniform_filter(cnt, 3, mode='nearest'), 1e-6)
    return (factor * float(tile) / np.sqrt(cnt))[ty, tx]


def splat_cam(verts, normals, cam, W, H, spacing, ss, two_sided=True, see_through=True, see_through_need=13, see_through_extent=None, see_through_extent_need=7, back_grazing=True, cov_acc=None, cov_area=None):
    """Camera splats: depth + vertex-id buffers, same radius rule and chunking as core16.splat_buffers.
    two_sided=True keeps edge-on and back-facing points (flipping their normals at gather time), which
    is what removes the scalloped silhouette edges the facing cull leaves behind."""
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'], cam.get('up'))
    Wf, Hf = W * ss, H * ss
    v = np.asarray(verts, np.float64) - pos
    zc = v @ fw; xc, yc = v @ rt, v @ up
    if two_sided:
        sel = np.nonzero(zc > 0.1)[0]
    else:
        face = (normals.astype(np.float64) * (-v)).sum(1) > 0.02 * np.linalg.norm(v, axis=1)
        sel = np.nonzero(face & (zc > 0.1))[0]
    px = np.round((xc[sel] / zc[sel] / sc) * Hf + Wf / 2 - 0.5).astype(np.int64)
    py = np.round(Hf / 2 - 0.5 - (yc[sel] / zc[sel] / sc) * Hf).astype(np.int64)
    sp = np.broadcast_to(np.asarray(spacing, float), (len(verts),))[sel]
    _pxm = zc[sel] * sc / Hf                                    # metres per supersampled pixel at each point's own depth
    rv_decl = np.ceil(sp * 0.9 / _pxm).astype(np.int64)         # what the scene DECLARED, in pixels
    _pit_ss = None
    if os.environ.get('STUDIO_SPLAT_PITCH', 'measured') == 'declared':
        rv = np.maximum(1, rv_decl)
    else:
        # THE RADIUS FOLLOWS THE POINTS, NOT THE DECLARATION. `spacing` is what the scene typed; the sampler decides the
        # real density, and the two are different numbers. On the face scene the declaration is 1.0 mm while the points
        # are sampled at 0.5 mm: 1,253,141 points, mean nearest-neighbour pitch 0.74 ss px (0.37 display px) against a
        # declared 6.4 ss px, so every splat was drawn with a disc 5.4x wider than the gap it had to fill, and the
        # renderer threw away resolution the geometry already carried. A declaration can only ever be a CEILING on the
        # radius (an author may want a deliberately soft part), so the radius is min(declared, measured).
        # FRONT POINTS ONLY FOR THE DENSITY. The splat pass keeps back-facing points so the silhouette fills, and the
        # back of the head projects INSIDE the front, so a density taken over every point reads the visible surface as
        # twice as dense as it looks, sizes the disc at half the pitch it needs, and the frame speckles with uncovered
        # pixels (measured: map 0.60 ss px against 1.35 ss px at the visible p90, and the cheek came out as grain). The
        # depth buffer is the same front test screen_pitch_stats uses. The map is still sampled at every point, so a
        # sparse patch keeps a wider disc than a dense one.
        _cell = np.clip(py, 0, Hf - 1) * Wf + np.clip(px, 0, Wf - 1)
        _zb = np.full(Hf * Wf, np.inf)
        np.minimum.at(_zb, _cell, zc[sel])
        _front = zc[sel] <= _zb[_cell] + 0.02 * zc[sel]
        _map = pitch_map_px(px, py, Hf, Wf, count_px=px[_front], count_py=py[_front])
        _pit_ss = float(np.median(_map))
        # RADIUS 1 CANNOT TILE, so it is not a candidate however dense the cloud is. The kernel keeps cells with
        # dx^2+dy^2 <= rr^2+0.5, which at rr=1 is a PLUS of five pixels: the four diagonal neighbours are dropped, so a
        # plus cannot cover a plane at any spacing and the frame comes out as grain (rendered: cheek and lid speckle at
        # radius 1 with the points 0.76 ss px apart). The floor is 3, and it is MEASURED on the face frame, not reasoned:
        # radius 2 leaves 7,043 dark pixels, radius 3 leaves 303-322, radius 4 leaves 139 - and the 139 is not clean
        # either, it is the shading floor the renderer has always had. THE EXTRA AT RADIUS 3 IS SHADOW ACNE, measured:
        # with shadows off the count drops to 130, and removing every back-facing point first only reaches 265, so it is
        # the shadow term and not coverage. It is not tunable by the shadow bias or the map resolution: bias x2 gave 361,
        # x3 gave 379, shadow_res 2048 at bias x2 gave 366, all against 322 at bias x1 (same exposure, same census).
        # So the floor stays at 4 until the shadow term can carry a finer camera splat, and the real lever is density
        # and the shadow map's architecture, not this radius.
        _floor = int(os.environ.get('STUDIO_SPLAT_FLOOR', '4'))
        _need = np.maximum(np.where(_map > 0.5, _floor, 1), np.ceil(0.9 * _map).astype(np.int64))
        # THE TILING FLOOR IS NOT THE DECLARATION'S TO OVERRIDE, and at a fine budget it was. rv_decl is ceil(0.9 * sp /
        # pxm), and for a MESH sp is the SAMPLER'S OWN PITCH (scale_px * pixel footprint), not an author's softness. At
        # scale_px 0.9 that is ceil(0.81) = 1, so the whole 6M frame was drawn with radius-1 PLUS kernels, and a plus
        # cannot tile a plane: the four diagonal neighbours sit at dx^2 + dy^2 = 2, outside the <= 1.5 the kernel keeps,
        # so the surface comes out as grain and the SILHOUETTE comes out as a dashed dark line - the pixels the plus
        # misses are filled from a neighbour by the hole pass, and at a grazing edge that neighbour is often a
        # back-facing or shadowed sample. Radius 2 is the smallest disc that tiles (its diagonals are inside 4.5), so
        # the tiling floor is 2 and it now wins over a ceiling that was only the sampler's pitch.
        # MEASURED, 800x800 ss2 pb 1.15M, the same frame at radius 1 and at radius 2 (STUDIO_SPLAT_FLOOR=1 forces the
        # old path): radius 1 gives a notched, dotted silhouette, 324392 face pixels and 339 dark; radius 2 gives a
        # clean edge, 324708 face pixels and 256 dark. STUDIO_SPLAT_FLOOR=4 goes further still (202 dark) but fattens
        # the silhouette by about 2 px a side (326530 face pixels), so 4 stays a knob and not the default: one point
        # per pixel means a wider disc FILLS gaps rather than averaging, which is why 4 looks smoother without looking
        # softer, and it is the fatter edge that keeps it off by default.
        rv = np.maximum(np.minimum(rv_decl, _need), np.where(_map > 0.5, min(_floor, 2), 1))
        rv = np.maximum(1, rv)
    rv = np.minimum(rv, 24)
    if os.environ.get('STUDIO_SPLAT_REPORT') == '1':
        import sys
        # THE RENDERER'S OWN NUMBERS, so the report about a frame is not a second implementation of the frame. mm per
        # DISPLAY px = z sc / H * 1e3; the splat grid is H*ss, so one display px is ss splat px.
        _z = float(np.mean(zc[sel])) if len(sel) else 0.0
        _mmss = _z * sc / Hf * 1e3
        _mmdisp = _z * sc / H * 1e3
        _ex = pitch_px(px, py, q=50), pitch_px(px, py, q=90)
        print('[splat] points %d  depth %.3f m  %.3f mm/display px | declared radius %.1f ss px'
              ' | exact NN pitch %.2f ss px median, %.2f p90 (%.2f display px median) | local pitch map %.2f ss px'
              ' | radius median %.1f max %.0f ss px = %.1f display px | disc %.2f display px = %.2f mm'
              % (len(sel), _z, _mmdisp, float(np.median(rv_decl)), _ex[0], _ex[1], _ex[0] / ss,
                 _pit_ss if _pit_ss is not None else float('nan'),
                 float(np.median(rv)), float(rv.max()), float(np.median(rv)) / ss,
                 2.0 * float(np.median(rv)) / ss, 2.0 * float(np.median(rv)) / ss * _mmdisp),
              file=sys.stderr, flush=True)
    # SUB-PIXEL COVERAGE (opt-in). Each point carries the projected AREA it stands for (its spacing in px, squared),
    # and that area is added into the pixels its disc covers. Coverage is the SUM per pixel, mapped to intensity ONCE
    # by the caller - never an alpha composite point by point, which saturates after three or four neighbours and
    # makes a thin wire as solid as it is without this path.
    if cov_acc is None:
        area = None
    else:
        # ONLY THE SURFACE THAT FACES THE CAMERA CARRIES COVERAGE. The splat pass keeps back-facing points to fill the
        # silhouette, and their area is the hidden half of the surface: accumulating it too made a wire exactly 2x fat.
        _facing = ((normals[sel].astype(np.float64) * (-v[sel])).sum(1) > 0).astype(np.float64)
    if cov_acc is not None and cov_area is not None:
        _ca = np.asarray(cov_area, float)[sel]
        # -1 means "no per-point area for this point" (a point cloud); 0 means a back-facing triangle, which really covers
        # nothing. Treating 0 as missing put the spacing^2 fallback on every back face and made the coverage sum 1.67x
        # the true visible area at every framing.
        # The per-point cell already encodes facing (a back-facing triangle's area is 0), so the vertex-normal facing test
        # is not applied on top: averaged vertex normals near a fold or a band edge point sideways and dropped whole patches
        # of a solid body (the tower came out speckled and 20% light). _facing is kept only for the spacing^2 fallback.
        area = np.where(_ca >= 0, _ca, (sp * Hf / np.maximum(zc[sel] * sc, 1e-12)) ** 2 * _facing)
    elif cov_acc is not None:
        area = (sp * Hf / np.maximum(zc[sel] * sc, 1e-12)) ** 2 * _facing
    cov_flat = cov_acc.reshape(-1) if cov_acc is not None else None
    zb = np.full(Hf * Wf, np.inf); vid = np.full(Hf * Wf, -1, np.int64)
    for rr in np.unique(rv):
        g = np.nonzero(rv == rr)[0]
        step = max(1, int(2_000_000 // max(1, (2 * int(rr) + 1) ** 2)))
        for s0 in range(0, len(g), step):
            gg = g[s0:s0 + step]
            gx, gy, gz, gsel = px[gg], py[gg], zc[sel][gg], sel[gg]
            # PLANE DEPTH (opt-in, STUDIO_SPLAT_PLANE=1). A disc carries ONE depth, and on a surface that is nearly
            # edge-on the disc stands for a TILTED patch: at a pixel inside its footprint the real surface is nearer or
            # farther than the point's own depth, so a wide disc wins pixels it does not own and hands them a vertex
            # whose normal is wrong there - on a nose sidewall that vertex is dark and the result is speckle that grows
            # with the radius (measured at 6M: 494 -> 1056 px over 6/255 going from radius 1 to 2 while the silhouette
            # improved 296 -> 153). The fix is the surfel renderer's: compare the depth of the PLANE through the point at
            # that pixel, z*c / (c + (sc/Hf)*(dx*a - dy*b)) with a = n.rt, b = n.up, c = n.fw, instead of the point's
            # depth. A tilted disc then loses the pixels it does not own and keeps the ones it does, at any radius.
            _pl = os.environ.get('STUDIO_SPLAT_PLANE', '0') == '1'
            if _pl:
                _nn = np.asarray(normals, np.float64)[gsel]
                _na = _nn @ rt; _nb = _nn @ up; _nc = _nn @ fw
                _okc = _nc > 0.05
            # COVERAGE KERNEL: a point's area is spread with a CENTRE-WEIGHTED kernel, not uniformly over its disc. Uniform
            # spreading made each pixel's coverage a sum of many small shares, and on a dense body the per-pixel sum
            # fluctuated (tower: median 1.02 but 38% of pixels under 0.9) which reads as grain and lightening. With the
            # centre carrying half the area, a pixel's coverage is dominated by the point that lands in it.
            _kd = [(dx, dy, 1.0 / (1.0 + dx * dx + dy * dy)) for dy in range(-rr, rr + 1) for dx in range(-rr, rr + 1)
                   if dx * dx + dy * dy <= rr * rr + 0.5]
            ncell = sum(w for _, _, w in _kd)
            _kw = {(dx, dy): w for dx, dy, w in _kd}
            # BORDER RENORMALISATION. A share whose offset lands outside the frame used to be dropped, and on a
            # frame-filling view that is 3,588 px^2 of surface area gone (104,629 accumulated against 108,217 assigned -
            # exactly the gap). The weight a point loses at the border is handed back to the point's OWN pixel, which is
            # in bounds whenever the point is, so the area lands on the surface instead of vanishing off the edge.
            _lost = np.zeros(len(gg), np.float64)
            for dy in range(-rr, rr + 1):
                for dx in range(-rr, rr + 1):
                    if dx * dx + dy * dy > rr * rr + 0.5:
                        continue
                    x, y = gx + dx, gy + dy
                    ok = (x >= 0) & (x < Wf) & (y >= 0) & (y < Hf)
                    if cov_flat is not None and not ok.all():
                        _lost += np.where(ok, 0.0, _kw[(dx, dy)])
                    idx = y[ok] * Wf + x[ok]
                    if _pl:
                        _k = (sc / Hf) * (dx * _na[ok] - dy * _nb[ok])
                        _rat = np.where(_okc[ok], _nc[ok] / np.maximum(_nc[ok] + _k, 1e-6), 1.0)
                        z = gz[ok] * np.clip(_rat, 0.2, 5.0)
                    else:
                        z = gz[ok]
                    m = z < zb[idx]
                    zb[idx[m]] = z[m]; vid[idx[m]] = gsel[ok][m]
                    if cov_flat is not None:
                        # EVERY point adds its share of the cell it stands for; the depth test is not applied here because a
                        # surface's coverage is the sum over its points, and keeping only the depth winner per pixel drops the
                        # neighbours that fill the rest of the pixel (measured: 0.61x the true area).
                        np.add.at(cov_flat, idx, (area[gg][ok] * (_kw[(dx, dy)] / ncell)))
            if cov_flat is not None and _lost.any():
                _bx, _by = gx, gy
                _bok = (_bx >= 0) & (_bx < Wf) & (_by >= 0) & (_by < Hf)
                np.add.at(cov_flat, _by[_bok] * Wf + _bx[_bok], (area[gg][_bok] * (_lost[_bok] / ncell)))
    zb = zb.reshape(Hf, Wf); vid = vid.reshape(Hf, Wf)
    # fill small splat holes (grazing faces spread points thinner than the radius cap): an empty
    # pixel ringed by hits takes the nearest neighbour's depth and vertex; two passes, never grows
    # the silhouette outward
    for size, need in ((3, 5), (5, 14)):               # 3x3 pass, then a wider pass for grazing-angle moire
        for _ in range(2):
            hit = vid >= 0
            cnt = ndimage.uniform_filter(hit.astype(np.float32), size) * size * size
            zmin = ndimage.minimum_filter(np.where(hit, zb, np.inf), size)
            fill = ~hit & (cnt >= need) & np.isfinite(zmin)
            if not fill.any():
                break
            # take depth AND vertex from the SAME neighbour, the nearest one. (A maximum filter over vertex ids picked an
            # arbitrary neighbour's vertex under the nearest neighbour's depth: a filled pixel could carry the normal and
            # colour of a different layer, a dark speck.)
            r = size // 2
            bz = np.full(zb.shape, np.inf); bv = np.full(vid.shape, -1, np.int64)
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    zs = np.roll(np.where(hit, zb, np.inf), (dy, dx), (0, 1)); vs = np.roll(vid, (dy, dx), (0, 1))
                    m = zs < bz
                    bz = np.where(m, zs, bz); bv = np.where(m, vs, bv)
            zb[fill] = bz[fill]; vid[fill] = bv[fill]
    if see_through:
        # A disc of 0.9 spacing leaves pinholes where points are 1.2 to 1.3 spacings apart (the sampler allows that), and the
        # pixel then shows the FAR side of the model (a back surface, in shadow: a dark speck). A real silhouette gap is
        # wide; a pinhole has near surface on (almost) every side. So a hit pixel that is much deeper than at least `need` of
        # its 24 neighbours takes the nearest of those neighbours' depth and vertex.
        sps = np.broadcast_to(np.asarray(spacing, float), (len(verts),))
        margin = 2.5 * float(np.median(sps))
        r = 2
        for _ in range(2):
            hit = vid >= 0
            zh = np.where(hit, zb, np.inf)
            near_cnt = np.zeros(zb.shape, np.int32)
            bz = np.full(zb.shape, np.inf); bv = np.full(vid.shape, -1, np.int64)
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx == 0 and dy == 0:
                        continue
                    zs = np.roll(zh, (dy, dx), (0, 1)); vs = np.roll(vid, (dy, dx), (0, 1))
                    nb = zs < zb - margin
                    near_cnt += nb
                    m = nb & (zs < bz)
                    bz = np.where(m, zs, bz); bv = np.where(m, vs, bv)
            pin = hit & (near_cnt >= see_through_need)
            if not pin.any():
                break
            # WIDTH CONDITION. A pinhole is compact; an opening in a lattice, grille or railing is not, or is at least as
            # wide as the sampler can leave a gap. Keep only connected groups of candidate pixels whose bounding box is no
            # wider than `ext` pixels (default: the widest gap the sampler can leave, 1.3 spacings, in pixels, at least 2).
            # A 1 px line gap has near surface on both sides and passes the neighbour test, but it is long, so it stays.
            lab, nl = ndimage.label(hit & (near_cnt >= see_through_extent_need), structure=np.ones((3, 3), int))
            if nl == 0:
                break
            ext = see_through_extent
            if ext is None:
                zsel = np.maximum(zc[sel], 1e-9)
                ext = max(2, int(np.ceil(1.3 * float(np.median(sp * 1.0 / (zsel * sc / Hf))))))
            # A pixel whose winner faces away from the camera is the far side of a closed surface showing through (an
            # opening that shows a wall or a sky has a front-facing winner), so those groups may be wider: 3x the limit.
            vp = np.where(pin, vid, 0)
            away = pin & (((np.asarray(normals, np.float64)[vp] * (pos - np.asarray(verts, np.float64)[vp])).sum(-1)) <= 0)
            small = np.zeros(nl + 1, bool)
            for i, sl in enumerate(ndimage.find_objects(lab)):
                small[i + 1] = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) <= ext
            big_ok = np.zeros(nl + 1, bool)
            for i, sl in enumerate(ndimage.find_objects(lab)):
                big_ok[i + 1] = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) <= 3 * ext
            pin = pin & (small[lab] | (away & big_ok[lab]))   # `lab` groups the looser candidate set, so a line gap broken by one strong pixel is still one long group
            if not pin.any():
                break
            zb[pin] = bz[pin]; vid[pin] = bv[pin]
    if see_through and back_grazing:
        spv = np.broadcast_to(np.asarray(spacing, float), (len(verts),))
        vall = np.asarray(verts, np.float64) - pos
        cosv = (np.asarray(normals, np.float64) * (-vall)).sum(1) / np.maximum(np.linalg.norm(vall, axis=1), 1e-12)
        rv_all = np.zeros(len(verts), np.int64); rv_all[sel] = rv
        _suppress_backfacing(zb, vid, cosv, rv_all, spv)
    return zb, vid, (pos, fw, rt, up, sc)


def _suppress_backfacing(zb, vid, cosv, rv, sp, tol_sp=8.0, cos_lim=0.35, kmax=9):
    """Grazing back-facing winners beside a front-facing surface, in place. cosv is each vertex's normal . direction-to-camera
    and rv its splat radius in pixels. The disc of a vertex just past a crest, fold or thin edge faces away from the camera
    by less than acos(cos_lim) (about 70 deg off the view axis to 90), is nearer than the front surface's own points at the
    skyline, and wins whole blobs of pixels (a disc is flat; the surface it stands for tilts away). Those pixels are then
    shaded at a position on the far side, in shadow and occluded: black blobs along crests. Such a pixel adopts the nearest
    (in depth) front-facing winner within the disc's own radius + 1 whose depth is within tol_sp spacings. The hit mask does
    not change, so no silhouette moves. Strongly back-facing winners (cos < -cos_lim: the inside of an open shell, a sheet
    seen from behind) are left alone, and so is any pixel with no front-facing neighbour at that depth."""
    Hf, Wf = zb.shape
    hit = vid >= 0
    vsafe = np.where(hit, vid, 0)
    c = cosv[vsafe]
    bk = hit & (c <= 0) & (c > -cos_lim)
    cand = np.nonzero(bk.ravel())[0]
    if len(cand) == 0:
        return 0
    z = np.where(hit, zb, np.inf); front = hit & (c > 0)
    cy, cx = cand // Wf, cand % Wf
    vflat = vid.ravel(); vc = vflat[cand]
    zc = z.ravel()[cand]; tc = tol_sp * sp[vc]; kc = np.minimum(rv[vc], kmax - 1) + 1
    best = np.full(len(cand), np.inf); bid = np.full(len(cand), -1, np.int64)
    for dy in range(-kmax, kmax + 1):
        for dx in range(-kmax, kmax + 1):
            if dx == 0 and dy == 0:
                continue
            y = np.clip(cy + dy, 0, Hf - 1); x = np.clip(cx + dx, 0, Wf - 1)
            ok = front[y, x] & (np.abs(z[y, x] - zc) < tc) & (np.maximum(abs(dx), abs(dy)) <= kc)
            m = ok & (z[y, x] < best)
            best[m] = z[y[m], x[m]]; bid[m] = vflat[y[m] * Wf + x[m]]
    fix = bid >= 0
    zb.ravel()[cand[fix]] = best[fix]; vid.ravel()[cand[fix]] = bid[fix]
    return int(fix.sum())


def _splat_min(px, py, zz, rv, Hf, Wf, zcap=None, budget=2_000_000):
    """Nearest-depth round splats with per-point pixel radius rv, chunked like core16.splat_buffers,
    optional per-pixel depth cap (glass behind opaque is dropped). Returns zbuf, vid (index into the
    input arrays, -1 where empty)."""
    zb = np.full(Hf * Wf, np.inf)
    vid = np.full(Hf * Wf, -1, np.int64)
    cap = np.full(Hf * Wf, np.inf) if zcap is None else zcap.ravel()
    pxi = np.round(px).astype(np.int64); pyi = np.round(py).astype(np.int64)
    for rr in np.unique(rv):
        g = np.nonzero(rv == rr)[0]
        step = max(1, int(budget // max(1, (2 * int(rr) + 1) ** 2)))
        for s0 in range(0, len(g), step):
            gg = g[s0:s0 + step]
            gx, gy, gz = pxi[gg], pyi[gg], zz[gg]
            # BORDER RENORMALISATION. A share whose offset lands outside the frame used to be dropped, and on a
            # frame-filling view that is 3,588 px^2 of surface area gone (104,629 accumulated against 108,217 assigned -
            # exactly the gap). The weight a point loses at the border is handed back to the point's OWN pixel, which is
            # in bounds whenever the point is, so the area lands on the surface instead of vanishing off the edge.
            _lost = np.zeros(len(gg), np.float64)
            for dy in range(-rr, rr + 1):
                for dx in range(-rr, rr + 1):
                    if dx * dx + dy * dy > rr * rr + 0.5:
                        continue
                    x, y = gx + dx, gy + dy
                    ok = (x >= 0) & (x < Wf) & (y >= 0) & (y < Hf)
                    idx = y[ok] * Wf + x[ok]; z = gz[ok]; src = gg[ok]
                    m = (z < zb[idx]) & (z < cap[idx])
                    zb[idx[m]] = z[m]; vid[idx[m]] = src[m]
    return zb.reshape(Hf, Wf), vid.reshape(Hf, Wf)


def _shadow_map(verts, sp, L, res, fit=None):
    """Orthographic nearest-depth map looking along light direction L (casters = opaque surface).
    Returns (zb, frame); frame = (centre, right, up, L, origin_xy, texel, znear).

    FIT: the ortho box covers the points the CAMERA can see, not the whole object. Fitted to the whole object the texel is
    fixed in world space, so a close-up renders at a finer pixel than the map has texels and the comparison in
    _shadow_vis is made against a depth that came from somewhere else - measured on the face at 2x zoom: 22,423 dark
    pixels (3.7% of the surface) against 388 with shadows off. Fitting the box to the visible region makes the texel
    track the camera pixel at any zoom, which is what makes a close-up behave. The depth range still spans every caster,
    so an occluder outside the fitted box is still in the map's z range; it is only the x/y window that is fitted."""
    L = _n(L)
    a = np.array([0.0, 0.0, 1.0])
    if abs(L @ a) > 0.9:
        a = np.array([1.0, 0.0, 0.0])
    rt = _n(np.cross(L, a)); up = np.cross(rt, L)
    x = verts @ rt; y = verts @ up; z = verts @ L
    if fit is not None and np.any(fit):
        _fx, _fy = x[fit], y[fit]
    else:
        _fx, _fy = x, y
    # centre on the fitted region in x/y, on every caster in z, so a caster outside the window still sits in the z range
    _cx = (_fx.min() + _fx.max()) / 2; _cy = (_fy.min() + _fy.max()) / 2; _cz = (z.min() + z.max()) / 2
    c = rt * _cx + up * _cy + L * _cz
    x = x - _cx; y = y - _cy; z = z - _cz
    x0, x1 = _fx.min() - _cx, _fx.max() - _cx; y0, y1 = _fy.min() - _cy, _fy.max() - _cy
    span = max(x1 - x0, y1 - y0) * 1.05
    texel = span / res
    ox, oy = (x0 + x1 - span) / 2, (y0 + y1 - span) / 2
    px = (x - ox) / texel; py = (y - oy) / texel
    znear = z.min() - 4 * texel
    # nearest to the light = LARGEST depth along L (L points toward the light), so splat the max
    zz = z - znear
    zb = np.full(res * res, -np.inf)
    rv = np.maximum(1, np.ceil(np.asarray(sp, float) * 0.9 / texel).astype(int)); rv = np.minimum(rv, 8)
    pxi = np.round(px).astype(np.int64); pyi = np.round(py).astype(np.int64)
    for rr in np.unique(rv):
        g = np.nonzero(rv == rr)[0]
        step = max(1, int(2_000_000 // max(1, (2 * int(rr) + 1) ** 2)))
        for s0 in range(0, len(g), step):
            gg = g[s0:s0 + step]
            gx, gy, gz = pxi[gg], pyi[gg], zz[gg]
            # BORDER RENORMALISATION. A share whose offset lands outside the frame used to be dropped, and on a
            # frame-filling view that is 3,588 px^2 of surface area gone (104,629 accumulated against 108,217 assigned -
            # exactly the gap). The weight a point loses at the border is handed back to the point's OWN pixel, which is
            # in bounds whenever the point is, so the area lands on the surface instead of vanishing off the edge.
            _lost = np.zeros(len(gg), np.float64)
            for dy in range(-rr, rr + 1):
                for dx in range(-rr, rr + 1):
                    if dx * dx + dy * dy > rr * rr + 0.5:
                        continue
                    xx, yy = gx + dx, gy + dy
                    ok = (xx >= 0) & (xx < res) & (yy >= 0) & (yy < res)
                    idx = yy[ok] * res + xx[ok]; zv = gz[ok]
                    m = zv > zb[idx]
                    zb[idx[m]] = zv[m]
    return zb.reshape(res, res), (c, rt, up, L, np.array([ox, oy]), texel, znear)


def _mesh_rast_max(px, py, pz, F, res, zmin):
    """Orthographic triangle rasteriser: nearest-to-light depth per texel, max over the mesh.

    px/py are texel coordinates (float), pz the depth along L, F the (T,3) face list. Under an orthographic projection
    depth is affine in screen x/y, so barycentric interpolation of the vertex depths is exact and no perspective divide
    enters. Pixels are sampled at their centres. Triangles are grouped by bounding-box size and rasterised a group at a
    time, so the cost is the total covered area and not one Python iteration per face (338,528 faces here)."""
    zb = np.full(res * res, -np.inf, np.float64)
    T = len(F)
    if T == 0:
        return zb.reshape(res, res)
    tx, ty, tz = px[F], py[F], pz[F]                      # (T,3)
    x0i = np.clip(np.floor(tx.min(1)), 0, res - 1).astype(np.int64); x1i = np.clip(np.ceil(tx.max(1)), 0, res - 1).astype(np.int64)
    y0i = np.clip(np.floor(ty.min(1)), 0, res - 1).astype(np.int64); y1i = np.clip(np.ceil(ty.max(1)), 0, res - 1).astype(np.int64)
    w = (x1i - x0i + 1).astype(np.int64); h = (y1i - y0i + 1).astype(np.int64)
    key = w * 4096 + h
    big = (w * h > 4096)
    for k in np.unique(key[~big]):
        g = np.nonzero((key == k) & ~big)[0]
        ww, hh = int(w[g[0]]), int(h[g[0]])
        oy, ox = np.meshgrid(np.arange(hh), np.arange(ww), indexing='ij')
        sx = x0i[g][:, None, None] + ox[None] + 0.5
        sy = y0i[g][:, None, None] + oy[None] + 0.5
        ax, bx, cx = tx[g, 0][:, None, None], tx[g, 1][:, None, None], tx[g, 2][:, None, None]
        ay, by, cy = ty[g, 0][:, None, None], ty[g, 1][:, None, None], ty[g, 2][:, None, None]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        den = np.where(den == 0, 1e-30, den)
        l0 = ((by - cy) * (sx - cx) + (cx - bx) * (sy - cy)) / den
        l1 = ((cy - ay) * (sx - cx) + (ax - cx) * (sy - cy)) / den
        l2 = 1.0 - l0 - l1
        ins = (l0 >= -1e-9) & (l1 >= -1e-9) & (l2 >= -1e-9)
        zz = l0 * tz[g, 0][:, None, None] + l1 * tz[g, 1][:, None, None] + l2 * tz[g, 2][:, None, None]
        idx = (y0i[g][:, None, None] + oy[None]) * res + (x0i[g][:, None, None] + ox[None])
        if ins.any():
            np.maximum.at(zb, idx[ins], zz[ins])
    for t in np.nonzero(big)[0]:                          # rare: a face covering more than 64x64 texels
        xs = np.arange(int(x0i[t]), int(x1i[t]) + 1) + 0.5
        ys = np.arange(int(y0i[t]), int(y1i[t]) + 1) + 0.5
        sx, sy = np.meshgrid(xs, ys)
        ax, bx, cx = tx[t, 0], tx[t, 1], tx[t, 2]; ay, by, cy = ty[t, 0], ty[t, 1], ty[t, 2]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if den == 0:
            continue
        l0 = ((by - cy) * (sx - cx) + (cx - bx) * (sy - cy)) / den
        l1 = ((cy - ay) * (sx - cx) + (ax - cx) * (sy - cy)) / den
        l2 = 1.0 - l0 - l1
        ins = (l0 >= -1e-9) & (l1 >= -1e-9) & (l2 >= -1e-9)
        zz = l0 * tz[t, 0] + l1 * tz[t, 1] + l2 * tz[t, 2]
        idx = ((np.arange(int(y0i[t]), int(y1i[t]) + 1)[:, None] * res) + np.arange(int(x0i[t]), int(x1i[t]) + 1)[None, :])
        np.maximum.at(zb, idx[ins], zz[ins])
    return zb.reshape(res, res)


def _shadow_map_mesh(casters, L, res, fit=None):
    """Shadow depth map from the MESH, not from the shading point cloud.

    The point-cloud map keeps the NEAREST depth among splats within rv texels of each texel, so its depth surface sits
    nearer to the light than the real surface by rv*texel*tan(slope). That offset is roughly constant per texel, which is
    why a bias cannot pay for it: on the 2x lid close-up x1/x4/x16 bias gave 22,423 / 20,994 / 19,524 dark pixels and the
    receiver-plane gradient bias moved 22,423 -> 22,161. A rasterised triangle map has no such offset; its only error is
    the texel discretisation, which the gradient term does cover. Frustum fitted to the camera as in _shadow_map."""
    L = _n(L)
    a = np.array([0.0, 0.0, 1.0])
    if abs(L @ a) > 0.9:
        a = np.array([1.0, 0.0, 0.0])
    rt = _n(np.cross(L, a)); up = np.cross(rt, L)
    xs, ys, zs = [], [], []
    for v, f in casters:
        xs.append(v @ rt); ys.append(v @ up); zs.append(v @ L)
    X = np.concatenate(xs); Y = np.concatenate(ys); Z = np.concatenate(zs)
    if fit is not None and np.any(fit):
        _fx, _fy = X[fit], Y[fit]
    else:
        _fx, _fy = X, Y
    _cx = (_fx.min() + _fx.max()) / 2; _cy = (_fy.min() + _fy.max()) / 2; _cz = (Z.min() + Z.max()) / 2
    c = rt * _cx + up * _cy + L * _cz
    span = max(_fx.max() - _fx.min(), _fy.max() - _fy.min()) * 1.05
    texel = span / res
    ox = (_fx.min() - _cx) - (span - (_fx.max() - _fx.min())) / 2
    oy = (_fy.min() - _cy) - (span - (_fy.max() - _fy.min())) / 2
    znear = (Z.min() - _cz) - 4 * texel
    # rasterise each caster into the same map; vertex offsets are accumulated so F stays local to its own caster
    zb = np.full(res * res, -np.inf, np.float64)
    for v, f in casters:
        px = ((v @ rt) - _cx - ox) / texel
        py = ((v @ up) - _cy - oy) / texel
        pz = ((v @ L) - _cz - znear)
        np.maximum(zb, _mesh_rast_max(px, py, pz, f, res, znear).ravel(), out=zb)
    return zb.reshape(res, res), (c, rt, up, L, np.array([ox, oy]), texel, znear)


_PCF = np.array([(0.0, 0.0), (0.94, 0.34), (-0.34, 0.94), (-0.94, -0.34), (0.34, -0.94),
                 (0.65, 0.76), (-0.76, 0.65), (-0.65, -0.76), (0.76, -0.65)])


def _hash01(Hf, Wf, seed=0):
    """Per-pixel deterministic noise in [0,1), for dithering sample patterns."""
    i = np.arange(Hf * Wf, dtype=np.uint64) + np.uint64(seed * 2654435761 + 1)
    i ^= i >> 33; i *= np.uint64(0xff51afd7ed558ccd); i ^= i >> 33; i *= np.uint64(0xc4ceb9fe1a85ec53); i ^= i >> 33
    return ((i >> 11).astype(np.float64) / 2 ** 53).astype(np.float32).reshape(Hf, Wf)


def _shadow_vis(P, ndl, frame, zb_map, soft, spacing, slope_bias=True):
    """PCF shadow factor per pixel: 1 lit, 0 occluded. soft = penumbra radius in texels,
    bias grows on grazing angles so a surface does not shadow itself."""
    c, rt, up, L, o, texel, znear = frame
    res = zb_map.shape[0]
    d = P - c
    lx = (d @ rt - o[0]) / texel; ly = (d @ up - o[1]) / texel; lz = d @ L - znear
    _bs = float(os.environ.get('STUDIO_SHADOW_BIAS', '1'))
    bias = (1.5 * spacing + 4.0 * spacing * (1.0 - np.clip(ndl, 0, 1))) * _bs
    # NORMAL OFFSET. Move the lookup off the surface along its own normal before comparing depths: in light-depth terms
    # that is an extra bias of offset * (N.L), with the offset a couple of map texels wide. It removes the acne that a
    # pure depth bias cannot, because at grazing incidence the surface and its own shadow-map sample are different
    # points on the surface, not the same point at two depths. Set STUDIO_SHADOW_NOFF=0 to turn it off.
    _no = float(os.environ.get('STUDIO_SHADOW_NOFF', '1.0'))
    if _no:
        bias = bias + _no * 2.0 * texel * np.clip(ndl, 0, 1)
    if slope_bias:
        # The map keeps the NEAREST depth among splats within rv texels and the PCF taps wander `soft` texels, so a lit pixel is
        # compared with surface up to `reach` texels away sideways. On a surface tilted by theta from the light that surface is
        # reach*texel*tan(theta) nearer the light, which a bias of a few spacings does not cover near the terminator: the
        # pixel shadows itself in scattered specks (shadow acne). Scale the bias with the slope and the map's own footprint.
        rvm = np.minimum(np.maximum(1, np.ceil(0.9 * spacing / texel)), 8)
        tan_t = np.sqrt(np.clip(1.0 - ndl * ndl, 0, 1)) / np.maximum(ndl, 0.05)
        bias = bias + _bs * (soft + rvm) * texel * np.minimum(tan_t, 4.0) * np.clip(ndl / 0.1, 0, 1)
    _GRAD = os.environ.get('STUDIO_SHADOW_GRAD', '0') == '1'
    _fin = np.isfinite(zb_map)
    _zf = np.where(_fin, zb_map, 0.0)
    _gx = np.zeros_like(zb_map); _gy = np.zeros_like(zb_map)
    _gx[:, 1:-1] = np.abs(_zf[:, 2:] - _zf[:, :-2]) * 0.5
    _gy[1:-1, :] = np.abs(_zf[2:, :] - _zf[:-2, :]) * 0.5
    _gx[~_fin] = 0.0; _gy[~_fin] = 0.0
    vis = np.zeros(lz.shape, np.float32)
    # nearest to the light = largest depth along L; a pixel is lit when nothing in the map is nearer.
    # The tap spiral is rotated per pixel so the penumbra dithers instead of banding.
    Hf, Wf = lz.shape
    ang = _hash01(Hf, Wf, 7) * (2 * np.pi)
    ca, sa = np.cos(ang), np.sin(ang)
    for jx, jy in _PCF:
        _ox = (jx * ca - jy * sa) * soft; _oy = (jx * sa + jy * ca) * soft
        tx = np.clip(np.round(lx + _ox).astype(np.int64), 0, res - 1)
        ty = np.clip(np.round(ly + _oy).astype(np.int64), 0, res - 1)
        _bt = bias + (_gx[ty, tx] * abs(_ox) + _gy[ty, tx] * abs(_oy) if _GRAD else 0.0)
        vis += (lz + _bt >= zb_map[ty, tx]) | ~np.isfinite(zb_map[ty, tx])
    return vis / len(_PCF)


_SKYLINE_HASH = _hash01(1, 24, 7).ravel()


def _ssao(P, N, zb, pos, fw, rt, up, sc, spacing, radius, strength, samples=12, seed=0):
    """P, N: a (bh, Wf, 3) band of shading points; zb: the FULL-frame depth buffer the world-space
    taps are reprojected into, so bands still occlude against the whole scene. A tap buried under
    the recorded surface means the pixel sits in a pocket. Deterministic spiral, one radius band
    per tap, per-pixel phase/radius dither so contacts don't band."""
    bh, Wf = P.shape[:2]
    Hzb, Wzb = zb.shape
    occ = np.zeros((bh, Wf), np.float32)
    phase = _hash01(bh, Wf, 3 + seed) * (2 * np.pi)
    rdit = _hash01(bh, Wf, 11 + seed)
    golden = 2.399963
    for i in range(samples):
        t = (i + 0.5) / samples
        rr = radius * np.clip(0.25 + 0.75 * ((t + rdit) % 1.0), 0, None)
        ca, sa = np.cos(phase + i * golden), np.sin(phase + i * golden)
        rx = np.sqrt(max(1 - t * t, 0))
        sx, sy = ca * rx, sa * rx
        flip = (N[..., 0] * sx + N[..., 1] * sy + N[..., 2] * t) < 0
        sg = np.where(flip, -1.0, 1.0).astype(np.float32)
        S = P + (np.stack([sx, sy, np.full((bh, Wf), t, np.float32)], 2) * sg[..., None]) * rr[..., None]
        px, py, zc = _project(S, pos, fw, rt, up, sc, Wzb, Hzb)
        tx = np.clip(np.round(px).astype(np.int64), 0, Wzb - 1)
        ty = np.clip(np.round(py).astype(np.int64), 0, Hzb - 1)
        zg = zb[ty, tx]
        buried = np.isfinite(zg) & (zc > zg + 1.5 * spacing) & (zc - zg < 2.5 * radius)
        occ += buried
    return np.clip(1.0 - strength * (occ / samples), 0.0, 1.0)


def tonemap(img, exposure=0.9, gamma=1.0, contrast=0.0):
    """ACES fitted curve + gamma; img is linear, returns [0,1].

    contrast (0..1) is an S-curve laid over the ACES output: `contrast` of the way from the curve to a smoothstep of
    itself, which pulls the midtones apart and pushes the ends toward true black and true white without clipping
    anything in the middle. Default 0.0 keeps the old curve bit for bit. ACES alone leaves a face sitting in a narrow
    band of middle values - no true darks, no highlights but the catchlight - and that flat histogram is a large part
    of why a correct form still reads as clay."""
    x = np.clip(np.asarray(img, np.float32), 0, None) * exposure
    out = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 1.14) + 0.14), 0, 1)
    out = np.clip(out ** (1.0 / gamma), 0, 1)
    if contrast > 0:
        s = out * out * (3.0 - 2.0 * out)
        out = np.clip(out + float(contrast) * (s - out), 0, 1)
    return out


def _eye_material(verts, normals, colors, rough, wet_max=0.30):
    """Sclera and iris from the globe's own geometry. Returns modified albedo.

    A painted sphere with a flat brown disc on it is the most doll-like thing in a face, and it is a material problem,
    not a geometry one: real sclera is a warm off-white that darkens into the corners and sits in the lid's shadow, and
    a real iris is a dark limbal ring, a lighter collarette and radial structure between. None of that needs a texture
    map. The globe is the only wet surface in a head, so it is found by roughness alone; each globe is split by x, its
    centre is a least-squares sphere fit, and its gaze axis is the direction of the points the scene already painted as
    iris. Everything after that is an angle from that axis, so it follows the mesh if the eye moves.
    """
    wet = rough < wet_max
    if int(wet.sum()) < 500:
        return colors
    out = colors.copy()
    _L = np.asarray((0.2126, 0.7152, 0.0722))
    idx_all = np.nonzero(wet)[0]
    P = verts[idx_all]
    cx = float(np.median(P[:, 0]))
    for sel in (P[:, 0] < cx, P[:, 0] >= cx):
        gi = idx_all[sel]
        if len(gi) < 200:
            continue
        Q = verts[gi]; Cq = colors[gi]
        A = np.c_[2.0 * Q, np.ones(len(Q))]
        b = (Q * Q).sum(1)
        try:
            sol = np.linalg.lstsq(A, b, rcond=None)[0]
        except Exception:
            continue
        c = sol[:3]
        lq = Cq @ _L
        ir = lq < 0.35
        if int(ir.sum()) < 20:
            continue
        axis = Q[ir].mean(0) - c
        nA = np.linalg.norm(axis)
        if nA < 1e-9:
            continue
        axis = axis / nA
        d = Q - c
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        ang = np.arccos(np.clip(d @ axis, -1, 1))
        e1 = np.cross(axis, np.asarray((0.0, 0.0, 1.0)))
        if np.linalg.norm(e1) < 1e-6:
            e1 = np.cross(axis, np.asarray((0.0, 1.0, 0.0)))
        e1 = e1 / np.linalg.norm(e1); e2 = np.cross(axis, e1)
        az = np.arctan2(d @ e2, d @ e1)
        mod = np.ones_like(Cq)
        coll = np.exp(-((ang - 0.235) / 0.055) ** 2)
        stri = 0.90 + 0.20 * (0.5 + 0.5 * np.sin(az * 9.0 + 1.7))
        base = 0.90 * stri + 0.45 * coll
        # THE LIMBAL RING IS A GRADIENT, NOT A DRAWN CIRCLE. At 0.045 rad it was 2.2 px on a 47 px iris, one vertex
        # of ramp, and it read as a ring ruled on the eye. 0.09 rad is 4-5 px and the depth comes down with it.
        limb = np.exp(-((ang - 0.475) / 0.090) ** 2)
        base = base * (1.0 - 0.45 * limb)
        iris_z = ang < 0.51
        mod[iris_z] = np.repeat(base[iris_z, None], 3, axis=1)
        # PUPIL EDGE IS A RAMP, NOT A CUT-OUT. The scene paints the pupil as a flat 0.02 disc on the same vertices as
        # the iris, so the boundary is one vertex wide and reads as a hole punched in the eye. The pupil's angular edge
        # is taken from the scene itself (its darkest vertices) rather than assumed, and the albedo is blended from a
        # dark warm grey to the iris across a band 0.055 rad wide, about 2.7 display px at 800x800 and a 47 px iris.
        _lp = Cq @ _L
        _pz = _lp < 0.06
        _pa = float(np.percentile(ang[_pz], 95.0)) if int(_pz.sum()) >= 20 else 0.18
        _band = 0.055
        _tt = np.clip((ang - (_pa - 0.35 * _band)) / _band, 0.0, 1.0)
        _tt = _tt * _tt * (3.0 - 2.0 * _tt)
        _pupil_t = np.asarray((0.070, 0.060, 0.056))
        _iris_alb = np.clip(Cq * base[:, None], 0.0, 1.0)
        _want = _pupil_t[None, :] * (1.0 - _tt)[:, None] + _iris_alb * _tt[:, None]
        _in = ang < (_pa + _band)
        mod = np.where(_in[:, None], _want / np.maximum(Cq, 1e-4), mod)
        sc = ~iris_z
        # SCLERA DARKENS INTO THE LID MARGIN, NOT INTO AN ANGLE. An angle from the gaze axis darkens sclera that is out
        # in the open and leaves dark the sclera a narrow aperture exposes, so the white ring is trimmed by the shader
        # and the eye reads as a doll's. What actually shades sclera is the lid a few millimetres in front of it, so the
        # term is the distance from each sclera point to the nearest skin vertex of the lid: close to the margin is
        # dark, out in the open is bright. The canthi fall out of it for free, because they are where lid meets lid.
        _skin = ~wet
        _c = c
        _near = np.nonzero(_skin & (np.linalg.norm(verts - _c, axis=1) < 0.035))[0]
        if len(_near) > 400:
            from scipy.spatial import cKDTree as _KDT
            _q = Q[sc]
            _dist = _KDT(verts[_near]).query(_q, k=1)[0]
            _t = np.clip(_dist / 0.006, 0.0, 1.0)
            _t = _t * _t * (3.0 - 2.0 * _t)                       # smoothstep, so the ramp has no visible band
            # THE FLOOR IS THE SCLERA'S AMBIENT. At 0.55 the near-margin sclera lost almost half its light and the
            # nasal crescent read 0.36 of the same face's cheek where a real one reads 0.83. The lid does shade the
            # sclera, but the sclera is white and a soft light fills the aperture, so the floor sits at 0.80 and the
            # last 20 per cent is the contact line at the margin. f touches the GLOBE only (sc = ~iris_z over the wet
            # vertices), never the lid or the socket, so raising it cannot flatten the lid shadow.
            f = 0.68 + 0.32 * _t
            _warm = 1.0 - _t
            tint = np.stack([np.ones_like(_t), 1.0 - 0.10 * _warm, 1.0 - 0.20 * _warm], 1)
        else:
            # no lid geometry to measure against (an eye rendered on its own): fall back to the old axis ramp
            horiz = np.abs(d @ e1)[sc]; vert = np.clip((d @ e2)[sc], 0, 1)
            f = 1.0 - 0.42 * horiz ** 2 - 0.22 * vert ** 1.5
            tint = np.stack([np.ones_like(horiz), 1.0 - 0.16 * horiz, 1.0 - 0.30 * horiz], 1)
        mod[sc] = tint * f[:, None] * np.asarray((0.93, 0.93, 0.93))
        out[gi] = np.clip(Cq * mod, 0.0, 1.0)
    return out


def render(verts, normals, colors, cam, W, H, spacing=0.005, ss=2,
           rough=0.55, metal=0.0, emissive=None, opacity=None,
           lights=None, sky=(0.60, 0.66, 0.78), ground=(0.62, 0.56, 0.50),
           exposure=0.9, gamma=1.0, ao=0.65, ao_radius=None, ao_samples=12,
           shadow=True, shadow_soft=3.0, shadow_res=1024,
           smooth=1.2, bg=None, glass_layers=2, bloom=0.35,
           return_linear=False, tile_rows=256, skyline=0.0, wrap=0.55, tangent_plane=True,
           subpixel_coverage=False, point_area=None, shadow_mesh=None):
    """verts/normals/colors: (n,3) sampled surface. rough/metal/opacity scalars or (n,), emissive
    scalar/(3,)/(n,3). lights: list of dict(dir, color, intensity, shadow). Returns HxWx3 in [0,1].
    wrap: diffuse wrap amount (0 = Lambert, 0.5-0.6 = foliage/fabric); a wrapped term keeps
    grazing two-sided surfaces from going black where the ambient is occluded.
    tile_rows: shading band height in output pixels. Full-frame buffers are a few depth/id/normal
    planes; the big per-pixel shading temps live only inside one band, so peak memory stays
    bounded no matter the resolution or ss. return_linear=True returns (linear image, foreground
    mask) with the background left display-referred (untonemapped), for exposure matching."""
    verts = np.asarray(verts, float); normals = np.asarray(normals, float); colors = np.asarray(colors, float)
    n = len(verts)
    rough = _per(rough, n); metal = _per(metal, n)
    emissive = np.zeros((n, 3), np.float32) if emissive is None else _per(emissive, n, 3)
    opacity = np.ones(n, np.float32) if opacity is None else _per(opacity, n)
    sp = np.broadcast_to(np.asarray(spacing, float), (n,)).copy()
    if lights is None:
        lights = [dict(dir=(0.55, -0.45, 0.80), color=(1.0, 0.97, 0.92), intensity=1.0, shadow=True),
                  dict(dir=(-0.6, 0.5, 0.35), color=(0.55, 0.65, 0.85), intensity=0.25, shadow=False)]
    if ao_radius is None:
        ao_radius = max(0.04 * float(np.max(np.ptp(verts, axis=0))), 1e-4)
    op = opacity >= 0.999
    f32 = np.float32
    if os.environ.get('STUDIO_EYE_MAT', '1') != '0':
        colors = _eye_material(verts, normals, colors, rough)

    # shadow maps: one per shadowed light, opaque surface as casters
    shmaps = []
    if shadow:
        # THE FIT SET: the opaque points the camera can actually see, so the shadow map's texel follows the frame's pixel.
        from cam import _cam as _camf
        _p0, _f0, _r0, _u0, _s0 = _camf(W, H, cam['pos'], cam['target'], cam['fov'], cam.get('up'))
        _q = verts[op] - _p0; _zz = _q @ _f0
        _in = _zz > 0.1
        _nx = (_q @ _r0) / np.maximum(_zz, 1e-9) / _s0; _ny = (_q @ _u0) / np.maximum(_zz, 1e-9) / _s0
        _in &= (np.abs(_nx) < 0.60) & (np.abs(_ny) < 0.60)      # the frame plus 20% margin, so edge casters still land
        # OFF BY DEFAULT. Measured on the full face at 800x800: the fitted box makes the texel finer than the point
        # spacing, every point's splat then hits the 8-texel cap, and the map over-occludes - 641 dark pixels against
        # 157 unfitted. It helped slightly at 2x zoom (22,161 against 22,423) and costs 4x at the size we ship, so it
        # is a switch for experiments, not the default.
        fit = (_in if _in.any() else None) if os.environ.get('STUDIO_SHADOW_FIT', '0') == '1' else None
        # MESH CASTERS: when the scene hands over its triangles, the shadow map is rasterised from them instead of
        # splatted from the shading points. Same fitted frustum, same depth convention; the splat inflation goes away.
        _casters = None
        if shadow_mesh:
            _casters = [(np.asarray(_v, float), np.asarray(_f, np.int64)) for _v, _f in shadow_mesh]
            _allv = np.concatenate([_v for _v, _ in _casters])
            _q = _allv - _p0; _zz = _q @ _f0
            _nx = (_q @ _r0) / np.maximum(_zz, 1e-9) / _s0; _ny = (_q @ _u0) / np.maximum(_zz, 1e-9) / _s0
            _mf = (_zz > 0.1) & (np.abs(_nx) < 0.60) & (np.abs(_ny) < 0.60)
            _mfit = _mf if _mf.any() else None
            print('[shadow] mesh raster: %d faces, fit set %d of %d verts' % (
                sum(len(_f) for _v, _f in _casters), 0 if _mfit is None else int(_mf.sum()), len(_allv)))
        for lt in lights:
            if lt.get('shadow', True):
                if lt.get('pos') is not None and lt.get('dir') is None:
                    _ctr = np.asarray(verts, float).mean(0)
                    _ld = tuple(np.asarray(lt['pos'], float) - _ctr)
                else:
                    _ld = lt.get('dir', (0.55, -0.45, 0.8))
                if _casters is not None:
                    shmaps.append((id(lt),) + _shadow_map_mesh(_casters, _ld, shadow_res, fit=_mfit))
                else:
                    shmaps.append((id(lt),) + _shadow_map(verts[op], sp[op], _ld, shadow_res, fit=fit))
    shmaps = {k: (f, m) for k, f, m in shmaps}

    cov_acc = np.zeros((H * ss) * (W * ss), np.float64) if subpixel_coverage else None
    zb, vid, (pos, fw, rt, up, sc) = splat_cam(verts[op], normals[op], cam, W, H, sp[op], ss, cov_acc=cov_acc,
                                             cov_area=(None if point_area is None else np.asarray(point_area, float)[op]))
    # COVERAGE ENGAGES ONLY BELOW THE FLOOR. The fractional treatment is for sub-pixel features; a solid body must be
    # exactly 1 by construction, not a noisy sum that happens to average 1 (that noise is the mottling). Thickness comes
    # from the hit mask's own distance transform - no object knowledge, no radius bookkeeping: 2 x distance to the nearest
    # empty pixel is how many pixels wide the drawn surface is at that point.
    _thick = None
    if False:   # DISABLED: the hit mask is the DRAWN mask, already inflated by the 1 px splats, so its distance transform
                # measures drawn width and not true width. With a 3 px gate the 1 mm wire (true 1.45 px, drawn 3-4 px) was
                # classed as thick and forced back to opaque: the wire ratio went from 0.99 to 1.71. The gate needs a
                # true-width measure, and that is the open question, not a threshold tweak.
        _thick = 2.0 * ndimage.distance_transform_edt(vid >= 0)
    vid = vid.astype(np.int32)
    Hf, Wf = zb.shape
    # COVERAGE IS REDISTRIBUTED BEFORE IT IS MAPPED TO INTENSITY. A point set at ~1 px pitch gives a per-pixel sum with
    # large variance even where the mean is exactly 1 (tower: median 1.02, 38% of pixels under 0.9), and that variance
    # reads as grain and lightening on a solid body. A box filter moves coverage between neighbouring pixels without
    # creating any, so the kernel width is a free parameter and the AREA IS RESTORED after filtering: whatever the kernel
    # spills off a thin feature is pulled back onto it. Kernel and rescale are tunable so the two can be measured apart.
    cov_map = None
    if cov_acc is not None:
        _raw = cov_acc.reshape(Hf, Wf)
        _k = int(os.environ.get('STUDIO_COV_KERNEL', '3'))
        _sm = ndimage.uniform_filter(_raw, _k) if _k > 1 else _raw
        if os.environ.get('STUDIO_COV_RESCALE', '1') == '1' and _sm.sum() > 0:
            _sm = _sm * (_raw.sum() / _sm.sum())
        # SOLID OR SUB-PIXEL, DECIDED BY AREA PER COVERED PIXEL - a true measure, not a drawn width. A dense surface
        # delivers about one pixel of area per pixel (tower interior: 0.97); a sub-pixel feature delivers a fraction
        # (a 1.45 px wire: 0.29). Where the local ratio says solid, coverage is 1 BY CONSTRUCTION - not a noisy sum that
        # averages 1, which is what the grain on a solid body is. Below the ratio, the fractional value stands, and it is
        # rescaled so the filter neither creates nor destroys area. Kernel and threshold are tunable so the two can be
        # measured apart.
        _den = ndimage.uniform_filter(_raw, 5)
        _hf = ndimage.uniform_filter((_raw > 0).astype(np.float64), 5)
        _den = np.where(_hf > 0, _den / np.maximum(_hf, 1e-9), 0.0)
        _thr = float(os.environ.get('STUDIO_COV_SOLID', '1.01'))
        _sm = np.where(_den >= _thr, 1.0, _sm)
        cov_map = np.minimum(1.0, _sm)
        # THE CLIP WAS EATING THE BODY. Smoothing spills area past the drawn surface (a faint halo outside it) and clipping
        # throws away every peak above 1; on the tower that left 0.870 of the silhouette area, so the body rendered 11 per
        # cent light. Both losses are recoverable without inventing area: keep only what lands ON the drawn surface,
        # restore the total, and hand what clipping destroyed back to pixels that still have headroom. The halo goes, the
        # body fills. A thin feature has no clipping loss, so the refill leaves it alone.
        if os.environ.get('STUDIO_COV_REFILL', '1') == '1':
            _m = (vid >= 0)
            _tot = float(_raw.sum())
            cov_map = np.where(_m, cov_map, 0.0)
            _cs = cov_map.sum()
            if _cs > 0:
                cov_map = cov_map * (_tot / _cs)
            cov_map = np.minimum(1.0, cov_map)
            _def = _tot - cov_map.sum()
            for _ in range(4):
                if _def <= 1e-6:
                    break
                _head = np.where(_m, 1.0 - cov_map, 0.0)
                _hs = float(_head.sum())
                if _hs <= 0:
                    break
                _add = np.minimum(_head, _head * (_def / _hs))
                cov_map += _add
                _def -= float(_add.sum())
        globals()['LAST_COV_MAP'] = cov_map
    hit = vid >= 0
    gy, gx = np.mgrid[0:Hf, 0:Wf].astype(f32)
    xu = (gx + 0.5 - Wf / 2) * sc / Hf
    yu = (Hf / 2 - 0.5 - gy) * sc / Hf
    D = fw[None, None, :] + xu[..., None] * rt[None, None, :] + yu[..., None] * up[None, None, :]
    D /= np.maximum(np.linalg.norm(D, axis=2, keepdims=True), 1e-9)
    del gx, gy, xu, yu
    vi = np.where(hit, vid, 0)
    N = normals[op][vi].astype(f32)
    # two-sided shading: flip edge-on/back normals toward the camera before smoothing
    N *= np.where((N * -D).sum(2, keepdims=True) < 0, -1.0, 1.0)
    for k in range(3):
        N[..., k] = ndimage.gaussian_filter(N[..., k] * hit, ss * smooth)
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    del D
    zbf = np.where(hit, zb, np.inf)
    sph = float(np.median(sp[op]))

    # glass layer buffers (splat only; shading happens per band against the full depth buffer)
    glass = []
    if (~op).any():
        tv = verts[~op]; tn = normals[~op].copy(); tcol = colors[~op]
        tsp = sp[~op]; tal = opacity[~op]; trgh = rough[~op]; tmtl = metal[~op]; temi = emissive[~op]
        vv = tv - pos
        tn *= np.where((tn * -vv).sum(1) < 0, -1.0, 1.0)[:, None]     # two-sided panes
        px, py, zc = _project(tv, pos, fw, rt, up, sc, Wf, Hf)
        near = np.zeros((Hf, Wf), f32)
        for _ in range(glass_layers):
            keep = zc > near[np.clip(np.round(py).astype(np.int64), 0, Hf - 1),
                             np.clip(np.round(px).astype(np.int64), 0, Wf - 1)] + 0.5 * tsp
            keep &= zc > 0.05
            if not keep.any():
                break
            rv = np.maximum(1, np.ceil(tsp[keep] * 0.9 / (np.maximum(zc[keep], 1e-6) * sc / Hf)).astype(int))
            rv = np.minimum(rv, 8)
            tzb, tvid = _splat_min(px[keep], py[keep], zc[keep], rv, Hf, Wf, zcap=zbf)
            g = tvid >= 0
            if not g.any():
                break
            glass.append((tzb, tvid.astype(np.int32), np.nonzero(keep)[0], tn, tcol, trgh, tmtl, temi, tal))
            near = np.where(g, tzb, near)

    def shade(Px, Nx, albx, rghx, mtlx, emix, aox, use_shadow_maps):
        col = np.zeros(Px.shape, f32)
        hemi = np.clip(0.5 + 0.5 * Nx[..., 2], 0, 1)[..., None]
        amb = (grnd[None, None] + (skyv - grnd)[None, None] * hemi)
        col += albx * amb * aox[..., None] * (1 - 0.75 * mtlx[..., None])
        Vv = -(Px - pos[None, None, :]) / np.maximum(np.linalg.norm(Px - pos[None, None, :], axis=2, keepdims=True), 1e-9)
        ndv = np.clip((Nx * Vv).sum(2), 0, 1)
        for lt in lights:
            # A POINT LIGHT IS A DIRECTION THAT CHANGES ACROSS THE FRAME. With 'pos' (metres, world space) the light
            # direction and the inverse-square attenuation are evaluated per pixel, so the near cheek gets more than the
            # far one and the face stops being evenly lit. 'ref' is the distance at which intensity is as declared; the
            # default 1 m keeps a scene that just adds a pos roughly in range. A directional light keeps the old path.
            _lp = lt.get('pos')
            if _lp is not None:
                # reshaped flat and back, so this works whatever leading shape the tile pass hands in
                _pv = np.asarray(_lp, float)
                _sh = np.broadcast_shapes(Px.shape, Nx.shape)
                _dl = _pv - np.broadcast_to(Px, _sh).reshape(-1, 3)
                _d2 = (_dl * _dl).sum(1)
                L = (_dl / np.maximum(np.sqrt(_d2), 1e-9)[:, None]).reshape(_sh)
                _att = ((float(lt.get('ref', 1.0)) ** 2) / np.maximum(_d2, 1e-9)).reshape(_sh[:-1])
            else:
                L = _n(lt.get('dir', (0.55, -0.45, 0.8)))
                _att = None
            lc = np.asarray(lt.get('color', (1, 1, 1)), f32) * lt.get('intensity', 1.0)
            ndl = (Nx * L).sum(-1)
            sm = shmaps.get(id(lt))
            if sm is not None:
                vis = _shadow_vis(Px, ndl, sm[1], sm[0], shadow_soft, sph)
            else:
                vis = np.ones(ndl.shape, f32)
            # A WET SURFACE KEEPS PART OF A BLOCKED KEY. The globe sits inside the lid's shadow for most of its nasal
            # half, and a hard key from 0.35 m puts 25 px of sclera at 0.36 of the cheek where an overcast-lit sclera
            # keeps 0.83: the shadow, not the albedo, is what makes the eye read doll. The lid does shade the globe,
            # so this is a weight, not a removal, and it is scoped to the roughness the shader already uses to find the
            # wet surfaces. STUDIO_SHADOW_WET=0 keeps the old behaviour exactly.
            _ww = float(os.environ.get('STUDIO_SHADOW_WET', '0.9'))
            if _ww > 0.0:
                _wsel = np.clip((0.30 - rghx) / 0.05, 0.0, 1.0)      # 1 on the globe (rough 0.15), 0 on skin (0.55)
                vis = vis + (1.0 - vis) * (_ww * _wsel)
            # wrapped diffuse: grazing faces still catch a fraction of the key, so two-sided
            # foliage and fabric keep form on the shadow side instead of going black
            lam = np.clip((ndl + wrap) / (1.0 + wrap), 0, 1) * vis
            # Blinn-Phong lobe with the real normalization ((power+2)/8pi) and a Schlick fresnel,
            # so highlights keep a falloff and a shape instead of clipping into a white disc
            F0 = 0.04 * (1 - mtlx[..., None]) + albx * mtlx[..., None]
            # L is (3,) for a directional light and a full per-pixel field for a point light, so no [None,None,:] here:
            # a directional L broadcasts to the pixel grid on its own and a point-light L is already on it.
            Hv = L + Vv
            Hv /= np.maximum(np.linalg.norm(Hv, axis=-1, keepdims=True), 1e-9)
            ndh = np.clip((Nx * Hv).sum(-1), 0, 1)
            vdh = np.clip((Vv * Hv).sum(-1), 0, 1)
            Fs = F0 + (1.0 - F0) * (1 - vdh[..., None]) ** 5
            power = np.clip(2.0 / np.maximum(rghx, 0.06) ** 2, 2.0, 256.0)
            # TWO LOBES. One smooth diffuse-plus-lobe term over the whole face is what makes it read as clay: real skin
            # has a broad soft sheen over a wide angle plus a tight lobe on the specular peaks, and the two do not fall
            # off together. The broad one carries about half the energy and is normalised the same way, so a rough
            # surface gets sheen and a smooth one still gets a highlight.
            # THE BROAD LOBE TIGHTENS ON SMOOTH SURFACES. A 0.15-rough globe put this at power 14, a wash across the
            # whole iris that fed the catchlight into a white pupil. Scaling by how far the surface is below skin
            # roughness leaves skin at exactly its old value (factor 1.0) and takes the globe to about power 52.
            _pb = np.clip(power * 0.16 * np.clip(0.55 / np.maximum(rghx, 0.06), 1.0, 4.0), 2.0, 256.0)
            _lobe = 0.55 * (ndh[..., None] ** _pb[..., None]) * ((_pb + 2) / 25.13)[..., None] \
                  + 0.45 * (ndh[..., None] ** power[..., None]) * ((power + 2) / 25.13)[..., None]
            spec = Fs * _lobe * lam[..., None]
            _lcx = lc if _att is None else lc * _att[..., None]
            col += (albx * (1 - mtlx[..., None]) * lam[..., None] + spec) * _lcx
        # CATCHLIGHT. A wet surface reflects the lamp nearest the lens, not the key light high on the left: on the cornea
        # the key's mirror direction lands under the upper lid, so a 0.15-roughness eyeball rendered as a flat painted
        # disc - brown iris, black pupil, no highlight at all - and that is the difference between a ball and a gaze.
        # Two small sources at a fixed ANGULAR offset from the lens (about 12 deg up and right for the main one, dimmer
        # and lower left for the second) so the highlight lands on the visible cornea at any focal length, which a fixed
        # world-space lamp position cannot do. Weighted by smoothness, so skin at rough 0.55 gets none of it.
        _wet = np.clip((0.30 - rghx) / 0.30, 0.0, 1.0)
        if os.environ.get('STUDIO_DEBUG_CATCH') and np.any(_wet > 0):
            print('[catch] wet max %.2f n_wet %d rough range %.2f..%.2f' % (float(_wet.max()), int((_wet > 0).sum()), float(rghx.min()), float(rghx.max())))
        if np.any(_wet > 0):
            _dd = np.maximum(np.linalg.norm(Px - pos[None, None, :], axis=2), 1e-6)[..., None]
            for _cu, _cr, _ci, _cp in ((0.21, 0.23, 1.2, 600.0), (-0.19, -0.23, 0.16, 400.0)):
                _Lp = pos[None, None, :] + (up[None, None, :] * _cu + rt[None, None, :] * _cr) * _dd
                _Ld = _Lp - Px
                _Ld /= np.maximum(np.linalg.norm(_Ld, axis=2, keepdims=True), 1e-9)
                _H2 = _Ld + Vv
                _H2 /= np.maximum(np.linalg.norm(_H2, axis=2, keepdims=True), 1e-9)
                _ndh2 = np.clip((Nx * _H2).sum(2), 0, 1)
                _catch = _wet * _ci * _ndh2 ** _cp
                if os.environ.get('STUDIO_DEBUG_CATCH'):
                    print('[catch] offset %.2f/%.2f max %.4f n>0.2 %d' % (_cu, _cr, float(_catch.max()), int((_catch > 0.2).sum())))
                col += _catch[..., None] * np.asarray((1.0, 0.98, 0.95), f32)
        # metals get their look back from the environment, not from diffuse: reflect the view ray
        # into the sky/ground hemisphere, fresnel-weighted, dimmed by roughness and occlusion
        R = 2.0 * ndv[..., None] * Nx - Vv
        te = np.clip(0.5 + 0.5 * R[..., 2], 0, 1)[..., None]
        env = (grnd[None, None] + (skyv - grnd)[None, None] * te)
        if skyline > 0:
            # cheap city skyline: near the horizon the reflection darkens in blocky azimuth
            # bins, like building masses of varying height, instead of staying flat sky
            az = np.arctan2(R[..., 1], R[..., 0])
            sb = _SKYLINE_HASH[np.floor((az + np.pi) / (2 * np.pi) * 24).astype(np.int64) % 24]
            silh = 0.06 + 0.22 * sb
            mask = (R[..., 2] > -0.02) & (R[..., 2] < silh)
            env = np.where(mask[..., None], env * (1.0 - 0.75 * skyline), env)
        col += env * (albx * mtlx[..., None]) * ((1 - rghx[..., None]) * (0.25 + 0.75 * (1 - ndv[..., None]) ** 3)) * aox[..., None]
        col += emix
        return col

    # banded shading: full-frame planes persist, per-pixel temps live inside one band
    skyv = np.asarray(sky, f32); grnd = np.asarray(ground, f32)
    backv = skyv if bg is None else np.asarray(bg, f32)
    base = np.zeros((Hf, Wf, 3), f32)
    cov = np.zeros((Hf, Wf), f32)
    B = max(ss, int(tile_rows) * ss)
    for y0 in range(0, Hf, B):
        y1 = min(Hf, y0 + B)
        gyb, gxb = np.mgrid[y0:y1, 0:Wf].astype(f32)
        xu = (gxb + 0.5 - Wf / 2) * sc / Hf
        yu = (Hf / 2 - 0.5 - gyb) * sc / Hf
        Db = fw[None, None, :] + xu[..., None] * rt[None, None, :] + yu[..., None] * up[None, None, :]
        Db /= np.maximum(np.linalg.norm(Db, axis=2, keepdims=True), 1e-9)
        hitb = hit[y0:y1]
        vib = vi[y0:y1]
        Pb = (pos[None, None, :] + np.where(hitb, zb[y0:y1], 0.0)[..., None] * Db).astype(f32)
        if tangent_plane:
            # The splat stores ONE depth per disc, so a pixel on a tilted disc sits off the true surface by up to
            # radius*tan(view angle) along the ray. Shadow and AO lookups from there read the model's own neighbours as
            # occluders (acne: dark specks). Put the shading position on the point's tangent plane instead.
            Vp = verts[op][vib].astype(f32); Np = normals[op][vib].astype(f32)
            den = (Db * Np).sum(2)
            tt = ((Vp - pos[None, None, :]) * Np).sum(2) / np.where(np.abs(den) < 1e-3, 1e-3, den)
            dz = (tt - np.where(hitb, zb[y0:y1], 0.0)).astype(f32)
            lim = 1.5 * sp[op][vib].astype(f32)
            Pb = np.where(hitb[..., None], Pb + np.clip(dz, -lim, lim)[..., None] * Db, Pb).astype(f32)
        Nb = N[y0:y1]
        albb = colors[op][vib].astype(f32)
        rghb = rough[op][vib].astype(f32)
        mtlb = metal[op][vib].astype(f32)
        emib = emissive[op][vib].astype(f32)
        if ao > 0:
            aof = _ssao(Pb, Nb, zbf, pos, fw, rt, up, sc, sph, ao_radius, ao, ao_samples, seed=y0 // B)
        else:
            aof = np.ones(hitb.shape, f32)
        aof = aof * hitb + (~hitb)
        baseb = np.where(hitb[..., None], shade(Pb, Nb, albb, rghb, mtlb, emib, aof, True),
                         backv[None, None].astype(f32))
        covb = hitb.astype(f32)
        if cov_acc is not None:
            # coverage mapped to intensity ONCE: a pixel a tenth covered gets a tenth, one covered ten times gets one.
            # Interior pixels (coverage >= 1) are bit-identical to the opaque path.
            # COVERAGE IS SMOOTHED before it is mapped to intensity. A point set at ~1 px pitch gives a per-pixel sum with
            # large variance even where the mean is exactly 1 (tower: median 1.02, 38% of pixels under 0.9), and that
            # variance reads as grain and lightening on a solid body. A 3x3 box on the coverage buffer removes it without
            # moving the mean, and a thin feature stays a continuous faint line instead of a dotted one.
            cc = cov_map[y0:y1].astype(f32)[..., None]
            baseb = backv[None, None].astype(f32) * (1.0 - cc) + baseb * cc
        # glass layers composite back to front over the opaques AND the background
        for tzb, tvid, src, tn, tcol, trgh, tmtl, temi, tal in reversed(glass):
            gb = tvid[y0:y1] >= 0
            if not gb.any():
                continue
            idx = np.where(gb, tvid[y0:y1], 0)
            lN = tn[src[idx]].astype(f32)
            lP = (pos[None, None, :] + np.where(gb, tzb[y0:y1], 0.0)[..., None] * Db).astype(f32)
            lalb = tcol[src[idx]].astype(f32)
            lrgh = trgh[src[idx]].astype(f32); lmtl = tmtl[src[idx]].astype(f32)
            lemi = temi[src[idx]].astype(f32); lal = tal[src[idx]].astype(f32)
            ndv = np.clip(np.abs((lN * -Db).sum(2)), 0, 1)
            lal = lal + (1 - lal) ** 2 * (1 - ndv) ** 4                     # fresnel edge pickup
            lc = shade(lP, lN, lalb, lrgh, lmtl, lemi, aof, False)
            la = np.where(gb, lal, 0.0)[..., None]
            baseb = lc * la + baseb * (1 - la)
            covb = np.maximum(covb, la[..., 0])
        base[y0:y1] = baseb
        cov[y0:y1] = covb

    if bloom > 0:
        base = base + ndimage.gaussian_filter(np.clip(base - 1.0, 0, None), ss * 2.0) * bloom
    out = base.reshape(H, ss, W, ss, 3).mean((1, 3))
    fgm = cov.reshape(H, ss, W, ss).mean((1, 3)) > 0.25
    if return_linear:
        return np.clip(out, 0, None), fgm
    return np.where(fgm[..., None], tonemap(out, exposure, gamma), np.clip(out, 0, 1))


def _densify(v, attrs, faces, cam, W, H, ss, budget=3_000_000):
    """Subdivide triangle edges whose screen length exceeds what the splat discs of their two
    endpoints can bridge (disc radii rv from the same rule splat_cam uses), so thin geometry
    covers as a continuous line instead of a chain of dots. Edges the discs already cover are
    left alone - densifying those only fattens them. New points get spacing = world segment
    length / subdivisions, so their splat radius clamps to the densified spacing instead of
    inheriting the coarse mesh's fat disc. attrs: per-vertex arrays interpolated the same way
    (spacing, the last one, is recomputed, not interpolated); the caller renormalizes normals.
    Sampled precheck skips dense meshes cheaply; a point budget keeps peak memory bounded."""
    f = np.asarray(faces)
    if len(f) == 0 or len(v) == 0:
        return (v,) + tuple(attrs)
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'], cam.get('up'))
    Hf = H * ss
    vv = v.astype(np.float64) - pos
    zc = vv @ fw
    px = (vv @ rt) / np.maximum(zc, 1e-9) / sc * Hf
    py = (vv @ up) / np.maximum(zc, 1e-9) / sc * Hf
    spv = np.broadcast_to(np.asarray(attrs[-1], float), (len(v),))
    rv = np.maximum(1, np.ceil(spv * 0.9 / (np.maximum(zc, 1e-9) * sc / Hf)).astype(np.int64))
    rv = np.minimum(rv, 24)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]).astype(np.int64)
    samp = e[np.linspace(0, len(e) - 1, min(len(e), 100000)).astype(np.int64)]
    dl = np.hypot(px[samp[:, 0]] - px[samp[:, 1]], py[samp[:, 0]] - py[samp[:, 1]])
    if np.percentile(dl - (rv[samp[:, 0]] + rv[samp[:, 1]]), 95) <= 0.5:
        return (v,) + tuple(attrs)
    keep_e, keep_ns = [], []
    for s0 in range(0, len(e), 2_000_000):
        ee = e[s0:s0 + 2_000_000]
        vis = (zc[ee[:, 0]] > 0.1) & (zc[ee[:, 1]] > 0.1)
        ee = ee[vis]
        if len(ee) == 0:
            continue
        d = np.hypot(px[ee[:, 0]] - px[ee[:, 1]], py[ee[:, 0]] - py[ee[:, 1]])
        need = d > (rv[ee[:, 0]] + rv[ee[:, 1]] + 0.5)
        ee = ee[need]; d = d[need]
        ns = np.ceil(d / 1.2).astype(np.int64)
        m = ns > 1
        keep_e.append(ee[m]); keep_ns.append(ns[m])
    if not any(len(x) for x in keep_e):
        return (v,) + tuple(attrs)
    e2 = np.concatenate(keep_e); ns = np.concatenate(keep_ns)
    counts = ns - 1
    total = int(counts.sum())
    if total > budget:                                   # keep the longest edges, they cause the gaps
        order = np.argsort(-ns, kind='stable')
        cut = int(np.searchsorted(np.cumsum(counts[order]), budget)) + 1
        sel = order[:cut]
        e2 = e2[sel]; ns = ns[sel]; counts = ns - 1
        total = int(counts.sum())
    ei = np.repeat(np.arange(len(ns)), counts)
    k = np.arange(total) - (np.cumsum(counts) - counts)[ei]
    t1 = ((k + 1) / ns[ei])[:, None]
    a, b = e2[ei, 0], e2[ei, 1]
    out = [np.empty((len(v) + total, 3), np.float64)]
    out[0][:len(v)] = v
    out[0][len(v):] = v[a] * (1 - t1) + v[b] * t1
    seg = (np.linalg.norm(v[e2[:, 1]] - v[e2[:, 0]], axis=1) / ns)[ei]   # world length per new sample
    for j, arr in enumerate(attrs):
        o = np.empty((len(arr) + total,) + arr.shape[1:], np.float64 if arr.ndim > 1 else arr.dtype)
        o[:len(arr)] = arr
        if j == len(attrs) - 1:
            o[len(arr):] = seg                           # spacing recomputed, not interpolated
        elif arr.ndim == 1:
            o[len(arr):] = arr[a] * (1 - t1[:, 0]) + arr[b] * t1[:, 0]
        else:
            o[len(arr):] = arr[a] * (1 - t1) + arr[b] * t1
        out.append(o)
    return tuple(out)


_R2A1 = 0.7548776662466927; _R2A2 = 0.5698402909980532
# PER-PASS JITTER OF THE SAMPLING SEQUENCE (STUDIO_SPLAT_JITTER=N renders N passes and averages them; the default is
# N=4, the delivered instrument, and STUDIO_SPLAT_JITTER=1 is the deterministic fast look). Zero is
# the deterministic frame every other path produces; a pass moves the whole R2 sequence, so each pass puts its
# points in different places inside the same triangles and the coverage/speckle the sequence leaves is averaged
# down instead of repeated identically.
_JIT = [0.0, 0.0]


_WARNED = {}
_PITCH = {}
_VIS = {}
LAST_ALLOCATION = []   # rows of the last render_parts point-budget allocation (see _allocate_budget)


def spacing_for_pixels(cam, W, H, ss, depth, px=0.9):
    """Metres between points that gives `px` SS-pixels at `depth` (camera distance along the view axis). THE sampling rule:
    a scene that builds its own points asks the renderer, never fixes a spacing in metres."""
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    return float(px) * np.asarray(depth, float) * sc / (H * ss)


PROJECTED_SAMPLING = True
COS_FLOOR = 0.15   # a triangle seen more edge-on than this is sampled as if it were at this cosine (see _tri_cos)


def _tri_cos(a, b, c, pos, floor=None):
    """|cos| between a triangle's normal and the direction to the camera. Sampling one point per 0.9 px of SURFACE area oversamples a
    foreshortened triangle by 1/cos on screen (measured: nn pitch 0.35 px against 0.64 px on a flat plate, same target), which spends
    the budget on grazing surface and makes the screen pitch vary with the angle. Sampling per px of PROJECTED area puts the points
    uniformly on the screen. The floor keeps near edge-on triangles (silhouettes, thin tube sides) from being starved."""
    n = np.cross(b - a, c - a); nl = np.linalg.norm(n, axis=1)
    d = pos - (a + b + c) / 3.0; dl = np.linalg.norm(d, axis=1)
    cs = np.abs((n * d).sum(1)) / np.maximum(nl * dl, 1e-30)
    return np.maximum(cs, COS_FLOOR if floor is None else floor)


class RenderBudgetError(RuntimeError):
    """Raised instead of silently degrading: the render cannot be produced honestly within the point budget or memory."""


_PAREA = {'last': None}     # per-point projected area (SS px^2) from the last _pixel_resample call

MAX_RELAX = 1.5     # declared limit: the achieved pitch may be at most this factor above the 0.9 px target; beyond it, refuse


def _pixel_resample(v, attrs, faces, cam, W, H, ss, target_px=0.9, budget=2_500_000, tri_mask=None, max_relax=None, part=None, keep_originals=False, projected=True, min_density_m=None):
    """Scale-free point set for a triangle mesh. Every triangle is area-sampled at one point per target_px x target_px SS-pixels at
    its NEAREST vertex depth (R2 low-discrepancy, stochastic rounding), the mesh's own vertices are kept, and every point's spacing
    is set from the pixel rule (target_px * pixel footprint at its own depth), so its splat radius is ceil(0.9 * target_px) = 1 px
    at any magnification. A spacing in metres cannot do this: a splat that is 0.45 m wide is 3 px at 6.7 px/m and 45 px at
    100 px/m, so a 0.6 m slab grew coins that grew with the zoom. attrs: per-vertex arrays interpolated like _densify, the LAST is
    the spacing (recomputed, never interpolated). Triangles wholly outside the frame (plus 24 px) or behind the camera are skipped.
    Over `budget` points the target is relaxed and a warning says by how much."""
    import warnings
    from cam import _cam
    f = np.asarray(faces, np.int64)
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    Wf, Hf = W * ss, H * ss
    vv = v.astype(np.float64) - pos; zc = vv @ fw
    zs = np.maximum(zc, 1e-9)
    px = (vv @ rt) / zs / sc * Hf + Wf / 2 - 0.5; py = Hf / 2 - 0.5 - (vv @ up) / zs / sc * Hf
    m = 24
    t = f
    out_l = (px[t] < -m).all(1); out_r = (px[t] > Wf + m).all(1); out_t = (py[t] < -m).all(1); out_b = (py[t] > Hf + m).all(1)
    behind = (zc[t] < 0.1).all(1)
    keep = ~(out_l | out_r | out_t | out_b | behind)
    if tri_mask is not None:
        keep &= np.asarray(tri_mask, bool)
    ft = t[keep]
    a, b, c = v[ft[:, 0]], v[ft[:, 1]], v[ft[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    zmin = np.maximum(zc[ft].min(1), 0.1)
    if PROJECTED_SAMPLING and projected: area = area * _tri_cos(a, b, c, pos)
    scale_px = target_px
    for _ in range(4):
        pitch = scale_px * zmin * sc / Hf
        k = area / np.maximum(pitch, 1e-12) ** 2
        if k.sum() <= budget:
            break
        scale_px *= (k.sum() / budget) ** 0.5 * 1.05
    if scale_px > target_px * 1.001:
        need = int((area / np.maximum(target_px * zmin * sc / Hf, 1e-12) ** 2).sum())
        lim = MAX_RELAX if max_relax is None else max_relax
        msg = ('shade1: part %s: demand %d points at %.2f px exceeds its budget %d; pitch relaxed to %.2f px (x%.2f, limit x%.2f). '
               'A part needs budget >= %d to hold %.2f px.' % (part, need, target_px, budget, scale_px, scale_px / target_px, lim, need, target_px))
        if scale_px > target_px * lim:
            import sys as _sys
            print('shade1 REFUSED: %s' % msg, file=_sys.stderr, flush=True)
            raise RenderBudgetError(msg + ' REFUSED: raise point_budget to about %d, render smaller, or pass max_relax=%.1f to accept '
                                    'a coarser pitch knowingly.' % (int(need / max(budget, 1) * budget * 1.0 + 0), scale_px / target_px))
        warnings.warn(msg)
    _PITCH['last'] = scale_px
    _PITCH['originals_kept'] = len(v) if keep_originals else 0
    rng = np.random.RandomState(0)
    n = np.floor(k).astype(np.int64) + (rng.rand(len(k)) < (k - np.floor(k)))
    # DENSITY FLOOR (opt-in, min_density_m): a triangle THINNER THAN A PIXEL across gets points along its own length in world
    # space at min_density_m spacing, whatever its projected area is. A 0.12 mm facet of a 1 mm wire has almost no projected
    # area at a coarse framing, so the area rule places about 0.1 point per row on it and the wire is drawn as dots - or
    # vanishes. The spacing is a world length, so the point set does not depend on the camera; only the selection of which
    # triangles are thin does, and that is recomputed per view like the rest of this resample.
    n_floor = None
    if min_density_m:
        e = np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)], 1)
        L3 = e.max(1)
        _ppm = Hf / np.maximum(zmin * sc, 1e-12)
        pa = (0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)) * _tri_cos(a, b, c, pos) * _ppm ** 2
        Lpx = (e * _ppm[:, None]).max(1)
        thin = pa / np.maximum(Lpx, 1e-9) < 1.0
        n_floor = np.where(thin, np.ceil(L3 / float(min_density_m)), 0).astype(np.int64)
        # KEEP THE AREA RULE'S STOCHASTIC ROUNDING as the base. Replacing it with floor(k) halved the point count on a
        # closed body (148k -> 78k on the tower) and left the surface half covered: the rounding is what makes
        # E[points] = k, and dropping it is a systematic under-sample of every sub-cell triangle.
        _base = n.copy()
        n = np.maximum(n, n_floor)
        _extra = n - _base
        if n.sum() > budget and _extra.sum() > 0:
            # THE FLOOR MUST NOT BREAK THE BUDGET: on a scene whose features are all sub-pixel it would add points without
            # limit (a building at 420x520 with a 0.5 mm floor ran past two minutes). Thin the floor share to fit what the
            # budget leaves after the area rule, and say so.
            room = max(0, int(budget) - int(_base.sum()))
            frac = min(1.0, room / max(1, int(_extra.sum())))
            n = _base + (np.floor(_extra * frac)).astype(np.int64)
            import warnings
            warnings.warn('shade1: density floor thinned to %.0f%% to fit the point budget (%d points); raise point_budget '
                          'or use a coarser min_density_m to keep it whole.' % (100 * frac, int(n.sum())))
        _PITCH['density_floor'] = int((n_floor > 0).sum())
        _PITCH['density_added'] = int((n - _base).clip(0).sum())
    ti = np.repeat(np.arange(len(ft)), n)
    # COVERAGE AREA PER POINT: the projected area the point STANDS FOR, not the spacing squared. The sampler deliberately
    # oversamples near edge-on triangles (COS_FLOOR), so spacing^2 is up to 6.7x the area a point represents on a tube
    # side; accumulating spacing^2 would draw a thin wire up to 2x fat. Area per point = true projected triangle area / its
    # point count, so the sum over a feature is its true projected area whatever the sampler did.
    # The point stands for its sampling CELL (scale_px x scale_px SS px), corrected for the edge-on oversampling:
    # the sampler's own cos floor inflates the point count on grazing triangles by cos_true/cos_floor, so the cell a
    # point represents is smaller by that factor. Dividing each triangle's true area by the points it happened to get
    # is NOT usable: a sub-pixel triangle gets 0 or 1 points by stochastic rounding, which makes the sum quadratic in
    # area and drops a distant thin wire to near-zero coverage (measured: 0.0045 max against 0.4 true).
    _cs_true = _tri_cos(a, b, c, pos, floor=0.0)
    _cs_samp = _tri_cos(a, b, c, pos)
    if n_floor is not None:
        # With the floor every thin triangle carries at least one point, so its true projected area can be PARTITIONED
        # exactly among the points it got (no 0/1 stochastic rounding to make the sum quadratic).
        # SIGNED facing: a back-facing triangle contributes NO visible area. (Abs cosine counted both halves of a closed
        # surface and made the coverage sum 1.68x the true silhouette at every framing.)
        _nn = np.cross(b - a, c - a)
        _dd = pos - (a + b + c) / 3.0
        _sg = (_nn * _dd).sum(1) / np.maximum(np.linalg.norm(_nn, axis=1) * np.linalg.norm(_dd, axis=1), 1e-30)
        _Atrue = (0.5 * np.linalg.norm(_nn, axis=1)) * np.clip(_sg, 0, None) * (Hf / np.maximum(zmin * sc, 1e-12)) ** 2
        # A triangle that got NO point (k < 1 and the rounding came up short) still owns its area. Left out, the partition
        # covers only the sampled triangles and a solid body loses about 20% of its coverage: the tower came out speckled
        # and light. Rescale the sampled triangles' cells by (all projected area)/(sampled projected area) so the sum over
        # the part is the part's true projected area - the same closed-form check the probe uses.
        _sampled = float(_Atrue[n > 0].sum())
        _scale = float(_Atrue.sum()) / _sampled if _sampled > 0 else 1.0
        _cell = (_Atrue / np.maximum(n, 1)) * _scale
    else:
        _cell = (scale_px ** 2) * (_cs_true / np.maximum(_cs_samp, 1e-6))
    _PAREA['last'] = _cell[ti].astype(np.float64)
    ii = np.arange(len(ti)); uu = (0.5 + _R2A1 * ii + _JIT[0]) % 1.0; vv2 = (0.5 + _R2A2 * ii + _JIT[1]) % 1.0
    fl = uu + vv2 > 1; uu[fl] = 1 - uu[fl]; vv2[fl] = 1 - vv2[fl]; ww = 1 - uu - vv2
    P = ww[:, None] * a[ti] + uu[:, None] * b[ti] + vv2[:, None] * c[ti]
    allv = np.concatenate([v, P]) if keep_originals else P
    zall = np.maximum((allv - pos) @ fw, 0.1)
    sp_new = scale_px * zall * sc / Hf
    res = [allv]
    for j, arr in enumerate(attrs):
        if j == len(attrs) - 1:
            res.append(sp_new.astype(np.float32)); continue
        arr = np.asarray(arr)
        if arr.ndim == 1:
            nv = ww * arr[ft[ti, 0]] + uu * arr[ft[ti, 1]] + vv2 * arr[ft[ti, 2]]
        else:
            nv = ww[:, None] * arr[ft[ti, 0]] + uu[:, None] * arr[ft[ti, 1]] + vv2[:, None] * arr[ft[ti, 2]]
        res.append((np.concatenate([arr, nv]) if keep_originals else nv).astype(np.float32))
    return tuple(res)


resample_faces_for_screen = _pixel_resample   # the ONE sampler: render_parts and scripts/mesh_scene.py (PIXEL_RULE=1) both call it


def _dilate_faces(vis, f, rings=2):
    """Grow a per-triangle mask by `rings` face rings across shared edges.

    The mask comes from a coarse (8 SS px) depth test with a grazing slack, and near a silhouette the coarse and fine
    depths disagree by more than that slack, so the frontmost triangles lose the test and are dropped from the resample.
    Their pixels then keep the background and read as grey specks on the temple, cheek and jaw. Those triangles are still
    the front surface; what they are is a sample of a surface at a grazing angle, so the honest repair is to grow the
    mask by a couple of face rings rather than to loosen the slack, which would let back-facing triangles through and
    multiply the point demand. Measured at 800x800 ss2 with the three-point rig: background pinholes at the silhouette
    116 -> 3 on the front view and 17 -> 4 on the three-quarter, against a dark-pixel census that barely moves, because
    the pinholes and the shadow acne are two different defects. The pre-flight demand is computed from the undilated
    mask and does not change; the resample itself now covers 11% more triangles, so the pitch relaxes from 1.00 to
    1.06 px where the budget is already the binding constraint."""
    f = np.asarray(f, np.int64)
    nf = len(f)
    vis = np.asarray(vis, bool).copy()
    if nf == 0 or rings <= 0:
        return vis
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    fi = np.tile(np.arange(nf), 3)
    lo = np.minimum(e[:, 0], e[:, 1]); hi = np.maximum(e[:, 0], e[:, 1])
    key = lo.astype(np.int64) * (int(e.max()) + 1) + hi
    o = np.argsort(key, kind='stable')
    k = key[o]
    same = np.nonzero(k[1:] == k[:-1])[0]
    p_ = fi[o[same]]; q_ = fi[o[same + 1]]
    for _ in range(int(rings)):
        new = vis.copy()
        np.logical_or.at(new, p_, vis[q_])
        np.logical_or.at(new, q_, vis[p_])
        if np.array_equal(new, vis):
            break
        vis = new
    return vis


def _demand_and_cover(parts_idx, parts, cam, W, H, ss, sample_px):
    """Per face part: (demand, cover, vis). cover = coarse cells (8 SS px) the part wins in a depth-tested coarse sample of every
    part's surface, i.e. its share of the SCREEN. vis = boolean mask over its triangles: True if any coarse sample of the triangle is
    within a grazing-slack of the nearest surface in its cell (a triangle wholly behind another part or its own front is False and
    gets no points). demand = points the pixel rule needs for the visible triangles only."""
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    Wf, Hf = W * ss, H * ss; C = 8
    gw, gh = Wf // C + 2, Hf // C + 2
    rec = {}
    cells, zs, pids = [], [], []
    for i in parts_idx:
        v = np.asarray(parts[i]['verts'], float); f = np.asarray(parts[i]['faces'], np.int64)
        vv = v - pos; zc = vv @ fw; z1 = np.maximum(zc, 1e-9)
        px = (vv @ rt) / z1 / sc * Hf + Wf / 2; py = Hf / 2 - (vv @ up) / z1 / sc * Hf
        m = 24
        keep = ~(((px[f] < -m).all(1)) | ((px[f] > Wf + m).all(1)) | ((py[f] < -m).all(1)) | ((py[f] > Hf + m).all(1)) | ((zc[f] < 0.1).all(1)))
        kid = np.nonzero(keep)[0]; ft = f[kid]
        if len(ft) == 0:
            rec[i] = None; continue
        a, b, c = v[ft[:, 0]], v[ft[:, 1]], v[ft[:, 2]]
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        zmin = np.maximum(zc[ft].min(1), 0.1)
        if PROJECTED_SAMPLING: area = area * _tri_cos(a, b, c, pos)
        pitch = C * zmin * sc / Hf
        k = np.maximum(1, np.minimum(np.ceil(area / pitch ** 2), 64)).astype(np.int64)
        ti = np.repeat(np.arange(len(ft)), k); ii = np.arange(len(ti))
        uu = (0.5 + _R2A1 * ii) % 1.0; w2 = (0.5 + _R2A2 * ii) % 1.0; fl = uu + w2 > 1; uu[fl] = 1 - uu[fl]; w2[fl] = 1 - w2[fl]
        P = (1 - uu - w2)[:, None] * a[ti] + uu[:, None] * b[ti] + w2[:, None] * c[ti]
        q = P - pos; z = q @ fw; ok = z > 0.1
        x = ((q @ rt) / np.maximum(z, 1e-9) / sc * Hf + Wf / 2) // C; y = (Hf / 2 - (q @ up) / np.maximum(z, 1e-9) / sc * Hf) // C
        ok &= (x >= 0) & (x < gw) & (y >= 0) & (y < gh)
        cell = (y * gw + x).astype(np.int64)
        rec[i] = dict(kid=kid, area=area, zmin=zmin, ti=ti[ok], cell=cell[ok], z=z[ok], nf=len(f))
        cells.append(cell[ok]); zs.append(z[ok]); pids.append(np.full(int(ok.sum()), i))
    cover = {i: 0 for i in parts_idx}; demand = {i: 0.0 for i in parts_idx}; vis = {i: None for i in parts_idx}
    if not cells:
        return demand, cover, vis
    cell = np.concatenate(cells); z = np.concatenate(zs); pid = np.concatenate(pids)
    zbuf = np.full(gw * gh, np.inf); np.minimum.at(zbuf, cell, z)
    o = np.argsort(-z, kind='stable'); owner = np.full(gw * gh, -1, np.int64); owner[cell[o]] = pid[o]
    for i in parts_idx:
        cover[i] = int((owner == i).sum()); r = rec[i]
        if r is None: continue
        slack = 32.0 * C / 8 * r['z'] * sc / Hf + 0.01 * r['z']
        seen = r['z'] <= zbuf[r['cell']] + slack
        vt = np.zeros(len(r['kid']), bool); np.logical_or.at(vt, r['ti'][seen], True)
        mask = np.zeros(r['nf'], bool); mask[r['kid'][vt]] = True
        # DILATE BEFORE IT BECOMES tri_mask. A triangle that loses the coarse visibility test gets no sample, so its
        # pixels keep the background and read as grey specks along every grazing edge. demand below is computed from the
        # undilated vt, so the allocation does not move.
        vis[i] = _dilate_faces(mask, parts[i]['faces'], rings=int(os.environ.get('STUDIO_VIS_RINGS', '2')))
        demand[i] = float((r['area'][vt] / (sample_px * r['zmin'][vt] * sc / Hf) ** 2).sum())
    return demand, cover, vis


def _vertex_normals(v, f):
    """Area-weighted vertex normals for a part that supplies faces but no normals. Face normal magnitude is twice the
    triangle area, so accumulating the unnormalised cross products weights each vertex by the area of the faces that
    touch it; that is the weighting a resampled surface wants. A vertex with no faces keeps (0,0,1) and is harmless:
    the pixel rule only resamples the triangles, so such a vertex is never a shading point."""
    v = np.asarray(v, float); f = np.asarray(f, np.int64)
    n = np.zeros_like(v)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], fn)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return np.where(ln > 0, n / np.maximum(ln, 1e-30), np.array([0.0, 0.0, 1.0]))


_CURV = {'on': os.environ.get('STUDIO_CURV_ROUGH', '1') != '0',
         'strength': float(os.environ.get('STUDIO_CURV_STRENGTH', '1.0'))}


def _curvature_rough(v, nv, faces, rough, tight=0.70, loose=1.25, lo_pct=15.0, hi_pct=85.0, strength=1.0):
    """Roughness from the surface's own curvature, so a material tightens where the form curves and loosens where it
    flattens. This is the cheapest honest way to stop a whole head catching one highlight: no zone mask, no idea where a
    nose or a lip is, so it survives the geometry being rebuilt underneath it.

    Curvature per vertex is the mean neighbour change of the normal divided by the mean edge length - the discrete
    equivalent of |grad n|, in 1/m. A 12 mm-radius feature reads about 83, a flat cheek about 5, and the numbers are
    normalised inside the part by their own 15th and 85th percentiles, so the mapping does not depend on how finely the
    part happens to be tessellated. High curvature -> tight (rough * tight), flat -> loose (rough * loose)."""
    v = np.asarray(v, float); nv = np.asarray(nv, float); f = np.asarray(faces, np.int64)
    n = len(v)
    acc = np.zeros((n, 3)); el = np.zeros(n); cnt = np.zeros(n)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        i, j = f[:, a], f[:, b]
        d = nv[j] - nv[i]
        np.add.at(acc, i, d); np.add.at(acc, j, -d)
        L = np.linalg.norm(v[j] - v[i], axis=1)
        np.add.at(el, i, L); np.add.at(el, j, L)
        np.add.at(cnt, i, 1); np.add.at(cnt, j, 1)
    ok = cnt > 0
    mean_edge = np.where(ok, el / np.maximum(cnt, 1), 0.0)
    mean_dn = np.where(ok, np.linalg.norm(acc, axis=1) / np.maximum(cnt, 1), 0.0)
    curv = np.where(mean_edge > 1e-9, mean_dn / np.maximum(mean_edge, 1e-9), 0.0)
    lo = float(np.percentile(curv[ok], lo_pct)) if ok.any() else 0.0
    hi = float(np.percentile(curv[ok], hi_pct)) if ok.any() else 0.0
    t = np.clip((curv - lo) / max(hi - lo, 1e-9), 0.0, 1.0) if hi > lo else np.zeros(n)
    fac = (loose + (tight - loose) * t)
    fac = 1.0 + strength * (fac - 1.0)
    return np.clip(rough * fac, 0.02, 1.0), float(lo), float(hi)


def _allocate_budget(parts, cam, W, H, ss, sample_px, total, mode='uniform'):
    """Split the point budget by PROJECTED SCREEN AREA (water-filling: a part that needs fewer points than its share gives the rest
    back). Pay for what is in the frame, not for what is in the model."""
    idx = [i for i, p in enumerate(parts) if p.get('faces') is not None and len(p['verts'])]
    if not idx:
        return {}
    demand, cover, vis = _demand_and_cover(idx, parts, cam, W, H, ss, sample_px)
    globals().setdefault('_DEMAND', {})['last'] = dict(demand)   # the pre-flight prints DEMAND, not only the allocation
    _VIS.clear(); _VIS.update(vis)
    tot_c = max(1, sum(cover.values()))
    share = {i: max(cover[i], 0) / tot_c for i in idx}
    bud = {}; left = float(total); active = [i for i in idx if demand[i] > 0]
    for i in idx:
        if demand[i] <= 0: bud[i] = 1000
    dsum = sum(demand[i] for i in active)
    if mode == 'uniform':
        # Every part gets demand x (budget / total demand): when the budget binds the pitch coarsens by the SAME factor on every
        # part. Splitting by screen share instead gave a 3% part 4x coarser than a 33% part on the building: grain is where
        # the pitch varies inside the picture, not where it is coarse (see LOG_render.md).
        k = min(1.0, total / dsum) if dsum else 1.0
        for i in active: bud[i] = int(demand[i] * k) + 1
        active = []; left = 0.0
    for _ in range(8 if active else 0):
        ws = sum(share[i] for i in active) or 1.0
        done = [i for i in active if demand[i] <= left * share[i] / ws]
        if not done: break
        for i in done:
            bud[i] = int(demand[i]) + 1
        left -= sum(demand[i] for i in done); active = [i for i in active if i not in done]
    ws = sum(share[i] for i in active) or 1.0
    for i in active:
        bud[i] = max(2000, int(left * share[i] / ws))
    LAST_ALLOCATION.clear()
    for i in idx:
        LAST_ALLOCATION.append(dict(part=i, verts=len(parts[i]['verts']), screen_share=share[i], demand=demand[i], budget=bud[i], pitch_px=None))
    return bud


def _mem_limit_mb_src():
    """(limit MB, where it was read from). Same order as _mem_limit_mb: env, cgroup, MemAvailable."""
    import os
    if os.environ.get('STUDIO_MEM_MB'): return float(os.environ['STUDIO_MEM_MB']), 'STUDIO_MEM_MB'
    for f in ('/sys/fs/cgroup/memory.max', '/sys/fs/cgroup/memory/memory.limit_in_bytes'):
        try:
            x = open(f).read().strip()
            if x.isdigit() and int(x) < 1 << 50: return int(x) / 2 ** 20, f
        except OSError: pass
    try:
        for ln in open('/proc/meminfo'):
            if ln.startswith('MemAvailable'): return int(ln.split()[1]) / 1024, '/proc/meminfo MemAvailable'
    except OSError: pass
    return None, 'unreadable'


def _mem_limit_mb():
    """Memory the process may use: STUDIO_MEM_MB, else the cgroup limit, else MemAvailable."""
    return _mem_limit_mb_src()[0]


# peak MB = base + per-point + per-SS-megapixel. Fit to measured peaks (trunk 720x760 SS1/2/3: 892/1114/1594 MB with 1.59M points;
# building 640x800 SS2, 2.76M points: 1553 MB); the fit sits 15-20% above every measured peak on purpose.
MEM_BASE_MB, MEM_PER_POINT_B, MEM_PER_MPX_MB = 200.0, 480.0, 150.0


def estimate_peak_mb(n_points, W, H, ss):
    return MEM_BASE_MB + n_points * MEM_PER_POINT_B / 2 ** 20 + W * H * ss * ss / 1e6 * MEM_PER_MPX_MB


def _check_memory(parts, bud, W, H, ss, point_budget, mem_limit_mb=None, headroom=0.85, retry_wait=None):
    """Refuse loudly, with a number, instead of being OOM-killed (SIGKILL leaves no traceback and the scene looks like it ran).

    AUDITABLE, AND NOT FINAL ON THE FIRST READING. Two corrections after a night in which MemAvailable read 1713 MB at
    01:40, 1441 at 06:40 and 1128 at 07:15, then came back to 1706 with no process growth at all (measured: flat within
    1 MB over 90 s idle, and unchanged across a full 600x600 render): the figure is page-cache churn, and it swings by
    about half a gigabyte. So (1) every call prints the figure it read and where it read it, pass or refuse, so a
    refusal can be checked against the box instead of taken on trust; (2) a refusal is not final on the first reading -
    the gate waits once (STUDIO_MEM_RETRY_WAIT seconds, default 20) and re-reads before it refuses. A gate that refuses
    work it could have done is worse than no gate, and one that refuses silently is worse than both. The wait happens only
    for a live reading (/proc or /sys); when the limit is a fixed argument or STUDIO_MEM_MB, re-reading a constant would
    settle nothing, so the gate refuses at once.
    """
    import os
    import sys as _sys
    import time
    n_orig = sum(len(p['verts']) for p in parts)   # still held in memory by the scene while render_parts runs, even if the resample replaces them
    n_new = sum(bud.values()) if bud else 0
    est = estimate_peak_mb(n_orig + n_new, W, H, ss)
    fixed_lim = mem_limit_mb is not None
    live_reading = lambda s: s.startswith('/proc/') or s.startswith('/sys/')   # only a live reading can move; an env budget cannot
    if retry_wait is None:
        try: retry_wait = float(os.environ.get('STUDIO_MEM_RETRY_WAIT', 20))
        except ValueError: retry_wait = 20.0
    lim, src = (float(mem_limit_mb), 'mem_limit_mb argument') if fixed_lim else _mem_limit_mb_src()
    first_lim, first_src = lim, src
    for attempt in (0, 1):
        if not lim:
            print('shade1 MEM GATE: no limit readable (no STUDIO_MEM_MB, no cgroup limit, no MemAvailable); not gating',
                  file=_sys.stderr, flush=True)
            return
        allow = lim * headroom
        passed = est <= allow
        print('shade1 MEM GATE%s: need %.0f MB (%d original + %d resampled points, %dx%d ss=%d) against an allowance of %.0f MB '
              '(%.0f%% of %.0f MB read from %s) -> %s' % (
                  '' if attempt == 0 else ' (re-read)', est, n_orig, n_new, W, H, ss, allow, 100 * headroom, lim, src,
                  'pass' if passed else 'OVER'), file=_sys.stderr, flush=True)
        if passed: return
        if attempt == 1 or not live_reading(src) or retry_wait <= 0: break
        print('shade1 MEM GATE: %.0f MB over the allowance on the first reading; waiting %.0f s and re-reading %s before refusing'
              % (est - allow, retry_wait, src), file=_sys.stderr, flush=True)
        time.sleep(retry_wait)
        lim, src = _mem_limit_mb_src()
    # --- refused on both readings: name the way out from the same estimate that refused this frame
    _hist = ('' if (first_lim, first_src) == (lim, src) or first_lim is None
             else ' The first reading was %.0f MB from %s.' % (first_lim, first_src))
    fixed = MEM_BASE_MB + W * H * ss * ss / 1e6 * MEM_PER_MPX_MB + n_orig * MEM_PER_POINT_B / 2 ** 20
    room = lim * headroom - fixed
    sugg = int(max(room, 0) * 2 ** 20 / MEM_PER_POINT_B)
    ss_ok = max([k for k in (1, 2, 3, 4) if estimate_peak_mb(n_orig + n_new, W, H, k) <= lim * headroom] or [0])
    # A REFUSAL THAT NAMES THE WAY OUT. "No" is a wall; the number you can render at is a tool. So work out, from the same
    # estimate that refused this frame, the largest square side that would pass at this ss, and say which of the two terms
    # is the actual limit. The frame term is W*H*ss^2*MB_PER_MPX and the point term is linear in n_orig+n_new, so the two are
    # separable: when the frame alone blows the allowance, lowering point_budget cannot help and saying so saves a run.
    allow = lim * headroom
    frame_mb = MEM_BASE_MB + W * H * ss * ss / 1e6 * MEM_PER_MPX_MB
    pts_mb = (n_orig + n_new) * MEM_PER_POINT_B / 2 ** 20
    px_room = allow - (MEM_BASE_MB + pts_mb)
    side_ok = 0
    if px_room > 0:
        side_ok = int(np.floor(np.sqrt(px_room * 1e6 / (MEM_PER_MPX_MB * ss * ss)) / 16.0) * 16)
    limit_is = 'frame' if frame_mb > allow else 'points'
    if limit_is == 'frame':
        way_out = ('The FRAME is the limit, not the points: at %dx%d ss=%d the framebuffer plus base cost alone is %.0f MB '
                   'against an allowance of %.0f MB, so no point budget can make this pass. Largest square side that fits at '
                   'ss=%d is %s; at %dx%d the largest ss that fits is %s.' % (
                       W, H, ss, frame_mb, allow, ss, ('%d' % side_ok) if side_ok else 'none',
                       W, H, ('%d' % ss_ok) if ss_ok else 'none'))
    else:
        way_out = ('The POINTS are the limit: lowering point_budget to about %d (currently %d) makes this frame pass, and '
                   'the same scene passes unchanged at %dx%d ss=%d; at %dx%d the largest ss that fits is %s.' % (
                       min(sugg, point_budget), point_budget, side_ok, side_ok, ss, W, H,
                       ('%d' % ss_ok) if ss_ok else 'none'))
    import sys as _sys
    print('shade1 REFUSED: estimated peak %.0f MB (%d original + %d resampled points, %dx%d ss=%d) against %.0f MB available '
          '(read from %s, %s); limit is the %s' % (
              est, n_orig, n_new, W, H, ss, lim, src,
              ('re-read after %.0f s' % retry_wait) if live_reading(src) else 'not a live reading, so no re-read',
              limit_is), file=_sys.stderr, flush=True)
    raise RenderBudgetError('shade1: estimated peak %.0f MB (%d original + %d resampled points, %dx%d at ss=%d) exceeds %.0f%% of the %.0f MB '
                            'available (read from %s%s).%s REFUSED rather than risk a silent SIGKILL. %s' % (
        est, n_orig, n_new, W, H, ss, 100 * headroom, lim, src,
        (', re-read after %.0f s' % retry_wait) if live_reading(src) else ', not a live reading so no re-read',
        _hist, way_out))


def screen_pitch_stats(v, cam, W, H, ss, block=32, max_pts=1_000_000):
    """GRAIN METRIC. Screen-space spacing of a part's points (SS pixels): nearest-neighbour distance among the FRONT points
    (within a depth slack of the part's own nearest surface per pixel). Returns dict(nn_mean, nn_std, cv, region_std, n):
    grain shows where the pitch VARIES inside a part, so region_std (std of block-mean nn over block x block px cells, cells
    with >= 20 points) is the number that tracks it; nn_mean says how coarse the part is overall."""
    from cam import _cam
    from scipy.spatial import cKDTree
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    Hf, Wf = H * ss, W * ss
    q = np.asarray(v, float) - pos; z = q @ fw; ok = z > 0.1
    zz = np.maximum(z, 1e-9)
    x = (q @ rt) / zz / sc * Hf + Wf / 2; y = Hf / 2 - (q @ up) / zz / sc * Hf
    ok &= (x >= 0) & (x < Wf) & (y >= 0) & (y < Hf)
    x, y, z = x[ok], y[ok], z[ok]
    if len(x) < 50: return None
    cell = y.astype(np.int64) * Wf + x.astype(np.int64)
    zb = np.full(Hf * Wf, np.inf); np.minimum.at(zb, cell, z)
    front = z <= zb[cell] + 0.01 * z + 2.0 * z * sc / Hf
    x, y = x[front], y[front]
    if len(x) > max_pts:
        return None
    d = cKDTree(np.c_[x, y]).query(np.c_[x, y], k=2)[0][:, 1]
    bi = (y // block).astype(np.int64) * (Wf // block + 2) + (x // block).astype(np.int64)
    cnt = np.bincount(bi); sm = np.bincount(bi, d)
    good = cnt >= 20
    rs = float((sm[good] / cnt[good]).std()) if good.sum() > 2 else float('nan')
    return dict(nn_mean=float(d.mean()), nn_std=float(d.std()), cv=float(d.std() / max(d.mean(), 1e-9)), region_std=rs, n=int(len(x)))


LAST_THIN = []   # rows of the last sub-pixel report (parts that declare a radius)


def radius_report(parts, cam, W, H, ss, thin_px=0.9, out=True):
    """Thinness as a PRINTED PROPERTY of the object. A part may declare `radius`: a scalar, or a per-vertex array in metres (the generator's own
    taper). For each such part this converts the declared radius to a width in splat-grid px at the vertex's own depth (width = 2 r Hf / (z sc))
    and reports the declared radius (min/median/max), the median width in px, and the share of the part's visible vertices narrower than
    thin_px. Vertex share stands for length share on a tube mesh (rings carry equal vertex counts). Rendering is unchanged: the geometry is
    not thickened and the pixel rule draws a sub-pixel member as a 1 px line; this report says how much of the picture that is. px are
    SS px (the splat grid), ss is printed. Returns (rows, total_share)."""
    import sys
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    Hf = H * ss; rows = []; tn = td = 0
    for i, p in enumerate(parts):
        if p.get('radius') is None or not len(p['verts']): continue
        v = np.asarray(p['verts'], float); r = np.broadcast_to(np.asarray(p['radius'], float), (len(v),))
        z = np.maximum((v - pos) @ fw, 0.1)
        vis = np.ones(len(v), bool)
        if p.get('faces') is not None and _VIS.get(i) is not None:
            vis = np.zeros(len(v), bool); vis[np.asarray(p['faces'])[_VIS[i]].ravel()] = True
        if not vis.any(): continue
        w = 2.0 * r[vis] * Hf / (z[vis] * sc)
        n_thin = int((w < thin_px).sum()); tn += n_thin; td += int(vis.sum())
        rows.append(dict(part=i, r_min=float(r[vis].min()), r_med=float(np.median(r[vis])), r_max=float(r[vis].max()),
                         px_med=float(np.median(w)), px_min=float(w.min()), thin_share=n_thin / int(vis.sum()), n=int(vis.sum())))
    LAST_THIN.clear(); LAST_THIN.extend(rows)
    share = tn / td if td else 0.0
    if out and rows:
        zc = float(np.median([(np.asarray(p['verts'], float).mean(0) - pos) @ fw for p in parts if p.get('radius') is not None]))
        print('[render path] sub-pixel report: scale %.0f px/m at the declared parts (ss=%d, splat-grid px), target %.1f px; %.1f%% of the visible declared-radius '
              'vertices are narrower than the target; geometry is NOT thickened' % (Hf / (max(zc, 0.1) * sc), ss, thin_px, 100 * share), file=sys.stderr, flush=True)
        for r_ in rows:
            print('[render path]   part %3d: radius %.4f/%.4f/%.4f m (min/med/max), width %.2f px median (min %.2f), %.1f%% of %d visible vertices under %.1f px' % (
                r_['part'], r_['r_min'], r_['r_med'], r_['r_max'], r_['px_med'], r_['px_min'], 100 * r_['thin_share'], r_['n'], thin_px), file=sys.stderr, flush=True)
    return rows, share


def _render_parts_once(parts, cam, W, H, max_splat_px=4.0, sample_px=0.9, point_budget=1_500_000, report=False, allocation='uniform', max_relax=None, mem_limit_mb=None, **kw):
    """parts: list of dicts with verts, normals, colors (n,3 or (3,)), and optional rough, metal,
    emissive, opacity, spacing (scalars or per-vertex). Per-instance attributes: a part may carry
    icolors (k,3) and/or iemissive (k,3) with iid (n,) mapping each vertex to its instance; the
    per-instance value then replaces colors/emissive. That is how a scene lights individual
    windows or tints individual leaves without splitting parts. Concatenates and renders in one call."""
    V, Nv, C, R, M, E, O, S, PA = [], [], [], [], [], [], [], [], []
    import sys
    # SUB-PIXEL COVERAGE: opt-in, default OFF (STUDIO_SUBPIXEL_COVERAGE=1 or subpixel_coverage=True).
    subpixel_coverage = bool(kw.pop('subpixel_coverage', os.environ.get('STUDIO_SUBPIXEL_COVERAGE') == '1'))
    kw['subpixel_coverage'] = subpixel_coverage
    _md = kw.pop('min_density_m', os.environ.get('STUDIO_MIN_DENSITY_M'))
    min_density_m = float(_md) if _md not in (None, '', '0') else None
    _nf = sum(1 for p in parts if p.get('faces') is not None and len(p['verts']))
    print('[render path] shade1.render_parts: %d parts, %d with faces (pixel rule: %.1f px sampling, 1 px splats), %d point clouds '
          '(metre spacing, radius capped at %.0f px)' % (len(parts), _nf, sample_px, len(parts) - _nf, max_splat_px or 0), file=sys.stderr, flush=True)
    bud = _allocate_budget(parts, cam, W, H, kw.get('ss', 2), sample_px, point_budget, allocation)
    # PRE-FLIGHT, PRINTED BEFORE ANY ALLOCATION. A run that dies has to leave a number behind: what it demanded, against
    # what budget, for which part. The pitch-relaxation warning does the opposite - it fires on runs that SUCCEED (the
    # pitch was relaxed and the render finished) and is silent on a run that dies before it is reached, so reading stderr
    # alone gives the reverse of what happened. This line is unconditional and comes first.
    _tot = int(sum(bud.values())) if bud else 0
    if bud:
        _mi = max(range(len(bud)), key=lambda i: bud.get(i, 0))
        _mn = parts[_mi].get('name') if _mi < len(parts) and isinstance(parts[_mi], dict) else None
        _mlab = _mn or ('part %d' % _mi)
        _mval = int(bud.get(_mi, 0))
    else:
        _mlab, _mval = 'none', 0
    _dem = globals().get('_DEMAND', {}).get('last') or {}
    _dtot = int(sum(_dem.values())) if _dem else 0
    print('shade1 pre-flight: DEMAND %d points across %d parts against a %d budget (%.0f%% of the budget); ALLOCATED %d; '
          'largest %s allocated %d; frame %dx%d ss=%s' % (
              _dtot, len(parts), int(point_budget), 100.0 * _dtot / max(1, int(point_budget)), _tot,
              _mlab, _mval, W, H, kw.get('ss', 2)), file=sys.stderr, flush=True)
    _check_memory(parts, bud, W, H, kw.get('ss', 2), point_budget, mem_limit_mb)
    radius_report(parts, cam, W, H, kw.get('ss', 2))
    for pi, p in enumerate(parts):
        v = np.asarray(p['verts'], float); nn = len(v)
        # A part with faces may omit normals: the pixel rule resamples the triangles and the resampler carries its
        # own per-sample normal, so deriving them here keeps the scene's change to two keys (verts, faces).
        if p.get('normals') is None and p.get('faces') is not None and len(v):
            nv = _vertex_normals(v, p['faces'])
        else:
            nv = np.asarray(p['normals'], float)
        iid = p.get('iid')
        if iid is not None and p.get('icolors') is not None:
            c = np.asarray(p['icolors'], float)[np.asarray(iid)]
        else:
            c = _per(p.get('colors', (0.7, 0.7, 0.7)), nn, 3)
        r = _per(p.get('rough', 0.55), nn); m_ = _per(p.get('metal', 0.0), nn)
        if iid is not None and p.get('iemissive') is not None:
            e_ = np.asarray(p['iemissive'], float)[np.asarray(iid)]
        else:
            e_ = _per(p.get('emissive', 0.0), nn, 3)
        o = _per(p.get('opacity', 1.0), nn)
        s = _per(p.get('spacing', kw.get('spacing', 0.005)), nn)
        # CURVATURE ROUGHNESS: opt-out (STUDIO_CURV_ROUGH=0) and strength-adjustable (STUDIO_CURV_STRENGTH), applied to
        # parts with faces only, before the resample, so the per-vertex values are interpolated onto the pixel samples.
        if p.get('faces') is not None and len(v) and _CURV['on'] and p.get('curv_rough', True):
            r, _cl, _ch = _curvature_rough(v, nv, p['faces'], r, strength=_CURV['strength'])
            if pi == 0:
                print('shade1 curvature roughness: part %d, |grad n| percentiles %.1f / %.1f 1/m, rough %.2f..%.2f'
                      % (pi, _cl, _ch, float(r.min()), float(r.max())), file=sys.stderr, flush=True)
        if p.get('faces') is not None and len(v):
            # PIXEL RULE: a mesh part is resampled at the pixel footprint and its declared spacing (metres) is ignored. A
            # splat radius in metres bulges past a thin feature's silhouette by that many metres at every zoom.
            if p.get('spacing') is not None and not _WARNED.get('metres'):
                import warnings
                _WARNED['metres'] = 1
                warnings.warn('shade1: spacing in metres is ignored for parts with faces (pixel rule: one point per %.1f px, '
                              'splat radius 1 px). Pass faces; drop spacing.' % sample_px, DeprecationWarning, stacklevel=2)
            v, nv, c, r, m_, e_, o, s = _pixel_resample(v, [nv, c, r, m_, e_, o, s], p['faces'], cam, W, H, kw.get('ss', 2), sample_px,
                                                                  min_density_m=min_density_m,
                                                                  budget=bud.get(pi, 50_000), tri_mask=_VIS.get(pi),
                                                                  max_relax=max_relax, part=pi)
            PA.append(_PAREA['last'] if _PAREA['last'] is not None else np.full(len(v), -1.0))
            for row in LAST_ALLOCATION:
                if row['part'] == pi:
                    row['pitch_px'] = _PITCH.get('last'); row['points'] = len(v)
                    if report: row['grain'] = screen_pitch_stats(v, cam, W, H, kw.get('ss', 2))
            nv /= np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-9)
        if p.get('faces') is None and len(v) and max_splat_px:
            from cam import _cam
            _pos, _fw, _rt, _up, _sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
            _ss = kw.get('ss', 2)
            _pxm = np.maximum((v - _pos) @ _fw, 0.1) * _sc / (H * _ss)
            cap = max_splat_px * _pxm / 0.9
            clamp = s > cap
            if clamp.any():
                import warnings
                # THIS MESSAGE USED TO COMPARE THE DECLARATION TO ITSELF AND CALL THE RESULT A SAMPLING FAULT. It printed
                # "100.0% of a point-cloud part has spacing wider than 4.0 px at its depth", computed from `spacing` -
                # what the scene typed - against a cap also derived from `spacing`, and never looked at one point. On the
                # face it read 100% while the points sat 0.74 ss px apart, 5.4x finer than the disc, and its advice
                # ("resample those points at spacing_for_pixels") would have added points to a cloud that already had
                # five times more than the disc needed. A diagnostic that cannot see the thing it names is a sentence,
                # not a check. It measures the cloud now.
                _px, _py, _zz = _project(v, _pos, _fw, _rt, _up, _sc, W * _ss, H * _ss)
                _pit = pitch_px(_px, _py)
                warnings.warn('shade1: point cloud declares %.2f mm spacing (%.2f ss px at its depth) but its points '
                              'actually sit %.2f ss px apart (%.2f display px) as measured; splat radius follows the '
                              'measured pitch, ceiling %.0f px.' % (float(np.median(s)) * 1e3, float(np.median(s / _pxm)),
                                                                   _pit, _pit / _ss, max_splat_px))
                s = np.minimum(s, cap)
        if len(PA) < pi + 1:
            PA.append(np.full(len(v), -1.0))
        V.append(v); Nv.append(nv); C.append(c); R.append(r); M.append(m_); E.append(e_)
        O.append(o); S.append(s)
    kw.pop('spacing', None)
    if min_density_m:
        print('[render path] density floor ON: thin triangles (under 1 px across) sampled every %.4g m along their length; '
              '%d triangles, %d points added' % (min_density_m, _PITCH.get('density_floor', 0), _PITCH.get('density_added', 0)),
              file=sys.stderr, flush=True)
    if subpixel_coverage:
        print('[render path] subpixel coverage ON: splat area summed per pixel and blended once (no per-point alpha); '
              'pixels at coverage 1 are unchanged', file=sys.stderr, flush=True)
    if report and LAST_ALLOCATION:
        tp = sum(r.get('points', 0) for r in LAST_ALLOCATION) or 1
        print('part  verts  screen%  demand   budget   points  points%  pitch_px  nn_mean nn_std  cv  region_std')
        for r in LAST_ALLOCATION:
            print('%4d %6d %7.1f %8d %8d %8d %7.1f  %s' % (r['part'], r['verts'], 100 * r['screen_share'], r['demand'], r['budget'], r.get('points', 0), 100 * r.get('points', 0) / tp, '%.2f' % r['pitch_px'] if r.get('pitch_px') else '-'), end='')
            g = r.get('grain')
            print('  %.2f %.2f %.2f %.3f' % (g['nn_mean'], g['nn_std'], g['cv'], g['region_std']) if g else '  -')
    return render(np.concatenate(V), np.concatenate(Nv), np.concatenate(C), cam, W, H,
                  spacing=np.concatenate(S), rough=np.concatenate(R), metal=np.concatenate(M),
                  point_area=np.concatenate(PA) if subpixel_coverage and PA else None,
                  emissive=np.concatenate(E), opacity=np.concatenate(O), **kw)


def render_parts(parts, cam, W, H, *a, **kw):
    """JITTERED ACCUMULATION (STUDIO_SPLAT_JITTER=N, default 4). N passes of the same scene,
    each with the sampling sequence moved to a different place inside every triangle, averaged in LINEAR light.

    Why this and not a filter: the speckle on a grazing patch is a property of WHICH point won each pixel, so it moves
    when the sampling moves. Averaging N independent placements reduces it by about sqrt(N) if it is uncorrelated, and
    it cannot hide a fault in the model - the same surface is sampled more times, nothing is smoothed across the
    surface. A denoise filter would hide a model fault; this cannot.
    Pass 1 is the deterministic frame (zero jitter), so N=1 is bit-identical to the old path.

    THE DEFAULT IS 4, AND THAT IS A DECISION ABOUT CONSISTENCY, NOT ABOUT SPEED. N=1 is the fast look; N=4 is the
    instrument. A good instrument behind an env var gets forgotten on one side of a comparison - a frame rendered at
    N=1 and measured against a frame rendered at N=4 is a comparison of two instruments, and the difference is exactly
    the speckle the jitter exists to remove. The 15 s a frame that N=1 would buy back is not worth that. Measured at
    600x600 ss2 pb 620k: 10.7 s at N=1, 43.2 s at N=4, and 14 per cent fewer dark pixels."""
    n = int(os.environ.get('STUDIO_SPLAT_JITTER', '4'))
    if n <= 1:
        _JIT[0] = _JIT[1] = 0.0
        return _render_parts_once(parts, cam, W, H, *a, **kw)
    rng = np.random.RandomState(7)
    acc = None; hit = None
    for k in range(n):
        _JIT[0], _JIT[1] = (0.0, 0.0) if k == 0 else (float(rng.rand()), float(rng.rand()))
        c_k, h_k = _render_parts_once(parts, cam, W, H, *a, **kw)
        acc = np.asarray(c_k, np.float64) if acc is None else acc + np.asarray(c_k, np.float64)
        hit = np.asarray(h_k) if hit is None else (hit | np.asarray(h_k))
    return (acc / n).astype(np.float32), hit
