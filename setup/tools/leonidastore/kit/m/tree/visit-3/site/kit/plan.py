"""Frozen copy of effete-plan/work/plan.py for the section designers (site lead changes walls here, nobody else). The plan as data. Building frame of effete/building.json (x east, y north, z over the shop floor, metres).
W walls (boxes), D openings, Z zones, I pieces. import plan ; python check.py = checks ; python draw.py = drawings"""
import json,math,re,sys,os
sys.dont_write_bytecode=True; HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')
sys.path.insert(0,HERE)
from boxes import bb
J=json.load(open(HERE+'/store_now.json'))
W=[]; D=[]; Z={}; I=[]; ALT={}
T=.15; XL,XR,YS,YN=1.37,27.56,.25,17.6      # inner faces of the building
XH0,XH1=9.60,18.14; AX=13.87; ROWS=(1.95,4.45,6.95,9.45,11.95); P=15.30   # hall columns, door axis, vault plate
YB=17.75; YE=22.95; XB=6.05                  # the strip behind: first and last y inside, first x
VN=21.30                                     # north side of vault and changing rooms
SK=(11.45,16.29,4.67,14.25)                     # skylight
def box(x0,x1,y0,y1,z0,z1,m,n=''): W.append(dict(b=(x0,x1,y0,y1,z0,z1),m=m,n=n))
def wall(ax,c,a0,a1,h,m,ops=(),t=T,n='',z0=0):
    """ax 'x': runs along x at y c..c+t ; 'y': runs along y at x c..c+t. ops (from,to,top,kind,name)"""
    s=a0
    for o in sorted(ops):
        a,b,top=o[:3]
        for p,q,z,zz in [(s,a,z0,h)]+([(a,b,top,h)] if top<h else []):
            if q-p>.005: box(*((p,q,c,c+t) if ax=='x' else (c,c+t,p,q)),z,zz,m,n)
        D.append(dict(ax=ax,c=c,t=t,a=a,b=b,top=top,kind=o[3],n=o[4] if len(o)>4 else '')); s=b
    if a1-s>.005: box(*((s,a1,c,c+t) if ax=='x' else (c,c+t,s,a1)),z0,h,m,n)
def zone(k,name,rects,floor,ceil,cm,col,wm='white'): Z[k]=dict(name=name,rects=rects,floor=floor,ceil=ceil,cm=cm,col=col,wm=wm)
# window boxes
for x0,x1 in((9.60,9.75),(17.99,18.14)): box(x0,x1,YS,1.70,0,3.6,'white','entrance side')
wall('y',26.45,7.20,12.40,3.6,'white',n='back of the till, window 7')
for y0,y1 in((8.25,8.40),(9.15,9.30),(12.25,12.40)): box(26.60,XR,y0,y1,0,3.6,'white','window side')
BRD=((23.66,1.56),(26.54,1.56))               # the line-up board hangs on this line, z .85 to 2.35, free at both ends
# hall
for y in ROWS:
    for x in(XH0,XH1): box(x-.18,x+.18,y-.18,y+.18,0,3.6,'col','column')
