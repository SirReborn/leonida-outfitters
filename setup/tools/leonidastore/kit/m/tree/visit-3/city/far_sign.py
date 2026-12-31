"""The far models of the building (far.zdd, file size and every other far model stay): the name outside, the wall behind it clean, no EFFETE on the awnings.
1. part 4 (plain white parts behind the panes) takes our picture ws_effete_pic_sign: its old triangles look at a white spot of it, two boards of 5 sides (20 triangles) look at the drawn name.
2. part 0: the two wall pieces with the ghost of the old letters and lamps look at the same wall one window further on (cut along two rectangles of the picture, no overlay, no new plane).
3. part 1 loses its 448 letter triangles for good; the room they leave holds what grew. All other buffers of the 20 models keep their place.
4. awnings (three small models of the same file): the triangles that show the red letters look at one clean black spot of their own picture; written in place."""
from far import *
import sign_model as SM
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')
PIC='ws_effete_pic_sign'; DIFF=0xC8E8C282
ART=(0.,150/256,1.,235/256); WHITE=(.25,.125); GREEN=(.25,.40)      # places in our picture (stills.signpic draws it)
GHOST={'S':((99.,441.,140.5,497.),(0,-77.)),'E':((141.5,190.,181.,247.),(0,-57.))}      # rectangle in the 512 picture (u0,v0,u1,v1) and the shift to clean wall
WALL={'S':(43,44,45,46,47,48,49),'E':(583,584,590,591)}
AWN={'awnings east':(0xb96f1213f9f325de,0x801c24d1),'awnings south, right':(0x6e3b017445e5b122,0x168f0d06),'awnings south, left':(0x524e4519151e906e,0xe553a1f7)}
CLEAN=(300/512,150/512)                                              # plain black cloth, no letter within 40 points of the picture
def n64():
    sys.path[:0]=[p for p in('@W@/a/store-interior-2/work','@W@/a/store-interior-2/tool') if p not in sys.path]; from n64 import name64,joaat; return name64,joaat
def normal(m,n,t):
    import importlib; sys.path.append(J('..','shell')); W=importlib.import_module('writem'); turn=lambda n:np.array((n[0]*C5-n[1]*S5,n[0]*S5+n[1]*C5,n[2]))@m.R; return struct.pack('<I',W.nword(turn(np.array(n,float)),turn(np.array(t,float)),1))
packuv=lambda u,v:struct.pack('<2h',round(u*8192),round(v*8192))
def clip(poly,k,c,keep_low):
    """polygon of (uv, weights) against one side of the rectangle"""
    o=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da,db=(a[0][k]-c),(b[0][k]-c); da,db=(da,db) if keep_low else (-da,-db)
        if da<=0: o.append(a)
        if (da<0<db) or (db<0<da): s=da/(da-db); o.append((a[0]+(b[0]-a[0])*s,a[1]+(b[1]-a[1])*s))
    return o
def pieces(U,r):
    """triangle (3 uv in points of the picture) cut by rectangle r -> [(inside?, weights n x 3)]"""
    P=[(U[i].astype(float),np.eye(3)[i]) for i in range(3)]; out=[]
    for k,c,low in((0,r[0],True),(0,r[2],False),(1,r[1],True),(1,r[3],False)):
        a=clip(P,k,c,low); P=clip(P,k,c,not low)
        if len(a)>2: out.append((False,np.array([x[1] for x in a])))
        if len(P)<3: return out
    out.append((True,np.array([x[1] for x in P]))); return out
