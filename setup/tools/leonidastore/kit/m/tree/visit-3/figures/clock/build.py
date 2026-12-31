"""python build.py -> models/lo_clock_hour.zdr, lo_clock_minute.zdr + stills.json: the two hands of the hall clock, each a model of its own with its pivot in the clock's middle.
Frame of both: pointing to 12 = +z, front = +y (into the hall), the pivot is 0. Turned to t degrees (clockwise as seen from the hall): quaternion (0, sin(-t/2), 0, cos(t/2)) in the building's frame, see site/sections/HALL/pieces.json. hands.json = the shapes (local, metres)."""
import sys,os,json; sys.dont_write_bytecode=True; H=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path.insert(0,H+'/../../shell'); os.chdir(H+'/../../shell')
import numpy as np, sections as X, geo, writem as W
from n64 import name64
INK='=1b1a19'; J=json.load(open(H+'/hands.json')); out=[]; os.makedirs(H+'/models',exist_ok=True)
for n in('lo_clock_hour','lo_clock_minute'):
    s=geo.Part('metal')
    for V,F,sm in J[n]:
        for P,N in X.meshbody(V,[list(f) for f in F],sm):
            b=len(s.p); fn=np.cross(np.subtract(P[1],P[0]),np.subtract(P[2],P[0])); a=int(np.argmax(abs(fn))); k=[i for i in range(3) if i!=a]
            for p,q in zip(P,N): s.p.append(tuple(map(float,p))); s.n.append(tuple(map(float,q))); s.uv.append((p[k[0]]/W.TILE['metal'],p[k[1]]/W.TILE['metal'])); s.c.append(INK)
            s.t.append((b,b+1,b+2))
    ix={}; m=[]      # equal corners once
    q=geo.Part('metal')
    for i in range(len(s.p)):
        k=(*np.round(s.p[i],6),*np.round(s.n[i],3),*np.round(s.uv[i],5))
        if k not in ix: ix[k]=len(q.p); q.p.append(s.p[i]); q.n.append(s.n[i]); q.uv.append(s.uv[i]); q.c.append(INK)
        m.append(ix[k])
    q.t=[tuple(m[i] for i in t) for t in s.t]; nt=len(q.t); P=np.array(q.p); PS,pal=W.fit([q]); j=W.write(n,PS,pal,f'{H}/models/{n}.zdr')
    out.append(dict(name=n,key64=f'{name64(n):016x}',box=j['box'],painted=[],pictures={'C8E8C282':W.MATS['metal']['pic']},bytes=os.path.getsize(f'{H}/models/{n}.zdr'),triangles=nt,points=len(P)))
json.dump(out,open(H+'/stills.json','w'),indent=0); print(out)
