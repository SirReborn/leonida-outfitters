"""The studio room's shell as our own mesh. parts() -> four parts, each {p, n, uv, col, tri, box}; room: x east, y north, z up, middle of the floor = 0,0,0, metres.
Standard numbers kept from studio-room-game-1: walls at 4.88, ceiling 4.11, boards 0.010, paper 0.018, disc top 0.0455. python shell.py = numbers + collision.json"""
import math,json,os,sys
import numpy as np
H,TOP,FL,PAP,DT=4.88,4.11,.010,.018,.0455
TILE=dict(wood=3.0,plaster=2.0,brick=1.5,white=1.5)
# columns of our colour palette; the picture's own mean is divided out in writez.py for green and rose
PAL=[('white','f4f2ee'),('green','385655'),('rose','ecad8a'),('trim','f6f5f1'),('paper','fbfbf9'),('wood','ffffff'),('brick','ffffff'),('dark','26262a'),('window','e9f1f8'),('core','c09a6c')]
C={n:i for i,(n,_) in enumerate(PAL)}
class Part:
    def __init__(s,name): s.name=name; s.p=[]; s.n=[]; s.uv=[]; s.c=[]; s.t=[]; s.b=[]; s.k=0
    def v(s,p,n,uv,c): s.p.append(p); s.n.append(n); s.uv.append(uv); s.c.append(C[c]); return len(s.p)-1
    def group(s,k): s.k=k                  # which of the part's boxes the next faces belong to
    def tri(s,a,b,c): s.t.append((a,b,c)); s.b.append(s.k)
    def flat(s,o,U,V,w,h,col,step=1.63,uvo=None):
        """a flat field: corner o, sides U*w and V*h, front = U x V; picture runs along U and against V (its rows go down)"""
        o,U,V=(np.array(x,float) for x in(o,U,V)); N=np.cross(U,V); T=TILE[s.name]; a,b=max(1,math.ceil(w/step-.01)),max(1,math.ceil(h/step-.01)); I=[]
        for j in range(b+1):
            for i in range(a+1): q=o+U*w*i/a+V*h*j/b; I.append(s.v(tuple(q),tuple(N),(float(q@U)/T,-float(q@V)/T),col))
        for j in range(b):
            for i in range(a): x=j*(a+1)+i; s.tri(I[x],I[x+1],I[x+a+2]); s.tri(I[x],I[x+a+2],I[x+a+1])
    def box(s,lo,hi,col,skip=''):
        (x0,y0,z0),(x1,y1,z1)=lo,hi; X,Y,Z=(1,0,0),(0,1,0),(0,0,1); m=lambda a:tuple(-q for q in a)
        F=dict(s=((x0,y0,z0),X,Z,x1-x0,z1-z0),n=((x1,y1,z0),m(X),Z,x1-x0,z1-z0),e=((x1,y0,z0),Y,Z,y1-y0,z1-z0),w=((x0,y1,z0),m(Y),Z,y1-y0,z1-z0),t=((x0,y0,z1),X,Y,x1-x0,y1-y0),b=((x0,y1,z0),X,m(Y),x1-x0,y1-y0))
        for k,f in F.items():
            if k not in skip: s.flat(*f,col,step=9)
    def strip(s,prof,nrm,half,col,len0=0,flip=False):
        """a sheet: outline prof in (y,z) with smooth normals, drawn out along x from -half to half in four fields"""
        T=TILE[s.name]; L=[len0]
        for a,b in zip(prof,prof[1:]): L.append(L[-1]+math.dist(a,b))
        k=4; I=[[s.v((-half+2*half*i/k,y,z),(0,*n),((-half+2*half*i/k)/T*(-1 if flip else 1),l/T),col) for i in range(k+1)] for (y,z),n,l in zip(prof,nrm,L)]
        for a,b in zip(I,I[1:]):
            for i in range(k):
                for t in((a[i],b[i],b[i+1]),(a[i],b[i+1],a[i+1])): s.tri(*(t if flip else t[::-1]))
def tube(s,x0,x1,y,z,r,col,seg=20,caps=True):
    T=TILE[s.name]; a=[2*math.pi*i/seg for i in range(seg+1)]; I=[[s.v((x,y+r*math.cos(q),z+r*math.sin(q)),(0,math.cos(q),math.sin(q)),(x/T,-r*q/T),col) for q in a] for x in(x0,x1)]
    for i in range(seg): s.tri(I[0][i],I[1][i+1],I[1][i]); s.tri(I[0][i],I[0][i+1],I[1][i+1])
    if caps:
        for x,e in((x0,-1),(x1,1)):
            J=[s.v((x,y+r*math.cos(q),z+r*math.sin(q)),(e,0,0),(r*math.cos(q)/T,r*math.sin(q)/T),col) for q in a[:-1]]
            for i in range(1,seg-1): s.tri(*((J[0],J[i],J[i+1]) if e>0 else (J[0],J[i+1],J[i])))
