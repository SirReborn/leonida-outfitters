"""Still models and own pictures of the store: takes what the ONE workshop visit-3/figures made (figures/out/stills.json, models/, pictures/), the three CABIN models of ingame/signs, and our own drawn pictures (OWNPICS).
load() -> {name: dict(file,key64,box,painted,pictures,...)}; archive(out,names) -> leonida_effete_room_stills.rpf; pictures(folder,names) -> ttdb_props.ttpf + the changeset with its line.
Everything it writes holds game art: only on the player's PC, never shipped. Pictures are packed by vicerpf in a copy of a store of the game (way of contacts-round-2/mk_store.py), packed ones are kept in cache/pics by content."""
import os,sys,json,struct,shutil,subprocess,hashlib,glob,csv; sys.dont_write_bytecode=True; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import pieces
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); TEAM=os.path.abspath(HERE+'/../..').replace('\\','/'); V3=TEAM+'/visit-3'; AW=os.path.abspath(TEAM+'/..').replace('\\','/')
FIG=os.environ.get('FIGURES') or V3+'/figures/out'; SIGNS=TEAM+'/ingame/signs/writer/out/signs'; SECS=V3+'/site/sections'
# our own drawn pictures: key -> (file, game material whose shader numbers it takes, side of the picture)
OWNPICS={'tile':(SECS+'/ACTIVITY/work/tex/tile.png','marble',512),'wear':(SECS+'/ACTIVITY/work/tex/wear.png','sport',512),'pool':(SECS+'/ACTIVITY/work/tex/poolbottom.png','marble',512),'fans':(SECS+'/ROOMS/work/carpet.png','carpet',512),'hay':(SECS+'/WESTERN/work/tex/61290e4820ebf4fc.png','plainwood',512)}
PICS={}
for _f in sorted(glob.glob(V3+'/detail/*/own.json')+glob.glob(V3+'/site/lead/layer/*/own.json')+glob.glob(SECS+'/*/own.json')):      # drawn pictures the rooms bring themselves (finish with a picture file of visit-3)
    for _b in json.load(open(_f,encoding='utf-8')):
        _t=str(_b.get('tex') or '').replace('\\','/') if _b.get('k')=='finish' else ''
        assert not _b.get('pic') or os.path.exists(_b['pic']),('picture missing',_f,_b['pic'])      # else the piece would silently get plain plaster
        if _b.get('pic'): _k='p_'+os.path.basename(_b['pic']).split('.')[0].lower()[:20]; PICS[_b['pic']]=_k; OWNPICS[_k]=(_b['pic'],'plaster',512)      # a body with its plain picture
        if '/visit-3/' in _t and os.path.basename(_t) not in {os.path.basename(f) for f,_,_ in OWNPICS.values()} and os.path.exists(_t): OWNPICS[os.path.basename(_t).split('.')[0].lower()[:20]]=(_t,'plaster',512)
def signpic():
    """board, letters and drawn name of our sign outside: made by `python outside.py art` (full.sh does it first)"""
    g=HERE+'/src/sign.png'; assert os.path.exists(g),'python outside.py art'; return g
if os.path.exists(V3+'/site/outside/own.json'): OWNPICS['sign']=(signpic(),'plaster',256)
for _k in('awning','awnfar','awnhem'):      # our mark on the awnings (city/awnings.py), drawn by the same `outside.py art`; awnhem only for the green cloth
    if os.path.exists(f'{HERE}/src/{_k}.png'): OWNPICS[_k]=(f'{HERE}/src/{_k}.png','plaster',512)
for _k in('winglow','windark'):      # glass of the sunrise window over the main door (city/sunrise.py): its glow and its dark face
    if os.path.exists(f'{HERE}/src/{_k}.png'): OWNPICS[_k]=(f'{HERE}/src/{_k}.png','plaster',256)
BASE={os.path.basename(f):k for k,(f,_,_) in OWNPICS.items()}      # file name of a finish -> key
picname=lambda k:'ws_effete_pic_'+k
WSTORE=V3+'/figures/watches/lo_si_watch_pictures.ttpf'      # pictures of the two watches, packed already by watch_build.py (1024, and a relief 512 x 1024): taken over as they are, their size in our lists is 0
KIND={512:(0x507FC1FF,0x220031B,0x90400000,0x15000F5),256:(0x603FC0FF,0x2200319,0x2CC00000,0)}      # descriptors the game itself uses: 3,822 and 3,161 of its pictures (BC7, colour)
KIND.update({('n',1024):(0x60FFC3FF,0x220023B,0xA0600000,0xB00106),('n',512):(0x507FC1FF,0x320023B,0x8200000,0xB800D4),('n',256):(0x603FC0FF,0x2200239,0x20600000,0)})      # reliefs: BC1 linear, 32,832 / 25,927 / 27,389 pictures of the game
kind=lambda n,s:('n',s) if str(n).startswith('lo_sn_') else s
BIG='@G@/data/ttdb/peds/peds_loose.ttpf'      # 172 places of the first and 409 of the second kind: one run packs all
def _mk():
    sys.path.insert(0,AW+'/contacts-round-2'); import mk_store as M; M.V='@V@'; return M
