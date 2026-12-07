#!/usr/bin/env python3
"""scenes/cheek_field.py: the cheek panel as ONE SWEPT SURFACE along its own diagonal.

Why not an ellipsoid. The panel runs from x 36.5 mm at the jaw to x 56.5 mm at the outer eye corner, 60 mm of z
against 20 mm of x, and head_norms reads bigonial over z -75..-55. An ellipsoid centred on the panel has to narrow
toward its poles exactly where the gonial band is, so it either leaves the surface at its ends or it widens the jaw.
Built and measured: the solved set (rx 40, rz 50.3) widened bigonial from 100.3 to 105.4 and still left 1.5 to 3.6 mm
of blend-only surface at both ends of the line. No value of rx, ry, rz or fillet escapes that, because it is a
property of the shape and not of its parameters.

What this is. A chain of sections swept along the measured path, each section sized to the cheek and not to the
gonial band, with the path run PAST both ends of the visible panel so that both ends are buried: below inside the
mandible and above inside the zygomatic and temporal. A swept section does not narrow along its length, so it owns
the panel everywhere, and it has no end on the visible surface to close, which is the same rule the nose's wing
needed five builds to learn.

The path is the measured tangent-break line (/tmp/lineprof.py on n8), extended past both ends:
  (32,-62) (36.5,-54) (41.5,-40) (45,-32) (48.5,-28) (52,-20) (54,-16) (55.5,-10) (55.5,-2) (54.5,+4) (56,+14)
Front of the section sits at the panel's own y (-76.5 mm) so the mass owns the surface without moving it forward;
the centre is pushed back by the section's depth.
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
from mass1 import ellipsoid as E

# the measured diagonal, mm, extended past both ends of the visible panel
PATH = [(32.0, -62.0), (36.5, -54.0), (41.5, -40.0), (45.0, -32.0), (48.5, -28.0),
        (52.0, -20.0), (54.0, -16.0), (55.5, -10.0), (55.5, -2.0), (54.5, 4.0), (56.0, 14.0)]

FRONT_Y = float(os.environ.get('MSC_CHEEK_SWEEP_FRONT', '-76.5')) / 1000.0   # m: the panel's own front surface
W_MM    = float(os.environ.get('MSC_CHEEK_SWEEP_W', '13'))                   # mm: half-width across the panel
D_MM    = float(os.environ.get('MSC_CHEEK_SWEEP_D', '12'))                   # mm: half-depth in y
TAPER   = float(os.environ.get('MSC_CHEEK_SWEEP_TAPER', '0.55'))             # section scale at each buried end


def sections(n=None, w=W_MM, d=D_MM, taper=TAPER, front=FRONT_Y):
    """[(centre xyz in m, radii xyz in m)] along the path, tapered toward both buried ends."""
    P = np.array(PATH, float)
    if n and n != len(P):
        s = np.linspace(0, 1, len(P))
        t = np.linspace(0, 1, n)
        P = np.stack([np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])], 1)
    out = []
    for i, (x, z) in enumerate(P):
        u = i / max(len(P) - 1, 1)
        # taper only the last section at each end, so the visible panel keeps its full section
        k = 1.0
        if u < 0.10: k = taper + (1 - taper) * (u / 0.10)
        elif u > 0.90: k = taper + (1 - taper) * ((1 - u) / 0.10)
        ww, dd = w * k / 1000.0, d * k / 1000.0
        cy = front + dd
        out.append(((x / 1000.0, cy, z / 1000.0), (ww, dd, ww)))
    return out


def field(nx=0.0, **kw):
    S = sections(**kw)
    def f(P):
        out = None
        for c, r in S:
            v = E(c, r)(P)
            out = v if out is None else np.minimum(out, v)
        return out
    return f


if __name__ == '__main__':
    S = sections()
    print('sections %d  first %s  last %s' % (len(S), np.round(S[0][0], 4), np.round(S[-1][0], 4)))
    Q = np.zeros((3, 3))
    print('field at origin', field()(Q))
