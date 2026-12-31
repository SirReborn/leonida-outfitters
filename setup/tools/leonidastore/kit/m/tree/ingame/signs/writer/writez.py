"""python writez.py -> out/ws_store_shell.zdr : our mesh in a .zdr that names the game's pictures and carries our own colour palette.
Frame of the file = the structures of a stock room shell with four parts of one shader (ds32_rfa3b_roomshell_1): all its points, triangles, colours and texture names are replaced.
Writer pieces from store-interior-2/tool/sign_model.py (that way of writing was seen in game). Offline; needs x/ (extracts)."""
import sys,json,struct,math,os; sys.dont_write_bytecode=True
sys.path[:0]=['@W@/a/store-interior-2/tool','@W@/a/store-interior-2/work']
import numpy as np, sign_model as SM, zdr, shell
from n64 import name64,joaat
NAME='ws_store_shell'
REC={}
def rec(sub): 
    if sub not in REC:
        r=next(json.loads(l) for l in open('ls.jsonl',encoding='utf-8') if sub+'.zdr' in l); REC[sub]=(open('x/'+r['path'],'rb').read(),r['virtual'])
    return REC[sub]
# which stock material each part copies (numbers of the shader and names of the pictures): model, diffuse picture
SRC=dict(wood=('sb01_hot1b_roomshell_1',0x17cf99cef207f2f1),con=('int_tst1b_main_floors_shell',0x18fe8f5d529344fe),plaster=('nb23_apt1b_lobby_shell',0x4db5c4ea556b9dc0),tile=('tw2_10_cnv_1_gf_shop_floor_shl',0x1ece0005cb578a2b))
TINT,DIFF=0x2C8D7182,0xC8E8C282
def names(z,s):
    """parameter -> (place of the name record)"""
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
    """bits 20-29: angle of the tangent (FUNCTIONS.md, map model: normal word)"""
    a,b=octenc(n); x,y,z=octdec(a,b); g=1. if z>=0 else -1.; k=-1/(g+z); e1=np.array((1+g*x*x*k,g*x*y*k,-g*x)); e2=np.array((x*y*k,g+y*y*k,-y))
    return 1<<31|hand<<30|(round(-math.degrees(math.atan2(T@e2,T@e1))*1024/360)&1023)<<20|b<<10|a
def tangents(p,uv,n,t):
    q,w=p[t],uv[t]; e1,e2=q[:,1]-q[:,0],q[:,2]-q[:,0]; d1,d2=w[:,1]-w[:,0],w[:,2]-w[:,0]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(abs(r)<1e-12,1e-12,r)[:,None]
    T=(e1*d2[:,1:]-e2*d1[:,1:])/r; B=(e2*d1[:,:1]-e1*d2[:,:1])/r; A=np.linalg.norm(np.cross(e1,e2),axis=1)[:,None]; st,sb=np.zeros_like(p),np.zeros_like(p)
    for k in range(3): np.add.at(st,t[:,k],T*A); np.add.at(sb,t[:,k],B*A)
    st-=n*(st*n).sum(1,keepdims=True); l=np.linalg.norm(st,axis=1,keepdims=True); st=np.where(l>1e-9,st/np.maximum(l,1e-9),0); return st,((np.cross(n,st)*sb).sum(1)>0).astype(int)
