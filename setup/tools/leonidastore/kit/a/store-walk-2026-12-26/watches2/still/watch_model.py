"""watch_model.py : a watch as a still model with TWO parts, metal and glass, made the way the game makes its own still watch (prop_am_watch_crowex_01a).
Frame (structure) = the game's gmt_acc_shades_rectangle_01a: not skinned, three distances, the same two shaders BCF03FC1 (metal, stones, dial) and E3BA3129 (glass).
All shader numbers, the glass pictures, the empty palette place and the vertex colours are taken from prop_am_watch_crowex_01a. Runs on the player's PC; the result holds Rockstar shapes, never ship."""
import os,json,math,struct,sys; sys.dont_write_bytecode=True
import numpy as np
import static_items as SI, sign_model as SM
from static_items import cat,octdec,name64,joaat,tangents,nword
FRAME=('gmt_acc_shades_rectangle_01a','levels.rpf/levels/americas/props/commercial/am_shop_clothing.rpf/gmt_acc_shades_rectangle_01a.zdr',9952)
LIKE=('levels.rpf/levels/americas/props/level_design/am_ld_ped.rpf/prop_am_watch_crowex_01a.zdr',20560)
OUTV=11408                        # virtual size of the archive entry the packing tool takes as its pattern
FAR=(2.5,5.0)                     # metres at which the middle and the far step take over (the game's still watch: 0.49 and 0.68; ours is a show piece looked at from 1.6 m)
def normal(w):
    "the packed normals of a worn model: ten bits a number when bit 31 is set, else eight bits"
    a=octdec((w&1023).astype(float),(w>>10&1023).astype(float)); b=octdec((w&255)*1023/255,(w>>8&255)*1023/255); return np.where((w>>31&1)[:,None]>0,a,b)
D_,N_,S_,X_,PAL_=SI.D_,SI.N_,SI.S_,SI.X_,SI.PAL_
C24,C25=bytes.fromhex('008000ff'),b'\xff'*4; GUV=(.0421,.9444); GUV2=(0.,1.)      # vertex colours and glass texture places as on the game's still Crowex
def shaders(S):
    sp=lambda o:SM.u64(S,o)-SM.SYS; g=sp(0x10); a=sp(g+0x10); return [sp(a+8*i) for i in range(SM.u16(S,g+0x18))]
def slots(S,x):
    sp=lambda o:SM.u64(S,o)-SM.SYS; t,tx=sp(x+0x20),sp(x+0x10)
    return {SM.u32(S,t+8+8*k):tx+8*(SM.u32(S,t+12+8*k)>>2) for k in range(S[t+1])}
def numbers(S,x):
    "place and length of the block of shader numbers"
    sp=lambda o:SM.u64(S,o)-SM.SYS; t=sp(x+0x20); n=0
    for k in range(S[t+1],S[t+4]):
        w=SM.u32(S,t+12+8*k)
        if w&0xff==3: n=max(n,((w>>8)&0x3fff)+4*((w>>22)&7))
    return sp(sp(x+8)),n,bytes(S[t:t+8+8*S[t+4]])
