"""python site_dump.py -> src/site.json: the sections as they stand now, read with the site kit's own reader (its modules have the same names as mine, so it runs by itself). Changes nothing there."""
import os,sys,json; sys.dont_write_bytecode=True; K='@W@/m/tree/visit-3/site/kit'; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path[0]=K; os.chdir(K)
import store,glob; from finishes import FIN
_j=json.load      # small things (visit-3/detail/<ROOM>): the site lead's list, and every room whose RESULT.md there says it is finished
def _load(f,*a,**k):
    d=_j(f,*a,**k)
    if isinstance(d,dict) and str(getattr(f,'name','')).endswith('layers.json'): d=dict(d,detail=sorted(set(d['detail'])|{os.path.basename(os.path.dirname(p)).upper() for p in glob.glob(os.path.join(os.path.dirname(f.name),'..','detail','*','RESULT.md')) if os.path.exists(os.path.dirname(p)+'/pieces.json') or os.path.exists(os.path.dirname(p)+'/own.json')}))
    return d
json.load=_load
from boxes import bb
P,O,L,N=store.load(); out={s:dict(pieces=[],own=[],lamps=[],real=os.path.exists(f'{store.SECS}/{s}/pieces.json')) for s in store.NAMES}
for p in P: out[store.sec(p['z'])]['pieces'].append(dict(m=p['m'],pos=p['pos'],yaw=p.get('yaw') or 0,q=p.get('q'),t=p.get('t'),row=p.get('row'),n=p.get('n') or '',win=p.get('win'),mid=[sum(a for a,_ in p['pts'])/4,sum(b for _,b in p['pts'])/4,(p['z0']+p['z1'])/2],z0=p['z0'],z1=p['z1'],box=list(bb(p['m'])) if p['m'].startswith('lo_') else None))
for s,b in O: out[s]['own'].append(b)
for s,b in L: out[s]['lamps'].append(b)
out['FIN']=FIN; os.makedirs(HERE+'/src',exist_ok=True); json.dump(out,open(HERE+'/src/site.json.new','w')); os.replace(HERE+'/src/site.json.new',HERE+'/src/site.json'); print({s:(len(v['pieces']),len(v['own'])) for s,v in out.items() if s!='FIN'}); print('\n'.join(n for n in N if 'LAYER' in n or 'cannot' in n))
