#!/usr/bin/env python3
"""scripts/head_norms.py: the head's landmark widths measured on the mesh, against adult-male norms.

Every number is measured on the meshed surface, not read off a parameter, because a parameter can be
right while the fusion moves the surface. Landmark bands are filtered so that one landmark cannot be
measured through another: the ears sit at x = +-79 mm over z = -14..+28 mm, so every width below
z = +35 mm is taken from points in FRONT of the ear (y < -20 mm) or it measures the ear.

Targets (adult male):
  head breadth, maximum (biparietal)   152 +- 6 mm   facebase.org facial norms, males 21-25: 153.2
  bizygomatic breadth                  142.6 +- 6.2  ANSUR II n=6068, males (Bowes, citing ANSUR II)
  bigonial breadth                     105 +- 8 mm   ANSUR II; Japanese 18-25: 96.1. The band is the population
                                                    spread, not a tighter number: a band under the spread fails a normal head.
  temple width (above the zygomatic)   <= bizygomatic: the temporal fossa is a hollow, not a bulge
  nose breadth                         36 +- 2 mm    adult male 34-38
  nose breadth / IPD                   0.58 +- 0.04  (IPD 62-64 mm)
Exit code 1 when any band is missed, so a change that makes a measurement worse fails loudly.
usage: python3 scripts/head_norms.py [--json]"""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import numpy as np
import head_masses as HM

def measure(V=None):
    if V is None: V, _ = HM.head()
    x, y, z = V[:, 0] * 1e3, V[:, 1] * 1e3, V[:, 2] * 1e3          # mm
    def width(m):
        if not m.any(): return float('nan')
        return float(x[m].max() - x[m].min())
    r = {}
    r['head_breadth'] = width(z > 35)                                            # biparietal, above the ears
    r['temple'] = width((z > 5) & (z < 30) & (y < -20))                           # in front of the ear
    r['bizygomatic'] = width((z > -30) & (z < -5) & (y < -20))
    r['bigonial'] = width((z > -75) & (z < -55) & (y < -10))
    r['nose_breadth'] = width((z > -40) & (z < -24) & (y < -95))
    # mouth width: corner to corner. The corner is the small hollow where the lip turns into the cheek, so it is
    # found as the first local MINIMUM of forwardness along the mouth line past x 12 mm, not as the widest point of
    # the muzzle. The old line was width((z>-62)&(z<-50)&(y<-75)), which measured the muzzle at 79 mm: a plausible
    # number for the wrong quantity, because at that z the cheek is forward of y -75 too.
    lip = (np.abs(z + 56.2) < 1.0) & (y < -70)      # z -56.2 mm is the mouth slit's own height in head_masses
    prof = []
    for xx in np.arange(0.0, 34.0, 1.0):
        m = lip & (np.abs(np.abs(x) - xx) < 0.6)
        if m.sum() > 1: prof.append((xx, float(-y[m].min())))
    # The corner is where the lip's surface turns fastest into the cheek: the maximum |d(forward)/dx| along the
    # mouth line past x 12 mm. A local minimum of forwardness cannot be the corner on this head, because the cheek
    # keeps receding all the way out, so there is no hollow to find - the bend is the only landmark the mesh has.
    corner = float('nan')
    if len(prof) > 4:
        xs = np.array([p[0] for p in prof]); fs = np.array([p[1] for p in prof])
        sl = np.abs(np.diff(fs) / np.diff(xs))
        ok = (xs[:-1] >= 12.0)
        if ok.any():
            idx = np.flatnonzero(ok)[int(np.argmax(sl[ok]))]
            corner = float(0.5 * (xs[idx] + xs[idx + 1]))
    r['mouth_width'] = 2.0 * corner
    r['crown_chin'] = float(z.max() - z[(y < -55) & (z > -150)].min())
    r['crown_z'] = float(z.max())
    ec = [HM.eye_center(1), HM.eye_center(-1)]
    r['ipd'] = float((ec[0][0] - ec[1][0]) * 1e3)
    r['nose_over_ipd'] = r['nose_breadth'] / r['ipd']
    r['mouth_over_nose'] = r['mouth_width'] / r['nose_breadth']      # corner to corner, over alar breadth
    return r

# WHICH BANDS ARE PUBLISHED NORMS AND WHICH ARE MY PREFERENCES. A preference is allowed, but it has to say so,
# because a preference dressed as a norm is how a check starts enforcing taste.
#   head_breadth   152 +- 6      NORM     facebase.org, males 21-25 mean 153.2, SD 5.5
#   bizygomatic    142.6 +- 6.2  NORM     ANSUR II, n 6068 (Bowes)
#   bigonial       105 +- 8      NORM     ANSUR II; Japanese 18-25 mean 96.1
#   nose_breadth   34-38         NORM     adult male range, not a mean +- SD
#   nose_over_ipd  0.54-0.62     PREFERENCE  derived from the two norms above, no published band
#   crown_chin     205-232       PREFERENCE  derived from this head's own history, not a norm
#   mouth_over_nose 1.4-1.6      PREFERENCE  mouth width / nose breadth. Not a published band: real faces run about
#                                          1.4-1.6 (mouth ~50 mm, nose ~35 mm), so this is a plausibility band, not a norm.
#   temple <= bizygomatic        RULE     anatomy, not a measured band: the temporal fossa is a hollow
BANDS = [('head_breadth', 146, 158, 'mm'), ('bizygomatic', 136.4, 148.8, 'mm'), ('bigonial', 97, 113, 'mm'),
         ('nose_breadth', 34, 38, 'mm'), ('nose_over_ipd', 0.54, 0.62, ''), ('crown_chin', 205, 232, 'mm'),
         ('mouth_over_nose', 1.4, 1.6, '')]

def report(r):
    rows, bad = [], []
    for k, lo, hi, unit in BANDS:
        v = r[k]; ok = (lo <= v <= hi); rows.append((k, v, f'{lo}-{hi}', 'PASS' if ok else 'FAIL'))
        if not ok: bad.append(k)
    rel = [('temple <= bizygomatic', r['temple'], r['bizygomatic'], r['temple'] <= r['bizygomatic']),
           ('head_breadth >= bizygomatic + 4', r['head_breadth'], r['bizygomatic'] + 4, r['head_breadth'] >= r['bizygomatic'] + 4)]
    for name, a, b, ok in rel:
        rows.append((name, a, f'<= {b:.1f}' if 'temple' in name else f'>= {b:.1f}', 'PASS' if ok else 'FAIL'))
        if not ok: bad.append(name)
    return rows, bad

if __name__ == '__main__':
    r = measure()
    rows, bad = report(r)
    if '--json' in sys.argv:
        print(json.dumps(dict(measured=r, failed=bad), indent=1)); sys.exit(1 if bad else 0)
    print('%-32s %10s  %14s  %s' % ('measure', 'value', 'band', 'verdict'))
    for k, v, band, verdict in rows: print('%-32s %10.2f  %14s  %s' % (k, v, band, verdict))
    print('\nFAILED: ' + (', '.join(bad) if bad else 'none'))
    sys.exit(1 if bad else 0)
