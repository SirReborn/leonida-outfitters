"""people.py <the game's spr_sn_01.zmt> <out>: customers of our store in Decor District, as the game's own shops have them: scenario points with hours and a room link.
The form of every record is copied from the player's own file; what the person is and does (set, type, flags, numbers) is that of a customer in one of the game's clothes shops (SRC). Talkers: two points in one group record (CDDABA88: members, middle between them); A01D410F in each point = that group's id."""
import struct,sys,math,hashlib
ARCH,FILE='1815a8b5643aea58','d9213e63610553c8'      # levels.rpf: levels/americas/scenario/scenarioregions.rpf, in it spr_sn_01
B0=0x50000000; AT=(-400.4505,2171.5397,2.30); TURN=math.radians(5)
u32=lambda d,o:struct.unpack_from('<I',d,o)[0]; u64=lambda d,o:struct.unpack_from('<Q',d,o)[0]
DEF,PLACED=bytes.fromhex('5d507c5659fb623f'),bytes.fromhex('6f46db7de1345589')      # interior definition, placed interior, as in our store's .ztyp and .zmap
def joaat(s):
    h=0
    for c in s.lower().encode(): h=(h+c)&0xFFFFFFFF; h=(h+(h<<10))&0xFFFFFFFF; h^=h>>6
    h=(h+(h<<3))&0xFFFFFFFF; h^=h>>11; return (h+(h<<15))&0xFFFFFFFF
# The game's own customers, record by record: people set, type, flags and the four numbers of the hours part as they stand in its clothes shops (point ids of the files; check.py compares them).
# key: point id there, scenario type, flags (first 4 bytes), four numbers
SRC={'table':('1622856b2b8f8fb1',0x254CE80A,'00000000',(60,0,0,0)),      # formal clothes, tw4_19
 'rack':('9372a56ed67ec791',0xD09D982D,'00000000',(15,5,0,0)),           # formal clothes, sb_11: looks along a rail, arms crossed
 'look':('63a9a5891bf93717',0x8EFE1A7D,'00000000',(15,5,0,0)),           # same shop
 'mirror':('4f8763dabd34f9ab',0x9A394245,'00000002',(15,5,0,0)),         # same shop: tall mirror
 'piece':('70fd511984a0ea6c',0xA1784D18,'00000000',(15,0,0,0)),          # Decor District, nm_01: takes a close look
 'wait':('a0e3a61c4bfd4da1',0xC6315488,'00000000',(15,0,0,0)),           # Decor District, shoes
 'phone':('1801b48809cb18d9',0xA98783F1,'00000000',(60,0,0,0)),          # formal clothes, tw4_19
 'pair phone':('54018d40b7fe0212',0xA98783F1,'00000000',(15,0,0,0)),'pair wait':('4d1ba9a587f4d214',0xC6315488,'00000000',(15,0,0,0)),      # a talking pair, formal clothes, sb_15
 'pair 2 phone':('57986ead1a90c0bd',0xA98783F1,'00000002',(120,60,0,0)),'pair 2 stand':('e1bae6b50604e99a',0x219B88D6,'00000000',(120,60,0,0))}      # a talking pair, thrift shop nm_04
# People sets of the customers inside the clothes and shoe shops of Decor District itself, a woman and a man each: so nobody stands there twice
A,B,C,D,E=0xB10A5900,0xF4F5A599,0x84800A54,0x32EBE241,0x29DB6085
# name, what he does, people set, room, x, y, looks at (store metres), from hour, to hour, group
PEOPLE=[('second table right','table',A,'hall',15.70,9.50,(15.7,8.6),9,19,0),('blankets and boots','rack',C,'cabin',24.90,18.15,(25.6,18.5),10,20,0),
 ('mirror in the vault','mirror',A,'vault',12.65,20.00,(11.39,20.12),11,19,0),('mirror by the shoes','mirror',D,'western',20.55,14.60,(20.66,15.62),9,20,0),
 ('belts on the barrel','piece',B,'western',22.85,15.45,(21.88,15.35),9,18,0),('motorcycle on the lift','look',E,'race',2.30,13.70,(5.61,15.29),10,18,0),
 ('waits at the changing rooms','wait',C,'rooms',18.35,18.60,(19.2,18.2),11,20,0),('on the phone','phone',D,'activity',5.00,3.00,(6.4,3.6),10,19,0),
 ('talking in the hall','pair wait',B,'hall',11.60,13.10,None,10,20,1),('talking in the hall 2','pair phone',B,'hall',12.30,13.90,None,10,20,1),
 ('talking by the shoes','pair 2 stand',A,'shop',19.95,10.75,None,9,19,2),('talking by the shoes 2','pair 2 phone',E,'shop',20.70,10.15,None,9,19,2)]
def world(x,y): c,s=math.cos(TURN),math.sin(TURN); return AT[0]+x*c-y*s,AT[1]+x*s+y*c
def nid(s): return hashlib.sha256(('leonida effete people '+s).encode()).digest()[:8]
def blocks(d):
    t=u64(d,0x38)-B0; n=struct.unpack_from('<H',d,0x4C)[0]; return t,[(u32(d,t+16*k),u32(d,t+16*k+4),u64(d,t+16*k+8)-B0) for k in range(n)]
