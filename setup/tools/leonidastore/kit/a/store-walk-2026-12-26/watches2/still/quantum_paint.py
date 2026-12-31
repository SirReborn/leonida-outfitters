"""quantum_paint.py <mask.png> <relief.png> <shine.png> <colour out> <relief out> <shine out> [hide] [lo] [marble]
Our B&G Ark Royal Quantum 'Apex', painted from the player's own tint mask (512) and relief (256): pale gold like the Gator, dark greens, and three things of ours:
hide = alligator hide pressed into the strap, lo = LO in the small medallion on the dial and on the crown, marble = dark green marble dial.
Colour 1024 x 1024, relief 512 x 1024, shine 512 x 512 (the game has places of these kinds). Plain Python. Runs on the player's PC; results hold Rockstar art, NEVER ship."""
import sys,math,zlib,base64
from watch_paint import read,write,twice,cl,hx
LO='c-rk)Ux-yj82{$XTz646TX)yp#ka~NMUrJ-6kn`ZaT8bChzin6Jtz_NP%8#*Hwksy3WO*~G9T<Af|Q__KwQwI63c|vyoknboAwVX|5V;{W~MoJ&-^=Q&OPV$2O`ez;ofua%=vwP=9_Q6ZvYAuC{Un4fdU2oS3n-dL;!mpN}EEG@N#iudmhgBT26R4{G5Bs%JmO#-t@rQzD4!lByI(Qo&$00KQIIts(50&ZD7yQnHrC9y?W^BzR(I=f(J`^5@SFbdj_EYwdwj)76iT@P*(r(*+{RDVDsPZ`!(Of@BU~*exZB+AwftLZzzWbzWDlS*8<A~50;2ATYH~Z8u1gD_lltMS<-GQ{-1gf4DUA2PhiCv;T7%%6B72dY5|ddsGbot_78!3uW;XFq?9sd*>Jo|32?9Po>YDU8v`B~WK3$MMb!8gol*dT`Q`GX<->f|0x@ZOxm;e67M~ba-(bpE8a`c}uAcucG$>$Nz=;++PPauSizz(~!@m0xSM<V+Pq(k`ZAJK|#l!o)=X#{Z_p2}!`Jt8U)ci}yoYaku;eGA<fS+1tjCGA(*N*e~u(1yaR5bsR^u3GWK9hcLNhpU=2oH+|TYg3fploKo&UiWb5o)O_=lgs|eIM)5611P>diXgVBRTmAJfsv1_?u8d@$ueElu84BxEWA${2m;W`--xQ^E@x9zy@VNz#mfv<l_&wB2#Za;@Tnvjz|jwc0>{7<0tThTwTh)Zb6O%3!_140OQwsq=WMDV|Z8c`}}3+4oA>BEd>O8y$sR3{y!_<rF_7O9YcqMS_c(Dx%d%u{TgLj#(!G`$nC=?HUHa9@rz6-SC{e&B{x5Yb!vh6gk;Lak71=eC<1=cO)p;Umy;+z-PHcVutqQ4M7ohGx$?6RY4K0;-_aaDRt1;kpHEW#)Av{XW3BIboVLCL4kH`zkBq-KK0fwRKZtDG`HPCrYu#z_`M8eHgIVz@C@#-V-V#prCiVVW1K7>~mge7)ga1qaMp$rd5_2%Tqu<??k{?PJv<`z=`9biX3#a?MEani{s`FcwxbxdxI=@|An3dmbeh+S~=?EHj=jRV}e*Q2sKimA`|D*bR`DzYEN&0(?^JR19`4ZzNaKCXr?oFJJ7}_r~bv|BhL#R1^<dr6w*6*pP$I$2d+zBP$=g(%J?=gO%;09Hn2v5C$?D}N!$3}fJ)fUw!@%n0+sIMZF2&tO<Lcn{v0HXY(yAA!@M}9Wzt08NH81-Sd<<m)v-}Aa=G>LdPF|w*h)Q4@iZG8P(t3G@qqDRnCsqCyw==%26%JY>7;^D{eFU21wxj&5hHjLIQQ=-1D#p>JRGP>OLIgd9SWxdsh%=$cV*XO4@<RT{f3%eI%F@EtqnAu+(>ood{WPj91|4_i4S^ZIq*&j8_AN6-EZ-1BUPZOBUpZWUJ-5s(1G{^cz`9IcQf0OL5Ki?Mbuj}!dh0#j9A*<gHtR1uN2M#~uxF7i2_ZzF^{RVN~Z@BMga$VT`yZ1A>@0SV`C{Un4fdU2oTlf<rrggL'
GOLD,STRAP,DIAL='ebc998','0e3827','0d4129'
def hsh(i,j,k=0): v=math.sin(i*127.1+j*311.7+k*74.7)*43758.5453; return v-math.floor(v)
def noise(x,y,k):
    i,j=math.floor(x),math.floor(y); f,g=x-i,y-j; f=f*f*(3-2*f); g=g*g*(3-2*g); return (hsh(i,j,k)*(1-f)+hsh(i+1,j,k)*f)*(1-g)+(hsh(i,j+1,k)*(1-f)+hsh(i+1,j+1,k)*f)*g
