"""python outside.py -> out/full/outside/: our name on both fronts and its lamps, for the street side. Needs src/text.json with the sign's letters (textbake.py) and visit-3/city/out/files.
The sign (site/outside/own.json) is written into the emptied part of the stock EFFETE letters in the opened building model (structure1, part 29), so nothing new is registered; that part gets a picture of ours (left green, right brass, in ttdb_props).
Lamps: site/outside/pieces.json asks for prop_am_light_sconce_picture_02a, a model this street map has no record of; the map's own facade lamp prop_am_walllight_07a stands in (three of them hang on the same wall at the same height), in six places of pieces nobody sees any more.
Seen from far (from about 72 m the building is another model): two flat boards with the drawn name in the far model, the same places and letters (city/far_sign.py; picture: city/signart.py).
python outside.py art -> src/sign.png and the pictures of the awnings (city/awnings.py: awning, awnfar, awnhem) only (full.sh runs it before make_effete.py, which packs that picture).
Output = changed copies of CITY's leonida_effete_models.rpf, leonida_effete_maps.rpf and leonida_effete_far.rpf: take these INSTEAD of visit-3/city/out/archives/."""
import sys,os,json,math,shutil; sys.dont_write_bytecode=True
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); CITY=HERE+'/../city'; sys.path[:0]=[CITY,HERE]
from mdl import *
import sign_model as SM, make_archives as MA, writem as WM, awnings as AW, make_models as MK, sunrise as SR, roofglass as RG
from n64 import name64,joaat
SITE=HERE+'/../site/outside'; OUT=HERE+'/out/full/outside'; TMP=HERE+'/src/tmp/outside'; PART=29; DIFF=0xC8E8C282; PIC='ws_effete_pic_sign'; UVP=dict(signgreen=(.25,.40),signbrass=(.75,.40)); UVX={**UVP,**SR.UVF}
LAMP=232; FREE=(28,59,61,194,195,215)          # stock lamp to copy; places: roof clutter beside the skylight (paint tray, two rollers, step ladder) and CITY's two sunk cardboards
def shapes():
    """(finish, 3 corners, normal) in the frame of the building; the side to the wall is left out"""
    import sections as X; o=[]; note=__import__('collections').defaultdict(__import__('collections').Counter)
    for b in json.load(open(SITE+'/own.json')):
        if b['k']=='finish': continue
        T=X.body(b,note); assert T,(b.get('s') or b['n'],'not baked: python ../../kit/run.py logs/text.log -P textbake.py'); A=np.array([t[0] for t in T]).reshape(-1,3); back=np.array((0,1.,0)) if A[:,1].max()<.2 else np.array((-1.,0,0))
        o+=[(b['m'],np.array(P,float),np.array(N[0],float)) for P,N in T if np.dot(N[0],back)<.5]
    return o
