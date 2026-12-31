"""The store at EFFETE as an interior of the game, in the building's own frame (origin -400.4505 2171.5397 2.30, turned by 5 degrees). python -I make_effete.py, then check_effete.py.
Out: out/leonida_effete_room_{shell,models,defs,maps}.rpf + out/made.json. Installs nothing. Works on the player's own game files; out/ holds game data: never ship it.
Switches from outside:  SECTIONS = none (the empty room, default) | all | HALL,WORK,...  (pieces.json / own.json of visit-3/site/sections)     LAMPS = plan (own simple lamps in every section that brings none, default) | none
                        MAINDOOR = open | work      GARAGE = open | work      (fit.py)      BRIGHT = 0 | 1 (the stronger room light)
From ingame/build/make_store.py, whose way of writing was seen in the game; new: many rooms, openings to the street, working doors, the turn of the map."""
import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.dont_write_bytecode=True
import json,math,struct,pickle,subprocess,shutil
import boxes; B=boxes.lib(); IB=os.path.dirname(os.path.abspath(B.__file__)); os.chdir(HERE); os.makedirs('out',exist_ok=True); os.makedirs('src/tmp',exist_ok=True); os.makedirs('src/bin/src',exist_ok=True)
import graph; from graph import copy,Out
import plan,room,bodies,fit,water,sky,stills; from plan import *
W=B.W; L=B.L; L.HERE=os.path.join(HERE,'src','bin'); joaat,name64=B.joaat,B.name64; A,S,E,R,P,V,ROOTT=B.A,B.S,B.E,B.R,B.P,B.V,B.ROOTT; LX,LR,PX,DX=0x27922C43,0xF54B227B,0x8674EF82,0x752DC011
SECTIONS=os.environ.get('SECTIONS') or 'none'; LAMPS=os.environ.get('LAMPS') or 'plan'; BRIGHT=int(os.environ.get('BRIGHT') or 0); OUTD='out' if SECTIONS=='none' else 'out/full'; os.makedirs(OUTD,exist_ok=True)      # the empty room and the filled store lie side by side
ROOM,ROOM_DEF='ws_effete_gfa','ws_effete'; GROUP='leonida_outfitters'; MAP=f'{GROUP}_interior_{ROOM}_milo_'; FRAME=os.environ.get('FRAME','tw7_18_cnv_1'); ZFRAME='ds09_bnk_1_gf'; REACH_=(120.0,120.0,117.0); DRAW=100.0      # loading box: metres round the store sideways, below, above = as the stock clothes shops (int_sho_1 to 4); DRAW: the interior is shown from here on (its own record; stock shops 30 to 60, halls and hangars 150 to 200). The building opens at 72 m, so both must lie over 80
GLASSFLAG=0x180080      # panes stand as in stock (bk04_apt_1, 6 of 10): free to break, their own file holds them up and is solid
import lightfactors; NORMAL,STRONG=os.environ.get('ROOMLIGHT') or lightfactors.EXPOSURE,'sb21_gym_1'      # was tw4_26_str_1_gfa: same surroundings, but the exposure of a bright office; int_clt_6 = a clothes shop, 0.9 stops darker
# own strength and reach of the main lights of a lamp model (make_store.py); others keep the model's numbers
LAMP={'prop_am_light_highbay_04a':(1500,11),'prop_am_light_highbay_01a':(1050,12),'prop_am_light_utility_fluoro_02e':(334,8),'prop_am_light_utility_fluoro_01b':(334,8),'prop_am_walllight_42a':(2227,12),'prop_am_light_pendant_shade_24a':(150,6)}
MIR={'mint_mirror_stand_01a':((-.29,.58),(.29,2.03),-.042),'mint_am_mirror_wall_04a':((-.268,.035),(.268,1.668),-.012),'mint_mirror_wall_l_13a':((-.55,-1.1),(.55,1.1),.045),
     'mint_mirror_wall_l_15a':((-.954,-.882),(.962,1.199),.001),'mint_am_mirror_wall_05a':((-.369,.313),(.369,2.643),-.1),'mint_mirror_wall_l_01a':((-1.327,-.612),(1.323,.6),.005,-1)}      # glass as stock openings frame it (work/mirr.txt); -1 = looks to +y. The others (foot mirror 03a, stand m_01a, vanity, table mirror) have none in stock either
FLAGS=pickle.load(open(IB+'/flags_all.pkl','rb')); KEEP=[]
def quat(yaw,q=None):
    a=math.radians(yaw)/2; z,w=math.sin(a),math.cos(a)
    if not q: return (0.,0.,z,w)
    x1,y1,z1,w1=q; return (w*x1-z*y1,w*y1+z*x1,w*z1+z*w1,w*w1-z*z1)                            # yaw after the piece's own turn