def load():
    J=json.load(open(FIG+'/stills.json',encoding='utf-8')); A={r['name']:r for r in J['stills']}; o={}
    for n,r in A.items():
        f=r.get('same_as') or n; p=f'{FIG}/models/{f}.zdr'
        if not os.path.exists(p): continue
        o[n]=dict(name=n,file=f,path=p,key64=A[f]['key64'],box=A[f]['box'],painted=r['painted'],pictures=r['pictures'],figure=r.get('figure'),of=r.get('of'),item=r['item'],section=r.get('section'),bytes=os.path.getsize(p),triangles=A[f]['triangles'])
    for n in('lo_board_timber','lo_stump_slice','lo_wood_chips'):
        if n not in o: j=json.load(open(f'{SIGNS}/{n}.json')); o[n]=dict(name=n,file=n,path=f'{SIGNS}/{n}.zdr',key64=j['key64'],box=j['box'],painted=[],pictures=dict(enumerate(j['pictures'].values())),figure=None,of=None,item='own',section='CABIN',bytes=os.path.getsize(f'{SIGNS}/{n}.zdr'),triangles=0)
    W=V3+'/figures/watches'      # the two watches of the VAULT (made by watches2/still/watch_build.py f1)
    for r in(json.load(open(W+'/stills.json')) if os.path.exists(W+'/stills.json') else ()):
        n=r['name']; o[n]=dict(name=n,file=n,path=f'{W}/models/{n}.zdr',key64=r['key64'],box=r['box'],painted=r['painted'],pictures=r['pictures'],figure=None,of=None,item='own',section='VAULT',bytes=r['bytes'],triangles=r['triangles']); PICF.update({q:f'{W}/pictures/{q}.png' for q in r['painted']})
    if os.path.exists(V3+'/figures/extra/stills.json'):      # copies of a still with another colour in the table inside (merge2: red hockey mask); the picture stays the first one's
        for r in json.load(open(V3+'/figures/extra/stills.json')): n=r['name']; o[n]=dict(name=n,file=n,path=f'{V3}/figures/extra/models/{n}.zdr',key64=r['key64'],box=r['box'],painted=r['painted'],pictures=r['pictures'],figure=None,of=None,item='own',section='COSTUMES',bytes=r['bytes'],triangles=r['triangles'])
    if os.path.exists(V3+'/figures/pair/stills.json'):      # test pair for the grey: the officer with his colours inside the model files (figures/pair.py)
        for r in json.load(open(V3+'/figures/pair/stills.json')): n=r['name']; o[n]=dict(name=n,file=n,path=f'{V3}/figures/pair/models/{n}.zdr',key64=r['key64'],box=r['box'],painted=[],pictures=r['pictures'],figure=r['figure'],of=r['of'],item='own',section='WORK',bytes=r['bytes'],triangles=r['triangles'])
    if os.path.exists(V3+'/figures/clock/stills.json'):      # the two hands of the hall clock (figures/clock/build.py): the game's metal, no picture of ours
        for r in json.load(open(V3+'/figures/clock/stills.json')): n=r['name']; o[n]=dict(name=n,file=n,path=f'{V3}/figures/clock/models/{n}.zdr',key64=r['key64'],box=r['box'],painted=[],pictures=r['pictures'],figure=None,of=None,item='own',section='HALL',bytes=r['bytes'],triangles=r['triangles'])
    import mendstill; return mendstill.mend(hats(o),PICF,where())      # set up as the game's own standing things (materials, 12-27)
