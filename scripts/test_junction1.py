#!/usr/bin/env python3
"""scripts/test_junction1.py: the junction operator against the case that motivated it, measured not eyeballed.

The five nose masses from scenes/head_masses.py (numbers copied verbatim: tip ball, two alae, two bridge wedges) are
fused twice - once the way the head fuses them today (mass1.fillet_fuse, exact rounded union, 7-12 mm) and once
through core/junction1.py at each continuity class - and each result is measured on the mesh by junction1.seam_report:
the angle the surface turns across each seam, and the width over which it turns it.

usage: python3 scripts/test_junction1.py [--h 0.0016] [--k 0.008] [--json]
"""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import numpy as np
import mass1, junction1 as J

def nose_masses(nx=0.0):
    """The five masses, in head_masses.py's own numbers."""
    E = mass1.ellipsoid
    return [E((nx, -0.0705, 0.002), (0.0075, 0.016, 0.018), (-12, 0, 0), power=3.2),      # upper bridge
            E((nx, -0.091, -0.012), (0.010, 0.016, 0.020), (-14, 0, 0), power=3.2),       # lower bridge
            E((nx, -0.099, -0.026), (0.0135, 0.014, 0.0125)),                             # tip ball
            E((nx + 0.0118, -0.094, -0.031), (0.0068, 0.0105, 0.0092), (0, 0, 15)),       # ala +
            E((nx - 0.0118, -0.094, -0.031), (0.0068, 0.0105, 0.0092), (0, 0, -15))]      # ala -
NAMES = ['upper bridge', 'lower bridge', 'tip ball', 'ala +', 'ala -']

def main():
    h = float(sys.argv[sys.argv.index('--h') + 1]) if '--h' in sys.argv else 0.0016
    k = float(sys.argv[sys.argv.index('--k') + 1]) if '--k' in sys.argv else 0.008
    F5 = nose_masses()
    rows = {}
    V, F = mass1.fillet_fuse(F5, [0, 0.012, 0.010, 0.007, 0.007], h=h)
    rows['today: fillet_fuse 7-12 mm'] = (V, F, J.seam_report(V, F, F5, band=0.6e-3))
    for order in (0, 1, 2):
        V, F = J.mesh(F5, k, order=order, h=h)
        rows['junction1 k=%.1f mm, G%d' % (k * 1e3, order)] = (V, F, J.seam_report(V, F, F5, band=0.6e-3))
    if '--json' in sys.argv:
        print(json.dumps({kk: dict(verts=len(v), faces=len(f), seams={'%s|%s' % (NAMES[a], NAMES[b]): r for (a, b), r in rep.items()})
                          for kk, (v, f, rep) in rows.items()}, indent=1)); return
    for kk, (v, f, rep) in rows.items():
        print('\n== %s   (%d verts, %d faces)' % (kk, len(v), len(f)))
        print('%-30s %6s %8s %8s %8s %9s %8s %8s' % ('seam', 'verts', 'max deg', 'p95 deg', 'med deg', 'width mm', 'kappa a', 'kappa b'))
        for (a, b), r in sorted(rep.items()):
            print('%-30s %6d %8s %8s %8s %9s %8s %8s   jump %s 1/mm' % (NAMES[a] + ' | ' + NAMES[b], r['n'], r.get('max_deg', '-'), r.get('p95_deg', '-'), r.get('median_deg', '-'), r.get('width_mm', '-'), r.get('kappa_a', '-'), r.get('kappa_b', '-'), r.get('kappa_jump', '-')))

if __name__ == '__main__':
    main()
