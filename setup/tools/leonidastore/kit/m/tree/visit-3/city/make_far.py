"""python make_far.py -> out/files/55a480bcc2e45a6b.zdd : the far model of the building (seen from 72 m on) without its EFFETE letters (448 triangles of part 1 go), with clean wall where the picture has their ghost and with plain awnings (far_sign.py).
WITHOUT our name: that needs our picture store, so shell/outside.py makes the version with the two boards (leonida_effete_far in out/full/outside) for the full store.
Its glass, its papered panes and its door stay as they are: from that far the shop stays shut. The other 16 far models in the file look at the same bytes as before."""
from far import *
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')
def letters(m):
    t=m.tri(1); lo,hi=t.min(1),t.max(1); return np.nonzero((lo[:,2]>7.4)&(hi[:,2]<9)&(((hi[:,1]<.13)&(lo[:,0]>22))|((lo[:,0]>27.9)&(hi[:,1]<8))))[0]
if __name__=='__main__':
    import far_sign; a=stock('far'); b,log=far_sign.build({}); m=Far(); w=letters(m); assert len(a)==len(b); print(log)
    open(HERE+'/out/files/'+FILES['far'][1],'wb').write(b); n=Far(b); ch=np.nonzero(np.frombuffer(a,'u1')!=np.frombuffer(b,'u1'))[0]
    k=[i for i in range(len(m.parts)) if (area(Far(a).tri(i))>1e-9).sum()!=(area(n.tri(i))>1e-9).sum()]; print('parts changed',k,'bytes changed',len(ch),'sha',sha(b),'left in part 1',(area(n.tri(1))>1e-9).sum(),'of',len(n.tri(1)))
    json.dump(dict(log=log,file=FILES['far'][1],triangles=len(w),bytes=int(len(ch)),sha_stock=sha(a),sha_new=sha(b)),open(HERE+'/out/far.json','w'),indent=1)
