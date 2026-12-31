"""The far model of the building (from 72 m on): drawable e423b79b (d998f35537e64a5a) in the dictionary sn_01b_slod_children.zdd."""
from mdl import *
FILES['far']=(MERGED,'55a480bcc2e45a6b.zdd',178752,969904)
def load_at(d,v,b):
    z=zdr.Z(); z.S=S=d[:v]; z.G=d[v:]; z.v=v
    U=lambda o:struct.unpack_from('<I',S,o)[0]; Hh=lambda o:struct.unpack_from('<H',S,o)[0]; Q=lambda o:struct.unpack_from('<Q',S,o)[0]; V_=lambda o:Q(o)-zdr.SYS if zdr.SYS<=Q(o)<zdr.SYS+v else None
    z.U,z.H,z.Q,z.V=U,Hh,Q,V_; z.box=(struct.unpack_from('<3f',S,b+0x30),struct.unpack_from('<3f',S,b+0x40)); z.sh=[]; z.geo=[]; g=V_(b+0x10)
    if g is not None:
        a=V_(g+0x10)
        for i in range(Hh(g+0x18)):
            s=V_(a+8*i); t=V_(s+0x20); tx=V_(s+0x10); T={}
            for k in range(S[t+1]):
                h,w=U(t+8+8*k),U(t+12+8*k); o=V_(tx+8*(w>>2)) if tx is not None else None; T[h]=Q(V_(o+0x30)+8) if o is not None and V_(o+0x30) is not None else None
            z.sh.append(dict(at=s,name=U(s),tex=T))
    m=V_(V_(V_(b+0x50))); z.model=m
    for k in range(Hh(m+0x10)):
        ge=V_(V_(m+8)+8*k); vb=V_(ge+8); fm=V_(vb+0x40); z.geo.append(dict(at=ge,shader=Hh(V_(m+0x20)+2*k),vb=vb,fmt=fm,vd=Q(vb+0x18)-zdr.GFX,n=U(fm+0x138)>>10,slots={i:(U(fm+4*i),S[fm+0xD0+i],S[fm+0x104+i]) for i in range(52) if S[fm+0xD0+i]},ds=V_(ge+0x40)))
    return z
class Far(Model):
    def __init__(s,d=None,joaat=0xE423B79B,key=0xd998f35537e64a5a):
        s.n='far'; s.v=FILES['far'][2]; s.d=bytearray(d or stock('far')); Q=lambda o:struct.unpack_from('<Q',s.d,o)[0]-zdr.SYS; n,=struct.unpack_from('<H',s.d,0x28); h=[struct.unpack_from('<I',s.d,Q(0x20)+4*i)[0] for i in range(n)]
        s.base=Q(Q(0x30)+8*h.index(joaat)); s.z=load_at(bytes(s.d),s.v,s.base); e=[x for x in ents(stock('map_lod15'),FILES['map_lod15'][2]) if x[3]==key][0]; s.at=(e[4],e[5],'map_lod15',e[1]); R=rot(e[5]); s.R=R
        s.parts=[(g['shader'],loc(zdr.pos(s.z,g)@R.T+s.at[0]),zdr.tris(s.z,g)) for g in s.z.geo]
