import os,sys,time,numpy as np,importlib.util
ROOT='/downloads/stv2'; sys.path[:0]=[ROOT+'/core',ROOT+'/scenes',ROOT]
import mass1
CAP={}
def fake(fields,radii,**k):
    CAP['J']=list(zip(fields,radii)); return np.zeros((4,3)),np.array([[0,1,2],[0,1,3],[0,2,3],[1,2,3]])
mass1.fillet_fuse=fake
os.environ['MSC_LIDCREASE']='0'; os.environ['MSC_LIDROLL']='0'
spec=importlib.util.spec_from_file_location('hm',ROOT+'/scenes/head_masses.py')
HM=importlib.util.module_from_spec(spec); spec.loader.exec_module(HM); HM._head(0.0017,True)
Fs=[f for f,_ in CAP['J']]; n=len(Fs)
print('fields %d'%n, flush=True)
lo=np.array([-0.17,-0.18,-0.17]); hi=np.array([0.17,0.18,0.17]); G=44
gx=np.linspace(lo[0],hi[0],G); gy=np.linspace(lo[1],hi[1],G); gz=np.linspace(lo[2],hi[2],G)
X,Y,Z=np.meshgrid(gx,gy,gz,indexing='ij'); P=np.stack([X.ravel(),Y.ravel(),Z.ravel()],1)
cell=np.array([gx[1]-gx[0],gy[1]-gy[0],gz[1]-gz[0]])
t=time.time(); boxes=np.zeros((n,6))
for i,f in enumerate(Fs):
    v=f(P); m=v<0
    if not m.any(): boxes[i]=np.r_[P[0],P[0]]; continue
    q=P[m]; boxes[i]=np.r_[q.min(0),q.max(0)]
boxes[:, :3]-=cell; boxes[:, 3:]+=cell
print('bounding boxes for %d fields in %.1f s (grid %d^3, cell %.1f mm)'%(n,time.time()-t,G,cell[0]*1e3), flush=True)
np.save('/tmp/field_boxes.npy',boxes)
sz=(boxes[:,3:]-boxes[:,:3])*1e3
print('box sizes mm: median %s, max %s'%(np.round(np.median(sz,0),1),np.round(sz.max(0),1)))
# camera and rays, same as scenes/skin_face.py front view
az,el,d=0.0,0.05,0.62
pos=np.array([d*np.sin(az)*np.cos(el),-d*np.cos(az)*np.cos(el),d*np.sin(el)])
tgt=np.array([0.0,-0.01,0.0]); fov=np.deg2rad(22.0)
up=np.array([0.0,0.0,1.0]); fwd=(tgt-pos); fwd/=np.linalg.norm(fwd)
right=np.cross(fwd,up); right/=np.linalg.norm(right); up2=np.cross(right,fwd)
W=H=800; px=np.tan(fov/2)
u=(np.arange(W)+0.5)/W*2-1; v=(np.arange(H)+0.5)/H*2-1
U,V=np.meshgrid(u,v)
D=fwd[None,None,:]+px*(U[...,None]*right[None,None,:]+V[...,None]*up2[None,None,:])
D/=np.linalg.norm(D,axis=2,keepdims=True)
D=D.reshape(-1,3); print('rays %d'%len(D),flush=True)
# slab test in chunks
t=time.time(); cnt=np.zeros(len(D),dtype=np.int32); best=np.full(len(D),1e9)
inv=1.0/np.where(np.abs(D)<1e-12,1e-12,D)
for c0 in range(0,len(D),20000):
    d0=D[c0:c0+20000]; i0=inv[c0:c0+20000]
    t1=(boxes[None,:,:3]-pos[None,None,:])*i0[:,None,:]
    t2=(boxes[None,:,3:]-pos[None,None,:])*i0[:,None,:]
    tmin=np.minimum(t1,t2).max(2); tmax=np.maximum(t1,t2).min(2)
    hit=(tmax>np.maximum(tmin,0.0))
    cnt[c0:c0+20000]=hit.sum(1)
print('slab tests for %d rays x %d boxes in %.1f s'%(len(D),n,time.time()-t))
print('fields a ray can reach: median %d  mean %.1f  p10 %d  p90 %d  p99 %d  max %d'%(np.median(cnt),cnt.mean(),np.percentile(cnt,10),np.percentile(cnt,90),np.percentile(cnt,99),cnt.max()))
fg=cnt>0
print('rays that hit any box: %d of %d (%.1f%%)'%(fg.sum(),len(cnt),100*fg.mean()))
np.save('/tmp/ray_fieldcount.npy',cnt)
