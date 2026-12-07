import sys; sys.path[:0]=['core','scenes']
import numpy as np, head_masses as HM, junction1 as J
V,F=HM.head(); vn=J.vertex_normals(V,F); kap=J.vertex_curvature(V,F,vn)
x,y,z=V[:,0]*1e3,V[:,1]*1e3,V[:,2]*1e3
band=(z>-55)&(z<-15)&(y<-80); a=band&(np.abs(x)<16); b=band&(np.abs(x)>22)&(np.abs(x)<34)
dh,key,f0,f1=J.dihedral_deg(V,F); em=V[key].mean(1)*1e3
sel=(em[:,2]>-55)&(em[:,2]<-15)&(em[:,1]<-80)&(np.abs(em[:,0])>14)&(np.abs(em[:,0])<26)
print('HEAD without %-12s kappa jump %.3f 1/mm  dihedral med %5.2f p95 %6.2f max %6.1f'
      % (__import__('os').environ.get('MSC_HEAD_OFF','-'), abs(np.median(kap[a])-np.median(kap[b])), np.median(dh[sel]), np.percentile(dh[sel],95), dh[sel].max()))
