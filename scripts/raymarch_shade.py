import sys,numpy as np
from PIL import Image
f=sys.argv[1]; out=sys.argv[2]
d=np.load(f); hit=d['hit']; P=d['P']; N=d['N']; R=int(d['R'])
img=np.full((R*R,3),127.0/255)
L=[('p',np.array([0.1242,-0.2584,0.2129]),np.array([1.0,0.95,0.88]),1.0),
   ('p',np.array([-0.3372,-0.2991,0.0723]),np.array([0.72,0.80,1.00]),0.16),
   ('d',np.array([0.10,0.95,0.22]),np.array([1.00,0.96,0.92]),1.4),
   ('p',np.array([0.0000,-0.1621,-0.2586]),np.array([1.00,0.80,0.62]),0.30)]
col=np.array([0.72,0.66,0.62])
acc=np.full((len(P),3),0.10)   # ambient
for kind,v,c,inten in L:
    if kind=='p':
        Lv=v[None,:]-P; Lv/=np.maximum(np.linalg.norm(Lv,axis=1,keepdims=True),1e-9)
    else:
        Lv=np.tile(v/np.linalg.norm(v),(len(P),1))
    nd=np.clip((N*Lv).sum(1),0,1)
    acc+=nd[:,None]*(c*inten)[None,:]
rgb=col[None,:]*acc
rgb=1-np.exp(-rgb*1.6)
rgb=np.clip(rgb,0,1)**(1/2.2)
img[hit]=rgb
im=Image.fromarray((img.reshape(R,R,3)*255).astype(np.uint8))
im.save(out); print('saved',out,'hits',int(hit.sum()))
