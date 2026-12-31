"""Second light plan: the QUALITY of the light (12-26), for the merged store. Runs after lightplan.py on the same piece list. Off again: LIGHTS2=old. Strength per room and kind: lightfactors.py.
Layers, each with a source one can see: globes = soft fill, spots = floor, heads = goods, washers = the name wall, strips = tubes. Shadows only where one looks at them (goods, figures, floor of the hall);
a light without a shadow is held back by a cutting plane at the wall behind it: cut = (normal into the room, distance to the wall, softness), as 303 stock lamps have it."""
import math
from lightplan import SPOT,WARM,NEUTRAL,rot,quat,aim
from lightfactors import factor
AMBER=(255,167,87); DAYRGB=(207,224,255); HEAD='prop_am_light_track_04_head'; RAIL='prop_am_light_track_04'; ORB='prop_am_light_pendant_orb_03a'; STAGE='prop_am_light_stage_02a'
E_,W_,N_,S_=(1,0,0),(-1,0,0),(0,1,0),(0,-1,0)      # light goes to east, west, north, south of the plane
def qmul(a,b): X,Y,Z,W=a; x,y,z,w=b; return (W*x+X*w+Y*z-Z*y,W*y-X*z+Y*w+Z*x,W*z+X*y-Y*x+Z*w,W*w-X*x-Y*y-Z*z)
def fill(p,i,r,rgb=WARM,cut=None,d=0): return dict(kind='point',k='fill',p=p,i=i,r=r,rgb=rgb,shadow=False,**(dict(cut=(cut,round(d,3),.1)) if cut else {}))
def tube(p,along,length,i,r,back=None,d=.03): return dict(kind='tube',k='strip',p=p,tan=along,len=length,i=i,r=r,rgb=WARM,shadow=False,**(dict(cut=(back,d,.02)) if back else {}))
STRIPS=[  # the strips that hang in the shelves already (own.json, 'light strips'): section, runs along, place across, from, to, heights, light goes to
 ('SHOES','y',18.66,4.356,9.184,(1.286,1.616,1.946,2.266,2.566),E_),
 ('HATS','y',22.615,4.456,7.184,(1.68,2.1,2.56),W_),
 ('HATS','x',1.70,18.526,19.914,(.826,1.186,1.546,1.906,2.246,2.566),N_),      # caps, in the built-in wall
 ('HATS','x',1.70,21.176,22.829,(1.982,2.562),N_),                             # bags, in the built-in wall
 ('CHECKOUT','y',26.14,8.258,12.198,(1.304,1.724,2.144,2.564),W_),
 ('CHECKOUT','y',22.36,7.476,8.724,(.464,.879),W_)]
