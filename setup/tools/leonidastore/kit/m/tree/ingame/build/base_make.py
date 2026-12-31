"""Test C: the FURNISHED studio as an interior of our own, and test B2 (our shell model in the lead's small room).
Run: sh run.sh make.py   (then check.py). Works on the player's own game files; installs nothing.
Definition C is written into the data area of a stock definition (sn27_tat_1): header, schema and size stay the game's, so no
part of the file moves across its 64 KiB cut. Every record is a copy: models from stock definitions, room / opening / interior
from ds23_har_1; see README lines in handoff\\research\\own-interior.md for the list."""
import sys,os,json,math,struct,pickle,shutil,collections
sys.path[:0]=['lead','.']
import build as L; import graph; from graph import Src,Out,copy; from pso import Pso; from toc import Toc; from desk_ztyp import joaat,name64
HERE=os.getcwd(); L.HERE=HERE; L.W='../../../studio-real-room-1/tool/target/release/wssign.exe'; L.W=os.path.abspath(L.W)
A,S,E,R,P,V,SET,ROOTT=0x82D6FC83,0x10506455,0xCE501483,0x0B1811F1,0x995072CA,0x7BEF699E,0xD6A799F9,0xD98BB561
ZT='@W@/a/store-team-1/ingame/ztyp/'; files,rec=pickle.load(open('rec.pkl','rb')); nm=pickle.load(open('nm.pkl','rb')); flags=pickle.load(open('flags.pkl','rb'))
base=lambda i:nm.get(int(files[i].split('/')[-1][:16],16)) or files[i]; arcn=lambda i:nm.get(int(files[i].split('/')[1][:16],16)) or files[i].split('/')[1]
idx={}
for i in range(len(files)): idx.setdefault(base(i),i)
_s={}
def src(i):
    if i not in _s: _s[i]=Src(open(ZT+files[i],'rb').read())
    return _s[i]
PL=json.load(open('../../../studio-shell-1/places-fixed.json',encoding='utf-8')); PLACES=PL['places']; SH=json.load(open('../../../studio-shell-1/out/shell.json'))
SHELL=SH['name']; BLO,BHI=SH['box']                         # the shell's own box
LO,HI=(-4.88,-4.88,0.0),(4.88,4.88,4.11)                    # solid box = collision.json (walls, floor at 0, ceiling)
ROOM,ROOM_DEF='ws_studio_1_gfa','ws_studio_1'; AT=(-220.0,-368.0,-57.0); LIGHT='tw4_26_str_1_gfa'; LIGHT2='Interior_Deep'
CHAIR,TAT=0x749E2617,0xE882B940; SETS={'prop_am_chair_barber_02a':CHAIR,'prop_am_chair_tattoo_01a':TAT,'prop_am_chair_stool_08a':TAT,'prop_am_arm_rest_01b':TAT}
# flags where no stock interior places the model: the commonest value of its kind, taken from the named stock model
LIKE={'prop_am_cs_window_skymr_01a':0x180090,'prop_am_ld_bk04_bedroom_blinds_01a_batchlod':0x180090}
SHELLFLAG=0x18009C                                           # ds23_har_1_gf_shop_shl
MIR={'mint_am_mirror_wall_01c':((-.5,-.5),(.5,.5),-.01),     # as in 68 stock places of this very model
     'mint_mirror_stand_01a':((-.29,.58),(.29,2.03),-.042)}  # its oval glass (y -0.037), 5 mm in front, as prop_am_bedroom_mirror_01a in sb04_clt_1
BRIGHT='E756937E'
CBOX=(-6.30,-6.31,-1.0),(5.69,5.10,4.136)                    # holds every piece: carpet and rose floor go on behind the walls
def rot(q,v):
    x,y,z,w=q; a=(y*v[2]-z*v[1],z*v[0]-x*v[2],x*v[1]-y*v[0]); b=(y*a[2]-z*a[1],z*a[0]-x*a[2],x*a[1]-y*a[0]); return [v[i]+2*w*a[i]+2*b[i] for i in range(3)]
class W:
    """a structure as bytes with named members"""
    def __init__(s,sch,t,raw=None): s.sch,s.t=sch,t; s.b=bytearray(raw if raw else sch[t][0])
    def off(s,m): m=m if isinstance(m,int) else joaat(m); return next(o for n,o,ty,r,e in s.sch[s.t][1] if n==m)
    def put(s,m,f,*v): struct.pack_into('<'+f,s.b,s.off(m),*v)
