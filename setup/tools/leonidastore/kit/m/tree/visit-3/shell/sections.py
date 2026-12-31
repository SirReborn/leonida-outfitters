"""Takes the sections of the site into the store: pieces.json -> pieces, own.json -> own models with the game's materials. Format: visit-3/site/kit/HOWTO.md, who draws what: visit-3/site/CHANGES.md.
Used by make_effete.py (SECTIONS=all | HALL,WORK,...) and check_effete.py. python sections.py -> numbers only. src/site.json is the state read last (site_dump.py); lettering is baked by textbake.py (Blender) into src/text.json."""
import json,math,os,sys,subprocess,collections; sys.dont_write_bytecode=True
import numpy as np
import geo,room,stills,unfight; from plan import *
from geo import MATS,TILE,basis
HERE=os.path.dirname(os.path.abspath(__file__)); NAMES=['HALL','ACTIVITY','RACE','STOCK','WORK','VAULT','ROOMS','WESTERN','CABIN','SHOES','HATS','CHECKOUT','COSTUMES']
HOME=dict(HALL=HALL,ACTIVITY=ACT,RACE=RACE,STOCK=STOCK,WORK=WORK,VAULT=VAULT,ROOMS=ROOMS,WESTERN=WEST,CABIN=CABIN,SHOES=SHOP,HATS=SHOP,CHECKOUT=SHOP,COSTUMES=COST)
SKIP=dict(HALL={'joint of the stone floor','middle way','frame of the skylight'},COSTUMES={'edge of the portal'},WORK={'opening frame'},ROOMS={'brass frame of the opening','lining of the opening'},STOCK={'door frame'})           # the shell draws these itself, better: plates with real joints
TWICE={('VAULT','vault wall'),('VAULT','vault door, open')}      # fit.py puts both into the opening hall | vault; there they are drawn from both rooms
FLOORS={'ACTIVITY','RACE','STOCK','WORK','ROOMS','WESTERN','CABIN'}  # floors in the section's finish; the others are laid by the shell (stone plates, black marble, oak)
PICMAT={v['pic']:k for k,v in MATS.items()}; PICMAT.update({'6a7fa1edb84cbcb7':'brick2','79702f2bfaaee685':'oak'})      # these two pictures have no model with our table: next of kin, their colour kept
_r=os.environ.get('ROWS') or 'dressed'; ALLROWS={r['n'] for r in json.load(open(os.path.dirname(os.path.abspath(__file__))+'/rowplaces.json'))['rows']}|{101}; ROWS=dict(dressed=ALLROWS,pair={5,101},all={1,2,3,4,5,6,101},black={5},none=set()).get({'0':'none','1':'all'}.get(_r,_r)) if not _r.replace(',','').isdigit() or _r in('0','1') else {int(x) for x in _r.split(',')}; assert ROWS is not None,'ROWS = pair | black | none | all | numbers'      # own clothing rows (visit-3/figures/rows/rows.json, their numbers): default pair = man in black (5, D1671857) and officer (101, AD578BF4)
def ownmat(k,tile):
    """material with a picture of our own (stills.OWNPICS): shader numbers of a game material, picture and size ours -> its name"""
    m=f'own_{k}_{round(tile*100)}'
    if m not in MATS: f,b,_=stills.OWNPICS[k]; MATS[m]=dict(MATS[b],base=b,own=stills.picname(k),png=f); TILE[m]=float(tile)
    return m
MAXT=14000; lin=lambda c:(np.asarray(c,float)/255)**2.2; _mean={}
def mean(f):
    if f not in _mean:
        from PIL import Image; _mean[f]=lin(np.asarray(Image.open(f).convert('RGB'),float).reshape(-1,3)).mean(0)
    return _mean[f]
