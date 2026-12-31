"""The whole store as data: the plan, and for every section that has them its own pieces.json / own.json / lamps.json INSTEAD of the plan's. No Blender needed."""
import os,sys,json,math,random
sys.dont_write_bytecode=True; K=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); SECS=os.path.dirname(K)+'/sections'
sys.path.insert(0,K)
import plan as G
from boxes import bb
WIN={'ACTIVITY':('w1','w2'),'HATS':('w3',),'CHECKOUT':('w7',),'COSTUMES':('w45','w6')}
NAMES=['HALL','ACTIVITY','RACE','STOCK','WORK','VAULT','ROOMS','WESTERN','CABIN','SHOES','HATS','CHECKOUT','COSTUMES']
WREC={'w1':[(1.37,4.30,.25,1.30),(.45,1.39,.53,4.57)],'w2':[(6.40,9.60,.25,1.45)],'w3':[(18.14,21.3,.25,1.45)],'w45':[(23.05,27.56,.25,4.1)],'w6':[(26.55,27.56,5.1,8.40)],'w7':[(26.45,27.56,8.25,12.40)]}
def sec(z): return next((s for s,w in WIN.items() if z in w),z)
def rects(s): return G.Z[s]['rects']+[r for w in WIN.get(s,()) for r in WREC[w]]
def rot(v,q):
    x,y,z,w=q; a,b,c=v; t=(2*(y*c-z*b),2*(z*a-x*c),2*(x*b-y*a)); return (a+w*t[0]+y*t[2]-z*t[1],b+w*t[1]+z*t[0]-x*t[2],c+w*t[2]+x*t[1]-y*t[0])
def place(r,z):
    """a line of pieces.json -> the full record. pos = the model's own origin; or mid = [x,y,underside]: middle of its box there"""
    b=bb(r['m']); q=r.get('q'); yaw=r.get('yaw') or 0
    C=[(b[3*i],b[1+3*j],b[2+3*k]) for i in(0,1) for j in(0,1) for k in(0,1)]
    if q: C=[rot(c,q) for c in C]
    lo=[min(c[k] for c in C) for k in range(3)]; hi=[max(c[k] for c in C) for k in range(3)]
    p=[G.rot(x,y,yaw) for x,y in((lo[0],lo[1]),(hi[0],lo[1]),(hi[0],hi[1]),(lo[0],hi[1]))]
    if r.get('pos'): o=r['pos']
    else: m=r['mid']; o=[m[0]-(min(a for a,_ in p)+max(a for a,_ in p))/2,m[1]-(min(a for _,a in p)+max(a for _,a in p))/2,m[2]-lo[2]]
    return dict(z=z,m=r['m'],t=r.get('t'),row=r.get('row'),pos=tuple(o),yaw=yaw,q=q,pts=[(x+o[0],y+o[1]) for x,y in p],z0=o[2]+lo[2],z1=o[2]+hi[2],n=r.get('n',''),new=True,win=r.get('win'))
