"""people_build.py <vicerpf> <wssign> <game folder> <work> <out>: customers in the store. The file with the scenario points of this block comes out of the player's game, gets our points (people.py) and goes into an archive of its own."""
import sys,os,subprocess; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); sys.dont_write_bytecode=True
import people
V,WS,G,W,O=sys.argv[1:6]; X=G+'/game_scarlett_master.exe'; os.makedirs(W,exist_ok=True); ARCH,FILE=people.ARCH,people.FILE
def run(*a):
    r=subprocess.run(a,capture_output=True,creationflags=0x08000000,env=dict(os.environ,GAME_EXE=X)); return r.returncode,r.stdout,(r.stderr or r.stdout).decode('utf8','replace').strip()[-300:]
r,d,e=run(V,'cat','--exe',X,f'{G}/levels.rpf/{ARCH}.rpf/{FILE}.zmt')
if r or not d: sys.exit(f'STOP: the scenario points cannot be read: {e}')
b=people.build(d); f=f'{W}/{FILE}.zmt'; open(f,'wb').write(b)
r,o,e=run(WS,'make',G+'/levels.rpf',ARCH,O+'/leonida_effete_people.rpf',f'{FILE}={f}={len(b)}')
if r: sys.exit(f'STOP: leonida_effete_people: {e}')
print('customers:',len(people.PEOPLE),len(d),'->',len(b),'bytes')
