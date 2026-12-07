#!/usr/bin/env python3
"""scripts/render2.py: render a scene's point clouds with core/shade1.py (soft shadows, AO,
material channels, depth-tested glass), optionally side by side with the old core16.soft_render look.

usage: python3 scripts/render2.py scenes/foo.py out_prefix [W H] [--ss N] [--cmp] [--old] [--new]
scene module exposes: PARTS = [dict(verts, normals, colors, rough=, metal=, emissive=, opacity=,
spacing=)], CAM = dict(pos, target, fov), optional LIGHTS = [...], ENV = dict(sky=, ground=),
EXPOSURE = float. Numbers only, no object names in the renderer.
Default (no flags): writes out_prefix_new.png and out_prefix_cmp.png.
"""
import sys, os, time, importlib.util
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), ROOT]
from PIL import Image, ImageDraw

sp_file, prefix = sys.argv[1], sys.argv[2]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
H = int(sys.argv[4]) if len(sys.argv) > 4 else 640
SS = 2
if '--ss' in sys.argv:
    SS = int(sys.argv[sys.argv.index('--ss') + 1])
OLD_SS = SS
if '--old-ss' in sys.argv:
    OLD_SS = int(sys.argv[sys.argv.index('--old-ss') + 1])
DO_CMP = '--old' not in sys.argv
MATCH = '--no-match' not in sys.argv   # match foreground brightness to the old render by default

spec = importlib.util.spec_from_file_location('m', sp_file)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
PARTS = m.PARTS
if '--no-densify' in sys.argv:
    for _p in PARTS:
        _p.pop('faces', None)
if '--clay' in sys.argv:                      # shape-only view: one grey albedo, no emission, no metal
    for _p in PARTS:
        _p['colors'] = (0.7, 0.7, 0.7)
        for _k in ('icolors', 'iemissive'):
            _p.pop(_k, None)
        _p['emissive'] = 0.0
        _p['metal'] = 0.0
CAM = m.CAM
LIGHTS = getattr(m, 'LIGHTS', None)
ENV = getattr(m, 'ENV', {})
EXP = getattr(m, 'EXPOSURE', 1.0)

import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

from core16 import soft_render

t = time.time()
kw = dict(ENV)
if '--flat-bg' in sys.argv:                   # shape-only rule: flat neutral background
    kw['bg'] = (0.5, 0.5, 0.5)
if os.environ.get('MSC_BG'):                   # diagnostic: any background colour, so a hole can be told from a facet
    kw['bg'] = tuple(float(v) for v in os.environ['MSC_BG'].split(','))
if '--no-bloom' in sys.argv:                  # shape-only rule: no post-processing
    kw['bloom'] = 0.0
# POINT BUDGET PASS-THROUGH. render_parts has always taken a point_budget argument and this file never passed it, so
# every render here ran at the 1.5M default. At ss2 that is over the budget for a whole head, and over budget means the
# resampler relaxes the pitch and, on a box with 1.55 GB free, thrashes instead of returning. Exposing it lets ss2 thin
# to a budget that fits instead of failing. --point-budget N, or STUDIO_POINT_BUDGET, default 1.30M.
PB = int(os.environ.get('STUDIO_POINT_BUDGET', '1300000'))
if '--point-budget' in sys.argv:
    PB = int(sys.argv[sys.argv.index('--point-budget') + 1])
# MAX RELAX is a separate flag on purpose: a budget that silently changes the pitch hides a decision, and the pitch is
# the number that has cost this project most. 1.8 is measured - ss2 at 1.30M relaxes to 1.61 SS px and the frame holds
# the lid margin. Calibrate it properly once ss2 is the routine path: find the pitch where the smallest form we care
# about starts to go, and back off one step.
MR = float(os.environ.get('STUDIO_MAX_RELAX', '1.8'))
if '--max-relax' in sys.argv:
    MR = float(sys.argv[sys.argv.index('--max-relax') + 1])
lin, hitm = shade1.render_parts(PARTS, CAM, W, H, ss=SS, lights=LIGHTS, return_linear=True, point_budget=PB, max_relax=MR, **kw)
print('new(linear) %.1f s' % (time.time() - t), flush=True)

# HOLE FILL. A pixel with no splat and covered neighbours is not background, it is a hole in a surface the renderer
# already knows about - at grazing incidence the point pitch in pixels exceeds 1 and single pixels fall between splats.
# They showed as salt-and-pepper specks on the skin above and below the lid, immune to point budget (the pixel rule, not
# the budget, sets density: 480,899 points demanded against a 6,000,000 budget), to jitter, to the relief layers, to a
# flat light, to forced coverage and to the curvature roughness. Filled here, after compositing, from the covered
# neighbours: a 3x3 weighted average, only where the pixel is enclosed by coverage, never at a silhouette edge.
if os.environ.get('STUDIO_HOLE_FILL', '1') == '1' and hitm.any():
    from scipy import ndimage as _ndi
    _minf = float(os.environ.get('STUDIO_HOLE_MIN', str(5.0 / 9.0)))
    _passes = int(os.environ.get('STUDIO_HOLE_PASSES', '2'))
    _m = hitm.astype(float)
    _filled = 0
    for _ in range(_passes):
        _cov = _ndi.uniform_filter(_m, 3)
        _hole = (_m < 0.5) & (_cov >= _minf)
        if not _hole.any():
            break
        _num = np.stack([_ndi.uniform_filter(lin[..., c] * _m, 3) for c in range(lin.shape[-1])], -1)
        _den = _ndi.uniform_filter(_m, 3)[..., None]
        _fill = _num / np.maximum(_den, 1e-9)
        lin = np.where(_hole[..., None], _fill, lin)
        _m = np.where(_hole, 1.0, _m)
        _filled += int(_hole.sum())
    hitm = _m > 0.5
    print('hole fill: %d px filled' % _filled, flush=True)

