"""python build.py <game folder> <vicerpf.exe> <out folder> [--spare] [--only name,name] [--seconds n]
THE PLAYER'S HALF: every still figure and every still piece of the store out of the player's own game files. Reads recipes.json and own/ (numbers, names and shapes of ours, no game data); writes <out>/models/*.zdr, <out>/pictures/*.png and <out>/stills.json.
What it writes holds game art: it stays on the player's PC. Reads the game, changes nothing there. What is made already is skipped (a key over recipe + tools), so it can be stopped at any time. --seconds n: stop after n seconds (exit code 3 = there is more).
Doubles: one painted picture for each look, whoever wears it; two models with the same shape and the same pictures are one file ("same_as" in stills.json)."""
import os,sys,json,time,hashlib,glob; sys.dont_write_bytecode=True; H=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')+'/'; sys.path[:0]=[H+'lib']
import numpy as np; from PIL import Image
import still as S, posefig as PF, bake as BK
from n64 import name64,joaat
def key(*a): return hashlib.sha1(json.dumps(a,sort_keys=True,default=float).encode()).hexdigest()
code=lambda *no:key(*[hashlib.sha1(open(f,'rb').read()).hexdigest() for f in sorted(glob.glob(H+'lib/*.py')) if os.path.basename(f) not in no]); CODE,CODEF=code('posefig.py'),code()      # the posing tool touches only the figures
bare=lambda R:{k:v for k,v in R.items() if k!='sections'}      # where a piece stands does not change the piece
def painted(R):
    """name of our own picture for a look, or None when the game's finished picture can be named as it is"""
    if R['kind']=='finished' and not R.get('prints'): return None
    t=R['tex']; k=[R['kind'],{x:t.get(x) for x in('d','id','wear')},R.get('tints'),R.get('channels'),R.get('prints')]
    if any(p['place'] for p in R.get('prints',[])): k.append(R['path'])      # these prints lie on the garment's second texture places
    return 'lo_st_'+key(k)[:10]
HEAD='name\tsection\tpath\tsize\tsha256\tkind\tkey64\tsame_as\tfigure\n'
class Ready:
    """READY.tsv: one line for each FINISHED file (model or picture), rewritten whole after each step, so that somebody else can start while this still runs. A line stands only for a file that will not change any more in this run"""
    def __init__(s,out): s.o=out; s.L={}; s.t=0
    def add(s,name,section,rel,kind,same='',figure=''):
        if name in s.L: return
        b=open(s.o+rel,'rb').read(); s.L[name]='\t'.join([name,section,s.o+rel,str(len(b)),hashlib.sha256(b).hexdigest(),kind,'%016x'%name64(name),same,figure]); s.save()
    def save(s,last=False):
        if not last and time.time()-s.t<1: return
        s.t=time.time(); f=s.o+'READY.tsv'; open(f+'.new','w',encoding='utf-8',newline='\n').write(HEAD+'\n'.join(s.L.values())+'\n'+('# complete: every still is here\n' if last else '# still building, more lines follow\n'))
        for _ in range(50):
            try: os.replace(f+'.new',f); return
            except PermissionError: time.sleep(.1)      # somebody reads it just now
def saddle(R):
    import zr; z=zr.R(S.cat(R['path']),R['virtual']); L=[]
    for lod in(0,1):
        g=next(g for g in z.geos if g['lod']==lod and g['shader']==R['shader']); T=z.tris(g)[0]; n=int(T.max())+1; P=z.pos(g,n); N=S.normals(np.frombuffer(bytes(z.d),'<u4',n,g['vd']+z.decl(g)[4][0])); U=z.uv(g,n)
        i=np.unique(P.round(4),axis=0,return_inverse=True)[1].ravel(); t=i[T]; c=np.arange(i.max()+1)
        while 1:      # loose parts of the model: the lowest number spreads
            m=c[t].min(1); k=c.copy(); [np.minimum.at(k,t[:,q],m) for q in range(3)]; k=k[k]
            if (k==c).all(): break
            c=k
        c=c[i]; keep=np.zeros(n,bool)
        for k in np.unique(c): keep[c==k]=P[c==k][:,2].max()<R['below']
        P,N,U,T,_=S.pack(P,N,U,T[keep[T].all(1)]); P=P+R['shift']; u=np.clip((abs(P[:,0])-.05)/.10,0,1); h=R['heights'][0]+R['heights'][1]*np.arange(len(R['push'])); P[:,0]+=np.sign(P[:,0])*np.interp(P[:,2],h,R['push'])*u*u*(3-2*u); L.append([P,N,U,T,U])
    return L
