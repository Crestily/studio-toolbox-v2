#!/usr/bin/env python3
"""scripts/philtrum_profile.py: the surface between the subnasale and the top of the upper vermilion border.

The old philtrum measure took the most forward point in a window z -48..-37, which includes the upper lip
body, so it read the lip and reported a groove of 3.26 mm and then -0.28 mm on the same head. It was a
plausible number for the wrong quantity. This prints the actual surface: y (forward is negative) for each
z slice across x -6..6 mm, so whether two ridges exist is a thing you can see rather than a scalar.

usage: python3 scripts/philtrum_profile.py [--z0 -48] [--z1 -36]"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import numpy as np
import head_masses as HM

def surface(V, xq, zq, tol=1.2):
    x, y, z = V[:, 0] * 1e3, V[:, 1] * 1e3, V[:, 2] * 1e3
    m = (np.abs(x - xq) < tol) & (np.abs(z - zq) < tol) & (y < -60)
    return float(y[m].min()) if m.sum() > 2 else float('nan')

if __name__ == '__main__':
    z0 = float(sys.argv[sys.argv.index('--z0') + 1]) if '--z0' in sys.argv else -48.0
    z1 = float(sys.argv[sys.argv.index('--z1') + 1]) if '--z1' in sys.argv else -36.0
    V, _ = HM.head()
    xs = np.arange(-6.0, 6.5, 1.0)
    print('surface y (mm, forward negative)  rows z, columns x')
    print('   z  ' + ''.join('%7.1f' % v for v in xs))
    for zq in np.arange(z0, z1 + 0.1, 1.0):
        print('%6.1f ' % zq + ''.join('%7.2f' % surface(V, xq, zq) for xq in xs))