# ---------- what the plan's drawing had besides the models: thin coats, lines, letters, rails ... as own bodies per section
B=lambda x0,x1,y0,y1,z0,z1,m,n='':dict(k='box',b=[round(v,3) for v in(x0,x1,y0,y1,z0,z1)],m=m,n=n)
def _extras():
    E={s:[] for s in NAMES}; fl={'HALL':'stone'}
    for s in NAMES: E[s].append(dict(k='floor',m=G.Z[s]['floor'])); s!='HALL' and E[s].append(dict(k='ceiling',m=G.Z[s]['cm']))
    who=['ACTIVITY']*2+['WORK']*4+['RACE']*4+['ACTIVITY','CHECKOUT']+['COSTUMES']*10+['CHECKOUT']*2; assert len(who)==len(G.PAINT),(len(who),len(G.PAINT))
    for s,w in zip(who,G.PAINT): E[s].append(B(*w,'coat on the wall'))
    for t,x,y,a,h in G.SIGN: E[{'HATS & BAGS':'HATS'}.get(t,t)].append(dict(k='text',s=t,p=[x+(.01 if a>0 else -.01),y,3.80],a=a,h=h,m='brass',n='name over the opening'))
    h=E['HALL']; X0,X1=G.XH0,G.XH1
    h+=[B(12.72,15.0,G.YS,15.1,0,.002,'black','middle way')]+[B(x-.02,x+.02,G.YS,15.1,0,.004,'brass','brass line') for x in(12.72,15.0)]
    for y in G.ROWS:
        h.append(B(X0,X1,y-.12,y+.12,7.4,7.9,'col','cross beam'))
        for x in(X0,X1): h+=[B(x-.20,x+.20,y-.20,y+.20,0,.42,'marble','marble foot'),B(x-.21,x+.21,y-.21,y+.21,.42,.46,'brass','brass base line'),B(x-.20,x+.20,y-.20,y+.20,3.46,3.52,'brass','brass top line')]
    for a in((X0,X0+.02,1.95,15.1),(X1-.02,X1,1.95,15.1)): h.append(B(*a,3.6,7.9,'green','upper wall'))
    h+=[dict(k='text',s='LEONIDA',p=[13.87,15.09,5.6],a=0,h=.95,m='brass'),dict(k='text',s='OUTFITTERS',p=[13.87,15.09,4.75],a=0,h=.62,m='brass')]
    for x in(X0+1.55,X1-1.55):
        h.append(B(x-.03,x+.03,2.6,13.6,4.75,4.81,'pipe','high clothes rail')); h+=[B(x-.01,x+.01,y-.01,y+.01,4.8,7.9,'pipe') for y in(2.8,6.2,9.8,13.4)]
    E['ACTIVITY']+=[B(*a,0,.004,'line','court line') for a in((3.55,9.4,2.0,2.05),(3.55,9.4,7.1,7.15),(6.4,6.45,2.0,7.15),(9.35,9.4,2.0,7.15))]
    E['WORK'].append(dict(k='cyl',p=[7.5,9.3,3.585],r=.62,h=.01,m='dark',n='hole over the pole'))
    for k in range(3):
        for x,s in((17.95,1),(20.2,-1)): y=17.80+1.18*k; E['ROOMS'].append(B(x-.02,x+.02,y,y+(.95 if (k+s)%2 else .5),.12,2.05,'curtain','curtain'))
    E['ROOMS']+=[B(x-.015,x+.015,17.8,21.25,2.05,2.08,'brass','curtain rail') for x in(17.95,20.2)]
    c=E['COSTUMES']; (ax,ay),(bx,by)=G.BRD; c.append(B(ax,bx,ay,ay+.03,.85,2.36,'steel','back of the line-up board (mirror)'))
    c+=[B(ax+.02,bx-.02,ay-.024,ay-.02,.95+.18*k,.965+.18*k,'black2') for k in range(8)]+[B(x-.01,x+.01,ay-.01,ay+.01,2.3,3.6,'steel') for x in(ax,bx)]
    f=K+'/chain.json'
    if os.path.exists(f): E['VAULT']+=json.load(open(f))
    return E
EXTRA=_extras()
def _hall_clothes():
    H=[p for p in G.J if 'u_hang' in p['model'] and p['position'][2]>3]; random.seed(4); o=[]
    for x in(G.XH0+1.55,G.XH1-1.55):
        y=3.0
        while y<13.2:
            p=random.choice(H); z=4.75+p['position'][2]-p['box'][1][2]+.02; d=z-p['position'][2]; (a,b,c),(e,f,g)=p['box']; dx,dy=x-p['position'][0],y-p['position'][1]
            o.append(dict(z='HALL',m=p['model'],t=p.get('tintnum'),row=None,pos=(x,y,z),yaw=0,q=p['rotation_xyzw'],pts=[(a+dx,b+dy),(e+dx,b+dy),(e+dx,f+dy),(a+dx,f+dy)],z0=c+d,z1=g+d,n='high clothes rail',new=False)); y+=1.35
    return o