class New:
    """a part written anew: corners as (position in the model, streams) and triangles"""
    def __init__(s,m,i):
        s.m=m; s.S=bytearray(m.d[:m.v]); s.g=SM.Part(s.S,bytes(m.d[m.v:]),m.z.geo[i]['at']); s.i=i; s.p=list(s.g.pos); s.st={k:list(v) for k,v in s.g.streams.items()}; s.t=list(s.g.tris); s.own=len(s.p)
    def add(s,p,**st): s.p.append(tuple(map(float,p))); s.st[0].append(None); [s.st[int(k[1:])].append(v) for k,v in st.items()]; return len(s.p)-1
    def tidy(s):
        use=sorted({x for t in s.t for x in t}); num={x:i for i,x in enumerate(use)}; s.p=[s.p[x] for x in use]; s.st={k:[v[x] for x in use] for k,v in s.st.items()}; s.t=[tuple(num[x] for x in t) for t in s.t]
    def buffers(s):
        g=s.g; head=bytearray(g.head); lo=[min(p[k] for p in s.p) for k in range(3)]; hi=[max(p[k] for p in s.p) for k in range(3)]
        if any(w is None for w in s.st[0]) and any(g.pack(p) is None for p,w in zip(s.p,s.st[0]) if w is None):      # own box when the old one is too small
            for k in range(3): q=[p[g.order[k]] for p in s.p]; a=math.floor(min(q)*1024)/1024; struct.pack_into('<f',head,0x60+4*k,a); struct.pack_into('<f',head,0x70+4*k,max((max(q)-a)/((1<<(24,24,16)[k])-2),1e-9))
            g.lo,g.scale=struct.unpack_from('<3f',head,0x60),struct.unpack_from('<3f',head,0x70); s.st[0]=[None]*len(s.p)
        s.st[0]=[w or g.pack(p) for p,w in zip(s.p,s.st[0])]; n=len(s.p); assert all(len(v)==n and all(v) for v in s.st.values()); off={}; at=128; old={o:k for k,o,*_ in g.slots}
        for k,o,z,_ in sorted(g.slots,key=lambda x:x[1]): off[k]=at; at+=n*z
        for w in range(0,92,4):
            x=SM.u32(head,w)
            if x: struct.pack_into('<I',head,w,off[old[x>>7]]<<7|x&127)
        vb=bytes(head)+b''.join(b''.join(s.st[k]) for k in sorted(off,key=off.get)); vb+=bytes(-len(vb)%4); s.pos=[g.unpack(b) for b in s.st[0]]; ib,s.nc,s.nt,s.nr=SM.clusters(s.pos,s.t); s.vb,s.ibuf,s.off=vb,ib,off
    def write(s,S,va,ia):
        """the part's numbers in the virtual block S; its buffers will lie at va and ia"""
        g=s.g; b=s.m.base; [struct.pack_into('<I',S,g.fmt+4*k,o) for k,o in s.off.items()]; struct.pack_into('<I',S,g.fmt+0x138,len(s.p)<<10|SM.u32(S,g.fmt+0x138)&1023); struct.pack_into('<I',S,g.vb+8,len(s.vb)//4); struct.pack_into('<I',S,g.ib+8,len(s.ibuf)//4)
        struct.pack_into('<II',S,g.desc+8,s.nc|s.nt<<16,s.nr<<8); struct.pack_into('<Q',S,g.at+0x30,SM.fnv(s.vb+s.ibuf)&~0xFF)
        for o,to in((s.at_v,va),(s.at_i,ia)): [struct.pack_into('<Q',S,x,SM.GFX+to) for x in o]
        sp=lambda o:SM.u64(S,o)-SM.SYS; model=sp(sp(sp(b+0x50))); boxes=sp(model+0x18); lo=[min(p[k] for p in s.pos) for k in range(3)]; hi=[max(p[k] for p in s.pos) for k in range(3)]; struct.pack_into('<8f',S,boxes+32*(s.i+(SM.u16(S,model+0x10)>1)),*lo,lo[0],*hi,hi[0])
        for k in range(3): assert lo[k]>=struct.unpack_from('<f',S,b+0x30+4*k)[0]-1e-3 and hi[k]<=struct.unpack_from('<f',S,b+0x40+4*k)[0]+1e-3,'larger than the old model'
        t=sp(b+0xB0); first,end=struct.unpack_from('<2H',S,sp(t+0x30)+4*s.i); bx=[]
        for i in range(first,end): o=sp(t+0x40)+0x50*i; q=struct.unpack_from('<20f',S,o); ax=(q[8:11],q[12:15],q[16:19]); c=[(q[k]+q[4+k])/2 for k in range(3)]; bx.append((o,ax,[sum(ax[k][j]*c[k] for k in range(3)) for j in range(3)],[]))
        assert bx
        for p in s.pos: min(bx,key=lambda x:math.dist(x[2],p))[3].append(p)
        for tr in s.t:      # a triangle whose corners fall to two boxes: both take it whole
            for o,ax,c,mine in bx:
                P=[s.pos[x] for x in tr]
                if any(p in mine for p in P[:1]): mine+=P
        for o,ax,_,mine in bx:
            for k in range(3):
                q=[sum(p[j]*ax[k][j] for j in range(3)) for p in mine]
                if q: struct.pack_into('<f',S,o+4*k,min(q)-.002); struct.pack_into('<f',S,o+0x10+4*k,max(q)+.002)
def picture(S,G,f):
    """our picture in the one record part 4's shader reads; no other model of the file uses that record"""
    name64,joaat=n64()
    z=load_at(bytes(S)+bytes(G),f.v,f.base); s=z.sh[z.geo[4]['shader']]; assert [i for i,q in enumerate(z.geo) if q['shader']==z.geo[4]['shader']]==[4]; V_=lambda o:SM.u64(S,o)-SM.SYS; t,tx=V_(s['at']+0x20),V_(s['at']+0x10); o=[V_(V_(tx+8*(SM.u32(S,t+12+8*k)>>2))+0x30) for k in range(S[t+1]) if SM.u32(S,t+8+8*k)==DIFF][0]
    users=[(b_,q['at']) for b_ in bases(S) for q in load_at(bytes(S)+bytes(G),f.v,b_).sh for k in q['tex'] if name_at(S,q,k)==o]; assert len(users)==1; assert SM.u64(S,o+8)==0x3fb347dace547ef9; struct.pack_into('<Q',S,o+8,name64(PIC)); struct.pack_into('<I',S,o-8,joaat(PIC)); return len(users)
def build(boards):
    """boards: side -> (a0,a1,z0,z1, outer plane, wall plane) in the building's frame"""
    name64,joaat=n64(); f=Far(); S=bytearray(f.d[:f.v]); G=bytearray(f.d[f.v:]); log={}; toM=lambda p:(world(p)-f.at[0])@f.R
    # part 1: old letters out
    import make_far; a=New(f,1); w=set(make_far.letters(f).tolist()); assert len(w)==448; a.t=[t for i,t in enumerate(a.t) if i not in w]; a.tidy()
    # part 0: clean wall
    b=New(f,0); Un=np.array(zdr.uv(f.z,f.z.geo[0]))*512; drop=set(); add=[]
    for sd,(r,(du,dv)) in GHOST.items():
        for k in WALL[sd]:
            t=b.t[k]; q=pieces(Un[list(t)],r)
            if len(q)==1 and not q[0][0]: continue
            drop.add(k)
            for inside,W in q:
                ids=[]
                for x in W:
                    p=x@np.array([b.p[c] for c in t]); u=x@Un[list(t)]+(np.array((du,dv)) if inside else 0); col=bytes(np.clip(np.rint(x@np.array([list(b.st[24][c]) for c in t],float)),0,255).astype('u1')); ids.append(b.add(p,_4=b.st[4][t[0]],_24=col,_28=packuv(*(u/512))))
                add+=[(ids[0],ids[j],ids[j+1]) for j in range(1,len(ids)-1)]
    b.t=[t for i,t in enumerate(b.t) if i not in drop]+add; log['wall']=dict(cut=sorted(drop),new=len(add)); b.tidy()
    # part 4: boards
    parts=[a,b]; c=New(f,4); c.st[28]=[packuv(*WHITE)]*len(c.p); col=bytes((255,255,16,255))      # as the old letters
    for sd,(a0,a1,z0,z1,out,back) in boards.items():
        P=(lambda a,d,z:(a,d,z)) if sd in'SW' else (lambda a,d,z:(d,a,z)); n0=(0,-1,0) if sd in'SW' else (1,0,0); t0=(1,0,0) if sd in'SW' else (0,1,0); L=1 if sd=='S' else 1
        def quad(q,n,t,uv):
            ids=[c.add(toM(np.array(p)),_4=normal(f,n,t),_24=col,_28=packuv(*u)) for p,u in zip(q,uv)]; T=np.array(q,float); s=np.dot(np.cross(T[1]-T[0],T[2]-T[0]),n)
            c.t+= [(ids[0],ids[1],ids[2]),(ids[0],ids[2],ids[3])] if s>0 else [(ids[0],ids[2],ids[1]),(ids[0],ids[3],ids[2])]
        u0,v0,u1,v1=art_of(sd); quad([P(a0,out,z0),P(a1,out,z0),P(a1,out,z1),P(a0,out,z1)],n0,t0,[(u0,v1),(u1,v1),(u1,v0),(u0,v0)]); G4=[GREEN]*4
        if sd=='W': continue      # the sunrise window over the main door: its front only
        for z,n in((z0,(0,0,-1)),(z1,(0,0,1))): quad([P(a0,out,z),P(a1,out,z),P(a1,back,z),P(a0,back,z)],n,t0,G4)
        for e,s_ in((a0,-1),(a1,1)): quad([P(e,out,z0),P(e,back,z0),P(e,back,z1),P(e,out,z1)],P(s_,0,0),(0,0,1),G4)
    if boards: c.tidy(); parts.append(c)
    [x.buffers() for x in parts]
    # room: the old places of these three parts, neighbours joined
    free=sorted([(x.g.vd,x.g.vlen) for x in parts]+[(x.g.id,x.g.ilen) for x in parts]); J_=[]
    for o,l in free:
        if J_ and -16<o-(J_[-1][0]+J_[-1][1])<16: J_[-1][1]=o+l-J_[-1][0]
        else: J_.append([o,l])
    log['room']=[list(x) for x in J_]; put={}; todo=sorted([(len(x.vb),j,'v') for j,x in enumerate(parts)]+[(len(x.ibuf),j,'i') for j,x in enumerate(parts)],reverse=True)
    for l,j,k in todo:
        q=[r for r in J_ if (-r[0]%16)+l<=r[1]]; assert q,('no room',l,J_); r=min(q,key=lambda r:r[1]); at=r[0]+(-r[0]%16); r[1]-=at+l-r[0]; r[0]=at+l; put[j,k]=at
    for o,l in free: G[o:o+l]=bytes(l)
    for x in parts:      # every pointer to the old buffers, looked up before the first one moves
        x.at_v,x.at_i=([o for o in range(0,len(S)-7,8) if SM.u64(S,o)==SM.GFX+q] for q in(x.g.vd,x.g.id)); assert x.g.vb+0x18 in x.at_v and x.g.ib+0x18 in x.at_i
    for j,x in enumerate(parts): x.write(S,put[j,'v'],put[j,'i']); G[put[j,'v']:put[j,'v']+len(x.vb)]=x.vb; G[put[j,'i']:put[j,'i']+len(x.ibuf)]=x.ibuf
    # our picture in the shader of part 4
    if boards: log['users of the picture record']=picture(S,G,f)
    d=bytearray(bytes(S)+bytes(G)); log['awnings']={}
    for nm,(key,h) in AWN.items():
        q=Far(bytes(d),h,key); T=q.parts[0][2]; U=np.array(zdr.uv(q.z,q.z.geo[0])); bad=set(red(U,T).tolist()); assert bad
        while True:      # triangles that hang on a moved corner go along, else they stretch over a letter
            c_={int(v) for k in bad for v in T[k]}; more={k for k,t in enumerate(T) if c_&set(t.tolist())}
            if more==bad: break
            bad=more
        bad=np.array(sorted(bad)); g=q.z.geo[0]; o_,sz,_=g['slots'][28]; vs=sorted(set(T[bad].ravel().tolist()))
        for v in vs: d[f.v+g['vd']+o_+sz*v:f.v+g['vd']+o_+sz*v+4]=packuv(*CLEAN)
        log['awnings'][nm]=dict(triangles=[int(x) for x in bad],corners=len(vs))
    log['triangles']={str(x.i):[len(x.g.tris),len(x.t)] for x in parts}; return bytes(d),log
def art_of(sd):
    import sunrise; return sunrise.faruv() if sd=='W' else ART
def bases(S): Q=lambda o:SM.u64(S,o)-SM.SYS; n=SM.u16(S,0x28); return [Q(Q(0x30)+8*i) for i in range(n)]
def name_at(S,s,h):
    V_=lambda o:SM.u64(S,o)-SM.SYS; t,tx=V_(s['at']+0x20),V_(s['at']+0x10)
    for k in range(S[t+1]):
        if SM.u32(S,t+8+8*k)==h: r=V_(tx+8*(SM.u32(S,t+12+8*k)>>2)); return V_(r+0x30) if r>=0 and SM.u64(S,r+0x30)>=SM.SYS else None
# where the awnings' picture 08bf1a27fa3dc3ed shows a letter (512 points, with 3 points of margin): boxes u0,v0,u1,v1
LETTERS=[(182,103,265,127),(109,130,133,213),(373,166,457,189),(189,238,273,266),(437,239,480,321),(496,255,512,321),(0,345,21,428),(187,373,270,399),(373,377,457,401)]
def red(U,T):
    """triangles whose place in the picture touches a letter (the picture repeats)"""
    o=[]
    for i,t in enumerate(T):
        q=U[t]*512; hit=False
        for a in range(-3,3):
            for b in range(-2,3):
                for l in LETTERS:
                    lo=(l[0]+512*a,l[1]+512*b); hi=(l[2]+512*a,l[3]+512*b)
                    if (q.max(0)<=lo).any() or (q.min(0)>=hi).any(): continue
                    P=[(x.astype(float),0*x) for x in q]
                    for k,c,low in((0,lo[0],False),(0,hi[0],True),(1,lo[1],False),(1,hi[1],True)): P=clip(P,k,c,low) if P else P
                    hit|=len(P)>=2
        if hit: o.append(i)
    return np.array(o,int)
def picture_of(m,i): return m.z.sh[m.parts[i][0]]['tex'].get(DIFF)
def cells(m,parts,sd,box,st=.05):
    """5 cm points of a wall face covered by triangles of these parts that lie in plane `box`: (covered?, place in the picture in points)"""
    a0,a1,z0,z1,pl=box; ax,u=(1,0) if sd=='S' else (0,1); X,Z=np.meshgrid(np.arange(a0+st/2,a1,st),np.arange(z0+st/2,z1,st)); hit=np.zeros(X.shape,int); W=np.zeros(X.shape+(2,))
    for i in parts:
        t=m.tri(i); U=np.array(zdr.uv(m.z,m.z.geo[i]),float)[m.parts[i][2]]*512; n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,ax]*(-1 if sd=='S' else 1)
        for k in np.nonzero((np.abs(t[...,ax]-pl).max(1)<.02)&(n>1e-7))[0]:
            p=t[k][:,[u,2]]; d=(p[1,1]-p[2,1])*(p[0,0]-p[2,0])+(p[2,0]-p[1,0])*(p[0,1]-p[2,1]); a=((p[1,1]-p[2,1])*(X-p[2,0])+(p[2,0]-p[1,0])*(Z-p[2,1]))/d; b=((p[2,1]-p[0,1])*(X-p[2,0])+(p[0,0]-p[2,0])*(Z-p[2,1]))/d; g=(a>=-1e-5)&(b>=-1e-5)&(a+b<=1+1e-5); hit+=g; w=a[...,None]*U[k,0]+b[...,None]*U[k,1]+(1-a-b)[...,None]*U[k,2]; W[g]=w[g]
    return hit>0,W
