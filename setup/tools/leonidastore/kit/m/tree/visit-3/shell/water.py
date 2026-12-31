"""The water of ACTIVITY's pool: the game's own small sheet bk04_aptf1b_spa_water (material water_bucket), its four points moved, no byte shifts. From visit-1/own-water/make_water.py (sheet a). build(out) -> archive; used by make_effete.py. Game data in it: never ship."""
import os,sys,struct,subprocess; HERE=os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode=True; TEAM=HERE+'/../..'; sys.path.append(TEAM+'/ingame/shell')
import numpy as np
NAME_='ws_effete_water'; W,L=1.76,3.86; AT_=(2.90,3.55,.41); BOX=[[-W/2,-L/2,0.],[W/2,L/2,0.]]; V=0x6a0
def sheet():
    import zdr; d=bytearray(open(TEAM+'/visit-1/own-water/src/bk04_aptf1b_spa_water.zdr','rb').read()); n0=len(d); z=zdr.load(bytes(d),V); g=z.geo[0]; (po,ps,_),(uo,us,_)=g['slots'][0],g['slots'][28]; b=V+g['vd']; lo,hi=np.array(z.box[0]),np.array(z.box[1])
    Q=np.array([(-W/2,-L/2,0),(W/2,-L/2,0),(W/2,L/2,0),(-W/2,L/2,0)]); T=(Q[:,:2]+(W/2,L/2))*.482; assert g['n']==4
    for i in range(4): struct.pack_into('<3f',d,b+po+ps*i,*Q[i]); struct.pack_into('<2f',d,b+uo+us*i,*T[i])
    m=next(o for o in range(0x50,V-32,4) if all(abs(x-y)<2e-3 for x,y in zip(struct.unpack_from('<3f',d,o),lo)) and all(abs(x-y)<2e-3 for x,y in zip(struct.unpack_from('<3f',d,o+16),hi)))
    for o in(0x30,m): struct.pack_into('<3f',d,o,*BOX[0]); struct.pack_into('<3f',d,o+16,*BOX[1])
    struct.pack_into('<f',d,0x2c,(W*W+L*L)**.5/2+.01); y=zdr.load(bytes(d),V); R=zdr.pos(y,y.geo[0]); assert len(d)==n0 and np.allclose(R.min(0),BOX[0],atol=2e-4) and np.allclose(R.max(0),BOX[1],atol=2e-4); return bytes(d)
def build(out,Lk,key):
    EXE=Lk.GAME+'/game_scarlett_master.exe'; env={**os.environ,'GAME_EXE':EXE}; HX,ENT='%016x'%key('levels/americas/interiors/unique/bk_interiors'),'f7fef7089c9a8b6c'; WS='@W@/a/store-interior-2/tool/wssign.exe'; T=HERE+'/src/tmp/'
    def run(*a): q=subprocess.run(a,capture_output=True,env=env); assert not q.returncode,(a[:3],(q.stdout+q.stderr)[-600:]); return q.stdout
    open(T+'w.zdr','wb').write(sheet()); open(T+'wb.bin','wb').write(run(Lk.V,'cat','--exe',EXE,f'{Lk.GAME}/levels.rpf/{HX}.rpf/{ENT}.zdr')); run(WS,'make',Lk.GAME+'/levels.rpf',HX,T+'w2.rpf',f'{ENT}={T}wb.bin={V}',f'{key(NAME_):016x}:{ENT}={T}w.zdr={V}'); os.path.exists(out) and os.remove(out); run(Lk.V,'edit','--exe',EXE,'--rm',ENT+'.zdr','-o',out,T+'w2.rpf'); [os.remove(T+x) for x in('w.zdr','wb.bin','w2.rpf')]
if __name__=='__main__': print(len(sheet()),'bytes')