wall('y',9.525,4.63,9.27,3.6,'glassb',n='glass brick screen')
wall('y',17.94,4.27,9.27,3.6,'white',t=.36,n='SMART wall, SHOES behind')
# west
wall('x',7.40,XL,9.525,4.6,'white',[(7.75,9.15,2.6,'open','')],n='ACTIVITY | WORK')
wall('x',12.62,XL,9.42,4.5,'conc',[(1.9,4.1,2.6,'open','')],n='WORK | RACE')
wall('y',9.60,15.00,YB,4.5,'conc',n='RACE | staff way')
wall('x',YN,XL,9.60,4.5,'brick',[(6.3,8.48,2.32,'double','stock room')],n='north wall of the garage')
# end wall of the hall: staff door, vault plate, changing rooms
wall('x',15.10,9.75,11.30,3.6,'white',[(9.76,11.04,2.32,'door','staff door')],n='hall end left')
wall('x',15.10,18.80,20.60,3.6,'white',[(19.05,20.35,2.5,'open','changing rooms')],n='hall end right')
wall('y',11.05,15.25,VN,3.4,'steel',n='vault west'); wall('y',16.54,15.55,VN,3.4,'steel',n='vault east')
wall('x',VN,11.05,16.69,3.4,'conc',n='vault north'); wall('y',16.54,VN+T,YE,2.95,'conc',n='service way | rooms'); wall('x',22.80,16.69,21.50,2.95,'rose',n='rooms north')
wall('x',YN,20.60,26.55,3.75,'board',[(23.36,25.64,2.7,'open','cabin')],n='WESTERN north')
wall('y',20.45,15.25,YN,3.6,'board',n='WESTERN | way to the changing rooms')
# behind the line
wall('x',YE,XB-.15,21.65,2.95,'conc',n='north wall'); wall('y',XB-.15,YB,YE,2.95,'conc',n='stock west'); wall('y',21.50,YB,YE,2.95,'rose',n='rooms east')
# east
wall('y',22.90,YS,7.35,3.6,'redwood',[(2.10,4.25,2.7,'open','COSTUMES')],n='HATS | COSTUMES')
wall('x',7.20,23.05,26.60,3.6,'white',n='COSTUMES | CHECKOUT')
wall('x',12.25,22.10,26.45,3.75,'board',n='CHECKOUT | WESTERN')
wall('x',22.05,21.50,26.55,2.95,'board',n='cabin north'); wall('y',26.40,YB,22.2,2.95,'board',n='cabin east')
wall('y',26.40,12.40,YN,5.45,'board',[(16.03,17.31,2.32,'exit','side door')],n='WESTERN east')
OUT=[('S',1.37,3.84,'window 1'),('S',6.86,9.33,'window 2'),('S',12.14,15.60,'main door'),('S',18.38,20.85,'window 3'),('S',23.87,26.35,'window 4'),('E',1.42,3.89,'window 5'),('E',5.49,7.97,'window 6'),('E',9.57,12.04,'window 7'),('E',16.12,17.22,'side door'),('E',13.80,15.75,'shut panel'),('W',13.51,17.44,'garage'),('W',9.94,12.54,'back door')]
# zones: name, rects, floor, ceiling height, ceiling, colour, wall
zone('HALL','EVERYDAY + SMART',[(9.6,18.14,YS,15.1)],'stone',7.9,'white','#dcd8d0')
zone('ACTIVITY','ACTIVITY',[(XL,9.6,YS,7.40)],'court',3.6,'white','#7fd0d2')
zone('WORK','WORK',[(XL,9.6,7.55,12.62)],'lino',3.6,'white','#a9bbe2')
zone('RACE','RACE',[(XL,9.6,12.77,YN)],'conc',4.5,'conc','#f4b27a')
zone('STOCK','STOCK ROOM + STAFF',[(XB,11.05,YB,YE),(9.75,11.05,15.25,YB),(11.05,16.54,VN+.15,YE)],'lino',2.95,'panel','#cfcfc0')
zone('VAULT','VAULT',[(11.2,16.54,15.66,VN)],'black',3.4,'dark','#cdaae0')
zone('ROOMS','CHANGING ROOMS + UNDERWEAR',[(16.69,21.5,YB,22.80),(18.9,20.45,15.25,YB),(16.69,18.9,15.66,YB)],'rose',2.95,'white','#f3c2ce','rose')
zone('WESTERN','WESTERN',[(20.45,26.4,12.40,YN)],'board',3.6,'boardc','#dcab77','board')
zone('SHOES','SHOES',[(18.3,21.3,4.45,12.25),(18.3,20.45,12.25,15.1)],'wood',3.6,'white','#ece09c')
zone('HATS','HATS & BAGS',[(18.14,22.9,YS,4.45),(21.3,22.9,4.45,7.35)],'wood',3.6,'white','#f4d79c')
zone('CHECKOUT','CHECKOUT',[(21.3,26.45,7.35,12.25)],'wood',3.6,'white','#f1c27d')
zone('COSTUMES','COSTUMES + MASKS',[(23.05,XR,YS,7.20)],'black',3.6,'dark','#d98880','redwood')
zone('CABIN','LOG CABIN',[(21.65,26.4,YB,22.20)],'board',2.95,'boardc','#cbab85','board')
WIN=[('w1',XL,4.15,YS,1.15),('w2',6.55,9.60,YS,1.30),('w3',18.14,21.10,YS,1.25),('w4',23.55,26.6,YS,1.50),('w5',26.8,XR,1.4,3.95),('w6',26.6,XR,5.2,7.2),('w7',26.60,XR,9.3,12.25)]
# pieces
def rot(x,y,d): c,s=math.cos(math.radians(d)),math.sin(math.radians(d)); return x*c-y*s,x*s+y*c
def P_(z,m,cx,cy,yaw=0,z0=0,t=None,row=None,n=''):
    """a new piece: the middle of its box at cx cy, its underside at z0"""
    b=bb(m); q=[rot(x,y,yaw) for x in(b[0],b[3]) for y in(b[1],b[4])]; lx,hx,ly,hy=min(a for a,_ in q),max(a for a,_ in q),min(c for _,c in q),max(c for _,c in q)
    ox,oy=cx-(lx+hx)/2,cy-(ly+hy)/2; pts=[(x+ox,y+oy) for x,y in(rot(b[0],b[1],yaw),rot(b[3],b[1],yaw),rot(b[3],b[4],yaw),rot(b[0],b[4],yaw))]
    I.append(dict(z=z,m=m,t=t,row=row,pos=(ox,oy,z0-b[2]),yaw=yaw,q=None,pts=pts,z0=z0,z1=z0+b[5]-b[2],n=n,new=True)); return I[-1]