def srgb(c): return '=%02x%02x%02x'%tuple(int(round(min(1,max(0,v))**(1/2.2)*255)) for v in c)
def finish(D,s,n,note):
    """finish of the kit -> (material of the game, colour) or None = not for this way (glass, water)"""
    f=D[s]['_f'].get(n)
    if f is None: f=D['FIN'].get(n); 
    if f is None: note['no finish'][f'{s} {n}']+=1; f=dict(c=(.8,.8,.78))
    al=f.get('alpha',f.get('al',1)) or 1; gl=f.get('glow',f.get('em',0)) or 0; me=f.get('metal',f.get('m',0)) or 0; c=np.array(f['c'],float); t=f.get('tex')
    if n=='wet' and s=='ACTIVITY': g=D[s]['_f']['floorblue']; k=stills.OWNPICS['wear'][0]; return (ownmat('wear',g['scale']),srgb(mean(k)*np.array(g['c'],float)*(1-al)+c*al))      # wet footprint: the floor's own picture, darker; one cannot see through our bodies
    if al<1: return None
    if gl>0: return ('plaster',srgb(np.maximum(c/c.max()*.95,0)))
    if t and t!='None':
        b=os.path.basename(str(t)); h=b.replace('.png','')
        if b in stills.BASE and os.path.exists(stills.OWNPICS[stills.BASE[b]][0]): return (ownmat(stills.BASE[b],f.get('scale') or 1.),srgb(mean(stills.OWNPICS[stills.BASE[b]][0])*c))
        m=PICMAT.get(h); p=t if os.path.exists(str(t)) else f'@W@/m/tree/ingame/shell/tex/{h}.png'
        if m is None: note['picture not in our materials'][f'{s} {n} {b}']+=1; m='plaster'
        return (m,srgb(mean(p)*c))
    return ('metal' if me>=.3 else 'plaster',srgb(c))
class Soup:
    """triangles with corner normals, by (material, colour)"""
    def __init__(s): s.d=collections.defaultdict(list)
    def tri(s,k,P,N,Q=None): s.d[k].append((P,N,Q))      # Q = places in the picture, for bodies that carry their own
def newell(P): return sum(np.cross(P[i]-P[0],P[i+1]-P[0]) for i in range(1,len(P)-1))
def poly(o,P):
    P=[np.array(p,float) for p in P]; n=newell(P); l=np.linalg.norm(n)
    if l<1e-10: return
    n/=l
    for a,b,c in geo.ears(P,n):
        if np.linalg.norm(np.cross(P[b]-P[a],P[c]-P[a]))>2e-8: o.append(([P[a],P[b],P[c]],[n,n,n]))
def orient(F):
    """faces (index lists) of a mesh: same winding in each connected part -> [(faces, closed)]"""
    E=collections.defaultdict(list)
    for i,f in enumerate(F):
        for a,b in zip(f,f[1:]+f[:1]): E[min(a,b),max(a,b)].append((i,a<b))
    seen={}; out=[]
    for i in range(len(F)):
        if i in seen: continue
        seen[i]=False; st=[i]; part=[i]; closed=True
        while st:
            j=st.pop(); f=F[j]
            for a,b in zip(f,f[1:]+f[:1]):
                e=E[min(a,b),max(a,b)]
                if len(e)!=2: closed=False; continue
                for k,d in e:
                    if k!=j and k not in seen: seen[k]=(d==(a<b))!=seen[j]; st.append(k); part.append(k)
        out.append(([F[k][::-1] if seen[k] else F[k] for k in part],closed))
    return out
def meshbody(V,F,ang=0):
    """mesh of the kit -> triangles with normals; open sheets get both sides"""
    ix={}; W=[]; m=[]
    for p in V:
        k=tuple(round(float(x),5) for x in p)
        if k not in ix: ix[k]=len(W); W.append(np.array(p,float))
        m.append(ix[k])
    F=[[m[i] for i in f] for f in F]; F=[[a for i,a in enumerate(f) if a!=f[i-1]] for f in F]; F=[f for f in F if len(f)>2]; o=[]; un=set(); G_=[]
    for f in F:
        k=tuple(sorted(f))
        if k in un: continue                                 # the same face given twice, once for each side
        un.add(k); G_.append(f)
    for fs,closed in orient(G_):
        if closed:
            v=sum(float(np.dot(W[f[0]],np.cross(W[f[i]],W[f[i+1]]))) for f in fs for i in range(1,len(f)-1)); fs=fs if v>0 else [f[::-1] for f in fs]
        nr=[newell([W[i] for i in f]) for f in fs]; un_=[n/max(np.linalg.norm(n),1e-12) for n in nr]; at=collections.defaultdict(list); ca=math.cos(math.radians(ang)) if ang else 2
        if ang: [at[i].append(j) for j,f in enumerate(fs) for i in f]
        for j,f in enumerate(fs):
            if np.linalg.norm(nr[j])<1e-10: continue
            if ang: N=[(lambda s:s/max(np.linalg.norm(s),1e-12))(sum(nr[q] for q in at[i] if un_[q]@un_[j]>=ca-1e-6)) for i in f]
            else: N=[un_[j]]*len(f)
            P=[W[i] for i in f]
            for a,b,c in geo.ears(P,un_[j]):
                if np.linalg.norm(np.cross(P[b]-P[a],P[c]-P[a]))<2e-8: continue
                o.append(([P[a],P[b],P[c]],[N[a],N[b],N[c]]))
                if not closed: o.append(([P[a],P[c],P[b]],[-N[a],-N[c],-N[b]]))
    return o
