"""python make_doors.py -> out/files/97d06c6138d72c11.ztyp : the definitions of the block without the PAINTED DOORS we opened.
The record of a building model carries a list (extension E5B7A9F2, entries A11E83E5 of 64 bytes: least corner, greatest corner, handle from the middle, kind) of doors that are only drawn: 7,504 models of the game have one, about 44,000 doors.
Whoever walks at such a place acts as at a locked door (seen 2026-12-26 at our open main door). The old main door (2 leaves) and the side door leave the list; the shut recess in the east stays. Nothing moves: the kept entries go to the front, the count drops."""
from mdl import *
LIST,DOOR=0xE5B7A9F2,0xA11E83E5; NAME='sn_01b_structure1'
OPENED={'main door':((12.8,-.2,-.1),(15.0,.5,2.3)),'side door':((26.4,16.0,-.3),(27.0,17.3,2.2))}      # building frame
def joaat(s):
    h=0
    for c in s.lower().encode(): h=(h+c)&0xFFFFFFFF; h=(h+(h<<10))&0xFFFFFFFF; h^=h>>6
    h=(h+(h<<3))&0xFFFFFFFF; h^=h>>11; return (h+(h<<15))&0xFFFFFFFF
def lists(d):
    """(place of the reference, place of the entries, count, room) of every painted door list in the file"""
    p=Pso(d,len(d)); o=[]
    for t,a,n in p.blocks:
        if t==LIST:
            z=p.structs[LIST][0]
            for x in range(a,a+n-z+1,z): q,c,k=struct.unpack_from('<QHH',d,x+32); T,b=p.ref(q); assert T==DOOR,hex(T); o.append((x+32,b,c,k))
    return o
def doors(d,at):
    """painted doors of list `at` in the frame of our building (the list must be the one of structure1)"""
    ref,b,c,k=at; p,q,_,_=place('structure1'); R=rot(q); o=[]
    for j in range(c):
        l,u=struct.unpack_from('<3f',d,b+64*j),struct.unpack_from('<3f',d,b+64*j+16); C=np.array([[(l,u)[x][0],(l,u)[y][1],(l,u)[z][2]] for x in(0,1) for y in(0,1) for z in(0,1)]); L=loc(C@R.T+p); o.append((L.min(0),L.max(0)))
    return o
def ours(d):
    w=[x for x in lists(d) if x[2] in(1,4) and any(np.abs(np.concatenate(q)-np.array((26.54,14.34,-.21,26.76,15.56,2.04))).max()<.03 for q in doors(d,x))]; assert len(w)==1,w; return w[0]
def opened(q): return next((k for k,(a,b) in OPENED.items() if (q[0]>=a).all() and (q[1]<=b).all()),None)
def build():
    s=stock('types'); d=bytearray(s); at=ours(s); ref,b,c,k=at; D=doors(s,at); keep=[j for j,q in enumerate(D) if not opened(q)]; gone=[(j,opened(q)) for j,q in enumerate(D) if opened(q)]; assert c==4 and keep==[2] and [g for _,g in gone]==['main door','main door','side door'],(keep,gone)
    e=[s[b+64*j:b+64*j+64] for j in range(c)]; d[b:b+64*c]=b''.join([e[j] for j in keep]+[bytes(64)]*len(gone)); struct.pack_into('<HH',d,ref+8,len(keep),len(keep)); return bytes(d),dict(list_at=hex(b),gone=gone,kept=keep)
if __name__=='__main__':
    d,l=build(); assert len(d)==FILES['types'][3]; open(J('out','files',FILES['types'][1]),'wb').write(d); json.dump(dict(l,file=FILES['types'][1],sha_stock=sha(stock('types')),sha_new=sha(d)),open(J('out','doors.json'),'w'),indent=1); print(l)
