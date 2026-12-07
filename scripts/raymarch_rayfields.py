import numpy as np, time
boxes=np.load('/tmp/field_boxes.npy'); n=len(boxes)
az,el,d=0.0,0.05,0.62
pos=np.array([d*np.sin(az)*np.cos(el),-d*np.cos(az)*np.cos(el),d*np.sin(el)])
tgt=np.array([0.0,-0.01,0.0]); fov=np.deg2rad(22.0)
up=np.array([0.0,0.0,1.0]); fwd=(tgt-pos); fwd/=np.linalg.norm(fwd)
right=np.cross(fwd,up); right/=np.linalg.norm(right); up2=np.cross(right,fwd)
W=H=800; px=np.tan(fov/2)
u=(np.arange(W)+0.5)/W*2-1; v=(np.arange(H)+0.5)/H*2-1
U,V=np.meshgrid(u,v)
D=fwd[None,None,:]+px*(U[...,None]*right[None,None,:]+V[...,None]*up2[None,None,:])
D/=np.linalg.norm(D,axis=2,keepdims=True); D=D.reshape(-1,3).astype(np.float32)
np.save('/tmp/rays_D.npy',D); np.save('/tmp/rays_pos.npy',pos)
lo=boxes[:,:3].astype(np.float32); hi=boxes[:,3:].astype(np.float32)
inv=1.0/np.where(np.abs(D)<1e-12,np.float32(1e-12),D)
K=12; idx=np.zeros((len(D),K),dtype=np.int16); cnt=np.zeros(len(D),dtype=np.int16)
t0=time.time()
for c0 in range(0,len(D),8000):
    d0=D[c0:c0+8000]; i0=inv[c0:c0+8000]; m=len(d0)
    t1=(lo[None,:,:]-pos[None,None,:])*i0[:,None,:]; t2=(hi[None,:,:]-pos[None,None,:])*i0[:,None,:]
    tmin=np.minimum(t1,t2).max(2); tmax=np.maximum(t1,t2).min(2)
    hit=(tmax>np.maximum(tmin,0.0)); c=hit.sum(1); cnt[c0:c0+m]=c
    tm=np.where(hit,tmin,np.float32(1e9))
    k=min(K,int(c.max()) if len(c) else K)
    part=np.argpartition(tm,k-1,axis=1)[:,:k] if k<K else np.argsort(tm,axis=1)[:,:K]
    idx[c0:c0+m,:k]=part[:,:K].astype(np.int16)
print('ray->fields lists built in %.1f s'%(time.time()-t0))
print('cnt: median %d mean %.2f max %d ; rays with >%d fields: %d'%(np.median(cnt),cnt.mean(),cnt.max(),K,int((cnt>K).sum())))
np.savez('/tmp/ray_fields.npz',idx=idx,cnt=cnt)
