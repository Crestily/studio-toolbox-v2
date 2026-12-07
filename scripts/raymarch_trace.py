import os,sys,time,numpy as np,importlib.util
ROOT='/downloads/stv2'; sys.path[:0]=[ROOT+'/core',ROOT+'/scenes',ROOT]
import mass1, skin1
CAP={}
def fake(fields,radii,**k):
    CAP['J']=list(zip(fields,radii)); return np.zeros((4,3)),np.array([[0,1,2],[0,1,3],[0,2,3],[1,2,3]])
mass1.fillet_fuse=fake
os.environ['MSC_LIDCREASE']='0'; os.environ['MSC_LIDROLL']='0'
spec=importlib.util.spec_from_file_location('hm',ROOT+'/scenes/head_masses.py')
HM=importlib.util.module_from_spec(spec); spec.loader.exec_module(HM); HM._head(0.0017,True)
J=CAP['J']; Fs=[f for f,_ in J]; Rs=[r for _,r in J]; n=len(Fs)
boxes=np.load('/tmp/field_boxes.npy').astype(np.float64)
R_=int(os.environ.get('RES','800')); MAXSTEP=float(os.environ.get('MAXSTEP','0.003')); NSTEP=int(os.environ.get('NSTEP','200'))
FAC=float(os.environ.get('FAC','0.7')); EPS=float(os.environ.get('EPS','0.00015')); CREASE=os.environ.get('CREASE','0')=='1'
az,el,d=0.0,0.05,0.62
pos=np.array([d*np.sin(az)*np.cos(el),-d*np.cos(az)*np.cos(el),d*np.sin(el)])
tgt=np.array([0.0,-0.01,0.0]); fov=np.deg2rad(22.0)
up=np.array([0.0,0.0,1.0]); fwd=(tgt-pos); fwd/=np.linalg.norm(fwd)
right=np.cross(fwd,up); right/=np.linalg.norm(right); up2=np.cross(right,fwd)
u=(np.arange(R_)+0.5)/R_*2-1; v=(np.arange(R_)+0.5)/R_*2-1
U,V=np.meshgrid(u,v); px=np.tan(fov/2)
D=(fwd[None,None,:]+px*(U[...,None]*right[None,None,:]+V[...,None]*up2[None,None,:]))
D/=np.linalg.norm(D,axis=2,keepdims=True); D=D.reshape(-1,3); NR=len(D)
inv=1.0/np.where(np.abs(D)<1e-12,1e-12,D)
K=16; idx=np.zeros((NR,K),dtype=np.int32); cnt=np.zeros(NR,dtype=np.int32)
t_ent=np.full(NR,np.inf); t_ex=np.full(NR,-np.inf); t0=time.time()
for c0 in range(0,NR,8000):
    d0=D[c0:c0+8000]; i0=inv[c0:c0+8000]
    t1=(boxes[None,:,:3]-pos[None,None,:])*i0[:,None,:]; t2=(boxes[None,:,3:]-pos[None,None,:])*i0[:,None,:]
    tmin=np.minimum(t1,t2).max(2); tmax=np.maximum(t1,t2).min(2)
    hit=(tmax>np.maximum(tmin,0.0)); cnt[c0:c0+8000]=hit.sum(1)
    tm=np.where(hit,tmin,1e9); tx=np.where(hit,tmax,-1e9)
    kk=min(K,max(1,int(cnt[c0:c0+8000].max())))
    idx[c0:c0+8000,:kk]=np.argpartition(tm,kk-1,axis=1)[:,:kk]
    t_ent[c0:c0+8000]=np.where(cnt[c0:c0+8000]>0,tm.min(1),np.inf); t_ex[c0:c0+8000]=tx.max(1)
print('candidates %d rays %.1f s, fields/ray mean %.2f max %d, over-K %d'%(NR,time.time()-t0,cnt.mean(),cnt.max(),int((cnt>K).sum())),flush=True)
# crease as a FIELD term: 40 capsules along the lid loop, subtracted
CR=[]
if CREASE:
    for s in (1,-1):
        rim=HM.lid_loop(J,[r for _,r in J],s,off=0.0009)[0]
        rim=np.vstack([rim,rim[:1]])
        for a,b in zip(rim[:-1],rim[1:]): CR.append((a,b))
    print('crease: %d capsules in the field'%len(CR),flush=True)
