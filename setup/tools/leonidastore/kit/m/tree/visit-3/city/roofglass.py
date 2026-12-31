"""The glass of the four roof lights over the hall (row 838, third way, 2026-12-28; the user: "put windows in where the glass is supposed to be"). Used by shell/outside.py.
As the game does it on the Baker penthouse (bk_04_building_02_pent_skylight_glass): real panes in the CITY's world, an ordinary piece, seen from both sides, no ray tracing copy. So the day comes in and the rain picture (0x3298770 draws the glass lists too) has something to stop on.
- The panes go into part 52 of the building's own model: its old shop glass, emptied by make_models; the same material E3BA3129. Its pictures and numbers become those of the penthouse glass, read from the player's game.
- Shape: the slopes of the painted panes of prop_am_skylight_06a, drawn together under the bars (ridge and hips have no gap) and 7 cm on into the curb. The bars stand in the room (shell/sky.py)."""
import struct,subprocess
import numpy as np
PART=52; GLASS=0xE3BA3129; AR,ENT,V=('2e533130c3ffb5cf','3525c974b3ce0560',5984); AT=[(13.87,y,9.33) for y in(5.70,8.20,10.70,13.20)]
EX,EY,ZE,RY,ZR=1.100,2.447,.3204,1.351,.7367      # eave (half width, half length, height), ridge (half length, height); frame of the skylight model, turned 90 degrees
def tris():
    """(3 corners, normal) in the building's frame, each pane from above and from below"""
    A,B,C,D=(-EX,-EY,ZE),(EX,-EY,ZE),(EX,EY,ZE),(-EX,EY,ZE); R,S=(0,-RY,ZR),(0,RY,ZR); o=[]
    for at in AT:
        for t in((B,C,S),(B,S,R),(D,A,R),(D,R,S),(A,B,R),(C,D,S)):
            q=np.array([(-y+at[0],x+at[1],z+at[2]) for x,y,z in t]); n=np.cross(q[1]-q[0],q[2]-q[0]); n/=np.linalg.norm(n); assert n[2]>.9; o+=[(q,n),(q[::-1],-n)]
    return o
def bars():
    """glazing bars under the panes, black metal like the window over the main door: the stock frame has no faces that look down (0.00 m2 inside its curb), so from the hall there were four bare holes. (finish, 3 corners, 3 normals) as sunrise.shapes(); they go into part 29"""
    o=[]; g=.003; L=[]
    zs=lambda x:ZE+(EX-abs(x))*(ZR-ZE)/EX
    ze=lambda y:ZE+(EY-abs(y))*(ZR-ZE)/(EY-RY); hip=lambda x:EY-(EY-RY)*(EX-abs(x))/EX; IX,IY=1.012,2.362      # the bars end inside the lining
    L.append(((0,-RY-.02,ZR),(0,RY+.02,ZR),(0,0,1.),.125,.050))                                             # ridge
    ns=lambda s:np.array((s*(ZR-ZE)/EX,0,1.)); ne=lambda s:np.array((0,s*(ZR-ZE)/(EY-RY),1.)); U=lambda v:np.array(v,float)/np.linalg.norm(v)
    for sx in(-1,1):
        for sy in(-1,1):
            L.append(((sx*IX,sy*hip(IX),zs(IX)),(0,sy*RY,ZR),U(U(ns(sx))+U(ne(sy))),.070,.050))             # hips
            L.append(((sx*IX,sy*1.782,zs(IX)),(sx*(EX-EX*(EY-1.782)/(EY-RY)),sy*1.782,ze(1.782)),U(ns(sx)),.050,.036)); L.append(((sx*.456,sy*IY,ze(IY)),(sx*.456,sy*hip(.456),zs(.456)),U(ne(sy)),.050,.036))      # short ones, end on the hips
        for y in(-1.305,-.645,0.,.645,1.305): L.append(((sx*IX,y,zs(IX)),(0,y,ZR),U(ns(sx)),.050,.036))     # slopes, right under the stock bars
        L.append(((0,sx*IY,ze(IY)),(0,sx*RY,ZR),U(ne(sx)),.050,.036))                                       # middle of the end slopes
    # lining of the curb (the stock one has no inner face): four boards from just under the panes to 2 cm under the edge of the hole
    A,B,T,Z0,Z1=1.005,2.355,.020,-.050,.330; box=[]
    for x0,x1,y0,y1 in((-A-T,-A,-B-T,B+T),(A,A+T,-B-T,B+T),(-A,A,-B-T,-B),(-A,A,B,B+T)): box.append((x0,x1,y0,y1))
    for at in AT:
        W=lambda p:np.array((-p[1]+at[0],p[0]+at[1],p[2]+at[2])); R=lambda n:np.array((-n[1],n[0],n[2]))
        for a,b,n,w,h in L:
            a,b,n=np.array(a,float),np.array(b,float),U(n); d=U(b-a); n=U(n-d*(n@d)); s=np.cross(d,n); c=[lambda q,i=i,j=j:q+s*i*w/2-n*(g if j else g+h) for i,j in((-1,0),(1,0),(1,1),(-1,1))]
            for (k,l,m) in((0,1,-n),(1,2,s),(2,3,n),(3,0,-s)):
                q=[c[k](a),c[l](a),c[l](b),c[k](b)]; q=[W(x) for x in q]; m=R(m)
                if np.cross(q[1]-q[0],q[2]-q[1])@m<0: q=q[::-1]
                o+=[('windowdark',np.array([q[0],q[i],q[i+1]]),np.array([m]*3)) for i in(1,2)]
        for x0,x1,y0,y1 in box:
            c=lambda x,y,z:W((x,y,z)); mid=np.array(((x0+x1)/2,(y0+y1)/2)); thin=x1-x0<.05
            F=[([c(x0,y0,Z0),c(x1,y0,Z0),c(x1,y1,Z0),c(x0,y1,Z0)],(0,0,-1.)),([c(x0,y0,Z1),c(x1,y0,Z1),c(x1,y1,Z1),c(x0,y1,Z1)],(0,0,1.))]
            if thin: x=x1 if mid[0]<0 else x0; F.append(([c(x,y0,Z0),c(x,y1,Z0),c(x,y1,Z1),c(x,y0,Z1)],(-np.sign(mid[0]),0,0)))
            else: y=y1 if mid[1]<0 else y0; F.append(([c(x0,y,Z0),c(x1,y,Z0),c(x1,y,Z1),c(x0,y,Z1)],(0,-np.sign(mid[1]),0)))
            for q,m in F:
                m=R(np.array(m,float))
                if np.cross(q[1]-q[0],q[2]-q[1])@m<0: q=q[::-1]
                o+=[('windowdark',np.array([q[0],q[i],q[i+1]]),np.array([m]*3)) for i in(1,2)]
    return o
