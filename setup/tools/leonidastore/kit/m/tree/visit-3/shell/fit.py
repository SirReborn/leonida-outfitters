"""What stands in the empty store: glass, doors, vault door, glass brick screens, and the small things of a real shop (zones.json, fittings) put exactly on their wall or ceiling.
places(G) -> [dict(model,pos,yaw,list=room number or opening name,why, door=True for a working leaf)]. Switches from outside:
MAINDOOR = open (two working leaves standing open, default) | work (the game's working leaves, closed)      GARAGE = open (rolled up, own slats) | work (the game's roller door, shut, default; stands in plan.py)"""
import json,math,os,sys; sys.dont_write_bytecode=True
from plan import *
from boxes import box
MAINDOOR=os.environ.get('MAINDOOR') or 'open'; assert MAINDOOR in('open','work') and GARAGE in('open','work')
ZN=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../effete-plan/zones.json'),encoding='utf-8'))
def turn(v,yaw): a=math.radians(yaw); c,s=math.cos(a),math.sin(a); return (v[0]*c-v[1]*s,v[0]*s+v[1]*c,v[2])
LEAF={'staff door':'mint_door_36a_1m1_sr_l','side door':'mint_door_40a_1m1_xx_b','goods door':'mint_door_40a_1m_xx_b','back door':'mint_door_40a_1m_xx_b'}
# AJAR (leaves placed open) stands in plan.py now, because the flag of the opening follows it
def leafs(o,name=None):
    """the game's frame and its working leaf or leaves in the middle of a door opening"""
    n,a,b,ax,pl,u0,u1,z0,z1,fl=o; c=(u0+u1)/2; two=u1-u0>1.6; at=lambda u:(pl,c+u,0) if ax==0 else (c+u,pl,0); y=90 if ax==0 else 0
    L=[dict(model='mint_doorframe_2m_01a' if two else 'mint_doorframe_1m1_01a',pos=at(0),yaw=y,list=n)]
    if two: L+=[dict(model=LEAF[n],pos=at(-1.0),yaw=y,list=n,door=True),dict(model=LEAF[n],pos=at(1.0),yaw=y+180,list=n,door=True)]
    else: L.append(dict(model=LEAF[n],pos=at(-.55),yaw=y+AJAR.get(n,0),list=n,door=True,**({'tint':22} if n=='side door' else {})))         # 22 = barn red (site, change 14)
    return L
