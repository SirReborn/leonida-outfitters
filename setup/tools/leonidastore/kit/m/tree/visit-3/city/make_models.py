"""python make_models.py -> out/files/<name>.zdr : the building opened. Triangles that go lose their area in place; two parts are cut along a line and written anew
(roof under the skylight; the dirt sheet on the tower's south wall, whose west end is seen from the alley). Everything else stays byte for byte."""
from model_cut import *
import sign_model as SM
HOLES=[(11.45,16.29,4.67,6.73),(11.45,16.29,7.17,9.23),(11.45,16.29,9.67,11.73),(11.45,16.29,12.17,14.25)]      # roof holes, building frame, one glass roof 2.27 x 4.97 over each, the hall's cross beams run through between them (shell\plan.py, WELL and BAYS)
HOLE=(11.45,16.29,4.67,14.25)
ROOF=(12,41,42,45)                 # the roof and the flat tar patches and puddles on it
TOWER_X=3.21                       # clean edge of the tower's wall
def clip(poly,keep):
    """polygon of (corner weights 3, xyz) against a half plane keep(p) >= 0"""
    out=[]
    for i in range(len(poly)):
        a,b=poly[i],poly[(i+1)%len(poly)]; u,v=keep(a[1]),keep(b[1])
        if u>=0: out.append(a)
        if (u>0 and v<0) or (u<0 and v>0): t=u/(u-v); out.append((a[0]*(1-t)+b[0]*t,a[1]*(1-t)+b[1]*t))
    return out
def fan(p): return [(p[0],p[i],p[i+1]) for i in range(1,len(p)-1)]
def outside_rect(tri,x0,x1,y0,y1):
    """pieces of a triangle outside of a rectangle"""
    rest=[(np.eye(3)[k],tri[k]) for k in range(3)]; out=[]
    for f in(lambda p:x0-p[0],lambda p:p[0]-x1,lambda p:y0-p[1],lambda p:p[1]-y1):
        a=clip(rest,f)
        if len(a)>2: out+=fan(a)
        rest=clip(rest,lambda p,f=f:-f(p))
        if len(rest)<3: break
    return out
def outside_rects(tri,R):
    rest=[[(np.eye(3)[k],tri[k]) for k in range(3)]]
    for x0,x1,y0,y1 in R:
        new=[]
        for poly in rest:
            p=np.array([q for _,q in poly]); 
            if p[:,0].min()>=x1 or p[:,0].max()<=x0 or p[:,1].min()>=y1 or p[:,1].max()<=y0: new.append(poly); continue
            for f in(lambda p:x0-p[0],lambda p:p[0]-x1,lambda p:y0-p[1],lambda p:p[1]-y1):
                a=clip(poly,f)
                if len(a)>2: new.append(a)
                poly=clip(poly,lambda p,f=f:-f(p))
                if len(poly)<3: break
        rest=new
    return [t for p in rest for t in fan(p)]
def over(t,R): a,b=t.min(1),t.max(1); return [int(k) for k in np.nonzero(np.any([(a[:,0]<r[1])&(b[:,0]>r[0])&(a[:,1]<r[3])&(b[:,1]>r[2])&(a[:,2]>9) for r in R],0))[0]]
def west_of(tri,x): 
    a=clip([(np.eye(3)[k],tri[k]) for k in range(3)],lambda p:x-p[0]); return fan(a) if len(a)>2 else []
def lerp(w,fmt,size,rows):
    if fmt in(41,24): return rows[int(np.argmax(w))]                     # packed directions: that of the nearest corner
    ty={28:'u1',38:'<i2',16:'<f4'}[fmt]; v=np.stack([np.frombuffer(r,ty) for r in rows]).astype(float); q=w@v
    return (np.rint(q).astype(ty) if ty!='<f4' else q.astype(ty)).tobytes()
