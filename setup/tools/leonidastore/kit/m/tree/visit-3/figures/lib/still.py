"""The writer of all still models: a worn piece of the game (or a shape of our own) -> .zdr. One copy of what COSTUMES, RACE, ROOMS, WESTERN, WORK and visit-2\\static each had as static_items.py (newest = RACE / WORK), without fixed paths.
Holds no game data; what it writes does: only on the player's PC, never shipped.
The look: finished picture without print = the model only NAMES the game's four pictures; otherwise the mix of the clothing shader is painted once into one 512 picture of ours (bake.py), the other three stay named.
Frame of every file = the game's trophy prop_am_trophy_generic_06a (shader BCF03FC1); all points, triangles, names and boxes are replaced.
Cured here: a point's normal is stored in 2 x 10 bits (bit 31 set) or 2 x 8 bits (bit 31 clear, about 3 of 1,000 points). The five copies read the second sort as the first = single wrong bright or dark spots."""
import sys,os,json,math,struct,subprocess,time; sys.dont_write_bytecode=True
import numpy as np
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import sign_model as SM, zdr
from zdd import Z
from n64 import name64,joaat
D_,N_,S_,X_,PAL_=0xC8E8C282,0x1E77BF4C,0xC6F46E79,0x739E3D0D,0x2C8D7182; FLAT='59932052cc65cbee'      # FLAT = the game's own 4 x 4 stand-in for the second picture
FRAME='prop_am_trophy_generic_06a'; C={}
def setup(game,vicerpf,work,where,frame): C.update(game=game.rstrip('/')+'/',exe=vicerpf,work=work.rstrip('/')+'/',where=where,frame=frame); os.makedirs(C['work']+'raw',exist_ok=True); os.makedirs(C['work']+'pics',exist_ok=True)
def vice(*a): return subprocess.run([C['exe'],a[0],'--exe',C['game']+'game_scarlett_master.exe',*a[1:]],capture_output=True,creationflags=0x4000)
def cat(path):
    p=C['work']+'raw/'+path.split('/')[-1]
    if not os.path.exists(p):
        d=vice('cat',C['game']+path).stdout; assert d,'cannot read '+path; open(p+'.new','wb').write(d); os.replace(p+'.new',p)
    return p
def normals(w):
    w=w.astype(np.int64); t=(w>>31&1)==1; m=np.where(t,1023,255); return octdec((w&m)/m*1023.,((w>>np.where(t,10,8))&m)/m*1023.)
def octdec(a,b):
    x,y=a/1023*2-1,b/1023*2-1; z=1-abs(x)-abs(y); s=z<0; x,y=np.where(s,x-np.copysign(-z,x),x),np.where(s,y-np.copysign(-z,y),y); q=np.stack([x,y,z],-1); return q/np.linalg.norm(q,axis=-1,keepdims=True)
def octenc(n):
    x,y,z=n/abs(n).sum()
    if z<0: x,y=(1-abs(y))*math.copysign(1,x),(1-abs(x))*math.copysign(1,y)
    return round((x*.5+.5)*1023),round((y*.5+.5)*1023)
def nword(n,T,hand):
    a,b=octenc(n); x,y,z=octdec(np.array(a),np.array(b)); g=1. if z>=0 else -1.; k=-1/(g+z); e1=np.array((1+g*x*x*k,g*x*y*k,-g*x)); e2=np.array((x*y*k,g+y*y*k,-y))
    return 1<<31|hand<<30|(round(-math.degrees(math.atan2(T@e2,T@e1))*1024/360)&1023)<<20|b<<10|a
