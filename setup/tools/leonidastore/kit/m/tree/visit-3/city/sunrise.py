"""The sunrise window over the main door (row 801, 2026-12-27): dark glass with brass bars IN the stone frame. Used by shell/outside.py; numbers in the building's frame (metres).
- The tiled stone in the frame (structure1 part 4, y -.024) goes above Z0; under it (behind the awning) it stays.
- Black metal frame, brass angle, sun, arcs and rays go into the sign's part 29 (picture ws_effete_pic_sign): no draw call more.
- The glass (2 triangles) goes into part 33, emptied by make_models: that part's own shader F119F925 = standard_emissive_layer, with two pictures of ours. windark = what one sees by day, winglow = the glow.
- Glow: strength 5 (emissiveMultiplier), the number of all 851 street-window materials of this district; stock gives them no hours either. The game's sun is 100,000 to 128,000 lux (time cycle), so by day the glow is lost beside the light on the glass, at night it is as bright as a wall under a facade lamp. No lamp.
- Far model: one flat board with the drawn window (far_sign.py, side 'W'), drawn into the free corner of the sign's picture; it does not glow."""
import math,struct
import numpy as np
X0,X1,Z0,Z1=11.93,15.787,4.338,6.595      # the opening in the stone frame; under Z0 the awning's rail (z 4.31 to 4.347) closes it
FACE,GLASS=-.026,.040                     # front of the metal frame (stone frame's face: -.055), plane of the glass
STONE,GPART=4,33
UVF=dict(windowdark=(12.5/256,140.5/256),windowbrass=(.75,.40))      # places in ws_effete_pic_sign (signart.py)
FAR=(136,4,248,70); FAROUT=-.05           # far window in that picture (points), and its plane before the far wall (y .011)
GLOW,DARK='winglow','windark'; STRENGTH=5.0
CX=(X0+X1)/2; ZS=Z0+.097                  # middle of the sun
IN=.065; TR=.020                          # width of the metal frame, of the brass angle inside it
FLAT=0x984614f3ca6c6fd5                   # stock's flat relief (4 x 4)
def _build():
    o=[]
    def quad(f,q,n,N=None):
        q=[np.array(p,float) for p in q]; N=N or [n]*len(q); a=sum(np.cross(q[i]-q[0],q[i+1]-q[0]) for i in range(1,len(q)-1))
        if a@np.array(n,float)<0: q,N=q[::-1],N[::-1]
        for i in range(1,len(q)-1):
            if np.linalg.norm(np.cross(q[i]-q[0],q[i+1]-q[0]))>1e-9: o.append((f,np.array([q[0],q[i],q[i+1]]),np.array([np.array(N[k],float)/np.linalg.norm(N[k]) for k in(0,i,i+1)])))
    def rect(f,x0,x1,z0,z1,sec):
        """mitred frame; sec = (distance inwards, y)"""
        C=[(x0,z0,1,1),(x1,z0,-1,1),(x1,z1,-1,-1),(x0,z1,1,-1)]
        for i in range(4):
            a,b=C[i],C[(i+1)%4]; nv=((a[2]+b[2])/2,(a[3]+b[3])/2)
            for (w0,d0),(w1,d1) in zip(sec,sec[1:]): quad(f,[(a[0]+a[2]*w0,d0,a[1]+a[3]*w0),(b[0]+b[2]*w0,d0,b[1]+b[3]*w0),(b[0]+b[2]*w1,d1,b[1]+b[3]*w1),(a[0]+a[2]*w1,d1,a[1]+a[3]*w1)],(nv[0]*(d1-d0),-(w1-w0),nv[1]*(d1-d0)))
    B=GLASS+.004                          # everything ends 4 mm behind the glass
    rect('windowdark',X0-.004,X1+.004,Z0-.002,Z1+.004,[(0,FACE),(IN,FACE),(IN+.006,FACE+.006),(IN+.006,B)])
    rect('windowbrass',X0+IN,X1-IN,Z0+IN,Z1-IN,[(0,FACE+.010),(TR,FACE+.010),(TR+.004,FACE+.014),(TR+.004,B)])
    x0,x1,z0,z1=X0+IN+.012,X1-IN-.012,Z0+IN+.012,Z1-IN-.012      # bars end here, inside the brass angle
    def bar(C,w,front,c=.004):
        """bar along C (x,z); its ends lie in other bodies"""
        L=[]
        for i,p in enumerate(C):
            U=lambda t:(t[0]/math.hypot(*t),t[1]/math.hypot(*t)); a=U((p[0]-C[i-1][0],p[1]-C[i-1][1])) if i else None; b=U((C[i+1][0]-p[0],C[i+1][1]-p[1])) if i<len(C)-1 else None; a,b=a or b,b or a; t=U((a[0]+b[0],a[1]+b[1])); k=1/(t[0]*a[0]+t[1]*a[1]); L.append((p,(-t[1]*k,t[0]*k)))
        sec=[(-w,B),(-w,front+c),(-w+c,front),(w-c,front),(w,front+c),(w,B)]
        for (p,n),(q,m) in zip(L,L[1:]):
            for (a,d),(b,e) in zip(sec,sec[1:]):
                f=lambda v:(v[0]*(e-d),-(b-a),v[1]*(e-d)); quad('windowbrass',[(p[0]+n[0]*a,d,p[1]+n[1]*a),(q[0]+m[0]*a,d,q[1]+m[1]*a),(q[0]+m[0]*b,e,q[1]+m[1]*b),(p[0]+n[0]*b,e,p[1]+n[1]*b)],f(n),None)
    for r,w,k in((.93,.019,30),(1.44,.019,40)):
        a0=math.asin((ZS-z0)/r); bar([(CX-r*math.cos(t),ZS+r*math.sin(t)) for t in np.linspace(-a0,math.pi+a0,k+1)],w,FACE+.015)
    for i in range(1,12):
        t=math.pi*i/12; c,s=math.cos(t),math.sin(t); q=min((x1-CX)/abs(c) if abs(c)>1e-9 else 9e9,(z1-ZS)/s); bar([(CX+.38*c,ZS+.38*s),(CX+q*c,ZS+q*s)],.017,FACE+.019)
    bar([(x0,ZS),(x1,ZS)],.019,FACE+.006)      # the horizon, sunk into the angle's edge: closes the foot of every arc and ray
    R,n=.42,28; pr=[(R,B),(R,FACE+.008),(R-.012,FACE-.001),(R-.034,FACE-.001),(R-.040,FACE+.003),(R-.052,FACE+.003),(.27,FACE-.007),(.14,FACE-.013),(0,FACE-.015)]; T=[math.pi*i/n for i in range(n+1)]      # the sun: a low dome with a rim, half a disc on the horizon
    nr=[]
    for j in range(len(pr)): a,b=pr[max(j-1,0)],pr[min(j+1,len(pr)-1)]; nr.append((-(b[1]-a[1]),-(a[0]-b[0])) if j>5 else None)
    for t,u in zip(T,T[1:]):
        for j in range(len(pr)-1):
            (r0,d0),(r1,d1)=pr[j],pr[j+1]; p=lambda r,d,t:(CX+r*math.cos(t),d,ZS+r*math.sin(t)); m=(t+u)/2; fl=(-(d1-d0),-(r0-r1)); q=[p(r0,d0,t),p(r0,d0,u),p(r1,d1,u),p(r1,d1,t)]; nn=lambda k,t:(lambda v:(v[0]*math.cos(t),v[1],v[0]*math.sin(t)))(nr[k] or fl)
            quad('windowbrass',q if r1 else q[:3],(fl[0]*math.cos(m),fl[1],fl[0]*math.sin(m)),[nn(j,t),nn(j,u),nn(j+1,u),nn(j+1,t)][:4 if r1 else 3])
    D=FACE+.020
    for (r0,d0),(r1,d1) in zip(pr[1:],pr[2:]):      # the sun's flat foot, in front of the horizon bar
        for k in(-1,1): quad('windowbrass',[(CX+k*r0,d0,ZS),(CX+k*r1,d1,ZS),(CX+k*r1,D,ZS),(CX+k*r0,D,ZS)],(0,0,-1))
    return o