def sign(d):
    """name and sunrise window: the brass and metal of both go into part 29, the glass into part 33, the stone behind the glass is cut out of part 4"""
    m=Model('structure1',d); v=m.v; g=SM.Part(bytearray(d[:v]),d[v:],m.z.geo[PART]['at']); turn=lambda n:np.array((n[0]*C5-n[1]*S5,n[0]*S5+n[1]*C5,n[2]))@m.R
    pts,no,uv,uw,tr,ix=[],[],[],[],[],{}
    for f,P,NN in [(f,P,[n]*3) for f,P,n in shapes()]+SR.shapes()+RG.bars():
        a=int(np.argmax(abs(np.sum(NN,0)))); t=[]
        for p,n in zip(P,NN):
            e_=np.eye(3)[(a+1)%3]; e_=e_-n*(e_@n); w=WM.nword(turn(n),turn(e_/np.linalg.norm(e_)),1)
            q=(((world(p)-m.at[0])@m.R)*1e5).round(2).tolist(); k=(f,*q,w)
            if k not in ix: ix[k]=len(pts); pts.append(q); no.append(w); uv.append(struct.pack('<2f',*UVX[f]).hex()); uw.append(struct.pack('<2f',*[x*.5 for j,x in enumerate(p) if j!=a]).hex())
            t.append(ix[k])
        tr.append(t)
    i=int(np.argmin([g.streams[24][k][1] for k in range(g.n)])); st={}
    for k,_,z,f in g.slots:
        if k in(0,4): continue
        st[str(k)]=uv if k==28 else uw if k==29 else g.streams[k][i].hex()
    r=dict(size=len(d),sha256=sha(d),virtual=v,parts={str(PART):dict(drop='all',points=pts,normals=no,streams=st,triangles=tr),str(SR.GPART):glass(m,d,turn),str(RG.PART):RG.fill(m,d,turn,world,WM.nword,SM,(K_:=RG.model(cat)))}); n=bytearray(SM.rebuild(d,r)[0]); n=stone(bytes(n)); n=bytearray(SR.shader(n,zdr.load(n,v),SR.GPART,name64,joaat,lambda k:'ws_effete_pic_'+k)); n=bytearray(RG.material(n,zdr.load(bytes(n),v),K_,WM)[0]); z=zdr.load(bytes(n),v); s=z.sh[z.geo[PART]['shader']]; o=WM.names(z,s)[DIFF]
    assert sum(1 for q in z.sh if WM.names(z,q).get(DIFF)==o)==1 and struct.unpack_from('<Q',n,o+8)[0]==s['tex'][DIFF]; struct.pack_into('<Q',n,o+8,name64(PIC)); struct.pack_into('<I',n,o-8,joaat(PIC)); return bytes(n),len(tr),len(pts)
def glass(m,d,turn):
    """the two triangles of the window's glass for part 33"""
    P,U,T=SR.glass(); g=SM.Part(bytearray(d[:m.v]),d[m.v:],m.z.geo[SR.GPART]['at']); w=WM.nword(turn(np.array((0,-1.,0))),turn(np.array((1.,0,0))),1); uv=[struct.pack('<2h',*[round(x*8192) for x in u]).hex() for u in U]; n=len(P); assert sorted(k for k,*_ in g.slots)==[0,4,24,25,28,29]
    return dict(drop='all',points=[(((world(p)-m.at[0])@m.R)*1e5).round(2).tolist() for p in P],normals=[w]*n,streams={'24':[bytes(g.streams[24][0]).hex()]*n,'25':['ffffffff']*n,'28':uv,'29':uv},triangles=[list(t) for t in T])
def field(t): return (t[...,0].min(1)>11.9)&(t[...,0].max(1)<15.8)&(t[...,2].min(1)>4.1)&(t[...,2].max(1)<6.86)&(t[...,1].max(1)<-.02)&(t[...,1].min(1)>-.03)
def stone(d):
    """the tiled stone inside the frame over the main door goes above the window's lower edge (it stood 2.4 cm in front of the wall, before the glass)"""
    m=Model('structure1',d); t=m.tri(SR.STONE); k=np.nonzero(field(t)&(t[...,2].max(1)>SR.Z0))[0]; assert abs(area(t[field(t)]).sum()-3.857*2.729)<.03,area(t[field(t)]).sum()
    def low(q): p=MK.clip([(np.eye(3)[i],q[i]) for i in range(3)],lambda p:SR.Z0-p[2]); return MK.fan(p) if len(p)>2 else []
    return MK.recut(d,m,SR.STONE,low,set(k.tolist()))
