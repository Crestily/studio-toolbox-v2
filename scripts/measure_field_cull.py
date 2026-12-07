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
J=CAP['J']; Fs=[f for f,_ in J]; Rs=[r for _,r in J]
import skin1
rng=np.random.default_rng(0); Q=rng.uniform(-0.15,0.15,(100000,3))
def U(F_,R_,Q):
    out=F_[0](Q)
    for f,r in zip(F_[1:],R_[1:]): out=skin1.fillet_union(out,f(Q),r)
    return out
for k in (1,5,20,100,451):
    t=time.time(); U(Fs[:k],Rs[:k],Q); dt=time.time()-t
    print('%3d fields: %.3f s for 100k points -> %.0f evals/s ; 800x800 at 32 steps = %.0f s'%(k,dt,100000/dt,640000*32/(100000/dt)))
