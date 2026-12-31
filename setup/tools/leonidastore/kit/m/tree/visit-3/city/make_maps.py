"""python make_maps.py -> out/files/*.zmap : the painted room and the two cardboards sunk 8 m under the floor (near pieces, far pieces, far instances), the occluders that fill the room out of the way.
Numbers in place, no record goes, no list or size changes (lists, parents and lights name records by number)."""
from mdl import *
from occ import Occ
SINK=8.0
PIECES={'map_hd4':[(0xCE501483,68,'13eda3ef4abf3c54','prefab_am_fakeint_abandon_5m'),(0xCE501483,194,'43db070abe9d5f8f','prop_am_rub_cardboard_03a'),(0xCE501483,195,'6cf8f3b81798aa8e','prop_am_rub_cardboard_06a'),
  (0xCE501483,209,'be6116dfc338322f','prop_am_sign_sn_01b_nealandsimms_01a'),(0xCE501483,210,'be6116dfc338322f','prop_am_sign_sn_01b_nealandsimms_01a')],      # the two panels OFFICE SPACE AVAILABLE in the bed; their body goes with them
 'map_lod15':[(0xCE501483,2,'745a13890ed4a40b','far model of the painted room')]}
INST={'map_lod14':[(202,(12.04,1.27,.17)),(204,(15.55,.73,.30)),(227,(25.098,-7.325,-.13)),(228,(25.637,-6.780,-.13)),(268,(13.82,9.55,9.33))]}; DEEP={268:12.}      # 227, 228: far copies of the two panels; 268: far copy of stock skylight 213, it stood between our four roofs: as deep as the near one       # far cardboards: rows of the instance list (EA6B3A96, 64 bytes, 3 x 4 matrix in world places)
OUT=[59,238,481,495]            # box occluders that filled the room. They become thin blockers inside solid walls (4 cm, as ERIS has them): low, high in the building frame. Chosen by `store-culling-1\slabs.py`: directions blocked .25 -> .51
WALLS={59:((.5,.17,3.02),(27.3,.21,9.0)),238:((27.58,.3,3.02),(27.60,12.2,9.0)),481:((1.24,.4,3.0),(1.28,18.,9.0)),495:((26.46,12.5,0.),(26.50,16.0,5.0))}      # south over the windows, east over the windows, west over the doors, east wall of WESTERN
BACK=(512,1.15)                                      # box 512: south side from y 22.27 to 23.42
SLAB=(81,(0,1,2,3,6,7,8,13,14,15,16,17),11.5,16.45)     # roof slab over the skylight: its west edge from x 11.2 to 16.45
SKYKEY=0xa167e3fcd14759dd                            # prop_am_skylight_06a, 2.27 x 4.97, turned across the hall
SKY={213:(13.87,5.70,9.33),31:(13.87,8.20,9.33),192:(13.87,10.70,9.33),187:(13.87,13.20,9.33)}
RAINONLY=None; RSCALE=1.      # rain-only covers in the room (effete-10) and in this map (effete-11) both let it rain in; now true glass in the building's own model stops it (roofglass.py)
if os.environ.get('DAY','1')!='0': SKY={k:(x,y,z-12.) for k,(x,y,z) in SKY.items()}      # the stock ones have painted panes, solid, and keep the day out: under the floor; the room brings the same frames without panes (shell\\sky.py)
#      # 213 = the old small skylight; 31 roof clutter, 192 a small vent, 187 a pipe give their places. Own number and far parent of each record stay
def skylights(d,s,v):
    """the four glass roofs: records like 213, with model, place and turn of their own"""
    E={e[1]:e for e in ents(s,v) if e[0]==0xCE501483}; a=E[213][2]; y=math.radians(90+5)/2; L=[]
    for k,p in SKY.items():
        o=E[k][2]
        for x,z in((68,4),(72,4),(104,4),(112,4),(120,4)): d[o+x:o+x+z]=s[a+x:a+x+z]
        if RAINONLY: struct.pack_into('<2H2f',d,o+0x50,*RAINONLY,RSCALE,1.)
        struct.pack_into('<4f',d,o+16,0,0,-math.sin(y),math.cos(y)); struct.pack_into('<Q',d,o+32,SKYKEY); struct.pack_into('<3f',d,o+56,*world(p)); L.append(dict(record=k,skylight=list(p),was=loc(E[k][4]).round(3).tolist()))
    return L
