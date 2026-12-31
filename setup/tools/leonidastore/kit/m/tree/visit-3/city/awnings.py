"""Our LO mark on the awnings, near and far. KIND = which of the three drawings: a = LO on the hanging edge, b = LO large on the slope, c = green cloth, brass hem line, LO on the slope.
Near (cloth1..3): part 1, the strip that carried the red letters, stays / is put back and looks at our picture ws_effete_pic_awning; all in place, file size as stock.
 The strip's points stand on the columns and rows of the hanging edge (part 2) and keep their own stock cloth bindings (slot 20), so it moves with it. The slope (part 0) has no cloth points at all, there the bindings are 0.
 c also: the colour table inside the model (parameter 2C8D7182) turns green, the edge takes its own picture ws_effete_pic_awnhem and the white column of the table.
Far (three small models in far.zdd): stock triangles, the faces to the street at their stock places in the picture, the thin sides at a clean spot; only the picture is ours (ws_effete_pic_awnfar), drawn from the near models, so near and far show the same mark at the same place.
python awnings.py pictures <folder> [a|b|c] -> the pictures. Files: near(), far(); shell/outside.py uses them."""
import sys; from far import *
import sign_model as SM, far_sign as F
from PIL import Image,ImageDraw,ImageFilter
KIND='c'; CLOTH=('cloth1','cloth2','cloth3'); DIFF=0xC8E8C282; PAL=0x2C8D7182
PIC=dict(mark='ws_effete_pic_awning',hem='ws_effete_pic_awnhem',far='ws_effete_pic_awnfar'); OLD=dict(mark=0x65a435adcd090d75,hem=0xe88696b1ba7f5731,far=0x08bf1a27fa3dc3ed)
BRASS=(.88,.62,.26); GREEN=(.018,.062,.042)      # linear, as our board outside (site/outside/own.json)
GAIN=.50                                          # cloth against the board
TEXT=.39                                          # the stock cloth picture (grey), mean, linear
UV0,UV1,VV0,VV1=.0011,.9995,.0117,.8931          # where the strip looks in its picture (stock)
HEM=(2.470,2.488)                                  # the brass line, height in the building's frame
SLOPE=(3.17,3.52,3.89)
srgb=lambda c:np.where(np.asarray(c,float)<=.0031308,np.asarray(c,float)*12.92,1.055*np.clip(np.asarray(c,float),0,1)**(1/2.4)-.055); lin=lambda c:np.where(np.asarray(c,float)<=.04045,np.asarray(c,float)/12.92,((np.asarray(c,float)+.055)/1.055)**2.4)
# ---- the drawing
def shapes(kind):
    """the brass of one strip: [(outline, holes)] in metres, middle of the strip = 0, 0. src/lo_mark.json = the pair L, O of lo-logo-1/marks.py mark_5(), capitals .225 high"""
    cap,line=dict(a=(.205,.009),b=(.50,.016),c=(.42,.0145))[kind]; k=cap/.225; o=[(np.array(p),[np.array(h) for h in q]) for p,q in json.load(open(J('src','lo_mark.json')))]; y=min(p[:,1].min() for p,_ in o)-.029
    o.append((np.array([(-.22,y-line/k),(.22,y-line/k),(.22,y),(-.22,y)]),[])); q=np.concatenate([p for p,_ in o]); m=(q.min(0)+q.max(0))/2; return [((p-m)*k,[(h-m)*k for h in hs]) for p,hs in o]
def size(kind): return (1.1705,.2585) if kind=='a' else (1.1705,.8135)
def alpha(kind,n=512,K=4):
    """cover of the brass in the n x n picture the strip looks at"""
    W,H=size(kind); N=n*K; im=Image.new('L',(N,N),0); d=ImageDraw.Draw(im); T=lambda q:[((UV0+(x/W+.5)*(UV1-UV0))*N,(VV0+(.5-y/H)*(VV1-VV0))*N) for x,y in q]
    for p,hs in shapes(kind): d.polygon(T(p),fill=255); [d.polygon(T(h),fill=0) for h in hs]
    return np.asarray(im,float).reshape(n,K,n,K).mean((1,3))/255