def tangents(p,uv,n,t):
    q,w=p[t],uv[t]; e1,e2=q[:,1]-q[:,0],q[:,2]-q[:,0]; d1,d2=w[:,1]-w[:,0],w[:,2]-w[:,0]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(abs(r)<1e-12,1e-12,r)[:,None]
    T=(e1*d2[:,1:]-e2*d1[:,1:])/r; B=(e2*d1[:,:1]-e1*d2[:,:1])/r; A=np.linalg.norm(np.cross(e1,e2),axis=1)[:,None]; st,sb=np.zeros_like(p),np.zeros_like(p)
    for k in range(3): np.add.at(st,t[:,k],T*A); np.add.at(sb,t[:,k],B*A)
    st-=n*(st*n).sum(1,keepdims=True); l=np.linalg.norm(st,axis=1,keepdims=True); st=np.where(l>1e-9,st/np.maximum(l,1e-9),[[1.,0,0]]); return st,((np.cross(n,st)*sb).sum(1)>0).astype(int)
def mesh(R):
    """[(points, normals, texture places, triangles, print places)] a level of detail, in the game's own axes (front -y, z up)"""
    z=Z(cat(R['path']),R['virtual']); out=[]
    for lod in range(4):
        P=[];N=[];U=[];V=[];T=[];o=0
        for g in z.geos:
            if g['lod']!=lod or g['d']!=0: continue
            t=z.tris(g)[0]; n=int(t.max())+1; D=z.decl(g); a,sz,fm=D[4]; assert (sz,fm)==(4,0x29),(sz,hex(fm)); w=np.frombuffer(bytes(z.d),'<u4',n,g['vd']+a).astype(int)
            P.append(z.pos(g,n)); N.append(normals(w)); U.append(z.uv(g,n)); k=29 if 29 in D else 28; a,sz,fm=D[k]
            V.append(np.frombuffer(bytes(z.d),'<i2',2*n,g['vd']+a).reshape(n,2)/8192. if sz==4 else np.frombuffer(bytes(z.d),'<f4',2*n,g['vd']+a).reshape(n,2).astype(float)); T.append(t+o); o+=n
        if P: out.append([np.concatenate(x) for x in (P,N,U,T,V)])
    return out
def cut(L,R):
    "opt part=front / back / left / right: a piece that is worn in two (chest patch and back patch) gives only that one"
    w=R.get('opt',{}).get('part')
    if not w: return L
    out=[]
    for P,N,U,T,V in L:
        a=int(w in('front','back')); m=(P[:,1 if a else 0].min()+P[:,1 if a else 0].max())/2; t=T[(P[T][:,:,1 if a else 0].mean(1)<m)==(w in('front','left'))]; k,i=np.unique(t,return_inverse=True); out.append([P[k],N[k],U[k],i.reshape(-1,3),V[k]])
    return out
