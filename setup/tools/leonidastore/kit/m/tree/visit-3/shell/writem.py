"""writem.py: any of our meshes -> a .zdr of the game that names the game's own pictures and carries its own small palette. From ingame/shell/writez.py (that way of writing was seen in the game).
Frame of every file = the stock room shell ds32_rfa3b_roomshell_1: exactly 4 parts of one shader, 10 boxes, 16 colours, virtual size 11,408. fit() brings a room into that form.
python writem.py -> out/shell/<name>.zdr for every room + out/shell/models.json. Works on the player's own files; out/ holds game data: never ship it."""
import sys,json,struct,math,os; sys.dont_write_bytecode=True
H=os.path.dirname(os.path.abspath(__file__)); T_='@W@/m/tree'
sys.path[:0]=[H,T_+'/ingame/shell','@W@/a/store-interior-2/tool','@W@/a/store-interior-2/work']
import numpy as np, sign_model as SM, zdr, pieces
from n64 import name64,joaat
import geo
MATS,TILE=geo.MATS,geo.TILE; FRAME='ds32_rfa3b_roomshell_1'; PRE='ws_effete_'
TINT,DIFF=0x2C8D7182,0xC8E8C282; lin=lambda c:(np.asarray(c,float)/255)**2.2
_f={}; _m={}
def srcfile(m):
    f=MATS[m]['file']
    if f not in _f: _f[f]=zdr.load(open(H+'/src/'+f,'rb').read(),MATS[m]['virtual'])
    return _f[f]
def mean(m):
    if m not in _m: from PIL import Image; _m[m]=lin(np.asarray(Image.open(MATS[m].get('png') or H+'/tex/'+(MATS[m].get('shown') or MATS[m]['pic'])+'.png').convert('RGB'),float).reshape(-1,3)).mean(0)
    return _m[m]
def colour(m,h):
    c=[int(h[i:i+2],16) for i in(1,3,5)]
    return tuple(c) if h[0]=='*' else tuple(int(v) for v in (np.clip(lin(c)/mean(m),0,1)**(1/2.2)*255).round())
# ---- pieces copied from writez.py
def names(z,s):
    S,at=z.S,s['at']; t,tx=z.V(at+0x20),z.V(at+0x10); return {z.U(t+8+8*k):z.V(z.V(tx+8*(z.U(t+12+8*k)>>2))+0x30) for k in range(s['nt']) if z.V(tx+8*(z.U(t+12+8*k)>>2)) is not None}
def octenc(n):
    a=abs(n[0])+abs(n[1])+abs(n[2]); x,y,z=n[0]/a,n[1]/a,n[2]/a
    if z<0: x,y=(1-abs(y))*math.copysign(1,x),(1-abs(x))*math.copysign(1,y)
    return round((x*.5+.5)*1023),round((y*.5+.5)*1023)
def octdec(a,b):
    x,y=a/1023*2-1,b/1023*2-1; z=1-abs(x)-abs(y)
    if z<0: x,y=x-math.copysign(-z,x),y-math.copysign(-z,y)
    l=math.sqrt(x*x+y*y+z*z); return np.array((x/l,y/l,z/l))
def nword(n,T,hand):
    a,b=octenc(n); x,y,z=octdec(a,b); g=1. if z>=0 else -1.; k=-1/(g+z); e1=np.array((1+g*x*x*k,g*x*y*k,-g*x)); e2=np.array((x*y*k,g+y*y*k,-y))
    return 1<<31|hand<<30|(round(-math.degrees(math.atan2(T@e2,T@e1))*1024/360)&1023)<<20|b<<10|a
def tangents(p,uv,n,t):
    q,w=p[t],uv[t]; e1,e2=q[:,1]-q[:,0],q[:,2]-q[:,0]; d1,d2=w[:,1]-w[:,0],w[:,2]-w[:,0]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(abs(r)<1e-12,1e-12,r)[:,None]
    T=(e1*d2[:,1:]-e2*d1[:,1:])/r; B=(e2*d1[:,:1]-e1*d2[:,:1])/r; A=np.linalg.norm(np.cross(e1,e2),axis=1)[:,None]; st,sb=np.zeros_like(p),np.zeros_like(p)
    for k in range(3): np.add.at(st,t[:,k],T*A); np.add.at(sb,t[:,k],B*A)
    st-=n*(st*n).sum(1,keepdims=True); l=np.linalg.norm(st,axis=1,keepdims=True); st=np.where(l>1e-9,st/np.maximum(l,1e-9),0); return st,((np.cross(n,st)*sb).sum(1)>0).astype(int)
