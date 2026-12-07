"""Skin and face detail exam for multiscale1 + aniso1. Only general calls: a sphere, anisotropic regions, ridge/fold fields,
band noise. No face tool exists; every number below is a region centre, radius or amplitude. x right, y toward back (face at -y), z up.
Env: MSC_LAYERS = comma list of layers to keep (macro,meso,micro); default all.
     MSC_AGE 0..1 (default 0.45) is the AGE/SOFTNESS knob; MSC_DETAIL (default 1.0) is the DEPTH/STRENGTH knob.
     Depth = amp * MSC_DETAIL * AGE^1.4, width = sigma * (1 + 1.2 (1 - AGE)), so the two are independent."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
import aniso1 as A, multiscale1 as M
from aniso1 import Region, CurveRegion

import head_masses as HM
_HV, _HF = HM.head()
def S(x, z, r=0.003):                                          # the front-most surface point of the macro head at (x, z)
    m = (np.abs(_HV[:, 0] - x) < r) & (np.abs(_HV[:, 2] - z) < r)
    if not m.any(): return S(x, z, r * 2)
    i = np.where(m)[0][np.argmin(_HV[m, 1])]; return _HV[i].copy()
EX = np.eye(3)

AGE = float(os.environ.get('MSC_AGE', '0.45'))      # 0 young .. 1 old: scales fold depth together; softness grows as age falls
# MSC_DETAIL IS THE STRENGTH KNOB AND AGE IS THE AGE KNOB, and they are separate because they were one and that made a whole
# face impossible to author. Depth = amp * DETAIL * AGE^1.4; width = sigma * (1 + 1.2 (1 - AGE)); nothing else changes.
# Measured on the eight meso features (scripts/detail_norms.py): depth/width runs 0.02 to 0.09 at AGE 0.45, and a surface
# feature needs about 0.2 to read at all, so the old default was not a young face, it was an empty one - AGE lowered the depth
# AND widened the crease, so the two effects multiplied the ratio down. A YOUNG FACE WITH READABLE DETAIL could not be expressed:
# AGE 0.45 gives wide soft creases and DETAIL 3.0 makes them deep enough to read. That combination is the point of this knob.
DETAIL = float(os.environ.get('MSC_DETAIL', '1.0'))  # 1.0 = the authored depth; independent of AGE. 2-3 = readable at low AGE
_a = AGE ** 1.4 * DETAIL; _soft = 1.0 + 1.2 * (1 - AGE)

def meso_regions():
    R = []; rng = np.random.RandomState(4)
    jit = lambda P: 0.25 * M.value_noise(P, 0.03, 9)
    # forehead lines: ridge pattern in the region frame, across = z, region is an anisotropic slab on the forehead
    R.append((Region(S(0, 0.075), EX, (0.052, 0.03, 0.026), 'cos'), A.ridge(0.0016 * _a, 0.0085, sharp=1.0 + 1.5 * AGE, axis=2, jitter=jit)))
    # glabella: two vertical frown creases between the brows
    for sx in (-0.007, 0.007):
        c = CurveRegion([S(sx, 0.052), S(sx * 1.2, 0.040), S(sx * 1.1, 0.034)], 0.009, up=(0, -1, 0), end_fade=0.3)
        R.append((c, A.fold(0.0022 * _a, 0.3, 0.0030 * _soft)))
    for sx in (-1, 1):
        # nasolabial fold from nose wing to mouth corner
        c = CurveRegion([S(sx * 0.022, -0.040), S(sx * 0.032, -0.052), S(sx * 0.034, -0.066)], 0.016, up=(0, 0, 1) if sx > 0 else (0, 0, -1), end_fade=0.2)
        R.append((c, A.fold(0.0050 * _a, 0.5, 0.0045 * _soft)))
        # crow's feet: fan of short creases at the eye corner
        for ang in (-0.5, -0.2, 0.1, 0.4):
            a = np.array([sx * 0.052, 0, 0.018]); ca, sa = np.cos(ang), np.sin(ang)
            d = np.array([sx * ca, 0, sa]); p0 = S(*(a + d * 0.004)[[0, 2]]); p1 = S(*(a + d * 0.020)[[0, 2]])
            c = CurveRegion([p0, p1], 0.0045, up=(0, 0, 1), end_fade=0.3)
            R.append((c, A.fold(0.0011 * _a, 0.2, 0.0016 * _soft)))
        # lower lid bag and under-eye crease
        c = CurveRegion([S(sx * 0.020, 0.002), S(sx * 0.031, -0.002), S(sx * 0.046, 0.003)], 0.010, up=(0, 0, 1), end_fade=0.25)
        R.append((c, A.fold(0.0020 * _a, 0.6, 0.0032 * _soft)))
        # upper lid fold above eye
        # upper lid crease: starts above the margin, arcs up and out over the lid, and dies into the orbital rim about
        # 5 mm past the outer canthus. It used to run from x 18 to x 46 mm at z 30-39 mm, which is above the lid and
        # straight out onto the cheek, and that is what read as a scar in every frame.
        c = CurveRegion([S(sx * 0.019, 0.0305), S(sx * 0.030, 0.0355), S(sx * 0.043, 0.0325), S(sx * 0.049, 0.0265)],
                        0.007, up=(0, 0, -1), end_fade=0.35)
        R.append((c, A.fold(0.0018 * _a, 0.5, 0.0026 * _soft)))
        # lip lines on both lips, vertical ridges
    R.append((Region(S(0, -0.056), EX, (0.020, 0.02, 0.013), 'cos'), A.ridge(0.0003 * _a, 0.0045, sharp=1.2, axis=0)))
    # mouth corners: marionette lines
    for sx in (-1, 1):
        c = CurveRegion([S(sx * 0.026, -0.066), S(sx * 0.027, -0.077), S(sx * 0.022, -0.088)], 0.010, up=(0, 0, 1) if sx > 0 else (0, 0, -1), end_fade=0.2)
        R.append((c, A.fold(0.0025 * _a, 0.4, 0.0030 * _soft)))
    return R

def PORE_AREA(P):
    """pores only where skin is oily and thick-pored: nose and the crease beside it. Cheeks, chin, jaw, lids and forehead are smooth skin: no micro layer there."""
    d = np.sqrt(((P[:, 0]) / 0.024) ** 2 + ((P[:, 1] + 0.094) / 0.034) ** 2 + ((P[:, 2] + 0.016) / 0.032) ** 2)
    return np.clip(1.0 - d, 0, 1) ** 0.5 * (P[:, 1] < -0.06)

def make(layers=('macro', 'meso', 'micro'), h_coarse=0.012, ppf=3.0, pore=0.00035):
    V, F = _HV, _HF
    Ls = []
    mreg = meso_regions()
    def meso_apply(V_, N_, F_):
        return A.deform(V_, F_, mreg, mode='add')
    def meso_act(P):
        w = np.zeros(len(P))
        for R, _ in mreg: w = np.maximum(w, (R.weight(P) > 1e-3) * 1.0)
        return w
    def micro_apply(V_, N_, F_):
        import relief1
        P2, d, info = relief1.relief(V_, N_, feature=0.0025, amplitude=pore, spacing=0.00067, ridged=0.5, seed=3, mask=PORE_AREA)
        micro_apply.info = info
        return P2
    # activity: macro features want ~8 mm, meso folds ~3 mm features, micro pores ~1.2 mm only on a mask
    if 'meso' in layers: Ls.append(M.Layer('meso', 'meso', meso_apply, meso_act, 0.0045))
    if 'micro' in layers: Ls.append(M.Layer('micro', 'micro', micro_apply, lambda P: (PORE_AREA(P) > 0.15) * 1.0, 0.0020))
    return M.build((V, F), Ls, h_coarse=h_coarse, ppf=ppf, max_tris=int(os.environ.get('MSC_MAX', '900000')), h_min=0.0012)

keep = tuple(os.environ.get('MSC_LAYERS', 'macro,meso,micro').split(','))
import hashlib, json
# THE KEY IS THIS SCENE'S OWN INPUTS PLUS THE CODE STAMP, NOT A HAND-KEPT LIST OF CORE MODULES. The list here named five files
# (skin_face.py, head_masses.py, aniso1.py, multiscale1.py, mass1.py) and every other core module that touches this head -
# relief1, eyes, and anything upstream of them - was outside it, so an edit to any of those reloaded the previous mesh and said
# nothing. core/scenecache.code_stamp() hashes EVERY core/*.py plus the commit and the boolean's repair flag; a hand-kept list
# of dependencies is a list of the dependencies someone remembered.
import scenecache as _SC
_k = hashlib.md5((str(AGE) + str(DETAIL) + HM.CRANIUM + str(HM.ASYM) + str(HM.EARF) + str(sorted(HM.NOSE_OFF)) + str(sorted(HM.HEAD_OFF))).encode() + b''.join(open(os.path.join(ROOT, p), 'rb').read() for p in ('scenes/skin_face.py', 'scenes/head_masses.py'))
                 + repr(sorted((a, b) for a, b in _SC.code_stamp().items() if a != 'nfiles')).encode() + ','.join(keep).encode()).hexdigest()[:10]
_cf = '/tmp/skinface_%s.npz' % _k
if os.path.exists(_cf):
    _d = np.load(_cf, allow_pickle=True)
    class R: V, F, stats = _d['V'], _d['F'], _d['stats'].item()
else:
    R = make(keep); np.savez(_cf, V=R.V, F=R.F, stats=np.array(R.stats, dtype=object))
# PIXEL RULE, not a fixed spacing. A 0.5 mm cloud is denser than the frame needs at full face and far too sparse at 2x;
# the renderer resamples a part that carries faces at the projected pixel footprint (0.9 ss px), so splat spacing
# follows the camera by construction and the zoomed view gets the density it needs. Measured at 800x800 ss2, shadow on:
# 2x dark pixels 24196 -> 298 (shadow-off floor 1032), full face 631 -> 703, wall clock unchanged. Normals are derived
# from the faces by shade1._vertex_normals, so verts+faces is the whole contract here.
_P = dict(verts=R.V, faces=R.F, colors=(0.72, 0.60, 0.52), rough=0.55)
PARTS = [_P]
import eyes as _EY
from scipy.spatial import cKDTree as _KD
for _s in (1, -1):
    _EV, _EF, _EC = _EY.eyeball(HM.eye_center(_s), HM.EYE_R)
    _EP, _EN = M.sample_points(_EV, _EF, 0.0004)
    PARTS.append(dict(verts=_EP, normals=_EN, colors=_EC[_KD(_EV).query(_EP)[1]], spacing=0.0006, rough=0.15))
_c = lambda az, el=0.0, d=0.62: (d * np.sin(az) * np.cos(el), -d * np.cos(az) * np.cos(el), d * np.sin(el))
VIEW = os.environ.get('MSC_VIEW', 'front')
_az = dict(front=0.0, three=0.7, side=1.45, o_front=0.0, o_side=1.5708, o_back=3.1416, o_top=0.0)[VIEW]
if VIEW.startswith('o_'):   # near-orthographic: camera 4 m away, fov scaled so the head has the same scale in all four views (0.30 m across)
    _el = 1.5 if VIEW == 'o_top' else 0.0
    CAM = dict(pos=_c(_az, _el, 4.0), target=(0, -0.01, -0.02), fov=5.2)
else: CAM = dict(pos=_c(_az, 0.05), target=(0, -0.01, 0.0), fov=22)
LIGHTS = [dict(dir=(0.35, -0.7, 0.6), color=(1.0, 0.97, 0.92), intensity=1.0, shadow=True), dict(dir=(-0.6, -0.4, 0.2), color=(0.7, 0.7, 0.75), intensity=0.35, shadow=False)]; ENV = {}; EXPOSURE = 1.0
if __name__ == '__main__': print(R.stats); print(M.density_report(R.V, R.F))