def BL(z,name,sec,b,turn,src,dst,skip=None,zmax=2.6,only=None,dz=0):
    """a block of today's store: pieces whose middle lies in b=(x0,y0,x1,y1), turned round src, src laid on dst"""
    k=0
    for i,p in enumerate(J):
        if p['section'] not in sec: continue
        (a,b0,z0),(c,d,z1)=p['box']; mx,my=(a+c)/2,(b0+d)/2
        if not(b[0]<=mx<=b[2] and b[1]<=my<=b[3]) or z0>zmax or skip and re.search(skip,p['model']) or only and not re.search(only,p['model']): continue
        f=lambda x,y:tuple(u+v for u,v in zip(rot(x-src[0],y-src[1],turn),dst)); o=f(*p['position'][:2]); k+=1
        I.append(dict(z=z,m=p['model'],t=p.get('tintnum'),row=p.get('row'),pos=(*o,p['position'][2]+dz),yaw=turn,q=p['rotation_xyzw'],pts=[f(a,b0),f(c,b0),f(c,d),f(a,d)],z0=z0+dz,z1=z1+dz,n=name,new=False,src=i))
    return k
def BX(z,x0,x1,y0,y1,z0,z1,m,n=''):
    """a plain body of our own (platform, plinth, mat)"""
    I.append(dict(z=z,m='BOX:'+m,t=None,row=None,pos=(x0,y0,z0),yaw=0,q=None,pts=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],z0=z0,z1=z1,n=n,new=True))
MAN='gmt_mannequin_proxy_m_01a'; FEM='gmt_mannequin_proxy_f_01a'
def BD(z,cx,cy,L,Dp,yaw,z0,z1,m,n=''):
    q=[(cx+x,cy+y) for x,y in(rot(-L/2,-Dp/2,yaw),rot(L/2,-Dp/2,yaw),rot(L/2,Dp/2,yaw),rot(-L/2,Dp/2,yaw))]; I.append(dict(z=z,m='BOX:'+m,t=None,row=None,pos=(cx,cy,z0),yaw=yaw,q=None,pts=q,z0=z0,z1=z1,n=n,new=True))
def fig(z,row,x,y,yaw,z0=0,f=False,base=True):
    if base: P_(z,'gmt_mannequin_base_01a',x,y,0,z0)
    P_(z,FEM if f else MAN,x,y,yaw,z0+.02,row=row,n='figure')
def at(z,m,x,y,zz,yaw,n,cut=None):
    """model with its own origin at x y zz"""
    b=bb(m); I.append(dict(z=z,m=m,t=None,row=None,pos=(x,y,zz),yaw=yaw,q=None,pts=[tuple(u+v for u,v in zip(rot(a,c,yaw),(x,y))) for a,c in((b[0],b[1] if cut is None else cut),(b[3],b[1] if cut is None else cut),(b[3],b[4]),(b[0],b[4]))],z0=zz+b[2],z1=zz+b[5],n=n,new=True))
PAINT=[ # thin coats on walls: x0,x1,y0,y1,z0,z1,colour
 (XL,XL+.012,YS,7.40,0,2.2,'tile'),(3.4,7.75,7.388,7.40,2.6,3.2,'stripe'),
 (XL,XL+.012,7.55,9.94,0,1.5,'blue'),(XL,7.75,7.55,7.562,0,1.5,'blue'),(4.1,9.42,12.608,12.62,0,1.5,'blue'),(XL,1.9,12.608,12.62,0,1.5,'blue'),
 (XL,6.2,17.588,17.6,.0,1.1,'black2'),(XL,6.2,17.586,17.6,1.1,1.25,'orange'),(8.38,9.6,17.588,17.6,0,1.1,'black2'),(9.588,9.6,15.25,17.6,1.6,3.6,'black2'),
 (XL,7.0,YS,YS+.012,0,.6,'tile'),(26.60,26.612,9.3,12.25,.0,3.4,'tile'),
 (23.05,23.062,YS,2.10,0,3.6,'redwood'),(23.05,23.062,4.25,7.2,0,3.6,'redwood'),(23.05,23.062,2.1,4.25,2.7,3.6,'redwood'),(26.6,26.612,7.35,8.25,0,3.6,'redwood'),(26.6,XR,7.35,7.362,0,3.6,'redwood'),(23.05,XR,7.188,7.20,0,3.6,'redwood'),(23.05,23.87,YS,YS+.012,0,3.6,'redwood'),(26.35,XR,YS,YS+.012,0,3.6,'redwood'),(XR-.012,XR,3.89,5.49,0,3.6,'redwood'),(XR-.012,XR,YS,1.42,0,3.6,'redwood'),
 (21.30,26.45,12.238,12.25,0,3.6,'green'),(26.438,26.45,7.35,12.25,0,3.6,'green')]
SIGN=[('ACTIVITY',9.60,3.2,90,.42),('WORK',9.60,10.7,90,.42),('RACE',9.60,13.5,90,.42),('HATS & BAGS',18.14,3.2,-90,.36),('CHECKOUT',18.14,10.7,-90,.36),('WESTERN',18.14,13.5,-90,.42)]   # brass letters over the openings, z 3.78
exec(compile(open(HERE+'/pieces.py',encoding='utf-8').read(),'pieces','exec'))
