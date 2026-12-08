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
PATH = [(30.0, -66.0), (32.0, -62.0), (36.5, -54.0), (41.5, -40.0), (45.0, -32.0), (48.5, -28.0),
        (52.0, -20.0), (54.0, -16.0), (55.5, -10.0), (55.5, -2.0), (54.5, 4.0), (56.0, 14.0), (58.0, 22.0)]

# THE FRONT OF EACH SECTION IS THE SHIPPED SURFACE'S OWN y AT THAT STATION, measured on m31 with a 2nd-percentile
# frontmost read in a 1.6 mm box. A constant here is what made c3 stand 5 mm proud of the face and then bulge another
# 3 to 4 mm forward through the fillet: the real surface along this line is -70 to -72 mm, not -76.5.
FRONT = [-79.92, -76.73, -72.11, -70.73, -71.43, -70.12, -71.33, -71.47, -71.31, -71.17, -72.13, -68.20, -66.35]

W_MM    = float(os.environ.get('MSC_CHEEK_SWEEP_W', '12'))                   # mm: half-width across the panel
D_MM    = float(os.environ.get('MSC_CHEEK_SWEEP_D', '12'))                   # mm: half-depth in y
TAPER   = float(os.environ.get('MSC_CHEEK_SWEEP_TAPER', '0.55'))             # section scale at each buried end


def sections(n=None, w=W_MM, d=D_MM, taper=TAPER):
    """[(centre xyz in m, radii xyz in m)] along the path, tapered toward both buried ends.

    ONE BODY PER STATION, whose profile turns back on itself inboard. c4 had a second body parked 1 mm behind the
    panel to bury the inner edge, and a 1 mm offset over 16 mm of width is a ledge: its front emerged 1 mm inside the
    panel and that ledge was the crease beside the nose. Here the section itself marches inboard and BACK, 8 mm then
    16 mm, going 2 mm then 5.5 mm deeper each step, so the join between the steps lies behind the panel's own front
    surface by more than the fillet radius and there is no edge to see. It ends under the nose and the ala because
    the profile takes it there, not because a second body is parked there.
    """
    P = np.array(PATH, float)
    if n and n != len(P):
        s0 = np.linspace(0, 1, len(P))
        t = np.linspace(0, 1, n)
        P = np.stack([np.interp(t, s0, P[:, 0]), np.interp(t, s0, P[:, 1])], 1)
        F = np.interp(t, s0, np.array(FRONT, float))
    else:
        F = np.array(FRONT, float)
    out = []
    for i, (x, z) in enumerate(P):
        u = i / max(len(P) - 1, 1)
        k = 1.0
        if u < 0.10: k = taper + (1 - taper) * (u / 0.10)
        elif u > 0.90: k = taper + (1 - taper) * ((1 - u) / 0.10)
        ww, dd = w * k / 1000.0, d * k / 1000.0
        out.append(((x / 1000.0, F[i] / 1000.0 + dd, z / 1000.0), (ww, dd, ww)))
        for dx, dy, wr in ((8.0, 2.0, 9.0), (16.0, 5.5, 8.0)):
            out.append((((x - dx) / 1000.0, (F[i] + dy) / 1000.0 + dd, z / 1000.0),
                        (wr * k / 1000.0, dd, wr * k / 1000.0)))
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
