"""Leonida Outfitters: our two vehicles at the store in Decor District (a Paragon out front, a Sanchez on the lift), as unique vehicles with a name and a marker.
  cars.py make <vicerpf> <exe> <game> <psinw folder> <folder of the finished catalogs> <work folder> <catalog price awards unlocks names: file names there>
      builds everything beside the finished files, changes none of them: work\\rpf (archives for data.rpf), work\\cat (the catalogs and names with our two items)
  cars.py add <vicerpf> <exe> <game> <psinw folder> <data.rpf> <common.rpf> <pack folder> <work folder> <result.json>
      data.rpf    + data/leonida_vehicle_*.rpf, data/leonida_store_cars.rpf; two vehicle sets more in data/ai/vehiclemodelsets_custom.zmt
      common.rpf  ccs_core_vehicle.meta: our four lines in front; area.meta: one line. Every other line stays
      pack        + data/ttdb/vehicles/ttdb_vehicles.ttpf (our own drawings) with its line in the list of picture stores
All or nothing. No game data in this folder: recipe\\*.bin say which parts to copy out of the player's own files, plus our own numbers and shapes; files.json holds the check sums of the results."""
import hashlib, json, os, shutil, subprocess, sys, xml.dom.minidom
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [H, os.path.join(H, '..', 'studio')]
import delta; from gamefile import name64
STUDIO = os.path.join(H, '..', 'studio', 'wssign.exe'); STORE = os.path.join(H, '..', 'leonidastore', 'wssign.exe'); VEHPACK, KEEP = os.path.join(H, 'vehpack.exe'), os.path.join(H, 'signtrial.exe'); LOW = 0x08004000 if os.name == 'nt' else 0
h = lambda n: f'{name64(n[:-4] if n.endswith(".zmt") else n):016x}'; J = os.path.join; sha = lambda b: hashlib.sha256(b).hexdigest()
CORE, AREA, SETS = 'changesets/ccs_core_vehicle.meta', 'data/levels/americas/area.meta', 'data/ai/vehiclemodelsets_custom.zmt'
VEH = ['data/leonida_vehicle_' + x for x in ('badge_r', 'badges', 'plate_paragon', 'meta')]; MAP = 'data/leonida_store_cars'; NORTH = b'<filename>platform:/levels/americas/map/environment/island_01/city/suburbs_north/sn_metadata.rpf</filename>'
MODELS = {'badges': ('paragon_mirror_l_badge', 'vehicles_wyman'), 'badge_r': ('paragon_mirror_r_badge', 'vehicles_rc'), 'plate_paragon': ('paragon_wing_plate_paragon', 'vehicles_draft')}; PARTS = {'': 4944, '_hi': 4960, '_mid': 9424}
def run(*a, exe, env=(), ok=(0,)):
    r = subprocess.run([str(x) for x in a], capture_output=True, stdin=subprocess.DEVNULL, creationflags=LOW, env={**os.environ, 'GAME_EXE': exe, **dict(env)})
    if r.returncode not in ok: raise RuntimeError(os.path.basename(str(a[0])) + ' ' + str(a[1])[-40:] + ': ' + ((r.stderr or r.stdout).decode('utf8', 'replace').strip().splitlines() or ['no message'])[-1][-300:])
    return r.stdout
def rd(p):
    with open(p, 'rb') as f: return f.read()
