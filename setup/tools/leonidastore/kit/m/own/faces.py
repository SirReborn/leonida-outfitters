"""faces.py <kit of the sign readers> <heads.py folder> <out>: signs_0..2.png of the road signs in WORK, drawn from the player's own game. Lies in kit/m/own.
Every sign goes into the box it has in our shapes (boxes.json), so shapes and picture always fit. Letters = distance pictures of the game, laid straight here."""
import sys,os,json,zlib; sys.dont_write_bytecode=True; import numpy as np; from PIL import Image; import concurrent.futures as cf
H=os.path.dirname(os.path.abspath(__file__)); KIT,HD,OUT=sys.argv[1:4]; T=KIT+'/letters'; os.environ.update(SIGNKIT=KIT,SIGNPROPS=T); sys.path[:0]=[KIT,HD]; J=json.load(open(H+'/boxes.json')); K=1400; P='xxyyxyyxyxyxyx'
def straight(a,W,B=128):
    yy,xx=np.mgrid[0:W,0:W]; o=(yy//B*(W//B)+xx//B)<<14; bx,by=xx%B,yy%B; i=j=0
    for k,c in enumerate(P):
        if c=='x': o=o|((bx>>i&1)<<k); i+=1
        else: o=o|((by>>j&1)<<k); j+=1
    return a[o]
def letters(G):
    import ttpfbig as t,subprocess,glob,fetch; os.makedirs(T+'/tex',exist_ok=True); json.dump(J['letters'],open(T+'/signs.json','w'))
    for s,L in J['stores'].items():
        for x,v in t.read(f'{G}{s}',{int(h,16) for h in L}).items():
            w,h=(v[1]&0x3fff)+1,(v[1]>>14&0x3fff)+1; o=f'{T}/tex/{x:016x}'
            if v[2]&0xfff==0xe1: Image.fromarray(straight(np.frombuffer(b''.join(zlib.decompress(q[2]) if q[2][:1]==b'x' else q[2] for q in v[3]),np.uint8)[:w*h*4].reshape(-1,4)[:,0],w)).save(o+'_sdf.png')
            else: subprocess.run([fetch.V,'convert','-o',o,f'{G}{s}/{x:016x}'],capture_output=True,creationflags=0x4000); Image.open(glob.glob(o+'/**/*.png',recursive=True)[0]).convert('RGB').convert('L').save(o+'_sdf.png')
def one(m): import heads; return m,heads.head(m)
def face(im,r):
    im=im.crop((0,int(r['top']*K),im.width,min(im.height,int(r['bottom']*K)))); a=np.array(im).astype(float); al=a[...,3]>128; x0,y0,x1,y1=r['box']; assert a.shape[0]>=y1 and a.shape[1]>=x1,(r,a.shape)
    bg=a[(y0+y1-1)//2,x0+int(.06*(x1-1-x0)),:3]; a[...,:3]=np.where(al[...,None],a[...,:3],bg); return Image.fromarray(a[y0:y1,x0:x1,:3].astype(np.uint8))
if __name__=='__main__':
    import fetch; letters(fetch.G); M=sorted({r['model'] for r in J['signs']})
    for d in('glb','glbt2','raw'): os.makedirs(f'{KIT}/{d}',exist_ok=True)
    sys.path.insert(0,HD)
    I=dict(map(one,M)); N=max(r['pic'] for r in J['signs'])+1; pics=[Image.new('RGB',(512,512),(120,120,120)) for _ in range(N)]
    for r in J['signs']: im=face(I[r['model']],r); f=min(252/im.width,252/im.height); q=im.resize((max(1,int(im.width*f)),max(1,int(im.height*f))),Image.LANCZOS); assert q.size==tuple(r['size']),(r,q.size); pics[r['pic']].paste(q,tuple(r['at']))
    os.makedirs(OUT,exist_ok=True); [p.save(f'{OUT}/signs_{i}.png') for i,p in enumerate(pics)]; print(len(J['signs']),'road signs on',N,'pictures')
