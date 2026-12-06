#!/usr/bin/env python3
"""THE EXCLUSION'S OWN TEST: a vertex-to-face index must agree with brute force on every vertex, in MEMBERSHIP.

WHAT IT COMPARES. A vertex-to-face CSR (flat face array sorted by vertex id, plus a start array) against
np.nonzero((F == v).any(1)) for every vertex of the mesh. It compares MEMBERSHIP, not counts - a count-level check passes
the bug this test exists for. The full comparison expands the CSR back into (vertex, face) pairs, builds the same pairs from
the face array, sorts both and compares them row by row, so it is exact on all 154,152 vertices and costs a sort, not a
per-vertex scan. Run alone it builds the symmetric head at h 1.60 through scenes/head_masses.py; the same function works on
any (V, F) pair, which is what the toolbox needs.

IT IS A PIN. Its verdicts are chk() calls, so core/pinrun.py counts them as they execute and scripts/pins.py can gate on the
file. It prints PASS/FAIL per check, the counts line, the pair that exposed the original bug, VERDICT, and ALL OK / FAIL.

WHY IT EXISTS. A reverse pass printed a 0.0000 mm minimum between two triangles that SHARE A VERTEX, because its one-ring
exclusion was built from a vertex-to-face lookup that used np.tile where np.repeat was needed: the face ids came out as
[0,1,2,...,N-1,0,1,...] against a flat vertex array laid out face by face, so every lookup returned the faces of an
unrelated part of the mesh. The counts agreed on all 154,152 vertices while the membership was wrong on every vertex tested,
so only a brute-force comparison could see it. The thin-wall number that came out of the broken exclusion was 0.9099 mm and
the correct one is 1.2223 mm. The same fault appeared a second time in scripts/sheet_min.py:19 (np.tile against a face-major
ravel), which is why the membership comparison here is full, not sampled.

WHAT IT NEEDS IN THE TREE. numpy, and scenes/head_masses.py plus core/ importable (sys.path gets core/ and scenes/). No data
files, no network, no arguments. usage: python3 scripts/check_face_csr.py [--cell 0.0016]
"""
import argparse, sys, time
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def csr(V, F):
    fl = F.ravel(); fo = np.repeat(np.arange(len(F)), 3); o = np.argsort(fl, kind='stable')
    fl = fl[o]; fo = fo[o]
    start = np.searchsorted(fl, np.arange(len(V) + 1))
    return fo, start


def pairs_from_csr(fo, start, nv):
    v = np.repeat(np.arange(nv), np.diff(start))
    return np.stack([v, fo[:len(v)]], 1)


def pairs_from_faces(F):
    return np.stack([F.ravel(), np.repeat(np.arange(len(F)), 3)], 1)


def lex(a):
    return a[np.lexsort((a[:, 1], a[:, 0]))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    a = ap.parse_args()
    t0 = time.time()
    V, F = H._head(a.cell, True)
    fo, start = csr(V, F)
    print('mesh %d verts / %d faces, cell %.4f m, built in %.1f s' % (len(V), len(F), a.cell, time.time() - t0))

    # 1. THE SPOT CHECKS, printed so a human can read the index against brute force at named vertices.
    bad = 0
    for v in (0, 1, 18936, 18905, 18935, 18975, 18976, len(V) - 1):
        got = set(fo[start[v]:start[v + 1]].tolist())
        want = set(np.nonzero((F == v).any(1))[0].tolist())
        if got != want:
            bad += 1
            print('vertex %d: CSR has %d faces, brute force has %d, missing %s, extra %s'
                  % (v, len(got), len(want), sorted(want - got)[:5], sorted(got - want)[:5]))
        else:
            print('vertex %d: %d faces, agrees' % (v, len(got)))
    chk('the CSR agrees with brute force in MEMBERSHIP at every spot-checked vertex', bad == 0,
        '%d of 8 disagree' % bad)

    # 2. EVERY VERTEX, in membership: the same (vertex, face) pairs, both ways, sorted and compared row by row.
    pc = lex(pairs_from_csr(fo, start, len(V)))
    pb = lex(pairs_from_faces(F))
    same = pc.shape == pb.shape and bool((pc == pb).all())
    first_bad = ''
    if not same:
        n = min(len(pc), len(pb))
        d = np.nonzero((pc[:n] != pb[:n]).any(1))[0]
        first_bad = ('%d CSR pairs vs %d face pairs, first disagreement at pair %d: CSR %s, faces %s'
                     % (len(pc), len(pb), d[0] if len(d) else n, pc[d[0]].tolist() if len(d) else '-',
                        pb[d[0]].tolist() if len(d) else '-'))
    chk('the CSR agrees with brute force in MEMBERSHIP on every vertex, pair by pair', same, first_bad)

    # 3. THE COUNTS, which are what agreed while the membership was wrong: kept as a check so the cheap line stays honest.
    counts_csr = np.diff(start)
    counts_brute = np.bincount(F.ravel(), minlength=len(V))
    diff = np.nonzero(counts_csr != counts_brute)[0]
    chk('the face counts agree on every vertex', len(diff) == 0,
        '%d of %d vertices disagree, first %s' % (len(diff), len(V), diff[:10].tolist()))

    # 4. THE PAIR THAT EXPOSED IT, named: two triangles that share a vertex must both be listed for that vertex.
    # THE PAIR USED TO BE HARDCODED AS FACES 5917 AND 308299, and those ids only exist while the mesh carries more than
    # 308,300 faces. The mesh is 303,680 faces now, so the pin raised IndexError on a valid mesh instead of reporting a
    # verdict: a pin whose constants are tied to the mesh size goes red when the mesh changes, which is the opposite of
    # what a pin is for. It went red on main at 3c671201 and stayed red, blocking the gate, and the mesh was fine the
    # whole time. The pair is found from the FACE ARRAY by brute force now, so the check keeps its subject - two
    # triangles that share a vertex must both be listed for that vertex - and loses the constant. The busiest vertex is
    # the harder case than any particular pair, and it is also the case the original np.tile fault broke worst.
    cnt = np.bincount(F.ravel(), minlength=len(V))
    v = int(np.argmax(cnt))
    fv = np.nonzero((F == v).any(1))[0]
    fa, fb = int(fv[0]), int(fv[-1])
    got = set(fo[start[v]:start[v + 1]].tolist())
    print('\nthe busiest vertex is %d, in %d faces; faces %d and %d are two of them' % (v, len(fv), fa, fb))
    print('the CSR says vertex %d is in %d faces and lists %d: %s, %d: %s'
          % (v, len(got), fa, fa in got, fb, fb in got))
    chk('every triangle that shares the busiest vertex is listed for it, both ways',
        got == set(fv.tolist()), 'vertex %d, %d faces in the CSR, %d in the face array' % (v, len(got), len(fv)))

    print('\nVERDICT: %s' % ('the index agrees with brute force' if ok else 'THE INDEX IS WRONG'))
    print('%s  (%.1f s)' % ('ALL OK' if ok else 'FAIL', time.time() - t0))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
