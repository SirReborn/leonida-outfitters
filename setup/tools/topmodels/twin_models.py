"""Issue 70: two shirt shapes of our own = the game's under-armor shape of the Crew T-Shirt with the edge of its open back 22 mm lower.
Made on the player's PC from the game's own files; twin.json holds only the moved points. No file of the game is changed or shipped.
  python -I twin_models.py <vicerpf> <wssign> <exe> <game folder> <out folder>   -> ws_tops.rpf, ws_tops_models.zmt
Needs h64.py, psin.py, bag_register.py of setup/tools/npcbags beside it or on --lib=<folder>. A source with another hash: nothing is made."""
import sys,os,json,hashlib,subprocess
sys.dont_write_bytecode=True;H=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[H]+[a[6:] for a in sys.argv if a.startswith('--lib=')]
from h64 import name64;import bag_register as R
def made(src,f):
    if hashlib.sha256(src).hexdigest()!=f['sha256']:raise ValueError('the game has another file')
    d=bytearray(src)
    for o,w in f['points']:d[o:o+8]=bytes.fromhex(w)
    if hashlib.sha256(d).hexdigest()!=f['made']:raise ValueError('it came out differently')
    return bytes(d)
def make(vicerpf,wssign,exe,game,out):
    def run(*a):
        r=subprocess.run([str(x) for x in a],capture_output=True,env={**os.environ,'GAME_EXE':exe},creationflags=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
        if r.returncode:raise RuntimeError((r.stderr or r.stdout).decode('utf8','replace')[-500:])
        return r.stdout
    cat=lambda p:run(vicerpf,'cat','--exe',exe,p);J=json.load(open(os.path.join(H,'twin.json')));os.makedirs(out,exist_ok=True);args=[];want={};rows=[]
    for n,r in J.items():
        rows.append((n,r['tags']))
        for s,f in r['files'].items():
            d=made(cat(f"{game}/{f['archive']}"),f);h='%016x'%name64(n+s);p=os.path.join(out,h+'.zdd');open(p,'wb').write(d);want[h]=d;args.append(f"{h}:{f['row']}={p}={f['virtual']}")
    rpf=os.path.join(out,'ws_tops.rpf');run(wssign,'make',os.path.abspath(f'{game}/packs.rpf'),'%016x'%name64('packs/base/models/metapeds_t'),os.path.abspath(rpf),*args)
    for h,d in want.items():
        if cat(f'{rpf}/{h}')!=d:raise RuntimeError('read back differently: '+h)
        os.remove(os.path.join(out,h+'.zdd'))
    l=R.models(cat(f"{game}/packs.rpf/{name64('packs/base/models/metapeds_t'):016x}.zmt"),rows,next(iter(J.values()))['last']);open(os.path.join(out,'ws_tops_models.zmt'),'wb').write(l);return rpf
if __name__=='__main__':
    a=[x for x in sys.argv[1:] if not x.startswith('--')]
    if len(a)!=5:sys.exit(__doc__)
    print('made and read back:',make(*a))
