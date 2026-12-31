"""Last step of every still model of ours (figures, goods, watches, hats), called by stills.load(): sets it up as the game sets up ITS standing things with the same shader BCF03FC1.
Pattern = 314 uses on standing goods of the game (store-walk-2026-12-26/materials/AUDIT.md). Three things the writers took over from worn clothes or from the trophy frame:
  relief   the worn ones are BC5 (two channels, blue reads 0); standing things have three, linear, blue 255 (1,868 of 1,868 uses). -> a copy of ours `lo_sn_...`, BC1 linear, packed by stills.pack
  numbers  BCDFE0E9 / 98C98378 were 0 / 0 (trophy); caps, masks, glasses, belts, watches of the game have 0.2 / -1
  level    surface per picture (drawable +0xB0, list 0) was all surface / all picture surface; a few triangles that run far over the picture pulled it down up to 160 times (badges, buckles) = a much too small picture asked for. Now the surface-weighted 65 % point, which meets the game's own number best (350 parts, median 1 % off), the near shape's for both shapes
Holds no game data; cache/mended does: never ship it."""
import os,sys,json,struct,hashlib,subprocess,glob,shutil; sys.dont_write_bytecode=True; import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); C=HERE+'/cache/mended/'; SHADER,BUMP,FLAT=0xBCF03FC1,0x1E77BF4C,0x984614F3CA6C6FD5
FLATJ=0x46D71847; V='@V@'; G='@G@/'; SIDE={}; _R=None; RELIEFS=os.environ.get('RELIEFS')!='0'      # RELIEFS=0: the worn reliefs stay (no pictures more)
def n64():
    sys.path[:0]=[HERE+'/../figures/lib']; from n64 import name64,joaat; return name64,joaat
def reader():
    """the reader of figures/lib under a name of its own: ingame/shell has another zdr.py without distance steps"""
    import importlib.util as I; q=I.spec_from_file_location('mend_zdr',HERE+'/../figures/lib/zdr.py'); m=I.module_from_spec(q); q.loader.exec_module(m); return m
class M:
    def __init__(s,d,v): s.d=bytearray(d); s.v=v
    def u(s,o,f='<I'): return struct.unpack_from(f,s.d,o)[0]
    def p(s,o):
        q=s.u(o,'<Q'); a=q&0xFFFFFFF; return {5:a,6:s.v+a}.get(q>>28)
    def shaders(s):
        g=s.p(0x10); a=s.p(g+0x10); return [s.p(a+8*i) for i in range(s.u(g+0x18,'<H'))]
    def number(s,x,h):
        t=s.p(x+0x20)
        for k in range(s.d[t+1],s.d[t+4]):
            if s.u(t+8+8*k)==h: return s.p(s.p(x+8))+(s.u(t+12+8*k)>>8&0x3FFF)
    def picture(s,x,h):
        t=s.p(x+0x20)
        for k in range(s.d[t+1]):
            if s.u(t+8+8*k)==h: return s.p(s.p(s.p(x+0x10)+8*(s.u(t+12+8*k)>>2))+0x30)
def level(z,zdr):
    """surface-weighted 65 % point of (surface / picture surface) of each part of the near shape"""
    o=[]
    for g in z.geo:
        P,U,T=zdr.pos(z,g),zdr.uv(z,g),zdr.tris(z,g); e,h=P[T][:,1]-P[T][:,0],P[T][:,2]-P[T][:,0]; d,c=U[T][:,1]-U[T][:,0],U[T][:,2]-U[T][:,0]; A=np.linalg.norm(np.cross(e,h),axis=1); B=abs(d[:,0]*c[:,1]-d[:,1]*c[:,0]); k=(A>1e-12)&(B>1e-9)
        if not k.any(): o.append(None); continue
        r=A[k]/B[k]; i=np.argsort(r); w=np.cumsum(A[k][i])/A[k].sum(); o.append(float(r[i][np.searchsorted(w,.65)]))
    return o