def crease_d(P):
    if not CR: return np.full(len(P),1e3)
    dd=np.full(len(P),1e3)
    for a,b in CR:
        ab=b-a; l2=max(ab@ab,1e-18); tt=np.clip(((P-a)@ab)/l2,0,1)
        dd=np.minimum(dd,np.linalg.norm(P-(a+tt[:,None]*ab),axis=1))
    return dd-0.00045
rays_of=[np.nonzero((idx[:,:K]==j).any(1)&(cnt>0))[0] for j in range(n)]
def union_at(act,P,extra_crease=True):
    dd=np.full(len(act),np.inf)
    for j in range(n):
        a=rays_of[j]
        if len(a)==0: continue
        sub=np.searchsorted(act,a); ok=sub<len(act); sub=sub[ok]; a2=a[ok]
        ok2=act[sub]==a2; sub=sub[ok2]
        if len(sub)==0: continue
        v=Fs[j](P[sub])
        cur=dd[sub]; fin=np.isfinite(cur)
        dd[sub[fin]]=skin1.fillet_union(cur[fin],v[fin],Rs[j]); dd[sub[~fin]]=v[~fin]
    if extra_crease:
        dd=np.maximum(dd,-crease_d(P))
    return dd
# START OUTSIDE EVERY BOX. Starting at the first box entry put the first sample inside the solid for any ray whose
# entry plane was already inside a mass, and the bisection then reported the BOX PLANE as a surface: measured, that
# drew axis-aligned panels across the cheeks and the temples. 6 mm before the first entry is outside every box
# (the box margin is one grid cell, 7.9 mm).
t=np.where(np.isfinite(t_ent),np.maximum(t_ent-0.006,0.0),0.0); alive=cnt>0
hitmask=np.zeros(NR,bool); thit=np.zeros(NR); su=np.zeros(NR,np.int32)
dprev=np.full(NR,np.inf); tprev=t.copy()
t0=time.time()
for s_ in range(NSTEP):
    act=np.nonzero(alive)[0]
    if len(act)==0: break
    P=pos[None,:]+D[act]*t[act][:,None]
    dd=union_at(act,P)
    # A HIT IS A SIGN CHANGE, NOT A NEGATIVE SAMPLE. fillet_union is not an exact distance and a 3 mm max step
    # punches through thin masses: measured, that gave axis-aligned blocks of false surface. So the crossing between
    # the last positive sample and this one is BISECTED, and the reported point is the crossing.
    cross=(dprev[act]>0)&(dd<=0)
    cr=act[cross]
    if len(cr):
        lo=tprev[cr].copy(); hi=t[cr].copy()
        for _ in range(12):
            mid=0.5*(lo+hi)
            Q=pos[None,:]+D[cr]*mid[:,None]
            dm=union_at(cr,Q)
            inside=dm<=0
            hi=np.where(inside,mid,hi); lo=np.where(inside,lo,mid)
        thit[cr]=0.5*(lo+hi); hitmask[cr]=True
    dprev[act]=dd; tprev[act]=t[act]
    st=np.clip(dd*FAC,0.0002,MAXSTEP)
    t[act]=t[act]+st; su[act]+=1
    alive[act[(t[act]>t_ex[act]+1e-6)|cross]]=False
    if s_%4==3: print('  step %d: %.1f s, hits %d, alive %d'%(s_+1,time.time()-t0,hitmask.sum(),alive.sum()),flush=True)
print('march %.1f s; hits %d (%.1f%%); steps mean %.1f max %d; at cap %d'%(time.time()-t0,hitmask.sum(),100*hitmask.mean(),su[hitmask].mean() if hitmask.any() else 0,su.max(),int((su>=NSTEP).sum())),flush=True)
# normals by central differences on the same union
act=np.nonzero(hitmask)[0]; P=pos[None,:]+D[act]*thit[act][:,None]
h=1.5e-4; g=np.zeros((len(act),3)); t0=time.time()
for k in range(3):
    o=np.zeros(3); o[k]=h
    g[:,k]=union_at(act,P+o[None,:])-union_at(act,P-o[None,:])
nn=g/np.maximum(np.linalg.norm(g,axis=1,keepdims=True),1e-12)
print('normals %.1f s'%(time.time()-t0),flush=True)
np.savez('/tmp/trace_%d%s.npz'%(R_,'_crease' if CREASE else ''),thit=thit,hit=hitmask,P=P,N=nn,D=D,R=R_,pos=pos,steps=su)
