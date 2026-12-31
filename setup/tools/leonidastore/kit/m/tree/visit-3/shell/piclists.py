"""Every model row of an archive names the pictures ITS model needs, as in every archive of the game (611 of 611 rows of am_shop_clothing). python piclists.py <archive.rpf> = check only.
The packing tool copies one pattern row; without this step all our models asked the game for the pattern's pictures and never for their own (found 2026-12-27: believed cause of goods turning grey).
own(archive, L) rewrites the table in place, entries stay byte for byte; check(archive) -> list of wrong rows."""
import os,sys,struct,json,subprocess; sys.dont_write_bytecode=True; HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')
V='@V@'; EXE='@G@/game_scarlett_master.exe'; TOOL=os.environ.get('LISTTOOL') or '@W@/a/store-walk-2026-12-26/materials/tool/target/release/wssign.exe'
NM,PX,DN,TINT=0x73BCB72DCE74F11F,0x97C27D974803FFEC,0xD07A10F04686160D,0x2C8D7182; NOPIC=0x5d7a3a87cc19967d
def run(*a):
    q=subprocess.run(a,capture_output=True,creationflags=0x4000,env={**os.environ,'GAME_EXE':EXE}); assert not q.returncode,(a[:3],(q.stdout+q.stderr)[-600:]); return q.stdout
def toc(f):
    """name64 -> (pictures, four numbers) as the table says"""
    d=run(V,'--exe',EXE,'toc',f); end,=struct.unpack_from('<I',d,8); na,=struct.unpack_from('<H',d,0x1a); nb,=struct.unpack_from('<I',d,0x1c); nc,nt,ne=struct.unpack_from('<HHI',d,0x20); iw=d[0x2c]; dr=[struct.unpack_from('<HHI',d,0x40+8*i) for i in range(na)]; b=0x40+(na*8+15)//16*16
    c4=next((b+x[2] for x in dr if x[0]==4),None); n4=struct.unpack_from('<I',d,c4)[0] if c4 else 0; names=struct.unpack_from('<%dQ'%n4,d,c4+8) if n4 else (); wd=d[c4+4] if c4 else 0
    c=(b+nb+15)//16*16; cols=[struct.unpack_from('<QIIHHI',d,c+24*i) for i in range(nc)]; D=c+24*nc; m=nc-nt; E=(D+iw*ne*m+7)//8*8; T=(end+iw*ne*nt+7)//8*8; o={}
    for e in range(ne):
        r={}
        for k,(h,n,off,st,fl,_) in enumerate(cols):
            p=D+iw*(e*m+k) if k<m else end+iw*(e*nt+k-m); ix=int.from_bytes(d[p:p+iw],'little')
            if ix!=(1<<8*iw)-1: r[h]=(E if k<m else T)+off+st*ix
        P=F=None
        if PX in r: a,k=struct.unpack_from('<II',d,r[PX]); w=k>>29; assert w==wd,(w,wd); a+=r[PX]; P=[names[int.from_bytes(d[a+w*i:a+w*i+w],'little')] for i in range(k&0x1fffffff)]
        if DN in r: a,k=struct.unpack_from('<II',d,r[DN]); F=struct.unpack_from('<%df'%(k&0x1fffffff),d,r[DN]+a)
        o[struct.unpack_from('<Q',d,r[NM])[0]]=(P,F)
    return o
def needs(d,v):
    """pictures a model names (its own colour table left out) and the four surface numbers of its near part with the largest box"""
    u=lambda o,f='<I':struct.unpack_from(f,d,o)[0]
    def p(o):
        if o is None or o+8>len(d): return None
        q=u(o,'<Q'); a=q&0xFFFFFFF; a={5:a,6:v+a}.get(q>>28); return a if a is not None and a<len(d) else None
    def draw(o):
        g=p(o+0x10); l=p(o+0x50); a=p(g+0x10); S=set(); F=(-1.,[0.]*4)
        for i in range(u(g+0x18,'<H')):
            s=p(a+8*i); t=p(s+0x20); tx=p(s+0x10)
            for k in range(d[t+1]):
                h,w=u(t+8+8*k),u(t+12+8*k); q=p(tx+8*(w>>2)); n=p(q+0x30) if q is not None else None
                if h!=TINT and n is not None and u(n+8,'<Q')!=NOPIC: S.add(u(n+8,'<Q'))
        tab=p(o+0xB0); L=p(tab) if tab is not None else None; n=0; ma=p(l)
        for mi in range(u(l+8,'<H')):
            m=p(ma+8*mi); ng=u(m+0x10,'<H'); bx=p(m+0x18)
            for k in range(ng):
                b=struct.unpack_from('<8f',d,bx+32*(k+(ng>1))); w=abs((b[4]-b[0])*(b[5]-b[1])*(b[6]-b[2]))
                if L is not None and w>F[0]: F=(w,list(struct.unpack_from('<4f',d,L+16*n)))
                n+=1
        return S,F
    ds=[0] if p(0x10) is not None and p(0x50) is not None and p(0x50)<v else [p(p(0x30)+8*i) for i in range(u(0x38,'<H'))]
    S=set(); F=(-1.,[0.]*4)
    for o in ds: s,f=draw(o); S|=s; F=max(F,f,key=lambda x:x[0])
    return S,F[1]
def models(f):
    for l in run(V,'--json','--exe',EXE,'ls','-l',f).decode().splitlines():
        r=json.loads(l)
        if r['type'] in('zdr','zdd'): yield int(r['hash'],16),r['virtual'],f+'/'+r['path'].split('/',1)[1]
def wanted(f): return {h:needs(run(V,'--exe',EXE,'cat',p),v) for h,v,p in models(f)}
def wrong(f,W=None,numbers=True):
    W=W or wanted(f); T=toc(f); return [f'{h:016x}: '+(f'{len(S-set(T[h][0] or ()))} of its {len(S)} pictures not in its row, {len(set(T[h][0] or ())-S)} strange ones' if set(T[h][0] or ())!=S else f'numbers {T[h][1]} are not {F}') for h,(S,F) in W.items() if S and (set(T[h][0] or ())!=S or numbers and max(abs(a-b)/max(abs(b),1e-3) for a,b in zip(T[h][1],F))>1e-3)]
def own(f,stock=False):
    """stock=True: models of the game that we changed (city): only rows whose pictures changed, the game's four numbers stay"""
    W=wanted(f); T=toc(f); t=f+'.lists'; L={h:(S,(T[h][1] if stock else tuple(F))) for h,(S,F) in W.items() if S and not(stock and set(T[h][0])==S)}
    if L: open(t,'w').write('\n'.join(f"{h:016x} {','.join('%016x'%x for x in sorted(S))} {','.join('%.9g'%x for x in F)}" for h,(S,F) in L.items())+'\n'); print(run(TOOL,'lists',f,t,f+'.new').decode().strip()); os.remove(t); os.replace(f+'.new',f)
    b=wrong(f,W,not stock); assert not b,b[:3]; return len(L)
if __name__=='__main__':
    b=wrong(sys.argv[1],numbers=False); print(sys.argv[1],len(b),'wrong rows',b[:4]); sys.exit(bool(b))
