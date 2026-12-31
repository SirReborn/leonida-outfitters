"""The store's shell as our own mesh: parts() -> four parts {p,n,uv,c,t,b}; solids() -> collision triangles. Written in the store frame (kit/frame.py), given in the room's
frame = store frame minus C. python shell.py = numbers. Faces hang where the sections' things hang: left .058 / .05 / .072, right 16.0 to y 12.1, then 15.95."""
import math,sys,os; sys.dont_write_bytecode=True; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, studio_shell as ST
C=(8.0,12.15,0.0)                                              # middle of the room in the store frame
LO,HI=(-.30,-6.30,0.0),(16.30,30.40,7.0)                       # outer box, store frame
PAL=[('bright','eeeeec'),('pale','e4e4e4'),('cream','f5ebc8'),('rose','d3aa98'),('wood','a57b52'),('dark','2a2326'),('turq','58b8b4'),('yellow','e8b80a'),('black','1c1c1e'),('conwall','b4b3af'),('confloor','9a9995'),('facade','a6a5a1'),('pave','8a8883'),('dusk','34405f'),('warm','e6a45e'),('ceil','a8a7a4')]
ST.PAL[:]=PAL; ST.C.clear(); ST.C.update({n:i for i,(n,_) in enumerate(PAL)}); ST.TILE.clear(); ST.TILE.update(wood=3.0,con=3.0,plaster=2.0,tile=1.5)
TILE=ST.TILE; X,Y,Z=(1,0,0),(0,1,0),(0,0,1); mX,mY,mZ=(-1,0,0),(0,-1,0),(0,0,-1); FL=.010; CE=4.0; ST_=2.6
RIM=(22.98,25.61)                                              # the drum's opening in the dock wall
def parts():
    W,K,P,T=ST.Part('wood'),ST.Part('con'),ST.Part('plaster'),ST.Part('tile')
    f=lambda s,o,U,V,w,h,c:s.flat(o,U,V,w,h,c,step=ST_)
    # faces by the way they look: e = +x, w = -x, n = +y, so = -y
    def e(s,x,y0,y1,z0,z1,c): f(s,(x,y0,z0),Y,Z,y1-y0,z1-z0,c)
    def w(s,x,y0,y1,z0,z1,c): f(s,(x,y1,z0),mY,Z,y1-y0,z1-z0,c)
    def n(s,y,x0,x1,z0,z1,c): f(s,(x1,y,z0),mX,Z,x1-x0,z1-z0,c)
    def so(s,y,x0,x1,z0,z1,c): f(s,(x0,y,z0),X,Z,x1-x0,z1-z0,c)
    def up(s,z,x0,x1,y0,y1,c): f(s,(x0,y0,z),X,Y,x1-x0,y1-y0,c)
    def dn(s,z,x0,x1,y0,y1,c): f(s,(x0,y1,z),X,mY,x1-x0,y1-y0,c)
    # ---- floors, one grid, so that no gap opens between the zones
    A=[(3.55,6.55,4.9,10.9,W,0,'wood'),(9.35,12.35,4.9,10.9,W,0,'wood'),(-.05,5.25,10.95,16.95,T,0,'turq'),(-.05,6.21,22.41,27.05,W,1,'dark'),(-.05,6.21,18.62,22.41,P,1,'rose'),(-.05,16.05,18.42,27.19,K,2,'confloor'),(-.05,16.05,0,17.95,P,0,'bright')]
    xs=sorted({-.05,3.55,5.25,6.21,6.55,9.35,12.35,16.05}); ys=sorted({0,4.9,10.9,10.95,16.95,17.95,18.42,18.62,22.41,27.05,27.19})
    for x0,x1 in zip(xs,xs[1:]):
        for y0,y1 in zip(ys,ys[1:]):
            m=((x0+x1)/2,(y0+y1)/2); z=next((a for a in A if a[0]<m[0]<a[1] and a[2]<m[1]<a[3]),None)
            if z: z[4].group(z[5]); up(z[4],FL,x0,x1,y0,y1,z[6])
    # ---- the yellow and black line, slanted bars
    P.group(0); a,b=17.95,18.42; h=b-a; bar=.30; k=0; x=-.6
    while x<16.05:
        I=[P.v(q,Z,(q[0]/2,-q[1]/2),('yellow','black')[k%2]) for q in((x,a,FL),(x+bar,a,FL),(x+bar+h,b,FL),(x+h,b,FL))]; P.tri(I[0],I[1],I[2]); P.tri(I[0],I[2],I[3]); x+=bar; k+=1
    # ---- hall walls
    P.group(0); e(P,.058,-.05,10.95,0,CE,'pale'); w(P,16.0,-.05,12.1,0,CE,'cream')
    K.group(2); n(K,10.95,.05,.058,0,CE,'conwall'); e(K,.05,10.95,18.62,0,CE,'conwall'); e(K,.05,22.41,27,0,CE,'conwall'); so(K,12.1,15.95,16.0,0,CE,'conwall'); w(K,15.95,12.1,27,0,CE,'conwall')
    so(K,27,.05,6.95,0,CE,'conwall'); so(K,27,10.25,15.95,0,CE,'conwall'); e(K,6.95,27,27.19,0,CE,'conwall'); w(K,10.25,27,27.19,0,CE,'conwall')
    P.group(1); so(P,18.62,.05,.072,0,CE,'rose'); e(P,.072,18.62,22.41,0,CE,'rose'); n(P,22.41,.05,.072,0,CE,'rose')
    # ---- Delicates / dock wall, opening for the drum, hidden room
    w(P,6.032,18.62,22.35,0,CE,'rose')
    for x0,x1 in((.05,2.3),(3.8,6.032)): so(P,22.35,x0,x1,0,CE,'rose'); n(P,22.47,x0,x1,0,CE,'dark')
    e(P,2.3,22.35,22.47,0,CE,'rose'); w(P,3.8,22.35,22.47,0,CE,'rose')
    r0,r1=RIM; K.group(2); so(K,18.62,6.032,6.32,0,CE,'conwall'); e(K,6.32,18.62,r0,0,CE,'conwall'); n(K,22.47,6.032,6.21,0,3.1,'conwall'); w(K,6.21,22.47,r0,0,3.1,'conwall'); w(K,6.032,22.47,r0,3.1,CE,'conwall'); dn(K,3.1,6.032,6.21,22.47,r0,'conwall'); n(K,r0,6.21,6.32,0,3.1,'conwall')
    e(K,6.32,r0,r1,3.1,CE,'conwall'); w(K,6.032,r0,r1,3.1,CE,'conwall'); dn(K,3.1,6.032,6.32,r0,r1,'conwall'); n(K,r1,6.032,6.21,3.1,CE,'conwall'); so(K,r1,6.21,6.46,0,3.1,'conwall'); so(K,r1,6.32,6.46,3.1,CE,'conwall'); w(K,6.21,r1,27,0,CE,'conwall'); e(K,6.46,r1,27,0,CE,'conwall')
    # ---- ceiling
    K.group(1); dn(K,CE,-.05,16.05,-.05,27.05,'ceil')
    # ---- street front and the yard in front of it (evening)
    K.group(0); so(K,-.19,-.3,16.3,2.58,7,'facade'); dn(K,2.58,0,16,-.19,.001,'facade'); n(K,.0,0,16,2.58,CE,'conwall'); so(K,-.19,-.3,0,0,2.58,'facade'); so(K,-.19,16,16.3,0,2.58,'facade'); e(K,0,-.19,0,0,2.58,'facade'); w(K,16,-.19,0,0,2.58,'facade')
    for x0,x1 in((5.68,5.755),(10.245,10.32)): so(K,-.14,x0,x1,0,2.58,'facade'); n(K,-.06,x0,x1,0,2.58,'facade'); w(K,x0,-.14,-.06,0,2.58,'facade'); e(K,x1,-.14,-.06,0,2.58,'facade')
    up(K,FL,-.3,16.3,-6.3,0,'pave')
    P.group(2); e(P,-.3,-6.3,-.19,0,7,'dusk'); w(P,16.3,-6.3,-.19,0,7,'dusk'); n(P,-6.3,-.3,16.3,0,7,'dusk'); dn(P,7,-.3,16.3,-6.3,-.19,'dusk')
    # ---- alley behind the half open roller door
    K.group(3); up(K,FL,4,13,27.19,30.4,'pave'); n(K,27.19,4,6.95,0,6,'facade'); n(K,27.19,10.25,13,0,6,'facade'); n(K,27.19,6.95,10.25,CE,6,'facade'); e(K,4,27.19,30.4,0,6,'facade'); w(K,13,27.19,30.4,0,6,'facade'); so(K,30.4,4,13,0,6,'warm'); dn(K,6,4,13,27.19,30.4,'pave')
    for s in(W,K,P,T):
        s.p=[tuple(float(a-b) for a,b in zip(p,C)) for p in s.p]; s.n=[tuple(float(v) for v in q) for q in s.n]
    return [W,K,P,T]