def rot2(p): a=math.radians(TURN); return (p[0]*math.cos(a)-p[1]*math.sin(a),p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
def known(s,r,have):
    """model record without extensions whose types the frame file does not know -> source, reference, types left out"""
    a=s.p.ref(r)[1]+W(s.sch,A).off('Extensions'); q,n=struct.unpack_from('<QH',s.d,a)
    if not n: return s,r,[]
    l=s.p.ref(q)[1]; X=[struct.unpack_from('<Q',s.d,l+8*k)[0] for k in range(n)]; good=[x for x in X if graph.types(s,x)<=have]
    if len(good)==n: return s,r,[]
    d=bytearray(s.d); [struct.pack_into('<Q',d,l+8*k,x) for k,x in enumerate(good)]; struct.pack_into('<HH',d,a+8,len(good),len(good))
    if not good: struct.pack_into('<Q',d,a,0)
    y=graph.Src(bytes(d)); KEEP.append(y); return y,r,['%X'%s.p.ref(x)[0] for x in X if x not in good]
def fresh(out,s,r,*types):
    for k in [k for k in out.memo if k[0]==id(s) and k[1] in types]: out.memo.pop(k)
    return copy(out,s,r)
def ext(m,ty,need=lambda s,x:True):
    """extension of a type in the model's own record"""
    s,r,_=B.findrec(m); a=s.p.ref(r)[1]; q,n=struct.unpack_from('<QH',s.d,a+W(s.sch,A).off('Extensions'))
    for k in range(n):
        x=struct.unpack_from('<Q',s.d,s.p.ref(q)[1]+8*k)[0]
        if s.p.ref(x)[0]==ty and need(s,x): return s,x
def donor(want,ty):
    """for each model one stock piece that carries an extension of this type -> (file, reference)"""
    want={joaat(m) for m in want}; D={}
    for i in sorted({i for m in want for i,_ in B.rec[m]}):
        if want<=set(D): break
        s=B.src(i)
        for t,a,n in s.p.blocks:
            if t!=E: continue
            for at in range(a,a+n,s.sch[E][0]):
                h=struct.unpack_from('<I',s.d,at+0x44)[0]
                if h in want and h not in D:
                    q,k=struct.unpack_from('<QH',s.d,at+0x28)
                    for j in range(k):
                        x=struct.unpack_from('<Q',s.d,s.p.ref(q)[1]+8*j)[0]
                        if s.p.ref(x)[0]==ty: D[h]=(s,x)
    return D
def FARSTILL(b): d=math.dist(*b); return 70. if d>.9 else 45. if d>.35 else 30.      # still models are shown from here on: figures from the street, small goods from the next room (stock goods of a shop: 20 to 60)
def shells(D):
    import writem as WM; os.makedirs(OUTD+'/shell',exist_ok=True); J=[]
    for f in os.listdir(OUTD+'/shell'): os.remove(OUTD+'/shell/'+f)
    for n,(k,l) in WM.models(D).items(): Q,pal=WM.fit(l); j=WM.write(n,Q,pal,f'{OUTD}/shell/{n}.zdr'); j['room']=k; J.append(j)
    json.dump(J,open(OUTD+'/shell/models.json','w'),indent=1); return J
LISTOF={**{v:k for k,v in NAME.items()},'porch_back':'back door','porch_side':'side door','porch_garage':'garage',**{v[0]:n for n,v in room.FRAMES.items() if v[0].startswith('door_')}}
def shape(r_,c,x_,inv):
    """a further light as tube, spot or point: values of the stock tubes (int_clt_6) where they differ from the lamp it was copied from. cut = (normal into the room, distance to the wall behind, softness): stock ends a fill there instead of giving it a shadow"""
    F=lambda m,*v:struct.pack_into(f'<{len(v)}f',r_,c.off(m),*v); K=x_['kind']; struct.pack_into('<I',r_,c.off(0x1CBBBE30),dict(point=0xFF000001,spot=0xFF000002,tube=0xFF000004)[K]); pos=B.rot(inv,[0,0,0]); F(0x39A625E4,*struct.unpack_from('<3f',r_,c.off(0x30ECA388)))
    fl=struct.unpack_from('<I',r_,c.off(0x67D26872))[0]&~0x401C0; fl|=0x180 if x_.get('shadow') else 0
    if x_.get('cut'): n_,d_,s_=x_['cut']; fl|=0x40000; F(0x5D5B85C4,*B.rot(inv,n_),d_,s_)
    struct.pack_into('<I',r_,c.off(0x67D26872),fl); F(0x4BAA50C5,x_.get('src',0. if K=='tube' else .1)); F(0x455C3938,*[x_.get('cone',(10.,25.))[0]]); F(0xF8D9E344,*[x_.get('cone',(10.,25.))[1]])
    t=x_.get('tan'); d=x_.get('dir') or ((1.,0.,0.) if t and abs(t[1])>.5 else (0.,1.,0.)); t=t or ((1.,0.,0.) if abs(d[0])<.9 else (0.,1.,0.)); F('direction',*B.rot(inv,d)); F('tangent',*B.rot(inv,t)); F(0x2D3F79C0,x_.get('len',1.),0.,0.)
    if x_.get('hours'): struct.pack_into('<I',r_,c.off(0x8609D52C),x_['hours'])      # bit h = burns in hour h; every other lamp of ours keeps the stock value (all day)
def held(b,q,c,p):
    """a record of the lamp itself without its shadow, or cut at the wall behind it"""
    a=q+c.off(0x67D26872); fl,=struct.unpack_from('<I',b,a); fl=fl&~0x180 if p.get('noshadow') else fl
    if p.get('cut'): n_,d_,s_=p['cut']; q_=p['quat']; fl|=0x40000; struct.pack_into('<5f',b,q+c.off(0x5D5B85C4),*B.rot((-q_[0],-q_[1],-q_[2],q_[3]),n_),d_,s_)
    struct.pack_into('<I',b,a,fl)
def relamp(b,q,c,p,lp):
    """colour, cone and aim of one light record; 'to' = a point of the store the beam looks at"""
    if lp.get('rgb'): b[q+c.off(0x5BDC13E3):q+c.off(0x5BDC13E3)+3]=bytes(lp['rgb'])
    if lp.get('cone'): struct.pack_into('<f',b,q+c.off(0x455C3938),lp['cone'][0]); struct.pack_into('<f',b,q+c.off(0xF8D9E344),lp['cone'][1])
    if lp.get('to'):
        at=[u+v for u,v in zip(p['pos'],B.rot(p['quat'],struct.unpack_from('<3f',b,q+c.off(0x30ECA388))))]; w=[u-v for u,v in zip(lp['to'],at)]; n=math.sqrt(sum(x*x for x in w)); x_,y_,z_,w_=p['quat']; d=B.rot((-x_,-y_,-z_,w_),[x/n for x in w])
        t=[1.,0,0] if abs(d[0])<.9 else [0,1.,0]; s=sum(u*v for u,v in zip(t,d)); t=[u-s*v for u,v in zip(t,d)]; n=math.sqrt(sum(x*x for x in t)); struct.pack_into('<3f',b,q+c.off('direction'),*d); struct.pack_into('<3f',b,q+c.off('tangent'),*[x/n for x in t])
def make_def(SJ,PL,G):
    T=B.src(B.idx[FRAME]); sch=T.sch; DD=B.src(B.idx['ds23_har_1']); out=Out(sch); z=L.Edit(DD.d); o=next(at for r in z.refs(z.at(z.u('Q',0x20))+z.f(ROOTT,0x018A3B1B)) for t,at in [z.p.ref(r)] if t==S)
    raw=lambda t,at:DD.d[at:at+sch[t][0]]; O=lambda m:o+z.f(S,m); f=struct.unpack_from; log=dict(lamps=[],rows=[],flags=[],cut=[],doors=[]); have={t for t,_,_ in T.p.blocks}; OWN={j['name']:j['box'] for j in SJ}; OWN.update({p['model']:water.BOX for p in PL if p['model']==water.NAME_}); OWN.update({p['model']:sky.BOX for p in PL if p['model']==sky.NAME_}); SB={r['file']:r['box'] for r in stills.load().values()}; OWN.update({p['model']:SB[p['model']] for p in PL if p.get('still')}); STILLS={p['model'] for p in PL if p.get('still')}
    fixed=lambda t,at,w,m,tt,oo,n:(out.put_ref(t,at,w.off(m),tt,oo),struct.pack_into('<HH',out.b[t],at+w.off(m)+8,n,n)) if n else None
    def reflist(ty,ats): k=out.alloc(7,bytes(8*len(ats))); [out.put_ref(7,k,8*j,ty,x) for j,x in enumerate(ats)]; return k
    items=[]; where={}; BOXR=dict(OWN)
    for m in sorted({p['model'] for p in PL}|set(OWN)):                                      # 1. model records
        if m in OWN:
            r=next(r for r in z.refs(z.at(z.u('Q',0x20))+z.f(ROOTT,0x018A3B1B)) if z.p.ref(r)[0]==A and z.u('I',z.at(r)+z.f(A,'name'))==joaat('ds23_har_1_gf_shop_shl')); w=W(sch,A,raw(A,z.at(r))); B.SHELL,(B.BLO,B.BHI)=m,OWN[m]; B.shell_rec(w); w.put(0xBF74DFA7,'f',DRAW if m not in STILLS else FARSTILL(OWN[m])); items.append((m,A,out.alloc(A,w.b))); where[m]='ours'; continue
        s,r,wh=B.findrec(m); s,r,cutx=known(s,r,have); cutx and log['cut'].append((m,cutx)); t,at=copy(out,s,r); where[m]=wh; b=out.b[A]; h=W(sch,A)
        for k,q in((h.off('flags'),'I'),(h.off(0xC067A638),'Q')): v,=f('<'+q,b,at+k); struct.pack_into('<'+q,b,at+k,v&~0x01000000)
        items.append((m,t,at)); BOXR[m]=(f('<3f',b,at+h.off(0xD9EF8236)),f('<3f',b,at+h.off(0xE78AA618)))
    proto=raw(E,z.at(z.refs(O(0xCCAB9307))[8])); don=donor([p['model'] for p in PL if p.get('row')],PX); dod=donor([p['model'] for p in PL if p.get('door')],DX); ext_off=W(sch,E).off('Extensions')      # 2. pieces
    def lamp(p):
        r=ext(p['model'],LX,lambda s,x:f('<H',s.d,s.p.ref(x)[1]+40)[0])
        if not r: return None
        s,x=r; n0=len(out.b.get(LR,b'')); e=fresh(out,s,x,LX,LR); b=out.b[LR]; c=W(s.sch,LR); lp=p.get('light') if isinstance(p.get('light'),dict) else None; own=(lp['i'],lp['r']) if lp else p.get('light') or LAMP.get(p['model']); k=[]
        for q in range(n0,len(b),672):
            fl=q+c.off('flags'); struct.pack_into('<I',b,fl,f('<I',b,fl)[0]&~0x40000); pl=q+c.off(0x5D5B85C4); b[pl:pl+8*s.sch[0xD11E1A9B][0]]=bytes(8*s.sch[0xD11E1A9B][0]); io,ro=q+c.off('intensity'),q+c.off(0xCC6806E8); i,=f('<f',b,io); rg,=f('<f',b,ro)
            if rg>=1:
                if own: i,rg=own[:2]
                if lp: relamp(b,q,c,p,lp)
                if p.get('rgb'): b[q+c.off(0x5BDC13E3):q+c.off(0x5BDC13E3)+3]=bytes(p['rgb'])
                struct.pack_into('<f',b,io,i); struct.pack_into('<f',b,ro,rg)
            elif lp and 'glow' in lp and rg>=.2 and i>0: i=lp['glow']; struct.pack_into('<f',b,io,i)
            i*=p.get('fac',1.); struct.pack_into('<f',b,io,i); held(b,q,c,p); k.append((round(i,2),round(rg,2)))
        if p.get('more'):      # plain lights without a lamp model of their own: further records in this lamp's list
            assert not [1 for t_,*_ in out.fix if t_==LR],'light records hold references'; assert len(b)==n0+672*len(k) and k; base=bytes(b[n0:n0+672]); q_=p['quat']; inv=(-q_[0],-q_[1],-q_[2],q_[3])
            for x_ in p['more']:
                r_=bytearray(base); struct.pack_into('<I',r_,c.off(0x1CBBBE30),0xFF000001); struct.pack_into('<f',r_,c.off('intensity'),x_['i']); struct.pack_into('<f',r_,c.off(0xCC6806E8),x_['r']); r_[c.off(0x5BDC13E3):c.off(0x5BDC13E3)+3]=bytes(x_['rgb']); struct.pack_into('<3f',r_,c.off(0x30ECA388),*B.rot(inv,[u-v for u,v in zip(x_['p'],p['pos'])])); 'kind' in x_ and shape(r_,c,x_,inv); b.extend(r_); k.append((x_['i'],x_['r']))
            n_=len(k); struct.pack_into('<HH',out.b[LX],e[1]+40,n_,n_)
        log['lamps'].append((p['model'],str(p['list']),k)); return e
    def dress(p): s,x=don[joaat(p['model'])]; e=fresh(out,s,x,PX); struct.pack_into('<I',out.b[PX],e[1]+32,int(p['row'],16)); log['rows'].append((p['model'],p['row'])); return e
    def door(p):
        """the working door's record once more on the piece, as stock does. Byte 59 = 1 is a door LOCKED from the start (stock: vaults 19 of 19, secure shop doors 9 of 9, toilet stalls 0 of 50); the first stock piece found may be such a one (goods and back door, 12-26): always 0 here"""
        r=dod.get(joaat(p['model'])); src='stock piece'
        if not r: r=ext(p['model'],DX); src='model'
        assert r,('no door record',p['model']); s,x=r; e=copy(out,s,x); out.b[DX][e[1]+59]=0; log['doors'].append((p['model'],p['list'],src)); return e
    def piece(name,model,pos,q,tint,fl,exts=()):
        w=W(sch,E,proto); assert not any(w.b[ext_off:ext_off+12]); w.put(0x1B60404D,'Q',name64(name)); w.put(0x77DD4010,'4f',-q[0],-q[1],-q[2],q[3]); w.put(0xC8A7B90A,'Q',name64(model)); w.put(0xA023A02C,'I',joaat(model)); w.put(0x01166164,'3f',*pos); w.put('flags','I',fl); w.put(0x3C852527,'I',tint or 0); w.put(0x11867B6F,'I',0)
        at=out.alloc(E,w.b); log['flags'].append((name,model,fl))
        if exts: k=out.alloc(7,bytes(8*len(exts))); [out.put_ref(7,k,8*j,*x) for j,x in enumerate(exts)]; fixed(E,at,w,'Extensions',7,k,len(exts))
        return at
    X=[piece(f'{ROOM} {j["name"]}',j['name'],(0,0,0),(0,0,0,1),0,B.SHELLFLAG&~8) for j in SJ]; WHERE=[LISTOF[j['room']] for j in SJ]; mirrors=[]
    for i,p in enumerate(PL):
        m=p['model']; q=p['quat']; n=math.sqrt(sum(x*x for x in q)); assert abs(n-1)<1e-3,m; q=[x/n for x in q]; fl=FLAGS[joaat(m)].most_common(1)[0][0] if joaat(m) in FLAGS else 0x180090
        fl=GLASSFLAG if m.startswith('glass_frag_') else 0x180094 if m==water.NAME_ else fl&~0x20 if p.get('door') else fl|0x20                                            # 0x20 = stands fixed; a working door must not have it
        ex=[x for x in(dress(p) if p.get('row') else None,None if m in OWN or p.get('own') else lamp(p),door(p) if p.get('door') else None) if x]; X.append(piece(f'{ROOM} piece {i}',m,p['pos'],q,p.get('tint'),fl,ex)); WHERE.append(p['list'])
        if m in MIR and not p.get('noglass'): (x0,z0),(x1,z1),y,*s_=MIR[m]; mirrors.append((p['list'],[[a+b for a,b in zip(p['pos'],B.rot(q,v))] for v in(((x0,y,z1),(x0,y,z0),(x1,y,z0),(x1,y,z1)) if s_ else ((x1,y,z1),(x1,y,z0),(x0,y,z0),(x0,y,z1)))]))
    names=[x[0] for x in OPEN]; assert all(w_ in names or w_ in NAME for w_ in WHERE),{w_ for w_ in WHERE if w_ not in names and w_ not in NAME}; NR=13; BB={r:([min(q[3+2*k] if 0 else 0 for q in RR) for k in range(3)],0) for r,RR in ()}
    PT={r:bodies.plainmesh(RR)[0] for r,RR in bodies.bodies(G)}; BB={r:([min(p[k] for p in Q) for k in range(3)],[max(p[k] for p in Q) for k in range(3)]) for r,Q in PT.items()}; LO=[min(b[0][k] for b in BB.values()) for k in range(3)]; HI=[max(b[1][k] for b in BB.values()) for k in range(3)]
    ALL=[(n,a,b,fl,corners((n,a,b,ax,pl,u0,u1,z0,z1,fl))) for n,a,b,ax,pl,u0,u1,z0,z1,fl in OPEN]+[(f'mirror {i}',r,0,0x584,c) for i,(r,c) in enumerate(mirrors)]; cnt=[sum((a==r)+(b==r) for _,a,b,_,_ in ALL) for r in range(NR)]
    a,_=z.arr(O(0xCD20D7A8)); rs=sch[R][0]; rat=out.alloc(R,DD.d[a:a+rs]+DD.d[a+rs:a+2*rs]*(NR-1)); rb=out.b[R]; proto_v=raw(V,z.arr(a+rs+z.f(R,0x4B496F93))[0])      # 3. rooms
    for i in range(NR):
        lo_,hi_=(LO,HI) if i==0 else BB[i]; w=W(sch,R,rb[rat+rs*i:rat+rs*(i+1)]); B.zero_refs(w); w.put(0xD9EF8236,'4f',*lo_,lo_[0]); w.put(0xE78AA618,'4f',*hi_,hi_[0]); w.put(0x41E225B3,'I',cnt[i])
        if i: w.put('name','I',joaat('ws_effete_'+NAME[i])); w.put(0xA261E0A9,'I',joaat(STRONG if BRIGHT else NORMAL)); w.put(0xC208509C,'I',joaat(B.LIGHT2))
        rb[rat+rs*i:rat+rs*(i+1)]=w.b
        if i:
            l_=[k for k,x in enumerate(WHERE) if x==i]; k=out.alloc(0x15,struct.pack(f'<{len(l_)}I',*l_)); fixed(R,rat+rs*i,w,0x8E05312C,0x15,k,len(l_))
            vol=W(sch,V,proto_v); vol.put(0x672D4771,'4f',*[v-.05 for v in lo_],lo_[0]-.05); vol.put(0x98474238,'4f',*[v+.05 for v in hi_],hi_[0]+.05); vol.put(0xEA55969B,'4f',0,0,-.29,0); vol.put('guid','Q',name64(f'{ROOM} light volume {i}')); fixed(R,rat+rs*i,w,0x4B496F93,V,out.alloc(V,vol.b),1)
    pa,_=z.arr(O(0x89F7E992)); ps=sch[P][0]; pats=out.alloc(P,DD.d[pa:pa+ps]*len(ALL))          # 4. openings, mirrors among them
    for i,(n,a_,b_,fl,c) in enumerate(ALL):
        w=W(sch,P,out.b[P][pats+ps*i:pats+ps*(i+1)]); B.zero_refs(w); w.b[:8]=struct.pack('<Q',name64(f'{ROOM} opening {n}')); assert f('<3I',w.b,8)==(1,0,0x584); struct.pack_into('<3I',w.b,8,a_,b_,fl); l_=[k for k,x in enumerate(WHERE) if x==n]
        out.b[P][pats+ps*i:pats+ps*(i+1)]=w.b; k=out.alloc(0x33,b''.join(struct.pack('<4f',*v,0) for v in c)); fixed(P,pats+ps*i,w,0x4F42AEB3,0x33,k,4)
        if l_: k=out.alloc(0x15,struct.pack(f'<{len(l_)}I',*l_)); fixed(P,pats+ps*i,w,0x8E05312C,0x15,k,len(l_))
    lo=[min([LO[k]]+[j['box'][0][k] for j in SJ])-.05 for k in range(3)]; hi=[max([HI[k]]+[j['box'][1][k] for j in SJ])+.05 for k in range(3)]
    for p in PL:
        c=[[a+b for a,b in zip(p['pos'],B.rot(p['quat'],(x,y,z_)))] for x in(BOXR[p['model']][0][0],BOXR[p['model']][1][0]) for y in(BOXR[p['model']][0][1],BOXR[p['model']][1][1]) for z_ in(BOXR[p['model']][0][2],BOXR[p['model']][1][2])]; lo=[min(lo[k],*[q[k]-.01 for q in c]) for k in range(3)]; hi=[max(hi[k],*[q[k]+.01 for q in c]) for k in range(3)]      # 5. interior record
    w=W(sch,S,raw(S,o)); B.zero_refs(w); w.put(0x8BFB6095,'Q',name64(ROOM)); [w.put(k,'I',joaat(ROOM)) for k in(0x66D9CB52,'name',0xD3C717FC)]; g=name64(ROOM+' guid'); w.put('guid','Q',g); w.put('ID','Q',g); w.put(0xD9EF8236,'3f',*lo); w.put(0xE78AA618,'3f',*hi); w.put(0xBF74DFA7,'f',DRAW); iat=out.alloc(S,w.b)
    fixed(S,iat,w,0xCCAB9307,7,reflist(E,X),len(X)); fixed(S,iat,w,0xCD20D7A8,R,rat,NR); fixed(S,iat,w,0x89F7E992,P,pats,len(ALL)); struct.pack_into('<HH',out.b[S],iat+w.off(0x45BCB930)+8,0,0)
    items.append((ROOM_DEF,S,iat)); items.sort(); rt=W(sch,ROOTT,raw(ROOTT,z.at(z.u('Q',0x20)))); B.zero_refs(rt); at=out.alloc(ROOTT,rt.b); k=out.alloc(7,bytes(8*len(items))); [out.put_ref(7,k,8*j,t,x) for j,(_,t,x) in enumerate(items)]; fixed(ROOTT,at,rt,0x018A3B1B,7,k,len(items))      # 6. root
    return B.layout(T,out,(ROOTT,at)),dict(where=where,lists=WHERE,box=[lo,hi],pieces=len(X),models=len(items)-1,openings=len(ALL),mirrors=len(mirrors),out0=sum(b==0 for _,_,b,_,_ in ALL),log=log)
def turned(lo,hi):
    c=[rot2((x,y,z)) for x in(lo[0],hi[0]) for y in(lo[1],hi[1]) for z in(lo[2],hi[2])]; return [min(p[k] for p in c) for k in range(3)],[max(p[k] for p in c) for k in range(3)]
def make_map(src,j):
    B.SRC_MAP=src; lo,hi=turned(*j['box']); b=B.make_map(MAP,ROOM,AT,j['out0'],[],lo,hi); z=L.Edit(b,0x6AB0); h=z.at(z.u('Q',0x20)); e=z.at(z.refs(h+z.f(L.HEAD,0xCCAB9307))[0]); I=lambda m:e+z.f(L.INST,m); q=quat(TURN); z.put('4f',I('rotation'),*q)      # plain, as in the 626 stock maps
    z.put('H',I(0xD89231BD),0xFFFF); z.put('B',I(0x6C8F1715),5); z.put('B',I(0x84799847),0xFF)        # no far copy: stands alone (orphan), as all 261 stock interiors without one
    z.cut(I(0x72631399),0); [z.cut(I(0x02B246C3)+16*k,0) for k in range(4)]                       # objects tied to pieces (own-interior.md 10)
    sx,dn,up=REACH_; box=[lo[0]+AT[0]-sx,lo[1]+AT[1]-sx,lo[2]+AT[2]-dn],[hi[0]+AT[0]+sx,hi[1]+AT[1]+sx,hi[2]+AT[2]+up]
    for m,v in((0xDD22821F,box[0]),(0xA22EA335,box[1])): z.put('4f',h+z.f(L.HEAD,m),*v,v[0])
    j['load']=box; return bytes(z.d)
def models(G,out):
    """collision and inside mesh in one archive with the head of int_igm_1's"""
    I=L.LEV+'/levels/americas/interiors/instanced/int_igm_interiors.rpf/int_igm_1_gfa_bespoke'; IG='levels/americas/interiors/instanced/int_igm_interiors'; zb=bodies.zbn(L.cat(I+'.zbn'),G); zm=bodies.zmt(L.cat(L.LEV+f'/levels/americas/interiors/unique/ds_interiors.rpf/{ZFRAME}.zmt'),G)
    def fm(t,y):
        for r in t.rows:
            struct.pack_into('<Q',y,r[L.NAME][0],name64(ROOM))
            if L.HASH in r: struct.pack_into('<I',y,r[L.HASH][0],joaat(ROOM)); x=r[L.KEYS][0]; a,n=struct.unpack_from('<2I',y,x); assert n==1; struct.pack_into('<Q',y,x+a,name64(ROOM))
            else: struct.pack_into('<6f',y,r[L.BOX][0],*struct.unpack_from('<3f',zb,0x30),*struct.unpack_from('<3f',zb,0x20))
    L.archive(out,IG,[('int_igm_1_gfa_bespoke',6,zb,len(zb)),('int_igm_1_gfa_bespoke',11,zm,len(zm))],fm)
def shell_rpf(J,out):
    """own models: as in shell/pack.sh, pattern entry = a stock shell of the same virtual size"""
    EXE=L.GAME+'/game_scarlett_master.exe'; ENT='3f12fb41994ca258'; HX='678bfd8d92ef46b6'; env={**os.environ,'GAME_EXE':EXE}; WS='@W@/a/store-interior-2/tool/wssign.exe'
    def run(*a): q=subprocess.run(a,capture_output=True,env=env); assert not q.returncode,(a[:3],(q.stdout+q.stderr)[-600:]); return q.stdout
    open('src/tmp/base.bin','wb').write(run(L.V,'cat','--exe',EXE,f'{L.GAME}/levels.rpf/{HX}.rpf/{ENT}.zdr')); run(WS,'make',L.GAME+'/levels.rpf',HX,'src/tmp/two.rpf',f'{ENT}=src/tmp/base.bin=11408',*[f"{j['key64']}:{ENT}={OUTD}/shell/{j['name']}.zdr=11408" for j in J]); os.path.exists(out) and os.remove(out); run(L.V,'edit','--exe',EXE,'--rm',ENT+'.zdr','-o',out,'src/tmp/two.rpf'); os.remove('src/tmp/two.rpf'); os.remove('src/tmp/base.bin'); import piclists; piclists.own(out)      # each row names the pictures of its own model (materials, 12-27)
def main():
    B.ROOM,B.ROOM_DEF,B.AT=ROOM,ROOM_DEF,AT; L.GROUP=GROUP; DS='levels/americas/map/environment/island_01/city/downtown_south/ds_metadata'
    import sections; G=room.grid(); PL=[dict(p,quat=quat(p['yaw'])) for p in fit.places(G)]; take=sections.wanted(SECTIONS); SP,D,LISTS,note=sections.take(take,G); LISTOF.update(LISTS); bodies.FURN=sections.solids(take,G) if take else []; PL+=[dict(p,quat=quat(p['yaw'],p.pop('q0',None))) for p in SP]
    if 'ACTIVITY' in take: PL.append(dict(model=water.NAME_,pos=water.AT_,yaw=0,quat=(0.,0.,0.,1.),list=ACT,own=1,sec='ACTIVITY',why='water of the pool')); water.build(OUTD+'/leonida_effete_room_water.rpf',L,name64)
    elif os.path.exists(OUTD+'/leonida_effete_room_water.rpf'): os.remove(OUTD+'/leonida_effete_room_water.rpf')
    if sky.DAY!='0': PL+=[dict(model=sky.NAME_,pos=p,yaw=sky.YAW,quat=quat(sky.YAW),list='skylight',own=1,sec='HALL',why='glass roof without its painted panes') for p in sky.AT_]; print('open roof',sky.build(OUTD+'/leonida_effete_room_sky.rpf',L,name64))
    elif os.path.exists(OUTD+'/leonida_effete_room_sky.rpf'): os.remove(OUTD+'/leonida_effete_room_sky.rpf')
    import unfight; print(unfight.nudge(PL,HERE+'/nudge.json'),'pieces moved by a hair',flush=True)
    json.dump(sections.WHO,open(OUTD+'/bodies.json','w'))
    ST=stills.load(); SN=sorted({p['still'] for p in PL if p.get('still')}); stf=stills.archive(OUTD+'/leonida_effete_room_stills.rpf',SN,ST,L); print(len(stf),'still models packed',flush=True)
    if LAMPS=='plan': PL+=[dict(p,quat=quat(p['yaw'])) for p in fit.lamps(G,take)]
    GRAB=[p['model'] for p in PL if p['model'].startswith('prop_am_collect_') or (p['model'].startswith('gmt_acc_hat_') and p['model'].endswith('_proxy'))]; assert not GRAB,('can be picked up',GRAB)
    if os.environ.get('LIGHTS')!='old' and take: import lightplan; print('light plan',lightplan.apply(PL)); os.environ.get('LIGHTS2')!='old' and print('light plan 2',__import__('lightplan2').apply(PL))
    [p.update(noshadow=1) for p in PL if p['model'] in('prop_am_lighting_emergency_01a','prop_am_torch_02a')]      # their 12 lamps have strength 0 (store-optimize-1, 12-27): no shadow asked for
    SJ=shells(D); d,j=make_def(SJ,PL,G); m=make_map(L.cat(L.LEV+'/'+DS+'.rpf/'+L.SALON_MAP+'.zmap'),j); L.archive(OUTD+'/leonida_effete_room_maps.rpf',DS,[(L.SALON_MAP,73,m,0x6AB0)],B.row(MAP,ROOM_DEF,m)); B.defs(d,ROOM_DEF,OUTD+'/leonida_effete_room_defs.rpf'); models(G,OUTD+'/leonida_effete_room_models.rpf'); shell_rpf(SJ,OUTD+'/leonida_effete_room_shell.rpf')
    from geo import MATS; ownp=sorted({MATS[m]['own'].replace(stills.picname(''),'') for x in SJ for m in x['materials'] if 'own' in MATS[m]}|({'sign','awning','awnfar','awnhem','winglow','windark'}&set(stills.OWNPICS))); PC=stills.pictures(OUTD+'/pack',SN,ST,ownp); j['still']=dict(models=stf,names=SN,pictures=PC,own=ownp); j['switches_rows']=sorted(sections.ROWS)
    j.update(sections=take,notes=note,switches=dict(SECTIONS=SECTIONS,LAMPS=LAMPS,MAINDOOR=fit.MAINDOOR,GARAGE=fit.GARAGE,BRIGHT=BRIGHT),map=MAP,room=ROOM,definition=ROOM_DEF,at=AT,turn=TURN); json.dump(j,open(OUTD+'/made.json','w'),indent=0); json.dump([{k:v for k,v in p.items()} for p in PL],open(OUTD+'/places.json','w'))
    print(j['pieces'],'pieces',j['models'],'models',j['openings'],'openings',j['out0'],'to the street or mirrors;',len(j['log']['lamps']),'pieces with light',len(j['log']['doors']),'working doors; left out',j['log']['cut']); print({f:os.path.getsize(OUTD+'/'+f) for f in os.listdir(OUTD) if f.endswith('.rpf')},note)
if __name__=='__main__': main()