def zero_refs(w):
    for off,kind,_ in graph.slots(w.sch,w.t): w.b[off:off+(8 if kind==7 else 16)]=bytes(8 if kind==7 else 16)
def findrec(m):
    """a stock record of the model: from an interior where there is one, else its home; always as interiors carry it (bit 01000000 clear)"""
    X=rec[joaat(m)]; i,o=min(X,key=lambda x:('interiors_metadata' not in arcn(x[0]),not arcn(x[0]).startswith(('am_','modular','interior_')),x)); s=src(i)
    k=next(k for k,(t,a,n) in enumerate(s.p.blocks) if t==A and a<=o<a+n); return s,k+1|(o-s.p.blocks[k][1])<<20,base(i)
def make_def(bright=False):
    T=src(idx['sn27_tat_1']); sch=T.sch; D=src(idx['ds23_har_1']); out=Out(sch); z=L.Edit(D.d); o=next(at for r in z.refs(z.at(z.u('Q',0x20))+z.f(ROOTT,0x018A3B1B)) for t,at in [z.p.ref(r)] if t==S)
    raw=lambda t,at:D.d[at:at+sch[t][0]]; O=lambda m:o+z.f(S,m); log=[]
    fixed=lambda t,at,w,m,tt,oo,n: (out.put_ref(t,at,w.off(m),tt,oo),struct.pack_into('<HH',out.b[t],at+w.off(m)+8,n,n)) if n else None
    # 1. model records, in the order of their names as in stock files
    names=sorted({p['model'] for p in PLACES}|{SHELL}); items=[]; where={}
    for m in names:
        if m==SHELL:
            r=next(r for r in z.refs(z.at(z.u('Q',0x20))+z.f(ROOTT,0x018A3B1B)) if z.p.ref(r)[0]==A and z.u('I',z.at(r)+z.f(A,'name'))==joaat('ds23_har_1_gf_shop_shl')); w=W(sch,A,raw(A,z.at(r))); shell_rec(w); items.append((m,A,out.alloc(A,w.b))); where[m]='ds23_har_1 (record of ds23_har_1_gf_shop_shl)'; continue
        s,r,wh=findrec(m); t,at=copy(out,s,r); where[m]=wh; b=out.b[A]; h=W(sch,A)
        for k,f in ((h.off('flags'),'I'),(h.off(0xC067A638),'Q')): v,=struct.unpack_from('<'+f,b,at+k); struct.pack_into('<'+f,b,at+k,v&~0x01000000)
        items.append((m,t,at))
    # 2. the pieces
    proto=raw(E,z.at(z.refs(O(0xCCAB9307))[8])); used=[]                                   # a plain wall picture of ds23 without extension
    def piece(name,model,pos,q,tint,fl,state=0,ext=None):
        w=W(sch,E,proto); assert not any(w.b[w.off('Extensions'):w.off('Extensions')+12]); w.put(0x1B60404D,'Q',name64(name)); w.put(0x77DD4010,'4f',-q[0],-q[1],-q[2],q[3])   # stored inverse
        w.put(0xC8A7B90A,'Q',name64(model)); w.put(0xA023A02C,'I',joaat(model)); w.put(0x01166164,'3f',*pos); w.put('flags','I',fl); w.put(0x3C852527,'I',tint or 0); w.put(0x11867B6F,'I',state)
        at=out.alloc(E,w.b); used.append((name,model,fl))
        if ext: x=out.b[7] if 7 in out.b else None; k=out.alloc(7,bytes(8)); out.put_ref(7,k,0,*ext); fixed(E,at,w,'Extensions',7,k,1)
        return at
    B=[]; G={CHAIR:[],TAT:[]}; B.append(piece(f'{ROOM} shell',SHELL,(0,0,0),(0,0,0,1),0,SHELLFLAG)); mirrors=[]
    for i,p in enumerate(PLACES):
        m=p['model']; assert abs(sum(x*x for x in p['rotation_xyzw'])-1)<2e-4,m; n=math.sqrt(sum(x*x for x in p['rotation_xyzw'])); q=[x/n for x in p['rotation_xyzw']]
        fl=flags[m].most_common(1)[0][0] if m in flags else LIKE.get(m,0x180090); st=0; ext=None
        if bright and m=='prop_am_light_panel_led_01b': st=int(BRIGHT,16); ext=bright_ext(out)
        (G[SETS[m]] if m in SETS else B).append(piece(f'{ROOM} piece {i}',m,p['position'],q,p.get('tintnum'),fl,st,ext))
        if m in MIR:
            (x0,z0),(x1,z1),y=MIR[m]; mirrors.append((m,[[a+b for a,b in zip(p['position'],rot(q,v))] for v in ((x1,y,z1),(x1,y,z0),(x0,y,z0),(x0,y,z1))]))
    assert len(mirrors)==2
    def reflist(ty,ats):
        k=out.alloc(7,bytes(8*len(ats))); [out.put_ref(7,k,8*j,ty,x) for j,x in enumerate(ats)]; return k
    # 3. rooms: outside and ours, both ds23's records
    a,_=z.arr(O(0xCD20D7A8)); rs=sch[R][0]; rat=out.alloc(R,D.d[a:a+2*rs]); rb=out.b[R]
    vol=W(sch,V,raw(V,z.arr(a+rs+z.f(R,0x4B496F93))[0])); vol.put(0x672D4771,'4f',*[v-.05 for v in LO],LO[0]-.05); vol.put(0x98474238,'4f',*[v+.05 for v in HI],HI[0]+.05); vol.put(0xEA55969B,'4f',0,0,-.29,0); vol.put('guid','Q',name64(ROOM+' light volume')); vat=out.alloc(V,vol.b)
    for i in range(2):
        w=W(sch,R,rb[rat+rs*i:rat+rs*(i+1)]); zero_refs(w); w.put(0xD9EF8236,'4f',*LO,LO[0]); w.put(0xE78AA618,'4f',*HI,HI[0]); w.put(0x41E225B3,'I',2)
        if i: w.put('name','I',joaat('ws_studio')); w.put(0xA261E0A9,'I',joaat(LIGHT)); w.put(0xC208509C,'I',joaat(LIGHT2))
        rb[rat+rs*i:rat+rs*(i+1)]=w.b
        if i: k=out.alloc(0x15,struct.pack(f'<{len(B)}I',*range(len(B)))); fixed(R,rat+rs*i,w,0x8E05312C,0x15,k,len(B)); fixed(R,rat+rs*i,w,0x4B496F93,V,vat,1)
    # 4. mirror openings: ds23's own mirror record
    pa,_=z.arr(O(0x89F7E992)); pats=out.alloc(P,b''.join(D.d[pa:pa+sch[P][0]] for _ in mirrors))
    for i,(m,c) in enumerate(mirrors):
        w=W(sch,P,out.b[P][pats+88*i:pats+88*i+88]); zero_refs(w); w.b[:8]=struct.pack('<Q',name64(f'{ROOM} mirror {i}')); assert struct.unpack_from('<3I',w.b,8)==(1,0,0x584); out.b[P][pats+88*i:pats+88*i+88]=w.b
        k=out.alloc(0x33,b''.join(struct.pack('<4f',*v,0) for v in c)); fixed(P,pats+88*i,w,0x4F42AEB3,0x33,k,4)
    # 5. entity sets, empty records of ds23's own set
    sa,_=z.arr(O(0x45BCB930)); ss=sch[SET][0]; sat=out.alloc(SET,D.d[sa:sa+ss]*2)
    for i,(g,l) in enumerate(G.items()):
        w=W(sch,SET,out.b[SET][sat+ss*i:sat+ss*i+ss]); zero_refs(w); w.put('name','I',g); out.b[SET][sat+ss*i:sat+ss*i+ss]=w.b
        fixed(SET,sat+ss*i,w,0xCCAB9307,7,reflist(E,l),len(l)); fixed(SET,sat+ss*i,w,0xDDFC2211,0x15,out.alloc(0x15,struct.pack(f'<{len(l)}I',*[1]*len(l))),len(l))
    # 6. the interior record
    w=W(sch,S,raw(S,o)); zero_refs(w); w.put(0x8BFB6095,'Q',name64(ROOM)); [w.put(k,'I',joaat(ROOM)) for k in (0x66D9CB52,'name',0xD3C717FC)]; g=name64(ROOM+' guid'); w.put('guid','Q',g); w.put('ID','Q',g)
    w.put(0xD9EF8236,'3f',*CBOX[0]); w.put(0xE78AA618,'3f',*CBOX[1]); iat=out.alloc(S,w.b)
    fixed(S,iat,w,0xCCAB9307,7,reflist(E,B),len(B)); fixed(S,iat,w,0xCD20D7A8,R,rat,2); fixed(S,iat,w,0x89F7E992,P,pats,2); fixed(S,iat,w,0x45BCB930,SET,sat,2)
    # 7. root
    items.append((ROOM_DEF,S,iat)); items.sort(); rt=W(sch,ROOTT,raw(ROOTT,z.at(z.u('Q',0x20)))); zero_refs(rt); at=out.alloc(ROOTT,rt.b); k=out.alloc(7,bytes(8*len(items))); [out.put_ref(7,k,8*j,t,x) for j,(_,t,x) in enumerate(items)]; fixed(ROOTT,at,rt,0x018A3B1B,7,k,len(items))
    return layout(T,out,(ROOTT,at)),where,used,mirrors,[p for p in B],G
