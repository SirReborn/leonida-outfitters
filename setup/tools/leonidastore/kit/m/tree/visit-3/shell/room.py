"""The store's shell at EFFETE: build() -> {key: Room} with all faces per room and material (numbers of rooms and holes: plan.py, helpers: geo.py).
Colours: '=rrggbb' = this colour in the end (the picture's own mean is divided out), '*rrggbb' = the picture multiplied by it."""
import math,sys; sys.dont_write_bytecode=True
from geo import *
from plan import *
WH,CREAM,GRN,GRN2,BRASS='=ebe7dc','=f3efe5','=2f5548','=386253','=e0bf80'; GRNH='=385c4f'; COL='=ecebe7'
TURQ,TURQT,BLUE,WORKF='=4fb4b9','=8fd3d2','=557a94','=8b98a2'
STEEL,STEEL2,BLACK,RED,ROSE,ROSEF='=6d7278','=8b9096','=1f1f22','=86392d','=dcb7ab','=9c6f69'
YEL,STW,GREY,DARK='=e2d3a0','=e6e3da','=9a9c98','=3a3c40'
RBLK,ORAN,CONC='=2a2a2c','=d9772c','=b9b7b2'
BFL,BWL,BCL,TRM='*ffe2c0','*ffd9ad','*e6c49a','*ffffff'
LINER=dict(HALL=0)
CLOCKF=(10.265,17.475,4.235,6.905)      # field of the hall clock (x0,x1,z0,z1 in the wall y 1.95): the plaster is left out there, the ground of the field lies 4 cm deeper (HALL/own.json)
WAYS=FREE[next(i for i,b in enumerate(FREE) if b[:3]==(ACT,7.75,9.15)):]
inb=lambda p,b,m=1e-6:b[0]-m<=p[0]<=b[1]+m and b[2]-m<=p[1]<=b[3]+m and (len(p)<3 or len(b)<6 or b[4]-m<=p[2]<=b[5]+m)
def grid(solid=True): return Grid(FREE,SOLID if solid else [],zs=ZL)
def paint(G,T=()):
    """finish of each face of the grid. T = sections whose own bodies stand in the store: what they draw themselves is left out (site/CHANGES.md)"""
    def tag(c,ax,sg): d=list(c); d[ax]-=sg; return int(G.tag[tuple(d)]) if 0<=d[ax]<G.tag.shape[ax] else 0
    def key(r,o,ax,sg,c,pl):
        if o: return None                                    # another room or the street: an opening
        p=G.mid(c); t=tag(c,ax,sg); z=p[2]; fl,ce=ax==2 and sg>0,ax==2 and sg<0
        for b,f in HIDE:
            if inb(p,b): return ('marble','*ffffff',0) if f and fl and r==HALL else ('con',CONC,0) if f and fl else None
        way=any(b[0]==r and inb(p,b[1:]) for b in WAYS)
        if r==HALL:
            if 'HALL' in T and ax==1 and t==0 and p[2]<HTOP and (z>3.6 or (z>3.10 and pl>15 and p[0]>11.3)): return ('plaster',GRNH,0)      # HALL brings the long upper walls with the arches; the two short ones are ours, in its green
            if 'HALL' in T and t==4:
                d=list(c); d[ax]-=sg; m=G.mid(tuple(d))
                if m[1]<2.08 or WELL[0]-.11<m[0]<WELL[1]+.11 and WELL[2]-.11<m[1]<WELL[3]+.11 and not any(abs(m[1]-y)<.12 for y in CY): return ('plaster',COL,0)      # beam at the front wall and frame of the skylight: ours, they fit CITY's hole (HALL drew them for an older one)
            if 'HALL' in T and z>3.6 and not(ce and pl==HTOP) and z<HTOP: return None
            if fl: return None if p[1]<15.1 and z<1 else ('plaster',GRN,0) if z>3.6 else ('marble','*ffffff',0)
            if z>HTOP: return None if ce and pl==WELL[4] else ('plaster',CREAM,0)          # the shaft is open at the top: the skylight
            if ce: return ('plaster',GRN2 if t==4 else CREAM,0)
            if t==3: return ('plaster',CREAM,0)
            if z>ZB1: return ('plaster',GRN2 if t==4 else GRN,0)
            return ('plaster',WH,0)
        if r==ACT:
            if fl: return ('sport',TURQ,0)
            if ce: return ('panel',WH,0) if pl>4.5 else ('plaster',WH,0)
            return ('tilew',TURQT,0) if z<2.2 and not way and t==0 and pl!=9.6 and not(ax==0 and p[0]>9) else ('plaster',WH,0)
        if r==WORK:
            if fl: return ('vinyl',WORKF,0)
            if 'WORK' in T and ce and 3.5<pl<3.7: return None
            if ce: return ('panel',WH,0) if 3.5<pl<3.7 else ('plaster',WH,0)
            if z>3.6: return ('plaster',WH,0)
            return ('plaster',BLUE if z<1.5 and not way and p[0]>1.3699 else WH,0)      # the reveal of the back door is white like its trim
        if r==RACE:
            if fl: return ('con',CONC,0)
            if t==5 and 'RACE' in T: return None
            if ce or z>4.5 or way or t==5: return ('conwall',CONC,0)
            m='brick2' if ax==1 and pl==17.6 else 'conwall'; return (m,RBLK if z<1.10 else ORAN if z<1.16 else ('*f4f1ec' if m=='brick2' else CONC),0)
        if r==STOCK:
            if fl: return ('vinyl',GREY,0)
            if ce: return ('panel',WH,0) if pl>2.9 else ('plaster',STW,0)
            return ('plaster',STW,0) if way else ('brick',YEL if z<1.2 else STW,0)
        if r==VAULT:
            if fl: return None if p[1]>15.59 else ('marble','*ffffff',0)
            if ce: return ('plaster',BLACK,0)
            return ('metal',STEEL,0)
        if r==ROOMS:
            if fl: return ('carpet',ROSEF,0)
            return ('plaster',CREAM if ce else ROSE if not way else WH,0)
        if r==WEST:
            if fl: return ('boards',BFL,0)
            if z>3.75 or ce and pl>5: return None          # the roof is drawn below
            return ('boards',BWL,0) if not way else ('trim',TRM,0)
        if r==CABIN: return ('boards',BFL if fl else BCL if ce else BWL,0) if not way or fl else ('trim',TRM,0)
        if r==COST:
            if fl: return None if p[0]>23.05 else ('marble','*ffffff',0)
            return ('plaster',BLACK if ce and pl>3.5 else RED,0)
        if r==DISP: return ('oak','*ffffff',0) if fl else ('plaster',CREAM if ce else '=4d7f9c',0)
        if r==SHOP:
            if fl: return ('oak','*ffffff',0)
            if ax==0 and pl==26.45: return ('plaster',GRN,0)
            return ('plaster',CREAM if ce else WH,0)
        if r in(PB,PS): return None if ax==0 and min(abs(pl-PORCH['back'][0]),abs(pl-PORCH['side'][1]))<1e-4 else ('con',CONC,0) if fl else ('conwall',CONC,0)      # the mouths to the street are open
    return key
