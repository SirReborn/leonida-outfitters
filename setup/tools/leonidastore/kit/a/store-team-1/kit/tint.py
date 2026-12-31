"""what a tint number does to a model. rows(name) -> {shader index: (column, [colour of row 0..])}; mean(name) -> {shader index: mean colour of its picture}
CONFIRMED by names: ky35 walls green / peach / blue = numbers 3 / 1 / 4 -> rows 73AA91 / FFB496 / 5A8291. Column = blue byte of vertex colour slot 24 as it stands (corrected 2026-12-24, found by the lounge run); columns = 1 << (8 - (w & 7)), rows = (w >> 3) * 8 / columns, w = u16 at record +0x38."""
import sys,struct,json,io,collections,os; sys.dont_write_bytecode=True
import pal,pp,cols,getc; from raw import raw
C={}
def rows(n):
    if n in C: return C[n]
    S={s:q for s,_,d,q in pal.shaders(raw(n))}; b=raw(n); v=pp.virt(n); T={}; o={}
    for q in set(S.values()):
        if q==pal.NO: continue
        k=b.find(struct.pack('<Q',q))-8; r=struct.pack('<Q',0x50000000+k)
        t=next((x-0x30 for x in range(0,len(b)-7,8) if b[x:x+8]==r),None)
        if t is None: continue
        p=struct.unpack_from('<Q',b,t+0x18)[0]; w,=struct.unpack_from('<H',b,t+0x38)
        if not 0x60000000<=p<0x70000000: continue
        c=1<<(8-(w&7)); a=v+p-0x60000000; T[q]=(w&7,c,[[b[a+4*(y*c+x):a+4*(y*c+x)+3].hex() for x in range(c)] for y in range((w>>3)*8//c)])
    for d,i,s,N,st in cols.geos(n):
        if s in S and S[s] in T and 24 in st:
            sh,c,R=T[S[s]]; k=collections.Counter(x for x in st[24][2::4] if x<c)
            for col,m in k.items(): o.setdefault(i,{}); o[i][col]=o[i].get(col,0)+m
    C[n]={i:[(col,m,[r[col] if len(r[col])==6 else None for r in T[next(S[s] for _,j,s,_,_ in cols.geos(n) if j==i and s in S)][2]]) for col,m in sorted(k.items(),key=lambda x:-x[1])] for i,k in o.items()}
    return C[n]
def mean(n):
    from PIL import Image; import numpy as np
    b=open(getc.fetch.D+getc.key(n)+'.glb','rb').read(); L=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+L]); B=b[28+L:]; out={}
    for m in j.get('materials',[]):
        i=int(m['name'].rsplit('shader',1)[1]); t=m.get('pbrMetallicRoughness',{}).get('baseColorTexture')
        if t is None: out[i]=None; continue
        im=j['images'][j['textures'][t['index']]['source']]; bv=j['bufferViews'][im['bufferView']]; a=np.asarray(Image.open(io.BytesIO(B[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']])).convert('RGBA'),float).reshape(-1,4); k=a[a[:,3]>80]; a=k if len(k) else a; out[i]=tuple(int(x) for x in a[:,:3].mean(0))+(int(a[:,:3].std(0).mean()),)
    return out
def near(R,hexs,n=4):
    t=[int(hexs[i:i+2],16) for i in(0,2,4)]
    f=lambda c:sum((a-b)**2 for a,b in zip([int(c[i:i+2],16) for i in(0,2,4)],t))**.5
    return sorted((round(f(c)),i,c) for i,c in enumerate(R) if c and c!='ffbbff')[:n]
if __name__=='__main__':
    for n in sys.argv[1:]:
        try: r=rows(n); m=mean(n)
        except Exception as e: print(n,'ERR',repr(e)[:80]); continue
        print('##',n,getc.NMN[n]['size_xyz'],getc.kind(n),'mean',m)
        for i,L in r.items():
            for col,k,R in L[:2]: print('  sh',i,'col',col,'n',k,'rows',len(R),'| green',near(R,'2f5d58',2),'| rose',near(R,'e2a593',2),'| white',near(R,'ffffff',2),'| oak',near(R,'b48d62',2))