def ring(r,k,A,B): return [(math.cos(2*math.pi*i/k),math.sin(2*math.pi*i/k)) for i in range(k)]
def tube(P,r,k=8):
    P=[np.array(p,float) for p in P]; P=[p for i,p in enumerate(P) if i==0 or np.linalg.norm(p-P[i-1])>1e-5]; o=[]
    if len(P)<2: return o
    T=[(P[i+1]-P[i])/np.linalg.norm(P[i+1]-P[i]) for i in range(len(P)-1)]; u=np.cross(T[0],(0,0,1.) if abs(T[0][2])<.9 else (1.,0,0)); u/=np.linalg.norm(u); R=[]
    for i,p in enumerate(P):
        a,b=T[max(i-1,0)],T[min(i,len(T)-1)]; t=a+b; t=t/max(np.linalg.norm(t),1e-9) if np.linalg.norm(t)>.3 else b; u=u-t*(u@t); u/=np.linalg.norm(u); w=np.cross(t,u); s=1/max(.5,abs(t@b)); R.append([(p+(u*c+w*q)*r*(s if 0<i<len(P)-1 else 1),u*c+w*q) for c,q in ring(r,k,0,0)])
    for A,B in zip(R,R[1:]):
        for i in range(k): (a,na),(b,nb),(c,nc),(d,nd)=A[i],A[(i+1)%k],B[(i+1)%k],B[i]; o+=[([a,b,c],[na,nb,nc]),([a,c,d],[na,nc,nd])]
    for C,sg,t in((R[0],-1,T[0]),(R[-1],1,T[-1])): poly(o,[p for p,_ in C][::sg])
    return o
def cyl(b):
    p=np.array(b['p'],float); r,h=b['r'],b['h']; ax='xyz'.index(b.get('axis','z')); e=np.zeros(3); e[ax]=1; k=32 if r>.15 else 20 if r>.04 else 12; u=np.roll(e,1); w=np.cross(e,u); o=[]; Q=[u*c+w*s for c,s in ring(r,k,0,0)]; lo,hi=p-e*h/2,p+e*h/2
    for i in range(k): a,c=Q[i],Q[(i+1)%k]; o+=[([lo+a*r,lo+c*r,hi+c*r],[a,c,c]),([lo+a*r,hi+c*r,hi+a*r],[a,c,a])]
    poly(o,[hi+q*r for q in Q]); poly(o,[lo+q*r for q in Q][::-1]); return o
def ball(p,r):
    n,m=(8,5) if r>.03 else (6,4) if r>.012 else (4,2); o=[]; g=[[np.array((math.sin(a)*math.cos(q),math.sin(a)*math.sin(q),math.cos(a))) for q in (2*math.pi*j/n for j in range(n))] for a in (math.pi*i/m for i in range(m+1))]; p=np.array(p,float)
    for i in range(m):
        for j in range(n):
            a,b,c,d=g[i][j],g[i+1][j],g[i+1][(j+1)%n],g[i][(j+1)%n]
            if i<m-1: o.append(([p+a*r,p+b*r,p+c*r],[a,b,c]))
            if i>0: o.append(([p+a*r,p+c*r,p+d*r],[a,c,d]))
    return o
