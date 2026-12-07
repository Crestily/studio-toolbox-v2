"""A non-face object, built only from the four operators: proof that they compose.

A perforated slab (repeat + cut), mirrored (mirror), with a cord swept in front of it (sweep), welded with the same
rounded union a face uses (smooth_union). Nothing here knows what a face is, which is the point: the operators are
the product and the face is the exam.
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), ROOT]
import ops, mass1
import crease_field as CF

h = float(os.environ.get("OPS_H", "0.0006"))
# the slab: a superellipsoid, so it is a rounded box and not a sphere
slab = mass1.ellipsoid((0.0, 0.0, 0.0), (0.0300, 0.0200, 0.0105), power=4.0)
# one hole through it, then the lattice: repeat makes the grid, cut takes the material
hole = mass1.tube(np.array([[0.0, 0.0, -0.020], [0.0, 0.0, 0.020]]), 0.0032)
lattice = ops.repeat(hole, (0.0125, 0.0125, 0.10), count=(5, 3, 1), origin=(0.0, 0.0, 0.0))
holed = ops.cut(slab, lattice)
# mirror: build the +x half only and fold it
half = ops.cut(holed, ops.box((0.040, 0.0, 0.0), (0.030, 0.060, 0.060)))
body = ops.mirror_x(half)
# a cord swept along a path, welded to the body with the face's own rounded union
path = np.stack([np.linspace(-0.026, 0.026, 9), np.full(9, -0.0235), 0.012 * np.sin(np.linspace(0, 2 * np.pi, 9))], 1)
cord = ops.sweep(path, 0.0028)
whole = ops.smooth_union(body, cord, 0.0015)

V, F = mass1.fillet_fuse([whole], [0.0], h=h)
N = CF.mesh_normals(V, F)
PARTS = [dict(verts=V, normals=N, colors=(0.72, 0.68, 0.62), spacing=h * 0.8, rough=0.45, metal=0.0, emissive=0.0)]
CAM = dict(pos=(0.055, -0.135, 0.045), target=(0.0, 0.0, 0.0), fov=26)
LIGHTS = [
    dict(pos=(0.1242, -0.2584, 0.2129), ref=0.35, color=(1.00, 0.95, 0.88), intensity=1.0, shadow=True),
    dict(pos=(-0.3372, -0.2991, 0.0723), ref=0.45, color=(0.72, 0.80, 1.00), intensity=0.16, shadow=False),
    dict(dir=(0.10, 0.95, 0.22), color=(1.00, 0.96, 0.92), intensity=1.4, shadow=False),
]
ENV = {}
EXPOSURE = 1.0
if __name__ == '__main__':
    print('verts', len(V), 'faces', len(F))