lin=lambda c:(c/255)**2.2
def main(out='out/'+NAME+'.zdr'):
    src,v=rec('ds32_rfa3b_roomshell_1'); z=zdr.load(src,v); S=bytearray(src[:v]); G=src[v:]; sp=lambda o:SM.u64(S,o)-SM.SYS
    old=b'ds32_rfa3b_roomshell_1.#dr\0'; i=S.find(old); assert S.count(old)==1; S[i:i+len(old)]=(NAME.encode()+b'.#dr\0').ljust(len(old),b'\0')
    PS=shell.parts(); model=sp(sp(sp(0x50))); boxes=sp(model+0x18); new={}; allp=np.concatenate([np.array(s.p) for s in PS])
    tab=sp(0xB0); L3,L4,L0=sp(tab+0x30),sp(tab+0x40),sp(tab); nbox=0; assert SM.u16(S,tab+0x48)==10
    from PIL import Image; mean={}
    for gi,s in enumerate(PS):
        g=SM.Part(S,G,z.geo[gi]['at']); sh=z.sh[z.geo[gi]['shader']]; assert z.geo[gi]['shader']==gi
        # material
        sub,diff=SRC[s.name]; d2,v2=rec(sub); y=zdr.load(d2,v2); m=next(q for q in y.sh if q['name']==sh['name'] and q['tex'].get(DIFF)==diff); assert m['table']==sh['table']
        ta,tb=z.V(sh['at']+0x20),y.V(m['at']+0x20); n=sh['na']; assert z.S[ta:ta+8+8*n]==y.S[tb:tb+8+8*n],'other parameter table'
        a,b=z.V(sh['at']+8)+8,y.V(m['at']+8)+8; size=max((z.U(ta+12+8*k)>>8&0x1FF)+4*(z.U(ta+12+8*k)>>22&7) for k in range(sh['nt'],n) if z.U(ta+8+8*k)!=0xa6b9e97a); S[a:a+size]=y.S[b:b+size]
        A,B=names(z,sh),names(y,m)
        for h,o in A.items():
            if h==TINT: S[o+8:o+16]=struct.pack('<Q',name64(NAME+'_pal')); S[o-8:o-4]=struct.pack('<I',joaat(NAME+'_pal'))
            else: S[o+8:o+16]=y.S[B[h]+8:B[h]+16]; S[o-8:o-4]=y.S[B[h]-8:B[h]-4]
        # points
        p,nn,uv,t=np.array(s.p,float),np.array(s.n,float),np.array(s.uv,float),np.array(s.t); g.head=bytearray(g.head)
        for k in range(3):
            q=p[:,g.order[k]]; lo=math.floor(q.min()*1024)/1024; struct.pack_into('<f',g.head,0x60+4*k,lo); struct.pack_into('<f',g.head,0x70+4*k,max((q.max()-lo)/((1<<(24,24,16)[k])-2),1e-9))
        g.lo,g.scale=struct.unpack_from('<3f',g.head,0x60),struct.unpack_from('<3f',g.head,0x70)
        T,hand=tangents(p,uv,nn,t); st={0:[g.pack(q) for q in p],4:[struct.pack('<I',nword(a,b,int(c))) for a,b,c in zip(nn,T,hand)],24:[struct.pack('<4B',0,255,c,0) for c in s.c],28:[struct.pack('<2f',*q) for q in uv]}; st[29]=st[28]
        assert [k for k,*_ in g.slots]==[0,4,24,28,29] and all(x is not None for x in st[0])
        n=len(p); vb=bytearray(g.head); off={}; at=128; was={o:k for k,o,*_ in g.slots}
        for k,o,w,_ in g.slots: off[k]=at; at+=n*w
        for w in range(0,92,4):
            x=SM.u32(vb,w)
            if x: struct.pack_into('<I',vb,w,off[was[x>>7]]<<7|x&127)
        for k in off: vb+=b''.join(st[k])
        # triangles in the order of their boxes, so that a group stays near together
        order=np.argsort(np.array(s.b),kind='stable'); tr=[tuple(int(q) for q in t[j]) for j in order]; pos=[g.unpack(b) for b in st[0]]; ib,nc,nt,nr=SM.clusters(pos,tr)
        for k,o in off.items(): struct.pack_into('<I',S,g.fmt+4*k,o)
        words=sum(w for _,_,w,_ in g.slots)//4; struct.pack_into('<I',S,g.fmt+0x138,n<<10|words<<4|SM.u32(S,g.fmt+0x138)&15)
        struct.pack_into('<I',S,g.vb+8,len(vb)//4); struct.pack_into('<I',S,g.ib+8,len(ib)//4); struct.pack_into('<II',S,g.desc+8,nc|nt<<16,nr<<8); struct.pack_into('<Q',S,g.at+0x30,SM.fnv(bytes(vb)+ib)&~0xFF); new[g.vd]=bytes(vb); new[g.id]=ib
        P=np.array(pos); lo,hi=P.min(0),P.max(0); struct.pack_into('<8f',S,boxes+32*(gi+1),*lo,lo[0],*hi,hi[0]); a2=shell.TILE[s.name]**2; struct.pack_into('<4f',S,L0+16*gi,a2,a2,0,0)
        first=nbox
        for k in sorted(set(s.b)):
            q=P[np.unique(t[np.array(s.b)==k])]; struct.pack_into('<20f',S,L4+80*nbox,*(q.min(0)-.002),0,*(q.max(0)+.002),0,1,0,0,0,0,1,0,0,0,0,1,0); nbox+=1
        struct.pack_into('<2H',S,L3+4*gi,first,nbox)
    assert nbox==10,nbox
    lo,hi=allp.min(0)-.001,allp.max(0)+.001; mid=(lo+hi)/2; struct.pack_into('<4f',S,0x20,*mid,math.dist(lo,hi)/2); struct.pack_into('<3f',S,0x30,*lo); struct.pack_into('<3f',S,0x40,*hi); struct.pack_into('<8f',S,boxes,*lo,lo[0],*hi,hi[0])
    # the palette's own record and any other place that names the old one
    oh,oj=struct.pack('<Q',0xf85ded0c0c0bfbb1),struct.pack('<I',0x582616b6); nh,nj=struct.pack('<Q',name64(NAME+'_pal')),struct.pack('<I',joaat(NAME+'_pal')); print('palette names left to change',S.count(oh),S.count(oj)); assert S.count(oh)==S.count(oj)==1; S[:]=S.replace(oh,nh).replace(oj,nj)
    # our palette: 16 columns, one row
    to=0x1920; pal=SM.u64(S,to+0x18)-SM.GFX; assert SM.u32(S,to+8)==64 and SM.u16(S,to+0x38)==0x14
    row=b''
    from texget import get
    M=lin(np.asarray(Image.open(get(SRC['plaster'][1])).convert('RGB'),float).reshape(-1,3)).mean(0)
    for n,h in shell.PAL:
        c=np.array([int(h[i:i+2],16) for i in(0,2,4)],float)
        if n in('green','rose'): c=np.minimum((lin(c)/M),1)**(1/2.2)*255
        row+=bytes(int(round(x)) for x in c)+b'\xff'
    new[pal]=row.ljust(64,b'\xff')
    ptrs=[o for o in range(0,len(S)-7,8) if SM.GFX<=SM.u64(S,o)<SM.GFX+len(G)]; T=sorted({SM.u64(S,o)-SM.GFX for o in ptrs}); assert set(T)==set(new),(T,list(new)); o2=bytearray(); to={}
    for t in T: o2+=bytes(-len(o2)%16); to[t]=len(o2); o2+=new[t]
    S+=bytes(16)      # virtual size 11,408 = that of the entry the archive tool takes as its pattern (int_clt_2_gfa_chnge_room); it only takes the same size
    used=len(o2); o2+=bytes(-len(o2)%0x10000)
    for o in ptrs: struct.pack_into('<Q',S,o,SM.GFX+to[SM.u64(S,o)-SM.GFX])
    os.makedirs('out',exist_ok=True); open(out,'wb').write(bytes(S)+bytes(o2)); json.dump(dict(name=NAME,key64=f'{name64(NAME):016x}',joaat=f'{joaat(NAME):08x}',virtual=len(S),physical=len(o2),used=used,box=[lo.tolist(),hi.tolist()],pictures={k:f'{b:016x}' for k,(a,b) in SRC.items()}),open('out/shell.json','w'),indent=1); print(len(S)+len(o2),'bytes, physical used',used,'key',f'{name64(NAME):016x}','box',lo.round(3),hi.round(3))
if __name__=='__main__': main()
