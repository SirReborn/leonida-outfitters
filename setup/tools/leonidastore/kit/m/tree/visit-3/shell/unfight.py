"""No two seen faces of our own bodies in one plane. grow(B, S): where a body lies in the same plane as another face that looks the same way (or less than need() before it), the body that belongs in front grows by LIFT towards the eye:
its points in that plane move out together with its side faces, so it stays closed; nothing is cut, no crack, no triangle more. In front belongs: a body before the shell's wall, else brass before other finishes, else the smaller body.
B = [dict(T=[(P,N,Q)], key=finish)], S = [(triangles (n,3,3), key)] of the shell, which never moves. Used by sections.take(); fights.py reads the built store back and finds what is left."""
import collections,hashlib
import numpy as np
LIFT=.002; NEED=.0017; CELL=.30; MOVE=.0035
def need(short): return np.clip(short/18,.0003,NEED)      # 0.1 mm for each metre one can still tell the thing from, at most 15 m: a strip 1 cm wide to 5 m
def nudge(PL,f):
    """pieces of the game and still models that lie in one plane with something: moved by 1 to 3 mm as fights.py -nudge found it in the built store (nudge.json: model, place, by)"""
    import json,os
    if not os.path.exists(f): return 0
    N={(r['model'],*r['pos']):r['by'] for r in json.load(open(f))}; c=0
    for p in PL:
        b=N.get((p['model'],*[round(float(v),3) for v in p['pos']]))
        if b: p['pos']=tuple(round(float(v)+w,5) for v,w in zip(p['pos'],b)); c+=1
    return c
