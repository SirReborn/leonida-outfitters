"""python -I make_rows.py <game folder> <vicerpf.exe> <out folder> [rows.json]      our own mannequin rows, made out of the player's own files. INSTALLS NOTHING.
Reads (never writes): <game>/packs.rpf (kit_settings.zmt, character_kits_streamed.zmt), <game>/pack/wardrobe000 (its list + kit files, only to refuse a number that is taken).
Out:  <out>/pack/wardrobe000/data/metaped/kit_settings_leonida_store.zmt      a second KIT_SETTINGS file: the player's file, its rows replaced by ours, the two lists the loader ADDS to left empty
      <out>/pack/wardrobe000/data/metaped/character_kits_leonida_store.zmt    a kit file with our bundles only (body pieces + clothes each row names)
      <out>/pack/wardrobe000/changesets/ccs_wardrobe000_metaped.meta          the installed list + two entries (nothing else touched; run again on a list that has them: no change)
      <out>/own_rows.json                                                     row number per figure, for the place files
Both .zmt hold game data: made on the player's PC, never shipped. rows.json and this script may ship.
Facts: handoff/research/store-mannequin-rows.md. The game's own list names the first file with <fileType>KIT_SETTINGS</fileType>, <flags>Persistent</flags>, no extension [data]."""
import os,sys,struct,json,subprocess; H=os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode=True
PS=os.environ['PSINW']; sys.path.insert(0,os.path.abspath(PS))
from psin import Psin,u16,u32,u64
import kitbundlewrite as K
PK=os.environ['STORE_PACK']; J=K.joaat; BASEK='packs.rpf/packs/base/data/'; PACK='pack/wardrobe000/'; KS,KK='kit_settings_leonida_store','character_kits_leonida_store'; LIST=PACK+'changesets/ccs_wardrobe000_metaped.meta'
ROWT,ROWS,LAYER,MAPB,GROUP=0x1B5AB63D,0x40,0x20,0x30,0xB7CD1036
hx=lambda s:int(s,16)
def stop(*a): sys.exit('STOP: '+' '.join(map(str,a)))
def cat(exe,v,p):
    r=subprocess.run([v,'--exe',exe,'cat',p],capture_output=True)
    if r.returncode or r.stdout[:4]!=b'PSIN': stop('cannot read',p,r.stderr.decode(errors='replace')[-200:])
    return r.stdout
def rowlist(p):
    b,o=p.ref(p.root_ref); n=u32(p.bdata[b],o+ROWS); rb,ro=p.ref(u64(p.bdata[b],o+ROWS+8)); assert p.blocks[rb][0]==ROWT and ro==0 and len(p.bdata[rb])==28*n,'row list'
    return b,o,rb,[struct.unpack_from('<2I4B4I',p.bdata[rb],28*i) for i in range(n)]
def tags(p,rec,o): _,_,els=K.map113(p,rec,o); return {u32(e,0):[u32(v,0) for v in K.arr92(p,e,8,4)[1]] for e in els}
def members(p,rec): return [struct.unpack('<II',x) for x in K.arr92(p,rec,0x38,8)[1]]
def ids_of(p): return set(K.kit_categories(p))|{u32(r,0) for s in(0,1) for r in K.bundles(p,s)}
def settings(raw,new):
    p=Psin(raw); assert p.build()==raw,'the file does not come back byte for byte'
    b,o,rb,_=rowlist(p); p.bdata[rb]=bytearray(b''.join(new)); p.blocks[rb][1]=len(p.bdata[rb]); struct.pack_into('<2I',p.bdata[b],o+ROWS,len(new),len(new))
    p.bdata[b][o+LAYER:o+LAYER+16]=bytes(16)                                          # KitLayer table: the loader adds its records to those there (0x5545C86..0x5545D08)
    nb,mc=u32(p.bdata[b],o+MAPB),u32(p.bdata[b],o+MAPB+4); mb,mo=p.ref(u64(p.bdata[b],o+MAPB+8)); k=0
    for i in range(nb):
        for j in range(16):
            if p.bdata[mb][mo+0x190*i+j]<0x80: k+=1; at=mo+0x190*i+0x10+24*j; p.bdata[mb][at+8:at+24]=bytes(16)      # lists of map 35FF19D7: added to as well (0x5545E2F..0x5546154); an empty one is passed over
    assert k==mc,('map 35FF19D7',k,mc); return p.build()