def floors(key,FL):
    """FL = {room: finish} floors in the finish a section names"""
    def k(r,o,ax,sg,c,pl):
        f=key(r,o,ax,sg,c,pl); return FL[r] if f and r in FL and ax==2 and sg>0 and pl<.06 else f
    return k
def key_of(r): return {PB:'porch_back',PS:'porch_side'}.get(r) or NAME[r]
# the building grazes the reveal of the side door: our faces there come 2.5 mm in front of it (room, axis, plane, new plane). Its wall 1 mm before our front wall is taken out of its own model (city/model_cut.py)
OFFHOUSE=[('porch_side',1,16.12,16.1225),('porch_side',1,17.22,17.2165),('porch_side',2,2.04,2.0375)]
def offhouse(D):
    for k,R in D.items():
        for key,ax,a,b in OFFHOUSE:
            if key!=k: continue
            for q in R.parts.values(): q.p=[tuple(b if i==ax and abs(v-a)<2e-5 else v for i,v in enumerate(p)) for p in q.p]
# real frames round the ways through walls: name -> key of the model, axis across the wall, faces of the wall there, from, to, height, width of the casing, depth before the wall, lining, finish, brass edge, plinth
MARB,EDGE=('marble','*ffffff'),('metal',BRASS)
FRAMES={'hats-costumes':('door_cost',0,22.9,23.05,2.1,4.25,2.7,.075,.035,.030,MARB,EDGE,1),'activity-work':('door_acwo',1,7.4,7.565,7.75,9.15,2.6,.07,.030,.020,('metal','=3a3c40'),None,0),'work-race':('door_wora',1,12.605,12.77,1.9,4.1,2.6,.07,.030,.020,('metal','=3a3c40'),None,0),
        'shoes-rooms':('door_room',1,15.1,15.25,19.05,20.35,2.5,.045,.055,.020,('metal',BRASS),None,0),'toilet':('stock',0,14.84,14.94,21.62,22.76,2.22,.06,.020,.008,('plaster','=f3f1ea'),None,0)}