def pairs(T,o,n,a,lim=MOVE,skip=None,mem=None):
    """triangles of different owners, same way, planes nearer than lim, spans overlapping (own copy: the store's builder needs nothing outside its folder)"""
    got=[]; c=T.mean(1); new={}      # mem: answers of the round before, by the group's own triangles and owners; a group in which nothing moved is not worked out again
    for sh in(0,.5):
        q=np.floor(n/.02+sh+1e-6).astype(np.int64); key=((q[:,0]+64)*200+(q[:,1]+64))*200+q[:,2]+64; od=np.argsort(key,kind='stable'); b=np.flatnonzero(np.r_[True,np.diff(key[od])!=0,True])
        for s,e in zip(b[:-1],b[1:]):
            if e-s<2: continue
            I=od[s:e]
            if (o[I]==o[I[0]]).all(): continue
            if mem is not None:
                h=hashlib.blake2b(T[I].tobytes()+o[I].tobytes(),digest_size=16).digest(); z=mem.get(h)
                if z is not None:
                    new[h]=z
                    for A,B in z: X,Y=I[A],I[B]; got.append(np.unique(np.minimum(X,Y)*(1<<32)+np.maximum(X,Y)))
                    continue
                z=new[h]=[]
            N=n[I].mean(0); N/=np.linalg.norm(N); u=np.cross(N,(0,0,1.) if abs(N[2])<.9 else (1.,0,0)); u/=np.linalg.norm(u); v=np.cross(N,u); d=c[I]@N; U=T[I]@u; V=T[I]@v; u0,u1,v0,v1=U.min(1),U.max(1),V.min(1),V.max(1); i0,i1,j0,j1=[np.floor(x/CELL).astype(int) for x in(u0,u1,v0,v1)]; ni,nj=i1-i0+1,j1-j0+1; m=ni*nj; r=np.repeat(np.arange(len(I)),m); w=np.arange(m.sum())-np.repeat(np.cumsum(m)-m,m); ci,cj=i0[r]+w%ni[r],j0[r]+w//ni[r]; db=np.floor(d/lim).astype(np.int64)[r]
            r=np.r_[r,r]; k=((np.r_[db,db+1]+40000)*4096+np.r_[ci,ci]+2048)*4096+np.r_[cj,cj]+2048; od2=np.argsort(k,kind='stable'); kb=np.flatnonzero(np.r_[True,np.diff(k[od2])!=0,True]); L=np.diff(kb)
            for ln in np.unique(L):
                if ln<2: continue
                st=kb[:-1][L==ln]; ii,jj=np.triu_indices(ln,1); step=max(1,1500000//len(ii))
                for q0 in range(0,len(st),step):
                    G=r[od2[st[q0:q0+step][:,None]+np.arange(ln)]]; A,B=G[:,ii].ravel(),G[:,jj].ravel(); ok=(o[I[A]]!=o[I[B]])&(abs(d[A]-d[B])<lim)&(np.minimum(u1[A],u1[B])-np.maximum(u0[A],u0[B])>4e-4)&(np.minimum(v1[A],v1[B])-np.maximum(v0[A],v0[B])>4e-4)
                    if ok.any():
                        if mem is not None: z.append((A[ok],B[ok]))
                        X,Y=I[A[ok]],I[B[ok]]; got.append(np.unique(np.minimum(X,Y)*(1<<32)+np.maximum(X,Y)))
    if mem is not None: mem.clear(); mem.update(new)
    if not got: return np.zeros((0,2),int)
    g=np.unique(np.concatenate(got)); return np.stack([g>>32,g&0xFFFFFFFF],1)
_n=6; LAT=np.array([(1-a-b,a,b) for a,b in [((i+1/3)/_n,(j+1/3)/_n) for i in range(_n) for j in range(_n-i)]+[((i+2/3)/_n,(j+2/3)/_n) for i in range(_n) for j in range(_n-i-1)]])
def meet(T,n,a,P):
    """of the pairs those that really cover each other -> pairs, height of the first over the second along the second's look"""
    K=[];H=[];AR=[]
    for s in range(0,len(P),100000):
        A,B=P[s:s+100000].T; sw=a[A]>a[B]; X,Y=np.where(sw,B,A),np.where(sw,A,B); Q=np.einsum('ki,nij->nkj',LAT,T[X]); o0=T[Y][:,0]; h=((Q-o0[:,None])*n[Y][:,None]).sum(2); e1,e2=T[Y][:,1]-o0,T[Y][:,2]-o0; w=Q-h[...,None]*n[Y][:,None]-o0[:,None]; d11,d12,d22=(e1*e1).sum(1),(e1*e2).sum(1),(e2*e2).sum(1); p1=(w*e1[:,None]).sum(2); p2=(w*e2[:,None]).sum(2); D=(d11*d22-d12*d12)[:,None]; b1=(d22[:,None]*p1-d12[:,None]*p2)/D; b2=(d11[:,None]*p2-d12[:,None]*p1)/D; IN=(b1>1e-6)&(b2>1e-6)&(b1+b2<1-1e-6); c=IN.sum(1); k=c>0
        K.append(np.stack([X[k],Y[k]],1)); H.append((h[k]*IN[k]).sum(1)/c[k]); AR.append(a[X[k]]*c[k]/len(LAT))
    return np.concatenate(K),np.concatenate(H),np.concatenate(AR)
def comps(T):
    """parts of a body that hang together by their points"""
    ix={}; par=[]
    def f(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    C=[]
    for P,_,_ in T:
        q=[]
        for p in P:
            k=tuple(np.round(p,5))
            if k not in ix: ix[k]=len(par); par.append(len(par))
            q.append(ix[k])
        for x in q[1:]: par[f(x)]=f(q[0])
        C.append(q[0])
    return [f(c) for c in C]
def grow(B,S,rounds=10,say=None):
    log=[]; cp={}; mem={}; BA=[sum(float(np.linalg.norm(np.cross(np.subtract(P[1],P[0]),np.subtract(P[2],P[0])))) for P,_,_ in b['T']) for b in B]      # one fixed order of all bodies: sheets lying on each other settle instead of climbing
    for rd in range(rounds):
        TT=[t for t,_ in S if len(t)]+[np.array([p for p,_,_ in b['T']],float).reshape(-1,3,3) for b in B if b['T']]; own=[-1-i for i,(t,_) in enumerate(S) if len(t)]+[i for i,b in enumerate(B) if b['T']]; ln=[len(t) for t in TT]; T=np.concatenate(TT); o=np.repeat(own,ln); loc=np.concatenate([np.arange(k) for k in ln]); n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); a=np.linalg.norm(n,axis=1)/2; k=a>2e-6; T,o,loc,n,a=T[k],o[k],loc[k],n[k],a[k]; n/=2*a[:,None]
        P=pairs(T,o,n,a,mem=mem)
        P=P[~((o[P[:,0]]<0)&(o[P[:,1]]<0))]; P,h,ar=meet(T,n,a,P); G=collections.defaultdict(list); key=lambda i:S[-1-i][1] if i<0 else B[i]['key']
        for (x,y),d,w in zip(P,h,ar): G[(int(o[x]),int(o[y]),*np.round(n[y]*50).astype(int).tolist(),int(round(float(T[y][0]@n[y])/.0005)))].append((x,y,d,w))
        MV={}; cnt=0
        for (i,j,*_),L in G.items():
            if key(i)==key(j): continue                       # same picture and colour, laid by place: no difference to be seen
            w=np.array([q[3] for q in L]); d=float(np.average([q[2] for q in L],weights=w)); area=w.sum()      # height of i over j
            if area<1e-5 or (n[L[0][1]][2]<-.9 and T[L[0][1]][:,2].max()<.1): continue      # undersides on the floor are never seen
            xs=np.unique([q[0] for q in L]); ys=np.unique([q[1] for q in L]); E=T[xs]; ext=np.sort((E.reshape(-1,3).max(0)-E.reshape(-1,3).min(0)))[-2]; E=T[ys]; ext=min(ext,np.sort((E.reshape(-1,3).max(0)-E.reshape(-1,3).min(0)))[-2])
            if abs(d)>=need(ext)-2e-5: continue
            if abs(d)<.0003:
                if i<0 or j<0: up=i if j<0 else j
                else: r=lambda b:(key(b)[0]!='metal',BA[b],b); up=i if r(i)<r(j) else j
            else: up=i if d>0 else j
            if up<0:
                if abs(d)>=.0003: continue                      # wall just before a body: the body is hidden there
                continue
            t=xs if up==i else ys; by=LIFT-(d if up==i else -d); N=n[t[0]]; cnt+=1; MV.setdefault(up,[]).append((N,float(T[t[0]][0]@N),by,t,area)); log.append((rd,B[up].get('name'),up,[round(float(x),2) for x in N],round(d*1000,3),round(float(area),4),str(key(i)),str(key(j))))
        if not MV: break
        for up,L in MV.items():
            b=B[up]; cp[up]=cp.get(up) or comps(b['T']); done=set()
            for N,pl,by,t,_ in sorted(L,key=lambda q:-q[2]):
                cs={cp[up][int(loc[x])] for x in t}
                q_=(tuple(np.round(N,2)),round(pl,3)); cs={c for c in cs if (q_,c) not in done}; done|={(q_,c) for c in cs}
                for m,(P_,N_,Q_) in enumerate(b['T']):
                    if cp[up][m] in cs: b['T'][m]=([p+N*by if abs(float(p@N)-pl)<6e-5 else p for p in P_],N_,Q_)
    return log,len(MV)
