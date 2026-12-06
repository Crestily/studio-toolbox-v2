#!/usr/bin/env python3
"""scripts/ao_depth_check.py: does the ambient occlusion step to black at a depth?

The svge rig's fault, in one sentence: a horizon test whose reference plane passes through the sample
point cannot see a concavity, so occlusion grows with the sample's own depth and clips to zero at a
fixed depth. A correct AO darkens a groove in proportion to its depth and its width, and never clips.
So: render the same plate with grooves of increasing depth, and report the luminance in the groove
band against the flat plate. A monotone, unclipped sequence is the pass; a flat one in depth, or a
step to black, is the fault. usage: python3 scripts/ao_depth_check.py"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core']
import numpy as np, shade1

def plate(a, w=0.0036, W=420, H=300):
    x, y = np.meshgrid(np.arange(-0.075, 0.075, 0.0005), np.arange(-0.040, 0.040, 0.0005))
    z = -a * np.exp(-(y / w) ** 2)
    dzdy = a * (2 * y / w ** 2) * np.exp(-(y / w) ** 2)
    P = np.stack([x.ravel(), y.ravel(), z.ravel()], 1)
    N = np.stack([np.zeros(P.shape[0]), -dzdy.ravel(), np.ones(P.shape[0])], 1); N /= np.linalg.norm(N, axis=1)[:, None]
    C = np.tile([0.72, 0.66, 0.60], (len(P), 1))
    part = dict(verts=P, normals=N, colors=C, spacing=0.0005, rough=0.6)
    cam = dict(pos=(0.0, -0.30, 0.22), target=(0, 0, 0), fov=22)
    lights = [dict(dir=(0.3, -0.7, 0.65), color=(1.0, 0.97, 0.92), intensity=1.0, shadow=True),
              dict(dir=(-0.6, -0.4, 0.2), color=(0.7, 0.7, 0.75), intensity=0.35, shadow=False)]
    lin, hit = shade1.render_parts([part], cam, W, H, ss=2, lights=lights, return_linear=True)
    return shade1.tonemap(lin)[..., :3].mean(2), hit

def band(img, hit, w=0.0036):
    h, W = img.shape
    rows = np.where(hit.mean(1) > 0.5)[0]
    c = int(rows.mean()); r = max(2, int(round(0.35 * w / 0.075 * W)))
    return img[c - r:c + r + 1][hit[c - r:c + r + 1]].mean()

if __name__ == '__main__':
    base, hb = plate(0.0)
    b = band(base, hb)
    print('flat plate reference: %.1f levels' % (255 * b))
    for a in (0.09, 0.18, 0.36, 0.72, 1.44):
        im, hh = plate(a / 1000.0)
        v = band(im, hh)
        print('  groove a %5.2f mm   band %.1f levels   drop %6.1f' % (a, 255 * v, 255 * (b - v)))
