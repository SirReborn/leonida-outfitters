"""Models: read every part with its place in the building's frame; take triangles out IN PLACE (the triangle word points three times at one corner: no area, nothing drawn; no byte moves)."""
from lib import *
sys.path[:0]=[BASE_+'/ingame/shell',BASE_+'/ingame/build']
import zdr
from pso import Pso
PLACE={'structure1':('map_hd7',46),'structure1_details':('map_hd2',3),'structure2':None,'structure2_dtl':None}
FILES.update(map_hd7=(META,'ced1861f3a1bfbe1.zmap',15760,15760),map_hd2=(META,'ec98c88100cab2d1.zmap',7152,7152))
def ents(d,virt):
    """all placed things of a map: (type, number in its block, offset in the file, model key, position, turn of the world)"""
    p=Pso(d,virt); out=[]
    for t,at,sz in p.blocks:
        if t not in(0xBA049770,0x7C475B5D,0x09CC28BE,0xCE501483): continue
        st=p.structs[t][0]
        for k,o in enumerate(range(at,at+sz-st+1,st)):
            q=np.array(struct.unpack_from('<4f',d,o+16)); q=q if np.abs(q).sum()>.1 else np.array([0,0,0,1.])
            if t!=0x09CC28BE: q=q*[-1,-1,-1,1]
            out.append((t,k,o,struct.unpack_from('<Q',d,o+32)[0],np.array(struct.unpack_from('<3f',d,o+56)),q))
    return out
def rot(q):
    x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def place(n):
    key=int(FILES[n][1][:16],16)
    for m in('map_hd7','map_hd2','map_hd4'):
        for t,k,o,ke,p,q in ents(stock(m),FILES[m][2]):
            if ke==key: return p,q,m,k
    raise KeyError(n)
class Model:
    def __init__(s,n,d=None):
        s.n=n; s.v=FILES[n][2]; s.d=bytearray(d or stock(n)); s.z=zdr.load(bytes(s.d),s.v); s.at=place(n); R=rot(s.at[1]); s.parts=[]
        for g in s.z.geo:
            P=zdr.pos(s.z,g); T=zdr.tris(s.z,g); s.parts.append((g['shader'],loc(P@R.T+s.at[0]),T))
        s.R=R
    def tri(s,i): sh,P,T=s.parts[i]; return P[T]
    def word(s,i):
        """offset in the file of the first triangle word of part i, and how many"""
        g=s.z.geo[i]; ib=s.z.V(g['ds']); o=s.z.Q(ib+0x18)-0x60000000; nc=struct.unpack_from('<I',s.z.G,o)[0]&0xFFFF; nt,=struct.unpack_from('<I',s.z.G,o+4); return s.v+o+12+16*nc,nt
    def kill(s,i,which):
        o,nt=s.word(i)
        for k in which:
            assert 0<=k<nt; w,=struct.unpack_from('<I',s.d,o+4*k); a=w&127; struct.pack_into('<I',s.d,o+4*k,(w>>21)<<21|a<<14|a<<7|a)
def area(T): return np.linalg.norm(np.cross(T[...,1,:]-T[...,0,:],T[...,2,:]-T[...,0,:]),axis=-1)/2
