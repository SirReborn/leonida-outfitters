"""figure(recipe, common, items) -> the worn pieces of one figure bent into its pose, out of the player's game files: [{item,name,body,P,N,U,T}] in the frame of the mannequin body (z up, faces +y).
2026-12-27, written new. The first version pushed every body point within 5 cm of ANY cloth 13 mm inwards (hat, glasses, helmet: crushed faces), squeezed the neck 35 %, gave clothes the weights of the nearest skin
and folded all helper bones into 58. Now: every piece moves by its OWN skin weights; no point of the head is ever moved against the pose; what lies wholly under cloth is left out by a list.
The recipe holds numbers of ours only: 4x4 of each bone (58 joints + the roll bones, which take a part of the turn of hand, upper arm and thigh), and per piece which triangles stay (`keep`) and which points slip
under the cloth above them (`under`, 1/10 mm). Both lists were made by looking along 48 lines from every point (outfits/stills/lists.py); they fit one model file only, so the number of its triangles is checked."""
import os,sys,json,struct,base64,zlib,re; import numpy as np
import still as S
from n64 import joaat
SOLID=re.compile('(hat|helmet|shades|glasses|goggles|masks|headphones|hairband|headband)')      # sits on the head as one piece
def bits(s,n): return np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(s)),'u1'))[:n].astype(bool)
def shifts(s): a=np.frombuffer(zlib.decompress(base64.b64decode(s)),'<i4').reshape(-1,4); return a[:,0],a[:,1:]/1e4
def glb(R):
    d=S.C['work']+'glb/'+__import__('hashlib').sha1(R['model'].encode()).hexdigest()[:10]+'/'; f=[os.path.join(a,x) for a,_,F in os.walk(d) for x in F if x.endswith('.glb')] if os.path.isdir(d) else []
    if not f: S.vice('convert',S.C['game']+R['path'],'-o',d); f=[os.path.join(a,x) for a,_,F in os.walk(d) for x in F if x.endswith('.glb')]; assert f,R['model']
    b=open(f[0],'rb').read(); L=struct.unpack('<I',b[12:16])[0]; return json.loads(b[20:20+L]),b[28+L:]
def weights(R,bones,n):
    """points x (n + unknown bones) from the piece's own model; the bones nobody can name stand behind the n known ones"""
    j,b=glb(R); jn=[j['nodes'][i]['name'] for i in j['skins'][0]['joints']]; num=lambda q:'%08X'%(int(q,16) if len(q)==8 and all(c in '0123456789abcdef' for c in q) else joaat(q))
    solid=SOLID.match(re.sub('^player_story000_0._','',R['model'])); head=bones[num('SKEL_Head')]; ix=np.array([bones.get(num(q),head if solid else -1) for q in jn]); un=np.where(ix<0)[0]; ix[un]=n+np.arange(len(un)); out=[]
    def ac(i): a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t={5126:'<f4',5123:'<u2',5121:'u1'}[a['componentType']]; return np.frombuffer(b,t,a['count']*4,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,4)/({5126:1,5123:65535,5121:255}[a['componentType']] if a.get('normalized') else 1)
    for pr in j['meshes'][0]['primitives']:
        a=pr['attributes']; w=np.zeros((j['accessors'][a['POSITION']]['count'],n+len(un)))
        for x in '01':
            if 'JOINTS_'+x in a:
                J,Wt=ac(a['JOINTS_'+x]).astype(int),ac(a['WEIGHTS_'+x]); [np.add.at(w,(np.arange(len(J)),ix[J[:,k]]),Wt[:,k]) for k in range(4)]
        out.append(w)
    w=np.concatenate(out); return w/np.maximum(w.sum(1,keepdims=True),1e-9)
def near(P,Q,k=6,B=500):
    I=np.empty((len(P),k),int); D=np.empty((len(P),k)); QQ=(Q**2).sum(1)
    for i in range(0,len(P),B): p=P[i:i+B]; q=(p**2).sum(1)[:,None]+QQ-2*p@Q.T; n=np.argpartition(q,k-1,1)[:,:k]; I[i:i+B]=n; D[i:i+B]=np.maximum(np.take_along_axis(q,n,1),0)
    return I,D
_B={}
def matrices(R,Q,F,M,P):
    """4x4 of every point of a piece"""
    n=len(M); w=weights(R,Q['bone'][F['sex']],n); assert len(w)==len(P),(R['model'],len(w),len(P))
    if w.shape[1]>n:      # garment bones: the file keeps their place relative to an owner it does not name. They ride on the skin: each one moves as the skin under the cloth it holds
        k=(F['figure'],F['sex'])
        if k not in _B:
            _B.clear(); X=[(S.mesh(b)[0][0],weights(b,Q['bone'][F['sex']],n)[:,:n]) for b in Q['skin'][F['sex']]]; _B[k]=np.concatenate([x[0] for x in X]),np.einsum('vb,bij->vij',np.concatenate([x[1] for x in X]),M)
        BP,BA=_B[k]; i,d=near(P,BP); v=1/(d+1e-4); v/=v.sum(1,keepdims=True); A=np.einsum('vk,vkij->vij',v,BA[i]); E=np.einsum('vb,vij->bij',w[:,n:],A)/np.maximum(w[:,n:].sum(0),1e-9)[:,None,None]; M=np.concatenate([M,E])
    return np.einsum('vb,bij->vij',w,M)
def figure(F,Q,items,lists=True):
    """F = recipe of the figure, Q = common part (bones, body pieces), items = {item: recipe of its look}"""
    M=np.array(F['bones']); out=[]
    for p in F['parts']:
        R=items[p['item']]; P,N,U,T,_=S.mesh(R)[0]; A=matrices(R,Q,F,M,P); X=np.einsum('vij,vj->vi',A[:,:3,:3],P)+A[:,:3,3]; n=np.einsum('vij,vj->vi',A[:,:3,:3],N); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9; T=T.astype('i4')
        if lists:
            assert p['tris']==len(T),(R['model'],'other model file than the lists were made for',p['tris'],len(T))
            if p.get('under'): i,d=shifts(p['under']); assert 'head' not in R['model'] or not p['body']; X[i]+=d
            T=T[bits(p['keep'],len(T))]
        out.append(dict(item=p['item'],name=R['model'],body=p['body'],P=X.astype('f4'),N=n.astype('f4'),U=U.astype('f4'),T=T))
    return [p for p in out if len(p['T'])]
