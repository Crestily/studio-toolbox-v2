import sys, numpy as np
d=np.load(sys.argv[1] if len(sys.argv)>1 else '/tmp/head_cache_df6842dc.npz'); V,F=d['V'],d['F']
fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fn/=np.maximum(np.linalg.norm(fn,axis=1,keepdims=True),1e-12)
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); E=np.sort(E,1)
fi=np.concatenate([np.arange(len(F))]*3)
key=E[:,0].astype(np.int64)*len(V)+E[:,1]; o=np.argsort(key); key=key[o]; fi=fi[o]
same=key[1:]==key[:-1]; k0=key[:-1][same]; f0=fi[:-1][same]; f1=fi[1:][same]
ang=np.degrees(np.arccos(np.clip((fn[f0]*fn[f1]).sum(1),-1,1)))
L=np.linalg.norm(V[k0//len(V)]-V[k0%len(V)],axis=1)*1e3
rate=ang/np.maximum(L,1e-9); v0=k0//len(V); v1=k0%len(V)
best=np.zeros(len(V)); np.maximum.at(best,v0,rate); np.maximum.at(best,v1,rate)
# regions in mm, (x range, y range, z range), front surface only
regs={
 'brow':      ((-0.030,0.030),(-0.090,-0.055),(0.022,0.042)),
 'cheek +1':  ((0.030,0.062),(-0.095,-0.060),(-0.020,0.010)),
 'nose':      ((-0.016,0.016),(-0.110,-0.075),(-0.040,0.010)),
 'upper lip': ((-0.020,0.020),(-0.105,-0.080),(-0.062,-0.048)),
 'chin':      ((-0.022,0.022),(-0.105,-0.080),(-0.090,-0.070)),
 'forehead':  ((-0.040,0.040),(-0.105,-0.075),(0.045,0.080)),
 'cranium':   ((-0.060,0.060),(-0.060,0.020),(0.060,0.110)),
 'temple +1': ((0.070,0.105),(-0.070,-0.030),(0.020,0.060)),
 'buccal +1': ((0.020,0.075),(-0.075,-0.005),(-0.070,-0.004)),   # the mass the ripple was applied to
}
print('region            verts   p50    p90    max   deg/mm')
for k,(xr,yr,zr) in regs.items():
    m=(V[:,0]>=xr[0])&(V[:,0]<=xr[1])&(V[:,1]>=yr[0])&(V[:,1]<=yr[1])&(V[:,2]>=zr[0])&(V[:,2]<=zr[1])&(best>0)
    if m.sum()<20: print('%-14s %6d   (too few)'%(k,m.sum())); continue
    r=best[m]
    print('%-14s %6d  %5.1f  %5.1f  %6.1f'%(k,m.sum(),np.percentile(r,50),np.percentile(r,90),r.max()))
print('')
print('whole head      %6d  %5.1f  %5.1f  %6.1f'%(len(V),*np.percentile(best[best>0],[50,90]),best.max()))
