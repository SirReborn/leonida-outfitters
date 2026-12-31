"""reader for a single still model (.zdr) of the game: the same as Z of zdd.py, with one drawable at 0"""
from zdd import Z
class R(Z):
    def find(s):
        class D(dict): pass
        s.drawables=[0]; s.geos=[]
        for lod in range(4):
            l=s.p(0x50+8*lod)
            if l is None: continue
            ma=s.p(l)
            for mi in range(s.u16(l+8)):
                m=s.p(ma+8*mi); ga=s.p(m+8); sh=s.p(m+0x20)
                for gi in range(s.u16(m+0x36)):
                    g=s.p(ga+8*gi); vb=s.p(g+8); s.geos.append(dict(d=0,dr=0,lod=lod,m=m,mi=mi,g=g,shader=s.u16(sh+2*gi) if sh else 0,vb=vb,vd=s.p(vb+0x18),decl=s.p(vb+0x40)))
def pics(z):
    "per shader: {parameter: picture name}"
    g=z.p(0x10); a=z.p(g+0x10); out=[]
    for i in range(z.u16(g+0x18)):
        s=z.p(a+8*i); t=z.p(s+0x20); tx=z.p(s+0x10); T={}
        for k in range(z.d[t+1]):
            h,w=z.u32(t+8+8*k),z.u32(t+12+8*k); o=z.p(tx+8*(w>>2)) if tx else None; q=z.p(o+0x30) if o else None; T['%08X'%h]=('%016x'%z.u64(q+8),'%08x'%z.u32(q-8)) if q else None
        out.append(('%08X'%z.u32(s),T))
    return out
