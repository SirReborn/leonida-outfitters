"""How many memory pieces a file notes for itself (list at +8: byte 8 = first part, byte 9 = graphics part). The game loads the whole 64 KB pages of a part as
one piece and what is left as one more; all 44 stock files looked at note exactly that. Rule of the pages: vi-interiors (GPL-3.0, fact only); the count: ours."""
import struct
PAGE=0x10000
def want(n): return (n>=PAGE)+(n%PAGE>0)
def at(d): return (struct.unpack_from('<Q',d,8)[0]&0xFFFFFFF)+8
def right(d,v): a=at(d); return (d[a],d[a+1])==(want(v),want(len(d)-v))
def pieces(d,v):
    a=at(d); n=want(v),want(len(d)-v); assert 8<a<v and max(1,d[a]+d[a+1])>=sum(n),('no room to note the pieces',n)
    d=bytearray(d); d[a:a+2]=bytes(n); return bytes(d)
def targets(d,v,part):
    s={0}
    for o in range(0,v-7,8):
        q,=struct.unpack_from('<Q',d,o)
        if q>>28==5+part: s.add(q&0xFFFFFFF)
    return s
def across(d,v):
    """what lies across the last whole page of either part: [(part, start, end)]. Files with a block list (PSO) by that list; the others must have something BEGIN there, as all stock files do"""
    o=[]; pso=d[0x10:0x14]==b'0ERP'
    for part,n in((0,v),(1,len(d)-v)):
        b=n//PAGE*PAGE
        if not b or b==n: continue
        if pso:
            t=struct.unpack_from('<Q',d,0x38)[0]&0xFFFFFFF; k,=struct.unpack_from('<H',d,0x4C)
            for i in range(k):
                _,z,p=struct.unpack_from('<IIQ',d,t+16*i)
                if p>>28==5+part and (p&0xFFFFFFF)<b<(p&0xFFFFFFF)+z: o.append((part,p&0xFFFFFFF,(p&0xFFFFFFF)+z))
        else:
            T=sorted(x for x in targets(d,v,part) if x<n)
            if b not in T: o.append((part,max(x for x in T if x<b),min([x for x in T if x>b],default=n)))
    return o
# ---- the check: every file of an archive, and the lists of its table
LISTS={0x5A9C2ED48D5E0959:(0,4,12),0x2B551F38BCA38F34:(0,4,4),0x14BB5EE5D9F29CA6:(0,4,8),0xEA2E64902A50E4B8:(4,8,4),0x938FA71DA04CF30D:(84,88,8),0xD07A10F04686160D:(0,4,4),0x97C27D974803FFEC:(0,4,2)}      # where in the value the offset and the count stand, bytes of an item
def wrong(rpf,V='@V@',EX='@G@/game_scarlett_master.exe'):
    """(number of files looked at, faults): a block across the last page, a wrong number of pieces, a list in the other half of the table than its value"""
    import os,sys,subprocess,tempfile; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','ingame','build')); from toc import Toc
    d=open(rpf,'rb').read(); t=Toc(d); cut,=struct.unpack_from('<I',d,8); nc,nt=struct.unpack_from('<HH',d,0x20); names=[c[0] for c in t.cols]; o=[]; n=0
    with tempfile.TemporaryDirectory() as W:
        r=subprocess.run([V,'extract',rpf,'--exe',EX,'-o',W],capture_output=True); assert not r.returncode,r.stderr[-300:]; F={}
        for a,_,fs in os.walk(W):
            for f in fs: F.setdefault(f[:16].lower(),[]).append(os.path.join(a,f))
        for r in t.rows:
            x=r[0xBA180AFB232D1B4B][0]; v,g,ty=(struct.unpack_from('<I',d,x+k)[0] for k in(0,4,16)); v&=~15; g&=~15; k='%016x'%struct.unpack_from('<Q',d,r[0x73BCB72DCE74F11F][0])[0]
            for f in F.get(k,[]):
                b=open(f,'rb').read()
                if len(b)!=v+g: continue                                    # the other file of the same name
                n+=1; e=os.path.basename(f)
                if not right(b,v): o.append((e,'notes',b[at(b)],b[at(b)+1],'pieces, has',want(v),want(g)))
                o+=[(e,'lies across the last page',*q) for q in across(b,v)]
            for h,(oa,ca,z) in LISTS.items():
                if h not in r or r[h][1]<ca+4: continue
                x=r[h][0]; q=x+struct.unpack_from('<I',d,x+oa)[0]; c,=struct.unpack_from('<H' if z==2 else '<I',d,x+ca); tr=names.index(h)>=nc-nt
                if c and ((x>=cut)!=tr or (q>=cut)!=tr or (q+c*z>cut)!=tr): o.append((k,'list apart from its value','%016x'%h))
        if n!=len(t.rows): o.append(('files looked at',n,'of',len(t.rows)))
    return n,o
if __name__=='__main__':
    import sys; bad=0
    for p in sys.argv[1:]: n,o=wrong(p); bad+=len(o); print(p.replace('\\','/').split('/')[-1],n,'files',len(o),'faults',o[:3])
    sys.exit(bad>0)