def pic_mark(kind,n=512):
    a=alpha(kind,n); o=np.zeros((n,n,4)); o[...,:3]=srgb(BRASS); o[...,3]=a; return Image.fromarray(np.rint(o*255).astype('u1'),'RGBA')
rng=lambda s:np.random.default_rng(s)
def weave(n,s=7,amp=.05):
    """our own faint unevenness of cloth, 1 = no change, repeats at the edges"""
    k=np.fft.fftfreq(n)[:,None]**2+np.fft.fftfreq(n)[None]**2; z=np.real(np.fft.ifft2(np.fft.fft2(rng(s).normal(size=(n,n)))*np.exp(-k*3000))); return 1+amp*z/z.std()
def cloth(kind): return np.array(GREEN)*GAIN if kind=='c' else np.array((.0152,.0144,.0140))      # colour the cloth shows, linear
def pic_hem(n=512):
    """the hanging edge of c: v .815 to .996 = top to bottom"""
    v=(np.arange(n)+.5)/n; z=2.792-(v-.8152)/(.9959-.8152)*(2.792-2.463); w=np.clip(np.minimum(z-HEM[0],HEM[1]-z)/(.33/.18/n)+.5,0,1)[:,None,None]; o=cloth('c')*weave(n)[...,None]; o=o*(1-w)+np.array(BRASS)*w; return Image.fromarray(np.rint(srgb(o)*255).astype('u1'),'RGB')
# ---- the near models
def record(m,part,slot,old):
    import importlib; sys.path.append(J('..','shell')) if J('..','shell') not in sys.path else None; WM=importlib.import_module('writem'); s=m.z.sh[m.z.geo[part]['shader']]; o=WM.names(m.z,s)[slot]
    use=[(i,h) for i,q in enumerate(m.z.sh) for h,r in WM.names(m.z,q).items() if r==o]; assert use==[(m.z.geo[part]['shader'],slot)] and SM.u64(m.d,o+8)==old,(use,hex(SM.u64(m.d,o+8))); return o
def rename(d,o,n): name64,joaat=F.n64(); struct.pack_into('<Q',d,o+8,name64(n)); struct.pack_into('<I',d,o-8,joaat(n))
def side(P): return 'E' if P[:,0].min()>27 else 'S'
def stream_at(m,i,k,v): g=m.z.geo[i]; o,z,_=g['slots'][k]; return m.v+g['vd']+o+z*v,z
def palette(m):
    """(offset in the file, columns) of the model's colour table"""
    q=m.z.sh[0]['tex'][PAL]; S=m.d; t=[]
    for k in range(0,m.v-7,8):
        if SM.u64(S,k)==q: t+=[x-0x30 for x in range(0,m.v-7,8) if SM.u64(S,x)==SM.SYS+k-8]
    t=[x for x in t if SM.u64(S,x+0x18)>=SM.GFX and SM.u32(S,x+8)]; assert len(set(t))==1; t=t[0]; w=SM.u16(S,t+0x38); assert (w>>3)*8//(1<<(8-(w&7)))==1; return m.v+SM.u64(S,t+0x18)-SM.GFX,1<<(8-(w&7))
def white(m):
    o,c=palette(m); k=[i for i in range(c) if bytes(m.d[o+4*i:o+4*i+3])==b'\xff\xff\xff']; assert len(k)==1; return k[0]