def shell_rec(w):
    for k in (0x8BFB6095,0x99D56B7B,0x3594390A): w.put(k,'Q',name64(SHELL))               # own key, picture list key and model key, as most stock models have it
    for k in (0x66D9CB52,'name',0xD3C717FC,0x9A77C7C5): w.put(k,'I',joaat(SHELL))
    g=name64(SHELL+' guid'); w.put('guid','Q',g); w.put('ID','Q',g); mid=[(a+b)/2 for a,b in zip(BLO,BHI)]; r=math.dist(BLO,BHI)/2
    w.put(0xD9EF8236,'3f',*BLO); w.put(0xE78AA618,'3f',*BHI); w.put(0xD61872FF,'3f',*mid); w.put(0x82E8C5DE,'f',r); w.put(0xAD5D5B4C,'f',8+r)
def bright_ext(out):
    """the light extension of a ceiling panel in ky34_gun_1 (state E756937E), its cutting planes taken out"""
    s=src(idx['ky34_gun_1']); h=joaat('prop_am_light_panel_led_01b'); sz=s.sch[E][0]
    for t,a,n in s.p.blocks:
        if t!=E: continue
        for at in range(a,a+n,sz):
            if struct.unpack_from('<I',s.d,at+0x44)[0]==h and struct.unpack_from('<I',s.d,at+0x4c)[0]==int(BRIGHT,16) and struct.unpack_from('<H',s.d,at+0x30)[0]==1:
                q,=struct.unpack_from('<Q',s.d,at+0x28); r,=struct.unpack_from('<Q',s.d,s.p.ref(q)[1]); assert s.p.ref(r)[0]==0x27922C43
                n0=len(out.b.get(0xF54B227B,b'')); out.memo.pop((id(s),*s.p.ref(r),1),None); [out.memo.pop(k) for k in [k for k in out.memo if k[0]==id(s) and k[1]==0xF54B227B]]; x=copy(out,s,r); b=out.b[0xF54B227B]; c=W(s.sch,0xF54B227B)
                for p in range(n0,len(b),672): b[p+c.off(0x5D5B85C4):p+c.off(0x5D5B85C4)+8*s.sch[0xD11E1A9B][0]]=bytes(8*s.sch[0xD11E1A9B][0]); f=p+c.off('flags'); struct.pack_into('<I',b,f,struct.unpack_from('<I',b,f)[0]&~0x40000)
                return x