_o=None
def shapes():
    """[(finish, 3 corners, 3 normals)] of frame and bars"""
    global _o
    if _o is None: _o=_build()
    return _o
def glass():
    """2 triangles, normals to the street, places in the pictures (0 to 1 over the opening, v down)"""
    P=np.array([(X0-.002,GLASS,Z0-.001),(X1+.002,GLASS,Z0-.001),(X1+.002,GLASS,Z1+.002),(X0-.002,GLASS,Z1+.002)]); U=[(0.,1.),(1.,1.),(1.,0.),(0.,0.)]; return P,U,[(0,1,2),(0,2,3)]
def pics(folder):
    """winglow: warm light rising from the sun; windark: nearly black glass"""
    from PIL import Image; n=256; x=(np.arange(n)+.5)/n*(X1-X0)+X0-CX; z=Z1-(np.arange(n)+.5)/n*(Z1-Z0)-ZS; d=np.hypot(x[None],z[:,None]*1.15); t=np.clip((d-.30)/1.95,0,1)[...,None]; t=t*t*(3-2*t); lin=np.array((1.,.66,.30))*(1-t)+np.array((.60,.27,.085))*t
    g=np.random.default_rng(801).random((n,n,1))-.5; Image.fromarray(np.uint8(np.clip(lin**(1/2.2)*255+g,0,255).round())).save(f'{folder}/{GLOW}.png'); Image.new('RGB',(n,n),(36,34,31)).save(f'{folder}/{DARK}.png'); return [f'{folder}/{k}.png' for k in(GLOW,DARK)]