def check(ok,new,boards):
    """the made far file against the stock one, read back; ok(condition, text, more)"""
    old=stock('far'); ok(len(new)==len(old),'far: file as long as stock'); mine={0xE423B79B}|{h for _,h in AWN.values()}; Q=lambda d,o:struct.unpack_from('<Q',d,o)[0]-zdr.SYS; v=FILES['far'][2]; n,=struct.unpack_from('<H',old,0x28); same=0
    for i in range(n):
        h=struct.unpack_from('<I',old,Q(old,0x20)+4*i)[0]; b=Q(old,Q(old,0x30)+8*i)
        if h in mine: continue
        A,B_=load_at(old,v,b),load_at(new,v,b); same+=len(A.geo)==len(B_.geo) and A.sh==B_.sh and all(np.array_equal(zdr.pos(A,p),zdr.pos(B_,q)) and np.array_equal(zdr.tris(A,p),zdr.tris(B_,q)) and all(np.array_equal(zdr.stream(A,p,k),zdr.stream(B_,q,k)) for k in p['slots']) for p,q in zip(A.geo,B_.geo))
    ok(same==n-4,'far: the other %d far models of the file read the same, point by point'%(n-4),same); a,b=Far(old),Far(new); ok(a.z.box==b.z.box and len(a.parts)==len(b.parts),'far: box and number of parts as before')
    import make_far; w=make_far.letters(a); ok(len(w)==448 and len(make_far.letters(b))==0,'far: old letters are gone, none left as triangles'); keyof=lambda t:tuple(np.round(t.ravel()*200).astype(int)); S1={}
    for t in b.tri(1): S1[keyof(t)]=S1.get(keyof(t),0)+1
    K=[k for k in range(len(a.tri(1))) if k not in set(w.tolist())]; ok(len(b.tri(1))==len(K) and np.abs(a.tri(1)[K]-b.tri(1)).max()<1e-6,'far: every other triangle of that part stands as before')
    for i in range(len(a.parts)):
        if i in(0,1) or (i==4 and boards): continue
        ok(np.array_equal(a.tri(i),b.tri(i)) and a.z.sh[a.parts[i][0]]['tex']==b.z.sh[b.parts[i][0]]['tex'],'far: part %d as before'%i)
    ok(abs(area(a.tri(0)).sum()-area(b.tri(0)).sum())<.05,'far: part 0 has the same area, m2',(area(a.tri(0)).sum(),area(b.tri(0)).sum()))
    for sd,bx in(('S',(.1,27.9,3.,9.6,.01)),('E',(.1,13.7,3.,9.6,27.99))):
        h0,u0=cells(a,(0,),sd,bx); h1,u1=cells(b,(0,),sd,bx); r,sh=GHOST[sd]; inside=(u0[...,0]>r[0]+.5)&(u0[...,0]<r[2]-.5)&(u0[...,1]>r[1]+.5)&(u0[...,1]<r[3]-.5); edge=(u0[...,0]>r[0]-.5)&(u0[...,0]<r[2]+.5)&(u0[...,1]>r[1]-.5)&(u0[...,1]<r[3]+.5)&~inside
        ok(np.array_equal(h0,h1),'far, wall %s: covered as before, no hole'%sd,int((h0!=h1).sum())); ok((h0&inside).sum()>1000 and np.abs(u1-u0-np.array(sh))[h0&inside].max()<.2,'far, wall %s: where the old letters ghost it shows the wall one window further'%sd,np.abs(u1-u0-np.array(sh))[h0&inside].max()); ok(np.abs(u1-u0)[h0&~inside&~edge].max()<.2,'far, wall %s: all else looks at its old place'%sd); ok(not ((u1[...,0]>r[0]+.5)&(u1[...,0]<r[2]-.5)&(u1[...,1]>r[1]+.5)&(u1[...,1]<r[3]-.5)&h1).any(),'far, wall %s: nothing looks at the ghost any more'%sd)
    for nm,(key,h) in AWN.items():
        x,y=Far(old,h,key),Far(new,h,key); ux,uy=(np.array(zdr.uv(m.z,m.z.geo[0])) for m in(x,y)); T=x.parts[0][2]; ok(len(red(ux,T))>0 and len(red(uy,y.parts[0][2]))==0,'far, %s: no triangle shows a red letter'%nm,red(uy,T)); ok(np.array_equal(x.parts[0][1],y.parts[0][1]) and np.array_equal(T,y.parts[0][2]),'far, %s: form as before'%nm)
    if boards:
        name64,_=n64(); ok(picture_of(b,4)==name64(PIC),'far sign: part 4 looks at our picture'); t=b.tri(4); U=np.array(zdr.uv(b.z,b.z.geo[4]))[b.parts[4][2]]; o=a.tri(4); ok(np.abs(t[:len(o)]-o).max()<2e-3 and np.abs(U[:len(o)]-np.array(WHITE)).max()<1e-3,'far sign: the old white parts stand as before and look at the white spot')
        for sd,(a0,a1,z0,z1,out,back) in boards.items():
            A_=art_of(sd); ax,u=(1,0) if sd in'SW' else (0,1); f_=[k for k in range(len(o),len(t)) if np.abs(t[k][:,ax]-out).max()<3e-3]; nn=np.cross(t[f_][:,1]-t[f_][:,0],t[f_][:,2]-t[f_][:,0])[:,ax]*(-1 if sd in'SW' else 1); P=t[f_].reshape(-1,3); q=U[f_].reshape(-1,2); ok(len(f_)==2 and (nn>0).all() and np.abs(P[:,u].min()-a0)<3e-3 and np.abs(P[:,u].max()-a1)<3e-3 and np.abs(P[:,2].min()-z0)<3e-3 and np.abs(P[:,2].max()-z1)<3e-3,'far sign %s: board where the near one hangs, faces the street'%sd,(P.min(0),P.max(0)))
            ok(np.abs(q[:,0]-(A_[0]+(P[:,u]-a0)/(a1-a0)*(A_[2]-A_[0]))).max()<2e-3 and np.abs(q[:,1]-(A_[3]-(P[:,2]-z0)/(z1-z0)*(A_[3]-A_[1]))).max()<2e-3,'far sign %s: name upright, not mirrored, not stretched'%sd)