METAL=lambda u,v:(u>.80)|((u>.44)&(v<.215))      # places of the cloth picture that show metal
def columns(m):
    """columns of the colour table: (cloth, metal)"""
    a=set(); b=set()
    for i in(0,2):
        c=zdr.stream(m.z,m.z.geo[i],24)[:,2]; U=np.array(zdr.uv(m.z,m.z.geo[i]),float); T=m.parts[i][2]; w=METAL(U[T][...,0].mean(1),U[T][...,1].mean(1)); a|=set(c[T[~w]].ravel().tolist()); b|=set(c[T[w]].ravel().tolist())
    return a,b
def strips(m):
    """points of each strip of part 1, by awning: rows top to bottom, columns left to right -> [5 x 3 point numbers]"""
    P=m.parts[1][1]; u=1 if side(P)=='E' else 0; o=[]
    for k in np.array_split(np.argsort(P[:,u],kind='stable'),len(P)//15):
        c=np.array_split(k,5); o.append([[int(x) for x in q[np.argsort(-P[q,2])]] for q in c])
    return o,u
def rebox(a):
    """points of a part in a new box; as many points as before, so every stream keeps its place"""
    g=a.g; h=bytearray(g.head); assert len(a.p)==g.n and len(a.t)==len(g.tris)
    for k in range(3): q=[p[g.order[k]] for p in a.p]; lo=math.floor(min(q)*1024)/1024; struct.pack_into('<f',h,0x60+4*k,lo); struct.pack_into('<f',h,0x70+4*k,max((max(q)-lo)/((1<<(24,24,16)[k])-2),1e-9))
    g.lo,g.scale=struct.unpack_from('<3f',h,0x60),struct.unpack_from('<3f',h,0x70); a.st[0]=[g.pack(p) for p in a.p]; a.off={k:o for k,o,*_ in g.slots}; vb=bytes(h)+b''.join(b''.join(a.st[k]) for k,*_ in sorted(g.slots,key=lambda x:x[1])); assert all(o==128+g.n*sum(z for _,o2,z,_ in g.slots if o2<o) for _,o,_,_ in g.slots)
    a.vb=vb; a.pos=[g.unpack(b) for b in a.st[0]]; a.ibuf,a.nc,a.nt,a.nr=SM.clusters(a.pos,a.t)
def near(n,kind=None):
    """-> the file. None = stock letters' strip empty (as the store had it before)"""
    kind=kind or KIND; m=Model(n); d=m.d; rename(d,record(m,1,DIFF,OLD['mark']),PIC['mark'])
    if kind!='a':
        a=F.New(m,1) if hasattr(m,'base') else (setattr(m,'base',0),F.New(m,1))[1]; S_,u=strips(m); P0=m.parts[0][1]; z0=m.z.geo[0]; N0=zdr.stream(m.z,z0,4); C0=zdr.stream(m.z,z0,24); T0=m.parts[0][2]; out=np.array((0,-1.,0)) if u==0 else np.array((1.,0,0)); ax=1-u
        fn=np.zeros_like(P0); t=P0[T0]; f=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); [np.add.at(fn,T0[:,j],f) for j in range(3)]; fn/=np.maximum(np.linalg.norm(fn,axis=1),1e-12)[:,None]
        for s in S_:
            for col in s:
                uu=m.parts[1][1][col[0],u]; q=[]
                for z in SLOPE[::-1]:      # the slope's own point: same column, that row, the face to the street
                    k=[v for v in range(len(P0)) if abs(P0[v,u]-uu)<.012 and abs(P0[v,2]-z)<.03 and fn[v]@out>.5 and fn[v][2]>.2]; assert k,(n,uu,z); q.append(max(k,key=lambda v:P0[v]@out))
                L=np.r_[0,np.cumsum([np.linalg.norm(P0[q[i+1]]-P0[q[i]]) for i in range(2)])]
                for i,(v,w) in enumerate(zip(col,q)):
                    a.p[v]=tuple(map(float,(world(P0[w]+fn[w]*.005)-m.at[0])@m.R)); a.st[0][v]=None; a.st[4][v]=bytes(N0[w]); a.st[20][v]=bytes(16); c=bytearray(C0[w]); c[2]=0; c[3]=255; a.st[24][v]=bytes(c); U=struct.unpack('<2h',a.st[28][v]); a.st[28][v]=struct.pack('<2h',U[0],round((VV0+L[i]/L[2]*(VV1-VV0))*8192))
        g=a.g; a.t=[t if np.cross(*(np.array(a.p[t[j]])-np.array(a.p[t[0]]) for j in(1,2)))@(m.R.T@np.array((out[0]*C5-out[1]*S5,out[0]*S5+out[1]*C5,0)))>0 else (t[0],t[2],t[1]) for t in a.t]; vl,il=g.vlen,g.ilen; rebox(a); assert len(a.vb)<=vl and len(a.ibuf)<=il,(len(a.vb),vl,len(a.ibuf),il); a.vb+=bytes(vl-len(a.vb)); a.ibuf+=bytes(il-len(a.ibuf)); a.at_v=a.at_i=(); S=bytearray(d[:m.v]); a.write(S,g.vd,g.id); d[:m.v]=S; d[m.v+g.vd:m.v+g.vd+vl]=a.vb; d[m.v+g.id:m.v+g.id+il]=a.ibuf
    if kind=='c':
        o,c=palette(m); w=white(m); ca,cb=columns(m); assert not ca&cb,(n,'columns of cloth and metal',ca&cb); e=np.frombuffer(bytes(d[o:o+4*c]),'u1').reshape(c,4)[:,:3]/255; cc=zdr.stream(m.z,m.z.geo[0],24)[:,2]; ref=np.mean([lin(e[k]).mean() for k in cc if k in ca])
        for k in ca-{w}: d[o+4*k:o+4*k+3]=bytes(np.rint(srgb(np.clip(lin(e[k]).mean()/ref*cloth('c')/TEXT,0,1))*255).astype('u1'))
        rename(d,record(m,2,DIFF,OLD['hem']),PIC['hem'])
        for v in range(len(m.parts[2][1])): q,_=stream_at(m,2,24,v); d[q+2]=w
    d=bytes(d); assert len(d)==FILES[n][3]; return d
