"""Own reader of a decoded .zdr: shaders with their parameters, geometries with streams. zdr.load(path)"""
import struct,os,sys,numpy as np
sys.dont_write_bytecode=True
SYS,GFX=0x50000000,0x60000000
class Z: pass
def vsize(d):
    # smallest end of virtual part: the physical block starts at the first 16-aligned place that every 0x6 pointer agrees with -> found from the archive's own number
    raise NotImplementedError
def load(d,v,level=0x50):
    z=Z(); z.S=S=d[:v]; z.G=G=d[v:]; z.v=v
    U=lambda o:struct.unpack_from('<I',S,o)[0]; H=lambda o:struct.unpack_from('<H',S,o)[0]; Q=lambda o:struct.unpack_from('<Q',S,o)[0]
    V=lambda o:Q(o)-SYS if SYS<=Q(o)<SYS+v else None
    z.U,z.H,z.Q,z.V=U,H,Q,V
    z.box=(struct.unpack_from('<3f',S,0x30),struct.unpack_from('<3f',S,0x40)); z.sh=[]; z.geo=[]
    g=V(0x10)
    if g is None: return z
    a=V(g+0x10); n=H(g+0x18)
    for i in range(n):
        s=V(a+8*i); t=V(s+0x20); tx=V(s+0x10); nt,na=S[t+1],S[t+4]
        T={}
        for k in range(nt):
            h,w=U(t+8+8*k),U(t+12+8*k); o=V(tx+8*(w>>2)) if tx is not None else None; r=None
            if o is not None and Q(o+0x30)>=SYS: r=Q(V(o+0x30)+8)
            T[h]=r
        F={}; vb=V(s+8); 
        if vb is not None:
            for k in range(nt,na):
                h,w=U(t+8+8*k),U(t+12+8*k); c=w>>22&7; off=w>>8&0x1FF
                try: F[h]=struct.unpack_from('<%df'%c,S,vb+8+off)
                except struct.error: F[h]=None
        z.sh.append(dict(at=s,name=U(s),tex=T,val=F,nt=nt,na=na,table=S[t:t+8].hex()))
    L=V(level); 
    if L is None: return z
    m=V(V(L)); z.model=m
    for k in range(H(m+0x10)):
        ge=V(V(m+8)+8*k); si=H(V(m+0x20)+2*k); vb=V(ge+8); fm=V(vb+0x40); vd=Q(vb+0x18)-GFX
        N=U(fm+0x138)>>10; sl={i:(U(fm+4*i),S[fm+0xD0+i],S[fm+0x104+i]) for i in range(52) if S[fm+0xD0+i]}
        z.geo.append(dict(at=ge,shader=si,vb=vb,fmt=fm,vd=vd,n=N,slots=sl,ds=V(ge+0x40)))
    return z
def stream(z,g,k):
    o,s,f=g['slots'][k]; return np.frombuffer(z.G,np.uint8,g['n']*s,g['vd']+o).reshape(g['n'],s)
def pos(z,g):
    o,s,f=g['slots'][0]; h=z.G[g['vd']:g['vd']+128]
    if f==6: return stream(z,g,0).copy().view('<f4').astype(float)
    w=stream(z,g,0).copy().view('<u8')[:,0]; A=(w>>8)&0xFFFFFF; B=((w>>32)&0xFFFF)<<8|(w&255); C=w>>48
    lo=struct.unpack_from('<3f',h,0x60); sc=struct.unpack_from('<3f',h,0x70); ax=struct.unpack_from('<I',h,0x6C)[0]; o=((2,1,0),(2,0,1),(0,1,2))[ax]; P=np.zeros((len(w),3))
    for i,F in enumerate((A,B,C)): P[:,o[i]]=F*sc[i]+lo[i]
    return P
def uv(z,g,k=28):
    if k not in g['slots']: return None
    s,f=g['slots'][k][1:]; r=stream(z,g,k).copy()
    return r.view('<i2')/8192. if s==4 and f==0x26 else r.view('<f4').astype(float) if s==8 and f==0x10 else r.view('<f2').astype(float) if s==4 else None
def tris(z,g):
    ib=z.V(g['ds']); i=z.Q(ib+0x18)-GFX; G=z.G; nc=struct.unpack_from('<I',G,i)[0]&0xFFFF; nt,nr=struct.unpack_from('<2I',G,i+4)
    fr=np.array([struct.unpack_from('<H',G,i+12+16*c+4)[0] for c in range(nc)]); t=np.frombuffer(G,'<u4',nt,i+12+16*nc); r=np.frombuffer(G,'<u2',nr,i+12+16*nc+4*nt).astype(int)
    b=fr[t>>21]; # wraps handled for small models only
    return np.stack([r[b+((t>>k)&127)] for k in (0,7,14)],1)