def doorframes(D):
    """each frame = one closed body: jambs and head go right through the wall, stand before it on both sides and line the way, so no wall face and no lining share a plane; sill of the same stone where the floor changes"""
    for n,(k,ax,p0,p1,u0,u1,z1,w,d,t,m,e,pl) in FRAMES.items():
        q=D.setdefault(k,Room(k)); a,b=p0-d,p1+d
        def bx(m_,x0,x1,y0,y1,z0,z_,skip='',**kw): q.box(*m_,*((x0,x1,y0,y1) if ax==0 else (y0,y1,x0,x1)),z0,z_,skip=skip,**kw)      # x across the wall, y along it
        for y0,y1 in((u0-w,u0+t),(u1-t,u1+w)): bx(m,a,b,y0,y1,0,z1-t,skip='tb',off=(round(y0,1),.3))
        bx(m,a,b,u0-w,u1+w,z1-t,z1+w)
        if e:                                                    # brass angle on the inner edge, brass bead on the outer one, both sides; sill between brass strips
            for s,f in((-1,a),(1,b)):
                g=lambda i,o:(f-i,f+o) if s>0 else (f-o,f+i)
                for y0,y1 in((u0+t-.014,u0+t+.004),(u1-t-.004,u1-t+.014)): bx(e,*g(.014,.006),y0,y1,0,z1-t+.014,skip='b')
                bx(e,*g(.014,.006),u0+t-.014,u1-t+.014,z1-t-.004,z1-t+.014)
                for y0,y1 in((u0-w-.004,u0-w+.010),(u1+w-.010,u1+w+.004)): bx(e,*g(.012,.005),y0,y1,0,z1+w+.004,skip='b')
                bx(e,*g(.012,.005),u0-w-.004,u1+w+.004,z1+w-.010,z1+w+.004)
            bx(m,a,b,u0+t,u1-t,-.01,.006,skip='b'); bx(e,a-.004,a+.012,u0+t,u1-t,-.01,.008,skip='b'); bx(e,b-.012,b+.004,u0+t,u1-t,-.01,.008,skip='b')
        if pl:
            for y0,y1 in((u0-w-.014,u0+t+.012),(u1-t-.012,u1+w+.014)): bx(m,a-.014,b+.014,y0,y1,0,.16,skip='b',off=(.15,.62+round(y0,1)))
