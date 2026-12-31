"""Collision (.zbn) and inside meshes (.zmt) of the store, both out of the same cell grid as the faces one sees (room.py).
Formats: FUNCTIONS.md (collision), own-interior.md 2 and 14. python bodies.py = numbers only."""
import math,struct,sys; sys.dont_write_bytecode=True
import numpy as np
from plan import *
import room,boxes,plan
B=boxes.lib(); L=B.L; import graph
# first two bytes of a collision material = what the ground is made of; read off stock floors and walls of a known kind (work/surf.py): BELIEVED by where they lie
SURF=dict(plaster='6e5c',panel='6e5c',tilew='0344',marble='0344',stone2='0344',oak='6c5b',boards='6c5b',trim='b815',sport='4f5f',vinyl='0344',carpet='014a',con='e009',conwall='e009',brick='e009',brick2='e009',metal='6d7d')
FLOOR={HALL:'0344',VAULT:'0344',COST:'0344'}
OUT=[(o[3],o[4],((o[5],o[7]),(o[6],o[8]))) for o in OPEN if o[2]==0 and o[3]!=2 and o[0] not in('back door','side door')]+[(0,PORCH['back'][0],((PORCH['back'][2],PORCH['back'][4]),(PORCH['back'][3],PORCH['back'][5]))),(0,PORCH['side'][1],((PORCH['side'][2],PORCH['side'][4]),(PORCH['side'][3],PORCH['side'][5])))]
def rects(G):
    """walls, floors, ceilings: (surface,room number),axis,sign,plane,spans; paints put together, floors of one height first"""
    F=room.paint(G)
    def key(r,o,ax,sg,c,pl):
        if o: return None
        p=G.mid(c)
        for ax_,pl_,b in OUT:                               # mouths of the openings to the street stay open
            if ax==ax_ and abs(pl-pl_)<1e-4 and all(b[0][i]<=p[j]<=b[1][i] for i,j in enumerate(j for j in range(3) if j!=ax)): return None
        k=F(r,o,ax,sg,c,pl); s=SURF[k[0]] if k else FLOOR.get(r,'0344') if ax==2 and sg>0 else '6e5c'
        return s
    return G.faces(G.room,key)
def tris(R,floor=True):
    """rects -> points, triangles, key of each; the floor at 0 gets the corners of its neighbours (steps glide over the seams), the rest two triangles each"""
    from geo import corners; V={}; P=[]; T=[]; K=[]
    def v(p):
        p=tuple(round(float(x),4) for x in p)
        if p not in V: V[p]=len(P); P.append(p)
        return V[p]
    fl=[r for r in R if r[2]==2 and r[3]>0 and abs(r[4])<1e-6]; LX,LY={},{}
    for r in fl:
        for x in r[5:7]:
            for y in r[7:9]: LX.setdefault(y,set()).add(x); LY.setdefault(x,set()).add(y)
    for r in R:
        C=corners((0,0,r[2],r[3],*r[4:9],0,0)); k=(r[0],r[1]); Q=[]
        if r in fl:
            for a,b in zip(C,C[1:]+C[:1]):
                d=0 if a[0]!=b[0] else 1; l=sorted((LX if d==0 else LY)[a[1-d]]); m=[x for x in l if min(a[d],b[d])<x<max(a[d],b[d])]; m=m if b[d]>a[d] else m[::-1]; Q.append(a); Q+=[(x,a[1],a[2]) if d==0 else (a[0],x,a[2]) for x in m]
        else: Q=C
        if len(Q)==4: a,b,c,d=map(v,Q); T+=[(a,b,c),(a,c,d)]; K+=[k,k]
        else:
            q=v([sum(p[i] for p in C)/4 for i in range(3)]); I=list(map(v,Q)); T+=[(I[i],I[(i+1)%len(I)],q) for i in range(len(I))]; K+=[k]*len(I)
    return P,T,K