def pose(L,R):
    """moves the worn shape to a place of its own. wall: back flat on y = 0, front to -y, middle in x and z. stand: feet on z = 0, middle in x and y."""
    P,N,U,T,_=L[0]; o=R.get('opt',{})
    if R['pose']=='wall' and 'depth' not in o:
        tri=P[T]; c=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); a=np.linalg.norm(c,axis=1); mid=tri.mean(1); m=(mid*a[:,None]).sum(0)/a.sum(); q=mid-m; w,v=np.linalg.eigh((q*a[:,None]).T@q); f=v[:,0]*(-np.sign(v[1,0]) or 1)      # thin way of the piece, looking away from the body
        up=np.array([0,0,1.]); up-=f*(up@f); up/=np.linalg.norm(up); M=np.stack([np.cross(-f,up),-f,up])      # new x, y (= into the wall), z
    else: M=np.eye(3)
    if R['pose']=='wall' and 'depth' not in o:      # a badge leans a little on the chest: turn it in its plane until left and right mirror each other best
        q=P@M.T; q=q[q[:,1]<np.median(q[:,1])+1e-4][:,[0,2]]; q=q-(q.min(0)+q.max(0))/2; best=(9e9,0)
        for a in np.radians(np.arange(-9,9.1,.5)):
            c,s_=math.cos(a),math.sin(a); w=q@np.array([[c,s_],[-s_,c]]); w[:,0]-=(w[:,0].min()+w[:,0].max())/2; e=np.sqrt(((w[:,None]*[-1,1]-w[None])**2).sum(-1).min(1)).mean(); best=min(best,(e,a))
        c,s_=math.cos(best[1]),math.sin(best[1]); M=np.array([[c,0,-s_],[0,1,0],[s_,0,c]])@M
    if 'rest' in o:      # a hat worn on a head leans back: turn it until its middle lies lowest, that is how it rests on a shelf. rest=0.9: judged by the highest 90 % (a chin strap hangs lower)
        k=P[P[:,2]>=np.quantile(P[:,2],0 if float(o['rest'])>=1 else 1-float(o['rest']))]; c=P[T].mean(1).mean(0); best=min(((c[1]*math.sin(a)+c[2]*math.cos(a))-(k[:,1]*math.sin(a)+k[:,2]*math.cos(a)).min(),a) for a in np.radians(np.arange(-30,30.1,.5))); a=best[1]; M=np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]])@M
    if 'pitch' in o: a=math.radians(float(o['pitch'])); M=np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]])@M
    q=P@M.T; lo,hi=q.min(0),q.max(0); s=np.array([(lo[0]+hi[0])/2,hi[1] if R['pose']=='wall' else (lo[1]+hi[1])/2,(lo[2]+hi[2])/2 if R['pose']=='wall' else lo[2]])
    if R['pose']=='hang': s[2]=hi[2]; s[1]=hi[1] if 'depth' in o else s[1]      # hang: origin at the top, z runs down
    L=[[x[0]@M.T-s,x[1]@M.T]+x[2:] for x in L]
    if 'depth' in o:      # an empty garment is flatter than a worn one: press it together towards its back
        d=float(o['depth']); 
        for x in L: x[0]=x[0]*[1,d,1]; x[1]=x[1]*[1,1/d,1]; x[1]=x[1]/np.linalg.norm(x[1],axis=1,keepdims=True)
    if 'cut' in o:       # nothing below the shelf (chin strap)
        for x in L: x[3]=x[3][(x[0][x[3]][:,:,2]>float(o['cut'])).all(1)]; k,i=np.unique(x[3],return_inverse=True); x[3]=i.reshape(-1,3); x[0],x[1],x[2],x[4]=x[0][k],x[1][k],x[2][k],x[4][k]
        z0=min(x[0][:,2].min() for x in L[:1])
        for x in L: x[0]=x[0]-[0,0,z0]
    return L
def after(L,R):
    """pair=gap: the two shoes of a pair side by side, gap metres between them, a little turned out. arms=degrees: the sleeves of a hanging shirt turned down round the shoulder (x0, z0)"""
    o=R.get('opt',{})
    if 'pair' in o:
        g=float(o['pair']); P0=L[0][0]
        for s in(-1,1):
            a=math.radians(4*s); c,q=math.cos(a),math.sin(a); M=np.array([[c,-q,0],[q,c,0],[0,0,1]]); r=P0[P0[:,0]*s>0]; mid=(r.min(0)+r.max(0))/2; mid[2]=0; e=((r-mid)@M.T)*[s,1,1]; dx=-e[:,0].min()+g/2
            for x in L:
                k=x[0][:,0]*s>0; x[0][k]=(x[0][k]-mid)@M.T+[s*dx,0,0]; x[1][k]=x[1][k]@M.T
    if 'arms' in o:
        a0=math.radians(float(o['arms'])); x0=float(o.get('sx',.19)); z0=float(o.get('sz',-.15)); w0=float(o.get('sw',.10))
        for x in L:
            P,N=x[0],x[1]; s=np.sign(P[:,0]); u=np.clip((abs(P[:,0])-x0+w0/2)/w0,0,1); u=u*u*(3-2*u); u=np.where(P[:,2]<float(o.get('hem',-9)),0,u); a=a0*u; c,q=np.cos(a),np.sin(a); X,Z_=abs(P[:,0])-x0,P[:,2]-z0; m=u>0
            P[:,0]=np.where(m,s*(x0+X*c+Z_*q),P[:,0]); P[:,2]=np.where(m,z0-X*q+Z_*c,P[:,2]); nx,nz=N[:,0]*s,N[:,2]; N[:,0]=np.where(m,s*(nx*c+nz*q),N[:,0]); N[:,2]=np.where(m,-nx*q+nz*c,N[:,2])
    return L
