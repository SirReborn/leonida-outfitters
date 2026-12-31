"""Occluder maps: boxes (3A282E1D, 80 bytes) and models (A36C4EAD, 64 bytes), read and changed in place."""
from col import *
sys.path.insert(0,BASE_+'/ingame/build')
from pso import Pso
class Occ:
    def __init__(s,d,virt=None):
        s.d=bytearray(d); p=Pso(bytes(d),virt or len(d)); s.box=[]; s.mod=[]
        for t,at,n in p.blocks:
            if t==0x3A282E1D: s.box+=[at+80*i for i in range(n//80)]
            if t==0xA36C4EAD:
                for i in range(n//64):
                    o=at+64*i; r,=struct.unpack_from('<Q',d,o+0x28); nv,nt=struct.unpack_from('<HH',d,o+0x30); s.mod.append((o,p.ref(r)[1],nv,nt&0x7FFF))
    def rec(s,i): r=np.frombuffer(bytes(s.d[s.box[i]:s.box[i]+80]),'<f4').reshape(5,4)[:,:3].astype(float); return r[0],r[1],r[2:5]      # low, high, turn (world = point @ turn)
    def shape(s,i): lo,hi,R=s.rec(i); m=loc(((lo+hi)/2)@R); e=[loc(((lo+hi)/2+np.eye(3)[k]*(hi-lo)/2)@R)-m for k in range(3)]; return 'box',m,np.array(e)
    def tris(s,i): o,v,nv,nt=s.mod[i]; V_=np.frombuffer(bytes(s.d[v:v+nv]),'<f4').reshape(-1,3).astype(float); I=np.frombuffer(bytes(s.d[v+nv:v+nv+3*nt]),'u1').reshape(-1,3); return loc(V_)[I]