HATS=dict(lo_si_ch_brown=('lo_si_ch_a','lo_si_ch_b',(87,57,45),(66,80,100)),lo_si_ch_tan=('lo_si_ch_orange','lo_si_ch_tan',(165,103,42),(206,186,148)),lo_si_ch_taupe=('lo_si_ch_rust','lo_si_ch_sage',(188,160,94),(122,122,98)))      # hats that came out twice the same: a copy with its felt in another colour (blue grey, sand, sage)
def hats(o):
    import numpy as np
    try: from PIL import Image
    except ImportError: Image=None      # inside Blender: the ones made last
    sys.path[:0]=[p for p in (AW+'/store-interior-2/tool',AW+'/store-interior-2/work') if p not in sys.path]; from n64 import name64,joaat; D=HERE+'/cache/hats/'
    for n,(src,new,a,b) in HATS.items():
        if n not in o or src not in o or o[n]['file']!=src: continue
        r=o[src]; q=r['painted'][0]; qn=(new.replace('lo_si','lo_st')); os.makedirs(D,exist_ok=True); f,g=D+new+'.zdr',D+qn+'.png'; PICF[qn]=g
        if Image is None: o[n]=dict(o[n],file=new,path=f,key64=f'{name64(new):016x}',painted=[qn],bytes=os.path.getsize(f)); continue
        im=np.asarray(Image.open(picfile(q)).convert('RGB'),float); a,b=np.array(a,float),np.array(b,float)
        w=np.clip(1.6-np.linalg.norm(im/np.maximum(im.sum(2,keepdims=True),1)-a/a.sum(),axis=2,keepdims=True)*14,0,1)*np.clip(2.2-abs(np.log((im.sum(2,keepdims=True)+1)/a.sum()))*2.2,0,1); x=np.clip(im*(1-w)+b*(im.sum(2,keepdims=True)/a.sum())*w,0,255).astype(np.uint8); Image.fromarray(x).save(g)
        d=open(r['path'],'rb').read(); p0,p1=name64(q).to_bytes(8,'little'),joaat(q).to_bytes(4,'little'); m0,m1=src.encode()+b'.#dr\0',new.encode()+b'.#dr\0'; assert d.count(p0)==d.count(p1)==d.count(m0)==1 and len(m1)<=len(m0)
        d=d.replace(p0,name64(qn).to_bytes(8,'little')).replace(p1,joaat(qn).to_bytes(4,'little')).replace(m0,m1.ljust(len(m0),b'\0')); open(f,'wb').write(d)
        o[n]=dict(o[n],file=new,path=f,key64=f'{name64(new):016x}',painted=[qn],bytes=len(d))
    return o
PICF={}
def picfile(q): return PICF.get(q) or f'{FIG}/pictures/{q}.png'
def where():
    """picture name -> the name it really lies under in the game's stores (the game's own list of doubles, followed by the workshop)"""
    return {int(k,16):int(v[0],16) for k,v in {**json.load(open(V3+'/figures/recipes.json',encoding='utf-8'))['where'],**(json.load(open(V3+'/figures/watches/where.json')) if os.path.exists(V3+'/figures/watches/where.json') else {})}.items()}
def figure(S,k):
    """all parts of a figure when they are all there"""
    P=[r for r in S.values() if r['figure']==k]; return P if P and len(P)==P[0]['of'] else []
def sizes(S):
    """painted picture -> 512 or 256, by visit-3/site/pictures.tsv (its names: <still>_d, or the item)"""
    T={};I={}
    for r in csv.DictReader(open(V3+'/site/pictures.tsv',encoding='utf-8'),delimiter='\t'): n=max(256,int(r['size'])); T[r['picture']]=max(n,T.get(r['picture'],0)); I[r['item']]=max(n,I.get(r['item'],0))
    o={}
    for r in S.values():
        for q in r['painted']: o[q]=max(o.get(q,0),T.get(q) or T.get(r['name']+'_d') or I.get(r['item']) or 512)
    import mendstill; o=mendstill.sides({q:0 if q.startswith('lo_si_watch_') else s for q,s in o.items()},S)
    return o
def run(*a,env=None):
    q=subprocess.run(a,capture_output=True,env=env,creationflags=0x4000); assert not q.returncode,(a[:3],(q.stdout+q.stderr)[-700:]); return q.stdout
def archive(out,names,S,L):
    EXE=L.GAME+'/game_scarlett_master.exe'; ENT='3f12fb41994ca258'; HX='678bfd8d92ef46b6'; T=HERE+'/src/tmp/'; WS=AW+'/store-interior-2/tool/wssign.exe'; env={**os.environ,'GAME_EXE':EXE}; F={S[n]['file']:S[n] for n in names}
    if os.path.exists(out): os.remove(out)
    if not F: return []
    P={}
    for n,r in F.items(): P[n]=T+'st_'+r['key64']+'.zdr'; open(P[n],'wb').write(pieces.pieces(open(r['path'],'rb').read(),11408))      # the models were written with the donor's number of memory pieces
    open(T+'st.bin','wb').write(run(L.V,'cat','--exe',EXE,f'{L.GAME}/levels.rpf/{HX}.rpf/{ENT}.zdr')); run(WS,'make',L.GAME+'/levels.rpf',HX,T+'st2.rpf',f'{ENT}={T}st.bin=11408',*[f"{r['key64']}:{ENT}={os.path.relpath(P[n],HERE)}=11408" for n,r in F.items()],env=env); run(L.V,'edit','--exe',EXE,'--rm',ENT+'.zdr','-o',out,T+'st2.rpf'); os.remove(T+'st.bin'); os.remove(T+'st2.rpf'); [os.remove(x) for x in P.values()]; import piclists; piclists.own(out); return sorted(F)