COAT={STOCK:.0145}      # paint of the section on the bare wall: things hang on the paint, not in it
MOVE={}      # own places for things of the list that find no wall (the site lead has taken mine into zones.json)
HIGH={}      # own heights: all in zones.json now
def places(G):
    P=[]; add=lambda m,pos,yaw,l,**k:P.append(dict(model=m,pos=tuple(round(float(v),4) for v in pos),yaw=yaw,list=l,**k))
    # glass: the game breaks these panes; two over each window, behind the building's own bars
    for n,a,b,r in WS: [add('glass_frag_bk04_apt_1m2_2m95',((a+b)/2+s*.6,.133,0),0,'window '+n[1]) for s in(-1,1)]
    for n,a,b,r in WE: [add('glass_frag_bk04_apt_1m2_2m95',(27.614,(a+b)/2+s*.6,0),90,'window '+n[1]) for s in(-1,1)]
    for x in(12.364,12.712,15.040,15.388): add('glass_frag_bk04_apt_m35_2m2',(x,.133,.06),0,'main door')
    for x in(12.715,13.8735,15.032): add('glass_frag_bk04_apt_1m15_m7',(x,.133,2.215),0,'main door')
    # main door
    if MAINDOOR=='open': add('prop_am_shopfront_01a_door_l',(12.945,.16,0),82,'main door',door=True); add('prop_am_shopfront_01a_door_r',(14.805,.16,0),-82,'main door',door=True)      # working leaves standing open. Their opening has flag 0, so it is always drawn. NEVER fixed: a door that cannot move is a locked door for the game (walk.py)
    else: add('prop_am_shopfront_01a_door_l',(12.88,.133,0),0,'main door',door=True); add('prop_am_shopfront_01a_door_r',(14.87,.133,0),0,'main door',door=True)
    add('prop_am_electricbox_22a',(.993,12.64,1.76),-90,'garage'); add('prop_am_electricbox_17a',(.993,12.64,.92),-90,'garage')      # meter and fuse box of the store, conduit in room.py
    if GARAGE=='work': add('prop_am_door_roller_02a_3m5x3mxm5',(1.30,(GAR[0]+GAR[1])/2,0),90,'garage',door=True)
    for o in OPEN:
        if o[0] in('staff door','goods door','back door','side door'): P.extend(dict(d,pos=tuple(round(float(v),4) for v in d['pos'])) for d in leafs(o))
    # vault door: plate over the wall, leaf standing open to the right
    add('mint_door_vault_02a_2m5_r',(13.87,15.30,0),0,'vault'); add('mint_door_vault_02b_2m5_r',(15.07,15.00,0),0,'vault')
    # glass brick screens between hall and the left sections, three rows, the last one runs into the beam
    for y,l in((6.70,'hall-activity'),(9.20,'hall-work')): [add('mint_wall_glass_bricks_01a',(9.54,y,-.03+1.207*k),90,l) for k in range(3)]
    # small things
    NUM={'HALL':HALL,'ACTIVITY':ACT,'WORK':WORK,'RACE':RACE,'STOCK':STOCK,'VAULT':VAULT,'ROOMS':ROOMS,'WESTERN':WEST,'CABIN':CABIN,'COSTUMES':COST,'SHOES':SHOP,'HATS':SHOP,'CHECKOUT':SHOP}; bad=[]
    for f in ZN['fittings']:
        m,(x,y,z),yaw=f['model'],f['pos'],f['yaw']; k=(f['room'],m,round(x,2)); z=HIGH.get(k,z); x,y,yaw=MOVE.get(k,(x,y,yaw)); lo,hi=box(m); r=NUM.get(f['room'])
        if 'rob_alarm' in m: continue                       # hangs under the counter: goes with the counter of CHECKOUT
        if r is None: add(m,(x,.126,z),yaw,'main door',why=f['fitting']); continue
        if r==WEST and z>3.76: add(m,(x,y,z),yaw,r,why=f['fitting'],on='ceiling'); continue          # hangs from the sloping roof boards
        if hi[2]<=.001 and lo[2]<0 or 'ceiling' in m or 'sprinkler' in m or 'smoke' in m or 'cctv_camera' in m:
            for dx,dy in((0,0),(0,.35),(0,-.35),(.35,0),(-.35,0),(0,.7),(0,-.7)):         # not into a beam: a little aside
                c=G.at((x+dx,y+dy,z-.05)); ok=c is not None and G.room[c]==r and all((q:=G.at((x+dx+e,y+dy+g,z+.02))) is None or G.room[q]==0 for e in(-.12,.12) for g in(-.12,.12)) and all((q:=G.at((x+dx+e,y+dy+g,z-.05))) is not None and G.room[q]==r for e in(-.12,.12) for g in(-.12,.12))
                if ok: add(m,(x+dx,y+dy,z),yaw,r,why=f['fitting'],on='ceiling'); break
            else: bad.append((k,'no ceiling'))
        elif z<=.05 and lo[2]>-.05 and hi[1]>.03: add(m,(x,y,0),yaw,r,why=f['fitting'],on='floor')
        else:
            d=turn((0,1,0),yaw); h=z+.05; hit=None
            for i in range(0,61):
                c=G.at((x+d[0]*i*.01,y+d[1]*i*.01,h)); 
                if c is None or G.room[c]==0:
                    ax=0 if abs(d[0])>.5 else 1; hit=min(G.X[ax],key=lambda v:abs(v-((x,y)[ax]+d[ax]*i*.01))); break
            if hit is None: bad.append((k,'no wall')); continue
            p=[x,y]; p[ax]=hit-d[ax]*(hi[1]+.001+COAT.get(r,0)+f.get('out',0))      # out = thickness of the section's own panel there (audit of round 10)
            add(m,(*p,z-lo[2]),yaw,r,why=f['fitting'],on='wall')
    assert not bad,bad
    return P
