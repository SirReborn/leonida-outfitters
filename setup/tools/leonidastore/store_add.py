"""Leonida Outfitters: the store in Decor District (made by store_build.py) goes into what the setup has just built.
  store_add.py add <vicerpf> <exe> <game> <data.rpf> <common.rpf> <pack folder> <out folder of store_build.py> <work folder> <result.json>
  store_add.py look <vicerpf> <exe> <game> <mods folder or -> <data.rpf of another mod or ->      prints one line per file of another mod that changes the same corner of the city; exit 3 = there is one
  data.rpf    + data/leonida_effete_*.rpf (14)
  common.rpf  interiors.meta: our six lines at the end; area.meta: our five lines before the first line of suburbs_north, whose map files ours take the place of (the game takes the first it finds). navmesh.meta: two lines in front; americas.meta: our customers in front of the game's scenario points. Every other line stays
  pack        + data/ttdb/props/ttdb_props.ttpf with its line in the list of picture stores; + the two outfits of the mannequins (rows\\make_rows.py)
All or nothing: with any trouble every file stays as it is. result.json = {'data': n, 'common': n}: what `vicerpf diff` against the game shows more.
An archive of ours that is in data.rpf already (an install by hand, or our own file that another mod changed) is replaced, no line is written twice."""
import json, os, re, shutil, struct, subprocess, sys, xml.dom.minidom
H = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(H, '..', 'studio'))
from gamefile import name64
WSSIGN = os.path.join(H, '..', 'studio', 'wssign.exe'); LOW = 0x08004000 if os.name == 'nt' else 0
LV = 'data/levels/americas/'; ROOMS, AREA, GROUND, PEOPLE = LV + 'interiors.meta', LV + 'area.meta', LV + 'navmesh.meta', LV + 'americas.meta'
LISTS = {ROOMS: ('room_shell', 'room_stills', 'room_water', 'room_sky', 'room_models', 'room_defs'), AREA: ('models', 'maps', 'occl', 'far', 'room_maps'), GROUND: ('nav', 'nav_swaps'), PEOPLE: ('people',)}
NAMES = ['data/leonida_effete_' + x for L in LISTS.values() for x in L]
NORTH = b'<filename>platform:/levels/americas/map/environment/island_01/city/suburbs_north/sn_metadata.rpf</filename>'
GAME_PACKS = {'core_bvh4', 'core_licenses', 'core_restofworld', 'core_restofworld001', 'shared_minigame000', 'shared_minigame000_bvh4', 'story000', 'story000_bvh4', 'story000_restofworld', 'wardrobe000'}      # the game's own, and ours
POINTS = b'<filename>platform:/levels/americas/scenario/scenarioregions.rpf</filename>'
ERRORS = (RuntimeError, OSError, ValueError, KeyError, IndexError, struct.error, subprocess.SubprocessError)
h = lambda n: f'{name64(n):016x}'
def run(*a, exe, env=(), ok=(0,)):
    r = subprocess.run([str(x) for x in a], capture_output=True, stdin=subprocess.DEVNULL, creationflags=LOW, env={**os.environ, 'GAME_EXE': exe, **dict(env)})
    if r.returncode not in ok: raise RuntimeError(((r.stderr or r.stdout).decode('utf8', 'replace').strip().splitlines() or ['no message'])[-1][-300:])
    return r.stdout
