"""Helpers for the store's shell: cell grid of free boxes and solids -> clean faces without cracks, sweeps with mitred corners, frames, slabs, cylinders.
Frame everywhere = building frame (x east, y north, z up, metres). A Room collects its faces per material; models() cuts it into models of four materials."""
import math,json,os,random
import numpy as np
H=os.path.dirname(os.path.abspath(__file__)); MATS=json.load(open(H+'/build/mats.json'))
TILE={k:v['tile'] for k,v in MATS.items()}; TILE.update(plaster=2.0,conwall=3.0,marble=1.5,metal=1.5,trim=2.0,boards=2.4,tilew=1.5,carpet=2.0,sport=3.0,brick2=1.5)
AX=((1,0,0),(0,1,0),(0,0,1)); r4=lambda v:round(float(v),4)
def basis(N):
    """directions of the picture on a face: u to the right, v up, u x v = N"""
    N=np.array(N,float)
    if abs(N[2])>.9: U=np.array((0,-math.copysign(1,N[2]),0))-N*N[1]*-math.copysign(1,N[2])      # level faces: x upwards in the picture, as the site kit draws them
    else: U=np.cross((0,0,1.),N)
    U/=np.linalg.norm(U); return U,np.cross(N,U)
class Part:
    def __init__(s,mat): s.name=mat; s.p=[]; s.n=[]; s.uv=[]; s.c=[]; s.t=[]; s.b=[]
def ears(P,N):
    """triangles of a flat polygon that may be hollow"""
    I=list(range(len(P))); P=[tuple(map(float,p)) for p in P]; N=np.array(N,float); nx,ny,nz=map(float,N); o=[]; dot=np.dot; arr=np.array
    def ar(a,b,c,near=None):      # plain numbers: 30 times faster than numpy on three of them; its own dot only where the last digit can decide
        ax,ay,az=P[a]; bx,by,bz=P[b]; cx,cy,cz=P[c]; ux=bx-ax; uy=by-ay; uz=bz-az; vx=cx-bx; vy=cy-by; vz=cz-bz; x=uy*vz-uz*vy; y=uz*vx-ux*vz; z=ux*vy-uy*vx; w=x*nx+y*ny+z*nz
        return w if near is not None and abs(w-near)>1e-9*(1+abs(x)+abs(y)+abs(z)) else float(dot(arr((x,y,z)),N))
    def ln(a,b): d=arr([p-q for p,q in zip(P[b],P[a])]); return math.sqrt(dot(d,d))
    while len(I)>3:
        best=None
        for i in range(len(I)):
            a,b,c=I[i-1],I[i],I[(i+1)%len(I)]; w=ar(a,b,c,1e-9)
            if w<=1e-9 or any(ar(a,b,q,-1e-12)>=-1e-12 and ar(b,c,q,-1e-12)>=-1e-12 and ar(c,a,q,-1e-12)>=-1e-12 for q in I if q not in(a,b,c)): continue
            w=ar(a,b,c); l=sorted((ln(a,b),ln(b,c),ln(c,a))); v=w/l[2]**2
            if best is None or v>best[0]: best=(v,i,(a,b,c))
        if best is None: a,b,c=I[-1],I[0],I[1]; best=(0,0,(a,b,c))
        o.append(best[2]); I.pop(best[1])
    return o+[tuple(I)]
