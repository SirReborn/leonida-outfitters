"""nav_build.py <vicerpf> <wssign> <game folder> <work> <out>: the ground people walk on in the store. polys.json + loops.json are ours; the four pieces of the city's walking map (and the two of a deal scene that stands there) come out of the player's game, get our floor and go into two archives."""
import sys,os,json,subprocess; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); sys.dont_write_bytecode=True
import build as B
V,WS,G,W,O=sys.argv[1:6]; X=G+'/game_scarlett_master.exe'; P='levels/americas/navmeshes/'; os.makedirs(W,exist_ok=True); NO=0x08000000
def run(*a):
    r=subprocess.run(a,capture_output=True,creationflags=NO,env=dict(os.environ,GAME_EXE=X)); return r.returncode,r.stdout,(r.stderr or r.stdout).decode('utf8','replace').strip()[-300:]
from n64 import name64
h=lambda s:f'{name64(s):016x}'
def cat(inner,n):
    for a in(P+inner,inner):
        r,d,e=run(V,'cat','--exe',X,f'{G}/navmeshes.rpf/{h(a)}.rpf/{h(n)}.znv')
        if not r and d: return d,h(a)
    sys.exit(f'STOP: {n} cannot be read: {e}')
K=[(252,272),(253,272),(252,273),(253,273)]; J=json.load(open(H+'/polys.json')); T=json.load(open(H+'/loops.json'))['ties']; name=lambda k:'navmesh[%d][%d]'%k; got={k:cat('navmeshes6',name(k)) for k in K}
A={'leonida_effete_nav':(got[K[0]][1],{name(k):d for k,d in B.build({k:v[0] for k,v in got.items()},J,T).items()})}; q={}
for n in('burnt','intact'): m=f'cti_deal_dcrl_{n}_navmesh[252][272]'; d,arch=cat('navmeshes_swaps',m); q[m]=B.build({K[0]:d},J,T)[K[0]]
A['leonida_effete_nav_swaps']=(arch,q); ORDER=['navmesh[252][272]','navmesh[252][273]','navmesh[253][272]','navmesh[253][273]']
for a,(arch,F) in A.items():
    L=[]
    for n in(ORDER if a.endswith('nav') else list(F)):
        f=f'{W}/{h(n)}.znv'; open(f,'wb').write(F[n]); L.append(f'{h(n)}={f}={len(F[n])}')
    r,o,e=run(WS,'make',G+'/navmeshes.rpf',arch,f'{O}/{a}.rpf',*L)
    if r: sys.exit(f'STOP: {a}: {e}')
print('walking ground:',{a:os.path.getsize(f'{O}/{a}.rpf') for a in A})
