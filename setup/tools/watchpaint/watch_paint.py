"""Leonida Outfitters: the colour, relief and shine pictures of our Crowex Octane 'Gator', painted from the player's own two game pictures (Midas, Kaleidoscope).
Plain Python. Ours are the numbers and the lettering in here (x and LO, drawn by us); the result holds the game's art and stays on the player's PC. Called by watch_pictures.py."""
import sys,zlib,struct,math,base64
LET={'o': (96, 76, 315, 510, 'c-muN7&L$pgE6E4iy#|>!6wK;3*#NyyulW*dAB*RP(SPi+uk4a0$RZ4b?|+gAob&b&HLbwgWhaViUt7$boh^hfq_86i;X4`40QU}OP9XV#`Rze0x$mme=(3&#?#t-8ix;!<CnJSllJ+Gw&eru%eT?`1=GO@fK`fi_M$V$0?a%DFu=o%mX>%WWF-aID2of-hN+XMfWYLbEk?)^f)=S=i&ih4T<9#pL_unCIQH}R9}xKc^Na^Vg3G4!<eNYL|NsB>{_-p@e)8Qf9K7W9e-L=PB3u+MDw1;K+pou`j@|qWvf@ICGzIafvGn)<fB*li(Ln@*Nb#M&4`zg#7<e|H|M~CV|EG<T<cAP*?t7s5pUT+a(a4o@=l`V)Nf4LcXZsJJ?4ulRvLl%>?&bf#|KFy=QxBuvk^j%~dBEwPf!T4-AD|D8*^qC3><f_jX-qH=33Y${zeSya3BqFyy9V^Ymu6maEx<6}{P_Q$-7w>T*0p^CTCiJ-O6D^#B|QKCrJ4g~93z9p5up4nPwJS@$iUh7?f>^yZiM-~&0qfie-THW@MmP;pY;3x-^EgJ=Q1*Q-}?XmO)3+W%omvS```aFHb~}c?FG6&mRj!TYWn{F|Az`LL;%UI`Tzf>2bIE~i8<*dFufc!N0=|S?*IQCn$$60B~0DoBq%?3iNaH;@zMXE8+ph!AC`YXwH0T{#dzVaZ$Jy~By&M4Fpk_8|Bu;{X*{g_`CJKZnCR|$oy2H!=-<D8f6qknf>p44AN~KVfNbY8s4fAOpMSSI2nz~obbWXd#=sd5EE4|xxmc>h$Ht?Ye&qL?Zdr26PXX__FTv&i*Q0Z$OyBzQ|2<!zVCs2b-SY3{&aU#-P0#*5Y*!+?bhbPA4N`yo`TOhV&p*HaUUUFuS-(}!K(*KJZ@>P%+m#|ge)Xc$2&;c5gNdnyvY?P=QB9tA{La(o56&#hGvJ_3`vC&DpydFIgt2#Il%Kf_J5Abhj0lo4(;3kLk_40(1*2dTjDk@x3P!;w7zLwXL;(QBvZ?<')}
# ring from 12 o'clock down to 6, dial middle, dial rim, side stones
LOOKS={'f1':(('021a10','06492a','0f7540','2a9a55','4fb56c'),'115636','031c12','0a6b39'),
       'f2':(('01130b','04381f','0b5b31','1c7c42','379457'),'0c4229','02140c','075229'),
       'f3':(('010c07','032a17','074524','12602f','247541'),'082f1d','010c07','053c1e')}
def hx(s): return [int(s[i:i+2],16)/255 for i in(0,2,4)]
def read(f):
    b=open(f,'rb').read(); assert b[:8]==b'\x89PNG\r\n\x1a\n',f; o=8; z=b''
    while o<len(b):
        n,k=struct.unpack_from('>I4s',b,o); d=b[o+8:o+8+n]; o+=12+n
        if k==b'IHDR': w,h,bd,ct,_,_,il=struct.unpack('>2I5B',d)
        if k==b'IDAT': z+=d
    assert bd==8 and ct in(2,6) and not il,(f,bd,ct); c=4 if ct==6 else 3; z=zlib.decompress(z); s=w*c; p=bytearray(s); R=[]
    for y in range(h):
        t=z[y*(s+1)]; r=bytearray(z[y*(s+1)+1:(y+1)*(s+1)])
        for i in range(s) if t else ():
            a=r[i-c] if i>=c else 0; u=p[i]; q=p[i-c] if i>=c else 0
            if t==1: v=a
            elif t==2: v=u
            elif t==3: v=(a+u)//2
            else: e=a+u-q; x,m,n=abs(e-a),abs(e-u),abs(e-q); v=a if x<=m and x<=n else u if m<=n else q
            r[i]=(r[i]+v)&255
        R.append(r); p=r
    return w,h,[b''.join(bytes(r[k::c]) for r in R) for k in range(c)]+([b'\xff'*(w*h)] if c==3 else [])