# ---- the far models
def front(kind,sd):
    """strips of the near models in the building's frame: [(u0,u1,[z rows top to bottom],[v of the rows])]"""
    o=[]
    for n in CLOTH:
        m=Model(n,near(n,kind)); P=m.parts[1][1]
        if side(P)!=sd: continue
        U=np.array(zdr.uv(m.z,m.z.geo[1]),float)
        for s in strips(m)[0]: o.append((P[s[0],strips(m)[1]].mean(),P[s[4],strips(m)[1]].mean(),[float(P[[c[i] for c in s],2].mean()) for i in range(3)],[float(U[[c[i] for c in s],1].mean()) for i in range(3)]))
    return o
def pic_far(kind=None,n=512,K=4):
    """bake: every texel a far awning looks at -> its place in the street -> cloth, hem line, mark"""
    kind=kind or KIND; N=n*K; A=alpha(kind,1024,2); base=cloth(kind)*weave(n,11,.04)[...,None]; cov=np.zeros((N,N)); hit=np.zeros((N,N),'u1'); two=0
    for nm,(key,h) in F.AWN.items():
        f=Far(None,h,key); sd='E' if 'east' in nm else 'S'; u=1 if sd=='E' else 0; FR=front(kind,sd); T=f.parts[0][2]; P=f.parts[0][1]; U=np.array(zdr.uv(f.z,f.z.geo[0]),float); out=np.array((0,-1.,0)) if u==0 else np.array((1.,0,0))
        for t in T:
            q=P[t]; nn=np.cross(q[1]-q[0],q[2]-q[0]); ln=np.linalg.norm(nn)
            if ln<1e-6 or nn@out/ln<.25: continue
            flat=nn@out/ln>.97
            if kind=='a' and not flat or kind=='b' and flat: continue
            p=U[t]*N; lo=np.floor(p.min(0)).astype(int); hi=np.ceil(p.max(0)).astype(int); X,Y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5); dd=(p[1,1]-p[2,1])*(p[0,0]-p[2,0])+(p[2,0]-p[1,0])*(p[0,1]-p[2,1])
            if abs(dd)<1e-6: continue
            a=((p[1,1]-p[2,1])*(X-p[2,0])+(p[2,0]-p[1,0])*(Y-p[2,1]))/dd; b=((p[2,1]-p[0,1])*(X-p[2,0])+(p[0,0]-p[2,0])*(Y-p[2,1]))/dd; g=(a>=-1e-6)&(b>=-1e-6)&(a+b<=1+1e-6); W=a[...,None]*q[0]+b[...,None]*q[1]+(1-a-b)[...,None]*q[2]; c=np.zeros(X.shape)
            for u0,u1,zr,vr in FR if flat==(kind=='a') else ():
                x=(W[...,u]-u0)/(u1-u0); z=W[...,2]; k=(x>0)&(x<1)&(z<zr[0])&(z>zr[2]); vv=np.interp(-z,[-r for r in zr],vr); c=np.where(k,A[np.clip((vv*1024).astype(int),0,1023),np.clip(((UV0+x*(UV1-UV0))*1024).astype(int),0,1023)],c)
            if kind=='c' and flat: z=W[...,2]; zb=q[:,2].min(); c=np.maximum(c,((z>zb+HEM[0]-2.463)&(z<zb+HEM[1]-2.463)))      # the far edge ends where the near one ends, or its line goes along
            yy,xx=(Y[g]-.5).astype(int)%N,(X[g]-.5).astype(int)%N; two+=int(((hit[yy,xx]>0)&(np.abs(cov[yy,xx]-c[g])>.5)).sum()); cov[yy,xx]=np.maximum(cov[yy,xx],c[g]); hit[yy,xx]=1
    c=cov.reshape(n,K,n,K).mean((1,3))[...,None]; o=base*(1-c)+np.array(BRASS)*c; im=Image.fromarray(np.rint(srgb(o)*255).astype('u1'),'RGB'); im.info['twice']=two; return im