def qmul(a,b): x,y,z,w=a; X,Y,Z,W_=b; return (w*X+x*W_+y*Z-z*Y,w*Y-x*Z+y*W_+z*X,w*Z+x*Y-y*X+z*W_,w*W_-x*X-y*Y-z*Z)
def lamps(d):
    d=bytearray(d); s=stock('map_hd4'); E={e[1]:e for e in ents(s,FILES['map_hd4'][2]) if e[0]==0xCE501483}; a=E[LAMP][2]; L=[]
    for k,p in zip(FREE,json.load(open(SITE+'/pieces.json'))):
        o=E[k][2]
        for x,z in((16,16),(32,8),(68,4),(72,4),(104,4),(112,4),(120,4)): d[o+x:o+x+z]=s[a+x:a+x+z]
        y=math.radians(p['yaw']); q=qmul((0,0,math.sin(y/2),math.cos(y/2)),E[LAMP][5]); struct.pack_into('<4f',d,o+16,-q[0],-q[1],-q[2],q[3]); q_=math.radians(p['yaw']); off=.024      # the stock ones stand 2.4 cm in the wall line
        x=np.array(p['pos'],float)+np.array((-math.sin(q_),math.cos(q_),0))*off; x[2]=8.93; struct.pack_into('<3f',d,o+56,*world(x)); L.append((k,x.round(3).tolist()))
    return bytes(d),L
def art():
    """the picture of our name, drawn from the same triangles as the near sign"""
    import signart; F={b['name']:b['c'] for b in json.load(open(SITE+'/own.json')) if b['k']=='finish'}; s=lambda c:tuple(round(min(1,v)**(1/2.2)*255) for v in c); g=HERE+'/src/sign.png'; signart.draw([(f,P) for f,P,n in shapes() if P[:,1].max()<.2],s(F['signgreen']),s(F['signbrass'])).save(g); return g
def boards():
    """side -> (from, to, z0, z1, front plane, wall plane) of the two green boards"""
    G=np.array([P for f,P,n in shapes() if f=='signgreen']); S,E=(G[w].reshape(-1,3) for w in(G[...,1].max(1)<.2,G[...,1].max(1)>=.2)); return dict(S=(S[:,0].min(),S[:,0].max(),S[:,2].min(),S[:,2].max(),S[:,1].min(),.01),W=SR.board(),E=(E[:,1].min(),E[:,1].max(),E[:,2].min(),E[:,2].max(),E[:,0].max(),27.99))