X,Y,Z=(1,0,0),(0,1,0),(0,0,1); mX,mY,mZ=(-1,0,0),(0,-1,0),(0,0,-1)
WIN=(-1.28,.88,1.30,3.21)          # hole in the west wall behind the window model: y from, to, z from, to
HP,YP,ZP,R=1.5,-4.5,3.02,.85      # paper: half width, where it hangs, top, radius of the bend
def parts():
    W,P,B,S=Part('wood'),Part('plaster'),Part('brick'),Part('white'); e=.004; PG,PR,G1=2.8,2.6,-2.0; WT=TOP+.02
    # floor boards along y
    W.flat((H,-H,FL),Y,mX,2*H,2*H,'wood')
    # plaster: south and north (box 0, 1), corner fields on west and east (2), ceiling with beams (3)
    P.group(0)
    for x0,x1,z0,z1,c in((-H,-1.75,0,PG,'green'),(1.75,H,0,PR,'rose'),(-H,-1.75,PG,WT,'white'),(1.75,H,PR,WT,'white'),(-1.75,1.75,0,WT,'white')): P.flat((x1,-H,z0),mX,Z,x1-x0,z1-z0,c)
    P.group(1); P.flat((-H,H,0),X,Z,2*H,WT,'white')
    P.group(2)
    for sx,zz,c in((-1,PG,'green'),(1,PR,'rose')):
        for z0,z1,cc in((0,zz,c),(zz,WT,'white')):
            x=sx*(H-e)
            if sx<0: P.flat((x,-H,z0),Y,Z,G1+H,z1-z0,cc)
            else: P.flat((x,G1,z0),mY,Z,G1+H,z1-z0,cc)
            # the small step to the brick
            if sx<0: P.flat((x,G1,z0),mX,Z,e+.001,z1-z0,cc)
            else: P.flat((H+.001,G1,z0),mX,Z,e+.001,z1-z0,cc)
    P.group(3); P.flat((-H,H,TOP),X,mY,2*H,2*H,'white')
    for y in(-3.25,0,3.25): P.box((-H,y-.09,TOP-.24),(H,y+.09,TOP),'white',skip='tew')
    # brick: west (0) with the hole for the window, east (1)
    B.group(0); a,b,c,d=WIN
    for y0,y1,z0,z1 in((G1,a,0,WT),(b,H,0,WT),(a,b,0,c),(a,b,d,WT)): B.flat((-H,y0,z0),Y,Z,y1-y0,z1-z0,'brick')
    B.group(1); B.flat((H,H,0),mY,Z,H-G1,WT,'brick')
    # white: skirting (0), window reveal (1), paper and disc (2)
    S.group(0); h,t=.12,.015; door=(-2.36,-1.15)
    def skirt(o,U,l,c='trim'):
        o,U=np.array(o,float),np.array(U,float); N=np.cross(U,Z); n=len(S.p)
        S.flat(tuple(o+N*t),U,Z,l,h-.01,c,step=9); S.flat(tuple(o+N*t+np.array(Z)*(h-.01)),U,(-N*.01+np.array(Z)*.01)/math.hypot(.01,.01),l,math.hypot(.01,.01),c,step=9); S.flat(tuple(o+N*(t-.01)+np.array(Z)*h),U,-N,l,t-.01,c,step=9)
    # front of a wall field = U x Z: south wall looks north (U = -x), north wall south (U = +x), west wall east (U = +y), east wall west (U = -y)
    skirt((H,-H,0),mX,H-1.8); skirt((-1.8,-H,0),mX,H-1.8); skirt((-H,H,0),X,door[0]+H); skirt((door[1],H,0),X,H-door[1]); skirt((-H+e,-H,0),Y,2*H); skirt((H-e,H,0),mY,2*H)
    S.group(1); D=.14; x=-H
    S.flat((x-D,a,c),Y,Z,b-a,d-c,'window',step=9)
    S.flat((x-D,a,c),X,Y,D,b-a,'trim',step=9); S.flat((x-D,b,d),X,mY,D,b-a,'trim',step=9)      # sill looks up, lintel down
    S.flat((x,a,c),mX,Z,D,d-c,'trim',step=9); S.flat((x-D,b,c),X,Z,D,d-c,'trim',step=9)           # south cheek looks north, north cheek south
    S.group(2)
    n=40; pr=[(YP,ZP-(ZP-R)*i/4) for i in range(4)]; nr=[(1,0)]*4
    for i in range(n+1): q=math.pi/2*i/n; pr.append((YP+R-R*math.cos(q),PAP+R-R*math.sin(q))); nr.append((math.cos(q),math.sin(q)))
    y0=YP+R; pr+=[(y0+(1.87-y0)*i/3,PAP) for i in range(1,4)]; nr+=[(0,1)]*3
    S.strip(pr,nr,HP,'paper'); m=len(pr)-3
    S.strip([(y-a_*.002,z-b_*.002) for (y,z),(a_,b_) in zip(pr[:m],nr[:m])],[(-a_,-b_) for a_,b_ in nr[:m]],HP,'paper',flip=True)
    for sx in(-1,1):                      # the thin sides and the front edge down to the boards
        L=sorted(((y0,FL),(1.87,FL)),reverse=sx<0); S.flat((sx*HP,min(1.87,y0) if sx>0 else 1.87,FL),Y if sx>0 else mY,Z,1.87-y0,PAP-FL,'paper',step=9)
    S.flat((HP,1.87,FL),mX,Z,2*HP,PAP-FL,'paper',step=9)
    tube(S,-HP,HP,YP-.040,ZP,.040,'paper'); tube(S,-HP-.09,-HP,YP-.040,ZP,.028,'core'); tube(S,HP,HP+.09,YP-.040,ZP,.028,'core')
    for sx in(-1,1): x=sx*(HP+.05); S.box((x-.012,-H,ZP-.045),(x+.012,YP-.0,ZP-.029),'trim'); S.box((x-.012,-H,ZP-.12),(x+.012,-H+.008,ZP+.05),'trim')
    # disc 2 m: white top with a small round edge, below it a thin wooden rim
    g=96; T=TILE['white']; ring=[]
    prof=[(.9935,DT,0,1)]+[(.9935+.0065*math.sin(q),DT-.0065+.0065*math.cos(q),math.sin(q),math.cos(q)) for q in(math.pi/6,math.pi/3,math.pi/2)]+[(1.0,.0335,1,0)]
    def lathe(part,prof,col,T):
        I=[]
        for r,z,nx,nz in prof: I.append([part.v((r*math.cos(2*math.pi*i/g),r*math.sin(2*math.pi*i/g),z),(nx*math.cos(2*math.pi*i/g),nx*math.sin(2*math.pi*i/g),nz),((r*math.cos(2*math.pi*i/g)/T,r*math.sin(2*math.pi*i/g)/T) if nz>.5 else (i/g*round(2*math.pi/T),-z/T)),col) for i in range(g+1)])
        for a_,b_ in zip(I,I[1:]):
            for i in range(g): part.tri(a_[i],b_[i],b_[i+1]); part.tri(a_[i],b_[i+1],a_[i+1])
        return I
    I=lathe(S,prof,'paper',T); mid=S.v((0,0,DT),(0,0,1),(0,0),'paper')
    for i in range(g): S.tri(mid,I[0][i],I[0][i+1])
    lathe(W,[(1.0,.0355,0,1),(1.012,.0355,0,1)],'wood',3.0); lathe(W,[(1.012,.0355,1,0),(1.012,PAP-.004,1,0)],'wood',3.0)
    return [W,P,B,S]