def wr(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f: f.write(b)
    return p
def make(vicerpf, exe, game, psinw, built, work, *names):
    shutil.rmtree(work, ignore_errors=True); W = lambda *x: J(work, *x); os.makedirs(W('rpf')); os.makedirs(W('cat')); os.makedirs(W('raw')); F = json.load(open(J(H, 'recipe', 'files.json')))
    cat = lambda p: run(vicerpf, 'cat', '--exe', exe, p, exe=exe)
    def file(n, src=None):
        """one file of ours out of the player's own"""
        f = F[n]; src = b''.join(cat(f'{game}/{s}') for s in f['from']) if src is None else src
        if sha(src) != f['src']: raise ValueError(f'a file of the game is not the known one ({f["from"][0].split("/")[-1] if f["from"] else n})')
        ops, own = delta.unpack(rd(J(H, 'recipe', n + '.bin'))); b = delta.apply(src, ops, own)
        if sha(b) != f['sha']: raise ValueError(f'{n} did not come out right')
        return b
    def meta():
        E = {n: wr(W('raw', n + '.zmt'), file(n)) for n in ('lights', 'paragon', 'sanchez')}
        run(KEEP, 'keep', J(game, 'packs.rpf'), '323df7ea46ec4c21', W('rpf', 'meta.rpf'), f'lights_and_vehicleinfo={E["lights"]}', f'paragon/vehicleinfostr={E["paragon"]}', f'sanchez/vehicleinfostr={E["sanchez"]}', exe=exe)
    def models(k):
        m, l = MODELS[k]; a = [f'{m + s}=granger_door_dside_f_badge{s}={wr(W("raw", m + s + ".zdr"), file(m + s))}={v}' for s, v in PARTS.items()]
        run(VEHPACK, 'veh', J(game, 'levels.rpf'), h('levels/americas/vehicles/vehicles_cars_suv'), W('raw', k + '.rpf'), *a, f'{l}=vehicles_cars_suv={wr(W("raw", l + ".zmt"), file(l))}=0', exe=exe); wr(W('rpf', k + '.rpf'), file(k + '_rpf', rd(W('raw', k + '.rpf'))))
    def place():
        z = file('map'); p = wr(W('raw', 'map.zmap'), z); run(STUDIO, 'make', J(game, 'levels.rpf'), h('levels/americas/map/environment/island_01/city/nm1/nm1_metadata'), W('raw', 'map.rpf'), f'{h("nm_06")}@73={p}={len(z)}', exe=exe); wr(W('rpf', 'map.rpf'), file('map_rpf', rd(W('raw', 'map.rpf'))))
    def catalogs():
        I = json.load(open(J(H, 'items.json'), encoding='utf-8')); X = {k: J(built, n) for k, n in zip(('sp', 'price', 'awards', 'unlocks', 'names'), names)}; O = {k: W('cat', n) for k, n in zip(X, names)}
        for k in ('rec', 'lab', 'text'): wr(W('raw', k + '.json'), json.dumps(I[k]).encode())
        wr(W('raw', 'price.tsv'), I['price'].encode()); T = lambda n, *a: run(sys.executable, '-I', '-X', 'utf8', '-B', J(psinw, n), *a, exe=exe, env={'WS_DRAFT': '0'})
        def sp(): T('catwrite.py', X['sp'], W('raw', 'sp1.zmt'), W('raw', 'rec.json')); T('labelset.py', W('raw', 'sp1.zmt'), O['sp'], W('raw', 'lab.json'))
        with ThreadPoolExecutor(4) as e:
            for f in [e.submit(sp), e.submit(T, 'pricewrite.py', X['price'], O['price'], W('raw', 'price.tsv')), e.submit(T, 'awardwrite.py', X['awards'], O['awards'], W('raw', 'rec.json')),
                      e.submit(T, 'unlockwrite.py', X['unlocks'], O['unlocks'], W('raw', 'rec.json')), e.submit(T, 'textwrite.py', 'add', X['names'], O['names'], W('raw', 'text.json'))]: f.result()
        for k, p in O.items():
            if not os.path.exists(p) or os.path.getsize(p) <= os.path.getsize(X[k]) - 65536: raise ValueError(f'{k}: the list with our two vehicles was not made')
    with ThreadPoolExecutor(3) as e:
        for f in [e.submit(catalogs), e.submit(meta), e.submit(place), *(e.submit(models, k) for k in MODELS)]: f.result()
    shutil.rmtree(W('raw')); print('  our vehicles: 5 archives and the catalogs made')
def lines(old, names, before=None, flags=b''):
    add = [n.encode() for n in names if b'<filename>platform:/' + n.encode() + b'.rpf</filename>' not in old]
    if not add: return old
    nl = b'\r\n' if b'\r\n' in old else b'\n'; items = b''.join(nl.join((b'    <Item>', b'      <filename>platform:/' + n + b'.rpf</filename>', *([flags] if flags else []), b'    </Item>', b'')) for n in add)
    if b'<Item>' not in old or before and old.count(before) != 1: raise ValueError('a list of the game has another form')
    i = old.rindex(b'<Item>', 0, old.index(before)) if before else old.index(b'<Item>'); a = old.rfind(b'\n', 0, i) + 1; a = i if old[a:i].strip() else a; new = old[:a] + items + old[a:]; xml.dom.minidom.parseString(new); return new
def pictures(old):
    if b'data/ttdb/vehicles/ttdb_vehicles<' in old: return old
    if old.count(b'</fileList>') != 1: raise ValueError('the list of picture stores has another form')
    nl = b'\r\n' if b'\r\n' in old else b'\n'; item = nl.join((b'  <Item>', b'      <filename>$(root)/data/ttdb/vehicles/ttdb_vehicles</filename>', b'      <fileType>TILED_TEXTURE_FILE</fileType>', b'      <flags>Persistent</flags>', b'      <contents>CONTENTS_DEFAULT</contents>', b'    </Item>', b'  '))
    new = old.replace(b'</fileList>', item + b'</fileList>'); xml.dom.minidom.parseString(new); return new
def add(vicerpf, exe, game, psinw, data, common, pack, work, result):
    W = lambda *x: J(work, 'add', *x); shutil.rmtree(W(), ignore_errors=True); os.makedirs(W()); cat = lambda p: run(vicerpf, 'cat', '--exe', exe, p, exe=exe); own = J(game, 'common.rpf')
    # the lists of common.rpf
    new, more = {}, 0
    for m, t in ((CORE, lambda o: lines(o, VEH, flags=b'      <flags>Persistent</flags>')), (AREA, lambda o: lines(o, [MAP], NORTH))):
        old = cat(f'{common}/{h(m)}'); n = t(old); more += old == cat(f'{own}/{h(m)}')      # one that is changed already is counted there
        if n != old: new[m] = n; wr(W('common', *m.split('/')), n)
    if new:
        run(vicerpf, 'repack', '--exe', exe, '--out', W('common.rpf'), common, W('common'), exe=exe)
        for m, n in new.items():
            if cat(f'{W("common.rpf")}/{h(m)}') != n: raise RuntimeError('a list reads back differently')
    # data.rpf: the two sets, then the archives (older ones of ours are replaced)
    s0 = cat(f'{data}/{h(SETS)}'); a = wr(W('sets0.zmt'), s0); run(sys.executable, '-I', '-X', 'utf8', '-B', J(H, 'sets.py'), a, W('sets1.zmt'), exe=exe, env={'PSINW': psinw}); s1 = rd(W('sets1.zmt')); first = s0 == cat(f'{J(game, "data.rpf")}/{h(SETS)}'); base = data
    if s1 != s0: run(vicerpf, 'replace', '--exe', exe, '--out', W('d1.rpf'), f'{data}/{h(SETS)}.zmt', W('sets1.zmt'), exe=exe); base = W('d1.rpf')
    A = {n: J(work, 'rpf', n.split('vehicle_')[-1] + '.rpf' if 'vehicle_' in n else 'map.rpf') for n in [*VEH, MAP]}; ls = run(vicerpf, 'ls', '--exe', exe, base, exe=exe).decode('utf8', 'replace'); old = [n for n in A if h(n) in ls]
    if old: run(vicerpf, 'edit', '--exe', exe, base, *(x for n in old for x in ('--rm', h(n) + '.rpf')), '-o', W('d2.rpf'), exe=exe); base = W('d2.rpf')
    run(STORE, 'add', base, W('data.rpf'), *(f'{n}={p}' for n, p in A.items()), exe=exe)
    if cat(f'{W("data.rpf")}/{h(SETS)}') != s1: raise RuntimeError('the vehicle sets read back differently')
    n = len(A) + sum(len(run(vicerpf, 'ls', '--exe', exe, p, exe=exe).splitlines()) for p in A.values()) + 1
    stores = J(pack, 'changesets', 'ccs_wardrobe000_ttdb.meta'); t = pictures(rd(stores)); tt = J(pack, 'data', 'ttdb', 'vehicles', 'ttdb_vehicles.ttpf'); os.makedirs(os.path.dirname(tt), exist_ok=True); shutil.copyfile(J(H, 'ttdb_vehicles.ttpf'), tt + '.ws-new'); wr(stores + '.ws-new', t)
    for p in (tt, stores): os.replace(p + '.ws-new', p)
    os.replace(W('data.rpf'), data)
    if new: os.replace(W('common.rpf'), common)
    wr(result, json.dumps({'data': n, 'common': more}).encode()); shutil.rmtree(work, ignore_errors=True); print(f'  our vehicles: {len(A)} archives, the Paragon and the Sanchez stand at the store' + (', in place of older ones' if old else ''))
if __name__ == '__main__':
    a = sys.argv[1:]
    if not (a[:1] == ['make'] and len(a) == 12 or a[:1] == ['add'] and len(a) == 10): sys.exit(__doc__)
    try: (make if a[0] == 'make' else add)(*a[1:])
    except Exception as e: print(f'STOP: {type(e).__name__}: {e}'); sys.exit(1)