def of(d,ty):
    r=[i+1 for i,x in enumerate(blocks(d)[1]) if x[0]==ty]; assert len(r)==1,('block',hex(ty),r); return r[0]
def body(d,k): _,ln,at=blocks(d)[1][k-1]; return bytes(d[at:at+ln])
def append(d,bi,extra):
    """block bi copied to the end with extra behind it (the way of vicerpf's pso.rs append, MIT) -> file, where extra begins"""
    t,b=blocks(d); _,ln,at=b[bi-1]; r=bytes(d[at:at+ln]); r+=bytes(-ln%16); start=len(r); r+=extra
    pages=lambda v:(v&0x7FFF0000!=0)+(v&0xFFF0!=0); nv=(len(d)+len(r)+15)//16*16
    if pages(nv)>pages(len(d)): nv=(nv+0xFFFF)//0x10000*0x10000
    o=bytearray(d)+r; o+=bytes(nv-len(o)); struct.pack_into('<IQ',o,t+16*(bi-1)+4,len(r),B0+len(d)); struct.pack_into('<H',o,0x4E,0); return o,start
ref=lambda k,off:off<<20|k
def build(d):
    d=bytearray(d); P,PTR,HRS,OPEN,ROOM,GID,GRP,MEM=(of(d,t) for t in(0x12B53255,7,0x86518D50,0x5AEBFD29,0x7EF325CF,0xA01D410F,0xCDDABA88,8)); ROOT=of(d,0x58FCEA50)
    pts=body(d,P); n=len(pts)//80; grp=body(d,GRP); g=len(grp)//80; root=body(d,ROOT); assert struct.unpack_from('<IIQ',root,8)==(n,n,P) and struct.unpack_from('<IIQ',root,24)==(g,g,GRP),'the lists are not as known'
    ids={pts[80*i:80*i+8]:pts[80*i:80*i+80] for i in range(n)}; proto=ids[bytes.fromhex('cb4fbe70ae7aaca5')]; talker=ids[bytes.fromhex('d3da79334bc669cd')]; gp=next(grp[80*i:80*i+80] for i in range(g) if grp[80*i:80*i+8]==bytes.fromhex('e7c4beac3f178b88'))
    new={k:b'' for k in(P,PTR,HRS,OPEN,ROOM,GID,GRP,MEM)}; base={k:len(body(d,k))+(-len(body(d,k))%16) for k in new}
    def put(k,b): at=base[k]+len(new[k]); new[k]+=b; return ref(k,at)
    mid={}
    for x in PEOPLE:
        if x[9]: mid.setdefault(x[9],[]).append((x[4],x[5]))
    for nm,does,pset,room,x,y,to,h0,h1,gr in PEOPLE:
        _,ty,fl,num=SRC[does]
        if gr: to=next(q for q in mid[gr] if q!=(x,y))
        X,Y=world(x,y); X1,Y1=world(*to); a=math.atan2(-(X1-X),Y1-Y); parts=[]
        parts.append(put(OPEN,bytes(8)+struct.pack('<IIQ',1,1,put(HRS,struct.pack('<BB14x',h0,h1)))+struct.pack('<BBBxI',*num)))
        if gr: parts.append(put(GID,bytes(8)+nid(f'group {gr}')))
        parts.append(put(ROOM,bytes(8)+DEF+PLACED+struct.pack('<I4x',joaat('ws_effete_'+room))))
        r=bytearray(talker if gr else proto); r[:8]=nid(nm); struct.pack_into('<II',r,8,ty,pset); r[16:48]=bytes.fromhex(fl)+bytes(28); struct.pack_into('<4f',r,48,X,Y,AT[2],a)
        at=[put(PTR,struct.pack('<Q',v)) for v in parts][0]; struct.pack_into('<IIQ',r,64,len(parts),len(parts),at); assert bytes(r[:8]) not in ids; put(P,bytes(r))
    for k,v in mid.items():
        m=[nid(q[0]) for q in PEOPLE if q[9]==k]; X,Y=world(sum(q[0] for q in v)/2,sum(q[1] for q in v)/2); r=bytearray(gp); r[:8]=nid(f'group {k}'); struct.pack_into('<IIQ',r,8,2,2,put(MEM,b''.join(m)))
        struct.pack_into('<4f',r,32,X,Y,AT[2],struct.unpack_from('<f',gp,44)[0]); put(GRP,bytes(r))
    for k,b in new.items(): d,s=append(d,k,b); assert s==base[k],(k,s,base[k])
    rt=blocks(d)[1][ROOT-1][2]; n2=(base[P]+len(new[P]))//80; g2=(base[GRP]+len(new[GRP]))//80; assert n2==n+len(PEOPLE) and g2==g+len(mid); struct.pack_into('<II',d,rt+8,n2,n2); struct.pack_into('<II',d,rt+24,g2,g2); return bytes(d)
if __name__=='__main__': a=open(sys.argv[1],'rb').read(); b=build(a); open(sys.argv[2],'wb').write(b); print(len(a),'->',len(b),'bytes,',len(PEOPLE),'people')