def relief(h,where):
    """number of a game relief -> (name of our copy, side), None when it is one the game uses on standing things already. Kept in cache/mended/reliefs.json"""
    global _R
    if _R is None: _R=json.load(open(C+'reliefs.json')) if os.path.exists(C+'reliefs.json') else {}
    k='%016x'%h
    if k not in _R:
        w=os.getcwd(); os.chdir(HERE); sys.path[:0]=[HERE+'/../../ingame/shell']; import texget; os.chdir(w); r=h if h in texget.S else where.get(h,h)
        if r not in texget.S: _R[k]=None; print('relief in no store, left as it is',k)      # a picture of ours (watches), or unknown
        elif texget.S[r][1][1]>>3&127!=83: _R[k]=None
        else:
            f,d=texget.S[r]; a,b=(d[0]&0x3fff)+1,(d[0]>>14&0x3fff)+1; s=max(a,b); n='lo_sn_%010x'%(h>>24)
            if s<64: _R[k]=['',0]                       # a flat stand-in: the game's own one for standing things
            else:
                from PIL import Image
                s=min(1024,max(256,s)); t=C+'t%d'%os.getpid(); subprocess.run([V,'convert','--exe',G+'game_scarlett_master.exe',f'{f}/{r:016x}','-o',t],capture_output=True,creationflags=0x4000); q=glob.glob(t+'/**/*.png',recursive=True); assert q,(k,'not read'); im=np.asarray(Image.open(q[0]).convert('RGB').resize((s,s),Image.LANCZOS)).copy(); shutil.rmtree(t); im[...,2]=255; Image.fromarray(im).save(C+n+'.png'); _R[k]=[n,s]
        json.dump(_R,open(C+'reliefs.json.new','w'),indent=0); os.replace(C+'reliefs.json.new',C+'reliefs.json')
    return _R[k]
def sides(o,S):
    """relief sides: 256, and up to 512 for badges and buckles, which one looks at from near. RELIEFMAX=512 = all up to 512 (about 6 MB more). Never larger than the game's own"""
    top=int(os.environ.get('RELIEFMAX') or 256); near={q for r in S.values() if r['name'].startswith(('lo_si_bdg_','lo_si_bk_')) for q in r['painted'] if q in SIDE}
    return {q:min(SIDE[q],max(top,512 if q in near else 256)) if q in SIDE else v for q,v in o.items()}
def mend(o,PICF,where):
    """o = the still models of stills.load(); gives them back with path, pictures, painted of the mended copies"""
    name64,joaat=n64(); zdr=reader(); os.makedirs(C,exist_ok=True); done={}
    for n,r in o.items():
        if r['path'] not in done:
            d=open(r['path'],'rb').read(); m=M(d,11408); new={}; swap={}; lev=None; key=hashlib.sha1(d+open(__file__,'rb').read()+b'%d'%RELIEFS).hexdigest()[:16]
            for x in m.shaders():
                if m.u(x)!=SHADER: continue
                a,b=m.number(x,0xBCDFE0E9),m.number(x,0x98C98378)
                if m.u(a)==m.u(b)==0: struct.pack_into('<f',m.d,a,.2); struct.pack_into('<f',m.d,b,-1.)
                q=m.picture(x,BUMP); h=m.u(q+8,'<Q'); R=relief(h,where) if RELIEFS else None
                if R: nn,j=(name64(R[0]),joaat(R[0])) if R[1] else (FLAT,FLATJ); struct.pack_into('<Q',m.d,q+8,nn); struct.pack_into('<I',m.d,q-8,j); swap['%016x'%h]=('%016x'%nn,R)
                lev=1
            if lev:      # only models of this shader; the walls' kind keeps its tile size
                L0=m.p(m.p(0xB0)); z=zdr.load(bytes(m.d),11408); near=level(z,zdr); i=0
                for l in(0x50,0x58,0x60,0x68):      # every distance step, the parts one after another
                    if not m.u(l,'<Q'): continue
                    n_=len(zdr.load(bytes(m.d),11408,l).geo)
                    for j_ in range(n_):
                        if n_==len(near) and near[j_]: struct.pack_into('<f',m.d,L0+16*i,near[j_])
                        i+=1
            p=C+os.path.basename(r['path'])[:-4]+'.'+key+'.zdr'
            if not os.path.exists(p): [os.remove(x) for x in glob.glob(C+glob.escape(os.path.basename(r['path'])[:-4])+'.*.zdr')]; open(p+'.new','wb').write(m.d); os.replace(p+'.new',p)
            done[r['path']]=(p,swap)
        p,swap=done[r['path']]; own=[R for _,R in swap.values() if R[1]]
        for q,s in own: PICF[q]=C+q+'.png'; SIDE[q]=s
        o[n]=dict(r,path=p,pictures={k:swap[v][0] if v in swap else v for k,v in r['pictures'].items()},painted=list(r['painted'])+[q for q,_ in own])
    return o