# ---- fit into the frame
def cut(s,tris):
    q=geo.Part(s.name); use=sorted({i for k in tris for i in s.t[k]}); new={o:n for n,o in enumerate(use)}
    for a in('p','n','uv','c'): setattr(q,a,[getattr(s,a)[i] for i in use])
    q.t=[tuple(new[i] for i in s.t[k]) for k in tris]; return q
def fit(parts):
    """parts of at most 4 materials -> exactly 4 parts, 10 boxes in all (s.b), colours as columns of one palette"""
    P=[s for s in parts if s.t]; assert 0<len(P)<=4,[s.name for s in P]; mid=lambda s,k,a:sum(s.p[i][a] for i in s.t[k])/3
    def span(s,g): r=[max(s.p[i][a] for k in g for i in s.t[k])-min(s.p[i][a] for k in g for i in s.t[k]) for a in range(3)]; return max(r),r.index(max(r))
    def halve(s,g): a=span(s,g)[1]; g=sorted(g,key=lambda k:mid(s,k,a)); h=len(g)//2; return g[:h],g[h:]
    while sum(len(s.t) for s in P)<10:                                                                # ten boxes need ten triangles: a small body left alone in its model gets its largest triangle cut in three round the middle, in the same plane
        j,k=max(((j,k) for j,s in enumerate(P) for k in range(len(s.t))),key=lambda v:span(P[v[0]],[v[1]])[0]); s=P[j]=cut(P[j],range(len(P[j].t))); a,b,c=s.t[k]; m=len(s.p); v=np.array([s.n[i] for i in(a,b,c)],float).sum(0)
        s.p.append(tuple(float(sum(s.p[i][x] for i in(a,b,c))/3) for x in range(3))); s.n.append(tuple(map(float,v/np.linalg.norm(v)))); s.uv.append(tuple(float(sum(s.uv[i][x] for i in(a,b,c))/3) for x in range(2))); s.c.append(s.c[a]); s.t[k:k+1]=[(a,b,m),(b,c,m),(c,a,m)]
    while len(P)<4: j=max(range(len(P)),key=lambda j:len(P[j].t)); a,b=halve(P[j],list(range(len(P[j].t)))); P[j:j+1]=[cut(P[j],a),cut(P[j],b)]
    L=[[list(range(len(s.t)))] for s in P]
    while sum(map(len,L))<10: j,i=max(((j,i) for j,l in enumerate(L) for i,g in enumerate(l) if len(g)>1),key=lambda v:span(P[v[0]],L[v[0]][v[1]])[0]); L[j][i:i+1]=halve(P[j],L[j][i])
    for s,l in zip(P,L):
        s.b=[0]*len(s.t)
        for n,g in enumerate(l):
            for k in g: s.b[k]=n
    C=sorted({(s.name,h) for s in P for h in s.c}); val=[colour(*c) for c in C]; pal=sorted(set(val)); assert len(pal)<=16,(len(pal),C)
    for s in P: s.col=[pal.index(val[C.index((s.name,h))]) for h in s.c]
    return P,pal
SWAP={('carpet',0x739e3d0d),('plainwood',0x739e3d0d)}                          # 15776af769bb2c21 lies in no picture store: the neutral one that most of the materials name (59932052cc65cbee, taken from the marble)
def neutral(h): z=srcfile('marble'); q=next(q for q in z.sh if q['tex'].get(DIFF)==int(MATS['marble']['pic'],16)); return z,names(z,q)[h]
def swapped(m,h):
    """a picture of another game material in this slot (mats.json 'swap': slot -> [file, virtual, its colour picture])"""
    f,v,d=MATS[m]['swap']['%08X'%h]
    if f not in _f: _f[f]=zdr.load(open(H+'/src/'+f,'rb').read(),v)
    z=_f[f]; q=next(q for q in z.sh if q['name']==0x512937b5 and q['tex'].get(DIFF)==int(d,16)); return z,names(z,q)[h]