def edges(f,sd):
    """points of a far awning that only its sides and underside use, not the faces to the street"""
    P,T=f.parts[0][1],f.parts[0][2]; out=np.array((0,-1.,0)) if sd=='S' else np.array((1.,0,0)); q=P[T]; n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); fr=n@out>.25*np.maximum(np.linalg.norm(n,axis=1),1e-9); a={int(v) for t in T[~fr] for v in t}; b={int(v) for t in T[fr] for v in t}; assert not a&b,'a point of side and front'; return sorted(a)
def far(d,kind=None):
    """the far file (as far_sign.build left it) with stock awnings that look at our picture. All three small models share one record or have one each; no other model reads it"""
    kind=kind or KIND; d=bytearray(d); s=stock('far'); v=FILES['far'][2]; mine={h for _,h in F.AWN.values()}; R=set()
    for nm,(key,h) in F.AWN.items():
        f=Far(s,h,key); g=f.z.geo[0]; o,z,_=g['slots'][28]; a=v+g['vd']+o; d[a:a+z*g['n']]=s[a:a+z*g['n']]
        for v_ in edges(f,'E' if 'east' in nm else 'S'): d[a+z*v_:a+z*v_+4]=F.packuv(*F.CLEAN)      # thin sides lie across other marks in the picture
        r=F.name_at(bytes(d[:v]),f.z.sh[f.parts[0][0]],DIFF); assert SM.u64(d,r+8)==OLD['far']; R.add(r)
    B=F.bases(d[:v]); n,=struct.unpack_from('<H',d,0x28); H_=[struct.unpack_from('<I',d,SM.u64(d,0x20)-SM.SYS+4*i)[0] for i in range(n)]
    for b,h in zip(B,H_):
        if h not in mine: assert not any(F.name_at(bytes(d[:v]),q,k) in R for q in load_at(bytes(d),v,b).sh for k in q['tex']),'another far model reads that record'
    for r in R: rename(d,r,PIC['far'])
    return bytes(d)
