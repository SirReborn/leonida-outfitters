"""Collision files (.zbn): children with points, polygons, search tree. Changes in place only."""
from lib import *
class Child:
    def __init__(s,f,i,k):
        b=f.d; s.f=f; s.i=i; s.k=k; Q=f.Q; s.type=b[k+0x10]; s.nv,=struct.unpack_from('<I',b,k+0x84); s.np,=struct.unpack_from('<I',b,k+0xD4); s.po,s.vo,s.to=Q(k+0x88),Q(k+0xB0),Q(k+0x130)
        s.step=np.frombuffer(bytes(b[k+0x90:k+0x9C]),'<f4').astype(float); s.mid=np.frombuffer(bytes(b[k+0xA0:k+0xAC]),'<f4').astype(float)
    ok=property(lambda s:0<s.po<len(s.f.d) and 0<s.vo<len(s.f.d) and s.nv<65536 and s.np<10**6)
    def raw(s): return np.frombuffer(bytes(s.f.d[s.vo:s.vo+6*s.nv]),'<i2').reshape(-1,3).astype(int)
    def pts(s): return s.raw()*s.step+s.mid
    def poly(s): return np.frombuffer(bytes(s.f.d[s.po:s.po+16*s.np]),'u1').reshape(-1,16)
    def tree(s):
        b=s.f.d; t=s.to; st=np.array(struct.unpack_from('<3f',b,t+0x40)); mi=np.array(struct.unpack_from('<3f',b,t+0x20)); no=s.f.Q(t+0x50); n,room=struct.unpack_from('<II',b,t+0x58); a=np.frombuffer(bytes(b[no:no+16*n]),'<i2').reshape(-1,8); return no,n,room,st,mi,a
    def verts(s,p):
        """numbers of the points polygon record p (16 bytes) stands on"""
        w=np.frombuffer(bytes(p),'<u2'); t=p[3]; return {0:w[2:5],3:w[2:6],4:np.array([w[0],w[4]]),1:w[0:1],2:np.array([w[0],w[4]])}[int(t)].astype(int)
class Col:
    def __init__(s,n,d=None):
        s.n=n; s.d=bytearray(d or stock(n)); s.Q=lambda o:struct.unpack_from('<Q',s.d,o)[0]-0x50000000; n_=struct.unpack_from('<H',s.d,0x98)[0] or 1; tab=s.Q(0x70); s.mt=s.Q(0x78); s.ch=[]
        for i in range(n_):
            k=s.Q(tab+8*i); s.ch.append(Child(s,i,k) if 0<k<len(s.d)-0x140 else None)
def corners(q):
    """box of four points -> its 8 corners (4 given, 4 opposite)"""
    q=np.asarray(q,float); return np.concatenate([q,2*q.mean(0)-q])
def shape(c,p,P=None):
    """-> ('box',middle,3 half axes) | ('tri',3 points) | ('rod',a,b,radius) in the building's frame"""
    P=loc(c.pts()) if P is None else P; v=P[c.verts(p)]; t=int(p[3])
    if t==0: return 'tri',v
    if t==3: m=v.mean(0); return 'box',m,np.array([(v[0]+v[1])/2-m,(v[0]+v[2])/2-m,(v[0]+v[3])/2-m])
    r=struct.unpack('<f',bytes(p[4:8]))[0]; return 'rod',v[0],v[-1],r
def sat(verts,axes_dirs,lo,hi):
    """convex body (points, its separating directions) against an upright box lo..hi: do they share volume (or area)"""
    C=np.array([[lo[0] if i&1 else hi[0],lo[1] if i&2 else hi[1],lo[2] if i&4 else hi[2]] for i in range(8)])
    E=np.eye(3); D=list(E)+[np.asarray(a,float) for a in axes_dirs]
    D+=[np.cross(E[i],a) for i in range(3) for a in axes_dirs]
    for d in D:
        n=np.linalg.norm(d)
        if n<1e-7: continue
        d=d/n; a=verts@d; b=C@d
        if a.max()<=b.min()+1e-4 or b.max()<=a.min()+1e-4: return False
    return True
def touches(sh,lo,hi):
    if sh[0]=='tri': v=sh[1]; e=[v[1]-v[0],v[2]-v[1],v[0]-v[2]]; return sat(v,e+[np.cross(e[0],e[1])],lo,hi)
    if sh[0]=='box': 
        m,A=sh[1:]; v=np.array([m+i*A[0]+j*A[1]+k*A[2] for i in(-1,1) for j in(-1,1) for k in(-1,1)]); return sat(v,[*A,np.cross(A[0],A[1]),np.cross(A[1],A[2]),np.cross(A[0],A[2])],lo,hi)
    a,b,r=sh[1:]; q=np.linspace(0,1,41)[:,None]*(b-a)+a; d=np.maximum(np.maximum(np.array(lo)-q,q-np.array(hi)),0); return bool((np.linalg.norm(d,axis=1)<r).any())
