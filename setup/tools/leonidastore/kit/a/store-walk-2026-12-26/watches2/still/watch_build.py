"""watch_build.py : both watches as still models (.zdr) + their two colour pictures as one store. Copy of the way in store-team-1\\visit-2\\static, with what a watch needs:
metal and glass are two parts with two shaders, as on the game's own still watch (watch_model.py); origin = middle of the dial, face to -y, turned up 24 degrees, so the builder only sets place and yaw.
Runs on the player's PC (static_items needs numpy + Pillow today); out\\ holds Rockstar shapes and art, NEVER ship."""
import sys,os,json,math,shutil,subprocess,glob; sys.dont_write_bytecode=True
import numpy as np; from PIL import Image
import static_items as SI, watch_model as MD, watch_paint as WP, quantum_paint as QP
from static_items import Z,cat,octdec,name64,joaat
UP=24; H=SI.H; OUT=H+'out/'; TEX='@W@/a/watch-names-1/tex/'
def parts(path,virtual,lod=0):
    "both parts of a worn watch, turned: {0: metal, 1: glass}, each (points, normals, texture places, triangles)"
    z=Z(cat(path),virtual); gl=[g for g in z.geos if g['shader']==1 and g['d']==0 and g['lod']==0]; q=z.pos(gl[0],z.nverts(gl[0])); mid=(q.min(0)+q.max(0))/2; mid[1]=q[:,1].min(); a=math.radians(UP); M=np.array([[1,0,0],[0,math.cos(a),math.sin(a)],[0,-math.sin(a),math.cos(a)]]); D={0:[],1:[]}; o={0:0,1:0}
    for g in z.geos:
        if g['lod']!=lod or g['d']!=0: continue
        s=g['shader']; t=z.tris(g)[0]; n=int(t.max())+1; E=z.decl(g); w=np.frombuffer(bytes(z.d),'<u4',n,g['vd']+E[4][0]).astype(int); D[s].append(((z.pos(g,n)-mid)@M.T,MD.normal(w)@M.T,z.uv(g,n).astype(float),t+o[s])); o[s]+=n
    return {s:[np.concatenate(x) for x in zip(*v)] for s,v in D.items() if v}
def steps(R):
    "three distances: the fine file, the middle file, the middle file's own second step"
    L=[parts(R['path'].replace('.zdd','+hi.zdd'),LS[R['model']]),parts(R['path'],R['virtual']),parts(R['path'],R['virtual'],1)]
    for x in L[1:]:
        if 1 not in x: x[1]=L[1][1]
    return L
def one(path,virtual):
    "metal part of a worn watch, turned; the file with +hi in its name is the fine one (about 4,000 triangles), the plain one the game's middle one"
    z=Z(cat(path),virtual); gl=[g for g in z.geos if g['shader']==1 and g['d']==0]; q=z.pos(gl[0],z.nverts(gl[0])); mid=(q.min(0)+q.max(0))/2; mid[1]=q[:,1].min(); a=math.radians(UP); M=np.array([[1,0,0],[0,math.cos(a),math.sin(a)],[0,-math.sin(a),math.cos(a)]]); A=[]; o=0      # face -y goes to (0, -cos, sin)
    for g in z.geos:
        if g['lod']!=0 or g['d']!=0 or g['shader']!=0: continue
        t=z.tris(g)[0]; n=int(t.max())+1; D=z.decl(g); w=np.frombuffer(bytes(z.d),'<u4',n,g['vd']+D[4][0]).astype(int); u=z.uv(g,n).astype(float)
        A.append(((z.pos(g,n)-mid)@M.T,MD.normal(w)@M.T,u,t+o,u)); o+=n
    return [np.concatenate(x) for x in zip(*A)]
