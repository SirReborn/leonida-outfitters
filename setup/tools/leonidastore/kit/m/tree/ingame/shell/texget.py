"""texget.get(hash) -> png path; where(hash) -> store file (duplicates table followed)"""
import sys,os,glob,subprocess,struct,pickle,shutil; sys.dont_write_bytecode=True
sys.path.insert(0,'@W@/a/studio-room-game-1/work'); import ttpfbig
V=r'@V@'; G='@G@/'
def stores():
    if os.path.exists('stores.pkl'): return pickle.load(open('stores.pkl','rb'))
    S={}
    for p in sorted(glob.glob(G+'data/ttdb/**/*.ttpf',recursive=True)):
        try: f,vs,w,ver,ex,D,H,X=ttpfbig.head(p); f.close()
        except Exception as e: print(p,repr(e)[:60]); continue
        for h,d in zip(H,D): S.setdefault(h,(p.replace('\\','/'),d))
    pickle.dump(S,open('stores.pkl','wb')); return S
S=stores()
DUP=pickle.load(open('dup.pkl','rb')) if os.path.exists('dup.pkl') else {}
def get(h):
    o=f'tex/{h:016x}.png'
    if os.path.exists(o): return o
    if h not in S: h=DUP.get(h,0)
    if h not in S: return None
    t='tex/t%d'%os.getpid(); r=subprocess.run([V,'convert','-o',t,f'{S[h][0]}/{h:016x}'],capture_output=True,creationflags=0x4000)
    g=[q for q in glob.glob(t+'/**/*.*',recursive=True) if os.path.isfile(q)]
    if g and g[0].endswith('.png'): shutil.move(g[0],o)
    shutil.rmtree(t,ignore_errors=True); return o if os.path.exists(o) else None