def both(x):
    """cloth open at the edge is seen from inside too: the same triangles again, turned round (the game's cloth props do that)"""
    P,N,U,T,V=x; n=len(P); return [np.r_[P,P],np.r_[N,-N],np.r_[U,U],np.r_[T,T[:,::-1]+n],np.r_[V,V]]
def is_open(x):
    P,T=x[0],x[3]; _,i=np.unique(P.round(5),axis=0,return_inverse=True); t=i.ravel()[T]; e=np.sort(np.r_[t[:,:2],t[:,1:],t[:,[2,0]]],1); _,c=np.unique(e,axis=0,return_counts=True); return (c==1).sum()/len(c)
def write(R,L,tex,out):
    raw=cat(C['frame'][0]); v=C['frame'][1]; src=open(raw,'rb').read(); z=zdr.load(src,v); S=bytearray(src[:v]); G=src[v:]; sp=lambda o:SM.u64(S,o)-SM.SYS
    old=(FRAME+'.#dr\0').encode(); assert S.count(old)==1 and len(R['name'])<=len(FRAME); i=S.find(old); S[i:i+len(old)]=(R['name'].encode()+b'.#dr\0').ljust(len(old),b'\0')
    sh=z.sh[0]; ta,tx=sp(sh['at']+0x20),sp(sh['at']+0x10)
    for k in range(sh['nt']):
        h=SM.u32(S,ta+8+8*k); o=tx+8*(SM.u32(S,ta+12+8*k)>>2)
        if h==PAL_:      # the small colour table inside the file: all white (colour stays as in the picture), under a name of ours (the way of our walls, seen in the game)
            q=sp(sp(o)+0x30); oh,oj=bytes(S[q+8:q+16]),bytes(S[q-8:q-4]); pn=R['name']+'_pal'
        if h in tex: q=sp(sp(o)+0x30); struct.pack_into('<Q',S,q+8,int(tex[h][0],16)); struct.pack_into('<I',S,q-8,tex[h][1])
    assert S.count(oh)>=1 and S.count(oj)>=1,(S.count(oh),S.count(oj)); S[:]=S.replace(oh,struct.pack('<Q',name64(pn))).replace(oj,struct.pack('<I',joaat(pn)))
    tab=sp(0xB0); L3,L4,L0=sp(tab+0x30),sp(tab+0x40),sp(tab); new={}; box=[np.array([9e9]*3),np.array([-9e9]*3)]
    for li,(po) in enumerate((0x50,0x58)):
        P,N,U,T,_=L[min(li,len(L)-1)]; model=sp(sp(sp(po))); g=SM.Part(S,G,sp(sp(model+8))); g.head=bytearray(g.head)
        for k in range(3):
            q=P[:,g.order[k]]; lo=math.floor(q.min()*1024)/1024; struct.pack_into('<f',g.head,0x60+4*k,lo); struct.pack_into('<f',g.head,0x70+4*k,max((q.max()-lo)/((1<<(24,24,16)[k])-2),1e-9))
        g.lo,g.scale=struct.unpack_from('<3f',g.head,0x60),struct.unpack_from('<3f',g.head,0x70)
        U=np.where(abs(U)>=3.99,U-np.round(U),U)      # a stray far point; the picture repeats, whole numbers do not matter
        A,hand=tangents(P,U,N,T); n=len(P); assert n<65536 and abs(U).max()<4
        st={0:[g.pack(q) for q in P],4:[struct.pack('<I',nword(a,b,int(c))) for a,b,c in zip(N,A,hand)],24:[bytes((255,255,c,255)) for c in R['cols'][li]] if 'cols' in R else [b'\xff\xff\0\xff']*n,28:[struct.pack('<2h',*(int(round(c*8192)) for c in q)) for q in U]}
        assert [k for k,*_ in g.slots]==[0,4,24,28] and all(x is not None for x in st[0]); vb=bytearray(g.head); off={}; at=128; was={o:k for k,o,*_ in g.slots}
        for k,o,w,_ in g.slots: off[k]=at; at+=n*w
        for w in range(0,92,4):
            x=SM.u32(vb,w)
            if x: struct.pack_into('<I',vb,w,off[was[x>>7]]<<7|x&127)
        for k in off: vb+=b''.join(st[k])
        pos=[g.unpack(b) for b in st[0]]; ib,nc,nt,nr=SM.clusters(pos,[tuple(int(q) for q in t) for t in T])
        for k,o in off.items(): struct.pack_into('<I',S,g.fmt+4*k,o)
        words=sum(w for _,_,w,_ in g.slots)//4; struct.pack_into('<I',S,g.fmt+0x138,n<<10|words<<4|SM.u32(S,g.fmt+0x138)&15); struct.pack_into('<I',S,g.vb+8,len(vb)//4); struct.pack_into('<I',S,g.ib+8,len(ib)//4)
        struct.pack_into('<II',S,g.desc+8,nc|nt<<16,nr<<8); struct.pack_into('<Q',S,g.at+0x30,SM.fnv(bytes(vb)+ib)&~0xFF); new[g.vd]=bytes(vb); new[g.id]=ib
        q=np.array(pos); lo,hi=q.min(0),q.max(0); struct.pack_into('<8f',S,sp(model+0x18),*lo,lo[0],*hi,hi[0]); struct.pack_into('<20f',S,L4+80*li,*(lo-.001),0,*(hi+.001),0,1,0,0,0,0,1,0,0,0,0,1,0); box=[np.minimum(box[0],lo),np.maximum(box[1],hi)]
        t=T; w=U[t]; e,f=P[t][:,1]-P[t][:,0],P[t][:,2]-P[t][:,0]; d,c=w[:,1]-w[:,0],w[:,2]-w[:,0]; struct.pack_into('<4f',S,L0+16*li,np.linalg.norm(np.cross(e,f),axis=1).sum()/max(abs(d[:,0]*c[:,1]-d[:,1]*c[:,0]).sum(),1e-9),0,0,0)
    lo,hi=box[0]-.001,box[1]+.001; mid=(lo+hi)/2; r=math.dist(lo,hi)/2; struct.pack_into('<4f',S,0x20,*mid,r); struct.pack_into('<3f',S,0x30,*lo); struct.pack_into('<3f',S,0x40,*hi); struct.pack_into('<f',S,0x70,max(2.5,12*r))
    po=next(o for o in range(0,len(S)-7,8) if SM.u32(S,o)==0x982 and SM.GFX<=SM.u64(S,o+8)<SM.GFX+len(G)); new[SM.u64(S,po+8)-SM.GFX]=b''.join(bytes(c)+b'\xff' for c in R['table']).ljust(SM.u32(S,po-8),b'\xff') if 'table' in R else (bytes(R['pal'])+b'\xff' if 'pal' in R else b'\xff'*4)*(SM.u32(S,po-8)//4)
    ptrs=[o for o in range(0,len(S)-7,8) if SM.GFX<=SM.u64(S,o)<SM.GFX+len(G)]; Q=sorted({SM.u64(S,o)-SM.GFX for o in ptrs}); assert set(Q)==set(new),(Q,list(new)); o2=bytearray(); to={}
    for t in Q: o2+=bytes(-len(o2)%16); to[t]=len(o2); o2+=new[t]
    S+=bytes(11408-len(S)); o2+=bytes(-len(o2)%0x10000)      # 11,408 = virtual size of the archive entry the packing tool takes as its pattern
    for o in ptrs: struct.pack_into('<Q',S,o,SM.GFX+to[SM.u64(S,o)-SM.GFX])
    open(out,'wb').write(bytes(S)+bytes(o2)); return dict(name=R['name'],item=R['item'],key64='%016x'%name64(R['name']),virtual=len(S),bytes=len(S)+len(o2),points=len(L[0][0]),triangles=len(L[0][3]),far=len(L[min(1,len(L)-1)][3]),box=[lo.round(4).tolist(),hi.round(4).tolist()],pictures={'%08X'%k:x[0] for k,x in tex.items()})
def pic(k,S=None):
    """a picture of the game by its number, as 0..1 numbers; the store it lies in comes from the recipe"""
    if not k or k not in C['where']: return None
    real,store=C['where'][k]; p=C['work']+'pics/'+real+'.png'
    if not os.path.exists(p):
        import tempfile,glob,shutil; t=tempfile.mkdtemp(dir=C['work']); vice('convert',C['game']+store+'/'+real,'-o',t); f=glob.glob(t+'/**/*.png',recursive=True); assert f,('picture not found',k,store); shutil.move(f[0],p); shutil.rmtree(t)
    a=Image.open(p).convert('RGBA'); a=a.resize((S,S),Image.BICUBIC) if S else a; return np.asarray(a,np.float32)/255
def islands(T,n):
    """number of the loose part each point belongs to. A garment is cut open where its picture has a seam, so a loose part = one piece of the picture"""
    c=np.arange(n)
    while 1:
        m=c[T].min(1); k=c.copy(); [np.minimum.at(k,T[:,q],m) for q in range(3)]; k=k[k]
        if (k==c).all(): return c
        c=k
def thin(x,cell,far=.06):
    """far view: points in one small cell become one, but only points of the same piece of the picture: joined over a seam, one triangle ran across the whole picture (found 2026-12-26). All pieces that meet in a cell share one place, so no seam opens. far = the most two joined points may lie apart in the picture"""
    P,N,U,T,V=x; T=np.asarray(T); c=np.unique(np.round(P/cell).astype(int),axis=0,return_inverse=True)[1].ravel(); n=len(P); u=np.round(U/far).astype(int)
    f=np.full(c.max()+1,-1); f[c[::-1]]=np.arange(n)[::-1]; at=P[f[c]]                                   # the place of a cell = its first point, as before
    k=np.unique(np.column_stack([c,islands(T,n),u,N[:,1]>0]),axis=0,return_inverse=True)[1].ravel(); o=np.lexsort((((P-at)**2).sum(1),k)); g=np.full(k.max()+1,-1); g[k[o[::-1]]]=o[::-1]      # of each group the point nearest to that place
    P2=at; t=g[k][T]; q=c[t]; t=t[(q[:,0]!=q[:,1])&(q[:,1]!=q[:,2])&(q[:,0]!=q[:,2])]
    return pack(P2,N,U,t) if len(t) else x
def share(P,U,T):
    """surface on the piece per surface in the picture, the number the game picks the level of a picture by"""
    w=U[T]; e,f=P[T][:,1]-P[T][:,0],P[T][:,2]-P[T][:,0]; d,c=w[:,1]-w[:,0],w[:,2]-w[:,0]; return np.linalg.norm(np.cross(e,f),axis=1).sum()/max(abs(d[:,0]*c[:,1]-d[:,1]*c[:,0]).sum(),1e-9)
def far(x):
    """far shape of a figure part: 12 mm cells, finer ones for small parts (gloves, shoes) until its surface per picture is the near one's within a fifth"""
    a=share(x[0],x[2],x[3])
    for cell in(.012,.009,.006,.004,.003):
        y=thin(x,cell); b=share(y[0],y[2],y[3])/a
        if .8<b<1.25: return y
    return x
def pack(P,N,U,T): k,i=np.unique(T,return_inverse=True); return [P[k].astype(float),N[k].astype(float),U[k].astype(float),i.reshape(-1,3),U[k].astype(float)]
def pictures(R,painted):
    """the four pictures the model names; painted = name of our own picture or None"""
    tex={}
    for h,k in((D_,'d'),(N_,'n'),(S_,'s'),(X_,'x')):
        v=R['tex'].get(k)
        if not v and (k=='x' or k=='d' and painted): v=FLAT
        assert v,(R['name'],'no picture',k); tex[h]=(v,0xb2307b84 if v==FLAT else R.get('joaat',{}).get(k,0))
    if painted: tex[D_]=('%016x'%name64(painted),joaat(painted))
    return tex
