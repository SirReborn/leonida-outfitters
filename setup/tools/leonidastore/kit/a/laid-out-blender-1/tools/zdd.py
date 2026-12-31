# Reader and in-place point writer for a decoded GTA VI drawable dictionary (.zdd), numpy only.
# Layout: vicerpf docs/FORMAT.md, "Models" (MIT). Offline research tool; reads the user's own game files.
import numpy as np, struct
class Z:
    def __init__(s,path,virt): s.d=bytearray(open(path,'rb').read()); s.virt=virt; s.find()
    def u8(s,o): return s.d[o]
    def u16(s,o): return struct.unpack_from('<H',s.d,o)[0]
    def u32(s,o): return struct.unpack_from('<I',s.d,o)[0]
    def u64(s,o): return struct.unpack_from('<Q',s.d,o)[0]
    def f(s,o,n): return struct.unpack_from('<%df'%n,s.d,o)
    def p(s,o):
        if o is None or o+8>len(s.d): return None
        q=s.u64(o); a=q&0xFFFFFFF
        a={5:a,6:s.virt+a}.get(q>>28)
        return a if a is not None and a<len(s.d) else None
    def find(s):
        n=s.u16(0x38); pa=s.p(0x30); s.drawables=[s.p(pa+8*i) for i in range(n)]
        s.geos=[]
        for di,dr in enumerate(s.drawables):
            for lod in range(4):
                l=s.p(dr+0x50+8*lod)
                if l is None: continue
                ma=s.p(l)
                for mi in range(s.u16(l+8)):
                    m=s.p(ma+8*mi); ga=s.p(m+8); sh=s.p(m+0x20)
                    for gi in range(s.u16(m+0x36)):
                        g=s.p(ga+8*gi); vb=s.p(g+8)
                        s.geos.append(dict(d=di,dr=dr,lod=lod,m=m,mi=mi,g=g,shader=s.u16(sh+2*gi) if sh else 0,vb=vb,vd=s.p(vb+0x18),decl=s.p(vb+0x40)))
    def decl(s,G): 
        c=G['decl']; return {k:(s.u32(c+4*k),s.d[c+0xD0+k],s.d[c+0x104+k]) for k in range(52) if s.d[c+0xD0+k]}
    def tris(s,G):
        ml=s.p(s.p(G['g']+0x40)); md=s.p(ml+0x18); ln=s.u32(ml+8)*(s.u16(ml+0xC)&0xFFF)
        c,nt,nr=s.u16(md),s.u32(md+4),s.u32(md+8); h=np.frombuffer(s.d,'<u2',c*8,md+12).reshape(c,8).astype(int)
        T=np.frombuffer(s.d,'<u4',nt,md+12+16*c); ro=md+12+16*c+4*nt; wide=12+16*c+4*nt+2*nr>ln
        R=np.frombuffer(s.d,'<u4' if wide else '<u2',nr,ro).astype(int)
        def unwrap(a): return a+65536*np.concatenate([[0],np.cumsum(np.diff(a)<0)])
        v0,t0=unwrap(h[:,2]),unwrap(h[:,3]); k=np.repeat(np.arange(c),np.diff(np.append(t0,nt)))
        L=np.stack([T&127,(T>>7)&127,(T>>14)&127],1).astype(int)+v0[k][:,None]
        return R[L],h,(md,c,nt,nr)
    def nverts(s,G): return int(s.tris(G)[0].max())+1
    def pos(s,G,n=None):
        n=n or s.nverts(G); vd=G['vd']; o,sz,fm=s.decl(G)[0]
        if fm==6: return np.frombuffer(s.d,'<f4',3*n,vd+o).reshape(n,3).astype(float)
        w=np.frombuffer(s.d,'<u8',n,vd+o); A=(w>>np.uint64(8))&np.uint64(0xFFFFFF); B=((w>>np.uint64(32))&np.uint64(0xFFFF))<<np.uint64(8)|(w&np.uint64(255)); C=w>>np.uint64(48)
        q=np.stack([A,B,C],1).astype(float)*np.array(s.f(vd+0x70,3))+np.array(s.f(vd+0x60,3)); return q[:,{0:(2,1,0),1:(1,2,0),2:(0,1,2)}[s.u32(vd+0x6C)]]
    def skin(s,G,n):
        D=s.decl(G); J=np.zeros((n,8),int); W=np.zeros((n,8),int)
        for k,(a,b) in enumerate(((20,16),(21,17))):
            if a not in D: continue
            o,sz,fm=D[a]; T,c,mk={1:('u1',1,255),2:('<u2',1,65535),4:('u1',4,255),8:('<u2',4,65535),16:('<u4',4,0xFFF)}[sz]
            J[:,4*k:4*k+c]=np.frombuffer(s.d,T,n*c,G['vd']+o).reshape(n,c)&mk
            if b in D: W[:,4*k:4*k+4]=np.frombuffer(s.d,'u1',4*n,G['vd']+D[b][0]).reshape(n,4)
            elif k==0: W[:,0]=255
        J[W==0]=0; return J,W
    def bonelist(s,G):
        m=G['m']; return [s.u32(s.p(m+0x28)+4*i) for i in range(s.u16(m+0x14))] if s.d[m+0x31]&0x34==4 else None
    def uv(s,G,n):
        D=s.decl(G)
        if 28 not in D: return None
        o,sz,fm=D[28]; return np.frombuffer(s.d,'<i2',2*n,G['vd']+o).reshape(n,2)/8192. if sz==4 else np.frombuffer(s.d,'<f4',2*n,G['vd']+o).reshape(n,2)
