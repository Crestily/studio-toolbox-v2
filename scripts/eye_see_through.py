#!/usr/bin/env python3
"""scripts/eye_see_through.py: how much of the aperture shows socket instead of eyeball.

The fissure is wider than the globe, so at the canthi the opening has to be filled with tissue (caruncle, plica,
the lids meeting). Where it is not filled, a ray from the camera passes the ball's edge and lands in the socket -
a dark patch. This counts those places and measures them in millimetres.

Method: over a grid in the image plane, a point is INSIDE THE APERTURE if no head surface exists within one mesh
cell (1.6 mm) of it in front of the ball's equator. If that point is also outside the ball's silhouette
(x^2 + z^2 > R^2) the camera sees past the ball into the socket: a see-through.

usage: python3 scripts/eye_see_through.py [--side 1] [--grid 0.5]"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import numpy as np
from scipy.spatial import cKDTree
import head_masses as HM

def run(side=1, grid=0.5):
    V, _ = HM.head()
    c = np.asarray(HM.eye_center(side), float); R = HM.EYE_R
    x = (V[:, 0] - c[0]) * side * 1e3; y = (V[:, 1] - c[1]) * 1e3; z = (V[:, 2] - c[2]) * 1e3   # millimetres
    front = y < -2.0
    tree = cKDTree(np.c_[x[front], z[front]])
    xs = np.arange(-17, 17.01, grid); zs = np.arange(-9, 9.01, grid)
    X, Z = np.meshgrid(xs, zs)
    pts = np.c_[X.ravel(), Z.ravel()]
    d, _ = tree.query(pts, k=1)
    aperture = d > 1.6      # one mesh cell at h1.6, in mm
    outside = (pts[:, 0] ** 2 + pts[:, 1] ** 2) > (R * 1e3) ** 2
    hole = aperture & outside
    n = int(hole.sum())
    if n == 0:
        print('see-through: none'); return
    hx = pts[hole, 0]; hz = pts[hole, 1]
    # group by contiguous x runs at the two worst rows
    print('see-through samples: %d of %d in the aperture (%.0f mm2)' % (n, int(aperture.sum()), n * grid * grid))
    print('x %.1f .. %.1f mm, z %.1f .. %.1f mm' % (hx.min(), hx.max(), hz.min(), hz.max()))
    for side_name, m in (('inner (x<0)', hx < 0), ('outer (x>0)', hx >= 0)):
        if m.sum() == 0: print('%s: none' % side_name); continue
        print('%s: %d samples, x %.1f..%.1f, z %.1f..%.1f, widest run %.1f mm'
              % (side_name, int(m.sum()), hx[m].min(), hx[m].max(), hz[m].min(), hz[m].max(),
                 (np.unique(hx[m]).size) * grid))

if __name__ == '__main__':
    side = int(sys.argv[sys.argv.index('--side') + 1]) if '--side' in sys.argv else 1
    run(side)