def pack(P):
    """[(name, png, side)] -> {name64: (d0, d1, high, d3, chunks)}"""
    from PIL import Image; M=_mk(); C=HERE+'/cache/pics/'; os.makedirs(C,exist_ok=True); import pickle; T={}; todo=[]
    if any(not s for _,_,s in P): Q=M.read(WSTORE); T.update({M.name64(n):Q[M.name64(n)] for n,_,s in P if not s}); P=[p for p in P if p[2]]
    for n,f,s in P:
        k=hashlib.sha1(open(f,'rb').read()+b'%d'%s+(b'n' if kind(n,s)!=s else b'')).hexdigest(); p=C+k+'.pkl'
        if os.path.exists(p): T[M.name64(n)]=pickle.load(open(p,'rb'))
        else: todo.append((n,f,s,p))
    if todo:
        W=HERE+'/src/tmp/pics/'; shutil.rmtree(W,ignore_errors=True); rel='pack/t/ttdb_peds.ttpf'; os.makedirs(W+'game/pack/t'); os.makedirs(W+'src/'+rel); os.link(BIG,f'{W}game/{rel}') if False else shutil.copyfile(BIG,f'{W}game/{rel}')
        f,vs,w,ver,ex,D,H,X=M.ttpfbig.head(BIG); f.close(); SL={s:sorted(h for d,h in zip(D,H) if (d[0],d[1]|8,d[2]&~0x1fffff,d[3])==k) for s,k in KIND.items()}; U=[]
        for n,f,s,p in todo: h=SL[kind(n,s)].pop(0); im=Image.open(f).convert('RGBA'); im=im if im.size==(s,s) else im.resize((s,s),Image.LANCZOS); im.save(f'{W}src/{rel}/{h:016x}.png'); U.append((n,f,s,p,h))
        was=M.read(BIG,{u[4] for u in U}); run(M.V,'mod','pack','--exe',M.G+'/game_scarlett_master.exe','-o',W+'packed',W+'game',W+'src'); got=M.read(f'{W}packed/{rel}',{u[4] for u in U})
        for n,f,s,p,h in U: assert got[h][4]!=was[h][4],n; t=(*KIND[kind(n,s)],got[h][4]); pickle.dump(t,open(p,'wb')); T[M.name64(n)]=t
        shutil.rmtree(W)
    return T
def pictures(folder,names,S,own):
    """folder/data/ttdb/props/ttdb_props.ttpf (our painted pictures + own ones) and folder/changesets/ccs_wardrobe000_ttdb.meta (today's of the clothing pack + our line, as in staged-store-11)"""
    M=_mk(); shutil.rmtree(folder,ignore_errors=True); z=sizes(S); need=sorted({q for n in names for q in S[n]['painted']}); P=[(q,picfile(q),z[q]) for q in need]+[(picname(k),OWNPICS[k][0],OWNPICS[k][2]) for k in own]
    if not P: return []
    T=pack(P); d=folder+'/data/ttdb/props'; os.makedirs(d); M.write(d+'/ttdb_props.ttpf',T); os.makedirs(folder+'/changesets')
    c=open(TEAM+'/ingame/build/ccs_wardrobe000_ttdb.meta',encoding='utf-8',newline='').read(); assert c.count('</fileList>')==1 and 'ttdb_props' not in c; nl='\r\n' if '\r\n' in c else '\n'
    item=nl.join(['  <Item>','      <filename>$(root)/data/ttdb/props/ttdb_props</filename>','      <fileType>TILED_TEXTURE_FILE</fileType>','      <flags>Persistent</flags>','      <contents>CONTENTS_DEFAULT</contents>','    </Item>','  ']); open(folder+'/changesets/ccs_wardrobe000_ttdb.meta','w',encoding='utf-8',newline='').write(c.replace('</fileList>',item+'</fileList>')); return [(n,s) for n,_,s in P]
if __name__=='__main__':
    S=load(); print(len(S),'stills',len({r['file'] for r in S.values()}),'files',{k:(len(figure(S,k))) for k in {r['figure'] for r in S.values()} if k}); import collections; print(collections.Counter(sizes(S).values()))
