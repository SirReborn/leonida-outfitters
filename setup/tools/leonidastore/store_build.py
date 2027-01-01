"""store_build.py <vicerpf.exe> <wssign.exe of tools/studio> <game folder> <work folder> <out folder>
The store in Decor District out of the player's own game. kit\\ = our files, with @W@ @V@ @G@ for the folders; this program unpacks it into the work folder, takes the game's files by name and runs the steps.
<out>: the archives for data.rpf (*.rpf, the two *_nav* are the ground people walk on, *_people the customers) and pictures\\ttdb_props.ttpf. Exit 0 = all there. The last line it prints says why when not.
Environment: STORE_GENTLE=1 one thing at a time. STORE_QUIET=1 idle priority and no new step while the game is open (our own tests). STORE_FROM / STORE_TO=<step> only a part (tests)."""
import os,sys,shutil,subprocess,time,concurrent.futures as cf
H=os.path.dirname(os.path.abspath(__file__)); V,S1,G,W,O=[os.path.abspath(x).replace('\\','/') for x in sys.argv[1:6]]; K=H.replace('\\','/')+'/kit'; S=H+'/wssign.exe'; X=G+'/game_scarlett_master.exe'; t0=time.time()
env=os.environ.get; QUIET=bool(env('STORE_QUIET')); GENTLE=bool(env('STORE_GENTLE')); LOW=0x40 if QUIET else 0x4000; NOWIN=0x08000000; N=1 if GENTLE else 4
say=lambda *a:print(f'{time.time()-t0:5.0f} s',*a,flush=True)
def stop(*a): print('STOP:',*a,flush=True); sys.exit(1)
if not env('STORE_FROM'): shutil.rmtree(W,ignore_errors=True)
shutil.rmtree(O,ignore_errors=True); PY=W+'/py/python.exe'
def python():
    """the Python of the setup once more, with numpy, Pillow and a script's own folder: the steps are programs that lie side by side"""
    shutil.copytree(os.path.dirname(sys.executable),W+'/py',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','Lib','Scripts','Doc','tcl','include','libs')); open(W+'/py/python312._pth','w').write('python312.zip\n.\nimport site\n')
    p=H.replace('\\','/')+'/pkg'; open(W+'/py/sitecustomize.py','w',encoding='utf-8').write(f"import sys, os\nsys.path.append({p!r})\n_a = [x for x in sys.orig_argv[1:] if not x.startswith('-')]\nif _a and _a[0].endswith('.py'): sys.path.insert(0, os.path.dirname(os.path.abspath(_a[0])))\nimport glob as _g\n_go = _g.glob\ndef _glob(p, *a, **k):      # a folder name with [ ] is no search pattern\n    for r in {(W,G)!r}:\n        if p.replace('\\\\', '/').lower().startswith(r.lower()): p = _g.escape(p[:len(r)]) + p[len(r):]; break\n    return _go(p, *a, **k)\n_g.glob = _glob\n")
def unpack():
    for r,_,f in os.walk(K):
        for n in f:
            p=os.path.join(r,n)
            if os.path.normpath(r)==os.path.normpath(K): continue
            d=os.path.join(W,os.path.relpath(p,K)); os.makedirs(os.path.dirname(d),exist_ok=True); e=n.rsplit('.',1)[-1]
            if e in('py','json','tsv','txt','meta'):
                with open(p,encoding='utf-8',newline='') as q: t=q.read()
                if e=='py': t=t.replace("r'@V@'","'@V@'")
                for a,b in(('@W@',W),('@V@',V),('@G@',G)): t=t.replace(a,b.replace("'","\\'") if e=='py' else b)      # a name like O'Neil inside a string of a program
                with open(d,'w',encoding='utf-8',newline='') as q: q.write(t)
            else: shutil.copyfile(p,d)
    for t in('a/store-interior-2/tool','a/studio-real-room-1/tool/target/release','m/store-interior-2/tool','m/studio-real-room-1/tool/target/release','a/store-walk-2026-12-26/materials/tool/target/release'): os.makedirs(f'{W}/{t}',exist_ok=True); shutil.copyfile(S1 if 'studio-real-room-1' in t else S,f'{W}/{t}/wssign.exe')
def get(l):
    d,q=l.rstrip('\n').split('\t'); d=f'{W}/{d}'; os.makedirs(os.path.dirname(d),exist_ok=True); r=subprocess.run([V,'--exe',X,'cat',f'{G}/{q}'],capture_output=True,creationflags=LOW|NOWIN)
    if r.returncode or not r.stdout: return q
    with open(d,'wb') as f: f.write(r.stdout)
def pic(a):
    from PIL import Image; import glob
    (s,h,k),D=a; t=f'{W}/pic/{h}'; subprocess.run([V,'convert','--exe',X,'-o',t,f'{G}/{s}/{h}'],capture_output=True,creationflags=LOW|NOWIN); f=[os.path.join(x,n) for x,_,F in os.walk(t) for n in F if n.endswith('.png')]
    if not f: return f'{s}/{h}'
    for d in D:
        os.makedirs(os.path.dirname(f'{W}/{d}'),exist_ok=True)
        if k=='as is': shutil.copyfile(f[0],f'{W}/{d}')
        else: im=Image.open(f[0]).convert('RGB'); Image.merge('RGB',(*im.split()[:2],Image.new('L',im.size,255))).save(f'{W}/{d}')      # relief as the watch maker wants it: blue full
def many(what,f,L):
    with cf.ThreadPoolExecutor(N) as e: bad=[x for x in e.map(f,L) if x]
    if bad: stop(f'{len(bad)} {what} of the game cannot be read, the first is {bad[0]}')
T=W+'/m/tree/visit-3'; E=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTHONUTF8='1',GAME_EXE=X,GTA6=G); OWN=W+'/m/own/own.py'
STEPS=[(x,'.',[OWN,W,x],{}) for x in('signs','wood','watch')]+[('figures','figures',['build.py',G,V,T+'/figures/out'],{}),('mask','.',[OWN,W,'mask'],{})]+[(s,'city',[s+'.py'],{}) for s in('make_models','make_col','make_maps','make_doors','make_far','make_archives')]+[('plan','shell',['plan.py'],{}),('art','.',[OWN,W,'art'],{}),('clock','.',[OWN,W,'clock'],{}),('room','shell',['make_effete.py'],dict(SECTIONS='all')),('outside','shell',['outside.py'],{}),('ground','.',[H+'/nav/nav_build.py',V,S1,G,W+'/nav',O],{}),('people','.',[H+'/people/people_build.py',V,S1,G,W+'/people',O],{})]
def quiet():
    said=False
    while QUIET and 'game_scarlett' in subprocess.run(['tasklist','/fo','csv','/nh'],capture_output=True,text=True,errors='replace',creationflags=LOW|NOWIN).stdout.lower():
        if not said: say('the game is open, waiting'); said=True
        time.sleep(20)