def geo(S,G,g,P,N,U,T,U2=None):
    "one part: points, normals + tangents, colours, texture places, triangles -> (vertex block, triangle block, real points)"
    g.head=bytearray(g.head); P=np.asarray(P,float)
    for k in range(3):
        q=P[:,g.order[k]]; lo=math.floor(q.min()*1024)/1024; struct.pack_into('<f',g.head,0x60+4*k,lo); struct.pack_into('<f',g.head,0x70+4*k,max((q.max()-lo)/((1<<(24,24,16)[k])-2),1e-9))
    g.lo,g.scale=struct.unpack_from('<3f',g.head,0x60),struct.unpack_from('<3f',g.head,0x70); A,hand=tangents(P,U,N,T); n=len(P); uv=lambda q:[struct.pack('<2h',*(int(round(c*8192)) for c in x)) for x in q]
    st={0:[g.pack(q) for q in P],4:[struct.pack('<I',nword(a,b,int(c))) for a,b,c in zip(N,A,hand)],24:[C24]*n,25:[C25]*n,28:U,29:U if U2 is None else U2}; ks=[k for k,*_ in g.slots]
    for k,_,w,_ in g.slots:      # texture places: two short numbers or two floats, whichever the frame's part has
        if k>=28: st[k]=uv(st[k]) if w==4 else [struct.pack('<2f',*x) for x in st[k]]
        assert len(st[k][0])==w,(k,w)
    assert set(ks)<=set(st) and all(x is not None for x in st[0]) and abs(U).max()<4; vb=bytearray(g.head); off={}; at=128; was={o:k for k,o,*_ in g.slots}
    for k,o,w,_ in sorted(g.slots,key=lambda s:s[1]): off[k]=at; at+=n*w
    for w in range(0,92,4):
        x=SM.u32(vb,w)
        if x: struct.pack_into('<I',vb,w,off[was[x>>7]]<<7|x&127)
    for k in sorted(off,key=off.get): vb+=b''.join(st[k])
    pos=[g.unpack(b) for b in st[0]]; ib,nc,nt,nr=SM.clusters(pos,[tuple(int(q) for q in t) for t in T])
    for k,o in off.items(): struct.pack_into('<I',S,g.fmt+4*k,o)
    struct.pack_into('<I',S,g.fmt+0x138,n<<10|sum(w for _,_,w,_ in g.slots)//4<<4|SM.u32(S,g.fmt+0x138)&15); struct.pack_into('<I',S,g.vb+8,len(vb)//4); struct.pack_into('<I',S,g.ib+8,len(ib)//4)
    struct.pack_into('<II',S,g.desc+8,nc|nt<<16,nr<<8); struct.pack_into('<Q',S,g.at+0x30,SM.fnv(bytes(vb)+ib)&~0xFF); return bytes(vb),ib,np.array(pos)
def ratio(P,U,T):
    e,f=P[T][:,1]-P[T][:,0],P[T][:,2]-P[T][:,0]; w=U[T]; d,c=w[:,1]-w[:,0],w[:,2]-w[:,0]; a=abs(d[:,0]*c[:,1]-d[:,1]*c[:,0]).sum(); return np.linalg.norm(np.cross(e,f),axis=1).sum()/a if a>1e-6 else 1.
def write(R,L,tex,out):
    "L = three distances, each {0: metal, 1: glass} with (points, normals, texture places, triangles)"
    v=FRAME[2]; src=open(cat(FRAME[1]),'rb').read(); S=bytearray(src[:v]); G=src[v:]; sp=lambda o:SM.u64(S,o)-SM.SYS; W=open(cat(LIKE[0]),'rb').read(); W=bytearray(W[:LIKE[1]]); wp=lambda o:SM.u64(W,o)-SM.SYS
    old,new_=(FRAME[0]+'.#dr\0').encode(),R['name'].encode()+b'.#dr\0'; assert S.count(old)==1 and len(new_)<=len(old); i=S.find(old); S[i:i+len(old)]=new_.ljust(len(old),b'\0')
    A,B=shaders(S),shaders(W); assert [SM.u32(S,x) for x in A]==[SM.u32(W,x) for x in B]==[0xBCF03FC1,0xE3BA3129]; done={}
    pal=sp(slots(S,A[0])[PAL_])
    for i,(x,y) in enumerate(zip(A,B)):
        a,n,ta=numbers(S,x); b,m,tb=numbers(W,y); assert n==m and ta==tb; S[a:a+n]=W[b:b+n]      # every shader number as on the game's still watch
        sx,sy=slots(S,x),slots(W,y); assert set(sx)==set(sy)
        for h,o in sx.items():
            q=SM.u64(W,sy[h])
            if not q: struct.pack_into('<Q',S,o,0); continue      # an empty place (palette) stays empty
            r=wp(wp(sy[h])+0x30); want=tex[h] if i==0 and h in tex else ('%016x'%SM.u64(W,r+8),SM.u32(W,r-8)); assert SM.u64(S,o),hex(h); t=sp(sp(o)+0x30); assert done.setdefault(t,want)==want,('one picture record, two pictures',hex(h),done[t],want)
            struct.pack_into('<Q',S,t+8,int(want[0],16)); struct.pack_into('<I',S,t-8,want[1])
    q=sp(pal+0x30); oh,oj=bytes(S[q+8:q+16]),bytes(S[q-8:q-4]); pn=R['name']+'_pal'; S[:]=S.replace(oh,struct.pack('<Q',name64(pn))).replace(oj,struct.pack('<I',joaat(pn)))      # the frame's own small colour table stays in the file, unused, white, under a name of ours
    tab=sp(0xB0); L0,L3,L4=sp(tab),sp(tab+0x30),sp(tab+0x40); new={}; box=[np.array([9e9]*3),np.array([-9e9]*3)]; fm=set()
    for li in range(3):
        model=sp(sp(sp(0x50+8*li))); geos=sp(model+8); assert SM.u16(S,model+0x10)==2; bx=sp(model+0x18); si=sp(model+0x20); ml=[np.array([9e9]*3),np.array([-9e9]*3)]
        for gi in range(2):
            g=SM.Part(S,G,sp(geos+8*gi)); s=SM.u16(S,si+2*gi); assert g.fmt not in fm; fm.add(g.fmt); P,N,U,T=L[li][s]
            U2=None
            if s==1: U=np.tile(GUV,(len(P),1)); U2=np.tile(GUV2,(len(P),1))
            else: U=np.where(abs(U)>=3.99,U-np.round(U),U)
            new[g.vd],new[g.id],q=geo(S,G,g,P,N,U,T,U2); lo,hi=q.min(0),q.max(0); struct.pack_into('<8f',S,bx+32*(gi+1),*lo,lo[0],*hi,hi[0]); ml=[np.minimum(ml[0],lo),np.maximum(ml[1],hi)]
            k=2*li+gi; assert struct.unpack_from('<2H',S,L3+4*k)==(k,k+1); struct.pack_into('<20f',S,L4+80*k,*(lo-.001),0,*(hi+.001),0,1,0,0,0,0,1,0,0,0,0,1,0); struct.pack_into('<4f',S,L0+16*k,ratio(P,U,T),1. if s==1 else 0.,0,0)
        struct.pack_into('<8f',S,bx,*ml[0],ml[0][0],*ml[1],ml[1][0]); box=[np.minimum(box[0],ml[0]),np.maximum(box[1],ml[1])]
    lo,hi=box[0]-.001,box[1]+.001; mid=(lo+hi)/2; r=math.dist(lo,hi)/2; struct.pack_into('<4f',S,0x20,*mid,r); struct.pack_into('<3f',S,0x30,*lo); struct.pack_into('<3f',S,0x40,*hi); struct.pack_into('<2f',S,0x70,*FAR)
    po=[o for o in range(0,len(S)-7,8) if SM.u32(S,o)==0x982 and SM.GFX<=SM.u64(S,o+8)<SM.GFX+len(G)]; assert len(po)==1,po; po=po[0]; new[SM.u64(S,po+8)-SM.GFX]=b'\xff'*4*(SM.u32(S,po-8)//4)
    ptrs=[o for o in range(0,len(S)-7,8) if SM.GFX<=SM.u64(S,o)<SM.GFX+len(G)]; Q=sorted({SM.u64(S,o)-SM.GFX for o in ptrs}); assert set(Q)==set(new),(Q,sorted(new)); o2=bytearray(); to={}
    for t in Q: o2+=bytes(-len(o2)%16); to[t]=len(o2); o2+=new[t]
    S+=bytes(OUTV-len(S)); o2+=bytes(-len(o2)%0x10000)
    for o in ptrs: struct.pack_into('<Q',S,o,SM.GFX+to[SM.u64(S,o)-SM.GFX])
    open(out,'wb').write(bytes(S)+bytes(o2)); return dict(name=R['name'],item=R['item'],key64='%016x'%name64(R['name']),virtual=len(S),bytes=len(S)+len(o2),points=len(L[0][0][0]),triangles=len(L[0][0][3]),middle=len(L[1][0][3]),far=len(L[2][0][3]),glass=[len(x[1][3]) for x in L],box=[lo.round(4).tolist(),hi.round(4).tolist()],open_edges=0.,two_sided=False,baked=True,pictures={'%08X'%k:x[0] for k,x in tex.items()})
def build(R,L,outdir):
    tex={D_:(R['tex']['d'],R['joaat']['d']),N_:(R['tex']['n'],R['joaat']['n']),S_:(R['tex']['s'],R['joaat']['s']),X_:(SI.FLAT,0xb2307b84)}; return write(R,L,tex,outdir+'/'+R['name']+'.zdr')
