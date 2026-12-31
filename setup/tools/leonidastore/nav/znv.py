"""Read and write a navigation cell (.znv, decoded resource bytes as `vicerpf cat` gives them). Plain Python.
A cell = header (0xF0) + links (32 bytes) + spans (96 bytes) + four paged arrays (corners, corner numbers, edges, polygons) + tree of 16 m leaves with polygon lists.
write() lays the blocks out from the content alone: biggest block first, 16-byte steps. read(write(read(x))) == x for the game's own cells (roundtrip.py)."""
import struct
u=struct.unpack_from; BASE=0x50000000; PG=16384
SZ={'V':6,'I':2,'E':12,'P':44}; AT={'V':0x70,'I':0x80,'E':0x88,'P':0x98}
class Node:
    __slots__=('box','ib','kids','ids','lead','tail','pts')
class Cell: pass
def read(d):
    P=lambda o:(u('<Q',d,o)[0]-BASE) if u('<Q',d,o)[0] else None
    c=Cell(); c.head=bytes(d[:0xf0]); c.vt={}
    for k,o in AT.items():
        b=P(o); n=u('<I',d,b+8+0)[0]; t=P(b+16); m=u('<I',d,b+32)[0]; r=[]
        c.vt[k]=bytes(d[b:b+8]); assert u('<I',d,b+12)[0]==0
        for i in range(m):
            q=P(t+16*i); cnt=u('<I',d,t+16*i+8)[0]; r+=[bytes(d[q+j*SZ[k]:q+j*SZ[k]+SZ[k]]) for j in range(cnt)]
        assert len(r)==n; setattr(c,k,r)
    nl,nd,nb=u('<3I',d,0xd4); g=lambda o,n,s:[] if P(o) is None else [bytes(d[P(o)+i*s:P(o)+i*s+s]) for i in range(n)]
    c.L=g(0xa8,nl,32); c.D=[u('<H',x)[0] for x in g(0xb0,nd,2)]; c.S=g(0xb8,nb,96)
    def rec(q):
        n=Node(); n.box=u('<8f',d,q); n.ib=u('<6h',d,q+0x20); n.tail=bytes(d[q+0x54:q+0x60]); a=P(q+0x2c); n.ids=None; n.pts=None
        if a is not None:
            n.lead=bytes(d[a:a+8]); w=P(a+8); k=u('<I',d,a+24)[0]; n.ids=list(u('<%dH'%k,d,w)) if k else []; n.pts=bytes(d[a+16:a+24])+bytes(d[a+28:a+32]); n.lead+=b'' if w is not None else b'!'
        n.kids=[None if P(q+0x34+8*i) is None else rec(P(q+0x34+8*i)) for i in range(4)]; return n
    c.root=rec(P(0xa0)); c.size=len(d); return c
def write(c,pad=None):
    """-> bytes; pad = length to fill up to (page size of the resource); None = no padding"""
    B=[]                                     # blocks: [bytes, [(place in block, block number)], address]
    def add(b,refs=()): B.append([b,list(refs),None]); return len(B)-1
    h=add(None); out={}
    def rec(n):
        i=add(struct.pack('<8f6h',*n.box,*n.ib)+b'\0'*0x28+n.tail)
        if n.ids is not None:
            j=add(n.lead[:8]+b'\0'*8+n.pts[:8]+struct.pack('<I',len(n.ids))+n.pts[8:]); B[i][1].append((0x2c,j))
            if n.ids: B[j][1].append((8,add(struct.pack('<%dH'%len(n.ids),*n.ids))))
        for j,k in enumerate(n.kids):
            if k: B[i][1].append((0x34+8*j,rec(k)))
        return i
    out[0xa0]=rec(c.root)
    if c.L: out[0xa8]=add(b''.join(c.L))
    if c.S: out[0xb8]=add(b''.join(c.S))
    for k in 'VIEP':
        x=getattr(c,k); per=PG//SZ[k]; pg=[x[i:i+per] for i in range(0,len(x),per)]
        q=add(c.vt[k]+struct.pack('<2I',len(x),0)+b'\0'*16+struct.pack('<4I',len(pg),0,0,0)); out[AT[k]]=q
        t0=add(struct.pack('<%dI'%len(pg),*[i*per for i in range(len(pg))])); t=add(b''.join(b'\0'*8+struct.pack('<Q',len(y)) for y in pg)); B[q][1]=[(16,t),(24,t0)]
        B[t][1]=[(16*i,add(b''.join(y))) for i,y in enumerate(pg)]
    if c.D: out[0xb0]=add(struct.pack('<%dH'%len(c.D),*c.D))
    out[8]=add(b'\0'*8+(b'\2' if pad and pad>0x10000 and pad%0x10000 else b'\1')+b'\0'*23)       # 1 = whole 64 KB pages only, 2 = with a part page at the end
    H=bytearray(c.head)
    for o in (8,0xa8,0xb0,0xb8,0xa0,*AT.values()): H[o:o+8]=b'\0'*8
    struct.pack_into('<I',H,0x90,len(c.E)); struct.pack_into('<2I',H,0xc0,len(c.V),len(c.P)); struct.pack_into('<3I',H,0xd4,len(c.L),len(c.D),len(c.S))
    B[h][0]=bytes(H); B[h][1]=[(o,b) for o,b in out.items()]
    z=lambda i:(len(B[i][0])+15)//16*16; left=sorted(range(1,len(B)),key=lambda i:-z(i)); at=B[0][2]=0; at=0xf0
    cut=pad//0x10000*0x10000 if pad and pad%0x10000 else 1<<40           # the last part page is loaded elsewhere: no block may lie across the cut
    while left:
        j=next((j for j,i in enumerate(left) if at>=cut or at+z(i)<=cut),None)
        if j is None: at=cut; continue
        i=left.pop(j); B[i][2]=at; at+=z(i)
    r=bytearray(max(at,pad or 0))
    for b,refs,a in B:
        r[a:a+len(b)]=b
        for o,j in refs: struct.pack_into('<Q',r,a+o,BASE+B[j][2])
    c.used=at; return bytes(r)