def write(f,w,h,C):
    raw=bytearray()
    for y in range(h):
        r=bytearray(4*w)
        for k in range(4): r[k::4]=C[k][y*w:(y+1)*w]
        raw+=b'\0'+r
    k=lambda t,d: struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
    open(f,'wb').write(b'\x89PNG\r\n\x1a\n'+k(b'IHDR',struct.pack('>2I5B',w,h,8,6,0,0,0))+k(b'IDAT',zlib.compress(bytes(raw),6))+k(b'IEND',b''))
A_,B_,C_,D_=-.0234375,.2265625,.8671875,-.0703125      # smooth curve through the points (Catmull-Rom), a quarter off
def twice(P,w,h):
    T=[]
    for y in range(h):
        r=P[y*w:(y+1)*w]; q=[r[0],r[0],*r,r[-1],r[-1]]; o=[0.]*(2*w)
        o[0::2]=[A_*q[i]+B_*q[i+1]+C_*q[i+2]+D_*q[i+3] for i in range(w)]
        o[1::2]=[D_*q[i+1]+C_*q[i+2]+B_*q[i+3]+A_*q[i+4] for i in range(w)]; T.append(o)
    T=[T[0],T[0]]+T+[T[-1],T[-1]]; O=[]
    for y in range(h):
        a,b,c,d,e=T[y:y+5]; O+=[A_*p+B_*q+C_*r+D_*s for p,q,r,s in zip(a,b,c,d)]; O+=[D_*p+C_*q+B_*r+A_*s for p,q,r,s in zip(b,c,d,e)]
    return O
cl=lambda v: 0. if v<0 else 1. if v>1 else v
def stops(c): return [[x*.03 for x in c],[x*.22 for x in c],[x*.70 for x in c],[cl(x*1.15) for x in c],[cl(x*1.15+.22) for x in c]]
def ramp(l,S):
    v=cl(l)*4; i=min(int(v),3); f=v-i; return [a+(b-a)*f for a,b in zip(S[i],S[i+1])]
def scale(dx,dy):
    "quiet proposal: hide scales in the dial, rounded and a little uneven, large in the middle; 1 = as the plain dial"
    z=1+.35*min(1,math.hypot(dx,dy)/131); X,Y=dx*z/15.,dy*z/11.5; j0=math.floor(Y); P=[]
    for j in range(j0-1,j0+3):
        o=.5*(j&1); i0=math.floor(X-o)
        for i in range(i0-1,i0+3): h=math.sin(i*127.1+j*311.7)*43758.5453; g=math.sin(i*269.5+j*183.3)*43758.5453; P.append((((i+o+.5+.62*(h-math.floor(h)-.5)-X)*1.3)**2+(j+.62*(g-math.floor(g)-.5)-Y)**2))
    P.sort(); e=math.sqrt(P[1])-math.sqrt(P[0]); t=min(1,e/.46); return .84+.20*t*t*(3-2*t)+.06*max(0,1-math.sqrt(P[0])*2)
