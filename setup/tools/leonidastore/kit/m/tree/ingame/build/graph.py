"""Deep copy of PSO structures from any stock definition into a new data area. A structure is copied with everything it points
to; nothing in it is interpreted beyond the file's own schema (which member is a reference, an array, a struct inside)."""
import struct
from pso import Pso
PRIM={1:1,16:1,17:1,18:2,19:2,20:4,21:4,22:8,23:8,32:2,33:4,48:8,49:12,50:12,51:16,52:16,53:48,54:64,74:4,75:4,96:1,97:2,98:4,7:8,79:8,8:8,101:32}
MASK=(1<<36)-1
class Src:
    def __init__(s,d,virt=None): s.d=d; s.p=Pso(d,virt); s.virt=virt or len(d); s.sch=s.schema()
    def schema(s):
        o={}
        for h,(z,m) in s.p.structs.items():
            real=[x for x in m if x[0]!=0x100]; el=[x for x in m if x[0]==0x100]; o[h]=(z,m)
        return o
class Out:
    """one growing block per type; references are (block number, offset)"""
    def __init__(s,sch): s.sch=sch; s.b={}; s.fix=[]; s.memo={}
    def size(s,t): return s.sch[t][0] if t in s.sch else PRIM.get(t)
    def alloc(s,t,data):
        b=s.b.setdefault(t,bytearray())
        if t not in s.sch: b.extend(bytes(-len(b)%16))
        at=len(b); b.extend(data); return at
    def put_ref(s,t,at,o,ty,off,top=0): s.fix.append((t,at+o,ty,off,top))
def slots(sch,t,base=0):
    """(offset, kind, member) of every reference in a structure, those of structs inside it too"""
    r=[]; mem=sch[t][1]
    for nm,off,ty,rf,ex in mem:
        if nm==0x100: continue
        if ty==5: r+=slots(sch,ex,base+off)
        elif ty in(7,82,92,113): r.append((base+off,ty,nm))
        elif ty==80:
            el=mem[rf]
            if el[2]==5: r+=[y for k in range(ex) for y in slots(sch,el[4],base+off+k*sch[el[4]][0])]
            elif el[2] in(7,82,92,113): raise ValueError('fixed array of references')
    return r
def copy(out,src,ref,count=1):
    """ref of the source file, count elements -> (type, offset in out)"""
    t,at=src.p.ref(ref); key=(id(src),t,at,count)
    if key in out.memo: return out.memo[key]
    n=out.size(t)
    if n is None: raise ValueError('type %X not known'%t)
    if t in src.sch and src.sch[t][0]!=n: raise ValueError('type %X differs'%t)
    raw=src.d[at:at+n*count]; o=out.alloc(t,raw); out.memo[key]=(t,o)
    if t==7:
        for k in range(count):
            q=struct.unpack_from('<Q',raw,8*k)[0]
            if q&((1<<56)-1): tt,oo=copy(out,src,q); out.put_ref(t,o,8*k,tt,oo,q>>56)
    elif t in src.sch:
        S=slots(src.sch,t)
        for k in range(count):
            for off,kind,nm in S:
                p=k*n+off
                if kind==7:
                    q=struct.unpack_from('<Q',raw,p)[0]; c=1
                elif kind==82: q,c=struct.unpack_from('<QH',raw,p)
                elif kind==92: c,_,q=struct.unpack_from('<IIQ',raw,p); 
                else: q,c=struct.unpack_from('<QH',raw,p+8)
                if q&((1<<56)-1)==0: continue
                fo={7:p,82:p,92:p+8,113:p+8}[kind]
                if c==0: struct.pack_into('<Q',out.b[t],o+fo,0); continue
                tt,oo=copy(out,src,q,c); out.put_ref(t,o,fo,tt,oo,q>>56)
    return t,o
def types(src,ref,count=1,seen=None):
    """all types reached"""
    o=Out(src.sch); copy(o,src,ref,count); return set(o.b)
