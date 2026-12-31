"""python make_col.py -> out/files/*.zbn : holes in the city's collision. No count, list or size changes. A piece that goes stands afterwards exactly on a box of the wall above (two boxes at one place, out of reach);
some of the freed pieces become the walls that close the building again (tower side walls, lintels, door sill). Then the boxes of the search tree over the changed pieces are widened."""
from col import *
WALL_TOP=3.62          # lower side of the tower's lifted block is 3.60; the tower's wall model is open to 3.52
TOWER={'E':([27.32,17.9,-.33],[27.59,23.35,WALL_TOP]),'N':([5.70,23.15,-.33],[27.59,23.35,WALL_TOP]),'W':([5.70,17.9,-.33],[5.85,23.35,WALL_TOP])}
N=None                 # = stays as it was
SAFE=-.15              # top of the safety floor under room and strip: the city has no ground under the building; whoever is inside before our own room has loaded stands on it. The first test puts it at 0 (make_test.py)
def floors(top): return {'floor under the room':([1.0,.30,-.33],[27.6,17.95,top]),'floor under the strip':([5.75,17.95,-.33],[27.4,23.2,top]),'floor under the niche':([.37,.50,-.33],[1.05,4.53,top])}      # niche: the blind window of the alley, ACTIVITY's (site\CHANGES.md 3)
WITH_FLOOR=('hi23','sn_01b_11')
EDIT={
 ('hi23',1):dict(gone=[926,928,930,941,944,945, 959,961,963,965,966,969, 1015,1017,1019,1022,1024,1025, 1069,1071,1073,1076,1078,1079, 1144,1146,1147,1148,1152,1154, 1129,1131,1132,1133,1137,1139, 1111,1114,1115,1116,1119,1121,
    980,984,988,991,994,995,1000,1001,983,985,989,998,1033,986,987,903,907,917],
   shape={1035:([14.82,N,N],[N,N,N])},new={'E':TOWER['E'],'N':TOWER['N'],'W':TOWER['W'],'sill of the main door':([12.14,0,-.29],[14.82,.15,0])},like=971),
 ('sn_01b_11',3):dict(gone=[4,5,9,10,16,19,22,26,31,36,46,251,254],
   shape={255:([N,N,2.28],[N,N,N]),256:([N,N,2.30],[N,N,N]),38:([27.50,N,N],[N,N,N]),51:([N,N,3.60],[N,N,N])},
   new={'E':TOWER['E'],'N':TOWER['N'],'W':TOWER['W'],'lintel of the back door':([.97,10.0,2.04],[1.16,12.6,2.33]),'pier by the garage':([1.0,13.41,-.3],[1.25,13.51,2.33]),'side of the shut recess':([26.65,13.51,-.29],[27.75,13.82,2.91])},like=14),
 ('hi28',0):dict(gone=[2],shape={43:([N,N,3.60],[N,N,N]),16:([N,N,N],[5.80,N,N])},new={},like=9),
 ('sn_01b_9',2):dict(gone=[1],shape={},new={},like=0)}