# ceiling spots of the shop room: section, x, y, shadow, wall that is cut
SHOP=[('HATS',19.1,2.75,0,(E_,.95)),('HATS',20.4,3.75,1,None),('HATS',22.0,3.95,0,(W_,.95)),('HATS',20.8,5.3,1,None),('HATS',20.8,7.1,0,None),('CHECKOUT',23.0,8.5,1,None),('CHECKOUT',24.5,8.7,0,(N_,1.3)),('CHECKOUT',22.9,10.3,1,None),('SHOES',20.6,8.9,0,None),('SHOES',19.1,10.4,0,(E_,.95)),('SHOES',20.6,10.8,1,None),('SHOES',19.6,12.4,1,None),('SHOES',19.6,14.1,1,None)]
def apply(PL):
    done=dict(globes=0,washers=0,strips=0,spots=0); vb=any(p.get('sec')=='COSTUMES' and p['model']==STAGE and abs(p['pos'][0]-25.11)<.03 and 1<p['pos'][1]<4.5 for p in PL)      # costume room B
    first=lambda s,m:next(p for p in PL if p.get('sec')==s and p['model'].startswith(m)); near=lambda p,z:(p['pos'][0],p['pos'][1],round(p['pos'][2]-z,3))
    def more(p,*L): p.setdefault('more',[]).extend(L)
    def flat(p,cut=None,d=0): p['noshadow']=1; cut and p.update(cut=(cut,round(d,3),.1))
    def add(model,sec,room,pos,q,why,light,kind): PL.append(dict(model=model,pos=pos,yaw=0,quat=q,list=room,sec=sec,why=why+', light plan 2',light=light,kind=kind)); return PL[-1]
    PL[:]=[p for p in PL if not(p.get('sec') in('HATS','CHECKOUT','SHOES') and p.get('why','').startswith('ceiling spot, light plan of'))]      # an even grid takes their place
    # ---- hall
    for p in PL:
        s,m=p.get('sec'),p['model']; x,y,z=p['pos']
        if 'sign_exit' in m: flat(p,*((S_,.2) if s=='HALL' and y>14 else ()))
        if s=='HALL' and m==SPOT and z>7: p['light']=dict(i=360,r=11,cone=(15,55),rgb=WARM)
        if s=='HALL' and m==SPOT and z<4: p['light']=dict(i=100,r=5,cone=(15,58),rgb=WARM); 12<x<16 or flat(p,E_ if x<13 else W_,1.4)
        if m==ORB and s=='HALL': a=x<13.87; c,d=(E_,x-9.6) if a else (W_,18.14-x); p['light']=dict(i=64,r=3,rgb=WARM); flat(p,c,d); more(p,fill(near(p,.62),88,9,cut=c,d=d)); done['globes']+=1
        if m==ORB and s!='HALL': p['light']=dict(i=40,r=3,rgb=WARM); flat(p,S_,12.4-y); more(p,fill(near(p,.62),13,4,cut=S_,d=12.4-y)); done['globes']+=1
        if s=='HALL' and 'sconce_picture' in m and y<14: p['light']=dict(i=60,r=3,rgb=WARM,cone=(60,88)); flat(p,E_ if x<13 else W_,.33)
    # the name wall: rails on the side of the last beam that looks at it (y 12.07), heads turned a quarter: their own 31 degrees point at the middle of LEONIDA, 3 m away, no scallop on the wall and next to no shadow behind the letters
    a=math.sin(math.pi/4); best=max(((a,0.,0.,a),(-a,0.,0.,a)),key=lambda q:rot(q,(0,0,-1))[1]); face=best if rot(best,(0,-.52,-.85))[2]<0 else qmul(best,(0.,0.,1.,0.))
    for x in(11.60,13.87,16.14): add(RAIL,'HALL',1,(x,12.075,7.60),face,'rail for the name wall',None,'wash')
    for x in(10.92,12.10,13.28,14.46,15.64,16.82): flat(add(HEAD,'HALL',1,(x,12.09,7.60),face,'washer of the name wall',dict(i=75,r=9,cone=(25,48),rgb=WARM),'wash'),S_,3.0); done['washers']+=1
    # the house signs (site/lead/signs.py A|B|C|now): light behind the marble plate, or picture lamps over the name; the washers step back so that one sees it. No shadow
    import signlight; sk=signlight.kind()
    for p in PL:
        if p.get('kind')=='wash' and p.get('light'): p['light']['i']*=signlight.WASH.get(sk,1.)
        if p.get('why')=='brass lamp over the name': p['light']=dict(i=signlight.PIC,r=3,rgb=WARM,cone=(60,88)); flat(p); p['kind']='sign'
    o=first('HALL',ORB)
    for q_,t_,l_,i_,r_,n_,d_,s_ in signlight.TUBES.get(sk,()): u=tube(q_,t_,l_,i_,r_,n_,d_); u.update(k='sign',cut=(n_,d_,s_)); more(o,u); done['strips']+=1
    for x in(9.95,17.79):      # the strips on the cornices glow already and lit nothing
        for y in(5.2,11.8): more(o,tube((x,y,7.47),N_,6.4,9,2.2)); done['strips']+=1
    for x in(11.62,16.12): more(o,tube((x,9.46,7.98),N_,9.2,6,2.6)); done['strips']+=1      # in the shaft of the big skylight: at night a soft frame and no black hole; by day the sky is far stronger
    # ---- shop room: soft and even first, then the heads on the shelves, wider; strips light the shelves from inside
    for p in PL:
        if p['model']==HEAD and p.get('sec') in('HATS','SHOES','CHECKOUT'): p['light']=dict(i=48,r=5,cone=(25,62),rgb=WARM)
    for s,x,y,sh,c in SHOP:
        p=add(SPOT,s,12,(x,y,3.596),quat(0),'ceiling spot',dict(i=108,r=6,cone=(15,62),rgb=WARM),'spot'); done['spots']+=1; sh or flat(p,*(c or ()))
    for s,ax,c,u,v,H,b in STRIPS:
        for z in H: m=(u+v)/2; more(first(s,HEAD),tube((c,m,z-.01) if ax=='y' else (m,c,z-.01),N_ if ax=='y' else E_,round(v-u,2),12,.9,back=b)); done['strips']+=1
    for p in PL:
        s,m=p.get('sec'),p['model']; x,y,z=p['pos']
        # ---- swim and work: neutral white; western and cabin: amber; a soft point under each hanging lamp
        if s=='ACTIVITY' and 'highbay' in m: p['light']=dict(i=115,r=9,glow=350,rgb=NEUTRAL,cone=(30,72)); more(p,fill(near(p,.78),32,5,NEUTRAL,W_ if x>6 else S_,9.4-x if x>6 else 7.4-y)); done['globes']+=1
        if s=='WORK' and 'pendant_barn' in m: p['light']=dict(i=105,r=6,rgb=NEUTRAL,glow=56,cone=(45,76)); more(p,fill(near(p,.50),24,5,NEUTRAL,W_ if x>8 else N_ if y<10 else S_,9.4-x if x>8 else y-7.55 if y<10 else 12.85-y)); done['globes']+=1
        if s=='CABIN' and 'pendant_barn' in m: p['light']=dict(i=100,r=6,rgb=AMBER,cone=(45,76)); more(p,fill(near(p,.50),18,4,AMBER)); done['globes']+=1
        if s=='WESTERN' and 'hanging_lantern' in m:
            one=y<13; p['light']=dict(i=40 if one else 100,r=4 if one else 6,rgb=AMBER)
            if one: flat(p,N_,.1)
        if s=='ROOMS' and 'sconce_shield' in m: flat(p)
        if s=='ROOMS':
            for q in p.get('more',[]): 'kind' in q or q.update(kind='point',k='fill',shadow=False)
        # ---- costumes: theatre, soft edges
        if s=='COSTUMES' and m==STAGE and abs(x-25.11)<.03 and 1<y<4.5: aim(p,(26.75,y,1.75),i=120,r=6,cone=(15,40),rgb=WARM)      # masks. The try-on mirror and its ten bulbs beside them get no lamp of their own
        if s=='COSTUMES' and m==STAGE and vb and 4.6<y<5.2 and x<26.5: aim(p,(25.11,6.44,1.35),i=330,r=6,cone=(12,34),rgb=WARM)
        if s=='COSTUMES' and m==STAGE and vb and x>27.2 and z>1.5: aim(p,(27.05,2.655,1.5) if y<4.5 else (27.06,5.9,1.4),i=190,r=5,cone=(25,55),rgb=WARM)
        if m==STAGE and z<1: flat(p)      # footlights
    if vb:
        for x,y in((24.2,3.0),(24.2,4.3),(26.0,5.6)): flat(add(SPOT,'COSTUMES',10,(x,y,3.596),quat(0),'ceiling spot',dict(i=24,r=5,cone=(15,62),rgb=WARM),'spot'),E_ if x<25 else None,1.1)
    # ---- no burnt spot beside a lamp, its reach kept (12-26, the user's wish). Stock does it with the cutting plane too: int_clt_1 ends its hanging globe (point, 250) .67 over the lamp so the ceiling stays dark, int_clt_7 leans the plane. Here:
    # turn = the plane faces away from the near wall or ceiling; lean = it also leans down, so the wall starts to be lit about as far below the lamp as the lamp stands from it. n = multiplier of the strength. spot3.py checks
    D_=(0,0,-1); lean=lambda c:(c[0]*.8,c[1]*.8,-.6)
    def soft(p,n=1.,cut=None,d=.02,s=.1): p['soft']=n; cut and p.update(cut=(cut,d,s))
    for p in PL:
        s,m=p.get('sec'),p['model']; x,y,z=p['pos']
        if s=='COSTUMES' and m==STAGE and z>1.5 and x>27.2: soft(p,.75,W_,.05,.02)                    # over the masked hero and the blue suit: not on the head of the window beside them
        if z>1.5 and y<.7 and (m==STAGE or m==SPOT) and s in('COSTUMES','ACTIVITY','HATS'): soft(p,1,N_,.05,.02)      # south windows, the same
        if z<1 and m==STAGE and p.get('why')=='footlight, light plan of 12-26': p['light']['cone']=(10,62); soft(p,(.32 if y<4 else .5) if x>27.2 else .65,W_ if x>27.2 else N_,.03,.02)      # footlights: not on the frame behind them
        if s=='ACTIVITY' and m==SPOT and y<.7: p['soft']=.9
        if s=='RACE' and 'fluoro' in m: soft(p,.6,lean(S_) if y>16 else None)
        if s=='STOCK' and 'fluoro' in m: soft(p,.45,lean(N_) if x>15 else None)
        if s=='HALL' and 'sconce_picture' in m and y<14: p.pop('noshadow',0); p['light']['i']=34; soft(p,1,lean(E_ if x<13 else W_))
        if s=='VAULT' and 'sconce_picture' in m: soft(p,.55,lean(S_))
        if s=='VAULT' and 'under_cabinet' in m: soft(p,.35,lean(E_ if x<13 else W_))
        if s=='ROOMS' and 'sconce_shield' in m: soft(p,.4)
        if s=='ROOMS' and m==SPOT and abs(z-2.946)<.01 and not 18.5<x<20.3: soft(p,.6)
        if s=='WESTERN' and 'sconce_barn' in m: soft(p,.5)
        if s=='WESTERN' and 'hanging_lantern' in m: soft(p,1,D_,.12) if y>13 else soft(p,.3)          # under the wagon wheel, which else is burnt from below
        if s=='CABIN' and 'lantern' in m and z<1.5: soft(p,.2); more(p,fill((x,y-.5,z+.35),16,4,AMBER))      # one lamp in two: a weak flame at the wall, the rest half a metre into the room
        if s=='WORK' and 'pendant_barn' in m and 8.7<x<9.1: soft(p,.8,lean(W_))
        if 'mirror_vanity' in m: soft(p,.5,S_,.1)
        if m==ORB and s!='HALL':
            p['light']['i']=6
            for q in p['more']: q['i']=20
        if s=='ROOMS':
            for q in p.get('more',[]): q['p']=[q['p'][0],q['p'][1],min(q['p'][2],2.0)]; q['i']*=.8; abs(q['p'][0]-19.68)<.01 and q.update(cut=(W_,.74,.1))
    # ---- by day (DAY, sky.py): under each bay of the skylight one soft, cool lamp without a shadow, 6 to 19 h only, as stock's few day lamps (hours 0FFFC0). Its cone ends at the hall's own walls, so nothing shines into the rooms beside. Insurance: weak against a real sky
    import sky
    if sky.DAY=='1':
        for x,y,_ in sky.AT_: more(o,dict(kind='spot',k='day',p=(x,y,7.9),dir=(0.,0.,-1.),i=900,r=11,cone=(8.,28.),src=.3,rgb=DAYRGB,shadow=False,hours=0x0FFFC0)); done['day']=done.get('day',0)+1
    # ---- kind of every lamp, for lightfactors.py
    for p in PL:
        s,m=p.get('sec'),p['model']; win=p.get('why','').startswith(('window spot','footlight')) or s=='COSTUMES' and m==STAGE and (p['pos'][1]<.9 or p['pos'][0]>27.2)
        k=p.pop('kind',None) or ('window' if win else 'stage' if m==STAGE else 'head' if '_head' in m else 'spot' if m==SPOT else 'lamp'); p['fac']=factor(s,k)*p.pop('soft',1.)
        for q in p.get('more',[]): q['i']=round(q['i']*factor(s,q.get('k','lamp')),3)
    return done