PLAN=[i for i in G.I if not i['m'].startswith('BOX:')]+_hall_clothes()
for i in G.I:
    if i['m'].startswith('BOX:'): EXTRA[sec(i['z'])].append(dict(k='prism',pts=[[round(a,3),round(b,3)] for a,b in i['pts']],z=[round(i['z0'],3),round(i['z1'],3)],m=i['m'][4:],n=i['n']))
# ---------- light: p place, w strength, s size of the lamp face, c colour
WARM=(1,.93,.82); GOLD=(1,.86,.68); COOL=(.92,1,.9)
_L=[((x,y,z),w,s,WARM) for x,y,z,w,s in((3,3.2,3.5,70,1.4),(6.4,5.6,3.5,80,1.4),(8.2,3.2,3.5,60,1.2),(3,10.6,3.5,75,1.4),(7,10.6,3.5,75,1.4),(3,14.6,4.4,95,1.4),(7,15.2,4.4,95,1.4),(19.9,3.2,3.5,60,1.2),(23.6,3.4,3.5,45,.8),(24.4,5.6,3.5,45,.8),(20,6.6,3.5,55,1.2),(20,10,3.5,55,1.2),(20.0,13.6,3.5,55,.8),(22.8,9.8,3.5,60,1.2),(25,9.8,3.5,50,1),(22.3,14.4,3.5,60,1.2),(25,16.6,3.5,30,.8),(13.87,1.2,3.5,60,1.4),(25.5,14.2,3.5,40,.6),(24,20,2.85,40,.8))]
_L+=[((13.87,y,7.3),230,2.4,WARM) for y in(4,7,12.6)]+[((13.87,9.5,9.2),650,1.8,(.85,.93,1))]+[((x,y,4.5),45,.8,WARM) for x in(11.1,16.7) for y in(4,7.5,11)]+[((x,y,3.3),85,.5,GOLD) for x,y in((12.6,18.6),(15.2,18.6),(13.87,17),(13.87,20.4))]+[((x,y,2.85),45,1,COOL) for x,y in((8,20),(10.4,16.8),(14,22.2),(20,22.2))]+[((x,y,2.85),30,.7,WARM) for x,y in((19.1,19.5),(19.6,16.5),(17.7,16.6))]
_W=[((x,y,3.4),34,.6,WARM) for x,y in((2.7,.9),(8,.9),(19.2,.9),(20.4,.9),(25.4,.8),(26.9,2.2),(27,6.2),(27.05,10),(27.05,11.4))]+[((x,y,3.4),40,.6,WARM) for x,y in((24.6,3.2),(26.3,3.5),(24.4,5.8))]
def where(x,y,win=False):
    if win:
        for w,R in WREC.items():
            if any(r[0]<=x<=r[1] and r[2]<=y<=r[3] for r in R): return sec(w)
    return next((s for s in NAMES if any(r[0]<=x<=r[1] and r[2]<=y<=r[3] for r in G.Z[s]['rects'])),'HALL')
LAMPS={s:[] for s in NAMES}
for g,win in((_L,0),(_W,1)):
    for p,w,s,c in g: LAMPS[where(p[0],p[1],win)].append(dict(p=list(p),w=w,s=s,c=list(c)))
def rd(s,f):
    p=f'{SECS}/{s}/{f}'
    if not os.path.exists(p): return None
    return json.load(open(p,encoding='utf-8'))