def model(cat):
    """the penthouse glass of the player's game -> (bytes, reader's view)"""
    import zdr; p=f'levels.rpf/{AR}.rpf/{ENT}.zdr'; d=cat(p); assert len(d)==11072; return d,zdr.load(d,V)
def fill(m,d,turn,world,nword,SM,k):
    """the recipe for part 52; k = the penthouse glass"""
    D,Z=k; g=SM.Part(bytearray(d[:m.v]),d[m.v:],m.z.geo[PART]['at']); h=SM.Part(bytearray(D[:Z.v]),D[Z.v:],Z.geo[0]['at']); sl={a:(z,f) for a,_,z,f in g.slots}; sh={a:(z,f) for a,_,z,f in h.slots}
    P,N,T,U=[],[],[],[]
    for q,n in tris():
        e=np.array((1.,0,0)); e=e-n*(e@n); e/=np.linalg.norm(e); T.append([len(P)+i for i in range(3)])
        for p in q: P.append((((world(p)-m.at[0])@m.R)*1e5).round(2).tolist()); N.append(nword(turn(n),turn(e),1)); U.append(((p[0]-AT[0][0]+EY+.1)/SIZE,(p[1]%2.5+.3)/SIZE,p[0]*.5,p[1]*.5))
    st={}
    for a,(z,f) in sl.items():
        if a in(0,4): continue
        if a==28: assert (z,f)==(4,38)==sh[28]; st['28']=[struct.pack('<2H',*[round(x*65535) for x in u[:2]]).hex() for u in U]
        elif a==29: assert (z,f)==(8,16); st['29']=[struct.pack('<2f',*u[2:]).hex() for u in U]
        else: assert sh[a]==(z,f); st[str(a)]='ffff00ff'      # colours: the penthouse pane's clear middle
    return dict(drop='all',points=P,normals=N,streams=st,triangles=T)
SIZE=6.1      # one picture over 6.1 m, as there
def material(d,z,k,WM):
    """pictures and numbers of part 52 = those of the penthouse glass"""
    D,Z=k; d=bytearray(d); s=z.sh[z.geo[PART]['shader']]; r=Z.sh[Z.geo[0]['shader']]; assert s['name']==r['name']==GLASS and sum(g['shader']==z.geo[PART]['shader'] for g in z.geo)==1
    N,M=WM.names(z,s),WM.names(Z,r); allr=[o for q in z.sh for o in WM.names(z,q).values() if o is not None]
    for h,w in M.items():
        o=N.get(h)
        if w is None or o is None or z.sh[z.geo[PART]['shader']]['tex'].get(h)==r['tex'].get(h): continue
        assert allr.count(o)==1,'%08X'%h; d[o+8:o+16]=D[w+8:w+16]; d[o-8:o-4]=D[w-8:w-4]
    n=0; t=z.V(s['at']+0x20); vb=z.V(s['at']+8)+8
    for i in range(s['nt'],s['na']):
        h,w=z.U(t+8+8*i),z.U(t+12+8*i); v=r['val'].get(h)
        if v is None or v==s['val'].get(h) or not all(abs(x)<1e30 for x in v): continue
        struct.pack_into('<%df'%len(v),d,vb+(w>>8&0x1FF),*v); n+=1
    return bytes(d),n