def collision():
    B=[('floor','box',(-H,-H,-.2),(H,H,FL),'wood'),('ceiling','box',(-H,-H,TOP),(H,H,TOP+.2),'plaster'),('south','box',(-H-.2,-H-.2,0),(H+.2,-H,TOP),'plaster'),('north','box',(-H-.2,H,0),(H+.2,H+.2,TOP),'plaster'),('west','box',(-H-.2,-H,0),(-H,H,TOP),'brick'),('east','box',(H,-H,0),(H+.2,H,TOP),'brick')]
    a=[math.pi/2*i/4 for i in range(5)]; q=[(YP+R-R*math.cos(x),PAP+R-R*math.sin(x)) for x in a]
    return dict(about='simple collision shape of the shell as data (metres, room space: x east, y north, z up, middle of the floor 0,0,0). Not in a game format. box = least and greatest corner; cylinder = middle of the foot, radius, height; planes = the bend of the paper as flat strips (y,z outline, drawn out along x). Leave the door 1.2 m wide in the north wall solid.',
      shapes=[dict(name=n,kind=k,lo=lo,hi=hi,surface=m) for n,k,lo,hi,m in B]+[dict(name='disc',kind='cylinder',foot=(0,0,0),radius=1.012,height=DT,surface='wood'),dict(name='paper bend',kind='planes',outline_yz=[[round(c,4) for c in p] for p in [(YP,ZP)]+q],x=(-HP,HP),surface='paper',note='optional')])
if __name__=='__main__':
    for s in parts(): print(s.name,len(s.p),'points',len(s.t),'triangles')
    json.dump(collision(),open('collision.json','w'),indent=1)