def recut(d,m,part,cutter,which):
    """part of model m (bytes d) with the triangles in `which` replaced by their pieces"""
    v=m.v; S,G=bytearray(d[:v]),bytes(d[v:]); sp=lambda o:SM.u64(S,o)-SM.SYS; at=m.z.geo[part]['at']; g=SM.Part(S,G,at); t=m.tri(part); assert len(g.tris)==len(t)
    st={k:list(x) for k,x in g.streams.items()}; tris=[x for i,x in enumerate(g.tris) if i not in which]; made=0
    for i in sorted(which):
        c=g.tris[i]; seen={}
        for tri in cutter(t[i]):
            ids=[]
            for w,p in tri:
                if max(w)>1-1e-9: ids.append(c[int(np.argmax(w))]); continue
                key=tuple(np.round(p,4))
                if key not in seen:
                    q=w@np.array([g.pos[x] for x in c]); seen[key]=len(st[0]); st[0].append(g.pack(q)); assert st[0][-1]
                    for k,o,z,f in g.slots:
                        if k: st[k].append(lerp(w,f,z,[g.streams[k][x] for x in c]))
                ids.append(seen[key])
            if len(set(ids))==3: tris.append(tuple(ids)); made+=1
    used=sorted({x for q in tris for x in q}); num={x:i for i,x in enumerate(used)}; st={k:[x[i] for i in used] for k,x in st.items()}; tris=[tuple(num[x] for x in q) for q in tris]
    n=len(used); vb=bytearray(g.head); off={}; a=128; old={o:k for k,o,*_ in g.slots}
    for k,o,z,_ in sorted(g.slots,key=lambda s:s[1]): off[k]=a; a+=n*z
    for w in range(0,92,4):
        x=SM.u32(vb,w)
        if x: struct.pack_into('<I',vb,w,off[old[x>>7]]<<7|x&127)
    for k in sorted(off,key=off.get): vb+=b''.join(st[k])
    pos=[g.unpack(b) for b in st[0]]; ib,nc,nt,nr=SM.clusters(pos,tris)
    for k,o in off.items(): struct.pack_into('<I',S,g.fmt+4*k,o)
    words=sum(z for _,_,z,_ in g.slots)//4; struct.pack_into('<I',S,g.fmt+0x138,n<<10|words<<4|SM.u32(S,g.fmt+0x138)&15)
    struct.pack_into('<I',S,g.vb+8,len(vb)//4); struct.pack_into('<I',S,g.ib+8,len(ib)//4); struct.pack_into('<II',S,g.desc+8,nc|nt<<16,nr<<8); struct.pack_into('<Q',S,g.at+0x30,SM.fnv(bytes(vb)+ib)&~0xFF)
    new={g.vd:(bytes(vb),g.vlen),g.id:(ib,g.ilen)}
    ptrs=[o for o in range(0,len(S)-7,8) if SM.GFX<=SM.u64(S,o)<SM.GFX+len(G)]; T=sorted({SM.u64(S,o)-SM.GFX for o in ptrs}); out=bytearray(); to={}
    assert not any(a_<q<a_+k for q in T for a_,(_,k) in new.items()),'a pointer into the middle of a buffer'
    for i,q in enumerate(T): out+=bytes(-len(out)%16); to[q]=len(out); out+=new[q][0] if q in new else G[q:T[i+1] if i+1<len(T) else len(G)]
    out+=bytes(-len(out)%0x10000)
    for o in ptrs: struct.pack_into('<Q',S,o,SM.GFX+to[SM.u64(S,o)-SM.GFX])
    print('  part',part,'cut:',len(which),'triangles became',made,'| points',g.n,'->',n,'triangles',len(g.tris),'->',nt); return SM.pieces(bytes(S)+bytes(out),v)
if __name__=='__main__':
    os.makedirs(J('out','files'),exist_ok=True); rep={}
    for n in KILL:
        m=Model(n); cutp=[]
        if n=='structure2_dtl':
            t=m.tri(15); part=[k for k in KILL[n][15] if t[k][:,0].min()<TOWER_X-.05]; KILL[n][15]=[k for k in KILL[n][15] if k not in part]; cutp=[(15,part,lambda q:west_of(q,TOWER_X))]
        if n=='structure1': 
            cutp=[(i,w,lambda q:outside_rects(q,HOLES)) for i in ROOF for w in[[k for k in over(m.tri(i),HOLES) if k not in KILL[n].get(i,[])]] if w]
        for i,k in KILL[n].items(): m.kill(i,k)
        d=bytes(m.d)
        for i,w,f in cutp: d=recut(d,m,i,f,set(w))
        open(J('out','files',FILES[n][1]),'wb').write(d); rep[n]=dict(file=FILES[n][1],stock=sha(stock(n)),new=sha(d),size=len(d),stock_size=FILES[n][3],taken={str(i):len(k) for i,k in KILL[n].items()},cut={str(i):len(w) for i,w,_ in cutp}); print(n,rep[n])
    json.dump(rep,open(J('out','models.json'),'w'),indent=1)