class Room:
    def __init__(s,key): s.key=key; s.parts={}; s.rects=[]
    def part(s,m): return s.parts.setdefault(m,Part(m))
    def poly(s,m,hexc,P,N,rot=0,off=(0,0),center=False,uv=None,smooth=None):
        """convex flat polygon, points anticlockwise seen from its front N"""
        q=s.part(m); U,V=basis(N); T=TILE[m]; P=[np.array(p,float) for p in P]; k=len(q.p)
        if center: P=P+[sum(P)/len(P)]
        for i,p in enumerate(P):
            a,b=float(p@U)/T,-float(p@V)/T
            if rot: a,b=b,-a
            if uv is not None and i<len(uv): a,b=uv[i]
            q.p.append(tuple(map(float,p))); q.n.append(tuple(float(x) for x in (smooth[i] if smooth else N))); q.uv.append((a+off[0],b+off[1])); q.c.append(hexc)
        n=len(P)-center
        for t in ([(k+n,k+i,k+(i+1)%n) for i in range(n)] if center else [(k+a_,k+b_,k+c_) for a_,b_,c_ in ears(P,N)]): q.t.append(t)
    def quad(s,m,hexc,P,N,**k):
        n=np.cross(np.subtract(P[1],P[0]),np.subtract(P[2],P[1])); l=np.linalg.norm(n)
        if l<1e-9: return
        n=n/l
        if n@np.array(N,float)<0: P=P[::-1]; n=-n
        s.poly(m,hexc,P,tuple(n),**k)
    def box(s,m,hexc,x0,x1,y0,y1,z0,z1,skip='',**k):
        if x1-x0<1e-5 or y1-y0<1e-5 or z1-z0<1e-5: return
        F=dict(s=([(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],(0,-1,0)),n=([(x1,y1,z0),(x0,y1,z0),(x0,y1,z1),(x1,y1,z1)],(0,1,0)),e=([(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)],(1,0,0)),w=([(x0,y1,z0),(x0,y0,z0),(x0,y0,z1),(x0,y1,z1)],(-1,0,0)),
               t=([(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],(0,0,1)),b=([(x0,y1,z0),(x1,y1,z0),(x1,y0,z0),(x0,y0,z0)],(0,0,-1)))
        for f,(P,N) in F.items():
            if f not in skip: s.poly(m,hexc,P,N,**k)
    def cyl(s,m,hexc,a,b,r,n=16,cap='',inside=False):
        a,b=np.array(a,float),np.array(b,float); D=b-a; L=np.linalg.norm(D); D/=L; U=np.cross(D,(0,0,1) if abs(D[2])<.9 else (1,0,0)); U/=np.linalg.norm(U); W=np.cross(D,U); T=TILE[m]; q=s.part(m); k=len(q.p); g=-1 if inside else 1
        for i in range(n+1):
            t=2*math.pi*i/n; v=U*math.cos(t)+W*math.sin(t)
            for e,l in((a,0),(b,L)): q.p.append(tuple(map(float,e+v*r))); q.n.append(tuple(map(float,g*v))); q.uv.append((l/T,t*r/T)); q.c.append(hexc)
        for i in range(n):
            A,B,C,E=k+2*i,k+2*i+1,k+2*i+2,k+2*i+3; q.t+=[(A,E,B),(A,C,E)] if not inside else [(A,B,E),(A,E,C)]
        ring=[a+(U*math.cos(2*math.pi*i/n)+W*math.sin(2*math.pi*i/n))*r for i in range(n)]
        if 'b' in cap: s.poly(m,hexc,[p+D*L for p in ring],tuple(D),center=True)
        if 'a' in cap: s.poly(m,hexc,ring[::-1],tuple(-D),center=True)
    def rect(s,m,hexc,ax,sg,pl,a0,a1,b0,b1,rot=0,off=(0,0)):
        """face of the grid: plane axis ax, looking to sg, spans on the two other axes (in order x y z). Kept until emit(), which puts in the corners of all neighbours"""
        s.rects.append((m,hexc,ax,sg,r4(pl),r4(a0),r4(a1),r4(b0),r4(b1),rot,off))
def corners(r):
    _,_,ax,sg,pl,a0,a1,b0,b1,_,_=r; o=[k for k in range(3) if k!=ax]
    def P(a,b): p=[0,0,0]; p[ax]=pl; p[o[0]]=a; p[o[1]]=b; return tuple(p)
    L=[P(a0,b0),P(a1,b0),P(a1,b1),P(a0,b1)]; n=(1,-1,1)[ax]*sg           # x cross of the other two axes: (y,z)=+x (x,z)=-y (x,y)=+z
    return L if n>0 else L[::-1]
def emit(rooms):
    """rects -> triangles; every corner of any rect that lies on an edge of another becomes a point of that edge, so no crack can show"""
    import bisect; L={}
    for R in rooms:
        for r in R.rects:
            for p in corners(r):
                for d in range(3): L.setdefault((d,*[p[k] for k in range(3) if k!=d]),set()).add(p[d])
    L={k:sorted(v) for k,v in L.items()}; n=0
    for R in rooms:
        for r in R.rects:
            C=corners(r); P=[]
            for a,b in zip(C,C[1:]+C[:1]):
                d=next(k for k in range(3) if a[k]!=b[k]); l=L[(d,*[a[k] for k in range(3) if k!=d])]; lo,hi=min(a[d],b[d]),max(a[d],b[d]); m=l[bisect.bisect_right(l,lo):bisect.bisect_left(l,hi)]; m=m if b[d]>a[d] else m[::-1]
                P.append(a)
                for v in m: q=list(a); q[d]=v; P.append(tuple(q))
            N=[0,0,0]; N[r[2]]=r[3]; R.poly(r[0],r[1],P,tuple(N),rot=r[9],off=r[10],center=len(P)>4); n+=len(P) if len(P)>4 else 2
        R.rects=[]
    return n
class Grid:
    """free = [(room,x0,x1,y0,y1,z0,z1)] painted in order, solid = [(tag,x0..z1)] afterwards. zs = further heights where finishes change"""
    def __init__(s,free,solid,xs=(),ys=(),zs=()):
        s.X=[sorted({r4(v) for b in free+solid for v in b[1+2*k:3+2*k]}|set(map(r4,e))) for k,e in enumerate((xs,ys,zs))]; n=[len(x)-1 for x in s.X]; s.room=np.zeros(n,np.int16); s.tag=np.zeros(n,np.int16)
        for b in free: s.room[s.sl(b)]=b[0]
        s.vol=s.room.copy()
        for b in solid: s.room[s.sl(b)]=0; s.tag[s.sl(b)]=b[0]
    def sl(s,b): return tuple(slice(s.X[k].index(r4(b[1+2*k])),s.X[k].index(r4(b[2+2*k]))) for k in range(3))
    def at(s,p):
        import bisect; i=[bisect.bisect_right(s.X[k],p[k])-1 for k in range(3)]
        return tuple(i) if all(0<=i[k]<len(s.X[k])-1 for k in range(3)) else None
    def faces(s,A,key):
        """all faces of cells of the array A towards 0 (or another number), key(room,axis,sign,cell,plane)-> anything or None; merged greedily -> (key,room,axis,sign,plane,a0,a1,b0,b1)"""
        out=[]
        for ax in range(3):
            o=[k for k in range(3) if k!=ax]; n=A.shape[ax]
            for i in range(n+1):
                lo=A.take(i-1,ax) if i>0 else np.zeros_like(A.take(0,ax)); hi=A.take(i,ax) if i<n else np.zeros_like(lo)
                for sg,me,ot in((1,hi,lo),(-1,lo,hi)):          # looking to +axis = the free cell lies above the plane
                    W=np.argwhere((me>0)&(me!=ot)); M={}
                    for a,b in W:
                        c=[0,0,0]; c[ax]=i if sg>0 else i-1; c[o[0]]=a; c[o[1]]=b; k=key(int(me[a,b]),int(ot[a,b]),ax,sg,tuple(c),s.X[ax][i])
                        if k is not None: M[(int(a),int(b))]=(k,int(me[a,b]))
                    while M:
                        a,b=min(M); k=M[a,b]; b1=b
                        while M.get((a,b1+1))==k: b1+=1
                        a1=a
                        while all(M.get((a1+1,j))==k for j in range(b,b1+1)): a1+=1
                        for x in range(a,a1+1):
                            for y in range(b,b1+1): del M[x,y]
                        out.append((k[0],k[1],ax,sg,s.X[ax][i],s.X[o[0]][a],s.X[o[0]][a1+1],s.X[o[1]][b],s.X[o[1]][b1+1]))
        return out
    def mid(s,c): return [(s.X[k][c[k]]+s.X[k][c[k]+1])/2 for k in range(3)]
    def outline(s,room,z,skip=lambda p,q:False):
        """wall lines of a room at height z: (P,Q,n,e0,e1): from P to Q, n = into the room, e = +1 inner corner, -1 outer corner, 0 open end. skip(point in the free cell, point in the solid) leaves a piece out"""
        k=next(i for i in range(len(s.X[2])-1) if s.X[2][i]<=z<s.X[2][i+1]); A=s.room[:,:,k]; X,Y=s.X[0],s.X[1]; nx,ny=A.shape; get=lambda i,j:int(A[i,j]) if 0<=i<nx and 0<=j<ny else 0; E={}
        for i in range(nx):
            for j in range(ny):
                if A[i,j]!=room: continue
                cx,cy=(X[i]+X[i+1])/2,(Y[j]+Y[j+1])/2
                for (di,dj) in((1,0),(-1,0),(0,1),(0,-1)):
                    if get(i+di,j+dj)!=0: continue
                    px=X[i+1] if di>0 else X[i] if di<0 else cx; py=Y[j+1] if dj>0 else Y[j] if dj<0 else cy
                    if skip((cx,cy),(px+di*.01,py+dj*.01)): continue
                    if di: E.setdefault(('x',X[i+1] if di>0 else X[i],-di),[]).append((Y[j],Y[j+1],i,j))
                    else: E.setdefault(('y',Y[j+1] if dj>0 else Y[j],-dj),[]).append((X[i],X[i+1],i,j))
        have={(a,pl,sg,r[0]) for (a,pl,sg),l in E.items() for r in l}; out=[]
        for (a,pl,sg),l in sorted(E.items()):
            l.sort(); run=[]
            for q in l:
                if run and abs(run[-1][1]-q[0])<1e-6: run[-1][1]=q[1]; run[-1][3]=q
                else: run.append([q[0],q[1],q,q])
            for u0,u1,q0,q1 in run:
                def end(q,d):
                    i,j=q[2],q[3]; ai,aj=(i,j+d) if a=='x' else (i+d,j); si,sj=(ai-sg,aj) if a=='x' else (ai,aj-sg)
                    if get(ai,aj)==0: o=((ai,aj),); return 1 
                    if get(si,sj)==room:                       # outer corner only if the next line is there too
                        nb=(('y',Y[aj] if d>0 else Y[aj+1],d) if a=='x' else ('x',X[ai] if d>0 else X[ai+1],d)); u=X[si] if a=='x' else Y[sj]
                        return -1 if (*nb,u) in have else 0
                    return 0
                e0,e1=end(q0,-1),end(q1,1); P,Q=((pl,u0),(pl,u1)) if a=='x' else ((u0,pl),(u1,pl)); out.append((P,Q,(sg,0) if a=='x' else (0,sg),e0,e1))
        return out
def sweep(R,m,hexc,lines,prof):
    """moulding along wall lines: prof = [(distance from the wall, z)...] from the lowest to the highest point as seen in a cut; mitred at corners, closed at open ends"""
    for P,Q,n,e0,e1 in lines:
        P,Q=np.array(P,float),np.array(Q,float); t=(Q-P)/np.linalg.norm(Q-P); n=np.array(n,float); L=np.linalg.norm(Q-P)
        if L<.02 or L-(e0+e1)*max(d for d,_ in prof)<.005: continue
        pt=lambda d,z:((*(P+t*(e0*d)+n*d),z),(*(Q-t*(e1*d)+n*d),z))
        for (d0,z0),(d1,z1) in zip(prof,prof[1:]):
            a,b=pt(d0,z0); c,e=pt(d1,z1); N=(*(n*(z1-z0)),d0-d1); R.quad(m,hexc,[a,b,e,c],N)
        for e,k,d in((e0,0,-1),(e1,1,1)):
            if e==0:
                S=([pt(0,prof[0][1])[k]] if prof[0][0]>0 else [])+[pt(d_,z_)[k] for d_,z_ in prof]+([pt(0,prof[-1][1])[k]] if prof[-1][0]>0 else []); S=[p for i,p in enumerate(S) if i==0 or np.linalg.norm(np.subtract(p,S[i-1]))>1e-6]
                if len(S)<3: continue
                f=sum(np.cross(np.subtract(S[i],S[0]),np.subtract(S[i+1],S[0])) for i in range(1,len(S)-1)); N=(*(t*d),0)
                if np.dot(f,N)<0: S=S[::-1]
                R.poly(m,hexc,S,N)
def frame(R,m,hexc,ax,sg,pl,a0,a1,z0,z1,w,d,sides='lrtb',inner=True,outer=True):
    """flat band of width w standing d proud round the field a0..a1, z0..z1 (its inner edge) on a wall plane ax=0|1; mitred. inner=False: no faces to the hole"""
    f=lambda a,z,h:((pl+sg*h,a,z) if ax==0 else (a,pl+sg*h,z)); N=(sg,0,0) if ax==0 else (0,sg,0); A0,A1,Z0,Z1=a0-w*('l' in sides),a1+w*('r' in sides),z0-w*('b' in sides),z1+w*('t' in sides)
    D=dict(l=((a0,z0),(a0,z1),(A0,Z0),(A0,Z1),-1,0),r=((a1,z0),(a1,z1),(A1,Z0),(A1,Z1),1,0),t=((a0,z1),(a1,z1),(A0,Z1),(A1,Z1),0,1),b=((a0,z0),(a1,z0),(A0,Z0),(A1,Z0),0,-1))
    for k in sides:
        p,q,P,Q,da,dz=D[k]; R.quad(m,hexc,[f(*p,d),f(*q,d),f(*Q,d),f(*P,d)],N); o=(0,da,dz) if ax==0 else (da,0,dz)
        if outer: R.quad(m,hexc,[f(*P,0),f(*Q,0),f(*Q,d),f(*P,d)],o)
        if inner: R.quad(m,hexc,[f(*p,0),f(*q,0),f(*q,d),f(*p,d)],tuple(-x for x in o))
def slabs(R,m,hexc,jm,jhex,xs,ys,z,sg=1,j=.004,seed=1,rot=0,pick=None):
    """stone plates between the lines xs, ys with real joints; each plate is cut from another place of the picture"""
    rnd=random.Random(seed); h=j/2; cut=lambda L:[L[0]]+[v for a in L[1:-1] for v in(a-h,a+h)]+[L[-1]]; X,Y=cut(xs),cut(ys)
    for i in range(0,len(X)-1,2):
        for k in range(0,len(Y)-1,2):
            c=pick(i//2,k//2) if pick else hexc; R.rect(m,c,2,sg,z,X[i],X[i+1],Y[k],Y[k+1],rot=rot if not isinstance(rot,str) else rnd.randrange(2),off=(rnd.random(),rnd.random()))
    for i in range(1,len(X)-1,2): R.rect(jm,jhex,2,sg,z,X[i],X[i+1],Y[0],Y[-1])
    for k in range(1,len(Y)-1,2):
        for i in range(0,len(X)-1,2): R.rect(jm,jhex,2,sg,z,X[i],X[i+1],Y[k],Y[k+1])
def even(a,b,step): n=max(1,round((b-a)/step)); return [a+(b-a)*i/n for i in range(n+1)]