def paint(mid,kal,look,big=True,scales=False,yellow=False,text='o'):
    w,h,M=mid; assert (w,h)==kal[:2]==(512,512),'other picture size'; K=kal[2]; ringc,dm,dr,side=LOOKS[look]
    if big: M=[twice(c,w,h) for c in M]; K=[twice(c,w,h) for c in K[:3]]; w*=2; h*=2
    q=w/512; al=M[3]; M=[[x/255 for x in c] for c in M[:3]]; K=[[x/255 for x in c] for c in K[:3]]
    st=[hx(s) for s in ringc]; G=[]
    for i in range(38):      # one colour for each of the 38 stones
        v=abs((i/38+.5)%1-.5)*2*4; j=min(int(v),3); f=v-j; G.append(stops([a+(b-a)*f for a,b in zip(st[j],st[j+1])]))
    dm,dr,side,ink,case=hx(dm),hx(dr),stops(hx(side)),hx('f6dcae'),[x*1.02/.74 for x in hx('DDAF57')]; soft=lambda v: cl(v/.6+.5); O=[bytearray(w*h) for _ in range(4)]
    lw,lh,lx,ly,let=LET[text]; let=zlib.decompress(base64.b85decode(let)); assert q==2 or not text,'the lettering is made for the 1024 picture'; seal=text in 'lm'
    # crown mark and CROWEX come from the game's picture, moved up to make room; with the logo the crown mark is also smaller. (from top, from bottom, size, to top) in the 1024 picture
    MOVE=((460,509,.64,452),(509,536,1,484)) if text in 'lmopw' else ((460,509,1,449),(509,536,1,498)); paint.ink=bytearray(w*h)
    def game(x,y):
        for a,b,z,t in MOVE:
            u,v=(x+.5-363.5)/z+363.5-.5,(y+.5-t)/z+a-.5
            if a<=v<b-1 and 264<=u<466: i,j=int(u),int(v); f,g=u-i,v-j; return tuple((K[k][j*w+i]*(1-f)+K[k][j*w+i+1]*f)*(1-g)+(K[k][j*w+w+i]*(1-f)+K[k][j*w+w+i+1]*f)*g for k in range(3))
        return None
    for y in range(h):
        Y=(y+.5)/q
        for x in range(w):
            n=y*w+x; X=(x+.5)/q; c=[M[0][n],M[1][n],M[2][n]]; l=sum(c)/3; sat=max(c)-min(c); dx,dy=X-181.8,Y-331.5; R=math.hypot(dx,dy); D=soft(131-R) if R<132 else 0.; S=soft(R-141.8)*soft(168.6-R) if 141<R<169 else 0.; T=0.
            if 168<R<172 and sat<.12: S=1.      # the thin gray edge of the game's stones
            if D:
                line=130<=X<235 and 224<=Y<298 and math.hypot(X-121.5,Y-327)>42 and math.hypot(X-242.3,Y-327)>42; k=(game(x,y) or (0,0,0)) if line else (K[0][n],K[1][n],K[2][n]); t=cl((max(k)-.16)/.62)
                u=min(R/131,1)**2.2; a=math.atan2(dx,-dy); ray=1+.10*(.6*math.cos(2*a-1)+.25*math.cos(6*a+.7)+.15*math.cos(14*a)); ray*=scale(dx,dy) if scales else 1
                bg=[cl((p*(1-u)+z*u)*ray) for p,z in zip(dm,dr)]; rr=math.hypot(x+.5-lx-38,y+.5-ly-45); hole=soft(29.2-rr) if seal and rr<31 else 0.; bg=[p*(1-hole)+z*hole for p,z in zip(bg,(dr[0]*.8,dr[1]*.8,dr[2]*.8))]; sub=min(1.,sum(soft(41.6-math.hypot(X-e,Y-f)) for e,f in((121.5,327),(242.3,327),(181.5,392.5))))
                p=[(o*(1-t)+i*t)*(1-sub)+(o*.55*(1-t)+z*t)*sub for o,i,z in zip(bg,ink,k)]; ax,ay=int(X*2)-lx,int(Y*2)-ly
                if 0<=ax<lw and 0<=ay<lh: m=min(1.,let[ay*lw+ax]/255*1.1); p=[o*(1-m)+i*m for o,i in zip(p,ink)]
                else: m=0.
                if line or m: paint.ink[n]=int(255*max(m,t if line else 0)+.5)
                c=[o*(1-D)+z*D for o,z in zip(c,p)]
            if S: c=[o*(1-S)+z*S for o,z in zip(c,ramp(l,G[round((math.degrees(math.atan2(dx,-dy))%360-1.43)/(360/38))%38]))]
            if 77<X<193 and 50<Y<152 and not D and not S and sat<.10 and SIDE(X,Y): T=1.; c=ramp(l,side)
            C=(1-min(1.,D+S+T))*cl((sat-.05)/.08)
            if C and yellow: c=[o*(1-C)+cl(l*z)*C for o,z in zip(c,case)]
            for k in range(3): O[k][n]=int(cl(c[k])*255+.5)
            O[3][n]=max(0,min(255,int(al[n]+.5)))
    return w,h,O
def SIDE(X,Y): return True
def shine(pic,ink):
    "the game's shine picture (256) at 512: old lettering out, ours in as paint (little metal), so that it stays light from every side"
    w,h,C=clean(pic); C=[twice(c,w,h) for c in C]; O=[bytearray(512*512) for _ in range(4)]
    for y in range(512):
        for x in range(512):
            n=y*512+x; m=2*y*1024+2*x; f=(ink[m]+ink[m+1]+ink[m+1024]+ink[m+1025])/1020
            for k,z in enumerate((40,105,0,255)): O[k][n]=max(0,min(255,int(C[k][n]*(1-f)+z*f+.5)))
    return 512,512,O
def clean(pic):
    "the game's relief or shine picture (256) without its lettering: that place gets the value of the bare dial, else the old words shimmer through ours"
    w,h,C=pic; assert (w,h)==(256,256); C=[bytearray(c) for c in C]
    for y in range(h):
        for x in range(w):
            X,Y=2*x+1,2*y+1
            if 124<X<240 and 222<Y<302 and min(math.hypot(X-121.5,Y-327),math.hypot(X-242.3,Y-327))>45:
                for c in C: c[y*w+x]=c[156*w+90]
    return w,h,C