def layout(T,out,root):
    d=bytearray(T.d); ns,ne,nr=struct.unpack_from('<3H',d,0x48); tab=struct.unpack_from('<Q',d,0x38)[0]-0x50000000; order=[t for t,_,_ in T.p.blocks if t in out.b]; assert set(order)==set(out.b),[hex(x) for x in set(out.b)-set(order)]
    for t,a,n in T.p.blocks: d[a:a+n]=bytes(n)
    d[tab:tab+16*nr]=bytes(16*nr); num={t:i+1 for i,t in enumerate(order)}
    for t,at,ty,off,top in out.fix: struct.pack_into('<Q',out.b[t],at,num[ty]|off<<20|top<<56)
    p=0x60; pos={}
    for t in sorted(order,key=lambda t:-len(out.b[t])): pos[t]=p; d[p:p+len(out.b[t])]=out.b[t]; p=(p+len(out.b[t])+15)//16*16
    assert p<=tab,(hex(p),hex(tab))
    for i,t in enumerate(order): struct.pack_into('<IIQ',d,tab+16*i,t,len(out.b[t]),0x50000000+pos[t])
    struct.pack_into('<H',d,0x4c,len(order)); struct.pack_into('<Q',d,0x20,num[root[0]]|root[1]<<20); print('data',hex(p),'of',hex(tab),'blocks',len(order)); assert len(d)==len(T.d); return bytes(d)
