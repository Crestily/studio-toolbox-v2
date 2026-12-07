#!/usr/bin/env python3
"""scripts/test_nose_maxilla_g2.py: the G2 test the line on the nose flank asked for.

The maxilla mass and the five nose masses as two field groups, fused the way the head fuses them (mass1.fillet_fuse) and
blended through junction1 at G2 over two widths, measured in the same band and by the same two statistics as the full
head: kappa either side of the flank and the jump, and the dihedral on the flank edges.

It is a SUB-ASSEMBLY, not the head: the numbers are not comparable with the head run, and the difference between the two
is itself the finding (see LOG_junction1.md)."""
import sys; sys.path[:0]=['core','scenes']
import numpy as np, mass1, junction1 as J
from mass1 import ellipsoid as E
mx = E((0,-0.038,-0.028),(0.044,0.046,0.044),(0,-10,0))
nose=[E((0,-0.0705,0.002),(0.0075,0.016,0.018),(-12,0,0),power=3.2),
      E((0,-0.091,-0.012),(0.010,0.016,0.020),(-14,0,0),power=3.2),
      E((0,-0.099,-0.026),(0.0135,0.014,0.0125)),
      E((0.0118,-0.094,-0.031),(0.0068,0.0105,0.0092),(0,0,15)),
      E((-0.0118,-0.094,-0.031),(0.0068,0.0105,0.0092),(0,0,-15))]
fields=[mx]+nose
def stats(V,F,lab):
    vn=J.vertex_normals(V,F); kap=J.vertex_curvature(V,F,vn)
    x,y,z=V[:,0]*1e3,V[:,1]*1e3,V[:,2]*1e3
    band=(z>-55)&(z<-15)&(y<-80); a=band&(np.abs(x)<16); b=band&(np.abs(x)>22)&(np.abs(x)<34)
    dh,key,f0,f1=J.dihedral_deg(V,F); em=V[key].mean(1)*1e3
    sel=(em[:,2]>-55)&(em[:,2]<-15)&(em[:,1]<-80)&(np.abs(em[:,0])>14)&(np.abs(em[:,0])<26)
    ka=np.median(kap[a]) if a.any() else float('nan'); kb=np.median(kap[b]) if b.any() else float('nan')
    print('%-22s verts %6d  kappa nose %.3f cheek %.3f jump %.3f  |  dihedral med %.2f p95 %.2f max %.1f (n %d)'
      % (lab,len(V),ka,kb,abs(ka-kb), np.median(dh[sel]) if sel.any() else float('nan'),
         np.percentile(dh[sel],95) if sel.any() else float('nan'), dh[sel].max() if sel.any() else float('nan'), sel.sum()))
V,F=mass1.fillet_fuse(fields,[0,0.030,0.012,0.010,0.007,0.007],h=0.0016); stats(V,F,'fillet_fuse (today)')
for k,o in ((0.020,2),(0.030,2)):
    V,F=J.mesh(fields,k,order=o,h=0.0016); stats(V,F,'junction1 G%d k=%dmm'%(o,int(k*1e3)))
