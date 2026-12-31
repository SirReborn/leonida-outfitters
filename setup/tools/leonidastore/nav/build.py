"""polys.json + ties + the player's own four cells -> four new cells (out/). No game bytes in our tables."""
import json,math,struct,collections,sys,os,heapq
import numpy as np
import znv,geo
u=struct.unpack_from; NONE=0xffffffff; F24,F24S=0x120c,0x880c            # floor of a stock clothes shop; its stitch
def build(cells,J,ties,out=None):
    """cells {(x,y): bytes} -> {(x,y): bytes}"""
    C={k:znv.read(d) for k,d in cells.items()}; S={k:geo.polys(c) for k,c in C.items()}; W=J['corners']; cell=lambda x,y:(256+math.floor(x/128),256+math.floor(y/128))
    ours=collections.defaultdict(list)
    for q in J['polys']: m=[sum(W[i][a] for i in q)/len(q) for a in(0,1)]; ours[cell(*m)].append(q)
    key=lambda v:(round(v[0],3),round(v[1],3)); num={key(w):i for i,w in enumerate(W)}
    # stock edges that are shared now: (cell, polygon, edge) -> corners of ours along it, in the edge's direction
    cut=collections.defaultdict(list)
    def place(ce,a,b):                                             # by place, never by number: holds for a swapped cell and another build too
        r=[]
        for p in S[ce]:
            if p.n<3 or p.f[0]&0x8000 or (p.v[:,:2].max(0)<np.minimum(a[:2],b[:2])-.05).any() or (p.v[:,:2].min(0)>np.maximum(a[:2],b[:2])+.05).any(): continue
            for j in range(p.n):
                if u('<H',C[ce].E[p.s+j],4)[0]!=0xffff: continue
                x,y=p.v[j],p.v[(j+1)%p.n]; d=y-x; L=float(np.hypot(*d[:2]))
                if L<.01: continue
                t=[float((np.array(q[:2])-x[:2])@d[:2])/L for q in(a,b)]; h=[abs(float(d[0]*(q[1]-x[1])-d[1]*(q[0]-x[0])))/L for q in(a,b)]
                if max(h)<.02 and -.02<=t[0]<t[1]<=L+.02 and abs(x[2]+d[2]*t[0]/L-a[2])<.3: r.append((max(h)+max(0,-t[0])+max(0,t[1]-L),p.k,j))
        assert r,('the pavement edge is not where it was',ce,a,b); return min(r)[1:]
    for ce,a,b in ((tuple(t[0]),t[-2],t[-1]) for t in ties):
        if ce in C: cut[(ce,*place(ce,a,b))].append((num[key(a)],num[key(b)]))
    res={}
    # free edges after the change, for the room round every corner
    fr=[]; fr0=[]; mark={}
    for ce in C:
        c=C[ce]
        for p in S[ce]:
            if p.n<3 or p.f[0]&0x8000: continue
            for j in range(p.n):
                e=u('<I4H',c.E[p.s+j]); a,b=p.v[j],p.v[(j+1)%p.n]
                if e[1]==0xffff and -425<a[0]<-345 and 2150<a[1]<2215:
                    fr0.append((*a,*b)); t=cut.get((ce,p.k,j))
                    if not t: fr.append((*a,*b)); continue
                    q=tuple(a); 
                    for i0,i1 in sorted(t,key=lambda s:math.dist(W[s[0]][:2],a[:2])):
                        if math.dist(W[i0][:2],q[:2])>.02: fr.append((*q,*W[i0]))
                        q=tuple(W[i1])
                    if math.dist(q[:2],b[:2])>.02: fr.append((*q,*b))
    E0={}
    for ce,Q in ours.items():
        for q in Q:
            for a,b in zip(q,q[1:]+q[:1]): E0[a,b]=ce
    tied={(b,a) for t in cut.values() for a,b in t}
    for (a,b) in E0:
        if (b,a) not in E0 and (a,b) not in tied: fr.append((*W[a],*W[b]))
    fr,fr0=np.array(fr),np.array(fr0)
    def room(v,F):
        a,b=F[:,:3],F[:,3:]; d=(b-a)[:,:2]; t=np.clip(((v[0]-a[:,0])*d[:,0]+(v[1]-a[:,1])*d[:,1])/np.maximum((d**2).sum(1),1e-9),0,1); q=a+(b-a)*t[:,None]; r=np.hypot(q[:,0]-v[0],q[:,1]-v[1]); r[np.abs(q[:,2]-v[2])>1.5]=99; return float(r.min())
    r8=lambda d:min(255,int(d*32+.01))
    # way to the nearest marked polygon, carried in from the pavement at the ties
    way={}; h=[]
    for (ce,k,j),t in cut.items():
        c,p=C[ce],S[ce][k]
        for i in {i for s in t for i in s}:
            w=min((u('<H',c.E[p.s+m],6)[0]>>8)/32+math.dist(p.v[m][:2],W[i][:2]) if u('<H',c.E[p.s+m],6)[0]>>8<255 else 99 for m in range(p.n)); heapq.heappush(h,(w,i))
    nb=collections.defaultdict(set)
    for Q in ours.values():
        for q in Q:
            for a in q: nb[a]|=set(q)-{a}
    while h:
        d,i=heapq.heappop(h)
        if i in way: continue
        way[i]=d
        for n in nb[i]:
            if n not in way: heapq.heappush(h,(d+math.dist(W[i],W[n]),n))
    for ce,c in C.items():
        P=S[ce]; cid=ce[0]+512*ce[1]; assert cid==u('<I',c.head,0xc8)[0]; o,e=geo.org(c); n0=1+max(p.k for p in P if not p.f[0]&0x8000); ns=len(P)-n0; Q=ours.get(ce,[])
        # stitches of ours: on every side of the cell, runs of our edges inside one 4 m piece
        ed={}; 
        for i,q in enumerate(Q):
            for j in range(len(q)): ed[q[j],q[(j+1)%len(q)]]=(i,j)
        runs=[]; X=[o[0],o[0]+128,o[1],o[1]+128]
        for sd,ax in enumerate((0,0,1,1)):
            z=[(a,b) for a,b in ed if (b,a) not in ed and abs(W[a][ax]-X[sd])<.003 and abs(W[b][ax]-X[sd])<.003 and (b,a) in E0]; z.sort(key=lambda s:min(W[s[0]][1-ax],W[s[1]][1-ax])); cur=[]
            for s in z:
                lo=lambda t:min(W[t[0]][1-ax],W[t[1]][1-ax]); hi=lambda t:max(W[t[0]][1-ax],W[t[1]][1-ax])
                if cur and abs(hi(cur[-1])-lo(s))<.003 and abs(lo(s)/4-round(lo(s)/4))>.001: cur.append(s)
                else:
                    if cur: runs.append((ax,cur))
                    cur=[s]
            if cur: runs.append((ax,cur))
        n1=n0+len(Q); new=lambda k:k if k<n0 or k==0xffff else k+len(Q); V=list(c.V); I=[];E=[];PL=[]; vn={}
        def corner(i):
            if i not in vn:
                w=W[i]; q=[round((w[a]-o[a])/e[a]*65535) for a in range(3)]; assert all(0<=x<=65535 for x in q); b=struct.pack('<3H',*q); vn[i]=len(V); V.append(b)
            return vn[i]
        byt=lambda i:r8(room(W[i],fr))|min(255,int(way.get(i,99)*32))<<8
        def polygon(b,idx,ed_,f24=None,x=None,links=None):
            s=len(I); I.extend(idx); E.extend(ed_); k=len(PL); b=bytearray(b); assert len(idx)<16; struct.pack_into('<I',b,4,s<<4|len(idx)); struct.pack_into('<I',b,36,u('<I',b,36)[0]&~0xff|k//(znv.PG//44)); PL.append(bytes(b))
        st_of={}                                    # our edge -> number of its stitch
        for r,(ax,z) in enumerate(runs):
            for s in z: st_of[s]=n1+ns+r
        tie_of={}
        def stock(p):
            idx=[];er=[]
            for j in range(p.n):
                e=bytearray(c.E[p.s+j]); t=u('<H',e,4)[0]
                if u('<I',e,0)[0]==cid: struct.pack_into('<H',e,4,new(t))
                if t==0xffff or True:
                    v=p.v[j]
                    if not p.f[0]&0x8000 and -425<v[0]<-345 and 2150<v[1]<2215 and v[2]<4 and ce in {k[0] for k in cut}:
                        a,b=room(v,fr0),room(v,fr)
                        if b>a+.02: struct.pack_into('B',e,6,r8(b))
                T=cut.get((ce,p.k,j))
                if not T: idx.append(p.i[j]); er.append(bytes(e)); continue
                T=sorted(T,key=lambda s:math.dist(W[s[0]][:2],p.v[j][:2])); q=None; at=p.i[j]; row=e; pos=p.v[j]; end=p.v[(j+1)%p.n]
                for a,b in T:
                    if math.dist(W[a][:2],pos[:2])>.02: idx.append(at); er.append(bytes(row)); at=corner(a)
                    r=bytearray(row); struct.pack_into('<I',r,0,cid); struct.pack_into('<H',r,4,n0+ed[b,a][0]); struct.pack_into('<H',r,8,16)
                    if at in vn.values(): struct.pack_into('<H',r,6,byt(a))
                    idx.append(at); er.append(bytes(r)); tie_of[b,a]=new(p.k); at=corner(b); pos=W[b]; row=bytearray(e); struct.pack_into('<H',row,6,byt(b))
                if math.dist(pos[:2],end[:2])>.02: idx.append(at); er.append(bytes(row))
            return idx,er
        S1=[stock(p) for p in P]
        # a corner of ours that lies on a stock corner is that corner
        same={}
        for p in P:
            for (a,b),k in tie_of.items():
                if k==new(p.k):
                    for i in(a,b):
                        for m in range(p.n):
                            if math.dist(p.v[m][:2],W[i][:2])<.02: same[i]=p.i[m]
        mend=lambda idx:[same.get(next((k for k,v in vn.items() if v==i),None),i) if i>=len(c.V) else i for i in idx]
        for p,(idx,er) in zip(P[:n0],S1): polygon(p.b,mend(idx),er)
        run=len(c.D)
        def ourpoly(q,f24,small,nE,box=None):
            v=[W[i] for i in q]; bx=[]
            for a in range(3):
                x=[o[a]+u('<3H',V[same.get(i,corner(i))])[a]/65535*e[a] for i in q]; bx+=[math.floor(min(x)+(.003 if a<2 else 0)),math.ceil(max(x)-(.003 if a<2 else 0))]
            m=[sum(w[a] for w in v)/len(v) for a in(0,1)]; f=lambda t,lo,hi:0 if hi<=lo else max(0,min(255,int((t-lo)/(hi-lo)*256)))
            return struct.pack('<3I6h5I',cid,0,small,*bx,f24,f(m[0],bx[0],bx[1])|f(m[1],bx[2],bx[3])<<8,run<<6,0,0)
        for i,q in enumerate(Q):
            er=[]
            for j in range(len(q)):
                a,b=q[j],q[(j+1)%len(q)]; t=ed.get((b,a)); 
                if t: r=(cid,n0+t[0],byt(a),16,0)
                elif (a,b) in tie_of: r=(cid,tie_of[a,b],byt(a),16,0)
                elif (a,b) in st_of: r=(cid,st_of[a,b],byt(a),16,0)
                else: r=(NONE,0xffff,byt(a),18,0)
                er.append(struct.pack('<I4H',*r))
            ar=abs(geo.area(np.array([W[i] for i in q]))); polygon(ourpoly(q,F24,int(ar<2),None),[same.get(i,corner(i)) for i in q],er)
        for p,(idx,er) in zip(P[n0:],S1[n0:]): polygon(p.b,mend(idx),er)
        for ax,z in runs:
            # first edge = the whole run, free, running against our own edges; then back along them
            f=z if W[z[0][0]][1-ax]<W[z[0][1]][1-ax] else z[::-1]; ring=[s[0] for s in f]+[f[-1][1]]          # our direction a..z
            q=[ring[0],ring[-1]]+ring[1:-1][::-1] if False else [ring[-1],ring[0]][::-1]
            q=[ring[0]]; q=[ring[-1],ring[0]]; mids=ring[1:-1]; loop=[ring[-1],ring[0]]+mids              # start: free edge from our last corner to our first, then forward along our edges
            er=[struct.pack('<I4H',NONE,0xffff,byt(loop[0]),16,0)]
            for s in f: er.append(struct.pack('<I4H',cid,n0+ed[s][0],byt(s[0]),16,0))
            # rows go with their first corner: loop[1]=ring[0] starts f[0] ...
            polygon(ourpoly(loop,F24S,0,None),[same.get(i,corner(i)) for i in loop],er[:len(loop)])
        c.V,c.I,c.E,c.P=V,[struct.pack('<H',i) for i in I],E,PL
        L=[]
        for l in c.L:
            a,b,x,y=u('<2H2I',l,12); a=new(a) if x==cid else a; b=new(b) if y==cid else b; L.append(l[:12]+struct.pack('<2H',a,b)+l[16:])
        c.L=L
        # tree: old lists renumbered (stitches are in none), ours added where they touch the 16 m square
        def leaf(n):
            if n.ids is not None:
                n.ids=[new(i) for i in n.ids]; x0,y0,z0,_,x1,y1,z1,_=n.box; add=[]
                for i,q in enumerate(Q):
                    if clip([W[k][:2] for k in q],x0-.002,y0-.002,x1+.002,y1+.002): add.append(n0+i); z0=min(z0,*(W[k][2] for k in q)); z1=max(z1,*(W[k][2] for k in q))
                n.ids=sorted(n.ids+add); n.box=(x0,y0,z0,0.,x1,y1,z1,0.)
            for k in n.kids:
                if k: leaf(k)
            if any(n.kids): z0=min(k.box[2] for k in n.kids if k); z1=max(k.box[6] for k in n.kids if k); b=n.box; assert z0>=b[2]-.3 and z1<=b[6]+.3
            n.ib=(*n.ib[:4],min(n.ib[4],math.floor(n.box[2])),max(n.ib[5],math.ceil(n.box[6])))
        leaf(c.root); h=bytearray(c.head); struct.pack_into('<I',h,0xcc,6*len(V)+14*len(I)+44*len(PL)+32*len(L)); c.head=bytes(h)
        raw=znv.write(c); raw=znv.write(c,(len(raw)+0xffff)//0x10000*0x10000); res[ce]=raw
        print(ce,'polygons',len(P),'->',len(PL),'(ours',len(Q),'stitches',len(runs),') corners',len(c.V),'size',len(cells[ce]),'->',len(raw))
    return res
def clip(P,x0,y0,x1,y1):
    for ax,lim,s in((0,x0,1),(0,x1,-1),(1,y0,1),(1,y1,-1)):
        o=[]
        for i in range(len(P)):
            a,b=P[i-1],P[i]; da,db=(a[ax]-lim)*s,(b[ax]-lim)*s
            if (da>=0)!=(db>=0): t=da/(da-db); o.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
            if db>=0:o.append(b)
        P=o
        if not P: return False
    return True
if __name__=='__main__':
    K=[(252,272),(253,272),(252,273),(253,273)]; os.makedirs('out',exist_ok=True)
    r=build({k:open('cells/%d_%d.znv'%k,'rb').read() for k in K},json.load(open('polys.json')),json.load(open('loops.json'))['ties'])
    for k,d in r.items(): open('out/navmesh[%d][%d].znv'%k,'wb').write(d)
    for n in('burnt','intact'): d=build({K[0]:open(f'swap/{n}.znv','rb').read()},json.load(open('polys.json')),json.load(open('loops.json'))['ties'])[K[0]]; open(f'out/cti_deal_dcrl_{n}_navmesh[252][272].znv','wb').write(d)