def bundle(g,o,t,key,mem,cats,ints):
    """copy of the game's bundle t (record in g) under a new key with other members"""
    rec=bytearray(t); struct.pack_into('<I',rec,0,key); new=b''; _,et,els=K.map113(g,t,8)
    for e in els:
        vt,vals=K.arr92(g,e,8,4); e=bytearray(e)
        if u32(e,0)==K.T_CATS: vals=[struct.pack('<I',c) for c in cats]
        struct.pack_into('<IIQ',e,8,len(vals),len(vals),o.put(vt,b''.join(vals)) if vals else 0); new+=bytes(e)
    struct.pack_into('<Q',rec,0x10,o.put(et,new)); _,et,els=K.map113(g,t,0x20); new=b''
    for e in els:
        vt,_=K.arr92(g,e,8,4); e=bytearray(e); v=ints[u32(e,0)]; struct.pack_into('<IIQ',e,8,len(v),len(v),o.put(vt,struct.pack('<%dI'%len(v),*v)) if v else 0); new+=bytes(e)
    if els: struct.pack_into('<Q',rec,0x28,o.put(et,new))
    struct.pack_into('<IIQ',rec,0x38,len(mem),len(mem),o.put(K.MEMBER,b''.join(struct.pack('<II',*m) for m in mem))); return bytes(rec)
def listing(t):
    nl='\r\n' if '\r\n' in t else '\n'
    if t.count('  </fileList>')!=1: stop('the list of kit files is not as expected')
    for n,y in((KK,'CHARACTER_KITS'),(KS,'KIT_SETTINGS')):                             # bundles before the rows that name them
        if f'/{n}</filename>' not in t: t=t.replace('  </fileList>',nl.join(['    <Item>',f'      <filename>$(root)/data/metaped/{n}</filename>',f'      <fileType>{y}</fileType>','      <flags>Persistent</flags>','      <contents>CONTENTS_DEFAULT</contents>','    </Item>','  </fileList>']))
    return t