def farpic(o,brass,dark):
    """the window as one sees it from far, into the picture o of our name (signart.py)"""
    from PIL import Image,ImageDraw; K=8; u0,v0,u1,v1=FAR; W,H=(u1-u0)*K,(v1-v0)*K; im=Image.new('RGB',(W,H),(36,34,31)); d=ImageDraw.Draw(im)
    for f,P,N in sorted(shapes(),key=lambda s:-s[1][:,1].min()):
        if N[:,1].min()>-.3 and abs(np.cross(P[1]-P[0],P[2]-P[0])[1])<1e-9: continue
        d.polygon([((p[0]-X0)/(X1-X0)*W,(Z1-p[2])/(Z1-Z0)*H) for p in P],fill=brass if f=='windowbrass' else dark)
    lin=(np.asarray(im,float)/255)**2.2; lin=lin.reshape(v1-v0,K,u1-u0,K,3).mean((1,3))**(1/2.2); o.paste(Image.fromarray(np.rint(lin*255).astype('u1')),(u0,v0)); o.paste(dark,(0,132,30,149)); return o
def board(): return (X0,X1,Z0,Z1,FAROUT,.011)
def faruv(): u0,v0,u1,v1=FAR; return (u0/256,v0/256,u1/256,v1/256)
# ---------------------------------------------------------------- the glass's shader (values and pictures of part 33)
VAL={0x5EEBED48:STRENGTH,0x823D5749:-1.,0xC0FEE36D:1.,0x4126AC02:0.,0x7FBC292C:1.5}      # as stock row cd3e09d53d84da64 number 31 has them (its strength: 3): the glow picture counts alone, not multiplied by the other one
def shader(d,z,part,name64,joaat,picname):
    """d = bytes of the model; the names and values of the part's own shader, in place"""
    import writem as WM
    d=bytearray(d); s=z.sh[z.geo[part]['shader']]; assert s['name']==0xF119F925 and sum(g['shader']==z.geo[part]['shader'] for g in z.geo)==1
    N=WM.names(z,s); allr=[o for q in z.sh for o in WM.names(z,q).values() if o is not None]; to={0xC8E8C282:picname(DARK),0x8E0D63EE:picname(GLOW)}
    for h,w in to.items(): o=N[h]; assert allr.count(o)==1; struct.pack_into('<Q',d,o+8,name64(w)); struct.pack_into('<I',d,o-8,joaat(w))
    r=next(WM.names(z,q)[0x1E77BF4C] for q in z.sh if q['tex'].get(0x1E77BF4C)==FLAT) if any(q['tex'].get(0x1E77BF4C)==FLAT for q in z.sh) else None; o=N[0x1E77BF4C]; assert allr.count(o)==1
    struct.pack_into('<Q',d,o+8,FLAT); struct.pack_into('<I',d,o-8,struct.unpack_from('<I',d,r-8)[0] if r else FLATJ)
    t=z.V(s['at']+0x20); vb=z.V(s['at']+8)+8; done=0
    for k in range(s['nt'],s['na']):
        h,w=z.U(t+8+8*k),z.U(t+12+8*k)
        if h in VAL: assert (w>>22&7)==1; struct.pack_into('<f',d,vb+(w>>8&0x1FF),VAL[h]); done+=1
    assert done==len(VAL); return bytes(d)
FLATJ=0x46D71847      # joaat stored beside FLAT in every stock record that uses it