def no_far(b):
    """the salon's map carries 16 far copies of its furniture at the REAL salon's place in the world; ours has none, as 454 stock maps"""
    z=L.Edit(b,0x6AB0); o=z.at(z.u('Q',0x20))+z.f(L.HEAD,0x9920DC29)+8; t,a=z.p.ref(z.u('Q',o)); n=z.u('H',o+8); assert t==0xBA049770 and n==16; z.d[a:a+368*n]=bytes(368*n); z.cut(o,0)
    return bytes(z.d)                                        # the block keeps its length, unreferenced: no stock file has a block of length 0
def make_map(map_name,room,at,doors,sets,lo,hi):
    b=L.make_map(SRC_MAP,0x6AB0,map_name,room,at,lo,hi,doors,sets[:1],False); z=L.Edit(b,0x6AB0); e=z.at(z.refs(z.at(z.u('Q',0x20))+z.f(L.HEAD,0xCCAB9307))[0]); k=e+z.f(L.INST,0x53DF8649)
    if len(sets)>1:                                          # the freed list of child maps (3 places at the start of the same block) takes the set names
        t,x=z.p.ref(z.u('Q',k)); bn=z.u('Q',k)&0xFFFFF; at0=z.p.blocks[bn-1][1]; assert t==0x4A and x-at0==12 and len(sets)<=3; z.put('Q',k,bn); [z.put('I',at0+4*i,s) for i,s in enumerate(sets)]; z.cut(k,len(sets))
    return no_far(bytes(z.d))
def row(map_name,room_def,m):
    """the lead's table row; the list of asked-for definitions = our own alone, as 77 stock maps without far copies have it"""
    f=L.map_row(map_name,room_def,m,0x6AB0)
    def g(t,d): f(t,d); x=t.rows[0][L.EA][0]; _,a,n=struct.unpack_from('<3I',d,x); struct.pack_into(f'<{n}I',d,x+a,joaat(room_def),*[0]*(n-1)); struct.pack_into('<I',d,x+8,1)
    return g
def models(name,room,lo,hi,out):
    I=L.LEV+'/levels/americas/interiors/instanced/int_igm_interiors.rpf/int_igm_1_gfa_bespoke'; IG='levels/americas/interiors/instanced/int_igm_interiors'; L.LO,L.HI=lo,hi; zbn,zmt=L.make_box(L.cat(I+'.zbn')),L.make_inside(L.cat(I+'.zmt'),lo,hi)
    def fm(t,y):
        for r in t.rows:
            struct.pack_into('<Q',y,r[L.NAME][0],name64(room))
            if L.HASH in r: struct.pack_into('<I',y,r[L.HASH][0],joaat(room)); x=r[L.KEYS][0]; a,n=struct.unpack_from('<2I',y,x); assert n==1; struct.pack_into('<Q',y,x+a,name64(room))
            else: struct.pack_into('<6f',y,r[L.BOX][0],*struct.unpack_from('<3f',zbn,0x30),*struct.unpack_from('<3f',zbn,0x20))
    L.archive(out,IG,[('int_igm_1_gfa_bespoke',6,zbn,len(zbn)),('int_igm_1_gfa_bespoke',11,zmt,len(zmt))],fm)
def defs(d,room_def,out):
    def fd(t,y): r=t.rows[0]; struct.pack_into('<Q',y,r[L.NAME][0],name64(room_def)); struct.pack_into('<I',y,r[L.HASH][0],joaat(room_def))
    L.archive(out,'levels/americas/interiors/instanced/int_igm_interiors_metadata',[('int_igm_1',74,d,len(d))],fd)
