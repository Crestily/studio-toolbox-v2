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
print('fields in the union: %d'%len(Fs))
import skin1
def U(Q):
    out=Fs[0](Q)
    for f,r in zip(Fs[1:],Rs[1:]): out=skin1.fillet_union(out,f(Q),r)
    return out
rng=np.random.default_rng(0)
res={}
for N in (1000,10000,100000):
    Q=rng.uniform(-0.15,0.15,(N,3)); t=time.time(); U(Q); dt=time.time()-t
    res[N]=N/dt
    print('N %6d: %.3f s -> %.0f field evaluations/s'%(N,dt,N/dt))
rate=res[100000]
print('')
print('RAY MARCH AT 800 x 800 = 640,000 rays, on the same union:')
for steps in (32,64,128,256):
    evals=640000*steps
    print('   %3d steps/ray: %8.2f M evaluations -> %7.1f s  (%.1f min)'%(steps,evals/1e6,evals/rate,evals/rate/60))
# a crease carried IN the field: 40 capsules subtracted along the loop, one extra term
def crease_term(P,pts,rad=0.0012):
    d=np.full(len(P),1e3)
    for a,b in zip(pts[:-1],pts[1:]):
        ab=b-a; l2=max(ab@ab,1e-18)
        t=np.clip(((P-a)@ab)/l2,0,1)
        d=np.minimum(d,np.linalg.norm(P-(a+t[:,None]*ab),axis=1))
    return d-rad
t=np.linspace(0,2*np.pi,41); loop=np.stack([0.031+0.01278*np.cos(t),np.full(41,-0.0827),0.0205+0.00508*np.sin(t)],1)
Q=rng.uniform(-0.15,0.15,(100000,3))
t0=time.time(); U(Q); base=time.time()-t0
t0=time.time(); d=crease_term(Q,loop); tc=time.time()-t0
print('')
print('an analytic crease term (40 capsules, distance-to-curve) on 100,000 points: %.3f s, i.e. %.1f%% of one union evaluation (%.3f s)'%(tc,100*tc/base,base))
print('   field evaluations/s with the crease in the field: %.0f (vs %.0f without)'%(100000/(base+tc),100000/base))