SPOT,TUBE='prop_am_light_ceiling_recessed_02a','prop_am_light_utility_fluoro_01b'; WARM,CLEAR=(255,232,205),(255,244,230)
LAMP=dict(HALL=[('prop_am_light_highbay_04a',x,y,0) for x in(11.3,16.44) for y in(4.7,9.0,13.35)]+[(SPOT,x,1.1,0) for x in(11.0,13.87,16.7)],
 ACTIVITY=[(SPOT,x,y,0) for x in(2.8,5.5,8.2) for y in(.95,3.4,6.0)],WORK=[(SPOT,x,y,0) for x in(2.7,5.5,9.0) for y in(8.8,11.2)],RACE=[(TUBE,x,15.2,90) for x in(2.5,4.45,6.55,8.55)],
 STOCK=[(TUBE,7.5,20.2,90),(TUBE,9.8,20.2,90),(TUBE,10.4,16.6,90),(TUBE,12.7,22.2,0),(TUBE,15.2,22.2,0)],VAULT=[(SPOT,x,y,0) for x in(12.5,15.3) for y in(16.9,18.6,20.3)],
 ROOMS=[(SPOT,x,y,0) for x,y in((17.3,18.6),(17.3,20.4),(19.1,18.6),(19.1,20.4),(20.9,18.6),(20.9,20.4),(19.1,22.0),(17.3,22.0),(20.9,22.0),(19.67,16.5),(17.8,16.7))],WESTERN=[('prop_am_light_pendant_barn_01b',x,y,0,3.61) for x,y in((21.0,13.8),(22.75,13.6),(22.75,16.3),(24.5,13.6),(24.5,16.3))],
 CABIN=[('prop_am_light_pendant_barn_01b',23.2,19.9,0),('prop_am_light_pendant_barn_01b',25.0,19.9,0)],SHOES=[(SPOT,x,y,0) for x,y in((19.7,5.9),(19.7,8.3),(19.7,10.7),(19.4,13.6))],HATS=[(SPOT,x,y,0) for x in(19.5,21.6) for y in(1.05,3.2)],
 CHECKOUT=[(SPOT,x,y,0) for x in(22.6,25.2) for y in(8.6,10.9)]+[(SPOT,22.1,5.9,0),(SPOT,27.05,10.0,0),(SPOT,27.05,11.5,0)],COSTUMES=[(SPOT,x,y,0) for x in(24.3,26.5) for y in(1.05,3.6,6.1)]+[(SPOT,27.05,7.7,0)])
POWER={'prop_am_light_highbay_04a':(2600,13),SPOT:(420,8),TUBE:(420,8),'prop_am_light_pendant_barn_01b':(200,7)}      # strength and reach: BELIEVED, to be judged in the game
def lamps(G,without=()):
    """plain lamps for every section that brings none of its own (names of the site: HALL, ACTIVITY ...)"""
    o=[]; T=[(p['pos'],p) for p in places(G) if p.get('on')=='ceiling']
    for s,l in LAMP.items():
        if s in without: continue
        for m,x,y,yaw,*zz in l:
            c=G.at((x,y,1.5)); r=int(G.room[c]); assert r,(s,m,x,y); k=c[2]
            while G.room[c[0],c[1],k]==r: k+=1
            for d in(0,.3,-.3,.6): 
                if all(abs(q[0]-x-d)+abs(q[1]-y)>.28 for q,_ in T): break
            assert int(G.vol[c[0],c[1],k]) in(0,r) or G.vol[c[0],c[1],k]!=r,(s,x,y); o.append(dict(model=m,pos=(x+d,y,zz[0] if zz else round(G.X[2][k],4)),yaw=yaw,list=r,on='ceiling',why='plain lamp',sec=s,light=POWER[m],rgb=CLEAR if m==TUBE else WARM))
    return o
if __name__=='__main__':
    import room; G=room.grid(); P=places(G); print([(q['sec'],q['pos']) for q in lamps(G) if q['pos'][2] not in(3.6,7.9,2.95,3.4,4.5,3.2)]); import collections; print(len(P),'pieces',len({p['model'] for p in P}),'models'); print(collections.Counter(str(p['list']) for p in P))