def main(game,vice,out,recipe=os.path.join(H,'rows.json')):
    out=os.path.abspath(out); low=os.path.normcase(out)
    if any(x in low for x in(os.path.normcase(os.path.abspath(game)),'vodka','cnf-larp')): stop('not into the game or a loader folder')
    exe=game+'/game_scarlett_master.exe'; raw=cat(exe,vice,f'{game}/{BASEK}kit_settings.zmt'); gk=Psin(cat(exe,vice,f'{game}/{BASEK}character_kits_streamed.zmt')); R={r[0]:r for r in rowlist(Psin(raw))[3]}; B={u32(r,0):r for r in K.bundles(gk,0)}; cats_of=K.kit_categories(gk)
    taken=set(R)|{r[6] for r in R.values()}|ids_of(gk); md=os.path.join(PK,'data/metaped'); mine=[]
    from_pack={}
    for f in sorted(os.listdir(md)) if os.path.isdir(md) else []:
        if f.startswith('character_kits') and f!=KK+'.zmt':
            p=Psin(open(os.path.join(md,f),'rb').read()); taken|=ids_of(p); mine.append(f)
            for i,c in K.kit_categories(p).items():
                if i not in cats_of: from_pack[i]=c      # a piece the game only loads with one passer-by; our clothing pack keeps it loaded
    e=Psin(gk.build()); b,o=e.ref(e.root_ref); t=e.blocks[b][0]; root=bytearray(e.structs[t][0]); e.blocks=[[t,len(root)]]; e.bdata=[root]; e.root_ref=Psin.mkref(0,0)
    for s in e.secs:
        if s[0]==b'LRSC': struct.pack_into('<Q',e.d,s[1]+0x18,e.root_ref); struct.pack_into('<H',e.d,s[1]+0x44,1)
    O=K.Out(e); rows=[]; recs=[]; own=[]
    for q in json.load(open(recipe,encoding='utf-8'))['rows']:
        row,bun=J(q['row']),J(q['bundle']); old=R.get(hx(q['base_row'])) or stop('the game has no row',q['base_row']); t=B.get(old[6]) or stop('no bundle',q['base_row'])
        if {row,bun}&taken or row==bun: stop('number taken already',q['row'],'%08X %08X'%(row,bun))
        taken|={row,bun}; have=members(gk,t); drop={hx(x) for x in q['drop']}
        if not drop<={m for m,_ in have}: stop(q['row'],'a piece to take out is not in the row')
        mem=[m for m in have if m[0] not in drop]
        for i,s in q['add'].items():
            i=hx(i)
            if s.startswith('like:'): s=dict(members(gk,B[R[hx(s[5:])][6]])).get(i) or stop(q['row'],'%08X'%i,'is not in the row it should be copied from')
            else: s=hx(s)
            mem.append((i,s))
        head=[m for m in mem if cats_of.get(m[0])==0xA3F0DB54]; mem=head+[m for m in mem if m not in head]      # the head before what sits on it, as in the game's rows with hats
        need=[m for m,_ in mem if m not in cats_of and m in from_pack]; cats_of.update({m:from_pack[m] for m in need}); bad=[m for m,_ in mem if m not in cats_of]
        if bad: stop(q['row'],'neither in the game nor in the clothing pack:',['%08X'%x for x in bad])
        if {m for m,_ in mem}!={hx(x) for x in q['want'].split()}: stop(q['row'],'other pieces than asked for')
        tg,iv=tags(gk,t,8),tags(gk,t,0x20); oc=tg[K.T_CATS]; now=[cats_of[m] for m,_ in mem]; cats=[c for c in oc if c in now]
        for i in q['add']:
            if cats_of[hx(i)] not in cats: cats.append(cats_of[hx(i)])
        ints={k:[dict(zip(oc,v)).get(c,0) if c in oc else 0 for c in cats] for k,v in iv.items()}
        recs.append(bundle(gk,O,t,bun,mem,cats,ints)); new=list(old); new[0]=row; new[6]=bun; new[9]=J(q['pose']) if q.get('pose') else old[9]; rows.append(struct.pack('<2I4B4I',*new))
        own.append(dict(n=q['n'],who=q['who'],model=q['model'],row='%08X'%row,bundle='%08X'%bun,pose='%08X'%new[9],members=['%08X:%08X'%m for m in mem],stand_in=q['stand_in'],needs_clothing_pack=['%08X'%x for x in need])); print('%d  row %08X  bundle %08X  pose %08X  %s  %d pieces  %s%s'%(q['n'],row,bun,new[9],q['model'],len(mem),q['who'],'   NEEDS OUR CLOTHING PACK for '+' '.join('%08X'%x for x in need) if need else ''))
    first=O.put(K.BUNDLE,b''.join(recs)); rb,ro=K.root_bytes(e); struct.pack_into('<IIQ',e.bdata[rb],ro+K.SEC0,len(recs),len(recs),first)
    P=lambda *a:os.path.join(out,*a); [os.makedirs(P(PACK+d),exist_ok=True) for d in('data/metaped','changesets')]
    open(P(PACK+f'data/metaped/{KS}.zmt'),'wb').write(settings(raw,rows)); open(P(PACK+f'data/metaped/{KK}.zmt'),'wb').write(e.build())
    src=os.path.join(PK,LIST[len(PACK):])
    if os.path.exists(src): open(P(LIST),'w',encoding='utf-8',newline='').write(listing(open(src,encoding='utf-8',newline='').read()))
    else: print('NOTE: the clothing pack is not installed, no list written')
    json.dump(own,open(P('own_rows.json'),'w'),indent=1); print('kit files looked at for taken numbers:',', '.join(['the game\'s']+mine)); [print(os.path.getsize(os.path.join(r,f)),os.path.relpath(os.path.join(r,f),out)) for r,_,fs in os.walk(out) for f in fs]
if __name__=='__main__':
    if len(sys.argv) not in(4,5): sys.exit(__doc__)
    main(*sys.argv[1:])