def turb(x,y,k): return .5*noise(x,y,k)+.27*noise(2.03*x,2.03*y,k+1)+.15*noise(4.1*x,4.1*y,k+2)+.08*noise(8.3*x,8.3*y,k+3)
_c={}
def hide(X,Y):
    "height 0 (joint) to 1 (top of a pad) and a number of its own for each scale; X, Y in the 512 picture. Large belly squares along the middle, half as long and rounder ones to the edges, as on a real alligator strap"
    s=(X-444)/62.; x=1.62*s+1.5*s**3; y=Y/20.5; i0=math.floor(x+.5); P=[]
    for i in range(i0-1,i0+2):
        m=2 if abs(i)>1 else 1; o=.5*(i&1)/m; j0=math.floor((y-o)*m)
        for j in range(j0-1,j0+3):
            q=_c.get((i,j)) or _c.setdefault((i,j),(i+(.16 if abs(i)<2 else .2)*(hsh(i,j)-.5),(j+(.2 if abs(i)<2 else .3)*(hsh(i,j,5)-.5))/m+o,hsh(i,j,9))); P.append(((q[0]-x)**2*1.1+(q[1]-y)**2,q[2]))
    P.sort(); e=math.sqrt(P[1][0])-math.sqrt(P[0][0]); k=cl((abs(s)-.35)/.3); t=min(1,e/(.52-.17*k)); return (1-(1-t)**2.6)*(1-.35*k),P[0][1]      # a round pad: steep at the joint, flat on top
def letter(L,u,v):
    "u, v 0..1 inside the disc"
    x,y=u*96-.5,v*96-.5; i,j=int(x),int(y)
    if not(0<=x<95 and 0<=y<95): return 0.
    f,g=x-i,y-j; return ((L[j*96+i]*(1-f)+L[j*96+i+1]*f)*(1-g)+(L[j*96+96+i]*(1-f)+L[j*96+97+i]*f)*g)/255
DISCS=((231.7,156.5,32.),(284.8,44.6,38.))      # medallion on the dial, face of the crown (512 picture)
DISCS=((231.7,156.5,32.),(284.8,44.6,38.))      # medallion on the dial, face of the crown (512 picture)
def disc(L,X,Y):
    for a,b,r in DISCS:
        d=math.hypot(X-a,Y-b)/r
        if d<.90: return d,letter(L,(X-a)/r/1.50+.5,(Y-b)/r/1.50+.5)
    return None
RIM=.82      # gold rim of the medallion starts here; inside it dark green enamel with gold letters
def height(o,L,X,Y,strap):
    "height of what we add, in pixels of the 512 picture"
    if strap and 'hide' in o: h,i=hide(X,Y); return 2.7*h*(.85+.3*i)
    if 'lo' in o:
        d=disc(L,X,Y)
        if d: return 2.6*d[1] if d[0]<RIM else 2.6*cl((d[0]-RIM)/.035)
    return 0.
VEIN,PALE=hx('d9c48c'),hx('2f8a5f')
def marble(X,Y,vein=True):
    "colour of green marble and how much of it is gold vein: dark ground, lighter green clouds drawn out along a slant, few clear veins"
    u,v=(X*.80+Y*.60)/64.,(Y*.80-X*.60)/30.; a=turb(u+3,v+1,11); b=turb(u+7,v+5,23); c=turb(u+1.5*a,v+1.9*b,31); t=cl((c-.30)/.36); t=t*t*(3-2*t); d=[p*(.42+.75*t) for p in hx(DIAL)]; w=cl((c-.50)/.16)*.55; d=[p*(1-w)+q*w for p,q in zip(d,PALE)]
    if not vein: return d,0.
    dx,dy=X-171.2,Y-350.9; U,V=.8*dx+.6*dy,.8*dy-.6*dx; f=0.
    for k,(c,sl,wd,top,a0,a1) in enumerate(VEINS):
        w=c+sl*U+26*(turb(U/46.+k*7,k*3.1,71)-.47)+7*(turb(U/9.+k*5,k*1.7,79)-.47); t=wd*(.45+1.1*noise(U/17.,k*2.3,83)); f=max(f,cl(1.25-abs(V-w)*.93/t)*top*cl((U-a0)/18)*cl((a1-U)/18)*cl(noise(U/23.,k*4.7,89)*3.2-.25))
    return d,f*cl(max(abs(X-171.2)/46,abs(Y-304)/9)*4-3.6)      # none through the maker's name
