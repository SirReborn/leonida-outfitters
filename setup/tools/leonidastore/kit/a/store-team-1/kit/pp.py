"""the tint palette inside a model: python pp.py name... ; one row = one tint number, columns = parts of the model
Texture record of slot 2C8D7182: +0x08 u32 bytes, +0x18 pointer into the physical part, +0x38 u16: low 3 bits = 8 - log2(columns)"""
import sys,struct,json,subprocess,collections; sys.dont_write_bytecode=True
import pal,getc; from raw import raw
VI={}
def virt(n):
    p=getc.fetch.index()[getc.key(n)][0]; a,f=p.rsplit('/',1)
    if a not in VI:
        VI[a]={}
        for l in subprocess.run([getc.fetch.V,'--json','ls',getc.fetch.G+a],capture_output=True,text=True,creationflags=0x4000).stdout.split('\n'):
            if l.startswith('{'): r=json.loads(l); VI[a][r['path'].rsplit('/',1)[1]]=r.get('virtual')
    return VI[a][f]
def palettes(n):
    b=raw(n); out={}; v=virt(n)
    for s,sh,d,q in pal.shaders(b):
        if q==pal.NO or q in out: continue
        k=b.find(struct.pack('<Q',q))-8; r=struct.pack('<Q',0x50000000+k)
        for o in range(0,len(b)-7,8):
            if b[o:o+8]==r:
                t=o-0x30; size,=struct.unpack_from('<I',b,t+8); p=struct.unpack_from('<Q',b,t+0x18)[0]; w,=struct.unpack_from('<H',b,t+0x38)
                if not(0x60000000<=p<0x70000000) or size>1<<16: continue
                a=v+p-0x60000000; c=1<<(8-(w&7)); d=b[a:a+(w>>3)*32]; px=[d[i:i+3].hex() for i in range(0,len(d)-3,4)]; out[q]=(w,c,[px[i:i+c] for i in range(0,len(px),c)]); break
    return out
if __name__=='__main__':
    for n in sys.argv[1:]:
        for q,(w,c,R) in palettes(n).items(): print('##',n,'%016x'%q,hex(w),'columns',c,'rows',len(R)); print('  '+'\n  '.join('%d: %s'%(i,' '.join('.' if x=='ffbbff' else x for x in r)) for i,r in enumerate(R)))