def begin(n,a,**k):
    """runs one step. Windows (often a virus scanner looking at the fresh copy of Python) can refuse to start it for a moment: try again for about two minutes"""
    for i in range(25):
        try: return subprocess.run(a,**k).returncode
        except PermissionError as e:
            why=e
            if not i: say(n,'could not be started, Windows refused it; trying again')
            time.sleep(5)
    raise OSError(f'Windows refused to start the step {n}: {why}')
def step(x):
    quiet(); n,d,a,e=x; log=f'{W}/{n}.log'; t=time.time()
    with open(log,'w',encoding='utf-8') as f: r=begin(n,[PY,*a],cwd=f'{T}/{d}',env=dict(E,**e),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,creationflags=LOW|NOWIN)
    say(n,'rc',r,f'({time.time()-t:.0f} s)')
    if r: print(''.join(open(log,encoding='utf-8',errors='replace').readlines()[-12:])[-1800:],flush=True)
    return n if r else None
def main():
    os.makedirs(W,exist_ok=True); sys.path.insert(0,H+'/pkg'); python(); unpack(); say('our files in place')
    many('files',get,open(K+'/game.tsv',encoding='utf-8')); say('game files in place'); P={}
    for l in open(K+'/pics.tsv',encoding='utf-8'): d,*r=l.rstrip('\n').split('\t'); P.setdefault(tuple(r),[]).append(d)
    many('pictures',pic,P.items()); say('game pictures in place')
    for d in('city/work','city/out/test','city/out/archives','city/out/files','shell/logs','shell/work','shell/src/tmp','shell/out','shell/cache','figures/out','figures/work'): os.makedirs(f'{T}/{d}',exist_ok=True)
    os.makedirs(O+'/pictures'); M=[x[0] for x in STEPS]; a,b=env('STORE_FROM'),env('STORE_TO'); L=STEPS[M.index(a) if a else 0:M.index(b)+1 if b else None]; B=[x for x in L if x[0] in('signs','wood','watch','figures')]      # these four need nothing of each other
    if B:
        with cf.ThreadPoolExecutor(1 if GENTLE else 2) as e: bad=[x for x in e.map(step,B[::-1]) if x]
        if bad: stop('step',bad[0])
    for x in L[len(B):]:
        if step(x): stop('step',x[0])
    if b: return
    F=T+'/shell/out/full/'; A={f:F+f for f in os.listdir(F) if f.endswith('.rpf')}|{'leonida_effete_occl.rpf':T+'/city/out/archives/leonida_effete_occl.rpf'}|{f:F+'outside/'+f for f in os.listdir(F+'outside') if f.endswith('.rpf')}
    if len(A)!=11: stop('archives missing, there are',len(A),'of 11')
    for f,p in A.items(): shutil.copyfile(p,f'{O}/{f}')
    shutil.copyfile(F+'pack/data/ttdb/props/ttdb_props.ttpf',O+'/pictures/ttdb_props.ttpf'); shutil.rmtree(W,ignore_errors=True) if not env('STORE_KEEP') else None; say('DONE')
if __name__=='__main__':
    try: main()
    except OSError as e: stop(e)
