"""local box of a model (z up, metres): bb(name) -> (x0,y0,z0,x1,y1,z1). boxes.json is shared by all designers: written whole, by rename, never half"""
import sys,os,json,struct,time
sys.dont_write_bytecode=True; K='@W@/m/tree/kit'; sys.path.append(K)
F=os.path.dirname(os.path.abspath(__file__))+'/boxes.json'
def rd():
    for _ in range(20):
        try: return json.load(open(F))
        except Exception: time.sleep(.1)
    return {}
C=rd(); NEW={}
def save():
    if not NEW: return
    d=rd(); d.update(NEW); t=F+'.%d'%os.getpid(); json.dump(d,open(t,'w'))
    for _ in range(20):
        try: os.replace(t,F); NEW.clear(); return
        except OSError: time.sleep(.1)
def mul(A,B): return [[sum(A[i][k]*B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
def loc(n):
    if 'matrix' in n: m=n['matrix']; return [[m[c*4+r] for c in range(4)] for r in range(4)]
    x,y,z,w=n.get('rotation',(0,0,0,1)); s=n.get('scale',(1,1,1)); t=n.get('translation',(0,0,0))
    R=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    return [[R[r][c]*s[c] for c in range(3)]+[t[r]] for r in range(3)]+[[0,0,0,1]]
TT='@W@/m/tree'
def stilldir(n):
    """folder whose out/<n>.zdr is our own still model: visit-2/static, or one a section made itself"""
    import glob
    for d in [TT+'/visit-2/static']+sorted(glob.glob(TT+'/visit-3/site/sections/*/still')+glob.glob(TT+'/visit-3/site/sections/*/work/still')):
        if os.path.exists(f'{d}/out/{n}.zdr'): return d.replace('\\','/')
def bb(n):
    if n in C and not(n.startswith('lo_') and 'sections' in (stilldir(n) or '')): return C[n]
    if n.startswith('lo_'):      # our own: measured in the file itself (sections may still change theirs, so not kept)
        d=stilldir(n)
        if not d: raise FileNotFoundError(n)
        sys.path.append(TT+'/ingame/shell'); import zdr,numpy as np
        z=zdr.load(open(f'{d}/out/{n}.zdr','rb').read(),11408); P=np.concatenate([np.array(zdr.pos(z,g))[:,:3] for g in z.geo]); C[n]=[round(float(v),3) for v in(*P.min(0),*P.max(0))]; return C[n]
    import tglb
    b=open(tglb.path(n,None),'rb').read(); L=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+L]); lo=[9e9]*3; hi=[-9e9]*3
    def go(i,M):
        q=j['nodes'][i]; M=mul(M,loc(q))
        if 'mesh' in q and not q.get('name','').startswith('Icosphere'):
            for p in j['meshes'][q['mesh']]['primitives']:
                a=j['accessors'][p['attributes']['POSITION']]
                for c in range(8):
                    v=[a['max' if c>>k&1 else 'min'][k] for k in range(3)]
                    for r in range(3): w=sum(M[r][k]*v[k] for k in range(3))+M[r][3]; lo[r]=min(lo[r],w); hi[r]=max(hi[r],w)
        for c in q.get('children',()): go(c,M)
    for i in j['scenes'][j.get('scene',0)]['nodes']: go(i,[[float(r==c) for c in range(4)] for r in range(4)])
    C[n]=NEW[n]=[round(v,3) for v in(lo[0],-hi[2],lo[1],hi[0],-lo[2],hi[1])]; save(); return C[n]
if __name__=='__main__':
    for n in sys.argv[1:]:
        try: b=bb(n); print(n,'from',b[:3],'to',b[3:],'size',[round(b[k+3]-b[k],2) for k in range(3)])
        except Exception as e: print(n,'NOT FOUND',repr(e)[:80])