def main(game,vicerpf,out,spare=False,only=(),seconds=9e9):
    t0=time.time(); J=json.load(open(H+'recipes.json')); out=os.path.abspath(out).replace('\\','/').rstrip('/')+'/'; g=os.path.abspath(game).lower(); assert not os.path.abspath(out).lower().startswith((g,os.path.expandvars('%LOCALAPPDATA%').lower()+'\\cnf')),'the result must not go into the game or loader folder'
    [os.makedirs(out+x,exist_ok=True) for x in('models','pictures')]; S.setup(game,vicerpf,os.environ.get('LO_WORK') or out+'work',J['where'],J['frame']); f=out+'stills.json'; old={r['name']:r for r in (json.load(open(f))['stills'] if os.path.exists(f) else [])}; new={}; jobs=[]; looks=J['looks']; stop=[]; made=0
    for p in J['pieces']:
        if p['sections'] or spare: jobs.append((p['name'],'piece',p))
    for o in J['own']:
        if o['sections'] or spare or o['name'].startswith('lo_bag'): jobs.append((o['name'],'own',o))
    fig=[(F['name'].split('%')[0],'figure',F) for F in J['figures']]; jobs=[j for j in fig if j[2].get('places')]+jobs+[j for j in fig if not j[2].get('places')]      # the figure that is needed in three places first
    ready=Ready(out)
    def tell(r):
        for x in r['painted']: ready.add(x,r['section'],'pictures/'+x+'.png','picture')
        ready.add(r['name'],r['section'],'models/'+(r.get('same_as') or r['name'])+'.zdr',r['kind'],r.get('same_as') or '',r.get('figure') or '')
    if only: jobs=[j for j in jobs if j[0].rstrip('_') in only]
    shapes={}      # shape + pictures -> first name
    def keep(r,k,t):
        r.update(key=k,seconds=round(time.time()-t,2)); new[r['name']]=r; tell(r)
    def paint(R,mesh):
        q=painted(R)
        if q and not os.path.exists(out+'pictures/'+q+'.png'): Image.fromarray((BK.bake(R,mesh or S.mesh(R)[0],S.pic)*255+.5).astype('u1')).save(out+'pictures/'+q+'.new.png'); os.replace(out+'pictures/'+q+'.new.png',out+'pictures/'+q+'.png')
        return q
    def put(name,item,L,tex,R,shape,k,t,**more):
        """write the model, or only a note when another one has the same shape and pictures"""
        nonlocal made
        same=shapes.get(shape)
        if same: r=dict({x:v for x,v in new[same].items() if x not in('sections','places','section','what')},name=name,item=item,same_as=same,bytes=0)
        else:
            r=S.write(dict(name=name,item=item,**({'pal':R['pal']} if 'pal' in R else {})),L,tex,out+'models/'+name+'.zdr'); shapes[shape]=name; made+=1
        r.update(more,shape=shape); keep(r,k,t)
    def have(names,k):
        ok=all(n in old and old[n]['key']==k and (old[n].get('same_as') in list(new)+names if old[n].get('same_as') else os.path.exists(out+'models/'+n+'.zdr')) and all(os.path.exists(out+'pictures/'+x+'.png') for x in old[n]['painted']) for n in names)
        if ok:
            for n in names: new[n]=old[n]; shapes.setdefault(old[n]['shape'],old[n].get('same_as') or n); tell(old[n])
        return ok
    def shape_of(L,tex,R): h=hashlib.sha1(json.dumps([sorted((k,v[0]) for k,v in tex.items()),R.get('pal')]).encode()); [h.update(np.ascontiguousarray(np.round(np.asarray(a,float)*(1e5 if i<1 else 1e3 if i<3 else 1))+0.).astype('i4').tobytes()) for x in L[:2] for i,a in enumerate(x[:4])]; return h.hexdigest()[:16]
    for name,kind,R in jobs:
        t=time.time()
        if t-t0>seconds: stop.append(name); continue
        if kind=='figure':
            its=[looks[p['item']] for p in R['parts']]; k=key(CODEF,bare(R),its); names=[r['name'] for r in old.values() if r.get('figure')==R['figure'] and r.get('section')==R['section'] and r['key']==k]
            if names and len(names)==old[names[0]].get('of') and have(names,k): [new[n].update(sections=R['sections']) for n in names]; continue
            L=PF.figure(R,J['common'],looks); n_={p['item']:p['no'] for p in R['parts']}; todo=[]
            for p in L:
                if len(p['T'])<8: continue      # a leftover corner of the skin
                x=S.pack(p['P'],p['N'],p['U'],p['T']); o=S.is_open(x); two=bool(o>.02 and not p['body']); q=[x,S.far(x)]; q=[S.both(y) for y in q] if two else q; todo.append((n_[p['item']],p,q,o,two))
            for i,p,q,o,two in todo:
                t=time.time(); l=looks[p['item']]; pn=paint(l,None); tex=S.pictures(l,pn); put(R['name']%i,p['item'],q,tex,l,shape_of(q,tex,l),k,t,kind='figure',figure=R['figure'],section=R['section'],sections=R['sections'],what=p['name'],painted=[pn] if pn else [],open_edges=round(float(o),3),two_sided=two,of=len(todo))
            print(f"{R['section']}/{R['figure']}: {len(todo)} parts, {time.time()-t0:.0f} s",flush=True); continue
        k=key(CODE,bare(R))
        if have([name],k): new[name]['sections']=R['sections']; continue
        if kind=='own':
            A=np.load(H+'own/'+name+'.npz'); L=[[A[f'{c}{l}'].astype(float) if c!='T' else A[f'T{l}'].astype(int) for c in 'PNUT']+[None] for l in(0,1)]; tex={int(h,16):tuple(v) for h,v in R['tex'].items()}; pn=R['pictures']
            for x in pn:
                if not os.path.exists(out+'pictures/'+x+'.png'): open(out+'pictures/'+x+'.png','wb').write(open(H+'own/'+x+'.png','rb').read())
            put(name,'own',L,tex,R,shape_of(L,tex,R),k,t,kind='own',section=R['section'] or 'visit-2',sections=R['sections'],what='shape of our own',painted=pn,open_edges=None,two_sided=False)
        elif R['kind']=='saddle': L=saddle(R); tex={int(h,16):tuple(v) for h,v in R['tex'].items()}; put(name,R['item'],L,tex,R,shape_of(L,tex,R),k,t,kind='piece',section=R['made_by'],sections=R['sections'],what=R['item'],painted=[],open_edges=None,two_sided=False)
        else:
            l=dict(R['look']); m=S.mesh(l); pn=paint(l,m[0]); L=S.after(S.pose(S.cut([list(x) for x in m],l),l),l); o=S.is_open(L[0]); two=bool(o>.02 and (l['pose']!='wall' or 'depth' in l.get('opt',{}))); L=[S.both(x) for x in L] if two else L; tex=S.pictures(l,pn)
            put(name,R['item'],L,tex,{x:v for x,v in l.items() if x=='pal'},shape_of(L,tex,{}),k,t,kind='piece',section=R['made_by'],sections=R['sections'],what=l['model'],painted=[pn] if pn else [],open_edges=round(float(o),3),two_sided=two)
        if made%20==0: print(name,f'{time.time()-t0:.0f} s',flush=True)
    if only or stop: new={**old,**new}
    A=sorted(new.values(),key=lambda r:r['name']); used={x for r in A for x in r['painted']}; files={r['name'] for r in A if not r.get('same_as')}
    if not only and not stop:      # what no list names any more goes
        for x in glob.glob(out+'models/*.zdr'):
            if os.path.basename(x)[:-4] not in files: os.remove(x)
        for x in glob.glob(out+'pictures/*.png'):
            if os.path.basename(x)[:-4] not in used: os.remove(x)
    T=dict(stills=len(A),files=len(files),doubles=len(A)-len(files),painted_pictures=len(used),bytes_models=sum(r['bytes'] for r in A),points=sum(r['points'] for r in A if not r.get('same_as')),triangles=sum(r['triangles'] for r in A if not r.get('same_as')),triangles_far=sum(r['far'] for r in A if not r.get('same_as')),game_pictures_named=len({v for r in A for v in r['pictures'].values()}-{'%016x'%name64(x) for x in used}),complete=not stop and not only)
    if made: T['last_run']=dict(made=made,seconds=round(time.time()-t0,1))
    FG={}
    for F in J['figures']: FG[F['section']+'/'+F['figure']]=dict(models=[r['name'] for r in A if r.get('figure')==F['figure'] and r['section']==F['section']],used=F['sections'],places=F.get('places'))
    json.dump(dict(made=time.strftime('%Y-%m-%d %H:%M'),total=T,figures=FG,stills=A),open(f+'.new','w'),indent=1); os.replace(f+'.new',f)
    if not only: ready.save(not stop)
    print(json.dumps(T)); print(f'{time.time()-t0:.0f} s',('left: '+str(len(stop))) if stop else 'complete'); return 3 if stop else 0
if __name__=='__main__':
    a=sys.argv[1:]; o={}
    for w in('--only','--seconds'):
        if w in a: i=a.index(w); o[w[2:]]=a[i+1]; del a[i:i+2]
    s='--spare' in a; a=[x for x in a if x!='--spare']
    if len(a)!=3: sys.exit(__doc__)
    sys.exit(main(*a,spare=s,only=tuple(x for x in o.get('only','').split(',') if x),seconds=float(o.get('seconds',9e9))))