LS={'watchblancgiroux_fr1_002_regular_ws00_full':7200,'watchcrowex_mr1_002_regular_ws00_full':7184}      # virtual size of the +hi files
def mesh(R): return [one(R['path'].replace('.zdd','+hi.zdd'),LS[R['model']]),one(R['path'],R['virtual'])]
SI.mesh=mesh; SI.pose=lambda L,R:L; SI.is_open=lambda x:0      # one side is enough: the cushion fills the strap
def store(P,f):
    "pictures of 512 and 1024 into one store: ours take places of the same kind in a COPY of the game's small ped store, then only ours are taken out"
    sys.path[:0]=[SI.AW+'contacts-round-2']; import mk_store as M
    W=H+'work/store/'; shutil.rmtree(W,ignore_errors=True); rel='pack/t/ttdb_peds.ttpf'; small=M.read(f'{M.G}/{M.SMALL}'); os.makedirs(W+'game/pack/t'); os.makedirs(W+'src/'+rel); shutil.copyfile(f'{M.G}/{M.SMALL}',W+'game/'+rel); use={}; T={}
    for p in P:
        im=Image.open(p).convert('RGBA')
        if p.endswith('_n.png') and im.size==(512,1024): im=im.resize((1024,1024),Image.LANCZOS); im.save(p)      # no still thing's kind has this shape
        s=im.size; d0={(512,512):(0x507fc1ff,0x3200243),(1024,1024):(0x60ffc3ff,0x200313),(512,1024):(0x50ffc1ff,0x220029b)}[s] if s!=(256,256) else (0x603fc0ff,0x2200311 if p.endswith('_n.png') else 0x2200239)      # relief: three channels, blue full (BC7 linear). The worn watch's kind BC5 has no blue; no still thing of the game with this shader has it
        if p.endswith('_s.png') and s==(512,512): d0=(0x507fc1ff,0x320023b)
        k=sorted(h for h,t in small.items() if (t[0],t[1])==d0 and h not in use)[0]; use[k]=p; im.save(f'{W}src/{rel}/{k:016x}.png')
    r=subprocess.run([M.V,'mod','pack','--exe',M.G+'/game_scarlett_master.exe','-o',W+'packed',W+'game',W+'src'],capture_output=True,text=True,errors='replace',creationflags=0x4000); assert not r.returncode,(r.stdout+r.stderr)[-500:]
    got=M.read(f'{W}packed/{rel}',set(use))
    for k,p in use.items(): assert got[k][4]!=small[k][4]; t=got[k]; T[name64(os.path.basename(p)[:-4])]=(t[0],t[1]|8,*t[2:]) if p.endswith('_d.png') else t      # colour: the same blocks, but marked sRGB (BC7 99, not 98) as every colour picture of the game's watches; without it the game shows them pale
    M.write(f,T); subprocess.run([M.V,'convert','--exe',M.G+'/game_scarlett_master.exe',f,'-o',W+'back'],capture_output=True); B={os.path.basename(x)[:16].lower():x for x in glob.glob(W+'back/**/*.png',recursive=True)}
    for k,p in use.items():
        n=name64(os.path.basename(p)[:-4]); h='%016x'%n; b=np.asarray(Image.open(B.get(h) or B[bytes.fromhex(h)[::-1].hex()]).convert('RGBA')).astype(int); a=np.asarray(Image.open(p).convert('RGBA')).astype(int); print('picture',os.path.basename(p),a.shape[:2],'stored',sum(len(c[2]) for c in T[n][4]),'bytes, read back off by',np.abs(a-b)[...,:3].mean().round(2),'alpha',np.abs(a-b)[...,3].mean().round(2),'of 255, red+green',np.abs(a-b)[...,:2].mean().round(2),'kind',hex(T[n][1]))
    print('store',os.path.getsize(f),'bytes')
OWN='lo_si_watch_quantum_apex'      # our B&G Ark Royal Quantum 'Apex'; the game's own stays in out\\ as lo_si_watch_quantum
MIDN,MIDS,QUAS='1CCF08BD_n','midas','quantum'      # the game's reliefs and shine pictures as PNG, taken out before
def main(look,plain,text,extra):
    "Gator: pale gold, look f1 / f2 / f3, hide pattern unless plain, dial o (x and LO in the lettering of CROWEX) / p (larger) / l (x and round LO logo) / m / w (x and name) / a b c (words). Quantum 'Apex': extra = hide / lo / marble"
    I={r['name']:r for r in json.load(open(H+'items.json'))}; m=I['midas']; g=I['lo_si_watch_octane_gator']; q0=I['lo_si_watch_quantum']; P=OUT+'pictures/'; shutil.rmtree(P,ignore_errors=True); os.makedirs(P); SP=H+'../work/spec/'; BK=H+'../../watches/work/bake/'
    def own(R,k): return ('%016x'%name64(R['name']+'_'+k),joaat(R['name']+'_'+k))
    def use(R,**f):
        for k,p in f.items(): WP.write(P+R['name']+'_'+k+'.png',*p); R['tex'][k],R['joaat'][k]=own(R,k)
    g.update(kind='finished',item='A01E4C13',tex=dict(x=None),joaat={}); c=WP.paint(WP.read(TEX+'ebb4c43c790b6db1.png'),WP.read(TEX+'d242433911d00cef.png'),look,True,not plain,False,text); use(g,d=c,n=WP.clean(WP.read(BK+MIDN+'.png')),s=WP.shine(WP.read(SP+MIDS+'.png'),WP.paint.ink))
    q=json.loads(json.dumps(q0)); q.update(name=OWN,kind='finished',tex=dict(x=None),joaat={}); c,r,h=QP.paint(QP.read(TEX+'d8e145b911c50c03.png'),QP.read(TEX+'9aa18c47e3f0e061.png'),QP.read(SP+QUAS+'.png'),extra); use(q,d=c,n=r,s=h)
    A=[]; L=(g,q); json.dump(L,open(H+'items_built.json','w'),indent=1)
    for R in L: r=MD.build(R,steps(R),OUT); A.append(r); print({k:r[k] for k in('name','bytes','points','triangles','middle','far','glass','box')})
    json.dump(A,open(OUT+'models.json','w'),indent=1); store(sorted(glob.glob(P+'*.png')),OUT+'lo_si_watch_pictures.ttpf')
if __name__=='__main__':
    a=sys.argv[1:]; main(next((x for x in a if x in('f1','f2','f3')),'f1'),'plain' in a,next((x[5:] for x in a if x.startswith('text-')),'o'),[x for x in a if x in('hide','lo','marble')] or ['hide','lo','marble'])