old = None
if MATCH or DO_CMP:
    t = time.time()
    V = np.concatenate([np.asarray(p['verts'], float) for p in PARTS])
    Nv = np.concatenate([np.asarray(p['normals'], float) for p in PARTS])
    C = np.concatenate([np.broadcast_to(np.asarray(p.get('colors', (0.7, 0.7, 0.7)), float), (len(p['verts']), 3)).copy() for p in PARTS])
    S = np.concatenate([np.broadcast_to(np.asarray(p.get('spacing', 0.005), float), (len(p['verts']),)) for p in PARTS])
    G = np.concatenate([np.full(len(p['verts']), i) for i, p in enumerate(PARTS)])
    layers = []
    for p in PARTS:
        if float(np.asarray(p.get('opacity', 1.0))) < 0.999:
            layers.append(dict(verts=np.asarray(p['verts'], float), normals=np.asarray(p['normals'], float),
                               colors=np.broadcast_to(np.asarray(p.get('colors', (0.7, 0.7, 0.7)), float), (len(p['verts']), 3)).copy(),
                               alpha=float(np.asarray(p.get('opacity', 0.4))), spec=0.4, rough=float(np.asarray(p.get('rough', 0.1))),
                               spacing=float(np.asarray(p.get('spacing', 0.005)))))
    omask = np.array([float(np.asarray(p.get('opacity', 1.0))) >= 0.999 for p in PARTS])
    oi = np.concatenate([np.full(len(p['verts']), o) for p, o in zip(PARTS, omask)]).astype(bool)
    ld = LIGHTS[0] if LIGHTS else {}
    old = soft_render(V[oi], Nv[oi], C[oi], G[oi], CAM, W, H, light_dir=ld.get('dir', (0.55, -0.45, 0.8)),
                      spacing=S[oi], ss=OLD_SS, spec=0.25, rough=0.35,
                      sky=ENV.get('sky', (0.6, 0.66, 0.78)), ground=ENV.get('ground', (0.62, 0.56, 0.50)),
                      bg=ENV.get('bg', ENV.get('sky', (0.94, 0.93, 0.91))), layers=layers)
    print('old %.1f s' % (time.time() - t), flush=True)

# adoption-safe exposure: match the new render's foreground mean luma to the old render's,
# so a scene tuned for core16 keeps comparable brightness and contrast (--no-match to disable)
GAMMA = float(getattr(m, 'GAMMA', 1.0))
ex = EXP
if MATCH and old is not None and hitm.any():
    tgt = float(min((0.2126 * old[..., 0] + 0.7152 * old[..., 1] + 0.0722 * old[..., 2])[hitm].mean(), 0.92))
    lo, hi = 0.05, 6.0
    for _ in range(24):
        mid = (lo * hi) ** 0.5
        timg = shade1.tonemap(lin, mid, GAMMA)
        lum = float((0.2126 * timg[..., 0] + 0.7152 * timg[..., 1] + 0.0722 * timg[..., 2])[hitm].mean())
        if lum < tgt:
            lo = mid
        else:
            hi = mid
    ex = mid
    print('exposure match: scene %.2f -> %.2f (old fg luma %.3f)' % (EXP, ex, tgt), flush=True)
new = np.where(hitm[..., None], shade1.tonemap(lin, ex, GAMMA), np.clip(lin, 0, 1))
Image.fromarray((np.clip(new, 0, 1) * 255).astype(np.uint8)).save(prefix + '_new.png')

if DO_CMP:
    Image.fromarray((np.clip(old, 0, 1) * 255).astype(np.uint8)).save(prefix + '_old.png')
    a = Image.open(prefix + '_old.png'); b = Image.open(prefix + '_new.png')
    lab, pad = 30, 8
    sheet = Image.new('RGB', (a.width + b.width + pad * 3, a.height + lab + pad * 2), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    sheet.paste(a, (pad, lab + pad)); sheet.paste(b, (a.width + pad * 2, lab + pad))
    dr.text((pad + 4, pad + 6), 'OLD  core16.soft_render', fill=(230, 230, 230))
    dr.text((a.width + pad * 2 + 4, pad + 6), 'NEW  shade1 (shadows + AO + materials + depth-tested glass)', fill=(230, 230, 230))
    sheet.save(prefix + '_cmp.png')
    print('sheet', sheet.size, flush=True)
