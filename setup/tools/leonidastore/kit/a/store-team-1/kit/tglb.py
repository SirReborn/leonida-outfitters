"""tglb.path(name, tint) -> a .glb whose vertices carry the game's tint colour (COLOR_0, linear), for Blender. tint None = as is"""
import sys,struct,json,os,collections; sys.dont_write_bytecode=True
import getc,cols,pal,pp,tint
H=getc.fetch.H+'/glbt2/'   # glbt = first try with the wrong column, not used
os.makedirs(H,exist_ok=True)
def path(n,t):
    k=getc.key(n); src=getc.fetch.D+k+'.glb'
    if not os.path.exists(src): getc.fetch.fetch([k])
    if t is None: return src
    dst=H+n+'@'+str(t)+'.glb'
    if os.path.exists(dst): return dst
    R=tint.rows(n)
    if not R: return src
    b=open(src,'rb').read(); L=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+L]); B=bytearray(b[28+L:]); lin=lambda x:(x/255)**2.2
    pool=collections.defaultdict(list); lut={i:{c:r[t%len(r)] for c,_,r in l} for i,l in R.items()}
    sh={}
    raw=tint.raw(n)
    for s,_,d,q in pal.shaders(raw):
        kk=raw.find(struct.pack('<Q',q))-8; r=struct.pack('<Q',0x50000000+kk); tt=next((x-0x30 for x in range(0,len(raw)-7,8) if raw[x:x+8]==r),None); sh[s]=struct.unpack_from('<H',raw,tt+0x38)[0]&7 if tt else 0
    for d,i,s,N,st in cols.geos(n): pool[i,N].append((s,st))
    miss=0
    for m in j['meshes']:
        for p in m['primitives']:
            mi=p.get('material')
            if mi is None: continue
            i=int(j['materials'][mi]['name'].rsplit('shader',1)[1]); N=j['accessors'][p['attributes']['POSITION']]['count']; g=pool.get((i,N))
            if not g or i not in lut: miss+=i in lut; continue
            s,st=g.pop(0) if len(g)>1 else g[0]
            if 24 not in st: continue
            D=bytearray()
            for x in st[24][2::4]:
                c=lut[i].get(x) or 'ffffff'; D+=struct.pack('<3f',*(lin(int(c[k:k+2],16)) for k in(0,2,4)))
            while len(B)%4: B.append(0)
            j['bufferViews'].append(dict(buffer=0,byteOffset=len(B),byteLength=len(D))); j['accessors'].append(dict(bufferView=len(j['bufferViews'])-1,componentType=5126,count=N,type='VEC3')); p['attributes']['COLOR_0']=len(j['accessors'])-1; B+=D
    if miss: print('TINT parts not matched',n,miss)
    while len(B)%4: B.append(0)
    j['buffers'][0]['byteLength']=len(B); J=json.dumps(j).encode(); J+=b' '*(-len(J)%4)
    tmp=dst+'.%d'%os.getpid(); open(tmp,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(J)+len(B))+struct.pack('<I4s',len(J),b'JSON')+J+struct.pack('<I4s',len(B),b'BIN\0')+bytes(B)); os.replace(tmp,dst); return dst
if __name__=='__main__':
    for a in sys.argv[1:]: n,_,t=a.partition('@'); print(path(n,int(t) if t else None))
