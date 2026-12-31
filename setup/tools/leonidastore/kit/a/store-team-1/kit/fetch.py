"""fetch.py: models by 64-bit key -> work/glb/<key>.glb"""
import subprocess,os,sys,collections,shutil,contextlib
from gate import gate,PRIO
V=r'@V@'; G='@G@/'
H=os.path.dirname(os.path.abspath(__file__)); D=H+'/glb/'; os.makedirs(D,exist_ok=True)
IX={}
def index():
    if not IX:
        for l in open(H+'/full_ls.txt'):
            l=l.strip(); f=l.rsplit('/',1)[1]
            if f[-4:] in('.zdr','.zdd','.zft'): IX.setdefault(f[:16],[]).append(l)
    return IX
def fetch(keys,say=1):
    miss=[]
    for k in sorted(set(keys)):
        if os.path.exists(D+k+'.glb'): continue
        c=sorted(index().get(k,[]),key=lambda p:('.zdr' not in p,p))
        if not c: miss.append(k); continue
        t=H+'/t2_%d'%os.getpid(); shutil.rmtree(t,ignore_errors=True); 
        with (contextlib.nullcontext() if 'bpy' in sys.modules else gate()): subprocess.run([V,'convert','-o',t,G+c[0]],capture_output=True,creationflags=PRIO)
        g=[os.path.join(a,f) for a,_,b in os.walk(t) for f in b if f.endswith('.glb')]
        if g: os.replace(g[0],D+k+'.glb')
        else: miss.append(k)
    return miss
