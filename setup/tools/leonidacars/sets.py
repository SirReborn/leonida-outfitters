"""sets.py <vehiclemodelsets_custom.zmt> <out> (PSINW = folder of psin.py): one vehicle set for each vehicle: a copy of the game's set of its unique vehicle of the same model, with our preset. Read back; a set that is there already is left alone."""
import json,os,struct,sys
sys.dont_write_bytecode=True;H=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,os.environ['PSINW'])
from psin import Psin,u16,u32,u64
import psinedit
def one(p,t):r=[i for i,(x,_) in enumerate(p.blocks) if x==t];assert len(r)==1;return r[0]
def view(p,s,o):
    """set at offset o -> all of its bytes with the references followed"""
    b=p.bdata[s];r=bytes(b[o:o+144]);ref,n,c=u64(b,o+16),u16(b,o+24),u16(b,o+26);assert n==c;out=[r[:16],n,r[28:40]];q=p.at(ref) if n else None
    for k in range(n):
        e=bytes(p.bdata[q[1]][q[2]+72*k:q[2]+72*k+72]);w=p.at(u64(e,8))
        if w is None:out+=[e];continue
        _,xi,xo=w;x=bytes(p.bdata[xi][xo:xo+208]);m=u32(x,0x20);h=p.at(u64(x,0x28));out+=[e[:8],e[16:0x30],x[:0x28],bytes(p.bdata[h[1]][h[2]:h[2]+4*m]) if m else b'',x[0x30:]]
    return out+[r[40:]]
def main(src,out):
    d=open(src,'rb').read();p=Psin(d);assert p.build()==d;S,E,X,T,R,Q=(one(p,t) for t in(0x3f3be9c5,0x5fd3e106,0xa1c55059,0x4a,0x7402a4ec,7));J=[q for q in json.load(open(os.path.join(H,'sets.json')))['sets']]
    n=len(p.bdata[S])//144;assert (u64(p.bdata[R],16),u16(p.bdata[R],24),u16(p.bdata[R],26))==(Q+1,n,n) and len(p.bdata[Q])==8*n;L=[p.at(u64(p.bdata[Q],8*i)) for i in range(n)];assert sorted(x[2] for x in L)==list(range(0,144*n,144)) and all(x[1]==S for x in L);at={u32(p.bdata[S],x[2]+8):x[2] for x in L};ids=[u32(p.bdata[S],x[2]+8) for x in L];print('ids used twice by the game:',['%08X'%i for i in {i for i in ids if ids.count(i)>1}] if n<3000 else '');new=[]      # a list of references, one a set
    for q in J:
        i=int(q['set'],16);o=at[int(q['like_set'],16)]
        if i in at:assert view(p,S,at[i])[6]==struct.pack('<I',i);print('set',q['set'],'is there already');continue
        s=bytearray(p.bdata[S][o:o+144]);assert u16(s,24)==1 and u16(s,48)==0;e=bytearray(p.bdata[E][(k:=p.at(u64(s,16))[2]):k+72]);x=bytearray(p.bdata[X][(k:=p.at(u64(e,8))[2]):k+208]);assert u32(x,0x20)==u32(x,0x24)==1 and p.bdata[T][(k:=p.at(u64(x,0x28))[2]):k+4]==struct.pack('<I',int(q['like_set'],16))
        assert not any(u64(e,k) for k in(0x30,0x40)) and not any(u64(x,k) for k in(0x10,0x30,0x58,0xc0)),'more lists than known'
        assert u64(e,0)==int(q['model'],16)
        struct.pack_into('<Q',x,0x28,p.mkref(T,psinedit.append(p,T,struct.pack('<I',i)),u64(x,0x28)));struct.pack_into('<Q',e,8,p.mkref(X,psinedit.append(p,X,x),u64(e,8)));struct.pack_into('<Q',s,16,p.mkref(E,psinedit.append(p,E,e),u64(s,16)));struct.pack_into('<I',s,8,i)
        psinedit.append(p,Q,struct.pack('<Q',p.mkref(S,psinedit.append(p,S,s))));n+=1;struct.pack_into('<HH',p.bdata[R],24,n,n);new.append((i,int(q['like_set'],16)));print('set %s like %s, sets now %d'%(q['set'],q['like_set'],n))
    b=p.build();open(out,'wb').write(b);a=Psin(d);c=Psin(b);rd=lambda f:[view(f,S,f.at(u64(f.bdata[Q],8*i))[2]) for i in range(len(f.bdata[Q])//8)];A,C=rd(a),rd(c);assert C[:len(A)]==A and len(C)==len(A)+len(new)==n
    for (i,l),v in zip(new,C[len(A):]):w=[*view(a,S,at[l])];w[0]=w[0][:8]+struct.pack('<I',i)+w[0][12:];w[6]=struct.pack('<I',i);assert v==w,(v,w)
    for i,(t,z) in enumerate(a.blocks):assert c.blocks[i][0]==t and (i==R or c.bdata[i][:z]==a.bdata[i])
    print('sets %d -> %d, every old one the same | SETCHECK PASS'%(len(A),len(C)))
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
