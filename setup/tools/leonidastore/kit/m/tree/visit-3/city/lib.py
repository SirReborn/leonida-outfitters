"""Shared by the builders of visit-3/city: paths, the frame of the building, the stock files (read from the player's own game, checked by hash)."""
import sys,os,struct,hashlib,json,subprocess,math
sys.dont_write_bytecode=True
import numpy as np
H=os.path.dirname(os.path.abspath(__file__)); BASE_=os.path.abspath(os.path.join(H,'..','..'))
J=lambda *p:os.path.join(H,*p)
V='@V@'; GAME=os.environ.get('GTA6','@G@'); EXE=GAME+'/game_scarlett_master.exe'
WSSIGN='@W@/a/studio-real-room-1/tool/target/release/wssign.exe'
SN='levels.rpf/%s.rpf/'; MERGED,META,OCCL='b489049fe724a8e5','74100d1a7768d503','f36d5a56dad7e162'
# name -> (inner archive, entry, virtual size, whole size)
FILES={
 'structure1':(MERGED,'eac635080075c426.zdr',164688,1082592),'structure1_details':(MERGED,'51c95fa908bfbf4e.zdr',25216,114192),
 'structure2':(MERGED,'d1cdfb828d798b2d.zdr',175552,1186304),'structure2_dtl':(MERGED,'754286c7c93284fb.zdr',88256,764240),
 'sn_01b_9':(MERGED,'cc82a3ff7c528648.zbn',130064,130064),'sn_01b_11':(MERGED,'188c2db447d7fcdc.zbn',80992,80992),
 'hi23':(MERGED,'609e30973972ce06.zbn',85616,85616),'hi28':(MERGED,'56e63891e7e6e3c5.zbn',63168,63168),
 'map_hd4':(META,'5edd6872a2b7d378.zmap',80448,80448),'map_lod15':(META,'d8ad255ff270bab1.zmap',32592,48976),'map_lod14':(META,'e7e4b635a1d05a42.zmap',78256,100016),
 'cloth1':(MERGED,'a5ded7849c914e66.zdr',10224,95248),'cloth2':(MERGED,'0a9bf5ca10745701.zdr',10192,85056),'cloth3':(MERGED,'f43d4f2c9d7aa04a.zdr',24464,72816),'types':(META,'97d06c6138d72c11.ztyp',28720,28720),
 'occl':(OCCL,'14e1c1f8cdbe915c.zmap',1250784,1250784)}
def cat(path):
    r=subprocess.run([V,'cat','--exe',EXE,GAME+'/'+path],capture_output=True)
    if r.returncode: raise RuntimeError(r.stderr.decode(errors='replace')[-400:])
    return r.stdout
def stock(n):
    a,e,v,size=FILES[n]; p=J('src',n+os.path.splitext(e)[1])
    if not os.path.exists(p): d=cat(SN%a+e); os.makedirs(J('src'),exist_ok=True); open(p,'wb').write(d)
    d=open(p,'rb').read(); assert len(d)==size,(n,len(d)); return d
sha=lambda d:hashlib.sha256(d).hexdigest()
O=np.array([-400.4505,2171.5397,2.30]); A=math.radians(5); C5,S5=math.cos(A),math.sin(A)
def loc(P): P=np.asarray(P,float); q=P-O; return np.stack([q[...,0]*C5+q[...,1]*S5,-q[...,0]*S5+q[...,1]*C5,q[...,2]],-1)
def world(P): P=np.asarray(P,float); return np.stack([O[0]+P[...,0]*C5-P[...,1]*S5,O[1]+P[...,0]*S5+P[...,1]*C5,P[...,2]+O[2]],-1)
