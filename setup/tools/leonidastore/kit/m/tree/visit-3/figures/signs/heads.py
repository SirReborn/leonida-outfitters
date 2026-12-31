"""heads.py: front views of the game's own road signs WITHOUT Blender (numpy + Pillow): the step that makes the sign faces on the player's PC. python heads.py <out folder>  -> <out>/<model>.png, 1400 pixels a metre, clear background.
Input: the model as .glb (kit/tglb.path, tint row 0 painted into the points), letters = distance pictures named in signs.json. Then signs.py cuts and lays them on three pictures."""
import sys,os,json,struct,io; sys.dont_write_bytecode=True; import numpy as np; from PIL import Image
KIT=os.environ.get('SIGNKIT') or '@W@/a/store-team-1/kit'; PR=os.environ.get('SIGNPROPS') or '@W@/a/store-walk-2026-12-26/props'
sys.path.insert(0,KIT); import tglb; K=1400; SG=json.load(open(PR+'/signs.json'))
lin=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); srgb=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.clip(c,1e-9,None)**(1/2.4)-.055)
tone=(lambda c:c) if os.environ.get('SIGNTONE')=='game' else lin      # the points' colours are linear numbers: 'game' = as the sign looks in the world (interstate blue, warning yellow FFCC00). Default = plates darker, letters straight, as in the pictures the user said yes to on 12-26 (Blender read them once too often)
def load(f):
    b=open(f,'rb').read(); L=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+L]); B=b[28+L:]
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t={5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[a['componentType']]; n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); s=v.get('byteStride') or np.dtype(t).itemsize*n; q=np.stack([np.frombuffer(B,t,n,o+s*k) for k in range(a['count'])]) if s!=np.dtype(t).itemsize*n else np.frombuffer(B,t,a['count']*n,o).reshape(-1,n)
        return q/np.iinfo(q.dtype).max if a.get('normalized') else q
    def img(i):
        t=j['textures'][i]; m=j['images'][t.get('source',0)]; v=j['bufferViews'][m['bufferView']]; o=v.get('byteOffset',0); return lin(np.asarray(Image.open(io.BytesIO(B[o:o+v['byteLength']])).convert('RGB'),float)/255)
    P=[]
    def node(i,M):
        n=j['nodes'][i]
        if 'matrix' in n: Q=np.array(n['matrix'],float).reshape(4,4).T
        else:
            x,y,z,w=n.get('rotation',(0,0,0,1)); Q=np.eye(4); Q[:3,:3]=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])*np.array(n.get('scale',(1,1,1))); Q[:3,3]=n.get('translation',(0,0,0))
        M=M@Q
        if 'mesh' in n:
            for p in j['meshes'][n['mesh']]['primitives']:
                a=p['attributes']; v=acc(a['POSITION']); v=v@M[:3,:3].T+M[:3,3]; t=acc(p['indices']).reshape(-1,3).astype(int) if 'indices' in p else np.arange(len(v)).reshape(-1,3); m=j['materials'][p['material']]; bt=m.get('pbrMetallicRoughness',{}).get('baseColorTexture'); bf=m.get('pbrMetallicRoughness',{}).get('baseColorFactor',(1,1,1,1))
                P.append(dict(v=v,t=t,u=acc(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else np.zeros((len(v),2)),c=acc(a['COLOR_0'])[:,:3] if 'COLOR_0' in a else np.ones((len(v),3)),tex=img(bt['index']) if bt else np.array(bf[:3],float).reshape(1,1,3),sh=m['name'].rsplit('shader',1)[1].split('.')[0]))
        for c in n.get('children',()): node(c,M)
    for r in j['scenes'][j.get('scene',0)]['nodes']: node(r,np.eye(4))
    return P
def sample(T,u,wrap=True):
    h,w=T.shape[:2]; x,y=u[:,0]*w-.5,u[:,1]*h-.5; i,k=np.floor(x).astype(int),np.floor(y).astype(int); f,g=(x-i)[:,None],(y-k)[:,None]; T=T.reshape(h,w,-1); q=lambda a,b:T[b%h,a%w]; return (q(i,k)*(1-f)+q(i+1,k)*f)*(1-g)+(q(i,k+1)*(1-f)+q(i+1,k+1)*f)*g
def head(n):
    P=load(tglb.path(n,0)); V=np.concatenate([p['v'] for p in P]); x0,x1=V[:,0].min(),V[:,0].max(); z1=V[:,1].max(); w=x1-x0; h=min(z1-V[:,1].min(),w*2.6); W,H=int(w*K),int(h*K); C=np.zeros((H,W,3)); A=np.zeros((H,W)); Z=np.full((H,W),-1e9); late=[]
    sdf={k:np.asarray(Image.open(f"{PR}/tex/{f}_sdf.png").convert('L'),float)/255 for k,f in SG.get(n,{}).items()}
    for soft in(0,1):
        for p in P:
            if (p['sh'] in sdf)!=bool(soft): continue
            q=np.column_stack([(p['v'][:,0]-x0)*K,(z1-p['v'][:,1])*K,p['v'][:,2]])
            for t in p['t']:
                a,b,c=q[t]; lo=np.maximum(np.floor(np.minimum(np.minimum(a,b),c)[:2]),0).astype(int); hi=np.minimum(np.ceil(np.maximum(np.maximum(a,b),c)[:2]),(W-1,H-1)).astype(int); d=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
                if abs(d)<1e-9 or (hi<lo).any(): continue
                X,Y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5); s=((X-a[0])*(c[1]-a[1])-(c[0]-a[0])*(Y-a[1]))/d; r=((b[0]-a[0])*(Y-a[1])-(X-a[0])*(b[1]-a[1]))/d; ok=(s>=-1e-6)&(r>=-1e-6)&(s+r<=1+1e-6)
                if not ok.any(): continue
                iy,ix=np.nonzero(ok); s,r=s[ok],r[ok]; iy+=lo[1]; ix+=lo[0]; z=a[2]+(b[2]-a[2])*s+(c[2]-a[2])*r; k=z>Z[iy,ix]-(1e-4 if soft else 0); iy,ix,s,r,z=iy[k],ix[k],s[k][:,None],r[k][:,None],z[k]
                if not len(iy): continue
                g=lambda m:m[t[0]]*(1-s-r)+m[t[1]]*s+m[t[2]]*r; col=g(p['c'] if soft else tone(p['c']))
                if soft: al=np.clip((sample(sdf[p['sh']],g(p['u']))[:,0]-.47)/.06,0,1)[:,None]; C[iy,ix]=C[iy,ix]*(1-al)+col*al; A[iy,ix]=np.maximum(A[iy,ix],al[:,0])
                else: C[iy,ix]=col*sample(p['tex'],g(p['u'])); A[iy,ix]=1; Z[iy,ix]=z
    return Image.fromarray((np.clip(np.dstack([srgb(np.clip(C,0,1)),A]),0,1)*255+.5).astype(np.uint8))
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True)
    for n in('prefab_am_sign_route_cr36_01a','prefab_am_sign_route_fe24_02a','prefab_am_sign_route_int24_01h','prefab_am_sign_route_fh24_00c_','prefab_am_sign_route_rec24_01a','prop_am_sign_road_ramp35_01a','prop_am_sign_road_reg_feed_01a','prop_am_sign_road_floodmarker_01a','prop_am_sign_board_yield_01a','prefab_sign_speedramp36_01a_'):
        im=head(n); im.save(f'{o}/{n}.png'); f=f'{PR}/heads/{n}.png'
        if os.path.exists(f): a=np.asarray(Image.open(f).convert('RGBA'),float); b=np.asarray(im,float); print(n,im.size,'against the Blender one' ,a.shape[1::-1],'off by',(np.abs(a-b)[...,:3][a[...,3]>200].mean().round(2),'outline differs %.2f %%'%(100*((a[...,3]>128)!=(b[...,3]>128)).mean())) if a.shape==b.shape else '-',flush=True)