def bounds(sh):
    if sh[0]=='tri': return sh[1].min(0),sh[1].max(0)
    if sh[0]=='box': m,A=sh[1:]; e=np.abs(A).sum(0); return m-e,m+e
    a,b,r=sh[1:]; return np.minimum(a,b)-r,np.maximum(a,b)+r
# the openings (building frame; from effete/building.json) and what must be free inside. y / x of the walls: south -0.1 to 0.45, east 27.2 to 28.1, west 0.8 to 1.45
WIN={'window 1':('S',1.37,3.84),'window 2':('S',6.86,9.33),'window 3':('S',18.38,20.85),'window 4':('S',23.87,26.35),'window 5':('E',1.42,3.89),'window 6':('E',5.49,7.97),'window 7':('E',9.57,12.04)}
def slab(sd,a,b,z0,z1): return ([a,-.1,z0],[b,.45,z1]) if sd=='S' else ([27.2,a,z0],[28.05,b,z1]) if sd=='E' else ([.80,a,z0],[1.45,b,z1])
m_=.03
FREE={k:slab(s,a+m_,b-m_,.10,2.87) for k,(s,a,b) in WIN.items()}
FREE.update({'main door':slab('S',12.93+m_,14.82-m_,.03,2.18),'garage':slab('W',13.51+m_,17.44-m_,-.15,2.26),'back door':slab('W',9.94+m_,12.54-m_,-.14,2.03),'side door':([26.45,16.12+m_,-.12],[28.05,17.22-m_,2.02]),
 'room':([1.30,.27,-.12],[27.5,17.6,8.25]),'strip':([5.90,17.6,-.12],[27.25,23.1,3.45]),
 'niche':([.37,.55,-.12],[1.37,4.52,2.55]),'corner at window 6':([26.60,7.35,.0],[27.50,8.25,3.6])})      # niche: order of the site lead; the pier of the outer wall begins at y 4.524
def rays(shapes,o,d,tmax):
    """first hit of many rays (o,d: n x 3; d of length 1) with a list of shapes -> (distance or inf, number of the shape)"""
    n=len(o); T=np.full(n,np.inf); W=np.full(n,-1)
    for i,sh in enumerate(shapes):
        a,b=bounds(sh); q=np.stack([o,o+d*tmax]); k=((q.min(0)<=b+1e-6)&(q.max(0)>=a-1e-6)).all(1)
        if not k.any(): continue
        O_,D_=o[k],d[k]; t=np.full(len(O_),np.inf)
        if sh[0]=='tri':
            v0,e1,e2=sh[1][0],sh[1][1]-sh[1][0],sh[1][2]-sh[1][0]; h=np.cross(D_,e2); a_=h@e1; ok=np.abs(a_)>1e-12; f=np.where(ok,1/np.where(ok,a_,1),0); s=O_-v0; u=f*(s*h).sum(1); q=np.cross(s,e1); v=f*(D_*q).sum(1); w=f*(q@e2); g=ok&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)&(w>=0); t[g]=w[g]
        elif sh[0]=='box':
            m,A=sh[1:]; L=np.linalg.norm(A,axis=1); A=A/np.maximum(L,1e-9)[:,None]; p=(O_-m)@A.T; r=D_@A.T; r=np.where(np.abs(r)<1e-12,1e-12,r); t1,t2=(-L-p)/r,(L-p)/r; lo=np.minimum(t1,t2).max(1); hi=np.maximum(t1,t2).min(1); g=(hi>=np.maximum(lo,0)); t[g]=np.maximum(lo[g],0)
        else:
            c0,c1,r=sh[1:]; ax=c1-c0; L=np.linalg.norm(ax); ax=ax/max(L,1e-9); s=O_-c0; dp=D_-(D_@ax)[:,None]*ax; sp=s-(s@ax)[:,None]*ax; A_=(dp**2).sum(1); B_=2*(dp*sp).sum(1); C_=(sp**2).sum(1)-r*r; D2=B_**2-4*A_*C_; ok=(D2>=0)&(A_>1e-12); w=np.where(ok,(-B_-np.sqrt(np.maximum(D2,0)))/np.where(ok,2*A_,1),np.inf); z=(s+D_*np.where(np.isfinite(w),w,0)[:,None])@ax; g=ok&(w>=0)&(z>=0)&(z<=L); t[g]=w[g]
        t[t>tmax]=np.inf; j=np.where(k)[0]; g=t<T[j]; T[j[g]]=t[g]; W[j[g]]=i
    return T,W
def shapes_of(f,ch=None,keep=None):
    out=[];ids=[]
    for c in f.ch:
        if c is None or (ch is not None and c.i not in ch): continue
        P=loc(c.pts()); 
        for i,p in enumerate(c.poly()):
            sh=shape(c,p,P)
            if keep is None or keep(*bounds(sh)): out.append(sh); ids.append((f.n,c.i,i))
    return out,ids