def extra():
    """steps and the garage ramp outside: quads anticlockwise from their front -> surface e009, room 0"""
    def box(x0,x1,y0,y1,z0,z1,skip):
        F=dict(s=[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],n=[(x1,y1,z0),(x0,y1,z0),(x0,y1,z1),(x1,y1,z1)],e=[(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)],w=[(x0,y1,z0),(x0,y0,z0),(x0,y0,z1),(x0,y1,z1)],t=[(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)])
        return [q for k,q in F.items() if k not in skip]
    y0,y1=GAR[0]+.02,GAR[1]-.02; Q=box(.66,1.22,10.02,12.46,-.30,-.085,'e')+box(26.55,27.10,16.13,17.21,-.30,-.08,'w')
    Q+=[[(.42,y0,-.215),(1.20,y0,0),(1.20,y1,0),(.42,y1,-.215)],[(.42,y0,-.30),(1.20,y0,-.30),(1.20,y0,0),(.42,y0,-.215)],[(1.20,y1,-.30),(.42,y1,-.30),(.42,y1,-.215),(1.20,y1,0)]]
    return Q
FURN=[]      # boxes of the sections' own furniture (sections.solids), set by make_effete.py and check_effete.py: x0,x1,y0,y1,z0,z1,room
def mesh(G=None):
    G=G or room.grid(); P,T,K=tris(rects(G)); K=[(s,r if r<100 else 0) for s,r in K]
    for x0,x1,y0,y1,z0,z1,r in FURN:
        for q in ([(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],[(x1,y1,z0),(x0,y1,z0),(x0,y1,z1),(x1,y1,z1)],[(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)],[(x0,y1,z0),(x0,y0,z0),(x0,y0,z1),(x0,y1,z1)],[(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],[(x0,y1,z0),(x1,y1,z0),(x1,y0,z0),(x0,y0,z0)] if z0>.05 else None):
            if q: b=len(P); P+=[tuple(map(float,p)) for p in q]; T+=[(b,b+1,b+2),(b,b+2,b+3)]; K+=[('b815',r,4)]*2      # 4 = one can see past it: solid for people, but never a blocker (0x5507BC0, FUNCTIONS.md): goods in a shelf or behind the ladder were not drawn
    for q in extra(): b=len(P); P+=[tuple(map(float,p)) for p in q]; T+=[(b,b+1,b+2),(b,b+2,b+3)]; K+=[('e009',0)]*2
    return P,T,K
def zbn(src,G=None):
    """int_igm_1's box mesh with our own points, triangles, tree and materials (from make_store.py collision(); longer arrays go to the end of the file)"""
    VV,TT,KK=mesh(G); lo=[min(v[k] for v in VV) for k in range(3)]; hi=[max(v[k] for v in VV) for k in range(3)]; L.LO,L.HI=lo,hi; d=bytearray(L.make_box(src)); q=lambda o:struct.unpack_from('<Q',d,o)[0]-0x50000000; k=q(q(0x70)); b=q(k+0x130); assert struct.unpack_from('<2I',d,k+0xD0)==(8,12) and struct.unpack_from('<2I',d,b+0x58)==(9,9)
    step,mid=(struct.unpack_from('<3f',d,k+o) for o in(0x90,0xA0)); iv=[tuple(round((v[i]-mid[i])/step[i]) for i in range(3)) for v in VV]; assert all(abs(x)<=32767 for v in iv for x in v)
    s2,m2=(struct.unpack_from('<3f',d,b+o) for o in(0x40,0x20)); order=[]; nodes=[]; cen=[[sum(VV[i][a] for i in t)/3 for a in range(3)] for t in TT]
    def tree(ts):
        me=len(nodes); pts=[VV[i] for t in ts for i in TT[t]]; bx=[max(-32768,math.floor((min(p[a] for p in pts)-m2[a])/s2[a])-1) for a in range(3)]+[min(32767,math.ceil((max(p[a] for p in pts)-m2[a])/s2[a])+1) for a in range(3)]; nodes.append(None)
        if len(ts)<=4: nodes[me]=(*bx,len(order),len(ts)); order.extend(ts); return
        ax=max(range(3),key=lambda a:max(cen[t][a] for t in ts)-min(cen[t][a] for t in ts)); ts=sorted(ts,key=lambda t:cen[t][ax]); h=len(ts)//2; tree(ts[:h]); tree(ts[h:]); nodes[me]=(*bx,len(nodes)-me,0)
    tree(list(range(len(TT)))); new=[TT[t] for t in order]; KK=[KK[t] for t in order]; edge={(t[i],t[(i+1)%3]):n for n,t in enumerate(new) for i in range(3)}
    tri=b''.join(struct.pack('<HBB6H',0,0,0,*t,*[edge.get((t[(i+1)%3],t[i]),0xFFFF) for i in range(3)]) for t in new); ver=b''.join(struct.pack('<3h',*v) for v in iv); nod=b''.join(struct.pack('<6h2H',*n) for n in nodes)
    for at,n in((q(k+0x88),16*12),(q(k+0xB0),6*8),(q(b+0x50),16*9)): d[at:at+n]=bytes(n)
    assert struct.unpack_from('<I',d,k+0x120)[0]==1; m0=q(k+0xF0); mat=bytes(d[m0:m0+8]); assert mat[2]==1; M=sorted(set(KK)); assert len(M)<256; mt=b''.join(bytes.fromhex(q[0])+bytes([q[1],q[2] if len(q)>2 else 0])+bytes(4) for q in M)
    for o,x in((k+0x88,tri),(k+0xB0,ver),(b+0x50,nod),(k+0xF0,mt),(k+0x118,bytes(M.index(x) for x in KK))): d.extend(bytes(-len(d)%16)); struct.pack_into('<Q',d,o,0x50000000+len(d)); d.extend(x)
    struct.pack_into('<I',d,k+0x120,len(M)); d.extend(bytes(-len(d)%(0x10000 if len(d)>0x10000 else 16))); struct.pack_into('<I',d,k+0x84,len(iv)); struct.pack_into('<2I',d,k+0xD0,len(iv),len(new)); struct.pack_into('<2I',d,b+0x58,len(nodes),len(nodes)); print('collision',len(iv),'points',len(new),'triangles',len(nodes),'nodes',len(M),'materials',len(d),'bytes'); assert len(d)<=0x40000 and len(iv)<65536; import pieces; return pieces.pieces(bytes(d),len(d))      # whole 64 KB pages: a block across the last page's end loses its tail in the game (903 of 3,977 points did)
# the ten niches of the hall's upper walls (HALL draws them: 28 cm deep, 4.57 to 6.82 high). Only the inside mesh knows them: a dressed mannequin that stands outside every room is not drawn (2026-12-26: 7 of 7 missing), a fixed model is.
# One strip along each wall, not ten boxes: the stock frame of the .zmt has no room for those (922 triangles; layout() stops)
NICHES=[(HALL,a,b,2.56,14.09,4.57,6.82) for a,b in((9.62,9.90),(17.84,18.12))]
def ingrid(): return room.Grid(NICHES+plan.FREE,plan.SOLID,zs=plan.ZL)      # first in the list: whatever is there already stays
def bodies(G=None):
    """per room a closed mesh round its free space (furniture-like solids do not count), looking INTO the room as in stock"""
    G=ingrid(); o=[]
    for r in range(1,13):
        A=np.where(G.vol==r,r,0).astype(np.int16); R=[(k,rr,ax,sg,pl,a0,a1,b0,b1) for k,rr,ax,sg,pl,a0,a1,b0,b1 in G.faces(A,lambda r_,o_,ax,sg,c,pl:'x')]; o.append((r,R))
    return o
def ztree(P,T):
    """order of the triangles and nodes (size of the subtree,0) | (first triangle,count) as in stock .zmt"""
    cen=[[sum(P[i][a] for i in t)/3 for a in range(3)] for t in T]; order=[]; nodes=[]
    def go(ts):
        me=len(nodes); nodes.append(None)
        if len(ts)<=4: nodes[me]=(len(order),len(ts)); order.extend(ts); return
        ax=max(range(3),key=lambda a:max(cen[t][a] for t in ts)-min(cen[t][a] for t in ts)); ts=sorted(ts,key=lambda t:cen[t][ax]); h=len(ts)//2; go(ts[:h]); go(ts[h:]); nodes[me]=(len(nodes)-me,0)
    go(list(range(len(T)))); return [T[t] for t in order],nodes
def plainmesh(R):
    from geo import corners; V={}; P=[]; T=[]
    for q in R:
        I=[]
        for p in corners((0,0,q[2],q[3],*q[4:9],0,0)):
            if p not in V: V[p]=len(P); P.append(p)
            I.append(V[p])
        T+=[(I[0],I[1],I[2]),(I[0],I[2],I[3])]
    return P,T
def volume(P,T): return sum(float(np.dot(P[a],np.cross(P[b],P[c])))/6 for a,b,c in T)
def zmt(frame,G=None):
    """frame = a stock .zmt with room for ours (ds09_bnk_1_gf: a bank with twelve rooms); its head and type tables stay"""
    T0=graph.Src(frame); sch=T0.sch; out=graph.Out(sch); ROOM,ROOT,NODE,ORD,MOM,TRI=0x2A27943C,0xEC238D86,0x960FA692,0x7A8062AC,0x789C82FA,0xD4D0A753; assert [sch[t][0] for t in(ROOM,ROOT,NODE,ORD,MOM,TRI)]==[128,48,16,4,64,6]
    M=[(r,*plainmesh(R)) for r,R in bodies(G)]; allp=np.array([p for _,P,_ in M for p in P]); A=(allp.min(0)-.01).tolist(),(allp.max(0)+.01).tolist(); rat=out.alloc(ROOM,bytes(128*len(M))); n=[0,0]
    for i,(num,P,T) in enumerate(M):
        T,od=ztree(P,T); N=L.solid(P,T,len(od),od); b=128*i; struct.pack_into('<i',out.b[ROOM],rat+b,num); lo,hi=np.array(P).min(0),np.array(P).max(0); n[0]+=len(T); n[1]+=len(od)
        parts=((0,NODE,b''.join(struct.pack('<4f',*c) for c,_,_ in N),len(od)),(16,ORD,b''.join(struct.pack('<2H',*x) for x in od),len(od)),(32,MOM,b''.join(struct.pack('<4f',*ar,ar[0])+b''.join(struct.pack('<4f',*m[j],0) for j in range(3)) for _,ar,m in N),len(od)),(48,0x33,b''.join(struct.pack('<4f',*p,0) for p in P),len(P)),(64,TRI,b''.join(struct.pack('<3H',*t) for t in T),len(T)))
        for o,t,d,k in parts: at=out.alloc(t,d); out.put_ref(ROOM,rat+b,16+o,t,at); struct.pack_into('<HH',out.b[ROOM],rat+b+16+o+8,k,k)
        q=[max(A[0][k],lo[k]-.085) for k in range(3)],[min(A[1][k],hi[k]+.085) for k in range(3)]; struct.pack_into('<8f',out.b[ROOM],rat+b+96,*q[0],q[0][0],*q[1],q[1][0])
    root=out.alloc(ROOT,struct.pack('<8f',*A[0],A[0][0],*A[1],A[1][0])+bytes(16)); out.put_ref(ROOT,root,32,ROOM,rat); struct.pack_into('<HH',out.b[ROOT],root+40,len(M),len(M)); print('inside mesh',len(M),'rooms',n[0],'triangles',n[1],'nodes'); return B.layout(T0,out,(ROOT,root))
def inside(P,T,pt):
    """winding number of a point (exact): 1 = inside (faces look in, so the sign is turned)"""
    A=np.array(P)[np.array(T)]-np.array(pt,float); l=np.linalg.norm(A,axis=2); a,b,c=A[:,0],A[:,1],A[:,2]; num=np.einsum('ij,ij->i',a,np.cross(b,c)); den=l.prod(1)+np.einsum('ij,ij->i',a,b)*l[:,2]+np.einsum('ij,ij->i',b,c)*l[:,0]+np.einsum('ij,ij->i',c,a)*l[:,1]; return -float(np.arctan2(num,den).sum()/(2*math.pi))
if __name__=='__main__':
    G=room.grid(); P,T,K=mesh(G); print('collision',len(P),len(T),len(set(K)))
    for r,R in bodies(G): P,T=plainmesh(R); print(NAME[r],len(T),'volume',round(volume(P,T),2))
