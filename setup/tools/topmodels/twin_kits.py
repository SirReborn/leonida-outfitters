"""Issue 70: our colours of the Crew T-Shirt (template 42DB7D7C) get wear states of their own, a copy of the template's, in which the under-armor shape of
CF0F312F (tucked) and 9C0607F7 (untucked) is ours (twin_models.py). Template, armor and the game's own colour F6A11A3A stay as they are.
  python -I twin_kits.py <our kits.zmt> <game character_kits_streamed.zmt> <out.zmt> --lib=<setup/tools/psinw>
  python -I twin_kits.py --check <in> <out> <game> --lib=<...>"""
import sys,os,struct
sys.dont_write_bytecode=True;sys.path[:0]=[a[6:] for a in sys.argv if a.startswith('--lib=')]+[os.path.dirname(os.path.abspath(__file__))]
import kitstate as S;from kitretag import Copier
from psin import Psin
TPL,TWIN=0x42DB7D7C,0x46E1A048
def name64(s):
    M=(1<<64)-1;rot=lambda x,r:((x<<r)|(x>>(64-r)))&M
    def fm(k):k^=k>>33;k=k*0xff51afd7ed558ccd&M;k^=k>>33;k=k*0xc4ceb9fe1a85ec53&M;return k^k>>33
    d=s.lower().encode();a,b=0x87c37b91114253d5,0x4cf5ad432745937f;h=g=0;n=len(d)//16
    for i in range(n):
        x,y=struct.unpack_from('<QQ',d,16*i);h^=rot(x*a&M,31)*b&M;h=((rot(h,27)+g&M)*5+0x52dce729)&M;g^=rot(y*b&M,33)*a&M;g=((rot(g,31)+h&M)*5+0x38495ab5)&M
    t=d[16*n:].ljust(16,b'\0');x,y=struct.unpack('<QQ',t)
    if len(d)%16>8:g^=rot(y*b&M,33)*a&M
    if len(d)%16:h^=rot(x*a&M,31)*b&M
    h^=len(d);g^=len(d);h=h+g&M;g=g+h&M;h=fm(h);g=fm(g);return h+g&M
NEW={0xCF0F312F:name64('ws_tshirtcrewneck_005_tu_cull'),0x9C0607F7:name64('ws_tshirtcrewneck_005_un_cull')};OLD={0xCF0F312F:0xAB053CE832C45237,0x9C0607F7:name64('tshirtcrewneck_mr1_005_regular_cc_un_short_cull_00')}
def ids(p,g,R,G):return sorted(i for i,(_,b,o) in R.items() if S.u32(p.bdata[b],o+4)==TPL and i not in G and not S.states(p,b,o))
def load(*f):
    q=[Psin(open(x,'rb').read()) for x in f];return q+[S.records(x) for x in q]
def build(a,game,out):
    p,g,R,G=load(a,game);assert S.lsch(p)==S.lsch(g);assert TPL in G and TPL not in R,'the template is not where it was';T=ids(p,g,R,G);assert T,'nothing to change, or done already'
    _,gb,go=G[TPL];n,ref=S.u32(g.bdata[gb],go+12),S.u64(g.bdata[gb],go+16);new=S.New(p);r=Copier(p,g).copy(ref,n);_,b,o=R[T[0]]
    struct.pack_into('<IIQ',p.bdata[b],o+8,n,n,r);rows=b''.join(bytes(p.bdata[x][y:y+0xB8]) for x,y in S.states(p,b,o));own=new.put(S.STATE,rows);hit=0      # one set of states, shared by all our colours
    for i in T:struct.pack_into('<IIQ',p.bdata[R[i][1]],R[i][2]+8,n,n,own)
    for sb,so in S.states(p,b,o):
        B=p.bdata[sb];k=S.u32(B,so)
        if k not in NEW:continue
        es=S.entries(p,B,so+0x28,S.EXTE,0x10)
        for j,e in enumerate(es):
            if S.u32(e,0)!=TWIN:continue
            x,y=p.ref(S.u64(e,8));t=p.blocks[x][0];obj=bytearray(p.bdata[x][y:y+S.stride(p,t)]);assert S.u64(obj,8)==OLD[k],'another under-armor shape than expected';struct.pack_into('<Q',obj,8,NEW[k]);es[j]=struct.pack('<IIQ',TWIN,0,new.put(t,bytes(obj)));hit+=1
        S.set_map(p,B,so+0x28,new.put(S.EXTE,b''.join(es)),len(es))
    assert hit==2;open(out,'wb').write(p.build());print(len(T),'colours changed')
def check(a,c,game):
    p,g,R,G=load(a,game);q=Psin(open(c,'rb').read());Q=S.records(q);T=set(ids(p,g,R,G));bad=0;dec=lambda f,X,i:S.decode(f,S.KIT,*X[i][1:]);tpl=dec(g,G,TPL);assert set(R)==set(Q)
    def norm(v):return v if not isinstance(v,(tuple,list,dict)) else {k:norm(x) for k,x in v.items()} if isinstance(v,dict) else type(v)(norm(x) for x in v)
    for i in R:
        x,y=norm(dec(p,R,i)),norm(dec(q,Q,i))
        if i not in T:
            if x!=y:bad+=1;print('BAD changed: %08X'%i)
            continue
        if 8 not in y[1]:bad+=1;print('BAD no states of its own: %08X'%i);continue
        st=y[1].pop(8);x[1].pop(8,None)
        if (x[0][:8]+x[0][24:],x[1])!=(y[0][:8]+y[0][24:],y[1]):bad+=1;print('BAD other fields %08X'%i)
        w=norm(tpl[1][8])
        def sub(v,k):return v.replace(struct.pack('<Q',OLD[k]),struct.pack('<Q',NEW[k])) if isinstance(v,bytes) else {a:sub(b,k) for a,b in v.items()} if isinstance(v,dict) else type(v)(sub(b,k) for b in v) if isinstance(v,(list,tuple)) else v
        want=(w[0],[(s,sub(t,S.u32(s,0)) if S.u32(s,0) in NEW else t) for s,t in w[1]])
        if want!=st:bad+=1;print('BAD states %08X'%i)
    print('CHECK','PASS' if not bad and T else 'FAILED','| changed as asked:',len(T),'| others the same:',len(R)-len(T));return bool(bad or not T)
if __name__=='__main__':
    v=[x for x in sys.argv[1:] if not x.startswith('--')]
    if len(v)!=3:sys.exit(__doc__)
    sys.exit(check(*v) if '--check' in sys.argv else build(*v))