def wrong(c,t,more=''): assert c,(t,more)
if __name__=='__main__':
    if 'art' in sys.argv[1:]: print('picture',art(),AW.pictures(HERE+'/src'),SR.pics(HERE+'/src')); sys.exit()
    import far,far_sign; from PIL import Image
    src=lambda n:open(f'{CITY}/out/files/{FILES[n][1]}','rb').read(); shutil.rmtree(OUT,ignore_errors=True); shutil.rmtree(TMP,ignore_errors=True); os.makedirs(TMP); os.makedirs(OUT)
    AR={k:MA.AR[k] for k in('leonida_effete_models','leonida_effete_maps','leonida_effete_far')}
    for _,(i,N) in AR.items(): [open(f'{TMP}/{FILES[n][1]}','wb').write(src(n)) for n in N]
    d,nt,np_=sign(src('structure1')); open(f"{TMP}/{FILES['structure1'][1]}",'wb').write(d); BO=boards(); fz,fl=far_sign.build(BO); far_sign.check(wrong,fz,BO); fz0,fz=fz,AW.far(fz); NW={n:AW.near(n) for n in AW.CLOTH}; AW.check(wrong,NW,fz0,fz,pic=HERE+'/src'); [open(f"{TMP}/{FILES[n][1]}",'wb').write(b) for n,b in NW.items()]; open(f"{TMP}/{FILES['far'][1]}",'wb').write(fz); im=np.asarray(Image.open(HERE+'/src/sign.png').convert('RGB')).astype(int); x0,x1=(im[int(v*256),int(u*256)] for u,v in UVP.values()); assert im.shape==(256,256,3) and (im[32,64]==255).all() and x1[0]>x0[0]+100 and .08<(np.abs(im[150:235]-x1).sum(2)<60).mean()<.6,'src/sign.png is not the picture of our name: python outside.py art'
    e,L=lamps(src('map_hd4')); open(f"{TMP}/{FILES['map_hd4'][1]}",'wb').write(e); A=MA.pack(TMP,OUT,AR); import piclists; [(piclists.own(f'{OUT}/{a}.rpf',stock=True),A[a].update(size=os.path.getsize(f'{OUT}/{a}.rpf'),sha=MA.sha(open(f'{OUT}/{a}.rpf','rb').read()))) for a in('leonida_effete_models','leonida_effete_far')]; m=Model('structure1',d); t=m.tri(PART); T=np.array([P for _,P,_ in shapes()+SR.shapes()+RG.bars()])
    assert len(t)==nt and abs(t.reshape(-1,3).min(0)-T.reshape(-1,3).min(0)).max()<2e-3 and abs(t.reshape(-1,3).max(0)-T.reshape(-1,3).max(0)).max()<2e-3 and abs(np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1).sum()-np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1).sum())<.05
    o=src('structure1'); M0=Model('structure1',o); W0_,W1_=M0.tri(SR.STONE),m.tri(SR.STONE); GL_=m.tri(SR.GPART); GL_=GL_[area(GL_)>1e-9]; assert len(W1_[field(W1_)]) and abs(W1_[field(W1_)][...,2].max()-SR.Z0)<2e-3 and abs(area(W0_[~field(W0_)]).sum()-area(W1_[~field(W1_)]).sum())<1e-3,'stone of the field'; assert len(GL_)==2 and abs(area(GL_).sum()-(SR.X1-SR.X0+.004)*(SR.Z1-SR.Z0+.003))<.02 and (np.cross(GL_[:,1]-GL_[:,0],GL_[:,2]-GL_[:,0])[:,1]<0).all(),'glass of the window'; sg_=m.z.sh[m.z.geo[SR.GPART]['shader']]; assert sg_['tex'][DIFF]==name64('ws_effete_pic_'+SR.DARK) and sg_['tex'][0x8E0D63EE]==name64('ws_effete_pic_'+SR.GLOW),'pictures of the glass'
    RT_=m.tri(RG.PART); RW_=np.array([q for q,_ in RG.tris()]); assert RT_.shape==RW_.shape and np.abs(RT_-RW_).max()<2e-3 and all(m.z.sh[m.z.geo[RG.PART]['shader']]['tex'].get(h)==w for h,w in K1_[1].sh[K1_[1].geo[0]['shader']]['tex'].items() if w) if (K1_:=RG.model(cat)) else 0,'panes of the roof lights'; assert all(i in(PART,SR.STONE,SR.GPART,RG.PART) or (np.array_equal(M0.parts[i][2],m.parts[i][2]) and np.abs(M0.parts[i][1]-m.parts[i][1]).max()<1e-6) for i in range(len(m.parts))); a,b=src('map_hd4'),e; ch=[i for i in range(len(a)) if a[i]!=b[i]]; rg=[(E_[2],E_[2]+124) for E_ in ents(stock('map_hd4'),FILES['map_hd4'][2]) if E_[0]==0xCE501483 and E_[1] in FREE]; assert all(any(x<=i<y for x,y in rg) for i in ch)
    U=np.array(zdr.uv(m.z,m.z.geo[PART]))[zdr.tris(m.z,m.z.geo[PART])][:,0,0]; np.savez(HERE+'/work/sign.npz',green=t[(U<.5)&(U>.2)],brass=t[U>=.5],dark=t[U<=.2],glass=GL_,stone=W1_,roof=RT_,lamps=np.array([[*p,q['yaw']] for (_,p),q in zip(L,json.load(open(SITE+'/pieces.json')))]))      # for pic.py -sign: read back from the written model
    json.dump(dict(archives=A,window=dict(triangles=len(SR.shapes()),glass=2,part=SR.GPART,strength=SR.STRENGTH),sign=dict(triangles=nt,points=np_,box=[t.reshape(-1,3).min(0).round(3).tolist(),t.reshape(-1,3).max(0).round(3).tolist()],picture=PIC),far=dict(boards={k:[float(round(x,4)) for x in v] for k,v in BO.items()},**fl),lamps=L,awnings=dict(kind=AW.KIND,pictures=AW.PIC)),open(OUT+'/outside.json','w'),indent=1); shutil.rmtree(TMP); print('OUTSIDE',nt,'triangles',np_,'points, lamps',L)