TXT=None
def body(b,note):
    global TXT
    k=b['k']; o=[]
    if k=='box':
        x0,x1,y0,y1,z0,z1=b['b']; x0,x1=sorted((x0,x1)); y0,y1=sorted((y0,y1)); z0,z1=sorted((z0,z1)); L=[]
        for ax,(a0,a1) in enumerate(((x0,x1),(y0,y1),(z0,z1))): L.append(a1-a0)
        F=[[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],[(x1,y1,z0),(x0,y1,z0),(x0,y1,z1),(x1,y1,z1)],[(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)],[(x0,y1,z0),(x0,y0,z0),(x0,y0,z1),(x0,y1,z1)],[(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],[(x0,y1,z0),(x1,y1,z0),(x1,y0,z0),(x0,y0,z0)]]
        [poly(o,f) for f in F]
    elif k=='prism':
        P=[tuple(map(float,p)) for p in b['pts']]; z0,z1=b['z']; a=sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(P,P[1:]+P[:1])); P=P if a>0 else P[::-1]
        poly(o,[(x,y,z1) for x,y in P]); poly(o,[(x,y,z0) for x,y in P][::-1]); [poly(o,[(*p,z0),(*q,z0),(*q,z1),(*p,z1)]) for p,q in zip(P,P[1:]+P[:1])]
    elif k=='mesh' and b.get('one'): [poly(o,[b['v'][i] for i in f]) for f in b['f']]      # front only, wound to the reader: letters of the house signs, their back lies on the plate
    elif k=='mesh': o=meshbody(b['v'],[list(f) for f in b['f']],b.get('smooth') or 0)
    elif k=='cyl': o=cyl(b)
    elif k=='line': o=tube(b['p'],b['r'],8 if b['r']>.012 else 6 if b['r']>.006 else 4)
    elif k=='balls': o=[t for p in b['p'] for t in ball(p,b['r'])]
    elif k=='text':
        if TXT is None: TXT=json.load(open(HERE+'/src/text.json')) if os.path.exists(HERE+'/src/text.json') else {}
        t=TXT.get(json.dumps(b,sort_keys=True))
        if t is None: note['lettering not baked'][b['s']]+=1; return o
        V=[np.array(v,float) for v in t['v']]
        for f in t['f']:
            P=[V[i] for i in f]; n=np.cross(P[1]-P[0],P[2]-P[0]); l=np.linalg.norm(n)
            if l>2e-8: o.append((P,[n/l]*3))
    else: note['kind not known'][k]+=1
    return o
def refresh():
    pass      # src/site.json is ours and comes finished with the kit
def data():
    D=json.load(open(HERE+'/src/site.json'))
    for s in NAMES: D[s]['_f']={b['name']:b for b in D[s]['own'] if b['k']=='finish'}
    return D
def wanted(s): return [] if s in('','none') else list(NAMES) if s=='all' else [x for x in NAMES if x in s.split(',')]
def spot(G,p,home):
    c=G.at(p); r=int(G.vol[c]) if c else 0
    return r if 0<r<100 else home
def spot2(G,lo,hi,home):
    """a body leaves its home room only when it lies in another one altogether"""
    a,b=np.minimum(lo+.01,(lo+hi)/2),np.maximum(hi-.01,(lo+hi)/2); R={int(G.vol[c]) if (c:=G.at((x,y,z))) else 0 for x in(a[0],b[0]) for y in(a[1],b[1]) for z in(a[2],b[2])}-{0}
    return R.pop() if len(R)==1 and home not in R and min(R)<100 else home
STANDIN=dict(diver='650266DE',sun_wrap='08BE74F1',fir_pole='E1F09982',wrk_jack='1D572141',nur_carry='3DA450EC',off_belt='515C8EE0',white_belt='3238814B',jmp_dunk='529B2079')      # site/FIGURES.md
NOCOL=('receipt','flag','marble inlay','curtain','cobweb','rope','chain','paint','stripe','line','strip','carpet','rug','lamp','bulb')
MORE=[('SHOES',(18.34,18.72,4.30,9.24,0,3.0)),('SHOES',(18.72,19.00,8.40,8.84,0,3.0)),('HATS',(18.14,22.885,1.34,1.77,0,3.6)),('HATS',(21.00,21.12,.25,1.45,0,3.6)),('CHECKOUT',(26.07,26.44,8.22,12.24,0,2.6)),('CHECKOUT',(22.30,22.90,7.41,8.80,0,.95)),('STOCK',(14.84,14.94,21.64,22.76,2.22,2.95)),      # asked for in site/orders
      ('ACTIVITY',(1.94,2.11,1.54,5.56,0,.5)),('ACTIVITY',(3.69,3.86,1.54,5.56,0,.5)),('ACTIVITY',(2.11,3.69,1.54,1.71,0,.5)),('ACTIVITY',(2.11,3.69,5.39,5.56,0,.5)),                                            # wall of the pool
      ('HATS',(22.57,22.89,4.40,7.24,0,2.6)),('WESTERN',(22.09,23.98,12.43,12.91,0,.9)),('WESTERN',(20.68,23.36,17.20,17.57,0,1.8)),('WESTERN',(20.64,21.10,15.94,17.16,0,.41)),('WESTERN',(25.14,25.59,13.52,14.01,0,.9)),
      ('WESTERN',(20.47,20.75,14.99,15.31,0,3.6)),('WESTERN',(20.43,20.79,12.21,12.70,0,3.6)),('WESTERN',(21.90,22.16,12.21,12.46,0,3.6)),('WESTERN',(20.79,21.90,12.25,12.39,0,1.26)),('CABIN',(23.36,23.50,17.60,17.80,0,2.7)),('CABIN',(25.50,25.64,17.60,17.80,0,2.7)),
      ('COSTUMES',(23.082,26.28,5.95,7.168,0,.28)),('COSTUMES',(23.082,26.95,1.30,1.345,0,1.15)),('COSTUMES',(26.412,26.78,1.615,4.735,0,3.6))]      # stage, panel under the try-on mirror, mask wall
