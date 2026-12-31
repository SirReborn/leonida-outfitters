"""bake(R, mesh, pic, S) -> the item's own colour as one picture: tint mask + three colours, or material numbers + fabric masks + pattern, then the prints. Runs on the player's PC (part of static_items.py; never ship its output).
The rules are those of our garment reader (sort-sheets-1\\draw.py, outfit-base-1\\tools\\piece.py), read from the game's data and compared with photos there."""
import sys,colorsys; sys.dont_write_bytecode=True
import numpy as np
def samp(a,u,v):
    h,w=a.shape[:2]; x=(u%1)*w-.5; y=(v%1)*h-.5; x0=np.floor(x).astype(int); y0=np.floor(y).astype(int); fx=(x-x0)[...,None]; fy=(y-y0)[...,None]; g=lambda i,j:a[j%h,i%w]
    return (g(x0,y0)*(1-fx)+g(x0+1,y0)*fx)*(1-fy)+(g(x0,y0+1)*(1-fx)+g(x0+1,y0+1)*fx)*fy
c3=lambda c:np.array(c,np.float32)/255
def near(a,u,v): h,w=a.shape[:2]; return a[np.floor((v%1)*h).astype(int)%h,np.floor((u%1)*w).astype(int)%w]
def small(a,n):      # box filter, so that a fine weave repeated many times does not shimmer
    n=min(n,a.shape[0],a.shape[1])      # WORK: a weave repeated more often than the picture has points
    if n<2: return a
    h,w=a.shape[0]//n*n,a.shape[1]//n*n
    return a[:h,:w].reshape(h//n,n,w//n,n,-1).mean((1,3))
def numbers(a,S):
    d=np.clip(np.round(a[...,0]*255).astype(int)>>2,0,63)
    for _ in range(2):
        n=np.stack([sum(np.roll(np.roll(d==c,i,0),j,1).astype(int) for i in(-1,0,1) for j in(-1,0,1)) for c in range(8)]); own=np.take_along_axis(n,np.clip(d,0,7)[None],0)[0]; d=np.where((own<4)|(d>7),n.argmax(0),d)
    k=np.arange(S)*d.shape[0]//S; j=np.arange(S)*d.shape[1]//S; return d[k[:,None],j[None,:]]
def ink(x): return np.array(colorsys.hsv_to_rgb((x&255)/255,(x>>8&255)/255,(x>>16&255)/255),np.float32)
def over(C,a,u,v,inks,ok):
    w=ok&(u>0)&(u<1)&(v>0)&(v<1)
    if not w.any(): return C,0
    q=samp(a,u[w],v[w]); al=q[:,3:4]; col=q[:,:3]
    if any(x>>24==255 for x in inks):
        r,g,b=[q[:,i:i+1] for i in range(3)]; k=np.minimum(1,g*2)*(1-r)*(1-b); I=[ink(x) for x in inks]; tot=np.maximum(k+r+b,1e-3); col=(I[0]*k+I[1]*r+I[2]*b)/tot; al=al*np.clip(tot,0,1)
    C=C.copy(); C[w]=C[w]*(1-al)+col*al; return C,float((al>.5).mean()*w.mean())
def places(M,S):
    """for every spot of the picture the second texture place (prints across the garment)"""
    U,T,V=M[2],M[3],M[4]; u=U%1 if U.min()<0 or U.max()>1 else U; out=np.zeros((S,S,2)); hit=np.zeros((S,S),bool)
    for t in T:
        q=u[t]*S; a0,b0=np.maximum(np.floor(q.min(0)-1).astype(int),0); a1,b1=np.minimum(np.ceil(q.max(0)+1).astype(int),S)
        d=(q[1,1]-q[2,1])*(q[0,0]-q[2,0])+(q[2,0]-q[1,0])*(q[0,1]-q[2,1])
        if abs(d)<1e-9 or a0>=a1 or b0>=b1: continue
        gx=np.arange(a0,a1)+.5; gy=(np.arange(b0,b1)+.5)[:,None]; w0=((q[1,1]-q[2,1])*(gx-q[2,0])+(q[2,0]-q[1,0])*(gy-q[2,1]))/d; w1=((q[2,1]-q[0,1])*(gx-q[2,0])+(q[0,0]-q[2,0])*(gy-q[2,1]))/d; w2=1-w0-w1; ok=(w0>-.02)&(w1>-.02)&(w2>-.02)
        s=np.s_[b0:b1,a0:a1]; out[s][ok]=(np.stack([w0,w1,w2],-1)@V[t])[ok]; hit[s]|=ok
    return out,hit
def bake(R,M,pic,S=512,log=None):
    yy,xx=np.mgrid[0:S,0:S]; u,v=(xx+.5)/S,(yy+.5)/S; k=R['kind']
    if k=='preset':
        idp=pic(R['tex'].get('id')); ids=numbers(idp,S) if idp is not None else np.zeros((S,S),int); C=np.full((S,S,3),.5,np.float32)
        for c,q in R['channels'].items():
            w=ids==int(c)
            if not w.any(): continue
            a=np.ones((S,S,3),np.float32)*c3(q['base'])
            for key,sc,st,t in q['masks']:
                m=pic(key)
                if m is None: continue
                m=small(m,max(1,int(round(sc*m.shape[0]/S)))); m=near(m,u*sc,v*sc)[...,:1]*max(0,min(1,st)); a=a*(1-m)+c3(t)*m
            if 'pattern' in q and pic(q['pattern'][0]) is not None:
                key,rep,tn=q['pattern']; m=samp(pic(key),u*rep[0],v*rep[1])
                if tn[0] is not None:
                    a=np.ones((S,S,3),np.float32)*c3(q['base'])
                    for i in range(3):
                        if tn[i] is not None: a=a*(1-m[...,i:i+1])+c3(tn[i])*m[...,i:i+1]
                else: a=c3(q['base'])*(1-m[...,3:4])+m[...,:3]*m[...,3:4]
            C[w]=a[w]
    else:
        C=pic(R['tex']['d'],S)[...,:3].copy()
        if k=='tint':
            c=[c3(x) for x in R['tints']]; r,g,b=C[...,:1],C[...,1:2],C[...,2:3]; a=np.clip(r*(1-b),0,1); q=(c[0]*(1-a)+c[1]*a)*(1-b)+c[2]*b; g=g*2; m=np.maximum(r,b); g=np.where(m>.5,np.maximum(g,.9*m),g); C=np.clip(np.where(g<=1,q*g,q+(1-q)*(g-1)*.85),0,1)
    two=None
    for p in R.get('prints',[]):
        a=pic(p['tex']); m,t=p['m'],p['t']
        if a is None: print('   print not found',p['tex']); continue
        if p['place']==0: a_,b_,ok=u,v,np.ones((S,S),bool)
        else:
            if two is None: two=places(M,S)
            a_,b_,ok=two[0][...,0],two[0][...,1],two[1]
        C,n=over(C,a,a_*m[0]+b_*m[1]+t[0],a_*m[2]+b_*m[3]+t[1],p['inks'],ok); print('   print %s place %d covers %.1f %%'%(p['tex'],p['place'],n*100))
    g=pic(R['tex'].get('wear'),S) if k=='preset' else None
    if g is not None: g=g[...,1]; C=C*(.5+.5*np.clip(g/max(float(np.median(g)),1e-3),0,1.15))[...,None]
    return np.clip(C,0,1)