VEINS=((-62,.10,1.15,.95,-120,120),(-38,-.32,.6,.7,-60,130),(12,.22,1.3,.95,-130,40),(30,-.30,.6,.7,-130,10),(-8,.30,.6,.7,10,130),(66,.05,.9,.85,-110,110),(-88,-.12,.6,.7,-90,90),(48,.55,.55,.6,20,120))      # offset, slope, width, strength, from, to
def paint(mask,rel,shine,o):
    "colour 1024 x 1024, relief 512 x 1024, shine 512 x 512 (red metal, green rough)"
    w,h,K=mask; assert (w,h)==(512,512); K=[twice(c,w,h) for c in K]; w=h=1024; L=zlib.decompress(base64.b85decode(LO)); g0,cs,cd=hx(GOLD),hx(STRAP),hx(DIAL); O=[bytearray(w*h) for _ in range(4)]; st=bytearray(w*h); ve={}; dk=hx('04170f')
    for y in range(h):
        Y=(y+.5)/2
        for x in range(w):
            n=y*w+x; X=(x+.5)/2; r,g,b=[cl(K[k][n]/255) for k in range(3)]; a=r*(1-b); S=a>.5 and X>326; st[n]=S and X>378; q=[(p*(1-a)+s*a)*(1-b)+d*b for p,s,d in zip(g0,cs,cd)]; G=g*2
            if 'marble' in o and b>.02 and math.hypot(X-171.2,Y-350.9)<121:
                d,f=marble(X,Y); q=[p*(1-b)+(c*(1-f)+i*f)*b for p,c,i in zip(g0,d,VEIN)]; G=1+(G-1)*.4
                if b>.5: ve[n]=f
            if 'lo' in o:
                d=disc(L,X,Y)
                if d: m=d[1] if d[0]<RIM else cl((d[0]-RIM)/.03); q=[i*(1-m)+c*m for i,c in zip(dk,g0)]; G=1.
            if st[n] and 'hide' in o: e,i=hide(X,Y); G=(1+(G-1)*.35)*(.80+.24*e)*(.95+.10*i)      # nearly even green, the relief does the work
            c=[p*G if G<=1 else p+(1-p)*(G-1)*.85 for p in q]
            for k in range(3): O[k][n]=int(cl(c[k])*255+.5)
            O[3][n]=max(0,min(255,int(K[3][n]+.5)))
    # relief: the game's own, plus the slope of ours. Red = to the right, green = down (the game's way)
    rw,rh,Q=rel; Q=[twice(c,rw,rh) for c in Q[:2]]; rw*=2; rh*=2; assert (rw,rh)==(512,512); Rr=[bytearray(512*1024) for _ in range(4)]
    for y in range(1024):
        Y=(y+.5)/2; j=y//2
        for x in range(512):
            X=x+.5; n=y*512+x; a=[Q[k][j*512+x]/127.5-1 for k in(0,1)]; s=st[y*1024+2*x]; H='hide' in o and s
            if y*1024+2*x in ve: a=[v*.35 for v in a]
            if H or ('lo' in o and disc(L,X,Y)):
                a=[v*.45 for v in a] if H else [0.,0.]; d=.75 if H else .5
                p=(height(o,L,X-d,Y,s)-height(o,L,X+d,Y,s))/(2*d),(height(o,L,X,Y-d,s)-height(o,L,X,Y+d,s))/(2*d); p=[v/math.sqrt(1+p[0]**2+p[1]**2) for v in p]; a=[a[0]+p[0],a[1]+p[1]]; l=math.hypot(*a)
                if l>.92: a=[v*.92/l for v in a]
            for k in(0,1): Rr[k][n]=int((cl(a[k]*.5+.5))*255+.5)
            Rr[2][n]=255; Rr[3][n]=255
    sw,sh,Z=shine; assert (sw,sh)==(256,256); Z=[twice(c,sw,sh) for c in Z]; Sh=[bytearray(512*512) for _ in range(4)]
    for y in range(512):
        for x in range(512):
            n=y*512+x; m=2*y*1024+2*x; X,Y=x+.5,y+.5; c=[cl(Z[k][n]/255) for k in range(4)]
            if m in ve and Z[0][n]>200: f=ve[m]; c=[f,.16+.12*f,0,1]                       # polished stone, veins of metal
            if 'lo' in o:
                d=disc(L,X,Y)
                if d: f=d[1] if d[0]<RIM else 1.; c=[f,.30-.14*f,0,1]                        # enamel, letters polished gold
            if st[m] and 'hide' in o: e=hide(X,Y)[0]; c=[0,.74-.30*e,0,1]                    # soft sheen on the pads, matt joints
            for k in range(4): Sh[k][n]=int(c[k]*255+.5)
    return (w,h,O),(512,1024,Rr),(512,512,Sh)
if __name__=='__main__':
    a=sys.argv[1:]
    if len(a)<6: sys.exit(__doc__)
    for f,p in zip(a[3:6],paint(read(a[0]),read(a[1]),read(a[2]),a[6:])): write(f,*p)