def load(me=None):
    """-> pieces, own (list of (section, body)), lamps (list of (section, lamp)), notes. A broken file of a neighbour falls back to the plan, a broken file of your own stops"""
    P=[];O=[];Lm=[];N=[]
    for s in NAMES:
        for f,dst in(('pieces.json',P),('own.json',O),('lamps.json',Lm)):
            try:
                d=rd(s,f); d=d.get('list',d) if isinstance(d,dict) else d
                if d is not None and f=='pieces.json':
                    q=[]
                    for i,r in enumerate(d):
                        if not isinstance(r,dict) or 'm' not in r: continue
                        try: q.append(place(r,s))
                        except Exception as e: raise ValueError(f'line {i} {r.get("m")}: {e!r}')
                    d=q
                    for i,r in enumerate(d): r['i']=i
            except Exception as e:
                if s==me: raise SystemExit(f'YOUR {f} IS BROKEN: {e}')
                N.append(f'{s}/{f} cannot be read ({str(e)[:80]}), plan used'); d=None
            if f=='pieces.json': P+=d if d is not None else [i for i in PLAN if sec(i['z'])==s]
            elif f=='own.json': O+=[(s,b) for b in(d if d is not None else EXTRA[s])]
            else: Lm+=[(s,b) for b in(d if d is not None else LAMPS[s])]
            if d is not None and s!=me: N.append(f'{s}: its own {f}')
    layers(P,O,Lm,N)
    return P,O,Lm,N
def layers(P,O,Lm,N):
    """on top of the sections, never inside their files: visit-3/detail/<S> (small things, only rooms named in site/layers.json) and site/lead/layer/<S> (site lead).
    remove.json: lines with m, n and mid or pos; pieces.json, own.json, lamps.json are added"""
    B=os.path.dirname(SECS); V=os.path.dirname(B); ok=[]
    if os.path.exists(B+'/layers.json'): ok=json.load(open(B+'/layers.json'))['detail']
    ok=ok+[r for r in os.environ.get('TRY_LAYERS','').split(',') if r]      # TRY_LAYERS=HALL,WORK: rooms to be tried on top without changing layers.json (site lead, lead/layercheck.sh)
    for who,root in(('detail',V+'/detail'),('lead',B+'/lead/layer')):
        for s in NAMES:
            h=f'{root}/{s}/'
            if not os.path.isdir(h) or who=='detail' and s not in ok: continue
            g=lambda f:json.load(open(h+f,encoding='utf-8')) if os.path.exists(h+f) else []
            for r in g('remove.json'):
                w=place(dict(r,yaw=0),s) if not r.get('pos') else None; c=lambda i:abs(i['pos'][0]-r['pos'][0])+abs(i['pos'][1]-r['pos'][1])+abs(i['pos'][2]-r['pos'][2]) if r.get('pos') else abs(sum(p[0] for p in i['pts'])/4-r['mid'][0])+abs(sum(p[1] for p in i['pts'])/4-r['mid'][1])+abs(i['z0']-r['mid'][2])
                q=sorted((c(i),k) for k,i in enumerate(P) if sec(i['z'])==s and i['m']==r['m'] and not i.get('layer'))
                if q and q[0][0]<.06: P.pop(q[0][1])
                else: N.append(f"LAYER {who} {s}: NOT FOUND any more, look at it: {r['m']} ({r.get('n')}) {r.get('mid') or r.get('pos')}, nearest {round(q[0][0],2) if q else '-'} m")
            n=g('pieces.json')
            for k,r in enumerate(n): P.append(dict(place(r,s),i=f'{who}{k}',layer=who))
            O+=[(s,b) for b in g('own.json')]; Lm+=[(s,b) for b in g('lamps.json')]; N.append(f'LAYER {who} {s}: {len(n)} pieces')
def dist(p,s):
    """metres from a point to the nearest outline of the section"""
    return min(math.hypot(max(r[0]-p[0],0,p[0]-r[1]),max(r[2]-p[1],0,p[1]-r[3])) for r in rects(s))
if __name__=='__main__':
    P,O,Lm,N=load(); print(len(P),'pieces',len(O),'own bodies',len(Lm),'lamps'); print('\n'.join(N))
    for s in NAMES: print(s,sum(sec(p['z'])==s for p in P),sum(a==s for a,_ in O),sum(a==s for a,_ in Lm))