def pictures(folder,kind=None):
    kind=kind or KIND; os.makedirs(folder,exist_ok=True); o={}; h=folder+'/awnhem.png'; os.path.exists(h) and os.remove(h)
    for k,im in(('mark',pic_mark(kind)),('far',pic_far(kind)),*([('hem',pic_hem())] if kind=='c' else [])): o[PIC[k]]=f'{folder}/{PIC[k][14:]}.png'; im.save(o[PIC[k]])
    return o
def check(ok,new,far0,far1,kind=None,pic=None):
    """near files {name: bytes}, the far file before and after, read back against the stock files. ok(condition, text, more). pic = folder with the pictures the store really packs"""
    kind=kind or KIND; name64,_=F.n64(); tex=lambda m,i:m.z.sh[m.parts[i][0]]['tex'].get(DIFF); PF=np.asarray(Image.open(pic+'/awnfar.png').convert('RGB') if pic else pic_far(kind),float)/255; PM=np.asarray(Image.open(pic+'/awning.png').convert('RGBA') if pic else pic_mark(kind),float)/255; ok(PF.shape==(512,512,3) and PM.shape==(512,512,4),'awnings: pictures are 512 x 512'); ref=alpha(kind); ok(np.abs(PM[...,3]-ref).mean()<.01,'awnings: the packed picture is the drawing chosen'); ST={}
    for n in CLOTH:
        a,b=Model(n),Model(n,new[n]); ok(len(b.d)==FILES[n][3],n+': file as long as stock'); ok(len(a.parts)==len(b.parts) and a.z.box==b.z.box,n+': box and parts as stock'); ok(all(np.array_equal(a.tri(i),b.tri(i)) and np.array_equal(np.array(zdr.uv(a.z,a.z.geo[i])),np.array(zdr.uv(b.z,b.z.geo[i]))) for i in(0,2)),n+': cloth has its stock form and places')
        ok(tex(b,1)==name64(PIC['mark']) and tex(b,0)==OLD['hem'] and tex(b,2)==(name64(PIC['hem']) if kind=='c' else OLD['hem']),n+': strip looks at our mark, cloth at its picture',[hex(tex(b,i) or 0) for i in range(3)]); ok(not any(OLD['mark'] in q['tex'].values() for q in b.z.sh),n+': EFFETE picture nowhere')
        P=b.parts[1][1]; t=b.tri(1); U=np.array(zdr.uv(b.z,b.z.geo[1]),float); s_,u=strips(b); sd='E' if u else 'S'; out=np.array((1.,0,0)) if u else np.array((0,-1.,0)); nn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); ok((np.linalg.norm(nn,axis=1)>1e-6).all() and (nn@out>0).all(),n+': whole strip there, faces the street'); W,H=size(kind); C=zdr.stream(b.z,b.z.geo[1],20); P2=b.parts[2][1]; P0=b.parts[0][1]; T0=b.tri(0); f=np.cross(T0[:,1]-T0[:,0],T0[:,2]-T0[:,0]); f/=np.maximum(np.linalg.norm(f,axis=1),1e-12)[:,None]
        for k,s in enumerate(s_):
            g=np.array(s); q=P[g]; w=U[g]; x=(q[4,0,u]-q[0,0,u])/(w[4,0,0]-w[0,0,0])*(UV1-UV0); arc=np.linalg.norm(np.diff(q[2],axis=0),axis=1).sum()/(w[2,2,1]-w[2,0,1])*(VV1-VV0); ok(abs(x/W-1)<.02 and abs(arc/H-1)<.02,n+' strip %d: mark not mirrored, upright, not stretched'%k,(x,W,arc,H)); mid=q[...,u].mean(); aw=[c for c in np.split(np.sort(P2[:,u]),np.nonzero(np.diff(np.sort(P2[:,u]))>1)[0]+1) if c[0]<mid<c[-1]][0]; ok(abs((q[0,0,u]+q[4,0,u])/2-(aw[0]+aw[-1])/2)<.02,n+' strip %d: in the middle of its awning'%k,((q[0,0,u]+q[4,0,u])/2,(aw[0]+aw[-1])/2))
            for v in g.ravel():
                if kind=='a': j=np.nonzero(np.linalg.norm(P2-P[v],axis=1)<.012)[0]; good=len(j)>0 and bytes(C[v])!=bytes(16) and bytes(C[v])==bytes(zdr.stream(a.z,a.z.geo[1],20)[v])
                else: e=np.einsum('ij,ij->i',P[v]-T0[:,0],f); on=(np.abs(e-.005)<.002)&(f@out>.5)&(T0.min(1)<P[v]+.02).all(1)&(T0.max(1)>P[v]-.02).all(1); good=on.any() and bytes(C[v])==bytes(16)
                if not good: ok(False,n+' strip %d: point %d on the cloth and bound like it'%(k,v),P[v].round(3)); break
            else: ok(True,n+' strip %d: every point on the cloth and bound like it'%k)
            ST.setdefault(sd,[]).append((q,w))
        A8=lambda x:np.frombuffer(bytes(x),'u1'); w=np.nonzero(A8(a.d)!=A8(b.d))[0]; al=np.zeros(len(a.d),bool); g=a.z.geo[1]; ib=a.z.V(g['ds']); io=a.v+a.z.Q(ib+0x18)-0x60000000
        for i in((1,2) if kind=='c' else (1,)): r=record(a,i,DIFF,OLD['mark' if i==1 else 'hem']); al[r+8:r+16]=True; al[r-8:r-4]=True
        if kind!='a': al[:a.v]=True; al[a.v+g['vd']:a.v+g['vd']+2048 if n!='cloth3' else a.v+g['vd']+1408]=True; al[io:io+4096]=True
        if kind=='c':
            o,c=palette(a); al[o:o+4*c]=True; h=a.z.geo[2]; so,sz,_=h['slots'][24]; al[a.v+h['vd']+so:a.v+h['vd']+so+sz*h['n']]=True; ca,cb=columns(a); e0,e1=(A8(m.d[o:o+4*c]).reshape(c,4) for m in(a,b)); ok(all((e0[k]==e1[k]).all() for k in range(c) if k not in ca),n+': metal and unused colours as stock'); ok(all(int(e1[k][1])>int(e1[k][0])+15 for k in ca-{white(a)}),n+': cloth colours are green'); ok((zdr.stream(b.z,b.z.geo[2],24)[:,2]==white(a)).all(),n+': hanging edge takes the white column')
        else: ok(bytes(a.d[palette(a)[0]:palette(a)[0]+4*palette(a)[1]])==bytes(b.d[palette(b)[0]:palette(b)[0]+4*palette(b)[1]]),n+': colours as stock')
        ok(al[w].all(),n+': no byte changed elsewhere',w[~al[w]][:5])
    v=FILES['far'][2]; ok(len(far0)==len(far1)==FILES['far'][3],'far: file as long as stock'); al=np.zeros(len(far0),bool); s=stock('far'); two=0
    for nm,(key,h) in F.AWN.items():
        a,b=Far(s,h,key),Far(far1,h,key); g=a.z.geo[0]; o,z,_=g['slots'][28]; al[v+g['vd']+o:v+g['vd']+o+z*g['n']]=True; r=F.name_at(bytes(far1[:v]),b.z.sh[b.parts[0][0]],DIFF); al[r+8:r+16]=True; al[r-8:r-4]=True; ok(tex(b,0)==name64(PIC['far']),'far, %s: looks at our picture'%nm,hex(tex(b,0) or 0)); sd='E' if 'east' in nm else 'S'; e=set(edges(a,sd)); U0,U1=(np.array(zdr.uv(m.z,m.z.geo[0]),float) for m in(a,b)); ok(np.array_equal(a.tri(0),b.tri(0)) and all((U0[i]==U1[i]).all() for i in range(len(U0)) if i not in e) and all(np.abs(U1[i]-F.CLEAN).max()<1e-3 for i in e),'far, %s: form as stock, faces look at their stock places, sides at a clean spot'%nm)
        # the same mark at the same place: points of the near strips, looked up in the far one
        u=1 if sd=='E' else 0; out=np.array((1.,0,0)) if u else np.array((0,-1.,0)); T=b.tri(0); UT=U1[b.parts[0][2]]; nn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); L=np.linalg.norm(nn,axis=1); fl=nn@out/np.maximum(L,1e-9); want=(fl>.97) if kind=='a' else (fl>.25)&(fl<.97)
        for q,w in ST[sd]:
            if not(b.parts[0][1][:,u].min()-.1<q[2,0,u]<b.parts[0][1][:,u].max()+.1): continue
            X,Y=np.meshgrid(np.linspace(.02,.98,90),np.linspace(.02,.98,60)); row=Y*2; i=np.minimum(row.astype(int),1); fr=row-i; zz=q[2,i,2]*(1-fr)+q[2,i+1,2]*fr; vv=w[2,i,1]*(1-fr)+w[2,i+1,1]*fr; xx=q[0,0,u]+X*(q[4,0,u]-q[0,0,u]); uu=w[0,0,0]+X*(w[4,0,0]-w[0,0,0]); na=PM[np.clip((vv*512).astype(int),0,511),np.clip((uu*512).astype(int),0,511),3]; fa=np.full(X.shape,np.nan)
            for t,ut in zip(T[want],UT[want]):
                p=t[:,[u,2]]; dd=(p[1,1]-p[2,1])*(p[0,0]-p[2,0])+(p[2,0]-p[1,0])*(p[0,1]-p[2,1])
                if abs(dd)<1e-9: continue
                A_=((p[1,1]-p[2,1])*(xx-p[2,0])+(p[2,0]-p[1,0])*(zz-p[2,1]))/dd; B_=((p[2,1]-p[0,1])*(xx-p[2,0])+(p[0,0]-p[2,0])*(zz-p[2,1]))/dd; k=(A_>=-1e-6)&(B_>=-1e-6)&(A_+B_<=1+1e-6); c=A_[...,None]*ut[0]+B_[...,None]*ut[1]+(1-A_-B_)[...,None]*ut[2]; fa[k]=(PF[(c[k][:,1]*512).astype(int)%512,(c[k][:,0]*512).astype(int)%512,0])
            lo,hi=srgb(cloth(kind)[0]),srgb(BRASS[0]); fb=np.clip((fa-lo)/(hi-lo),0,1); both=np.corrcoef(na.ravel(),np.nan_to_num(fb).ravel())[0,1]; two+=1; ok(np.isfinite(fa).all() and both>.75,'far, %s: the same mark at the same place as near (awning at %.1f)'%(nm,q[2,0,u]),round(float(both),2))
    ok(two==8,'far: all eight marks looked up',two); w=np.nonzero(np.frombuffer(bytes(far0),'u1')!=np.frombuffer(bytes(far1),'u1'))[0]; ok(al[w].all() and len(w)>0,'far: no other byte of the file changed',w[~al[w]][:5]); m=np.median(lin(PF).reshape(-1,3),0); ok(np.abs(m/cloth(kind)-1).max()<.12,'far: cloth colour as near',m)
if __name__=='__main__':
    if sys.argv[1:2]==['pictures']: print(pictures(sys.argv[2],(sys.argv[3:]+[KIND])[0]))
