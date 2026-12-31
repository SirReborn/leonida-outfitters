"""which shader of a model takes a tint palette: raw file -> [(shader name, diffuse, palette)]"""
import sys,struct; sys.dont_write_bytecase=True
from raw import raw
NO=0x5D7A3A87CC19967D
def shaders(b):
    out=[]; V=0x50000000; seen=set(); P=struct.pack('<I',0x2C8D7182); D=struct.pack('<I',0xC8E8C282); ptr={}
    for o in range(0,len(b)-7,8):
        v=struct.unpack_from('<Q',b,o)[0]
        if V<=v<V+len(b): ptr.setdefault(v-V,[]).append(o)
    def deref(o):
        v=struct.unpack_from('<Q',b,o)[0]-V; return v if 0<=v<len(b)-8 else None
    p=-1
    while True:
        p=b.find(P,p+1)
        if p<0: break
        for t in range(p-8,max(0,p-8*60),-4):          # start of the table
            for q in ptr.get(t,[]):
                s=q-0x20
                if s<0 or s in seen: continue
                tx=deref(s+0x10)
                if tx is None: continue
                n=b[t+1]; r={}
                if not 0<n<64: continue
                for i in range(n):
                    h,w=struct.unpack_from('<II',b,t+8+8*i) if False else struct.unpack_from('<II',b,t+8*i+HO)
                    a=deref(tx+(w//4)*8) if tx+(w//4)*8+8<=len(b) else None
                    if a is None or a+0x38>len(b): continue
                    c=deref(a+0x30)
                    if c is not None: r[h]=struct.unpack_from('<Q',b,c+8)[0]
                if 0x2C8D7182 in r: seen.add(s); out.append((s,struct.unpack_from('<I',b,s)[0],r.get(0xC8E8C282),r[0x2C8D7182]))
    return sorted(out)
HO=8
if __name__=='__main__':
    b=raw(sys.argv[1]); p=b.find(struct.pack('<I',0x2C8D7182)); print(hex(p),b[p-64:p+32].hex(' ',4))
    for HO in(4,8): print(HO,[(hex(s),hex(n),d and hex(d),hex(q)) for s,n,d,q in shaders(b)])