def solids(L,G):
    """plain collision boxes of the furniture the sections draw themselves: every straight body one can run into (x0,x1,y0,y1,z0,z1,room)"""
    S=data(); B=[]
    for s in L:
        for b in S[s]['own']:
            n=(b.get('n') or '').lower()
            if b['k'] not in('box','cyl','prism') or 'only for the picture' in n or n in SKIP.get(s,()) or any(w in n.split() for w in NOCOL): continue
            if b['k']=='box': q=b['b']; q=[*sorted(q[:2]),*sorted(q[2:4]),*sorted(q[4:6])]
            elif b['k']=='cyl':
                if b.get('axis','z')!='z': continue
                x,y,z=b['p']; r,h=b['r']*.92,b['h']; q=[x-r,x+r,y-r,y+r,z-h/2,z+h/2]
            else:
                P=np.array(b['pts'],float); q=[P[:,0].min(),P[:,0].max(),P[:,1].min(),P[:,1].max(),*b['z']]; a=abs(sum(p[0]*r[1]-r[0]*p[1] for p,r in zip(P.tolist(),P.tolist()[1:]+P.tolist()[:1])))/2
                if a<.8*(q[1]-q[0])*(q[3]-q[2]): continue
            dx,dy,dz=q[1]-q[0],q[3]-q[2],q[5]-q[4]
            if q[4]>1.6 or q[5]<.12 or min(dx,dy)<.03 or max(dx,dy)<.10 or max(dx,dy)*dz<.03: continue
            B.append((s,tuple(float(v) for v in q)))
        F=[(np.array(b['v'],float).min(0),np.array(b['v'],float).max(0)) for b in S[s]['own'] if b['k']=='mesh' and b.get('n')=='cabin front with an arch']; A=[(np.array(b['v'],float).min(0),np.array(b['v'],float).max(0)) for b in S[s]['own'] if b['k']=='mesh' and b.get('n')=='brass lining of the arch']
        for (a,c) in F:                                                                             # a front with an arch = two posts and the piece over the arch
            for (p,q) in A:
                if abs(p[0]-a[0])<.05 and a[1]<p[1] and q[1]<c[1]: B+=[(s,(a[0],c[0],a[1],p[1],0,2.95)),(s,(a[0],c[0],q[1],c[1],0,2.95)),(s,(a[0],c[0],p[1],q[1],float(q[2]),2.95))]
    B+=[m for m in MORE if m[0] in L]; o=[]
    B+=[(s,(p[0]-.17,p[0]+.17,p[1]-.15,p[1]+.15,max(0,p[2]-1.0),p[2]+.76)) for s,k,p in FIGS if s in L and p[2]<1.5 and k!='rid_ride']      # still figures have no body of their own; the rider sits on the solid bike
    for i,(s,q) in enumerate(B):
        if any(i!=j and all(q[2*k]>=r[2*k]-.012 and q[2*k+1]<=r[2*k+1]+.012 for k in range(3)) and (q!=r or j<i) for j,(_,r) in enumerate(B)): continue      # lies in another one
        q=tuple(float(v) for v in q); c=[(q[0]+q[1])/2,(q[2]+q[3])/2,min(max((q[4]+q[5])/2,.05),2.5)]; g=G.at(c)
        if g is None or G.room[g]==0: continue                                                       # a coat on a wall
        o.append((*q,spot(G,c,HOME[s])))
    return o
PLAIN=[('ROOMS',(19.68,17.0,2.62),(36.,2.6)),('ROOMS',(19.075,18.4,2.62),(36.,2.6)),('ROOMS',(19.075,20.2,2.62),(36.,2.6)),('ROOMS',(19.075,21.9,2.62),(36.,2.6)),('ROOMS',(19.075,22.05,2.35),(80.,3.)),('VAULT',(11.694,15.8,1.162),(5.,.8)),('VAULT',(11.694,16.1,1.162),(5.,.8)),('VAULT',(16.046,15.8,1.162),(5.,.8)),('VAULT',(16.046,16.1,1.162),(5.,.8))]      # ROOMS/lamps.json: light line under the ceiling (4), green end wall (1); strength beside the ceiling spots' 128 / 5 m and the wall lamps' 16 / 3 m
FIGS={}      # still figures placed: (section, name, place) -> parts
def ownrows():
    """our own rows of visit-3/figures/rows with the place they are for"""
    AT={1:(4.02,3.78,2.70),2:(1.81,.93,1.04),3:(2.44,3.85,1.07),4:(25.11,.80,1.16),5:(24.62,15.30,1.02),6:(19.87,.85,1.18),101:(4.7536,12.1187,1.0164)}      # site/FIGURES.md A
    return [dict(model=r['model'],who=r['who'],pos=AT[r['n']],row=r['row']) for r in json.load(open(stills.V3+'/figures/rows/out/own_rows.json',encoding='utf-8')) if int(r['n']) in ROWS and int(r['n']) in AT]
