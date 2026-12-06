#!/usr/bin/env python3
"""scripts/eye_gap.py: does the lid's aperture rim sit inside the eyeball's silhouette, all the way round?

The eyeball is a separate solid (scenes/eyes.py, radius head_masses.EYE_R). Nothing joins it to the lid, so whether
it reads as a ball in a socket or a marble on a face is decided by one thing: seen from the front, is the opening in
the lid narrower than the ball behind it? If it is wider anywhere, the camera sees past the ball's edge into the
socket and the eye floats.

For each azimuth around the eye axis this finds the aperture rim (the innermost lid surface in front of the ball's
equator) and compares its radius with the ball's silhouette radius at that height. Negative = rim inside the ball's
silhouette (good, lid covers the ball). Positive = a gap you can see through.

An earlier version of this file measured the nearest head surface to the globe centre. That is the wrong quantity:
the head is a solid and the ball sits inside it, so the cheek and the socket floor are always "inside the ball" and
the number meant nothing.

usage: python3 scripts/eye_gap.py [--side 1] [--bins 16]"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import numpy as np
import head_masses as HM

def rim_profile(side=1, bins=16, rmax=0.030):
    V, _ = HM.head()
    c = np.asarray(HM.eye_center(side), float); R = HM.EYE_R
    x = V[:, 0] * side - c[0] * side
    y = V[:, 1] - c[1]
    z = V[:, 2] - c[2]
    lid = (y < -0.003) & (np.hypot(x, z) < rmax)          # in front of the ball's equator: the lid
    rho = np.hypot(x[lid], z[lid])
    phi = np.degrees(np.arctan2(z[lid], x[lid]))
    yy = y[lid]
    rows = []
    for k in range(bins):
        lo = -180 + 360 * k / bins; hi = lo + 360 / bins
        m = (phi >= lo) & (phi < hi)
        if m.sum() < 5:
            rows.append((0.5 * (lo + hi), float('nan'), float('nan'), 0)); continue
        rim = rho[m].min()
        # the ball's silhouette at the rim's height: the rim sits at depth yy, so the ball's radius there is
        j = np.argmin(rho[m])
        ball = np.sqrt(max(R * R - yy[m][j] ** 2, 0.0))
        rows.append((0.5 * (lo + hi), rim * 1e3, (rim - ball) * 1e3, int(m.sum())))
    return rows, R

if __name__ == '__main__':
    side = int(sys.argv[sys.argv.index('--side') + 1]) if '--side' in sys.argv else 1
    bins = int(sys.argv[sys.argv.index('--bins') + 1]) if '--bins' in sys.argv else 16
    rows, R = rim_profile(side, bins)
    print('globe radius %.1f mm (diameter %.1f mm), side %+d' % (R * 1e3, 2 * R * 1e3, side))
    print('phi deg (0 = outer, 90 = up)   rim r mm   rim - ball mm   verts')
    for a, rim, d, n in rows:
        print('%8.0f %14.2f %14.2f %8d' % (a, rim, d, n))
    ds = [d for _, _, d, _ in rows if d == d]
    print('rim - ball: %.2f .. %.2f mm, widest gap at %+.0f deg' % (min(ds), max(ds), rows[int(np.argmax(ds))][0]))
