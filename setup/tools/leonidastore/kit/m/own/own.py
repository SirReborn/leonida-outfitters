"""own.py <work> art|clock|wood|watch|mask|signs : runs one maker and puts its files where the store reads them. Lies in kit/m/own."""
import sys,os,json,shutil,subprocess,struct; W=os.path.abspath(sys.argv[1]).replace('\\','/'); V=W+'/m/tree/visit-3'; k=sys.argv[2]; sys.dont_write_bytecode=True
run=lambda d,*a:subprocess.run([sys.executable,*a],cwd=d,check=True)
if k=='art':      # stills.py wants the sign's picture to be there before the step that draws it: an empty one first
    from PIL import Image; g=V+'/shell/src/sign.png'; os.makedirs(os.path.dirname(g),exist_ok=True); Image.new('RGB',(256,256)).save(g); run(V+'/shell','outside.py','art')
if k=='clock': run(V+'/figures/clock','build.py')
if k=='wood':
    s=W+'/m/tree/ingame/signs'; os.makedirs(s+'/writer/out/signs',exist_ok=True); run(s,'build.py')
if k=='watch':
    S=W+'/a/store-walk-2026-12-26/watches2/still'; F=V+'/figures/watches'; os.makedirs(S+'/out',exist_ok=True); run(S,'watch_build.py')
    for d in(F+'/models',F+'/pictures',V+'/site/sections/VAULT/still/out'): os.makedirs(d,exist_ok=True)
    for n in('lo_si_watch_octane_gator','lo_si_watch_quantum_apex'): shutil.copy2(f'{S}/out/{n}.zdr',F+'/models'); shutil.copy2(f'{S}/out/{n}.zdr',V+'/site/sections/VAULT/still/out')
    shutil.copy2(S+'/out/lo_si_watch_pictures.ttpf',F); [shutil.copy2(f'{S}/out/pictures/{p}',F+'/pictures') for p in os.listdir(S+'/out/pictures')]
if k=='mask':
    sys.path.insert(0,V+'/figures/lib'); from n64 import name64,joaat
    J={r['name']:r for r in json.load(open(V+'/figures/out/stills.json'))['stills']}; r=J['lo_si_msk_hockeywhite']; new='lo_si_msk_hockeyred'; d=open(f"{V}/figures/out/models/{r.get('same_as') or r['name']}.zdr",'rb').read(); a=(r.get('same_as') or r['name'])
    m0=a.encode()+b'.#dr\0'; assert d.count(m0)==1; d=bytearray(d.replace(m0,(new.encode()+b'.#dr\0').ljust(len(m0),b'\0'))); p0,p1=a+'_pal',new+'_pal'
    assert d.count(name64(p0).to_bytes(8,'little'))==2; d=bytearray(bytes(d).replace(name64(p0).to_bytes(8,'little'),name64(p1).to_bytes(8,'little')).replace(joaat(p0).to_bytes(4,'little'),joaat(p1).to_bytes(4,'little')))
    o=next(o for o in range(0,11400,8) if struct.unpack_from('<I',d,o)[0]==0x982 and 0x60000000<=struct.unpack_from('<Q',d,o+8)[0]<0x61000000); n=struct.unpack_from('<I',d,o-8)[0]; q=11408+struct.unpack_from('<Q',d,o+8)[0]-0x60000000; print('table was',bytes(d[q:q+8]).hex(),n); d[q:q+n]=bytes((172,24,22,255))*(n//4)
    E=V+'/figures/extra'; os.makedirs(E+'/models',exist_ok=True); open(f'{E}/models/{new}.zdr','wb').write(d); json.dump([dict(name=new,key64='%016x'%name64(new),box=r['box'],painted=r['painted'],pictures=r['pictures'],bytes=len(d),triangles=r['triangles'])],open(E+'/stills.json','w'),indent=1); os.makedirs(V+'/site/sections/COSTUMES/still/out',exist_ok=True); open(f'{V}/site/sections/COSTUMES/still/out/{new}.zdr','wb').write(d)

if k=='signs': run(W+'/m/own','faces.py',W+'/a/store-team-1/kit',V+'/figures/signs',V+'/figures/out/signs')