ASSTILL={'AD578BF4':(101,'off_belt')}      # our row -> (its number, the still figure that stands there when the row is off)
WORN={5:('WESTERN','hat of black hat')}      # loose pieces a row wears itself
PLACE={('STOCK','prop_am_door_int_hsb_bathroom_01a'):dict(yaw=90,door=True),      # the toilet door works: shut, hinge in the north, free to both sides
       ('STOCK','prop_am_mopbucket_01a'):dict(pos=(13.35,22.65,0.)),('STOCK','prop_am_mop_01a'):dict(pos=(12.92,22.814,0.))}      # stood in its swing: now outside, beside it on the back wall
def dressed(S,note):
    """rowplaces.json (merge/round6_rows.py): the figure of that place goes, the mannequin the game dresses from our row comes, loose things its outfit brings itself go too"""
    J=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/rowplaces.json')); on=[r for r in J['rows'] if r['n'] in ROWS]
    for r in on:
        if r.get('new'):      # a figure where none stood: on a plate of its own (merge/round13_figures.py)
            x,y,z=r['pos']; T=lambda m,z,a,b,**k:dict(dict(m=m,pos=[x,y,z],yaw=r['yaw'],q=None,t=None,row=None,n=r['name'],win=None,mid=[x,y,(a+b)/2],z0=a,z1=b,box=None),**k)
            S[r['sec']]['pieces']+=[T('gmt_mannequin_base_01a',0.,0.,.013,t=0,n=r['name']+' plate'),T(r['model'],z,.013,1.9,row=r['row'])]; note['mannequin in an outfit of ours, new place'][r['sec']]+=1; continue
        P=S[r['sec']]['pieces']; old=[p for p in P if p['n'] in r['out'] and math.dist(p['pos'],r['at'])<.05]; assert old,r['who']; q=old[0]; gone=[p for p in P if p['n'] in r['drop']]; assert {p['n'] for p in gone}==set(r['drop']),r['who']
        ids={id(p) for p in old+gone}; P[:]=[p for p in P if id(p) not in ids]; P.append(dict(q,m=r['model'],pos=r['pos'],yaw=r['yaw'],q=None,t=None,row=r['row'],n=r['name'],box=None)); note['mannequin in an outfit of ours'][r['sec']]+=1
    if len(on)>5:
        for s in S:
            if s!='FIN':
                for p in S[s]['pieces']:
                    if p['n'] in J['move']: d=np.array(J['move'][p['n']])-p['pos']; p['pos']=J['move'][p['n']]; p['mid']=[float(v) for v in np.array(p['mid'])+d]
