"""python make_archives.py -> out/archives/*.rpf : the changed files in three small archives (rows copied from the stock archives, so the boxes the game loads by stay the stock ones),
out/archives/area_lines.txt (the lines for area.meta, in front of sn_metadata.rpf) and out/archives.json (hashes, rows compared with the stock rows)."""
from lib import *
import far
AR={'leonida_effete_models':(MERGED,['structure1','structure1_details','structure2','structure2_dtl','cloth1','cloth2','cloth3','sn_01b_9','sn_01b_11','hi23','hi28']),
    'leonida_effete_maps':(META,['map_hd4','map_lod15','map_lod14','types']),'leonida_effete_occl':(OCCL,['occl']),'leonida_effete_far':(MERGED,['far'])}
BEFORE='platform:/levels/americas/map/environment/island_01/city/suburbs_north/sn_metadata.rpf'
def rows(rpf,inner,key):
    r=subprocess.run([WSSIGN,'rows',rpf,inner,key],capture_output=True,env=dict(os.environ,GAME_EXE=EXE)); assert not r.returncode,r.stderr.decode()[-300:]
    t=r.stdout.decode().split('\n'); return t[0],dict(x.split() if len(x.split())==2 else (x.split()[0],'') for x in t[1:] if x.strip())
def lines(nl='\r\n',names=AR): return ''.join('  <Item>'+nl+'      <filename>platform:/data/'+a+'.rpf</filename>'+nl+'    </Item>'+nl+'  ' for a in names)
def area(stock_,names=AR):
    """area.meta with our lines in front of the district's first archive"""
    b=stock_.decode('utf-8'); nl='\r\n' if '\r\n' in b else '\n'; assert b.count(BEFORE)==1 and 'leonida_effete' not in b; i=b.rindex('<Item>',0,b.index(BEFORE)); return (b[:i]+lines(nl,names).lstrip()+b[i:]).encode('utf-8')
def pack(src,out,ar):
    os.makedirs(out,exist_ok=True); L={}
    for a,(inner,names) in ar.items():
        o=os.path.join(out,a+'.rpf'); r=subprocess.run([WSSIGN,'make',GAME+'/levels.rpf',inner,o]+['%s=%s=%d'%(FILES[n][1].split('.')[0],os.path.join(src,FILES[n][1]),FILES[n][2]) for n in names],capture_output=True,env=dict(os.environ,GAME_EXE=EXE))
        if r.returncode: sys.exit('STOP: '+a+' '+r.stderr.decode()[-400:])
        print(a,os.path.getsize(o),'bytes,',r.stdout.decode().count('read back the same'),'entries read back the same')
        L[a]=dict(size=os.path.getsize(o),sha=sha(open(o,'rb').read()),files={FILES[n][1]:sha(open(os.path.join(src,FILES[n][1]),'rb').read()) for n in names})
    return L
if __name__=='__main__':
    full=pack(J('out','files'),J('out','archives'),AR); T={k:v for k,v in AR.items() if k!='leonida_effete_far'}
    test=pack(J('out','test','files'),J('out','test','archives'),T) if os.path.isdir(J('out','test','files')) else {}
    json.dump(dict(full=full,test=test),open(J('out','archives.json'),'w'),indent=1); s=open(J('src','area.meta'),'rb').read(); import xml.dom.minidom
    for d,n in((J('out'),AR),(J('out','test'),T)): xml.dom.minidom.parseString(area(s,n)); open(os.path.join(d,'area_lines.txt'),'w').write(lines('\n',n))
