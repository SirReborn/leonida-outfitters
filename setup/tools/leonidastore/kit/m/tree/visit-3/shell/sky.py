"""The glass roofs over the hall let the day in (12-27). DAY = 1 (default: open roof + day lamps) | sky (open roof only) | 0 (as before).
prop_am_skylight_06a, the game's skylight for SOLID roofs, has painted panes: plain solid material 512937B5, one side only. From below one looks through their missing back, but sun and traced sky light stop there.
The game's true roof glass (bk_04_building_02_pent_skylight_glass, dn_33, nb_24, nm33) is never part of the traced light. So: the same frame without its panes under a name of our own; the four stock ones of the city map go under the floor (city/make_maps.py).
build(out) -> archive, used by make_effete.py. Game data in it: never ship."""
import os,sys,struct,subprocess; HERE=os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode=True; TEAM=HERE+'/../..'; sys.path.append(TEAM+'/ingame/shell')
DAY=os.environ.get('DAY','1'); assert DAY in('0','1','sky'),'DAY = 1, sky or 0'
NAME_='ws_effete_skylight'; V=20672; HX,ENT='53a64b36087a9968','a167e3fcd14759dd'; AT_=[(13.87,y,9.33) for y in(5.70,8.20,10.70,13.20)]; YAW=90; BOX=[[-1.137,-2.486,0.],[1.135,2.484,.747]]      # the lids against the rain stand in the city map (city/make_maps.py SKY)
PANE='a968ddd9d8428de2'      # box: header of the model
def frame(d):
    """all distances of the model: the triangles of the painted panes point three times at one corner: nothing drawn, no byte moves"""
    import zdr; d=bytearray(d); n0=len(d); out=[]
    for level in(0x50,0x58,0x60,0x68):
        if not struct.unpack_from('<Q',d,level)[0]: continue
        c=bytearray(d); c[0x50:0x58]=d[level:level+8]; z=zdr.load(bytes(c),V)      # the reader takes the list of the nearest distance
        for g in z.geo:
            if PANE not in ['%016x'%t for t in z.sh[g['shader']]['tex'].values() if t]: continue
            ib=z.V(g['ds']); o=z.Q(ib+0x18)-0x60000000; nc=struct.unpack_from('<I',z.G,o)[0]&0xFFFF; nt,=struct.unpack_from('<I',z.G,o+4); at=V+o+12+16*nc
            if any(at==a for _,a,_ in out): continue
            for k in range(nt): w,=struct.unpack_from('<I',d,at+4*k); a=w&127; struct.pack_into('<I',d,at+4*k,(w>>21)<<21|a<<14|a<<7|a)
            out.append((level,at,nt))
    assert out and len(d)==n0; return bytes(d),out
def build(out,Lk,key):
    EXE=Lk.GAME+'/game_scarlett_master.exe'; env={**os.environ,'GAME_EXE':EXE}; WS='@W@/a/store-interior-2/tool/wssign.exe'; T=HERE+'/src/tmp/'
    def run(*a): q=subprocess.run(a,capture_output=True,env=env); assert not q.returncode,(a[:3],(q.stdout+q.stderr)[-600:]); return q.stdout
    s=run(Lk.V,'cat','--exe',EXE,f'{Lk.GAME}/levels.rpf/{HX}.rpf/{ENT}.zdr'); d,n=frame(s); open(T+'s.zdr','wb').write(d); open(T+'sb.bin','wb').write(s); run(WS,'make',Lk.GAME+'/levels.rpf',HX,T+'s2.rpf',f'{ENT}={T}sb.bin={V}',f'{key(NAME_):016x}:{ENT}={T}s.zdr={V}'); os.path.exists(out) and os.remove(out); run(Lk.V,'edit','--exe',EXE,'--rm',ENT+'.zdr','-o',out,T+'s2.rpf'); [os.remove(T+x) for x in('s.zdr','sb.bin','s2.rpf')]; return n