def picof(m): return name64(MATS[m]['own']) if 'own' in MATS[m] else int(MATS[m].get('shown') or MATS[m]['pic'],16)
def write(name,PS,pal,out):
    src=open(H+'/src/'+FRAME+'.zdr','rb').read(); v=MATS_V; z=zdr.load(src,v); S=bytearray(src[:v]); G=src[v:]; sp=lambda o:SM.u64(S,o)-SM.SYS
    old=b'ds32_rfa3b_roomshell_1.#dr\0'; i=S.find(old); assert S.count(old)==1 and len(name)<=22; S[i:i+len(old)]=(name.encode()+b'.#dr\0').ljust(len(old),b'\0')
    model=sp(sp(sp(0x50))); boxes=sp(model+0x18); new={}; allp=np.concatenate([np.array(s.p) for s in PS]); tab=sp(0xB0); L3,L4,L0=sp(tab+0x30),sp(tab+0x40),sp(tab); nbox=0; assert SM.u16(S,tab+0x48)==10
    for gi,s in enumerate(PS):
        g=SM.Part(S,G,z.geo[gi]['at']); sh=z.sh[z.geo[gi]['shader']]; assert z.geo[gi]['shader']==gi; y=srcfile(s.name); diff=int(MATS[s.name]['pic'],16)
        m=next(q for q in y.sh if q['name']==sh['name'] and q['tex'].get(DIFF)==diff and q['table']==sh['table'] and z.S[z.V(sh['at']+0x20):z.V(sh['at']+0x20)+8+8*sh['na']]==y.S[y.V(q['at']+0x20):y.V(q['at']+0x20)+8+8*sh['na']])
        ta=z.V(sh['at']+0x20); n=sh['na']; a,b=z.V(sh['at']+8)+8,y.V(m['at']+8)+8; size=max((z.U(ta+12+8*k)>>8&0x1FF)+4*(z.U(ta+12+8*k)>>22&7) for k in range(sh['nt'],n) if z.U(ta+8+8*k)!=0xa6b9e97a); S[a:a+size]=y.S[b:b+size]
        A,B=names(z,sh),names(y,m)
        for h,o in A.items():
            if h==TINT: S[o+8:o+16]=struct.pack('<Q',name64(name+'_pal')); S[o-8:o-4]=struct.pack('<I',joaat(name+'_pal'))
            elif h==DIFF and 'own' in MATS[s.name]: S[o+8:o+16]=struct.pack('<Q',picof(s.name)); S[o-8:o-4]=struct.pack('<I',joaat(MATS[s.name]['own']))      # a picture of ours, from ttdb_props
            else:
                Y,Q_=swapped(s.name,h) if '%08X'%h in MATS[s.name].get('swap',{}) else (y,B[h]) if (MATS[s.name].get('base',s.name),h) not in SWAP else neutral(h)
                S[o+8:o+16]=Y.S[Q_+8:Q_+16]; S[o-8:o-4]=Y.S[Q_-8:Q_-4]
        p,nn,uv,t=np.array(s.p,float),np.array(s.n,float),np.array(s.uv,float),np.array(s.t); g.head=bytearray(g.head); uv-=np.floor(uv.min(0))      # near 0: numbers stay exact
        for k in range(3):
            q=p[:,g.order[k]]; lo=math.floor(q.min()*1024)/1024; struct.pack_into('<f',g.head,0x60+4*k,lo); struct.pack_into('<f',g.head,0x70+4*k,max((q.max()-lo)/((1<<(24,24,16)[k])-2),1e-9))
        g.lo,g.scale=struct.unpack_from('<3f',g.head,0x60),struct.unpack_from('<3f',g.head,0x70)
        T,hand=tangents(p,uv,nn,t); st={0:[g.pack(q) for q in p],4:[struct.pack('<I',nword(a_,b_,int(c))) for a_,b_,c in zip(nn,T,hand)],24:[struct.pack('<4B',0,255,c,0) for c in s.col],28:[struct.pack('<2f',*q) for q in uv]}; st[29]=st[28]
        assert [k for k,*_ in g.slots]==[0,4,24,28,29] and all(x is not None for x in st[0])
        n=len(p); vb=bytearray(g.head); off={}; at=128; was={o:k for k,o,*_ in g.slots}
        for k,o,w,_ in g.slots: off[k]=at; at+=n*w
        for w in range(0,92,4):
            x=SM.u32(vb,w)
            if x: struct.pack_into('<I',vb,w,off[was[x>>7]]<<7|x&127)
        for k in off: vb+=b''.join(st[k])
        order=np.argsort(np.array(s.b),kind='stable'); tr=[tuple(int(q) for q in t[j]) for j in order]; pos=[g.unpack(b_) for b_ in st[0]]; ib,nc,nt,nr=SM.clusters(pos,tr); assert nr<65536 and nc<2048,(nr,nc)
        for k,o in off.items(): struct.pack_into('<I',S,g.fmt+4*k,o)
        words=sum(w for _,_,w,_ in g.slots)//4; struct.pack_into('<I',S,g.fmt+0x138,n<<10|words<<4|SM.u32(S,g.fmt+0x138)&15)
        struct.pack_into('<I',S,g.vb+8,len(vb)//4); struct.pack_into('<I',S,g.ib+8,len(ib)//4); struct.pack_into('<II',S,g.desc+8,nc|nt<<16,nr<<8); struct.pack_into('<Q',S,g.at+0x30,SM.fnv(bytes(vb)+ib)&~0xFF); new[g.vd]=bytes(vb); new[g.id]=ib
        P=np.array(pos); lo,hi=P.min(0),P.max(0); struct.pack_into('<8f',S,boxes+32*(gi+1),*lo,lo[0],*hi,hi[0]); a2=TILE[s.name]**2; struct.pack_into('<4f',S,L0+16*gi,a2,a2,0,0); first=nbox
        for k in sorted(set(s.b)): q=P[np.unique(t[np.array(s.b)==k])]; struct.pack_into('<20f',S,L4+80*nbox,*(q.min(0)-.002),0,*(q.max(0)+.002),0,1,0,0,0,0,1,0,0,0,0,1,0); nbox+=1
        struct.pack_into('<2H',S,L3+4*gi,first,nbox)
    assert nbox==10,nbox
    lo,hi=allp.min(0)-.001,allp.max(0)+.001; mid=(lo+hi)/2; struct.pack_into('<4f',S,0x20,*mid,math.dist(lo,hi)/2); struct.pack_into('<3f',S,0x30,*lo); struct.pack_into('<3f',S,0x40,*hi); struct.pack_into('<8f',S,boxes,*lo,lo[0],*hi,hi[0])
    oh,oj=struct.pack('<Q',0xf85ded0c0c0bfbb1),struct.pack('<I',0x582616b6); nh,nj=struct.pack('<Q',name64(name+'_pal')),struct.pack('<I',joaat(name+'_pal')); assert S.count(oh)==S.count(oj)==1; S[:]=S.replace(oh,nh).replace(oj,nj)
    to=0x1920; q=SM.u64(S,to+0x18)-SM.GFX; assert SM.u32(S,to+8)==64 and SM.u16(S,to+0x38)==0x14; new[q]=b''.join(bytes(c)+b'\xff' for c in pal).ljust(64,b'\xff')
    ptrs=[o for o in range(0,len(S)-7,8) if SM.GFX<=SM.u64(S,o)<SM.GFX+len(G)]; T=sorted({SM.u64(S,o)-SM.GFX for o in ptrs}); assert set(T)==set(new),(T,list(new)); o2=bytearray(); to={}
    for t in T: o2+=bytes(-len(o2)%16); to[t]=len(o2); o2+=new[t]
    S+=bytes(11408-len(S)); used=len(o2); o2+=bytes(-len(o2)%0x10000)
    for o in ptrs: struct.pack_into('<Q',S,o,SM.GFX+to[SM.u64(S,o)-SM.GFX])
    open(out,'wb').write(pieces.pieces(bytes(S)+bytes(o2),len(S))); return dict(name=name,key64=f'{name64(name):016x}',joaat=f'{joaat(name):08x}',virtual=len(S),physical=len(o2),used=used,points=len(allp),triangles=sum(len(s.t) for s in PS),box=[lo.tolist(),hi.tolist()],materials=[s.name for s in PS],pictures=sorted({f'{picof(s.name):016x}' for s in PS}))
MATS_V=11392
def models(D):
    """room -> models of at most four materials"""
    o={}
    for k,R in D.items():
        L=[p for p in R.parts.values() if p.t]; L.sort(key=lambda p:-len(p.t)); n=math.ceil(len(L)/4)
        for i in range(n): o[PRE+k+(f'_{i+1}' if n>1 else '')]=(k,L[i::n])
    return o
def main():
    import room; D,G,_=room.build(); os.makedirs(H+'/out/shell',exist_ok=True); J=[]
    for f in os.listdir(H+'/out/shell'): os.remove(H+'/out/shell/'+f)
    for n,(k,L) in models(D).items(): P,pal=fit(L); j=write(n,P,pal,f'{H}/out/shell/{n}.zdr'); j['room']=k; J.append(j)
    json.dump(J,open(H+'/out/shell/models.json','w'),indent=1); print(len(J),'models',sum(j['triangles'] for j in J),'triangles',sum(j['virtual']+j['physical'] for j in J)//1024,'KB'); return J
if __name__=='__main__': main()