# ---- collision, store frame: boxes that look outwards; the outer box looks inwards. (lo, hi)
SOLID=[((-.35,-.19,2.58),(16.35,0,7.05)),((-.35,-.19,-.05),(.0,0,2.6)),((16.0,-.19,-.05),(16.35,0,2.6)),
 ((-.02,-.16,-.05),(5.76,-.06,2.6)),((10.24,-.16,-.05),(16.02,-.06,2.6)),                          # window panes, not seen: nobody climbs in
 ((-.35,-.1,-.05),(.055,27.1,4.05)),((16.0,-.1,-.05),(16.35,12.2,4.05)),((15.95,12.1,-.05),(16.35,27.1,4.05)),
 ((-.35,-.1,4.0),(16.35,27.19,7.05)),
 ((-.35,27.0,-.05),(6.95,27.19,4.05)),((10.25,27.0,-.05),(16.35,27.19,4.05)),((-.35,27.1,-.05),(4.0,30.5,7.05)),((13.0,27.1,-.05),(16.35,30.5,7.05)),
 ((-.02,22.35,-.05),(2.3,22.47,4.05)),((3.8,22.35,-.05),(6.1,22.47,4.05)),
 ((6.032,18.62,-.05),(6.32,RIM[0],4.05)),((6.032,RIM[0]-.05,3.1),(6.32,RIM[1]+.05,4.05)),((6.21,RIM[1],-.05),(6.46,27.05,4.05))]
def solids():
    """points, triangles (outside of each shape = the side its corners run counter-clockwise on)"""
    V=[]; T=[]
    def box(lo,hi,inward=False):
        o=len(V); V.extend([(x-C[0],y-C[1],z-C[2]) for x in(lo[0],hi[0]) for y in(lo[1],hi[1]) for z in(lo[2],hi[2])])
        for a,b,c,d in((0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)):
            for t in((a,b,c),(a,c,d)): T.append(tuple(o+i for i in(t[::-1] if inward else t)))
    box((LO[0],LO[1],FL),HI,True); [box(*b) for b in SOLID]; return V,T
if __name__=='__main__':
    for s in parts(): print(s.name,len(s.p),'points',len(s.t),'triangles',sorted(set(s.b)))
    V,T=solids(); print('collision',len(V),len(T))
    for i in range(0,len(T),12): v=sum(np.dot(V[a],np.cross(V[b],V[c]))/6 for a,b,c in T[i:i+12]); assert (v<0)==(i==0),(i,v)      # every box looks outwards