def listed(old, meta):
    """the list with those of our lines that are not in it yet"""
    add = ['data/leonida_effete_' + x for x in LISTS[meta]]; add = [e.encode() for e in add if b'<filename>platform:/' + e.encode() + b'.rpf</filename>' not in old]
    if not add: return old
    nl = b'\r\n' if b'\r\n' in old else b'\n'; items = b''.join(nl.join((b'    <Item>', b'      <filename>platform:/' + e + b'.rpf</filename>', b'    </Item>', b'')) for e in add)
    if meta == GROUND:      # in front of all: the game takes the first it finds
        if b'<Item>' not in old or b'navmeshes' not in old: raise ValueError('the list of the walking maps has another form')
        i = old.index(b'<Item>')
    elif meta == PEOPLE:      # the same item as the game's own, with its flags, in front of it
        if old.count(POINTS) != 1: raise ValueError('the list of the scenario points has another form')
        i = old.rindex(b'<Item>', 0, old.index(POINTS)); j = old.index(b'</Item>', i) + 7; a = old.rfind(b'\n', 0, i) + 1; b = old.index(b'\n', j) + 1
        if old[i + 6:old.index(POINTS)].strip() or old[a:i].strip() or old[j:b].strip(): raise ValueError('the list of the scenario points has another form')
        new = old[:a] + b''.join(old[a:b].replace(POINTS, b'<filename>platform:/' + e + b'.rpf</filename>') for e in add) + old[a:]; xml.dom.minidom.parseString(new); return new
    elif meta == AREA:
        if old.count(NORTH) != 1: raise ValueError('the list of the city has another form')
        i = old.rindex(b'<Item>', 0, old.index(NORTH))
        if old[i + 6:old.index(NORTH)].strip(): raise ValueError('the list of the city has another form')
    else:
        if old.count(b'</fileList>') != 1: raise ValueError('the list of rooms has another form')
        i = old.index(b'</fileList>')
    a = old.rfind(b'\n', 0, i) + 1; a = i if old[a:i].strip() else a
    new = old[:a] + items + old[a:]; xml.dom.minidom.parseString(new); return new
def pictures(old):
    """the pack's list of picture stores with ours at its end"""
    if b'data/ttdb/props/ttdb_props<' in old: return old
    if old.count(b'</fileList>') != 1: raise ValueError('the list of picture stores has another form')
    nl = b'\r\n' if b'\r\n' in old else b'\n'
    item = nl.join((b'  <Item>', b'      <filename>$(root)/data/ttdb/props/ttdb_props</filename>', b'      <fileType>TILED_TEXTURE_FILE</fileType>', b'      <flags>Persistent</flags>', b'      <contents>CONTENTS_DEFAULT</contents>', b'    </Item>', b'  '))
    new = old.replace(b'</fileList>', item + b'</fileList>'); xml.dom.minidom.parseString(new); return new
def rd(p):
    with open(p, 'rb') as f: return f.read()
