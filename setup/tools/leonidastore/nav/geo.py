"""Polygons of a cell in world metres + helpers."""
import struct,znv,math
import numpy as np
u=struct.unpack_from
def org(c): r=c.root.box; return (r[0],r[1],r[2]),(u('<f',c.head,0x60)[0],u('<f',c.head,0x64)[0],u('<f',c.head,0x68)[0])
def corners(c):
    o,e=org(c); V=np.array([u('<3H',v) for v in c.V],float).reshape(-1,3); return np.array(o)+V/65535*np.array(e)
class Po: pass
def polys(c):
    W=corners(c); I=[u('<H',i)[0] for i in c.I]; r=[]
    for k,b in enumerate(c.P):
        p=Po(); w=u('<I',b,4)[0]; p.k=k; p.n=w&15; p.s=w>>4; p.x=u('<I',b,8)[0]; p.box=u('<6h',b,12); p.f=u('<5I',b,24); p.i=I[p.s:p.s+p.n]; p.v=W[p.i] if p.n else np.zeros((0,3)); p.b=b; r.append(p)
    return r
def area(v):
    x,y=v[:,0]-v[0,0],v[:,1]-v[0,1]; return .5*float((x*np.roll(y,-1)-np.roll(x,-1)*y).sum())