def sink(d,o,by=None): z,=struct.unpack_from('<f',d,o); struct.pack_into('<f',d,o,z-(by or SINK)); return round(z,3)
def build():
    out={}; log={}
    for n in('map_hd4','map_lod15','map_lod14'):
        d=bytearray(stock(n)); v=FILES[n][2]; log[n]=[]
        for t,k,o,key,pos,q in ents(bytes(d),v):
            for t2,k2,key2,nm in PIECES.get(n,[]):
                if (t,k)==(t2,k2): assert '%016x'%key==key2,(n,k); sink(d,o+64); log[n].append(dict(record=k,model=nm,was=loc(pos).round(3).tolist()))
        if n in INST:
            for t,at,sz in Pso(bytes(d),v).blocks:
                if t==0xEA6B3A96:
                    for i,w in INST[n]: a=np.frombuffer(bytes(d[at+64*i:at+64*i+64]),'<f4'); L=loc(a[[3,7,11]].astype(float)); assert np.abs(L-w).max()<.02,L; sink(d,at+64*i+44,DEEP.get(i)); log[n].append(dict(instance=i,was=L.round(3).tolist()))
        assert len(log[n])==len(PIECES.get(n,[]))+len(INST.get(n,[]))
        if n=='map_hd4': log[n]+=skylights(d,stock(n),v)
        out[n]=bytes(d)
    f=Occ(stock('occl')); log['occl']=[]
    for i in OUT:
        a,b=bounds_(f,i); R=np.array([[C5,S5,0],[-S5,C5,0],[0,0,1.]]); q=np.array([R@world(v) for v in WALLS[i]]); struct.pack_into('<3f',f.d,f.box[i],*q.min(0)); struct.pack_into('<3f',f.d,f.box[i]+16,*q.max(0)); [struct.pack_into('<3f',f.d,f.box[i]+32+16*k,*R[k]) for k in range(3)]; log['occl'].append(dict(box=i,was=[a,b],now=list(bounds_(f,i))))
    i,by=BACK; lo,hi,R=f.rec(i); a=bounds_(f,i); struct.pack_into('<f',f.d,f.box[i],lo[0]+by); log['occl'].append(dict(box=i,was=list(a),now=list(bounds_(f,i))))
    m,ts,x0,x1=SLAB; o,v,nv,nt=f.mod[m]; I=np.frombuffer(bytes(f.d[v+nv:v+nv+3*nt]),'u1').reshape(-1,3); V_=np.frombuffer(bytes(f.d[v:v+nv]),'<f4').reshape(-1,3).astype(float); L=loc(V_); mv=0
    for t in ts:
        for k in I[t]:
            if L[k,0]<x0: q=L[k].copy(); q[0]=x1; w=world(q); struct.pack_into('<3f',f.d,v+12*int(k),*w); mv+=1
    log['occl'].append(dict(model=m,triangles=list(ts),points_moved=mv,west_edge=[11.2,x1])); out['occl']=bytes(f.d); return out,log
def bounds_(f,i): 
    _,m,A=f.shape(i); e=np.abs(A).sum(0); return (m-e).round(2).tolist(),(m+e).round(2).tolist()
if __name__=='__main__':
    out,log=build()
    for n,d in out.items(): assert len(d)==FILES[n][3]; open(J('out','files',FILES[n][1]),'wb').write(d); print(n,'bytes changed',int((np.frombuffer(d,'u1')!=np.frombuffer(stock(n),'u1')).sum())); [print('   ',x) for x in log[n]]
    json.dump(dict(log=log,files={n:dict(file=FILES[n][1],sha_stock=sha(stock(n)),sha_new=sha(d)) for n,d in out.items()}),open(J('out','maps.json'),'w'),indent=1)
