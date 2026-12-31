import struct,sys
class Toc:
    def __init__(s,d):
        s.d=d; end,=struct.unpack_from('<I',d,8); na,=struct.unpack_from('<H',d,0x1a); nb,=struct.unpack_from('<I',d,0x1c)
        nc,nt,ne=struct.unpack_from('<HHI',d,0x20); iw=d[0x2c]
        ids=[struct.unpack_from('<HHI',d,0x40+8*i) for i in range(na)]; b=0x40+(na*8+15)//16*16; s.B=b
        off=sorted(i[2] for i in ids)+[nb]; s.ch={i[0]:d[b+i[2]:b+off[off.index(i[2])+1]] for i in ids}
        c=(b+nb+15)//16*16; s.cols=[struct.unpack_from('<QIIHHI',d,c+24*i) for i in range(nc)]
        D=c+24*nc; m=nc-nt; E=(D+iw*ne*m+7)//8*8
        T=(end+iw*ne*nt+7)//8*8
        rd=lambda o:int.from_bytes(d[o:o+iw],'little')
        s.rows=[]
        for e in range(ne):
            r={}
            for k,(h,n,o,st,fl,_) in enumerate(s.cols):
                if k<m: ix=rd(D+iw*(e*m+k)); base=E
                else: ix=rd(end+iw*(e*nt+k-m)); base=T
                if ix!=(1<<8*iw)-1: r[h]=(base+o+st*ix,st)
            s.rows.append(r)
if __name__=='__main__':
    t=Toc(open(sys.argv[1],'rb').read())
    for k,v in t.ch.items(): print('chunk',k,len(v),v[:160].hex())
    for c in t.cols: print('%016X n%d off%x st%d fl%d'%c[:5])
