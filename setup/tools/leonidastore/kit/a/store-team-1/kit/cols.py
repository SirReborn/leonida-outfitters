"""per shader of a model: vertex colours (slot 24..26) channel statistics; colours(name) -> what tint does"""
import sys,struct,collections; sys.dont_write_bytecode=True
import pal,pp; from raw import raw
def geos(n):
    b=raw(n); v=pp.virt(n); U=lambda o:struct.unpack_from('<I',b,o)[0]; H=lambda o:struct.unpack_from('<H',b,o)[0]
    def V(o):
        if not 0<=o<v-7: return None
        x=struct.unpack_from('<Q',b,o)[0]-0x50000000; return x if 0<=x<v else None
    def P(o): x=struct.unpack_from('<Q',b,o)[0]-0x60000000; return v+x if 0<=x<len(b)-v else None
    ptr=collections.defaultdict(list)
    for o in range(0,v-7,8):
        x=V(o)
        if x is not None: ptr[x].append(o)
    out=[]; seen=set()
    for G in [o for o in range(0,v-0x20,8) if V(o+0x10) is not None]:
        n_=H(G+0x18); a=V(G+0x10)
        if not 0<n_<64 or a+8*n_>v: continue
        sh=[V(a+8*i) for i in range(n_)]
        if any(s is None or V(s+0x20) is None or V(s+0x10) is None for s in sh): continue
        for q in ptr.get(G,[]):
            d=q-0x10
            if d<0 or V(d+0x50) is None: continue
            L=V(d+0x50); M=V(L); 
            if M is None: continue
            for i in range(H(L+8)):
                m=V(M+8*i)
                if m is None or V(m+8) is None or V(m+0x20) is None: continue
                for k in range(H(m+0x10)):
                    g=V(V(m+8)+8*k); s=H(V(m+0x20)+2*k)
                    if g is None or g in seen or s>=n_: continue
                    vb=V(g+8)
                    if vb is None: continue
                    vd,dc=P(vb+0x18),V(vb+0x40)
                    if vd is None or dc is None: continue
                    seen.add(g); cnt=None; st={}
                    of={z:U(dc+4*z) for z in range(52) if b[dc+0xD0+z]}
                    ps=b[dc+0xD0]; nx=min([x for x in of.values() if x>of[0]] or [U(vb+8)*(H(vb+0xC)&0xFFF)]); N=(nx-of[0])//ps
                    for z in(24,25,26):
                        if z in of: st[z]=b[vd+of[z]:vd+of[z]+4*N]
                    out.append((d,s,sh[s],N,st))
    return out
def parts(n):
    """[(drawable, shader index, palette hash, {column: vertices})]"""
    S={s:(d,q) for s,_,d,q in pal.shaders(raw(n))}; T=pp.palettes(n); o=[]
    for d,i,s,N,st in geos(n):
        if s in S and S[s][1] in T:
            w,c,R=T[S[s][1]]; o.append((d,i,S[s][1],{(z,ch):collections.Counter(x for x in st[z][ch::4]).most_common(6) for z in st for ch in range(4)},N))
    return o
if __name__=='__main__':
    for n in sys.argv[1:]:
        print('##',n)
        for x in parts(n): print('  shader',x[1],'%016x'%x[2],'verts',x[4]); [print('     ',k,v) for k,v in x[3].items()]