ALT=np.array([[0,0,0],[1,1,0],[1,0,1],[0,1,1]])
def build(n,ci,top=SAFE):
    f=Col(n); c=f.ch[ci]; e=dict(EDIT[n,ci]); e['new']=dict(e['new'],**(floors(top) if n in WITH_FLOOR else {})); b=f.d; po=c.poly().copy(); P=loc(c.pts()); use={}
    for i,p in enumerate(po):
        for v in set(c.verts(p).tolist()): use.setdefault(v,set()).add(i)
    gone=set(e['gone']); shapes=[shape(c,p,P) for p in po]; free=[v for v,u in sorted(use.items()) if u<=gone]; log=dict(gone={},shaped={},new={}); touched={}
    matl=f.Q(c.k+0x118); names=c.k
    # 1. the kept boxes over the openings, as places for what goes
    ok=[(i,)+bounds(shapes[i]) for i in range(c.np) if po[i][3]==3 and i not in gone and i not in e['shape'] and shapes[i][1][2]>3.2 and bounds(shapes[i])[0][2]>=2.9]
    def setpts(vs,lo,hi):
        q=np.array(lo)+ALT*(np.array(hi)-np.array(lo)); w=world(q); r=np.rint((w-c.mid)/c.step).astype(int); assert (np.abs(r)<=32767).all(),(lo,hi,r)
        for v,x in zip(vs,r): struct.pack_into('<3h',b,c.vo+6*v,*x.tolist())
        return corners(r)                                   # in steps of the points
    def rec(i,vs): b[c.po+16*i:c.po+16*i+16]=struct.pack('<4B4H4s',0,0,0,3,*vs,b'\xff'*4)
    spare=sorted(gone)
    # 2. pieces that change their form: own points where nobody else uses them, else free ones
    for i,(lo,hi) in e['shape'].items():
        lo,hi=[[float(w) if v is None else v for v,w in zip(x,y)] for x,y in zip((lo,hi),bounds(shapes[i]))]
        own=[int(v) for v in c.verts(po[i])]; vs=[v if use[v]=={i} else free.pop() for v in own]; q=setpts(vs,lo,hi); rec(i,vs); touched[i]=q; log['shaped'][i]=dict(was=[x.round(3).tolist() for x in bounds(shapes[i])],now=[list(lo),list(hi)],new_points=sum(a!=b_ for a,b_ in zip(own,vs)))
    # 3. new walls out of freed pieces and freed points
    for nm,(lo,hi) in e['new'].items():
        i=spare.pop(0); assert po[i][3]==3; vs=[free.pop() for _ in range(4)]; q=setpts(vs,lo,hi); rec(i,vs); b[matl+i]=b[matl+e['like']]; touched[i]=q; log['new'][nm]=dict(polygon=i,box=[list(lo),list(hi)])
    # 4. the rest of the freed pieces onto a kept box
    raw=np.frombuffer(bytes(b[c.vo:c.vo+6*c.nv]),'<i2').reshape(-1,3).astype(int)
    for i in spare:
        a0,b0=bounds(shapes[i]); m=(a0+b0)/2; j=min(ok,key=lambda t:np.linalg.norm(np.maximum(np.maximum(t[1]-m,m-t[2]),0))+.01*np.linalg.norm((t[1]+t[2])/2-m))[0]; vs=[int(v) for v in c.verts(po[j])]; rec(i,vs); touched[i]=corners(raw[vs]); log['gone'][i]=dict(was=[a0.round(3).tolist(),b0.round(3).tolist()],stands_on=j)
    # 5. the search tree
    no,nn,_,st,mi,a=c.tree(); a=a.copy(); par={}; stack=[]; grown=0
    def walk(i,p):
        s=[(i,p)]
        while s:
            i,p=s.pop(); par[i]=p; x,y=a[i].view('<u2')[6:8]
            if not y:
                j=i+1
                while j<i+x: s.append((j,i)); u,w=a[j].view('<u2')[6:8]; j+=int(u) if not w else 1
    walk(0,None); dirty=set()
    for i in range(nn):
        x,y=a[i].view('<u2')[6:8]
        for k in range(int(x),int(x)+int(y)):
            if k in touched:
                w=touched[k]*c.step+c.mid; lo=np.floor((w.min(0)-.006-mi)/st).astype(int); hi=np.ceil((w.max(0)+.006-mi)/st).astype(int); lo,hi=np.maximum(lo,-32768),np.minimum(hi,32767); a[i,:3]=np.minimum(a[i,:3],lo); a[i,3:6]=np.maximum(a[i,3:6],hi); dirty.add(i)
    for i in sorted(dirty,reverse=True):
        p=par[i]
        while p is not None:
            l=np.minimum(a[p,:3],a[i,:3]); h=np.maximum(a[p,3:6],a[i,3:6])
            if (l==a[p,:3]).all() and (h==a[p,3:6]).all(): break
            a[p,:3]=l; a[p,3:6]=h; grown+=1; p=par[p]
    b[no:no+16*nn]=a.tobytes(); log['tree']=dict(leaves=len(dirty),inner_widened=grown); return bytes(b),log
if __name__=='__main__':
    rep={}; os.makedirs(J('out','files'),exist_ok=True)
    for (n,ci) in EDIT:
        d,l=build(n,ci); assert len(d)==FILES[n][3]; open(J('out','files',FILES[n][1]),'wb').write(d); l.update(file=FILES[n][1],child=ci,sha_stock=sha(stock(n)),sha_new=sha(d)); rep[n]=l; print(n,'gone',len(l['gone']),'shaped',len(l['shaped']),'new',len(l['new']),l['tree'],'bytes changed',int((np.frombuffer(d,'u1')!=np.frombuffer(stock(n),'u1')).sum()))
        for k,v in l['shaped'].items(): print('   ',k,v)
        for k,v in l['new'].items(): print('   ',k,v)
    json.dump(rep,open(J('out','collision.json'),'w'),indent=1)