def take(L,G,fresh=True):
    """L = sections taken -> pieces, {key: Room} of the shell and the own bodies, {key: room number} of the own ones, notes"""
    note=collections.defaultdict(collections.Counter)
    if not L: D,_,_=room.build(); return [],D,{},{}
    if fresh: refresh()
    S=data(); dressed(S,note); FL={}; Z={}; SHELLKEY=set()
    for s in L:
        for b in S[s]['own']:
            if b['k']=='floor' and s in FLOORS: f=finish(S,s,b['m'],note); FL[HOME[s]]=(*f,0)
    D,_,_=room.build(tuple(L),FL); PL=[]; ST=stills.load(); FIGS.clear(); OR=ownrows() if ROWS else []
    for s in L:
        for p in S[s]['pieces']:
            if 'only for the picture' in p['n']: note['only for the picture'][s]+=1; continue
            if any(WORN.get(n)==(s,p['n']) for n in ROWS): note['worn by the own row, loose piece left out'][f"{s} {p['n']}"]+=1; continue
            if (s,p['n']) in TWICE: note['stands in its opening already (fit.py)'][s]+=1; continue
            w=str(p.get('row') or ''); k=w.rsplit('/',1)[-1] if '/' in w else ASSTILL[w][1] if w in ASSTILL and ASSTILL[w][0] not in ROWS else None; L_=[]
            if k: L_=stills.figure(ST,k)                                                                  # a mannequin in clothes of ours -> the parts of the still figure, same origin and yaw
            elif p['m'].startswith('lo_'): L_=[ST[p['m']]] if p['m'] in ST else []
            if L_:
                for r in L_:
                    PL.append(dict(model=r['file'],pos=tuple(round(float(v),4) for v in p['pos']),yaw=p['yaw'],list=spot(G,p['mid'],HOME[s]),sec=s,why=p['n'],own=1,still=r['name'],**(dict(q0=p['q']) if p.get('q') else {})))
                    if r['figure']: FIGS[s,r['figure'],tuple(p['pos'])]=FIGS.get((s,r['figure'],tuple(p['pos'])),0)+1
                note['still models placed'][s]+=len(L_); continue
            if p['m'].startswith('lo_'): note['still model missing by name'][f"{s} {p['m']}"]+=1; continue
            d=dict(model=p['m'],pos=tuple(round(float(v),4) for v in p['pos']),yaw=p['yaw'],list=spot(G,p['mid'],HOME[s]),sec=s,why=p['n'])
            if p.get('q'): d['q0']=p['q']
            if p.get('t'): d['tint']=int(p['t'])
            if 'no reflection' in p['n']: d['noglass']=1      # a mirror nobody can see into gets no mirror opening
            d.update(PLACE.get((s,p['m']),{}))
            if p.get('row'):
                w=str(p['row']); hx=len(w)==8 and all(c in '0123456789ABCDEFabcdef' for c in w)
                o_=next((r for r in OR if r['model']==p['m'] and math.dist(r['pos'],p['pos'])<.25),None)
                if o_: w=o_['row']; hx=True; note['own clothing row'][f"{s} {o_['who']} {w}"]+=1
                if not hx: k=w.rsplit('/',1)[-1]; w=STANDIN.get(k); note['figure with an own dress: stand-in row until its model is made' if w else 'figure without a stand-in, left out'][f'{s} {k} {w}']+=1
                if not w: continue
                d['row']=w
            PL.append(d)
    for s,p,w in PLAIN:                                                                               # lights of a section without a lamp model: they hang on the nearest ceiling lamp of that section
        if s not in L: continue
        q=min((q for q in PL if q['sec']==s and ('ceiling_recessed' in q['model'] or s=='VAULT' and 'track_04_head' in q['model'])),key=lambda q:math.dist(q['pos'],p)); q.setdefault('more',[]).append(dict(p=p,i=w[0],r=w[1],rgb=(255,226,186))); note['plain lights without a lamp model'][s]+=1
    ROOT={}; BODS=[]
    for s in L:
        for b in S[s]['own']:
            if b['k'] in('finish','floor','ceiling','noceiling'): continue
            n=b.get('n') or ''
            if 'only for the picture' in n or n in SKIP.get(s,()): note['left to the shell or only for the picture'][s]+=1; continue
            f=finish(S,s,b.get('m','white'),note)
            if n=='water' and s=='ACTIVITY': continue            # water.py
            if f is None: note['glass or water, not in yet'][f'{s} {n or b.get("m")}']+=1; continue
            T=body(b,note)
            if not T: continue
            pu=None
            if b.get('pic') in stills.PICS:                                                               # its plain picture: four corners in order, or a place for every corner
                k_=stills.PICS[b['pic']]; c_=np.array((S[s]['_f'].get(b['m']) or S['FIN'].get(b['m']) or dict(c=(1,1,1)))['c'],float); f=(ownmat(k_,1.),srgb(mean(b['pic'])*c_)); pu={tuple(round(float(x),5) for x in p):q for p,q in zip(b['v'],b.get('uv') or ((0,0),(1,0),(1,1),(0,1)))}
            A=np.array([t[0] for t in T]).reshape(-1,3); lo,hi=A.min(0),A.max(0); up=0
            if hi[2]<.0065 and hi[2]-lo[2]<.0045 and lo[2]>-.01: up=.003                                      # paint on the floor: a little higher, or it flickers from afar
            keep=s=='HALL' and lo[2]>3.55 or 'niche' in n                                                    # upper walls of the hall with their arches stand IN the shell's wall
            BODS.append(dict(T=[([p+np.array((0,0,up)) for p in P],N,[pu[tuple(round(float(x),5) for x in p)] for p in P] if pu else None) for P,N in T],key=f,s=s,name=f'{s} {n}',r=spot2(G,lo,hi,HOME[s]),keep=keep))
    SH=[(np.array([[p.p[i] for i in t] for t,c in zip(p.t,[p.c[t[0]] for t in p.t]) if c==h],float),(m,h)) for R in D.values() for m,p in R.parts.items() for h in sorted(set(p.c)) if p.t]
    log,left=unfight.grow(BODS,SH); note['unfight: bodies grown towards the eye'][f'{len({q[2] for q in log})} bodies, {len(log)} places, left {left}']+=1; UNFIGHT[:]=log
    WHO[:]=[(b['name'],b['key'][0],*[[round(float(v),4) for v in q] for q in(X.min(0),X.max(0))]) for b in BODS for X in[np.array([p for P,_,_ in b['T'] for p in P])]]      # who lies where: names for fights.py
    for b in BODS:
        s,f,K=b['s'],b['key'],ROOT.setdefault((b['s'],b['r']),Soup())
        for P,N,Q in b['T']:
            if b['keep']: K.tri(f,P,N,Q); continue
            c=(P[0]+P[1]+P[2])/3; q=[c*.5+p*.5+N[0]*.004 for p in P]+[c+N[0]*.004]+[c*.03+p*.97+N[0]*.004 for p in P]+[(P[k-1]+P[k])*.485+c*.03+N[0]*.004 for k in range(3)]      # corners and edges too: the top of a foot round a pillar has its middle in the pillar, but its rim is seen
            if all((g:=G.at(x)) is None or (G.room[g]==0 and int(G.tag[g]) not in(4,5)) for x in q) and k_flat(P): note['triangles hidden in the walls'][s]+=1; continue
            K.tri(f,P,N,Q)
    LISTS={}
    for (s,r),K in ROOT.items():
        ms=sorted({k[0] for k in K.d}); bins=[]                                                       # at most 4 materials, 16 colours, MAXT triangles a model
        for m in ms:
            for k in sorted((k for k in K.d if k[0]==m),key=lambda k:-len(K.d[k])):
                T=K.d[k]
                for a in range(0,len(T),MAXT):
                    t=T[a:a+MAXT]
                    for q in bins:
                        if (m in q['m'] or len(q['m'])<4) and (k in q['c'] or len(q['c'])<15) and q['n']+len(t)<=MAXT: break
                    else: q=dict(m=set(),c=set(),n=0,t=[]); bins.append(q)
                    q['m'].add(m); q['c'].add(k); q['n']+=len(t); q['t'].append((k,t))
        for i,q in enumerate(bins):
            code=f"o_{s[:5].lower()}{'' if r==HOME[s] else r}_{i+1}"; R=geo.Room(code); LISTS[code]=r; D[code]=R
            for (m,h),T in q['t']:
                pt=R.part(m); ix=pt.__dict__.setdefault('ix',{})
                for P,N,Q in T:
                    n=np.cross(P[1]-P[0],P[2]-P[0]); l_=np.linalg.norm(n)
                    if l_<4e-7: continue
                    n=n/l_; N=[q if q@n>.25 else n for q in N]; a=int(np.argmax(abs(n))); ax=np.zeros(3); ax[a]=math.copysign(1,n[a]); U,V=basis(ax) if a<2 else (np.array((0,-ax[2],0.)),np.array((1.,0,0))); t=[]      # picture directions as the site kit draws them (Blender's box way): level faces have x upwards
                   
                    for i_,(p,nn) in enumerate(zip(P,N)):
                        uv=(float(p@U)/TILE[m],-float(p@V)/TILE[m]) if Q is None else (float(Q[i_][0]),1-float(Q[i_][1])); key=(*np.round(p,5),*np.round(nn,3),round(uv[0],4),round(uv[1],4),h)
                        if key not in ix: ix[key]=len(pt.p); pt.p.append(tuple(map(float,p))); pt.n.append(tuple(map(float,nn))); pt.uv.append(uv); pt.c.append(h)
                        t.append(ix[key])
                    if len(set(t))==3: pt.t.append(tuple(t))
    return PL,D,LISTS,{k:dict(v) for k,v in note.items()}
def k_flat(P): return True
UNFIGHT=[]; WHO=[]
if __name__=='__main__':
    G=room.grid(); L=wanted(sys.argv[1] if len(sys.argv)>1 else 'all'); PL,D,LI,note=take(L,G); print(len(PL),'pieces')
    for k,r in LI.items(): print(k,NAME[r],{m:(len(p.p),len(p.t)) for m,p in D[k].parts.items()},len({c for p in D[k].parts.values() for c in p.c}),'colours')
    for k,v in note.items(): print(k,v)