def wr(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f: f.write(b)
def add(vicerpf, exe, game, data, common, pack, out, work, say=print):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); W = lambda *x: os.path.join(work, *x); put = {}      # file in the pack -> its new one
    try:
        cat = lambda p: run(vicerpf, 'cat', '--exe', exe, p, exe=exe); own = os.path.join(game, 'common.rpf'); new = {}; more = 0
        for m in LISTS:
            old = cat(f'{common}/{h(m)}'); t = listed(old, m); more += old == cat(f'{own}/{h(m)}')      # a list that is changed already is counted there
            if t != old: new[m] = t; wr(W('common', *m.split('/')), t)
        files = [(e, os.path.join(out, e.split('/')[1] + '.rpf')) for e in NAMES]; there = {}
        for e, p in files:
            r = subprocess.run([WSSIGN, 'raw', data, '-', h(e), W('there.bin')], capture_output=True, creationflags=LOW, env={**os.environ, 'GAME_EXE': exe})
            if r.returncode == 0: x, y = rd(p), rd(W('there.bin')); there[e] = y[:len(x)] == x and not y[len(x):].strip(b'\0')      # stored with zeros up to a full block
        todo = [(e, p) for e, p in files if not there.get(e)]; old = [e for e, same in there.items() if not same]; base = data
        if old: run(vicerpf, 'edit', '--exe', exe, data, *(x for e in old for x in ('--rm', h(e) + '.rpf')), '-o', W('without.rpf'), exe=exe); base = W('without.rpf')
        if todo: run(WSSIGN, 'add', base, W('data.rpf'), *(f'{e}={p}' for e, p in todo), exe=exe)      # checks itself: found the way the game looks, all other entries byte for byte the same
        if new:
            run(vicerpf, 'repack', '--exe', exe, '--out', W('common.rpf'), common, W('common'), exe=exe)
            for m, t in new.items():
                if cat(f'{W("common.rpf")}/{h(m)}') != t: raise RuntimeError('a list reads back differently')
        # the pack: picture store and its line, then the outfits of two mannequins, on the lists as they are now
        stores = 'changesets/ccs_wardrobe000_ttdb.meta'; put['data/ttdb/props/ttdb_props.ttpf'] = os.path.join(out, 'pictures', 'ttdb_props.ttpf')
        wr(W('pack', *stores.split('/')), pictures(rd(os.path.join(pack, *stores.split('/'))))); put[stores] = W('pack', *stores.split('/'))
        run(sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(H, 'rows', 'make_rows.py'), game, vicerpf, W('rows'), os.path.join(H, 'rows', 'rows.json'), exe=exe, env={'STORE_PACK': pack, 'PSINW': os.path.join(H, '..', 'psinw')})
        for r, _, fs in os.walk(W('rows', 'pack', 'wardrobe000')):
            for f in fs: p = os.path.join(r, f); put[os.path.relpath(p, W('rows', 'pack', 'wardrobe000')).replace('\\', '/')] = p
        if len(put) != 5: raise RuntimeError('the outfits of the mannequins were not made')
        n = len(files) + sum(len(run(vicerpf, 'ls', '--exe', exe, p, exe=exe).splitlines()) for _, p in files)
        for f, p in put.items(): q = os.path.join(pack, *f.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(p, q + '.ws-new')
    except ERRORS as e:
        for f in put:
            if os.path.exists(q := os.path.join(pack, *f.split('/')) + '.ws-new'): os.remove(q)
        say(f'STOP: {e}'); shutil.rmtree(work, ignore_errors=True); return None
    for f in put: q = os.path.join(pack, *f.split('/')); os.replace(q + '.ws-new', q)
    if todo: os.replace(W('data.rpf'), data)
    if new: os.replace(W('common.rpf'), common)
    shutil.rmtree(work, ignore_errors=True); say(f'  the store in Decor District: {len(files)} archives, {len(put)} files of the pack' + (', in place of older ones' if old else '')); return {'data': n, 'common': more}
def look(vicerpf, exe, game, mods, data):
    """files of other mods that hold the same city files: an archive in another pack, in mods\\rpf, or a changed data.rpf. The setup's own names are left out by the caller"""
    J = json.load(open(os.path.join(H, 'city.json'))); ours = {x.rsplit('/', 1)[-1] for x in J}; found = []; mine = {h(n) for n in NAMES}
    names = lambda p: run(vicerpf, 'ls', '--exe', exe, p, exe=exe).decode('utf-8', 'replace').splitlines()
    def has(p, skip=()):
        try: return any(l.rsplit('/', 1)[-1] in ours and not any(m in l for m in skip) for l in names(p))
        except ERRORS: return False
    top = os.path.join(game, 'pack')
    for r, ds, fs in os.walk(top):
        ds[:] = sorted(d for d in ds if r != top or d.lower() not in GAME_PACKS)
        found += [os.path.join(r, f) for f in sorted(fs) if f.lower().endswith('.rpf') and has(os.path.join(r, f))]
    if data != '-' and has(data, (*mine, 'leonida_effete_')): found.append(data)
    q = os.path.join(mods, 'rpf') if mods != '-' else ''
    for f in sorted(os.listdir(q)) if os.path.isdir(q) else []:
        p = os.path.join(q, f)
        if not f.lower().endswith('.rpf') or f.lower() in ('data.rpf', 'common.rpf', 'script.rpf'): continue
        if f.lower() not in ('levels.rpf', 'navmeshes.rpf'):
            if has(p): found.append(p)
            continue
        for x in [x for x in J if x.startswith(f.lower())]:      # another levels.rpf or navmeshes.rpf: only when one of these files is another one than the game's
            a, b = (subprocess.run([vicerpf, 'cat', '--exe', exe, f'{g}/{x.split("/", 1)[1]}'], capture_output=True, creationflags=LOW).stdout for g in (os.path.join(game, f), p))
            if a != b: found.append(p); break
    return found
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['add'] and len(a) == 10:
        done = add(*a[1:9])
        if done is None: sys.exit(1)
        with open(a[9], 'w', encoding='utf-8') as f: json.dump(done, f)
    elif a[:1] == ['look'] and len(a) == 6:
        F = look(*a[1:]); [print(x) for x in F]; sys.exit(3 if F else 0)
    else: sys.exit(__doc__)
