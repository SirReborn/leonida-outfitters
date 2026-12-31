"""python build.py : shapes.json -> writer/out/signs/*.zdr (writer/ = own frozen copy of the shell's writer, so that work on the shell does not touch the signs) -> out/signs.rpf + ../signs.json (make_store.py takes it from there). The shell's writer does the work: one shader, the game's plain plaster picture, own colours."""
import os,sys,json,subprocess,types,numpy as np
H=os.path.dirname(os.path.abspath(__file__)); SH=H+'/writer'; os.chdir(SH); sys.path.insert(0,SH); os.makedirs('out/signs',exist_ok=True); os.makedirs(H+'/out',exist_ok=True)
src=open('writez.py',encoding='utf-8').read(); assert src.count("open('out/shell.json','w')")==1; src=src.replace("open('out/shell.json','w')","open('out/signs/'+NAME+'.json','w')")
W=types.ModuleType('signz'); W.__file__=SH+'/writez.py'; exec(compile(src,'signz','exec'),W.__dict__)
G='@G@/'; EXE=G+'game_scarlett_master.exe'; V='@V@'; WS='@W@/a/store-interior-2/tool/wssign.exe'
short=lambda n:n.replace('lo_sign_','lo_')          # the frame's name has room for 22 letters
R=json.load(open(H+'/shapes.json'))
models=[]; box={}; arg=[]
for name,r in R.items():
    P,N=np.array(r['p']),np.array(r['n']); N/=np.linalg.norm(N,axis=1)[:,None]; cols=sorted(set(r['c'])); assert len(cols)<=16; W.shell.PAL[:]=[('rose',c) for c in cols]      # 'rose' = divided by the mean of the plaster picture
    c=np.array([cols.index(x) for x in r['c']]); n=len(c); parts=[]
    # order: by side (direction of the face), then along x: neighbours stay together. Four parts (the frame's), ten boxes
    o=np.lexsort((P.reshape(n,3,3)[:,:,0].mean(1).round(2),N[::3,1].round(1))); cut=np.linspace(0,n,11).astype(int); q=0
    for nb in(3,3,2,2):
        s=types.SimpleNamespace(name='plaster',p=[],n=[],uv=[],c=[],t=[],b=[]); seen={}
        for b in range(nb):
            for i in o[cut[q]:cut[q+1]]:
                f=[]
                nn=N[3*i:3*i+3]; ax=int(np.abs(nn.mean(0)).argmax()); uvk=[k for k in range(3) if k!=ax]
                for k in range(3):
                    p=P[3*i+k]; key=(*p,*nn[k],c[i],ax)
                    if key not in seen: seen[key]=len(s.p); s.p.append(p.tolist()); s.n.append(nn[k].tolist()); s.uv.append([p[uvk[0]]/2,-p[uvk[1]]/2]); s.c.append(int(c[i]))
                    f.append(seen[key])
                if len(set(f))==3: s.t.append(tuple(f)); s.b.append(b)
            q+=1
        parts.append(s)
    W.NAME=short(name); assert len(W.NAME)<=22; W.shell.parts=lambda:parts; W.main(f'out/signs/{W.NAME}.zdr'); J=json.load(open(f'out/signs/{W.NAME}.json')); models.append(dict(name=W.NAME,box=J['box'],triangles=n)); arg.append(f"{J['key64']}:3f12fb41994ca258=out/signs/{W.NAME}.zdr={J['virtual']}"); assert J['virtual']==11408,J['virtual']