def make_b2(ztyp):
    """the lead's definition B with our shell as its only big model: his cut, then shell record and four pieces moved"""
    L.ROOM,L.ROOM_DEF='ws_room_2_gfa','ws_room_2'; z=L.Edit(L.make_def(ztyp)); refs=z.refs(z.at(z.u('Q',0x20))+z.f(ROOTT,0x018A3B1B)); o=next(z.at(r) for r in refs if z.p.ref(r)[0]==S); O=lambda m:o+z.f(S,m); sch=src(idx['ds23_har_1']).sch
    a=next(z.at(r) for r in refs if z.p.ref(r)[0]==A and z.u('I',z.at(r)+z.f(A,'name'))==joaat('ds23_har_1_gf_shop_shl')); w=W(sch,A,z.d[a:a+184]); shell_rec(w); z.d[a:a+184]=w.b
    e=z.refs(O(0xCCAB9307)); shell,_,lp,_,orb,mir=e; l,_=z.arr(O(0xCCAB9307)); keep=[shell,lp,orb,mir]; [z.put('Q',l+8*i,r) for i,r in enumerate(keep)]; z.cut(O(0xCCAB9307),4); pos=lambda r,*v:z.put('3f',z.at(r)+z.f(E,'position'),*v)
    b=z.at(shell); z.put('Q',b+z.f(E,0xC8A7B90A),name64(SHELL)); z.put('I',b+z.f(E,0xA023A02C),joaat(SHELL)); z.put('4f',b+0x10,0,0,0,1); pos(shell,0,0,0); pos(lp,0,0,0); pos(orb,1.57,1.02,4.11); dx=4.87-2.53; pos(mir,4.87,1.02,0.0)
    ra,n=z.arr(O(0xCD20D7A8)); rs=sch[R][0]
    for i in range(2): z.put('4f',ra+rs*i+16,*LO,LO[0]); z.put('4f',ra+rs*i+32,*HI,HI[0])
    q=ra+rs; z.cut(q+z.f(R,0x8E05312C),4); v,n=z.arr(q+z.f(R,0x4B496F93)); assert n==1; z.put('4f',v+z.f(V,0x672D4771),*[x-.05 for x in LO],LO[0]-.05); z.put('4f',v+z.f(V,0x98474238),*[x+.05 for x in HI],HI[0]+.05)
    pa,_=z.arr(O(0x89F7E992)); c,_=z.arr(pa+z.f(P,0x4F42AEB3))
    for i in range(4): z.put('f',c+16*i,z.u('f',c+16*i)+dx)
    sa,_=z.arr(O(0x45BCB930)); ch=z.refs(sa+z.f(SET,0xCCAB9307))[0]; x,y,h=struct.unpack_from('<3f',z.d,z.at(ch)+z.f(E,'position')); pos(ch,x+dx,y,h)
    z.put('3f',O(0xD9EF8236),BLO[0]-.02,BLO[1]-.02,-1.0); z.put('3f',O(0xE78AA618),*[k+.005 for k in BHI]); return bytes(z.d)
if __name__=='__main__':
    DS='levels/americas/map/environment/island_01/city/downtown_south/ds_metadata'; SRC_MAP=L.cat(L.LEV+'/'+DS+'.rpf/'+L.SALON_MAP+'.zmap'); ztyp=L.cat(L.LEV+'/levels/americas/interiors/unique/ds_interiors_metadata.rpf/ds23_har_1.ztyp'); assert ztyp==src(idx['ds23_har_1']).d
    d,where,used,mirrors,_,_=make_def(); d2=make_def(True)[0]; box=[BLO[0]-.02,BLO[1]-.02,-1.0],[v+.005 for v in BHI]
    json.dump({'where':where,'flags':used,'mirrors':mirrors},open('src/made.json','w'),indent=1); mp='ws_rooms_interior_ws_studio_1_gfa_milo_'; M=lambda out,name,df,m:L.archive('out/'+out,DS,[(L.SALON_MAP,73,m,0x6AB0)],row(name,df,m))
    M('ws_rooms_c_maps.rpf',mp,ROOM_DEF,make_map(mp,ROOM,AT,2,[CHAIR,TAT],*CBOX))
    # the lead's tests A and B again, only without the far copies of the real salon
    for x,df in (('a',L.SALON_DEF),('b','ws_room_1')): b=no_far(open(f'../studio-real-room-1/src/ws_rooms_{x}_maps.rpf.0.bin','rb').read()); M(f'ws_rooms_{x}_maps.rpf',L.A_MAP if x=='a' else 'ws_rooms_interior_ws_room_1_gfa_milo_',df,b)
    defs(d,ROOM_DEF,'out/ws_rooms_c_defs.rpf'); defs(d2,ROOM_DEF,'out/ws_rooms_c_defs_bright.rpf'); models('c',ROOM,LO,HI,'out/ws_rooms_c_models.rpf')
    b2=make_b2(ztyp); mp2='ws_rooms_interior_ws_room_2_gfa_milo_'; M('ws_rooms_b2_maps.rpf',mp2,'ws_room_2',make_map(mp2,'ws_room_2_gfa',(-220.0,-448.0,-57.0),1,[CHAIR],*box))
    defs(b2,'ws_room_2','out/ws_rooms_b2_defs.rpf'); models('b2','ws_room_2_gfa',LO,HI,'out/ws_rooms_b2_models.rpf'); shutil.copy('../../../studio-shell-1/out/ws_studio_shell.rpf','out/ws_studio_shell.rpf')