def build(T=(),FL={}):
    """T = sections whose own bodies come in"""
    G=grid(); no=lambda s:s in T; D={k:Room(k) for k in [*NAME.values(),'porch_back','porch_side','porch_garage']}
    for (m,h,rot),r,ax,sg,pl,a0,a1,b0,b1 in G.faces(G.room,floors(paint(G,T),FL)):
        x0,x1,z0,z1=CLOCKF; R4=[(a0,a1,b0,b1)]
        if 'HALL' in T and r==HALL and ax==1 and sg>0 and abs(pl-1.95)<1e-4 and a0<x1 and a1>x0 and b0<z1 and b1>z0: u0,u1,w0,w1=max(a0,x0),min(a1,x1),max(b0,z0),min(b1,z1); R4=[q for q in((a0,a1,b0,w0),(a0,a1,w1,b1),(a0,u0,w0,w1),(u1,a1,w0,w1)) if q[1]-q[0]>1e-6 and q[3]-q[2]>1e-6]
        for q in R4: D[key_of(r)].rect(m,h,ax,sg,pl,*q,rot=rot)
    clad=lambda p,q:any(inb(q,c) for c in CLAD) or any(inb(p,b[1:5]) for b in WAYS); line=lambda r,z=.06,skip=clad:G.outline(r,z,skip)
    R=lambda r:D[NAME[r]]
    # ------------------------------------------------ hall
    h=R(HALL); yl=even(.25,15.1,1.06)
    slabs(h,'marble','*ffffff','marble','=0d0d0e',[12.74,13.87,15.00],even(.25,15.1,1.13),0,seed=3,rot='r')
    for a,b,s in((9.63,12.70,5),(15.04,18.11,9)): slabs(h,'stone2','*f6f2ea','stone2','=6f6a62',even(a,b,1.03),yl,0,seed=s,rot='r')
    for a,b in((9.6,9.63),(12.70,12.74),(15.00,15.04),(18.11,18.14)): h.rect('metal',BRASS,2,1,0,a,b,.25,15.1)
    SK=[(.020,0),(.020,.105),(.012,.12),(0,.12)]
    def skirt(R_,l): sweep(R_,'marble','*ffffff',l,[(.020,0),(.020,.12),(0,.12)]); sweep(R_,'metal',BRASS,l,[(0,.12),(.024,.12),(.024,.13),(0,.13)])       # calm rooms: black marble, brass line
    no('HALL') or skirt(h,line(HALL))
    CAP=[('metal',BRASS,.012,3.385,3.41),('marble','*ffffff',.066,3.455,3.565),('metal',BRASS,.034,3.41,3.455),('metal',BRASS,.076,3.565,3.6)]
    for x0,x1,y0,y1 in () if no('HALL') else CLAD:                                  # marble foot, brass base, rim and neck line
        c,l=.012,.010; X0,X1,Y0,Y1=x0-c,x1+c,y0-c,y1+c; rnd=random.Random(int(x0*100+y0*7))
        for k in 'snew': h.box('marble','*ffffff',X0,X1,Y0,Y1,0,.42,skip=''.join(q for q in 'snewtb' if q!=k),off=(rnd.random(),rnd.random()))
        h.box('metal',BRASS,X0-l,X1+l,Y0-l,Y1+l,.42,.46)
        for m_,c_,o,a,b in CAP: h.box(m_,c_,X0-o,X1+o,Y0-o,Y1+o,a,b,skip='t' if b==3.6 else '')      # capital: closed up to the ceiling, wide enough to swallow the small cornice (.07)
    for y0,y1 in((4.63,6.77),(7.13,9.27)):                    # brass posts and foot of the glass brick screens
        for a,b in((y0,y0+.065),(y1-.065,y1)): h.box('metal',BRASS,9.52,9.69,a,b,0,ZB0,skip='tb')
        h.box('metal',BRASS,9.52,9.69,y0+.065,y1-.065,0,.10,skip='bsn')
    if not no('HALL'):
        fr=lambda ax,sg,pl,a,b,z0,z1:frame(h,'plaster',GRN2,ax,sg,pl,a,b,z0,z1,.055,.020)
        for y in(3.20,5.70,8.20,10.70,13.45): fr(0,1,U0,y-.80,y+.80,4.45,6.95); fr(0,-1,U1,y-.80,y+.80,4.45,6.95)
        for a,b in((10.35,12.25),(12.65,15.09),(15.49,17.39)): fr(1,-1,15.1,a,b,4.45,6.95); fr(1,1,1.95,a,b,4.45,6.95)
        up=G.outline(HALL,7.0); sweep(h,'marble','*ffffff',up,[(0,3.6),(.05,3.6),(.05,3.86),(0,3.86)]); sweep(h,'metal',BRASS,up,[(0,3.86),(.062,3.86),(.062,3.885),(0,3.885)])
        sweep(h,'plaster',GRN2,up,[(0,7.12),(.03,7.12),(.035,7.18),(.09,7.32),(.11,7.32),(.11,7.40),(0,7.40)]); sweep(h,'metal',BRASS,up,[(0,7.095),(.012,7.095),(.012,7.12),(0,7.12)])
        x0,x1,y0,y1,zt=WELL; e=.012                               # brass edge round the skylight's shaft
        for q in((x0,x1,y0,y0+e,'s'),(x0,x1,y1-e,y1,'n'),(x0,x0+e,y0+e,y1-e,'wsn'),(x1-e,x1,y0+e,y1-e,'esn')): h.box('metal',BRASS,*q[:4],7.4,7.43,skip=q[4])
    frame(h,'metal',BRASS,1,1,.25,MAIN[0],MAIN[1],0,MAIN[2],.06,.022,'lrt'); 
    # ------------------------------------------------ wall trims: skirting, frames round openings, both sides
    TR={ACT:('plaster',WH),WORK:('plaster',DARK),RACE:('conwall',RBLK),STOCK:('plaster',GREY),VAULT:('metal',BRASS),ROOMS:('metal',BRASS),WEST:('trim',TRM),CABIN:('trim',TRM),COST:('metal',BRASS),DISP:('plaster',WH),SHOP:('plaster',CREAM),HALL:('plaster',CREAM)}
    SKC={WORK:('plaster',DARK),RACE:('conwall',RBLK),STOCK:('plaster','=6d6e6b'),ACT:('tilew',TURQT),COST:('metal','=1f1f22'),WEST:('trim',TRM),CABIN:('trim',TRM),DISP:('plaster',WH)}; SEC={ACT:'ACTIVITY',WORK:'WORK',RACE:'RACE',VAULT:'VAULT',ROOMS:'ROOMS',WEST:'WESTERN',COST:'COSTUMES'}
    for r in(ACT,WORK,RACE,STOCK,VAULT,ROOMS,WEST,CABIN,COST,DISP,SHOP):
        if no(SEC.get(r)): continue
        skirt(R(r),line(r)) if r in(VAULT,ROOMS,SHOP) else sweep(R(r),*SKC[r],line(r),SK)
    for n,a,b,ax,pl,u0,u1,z0,z1,fl in OPEN:
        if ax==2 or n.startswith(('hall-','vault','main','shoes-western')) or T and n in FRAMES: continue
        s=side((n,a,b,ax,pl,u0,u1,z0,z1,fl)); win=n.startswith('window')
        for r,sg in((a,-s),(b,s)):
            if not r or no(SEC.get(r)) and fl!=DOOR and not win: continue
            P={('activity-work',ACT):7.4,('activity-work',WORK):7.55,('work-race',WORK):12.62,('work-race',RACE):12.77,('goods door',RACE):17.6,('goods door',STOCK):17.75,('staff door',HALL):15.1,('staff door',STOCK):15.25,('shoes-rooms',SHOP):15.1,('shoes-rooms',ROOMS):15.25,
               ('service door',ROOMS):21.3,('service door',STOCK):21.45,('hats-costumes',SHOP):22.9,('hats-costumes',COST):23.05,('western-cabin',WEST):17.6,('western-cabin',CABIN):17.75,('garage',RACE):1.37,('back door',WORK):1.37,('side door',WEST):26.4}.get((n,r)) or (.25 if ax==1 else 27.56)
            m,c=TR[r]; c={DARK:WH,GREY:'=c9c7bd'}.get(c,c) if r in(WORK,STOCK) else c
            if win:
                frame(R(r),m,c,ax,sg,P,u0,u1,z0,z1,.06,.022,'lrt',inner=False); lo=min(P,P+sg*.05),max(P,P+sg*.05)       # low sill board under the glass
                R(r).box(m,c,*((*lo,u0-.06,u1+.06) if ax==0 else (u0-.06,u1+.06,*lo)),0,z0+.012,skip='b')
            else: w=.07 if fl==DOOR else .09; frame(R(r),m,c,ax,sg,P,u0,u1,0,z1,w,.024 if fl==DOOR else .028,'lrt')      # closed on the inside too: at a slant one looked behind the trim of a closed door
    # ------------------------------------------------ smooth ceilings: small cornice
    CO=lambda z:[(0,z-.11),(.018,z-.11),(.022,z-.085),(.07,z-.02),(.07,z)]
    top=lambda r,z:G.outline(r,z,lambda p,q:any(inb(p,b[1:5]) and b[6]<z-.2 for b in WAYS)); sweep(R(SHOP),'plaster',CREAM,top(SHOP,3.5),CO(3.6)); no('ROOMS') or sweep(R(ROOMS),'plaster',CREAM,top(ROOMS,2.9),CO(2.95)); sweep(R(DISP),'plaster',WH,top(DISP,3.1),CO(3.2))
    no('COSTUMES') or sweep(R(COST),'metal',BRASS,top(COST,3.5),[(0,3.535),(.012,3.535),(.012,3.56),(0,3.56)]); no('VAULT') or sweep(R(VAULT),'metal',BRASS,top(VAULT,3.35),[(0,3.30),(.015,3.30),(.015,3.34),(0,3.34)])
    sweep(R(SHOP),'metal',BRASS,[l for l in line(SHOP) if abs(l[0][0]-26.45)<.01 and abs(l[1][0]-26.45)<.01],[(0,1.10),(.012,1.10),(.012,1.13),(0,1.13)])
    # ------------------------------------------------ panel ceilings: rails 24 mm every .6 m
    def rails(r,z,rects,cut=(),step=.61,at=None):      # at = a crossing of the grid: then all rects share one grid
        q=R(r); w,d=.012,.007
        for x0,x1,y0,y1 in rects:
            nx,ny=int((x1-x0)/step),int((y1-y0)/step); ox,oy=(x1-x0-nx*step)/2,(y1-y0-ny*step)/2; ox=ox+step/2*(ox<.12); oy=oy+step/2*(oy<.12)
            if at: ox,oy=(at[0]-x0)%step,(at[1]-y0)%step
            for n,a0,a1,b0,b1,ax in((0,x0,x1,y0,y1,0),(0,y0,y1,x0,x1,1)):
                u=a0+(ox if ax==0 else oy)
                while u<a1-.05:
                    seg=[(b0,b1)]
                    for c in cut:
                        lo,hi,s0,s1=(c[0],c[1],c[2],c[3]) if ax==0 else (c[2],c[3],c[0],c[1])
                        if lo-w<u<hi+w: seg=[t for a,b in seg for t in((a,min(b,s0)),(max(a,s1),b)) if t[1]-t[0]>.01]
                    for a,b in seg: q.box('plaster',CREAM,*((u-w,u+w,a,b) if ax==0 else (a,b,u-w,u+w)),z-d-(0 if ax==0 else -.0006),z,skip='tsn' if ax==0 else 'tew')
                    u+=step
        ang=G.outline(r,z-.08,lambda p,q_:any(inb(p,b[1:5]) and b[6]<z-.2 for b in WAYS)); sweep(q,'plaster',CREAM,ang,[(0,z-.022),(.003,z-.022),(.003,z-.004),(.022,z-.004),(.022,z)])
    rails(ACT,4.6,[(1.37,9.46,.25,7.4)]); no('WORK') or rails(WORK,3.6,[(1.37,9.42,7.55,12.62)],[(5.92,7.48,8.66,10.22)]); rails(STOCK,2.95,[(6.05,11.05,17.75,22.95),(9.75,11.05,15.25,17.75),(11.05,16.54,21.45,22.95)],at=(6.23,18.17))
    # ------------------------------------------------ WORK: round hole over the pole, brass rim
    w=R(WORK); cx,cy,r=6.70,9.44,.61; n=32; sq=[(5.92,8.66),(7.48,8.66),(7.48,10.22),(5.92,10.22)]; ring=[(cx+r*math.cos(2*math.pi*i/n),cy+r*math.sin(2*math.pi*i/n)) for i in range(n)]
    if not no('WORK'):
        def edge(a):                                              # where the ray at angle a leaves the square plate
            c,s=math.cos(a),math.sin(a); k=.78/max(abs(c),abs(s)); return (cx+c*k,cy+s*k)
        zc=3.585
        for i in range(n):
            a0,a1=2*math.pi*i/n,2*math.pi*(i+1)/n; p,q=ring[i],ring[(i+1)%n]; P=[p,q,edge(a1)]+([(cx+.78*math.copysign(1,math.cos((a0+a1)/2)),cy+.78*math.copysign(1,math.sin((a0+a1)/2)))] if abs(math.degrees(a0)%90-45)<1e-3 and False else [])+[edge(a0)]
            w.quad('plaster',CREAM,[(*v,zc) for v in P],(0,0,-1))
        for a in(0,1,2,3): (x0,y0),(x1,y1)=sq[a],sq[(a+1)%4]; w.quad('plaster',CREAM,[(x0,y0,zc),(x1,y1,zc),(x1,y1,3.6),(x0,y0,3.6)],((y1-y0),-(x1-x0),0))
        w.cyl('metal','=b9a27a',(cx,cy,3.565),(cx,cy,3.95),r,32,inside=True); w.cyl('metal','=b9a27a',(cx,cy,3.565),(cx,cy,zc),r+.045,32)
        for i in range(n): q0,q1=[(cx+(r+.045)*math.cos(2*math.pi*j/n),cy+(r+.045)*math.sin(2*math.pi*j/n)) for j in(i,i+1)]; w.quad('metal','=b9a27a',[(*ring[i],3.565),(*ring[(i+1)%n],3.565),(*q1,3.565),(*q0,3.565)],(0,0,-1))
    no('WORK') or sweep(w,'plaster',DARK,line(WORK),[(0,1.485),(.008,1.485),(.008,1.515),(0,1.515)])
    # ------------------------------------------------ ACTIVITY: edge strip on the tiles, line round the floor
    a=R(ACT); no('ACTIVITY') or sweep(a,'plaster','=e08a3a',[l for l in line(ACT) if not(abs(l[0][0]-9.53)<.2 and abs(l[1][0]-9.53)<.2)],[(0,2.18),(.012,2.18),(.012,2.24),(0,2.24)])
    X0,X1,Y0,Y1,q,z=1.87,9.02,.75,6.90,.05,.0015
    for x0,x1,y0,y1 in () if no('ACTIVITY') else((X0,X1,Y0,Y0+q),(X0,X1,Y1-q,Y1),(X0,X0+q,Y0+q,Y1-q),(X1-q,X1,Y0+q,Y1-q)): a.quad('plaster','=f4f4ef',[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],(0,0,1))
    # ------------------------------------------------ RACE: roller box and rails of the garage door, duct, pipes
    g=R(RACE); y0,y1,zt=GAR
    if 'RACE' in T:      # the section has its own slim beams: the wall behind the ends of the plan's concrete ones is open (user, 12-28)
        for x in(3.0,5.6,8.2):
            for y,s in((12.77,1),(17.6,-1)): a,b,c,d=x-.09,x+.09,4.16,4.5; g.quad('conwall' if s>0 else 'brick2',CONC if s>0 else '*f4f1ec',[(a,y,c),(b,y,c),(b,y,d),(a,y,d)],(0,s,0))
    if GARAGE=='open':
        g.box('metal',STEEL2,1.37,1.86,y0-.12,y1+.10,zt+.02,zt+.52,skip='w'); g.box('metal',STEEL,1.355,1.40,y0-.10,y0+.02,0,zt+.02,skip='wb'); g.box('metal',STEEL,1.355,1.40,y1-.02,y1+.10,0,zt+.02,skip='wb')
        for k in range(4): g.box('metal',STEEL2,1.262,1.282,y0+.01,y1-.01,zt-.30+.075*k,zt-.30+.075*k+.068,skip='')           # last slats of the rolled-up door
        g.box('metal',STEEL,1.252,1.292,y0+.01,y1-.01,zt-.36,zt-.305); 
    else:      # the door is 3.50 wide, the opening 3.98: a steel post on each side
        c_=(y0+y1)/2; g.box('metal',STEEL2,1.18,1.42,y0-.02,c_-1.735,0,zt+.085,skip='b'); g.box('metal',STEEL2,1.18,1.42,c_+1.735,y1+.02,0,zt+.085,skip='b'); g.box('metal',STEEL2,1.36,1.412,y0-.10,y0-.02,0,zt+.085,skip='b'); g.box('metal',STEEL2,1.36,1.412,y1+.02,y1+.10,0,zt+.085,skip='b'); D['porch_garage'].box('metal',STEEL2,1.09,1.18,y0-.011,y1+.039,2.31,zt+.0015)      # lintel: the building's own one there is a single sheet (x 1.249, z 2.32 up), empty from inside. Its back stays 7 mm clear of the handle of the roller door, the posts reach up to it      # flanges over the slit between post and wall
    # duct, fire main and conduit stand in site/lead/layer/RACE/own.json now
    # ------------------------------------------------ STOCK: duct and conduit under the ceiling
    # both stand in site/lead/layer/STOCK/own.json now (air duct, cold water of the toilet)
    # ------------------------------------------------ VAULT: black slabs, steel plates with strips
    v=R(VAULT); slabs(v,'marble','*ffffff','marble','=0d0d0e',even(11.2,16.54,1.07),even(15.59,21.3,1.13),0,seed=21,rot='r')
    for y in () if no('VAULT') else even(15.59,21.3,1.13)[1:-1]: v.box('metal',STEEL2,11.2,11.206,y-.03,y+.03,.12,3.30,skip='wtb'); v.box('metal',STEEL2,16.534,16.54,y-.03,y+.03,.12,3.30,skip='etb')
    for x in () if no('VAULT') else even(11.2,16.54,1.07)[1:-1]: v.box('metal',STEEL2,x-.03,x+.03,21.294,21.3,.12,3.30,skip='ntb')
    # ------------------------------------------------ COSTUMES
    c=R(COST); slabs(c,'marble','*ffffff','marble','=0d0d0e',even(23.05,27.56,1.13),even(.25,7.2,1.0),0,seed=33,rot='r'); slabs(c,'marble','*ffffff','marble','=0d0d0e',[26.6,27.56],[7.2,8.25],0,seed=34,rot='r')
    # ------------------------------------------------ WESTERN and CABIN: joists, plate on the wall, posts
    e=R(WEST)
    if not no('WESTERN'):
        P=ROOF; x0,x1=20.47,26.4
        for (ya,za),(yb,zb) in zip(P,P[1:]): e.quad('boards',BCL,[(x0,ya,za),(x0,yb,zb),(x1,yb,zb),(x1,ya,za)],(0,zb-za,-(yb-ya)))
        e.poly('boards',BWL,[(x1,y,z) for y,z in P],(-1,0,0)); e.poly('boards',BWL,[(x0,y,z) for y,z in P][::-1],(1,0,0))
        for x in(21.0,22.75,24.5,26.2):                          # frames: tie beam and rafters
            e.box('trim',TRM,x-.07,x+.07,12.4,17.6,3.61,3.76,skip='sn')
            for (ya,za),(yb,zb) in zip(P,P[1:]):
                l=math.hypot(yb-ya,zb-za); d=.12; ny,nz=(zb-za)/l*d,-(yb-ya)/l*d
                e.quad('trim',TRM,[(x-.05,ya+ny,za+nz),(x-.05,yb+ny,zb+nz),(x+.05,yb+ny,zb+nz),(x+.05,ya+ny,za+nz)],(0,ny,nz))
                e.quad('trim',TRM,[(x-.05,ya,za),(x-.05,ya+ny,za+nz),(x-.05,yb+ny,zb+nz),(x-.05,yb,zb)],(-1,0,0)); e.quad('trim',TRM,[(x+.05,ya,za),(x+.05,ya+ny,za+nz),(x+.05,yb+ny,zb+nz),(x+.05,yb,zb)],(1,0,0))
        for x,y in((20.66,15.16),(26.33,12.47),(21.37,12.47),(26.33,17.53),(20.67,17.53)): e.box('trim',TRM,x-.07,x+.07,y-.07,y+.07,0,3.61,skip='tb')
    k=R(CABIN)
    for y in(18.6,19.9,21.2): k.box('trim',TRM,21.65,26.4,y-.08,y+.08,2.79,2.95,skip='tew')
    # ------------------------------------------------ outside: steps and ramp (they stand in the list of their opening)
    b=D['porch_back']; b.box('con',CONC,.66,1.22,10.02,12.46,-.30,-.085,skip='be'); b.box('metal',STEEL2,.655,.70,10.02,12.46,-.115,-.082,skip='be'); b.box('metal',STEEL2,1.19,1.37,BACK[0]+.02,BACK[1]-.02,-.01,.004,skip='b')
    b=D['porch_side']; b.box('con',CONC,26.55,27.10,16.13,17.21,-.30,-.08,skip='bw'); b.box('metal',STEEL2,27.06,27.105,16.13,17.21,-.11,-.077,skip='bw'); b.box('metal',STEEL2,26.40,26.58,SIDE[0]+.02,SIDE[1]-.02,-.01,.004,skip='b')
    b=D['porch_garage']; X=(.42,1.20); y0,y1=GAR[0]+.02,GAR[1]-.02; L_=X[1]-X[0]; b.quad('con',CONC,[(X[0],y0,-.215),(X[1],y0,0),(X[1],y1,0),(X[0],y1,-.215)],(-.2,0,1)); b.box('metal',STEEL2,1.16,1.24,y0,y1,-.02,.003,skip='b'); b.box('con',CONC,1.0,1.30,GAR[0],GAR[1],-.30,-.008,skip='be')
    for y,n in((y0,-1),(y1,1)): b.poly('con',CONC,[(X[0],y,-.215),(X[0],y,-.30),(X[1],y,-.30),(X[1],y,0)][::(1 if n<0 else -1)],(0,n,0))
    # conduit of the meter: up the wall to a weather head, cable from there to the wall bracket of the city's overhead line; earth cable of the fuse box in a guard tube
    b.cyl('metal',STEEL2,(.935,12.64,2.07),(.935,12.64,8.36),.022,8,'ab'); b.cyl('metal',STEEL2,(.945,12.64,8.33),(.855,12.64,8.40),.04,10,'ab')
    for z in(2.9,4.6,6.3,8.0): b.box('metal',STEEL2,.905,.998,12.612,12.668,z-.012,z+.012,skip='e')
    P=[(.87,12.64,8.385),(.71,12.80,8.27),(.70,13.3,8.17),(.71,14.0,8.13),(.735,14.8,8.22),(.775,15.53,8.43)]
    for p,q in zip(P,P[1:]): b.cyl('plaster',RBLK,p,q,.009,6)
    b.cyl('plaster',RBLK,(.915,12.669,.55),(.915,12.669,.915),.0105,8); b.cyl('metal',STEEL2,(.915,12.669,-.34),(.915,12.669,.62),.02,8,'ab'); b.box('metal',STEEL2,.89,.998,12.645,12.693,.38,.404,skip='e')
    if T: doorframes(D)
    n=emit(list(D.values())); offhouse(D); return D,G,n
if __name__=='__main__':
    import time; t=time.time(); D,G,n=build(); print('grid',G.room.shape,'rect triangles',n,round(time.time()-t,1),'s'); s=0
    for k,R in D.items(): c={(m,x) for m,p in R.parts.items() for x in p.c}; print(k,{m:(len(p.p),len(p.t)) for m,p in R.parts.items()},'colours',len(c)); s+=sum(len(p.t) for p in R.parts.values())
    print('triangles',s)
