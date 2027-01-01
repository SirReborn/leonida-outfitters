"""merge.py: Leonida Outfitters beside a mod that changes data.rpf, common.rpf or (Immersive version) script.rpf too.

The loader uses one mods\\rpf\\data.rpf (and one common.rpf), so two mods that both bring one need one file with both
in it. Two ways another mod can have done it, both found here:
  mods      it has its own copy in mods\\rpf (or had it before our install: then it is in our backup)
  changed   it changed the file in the game folder itself. We never write to that file: our copy in mods\\rpf is made
            from it, so its changes stay
The other mod's file is the base. What only that mod changed stays, what only we change goes in, and an entry both
changed is put together from the two:
  pause menu   its menu, with our rows added
  gameconfig   its file, with each pool we set at the higher of the two sizes
  swatches     its tiles, with ours added; a tile it changed or added stays
  dlclist.xml  its list, with our pack added
  scenes       Immersive only: its stores (script.rpf), with our lists on the racks
The player is asked before anything is merged. What cannot be put together safely is named, and the player chooses:
theirs, ours, or stop. Nothing is decided silently.

The base is never our own earlier output: if the file in mods\\rpf is the one we installed, the base is the other mod's
file in our backup, or the game's when there was none. A file of theirs that already holds our parts gets nothing twice.

setup.py sets S (itself), ASK and ASK_YES (how to ask). The plan is <work>/build/merge.json.
"""
import copy, hashlib, json, os, re, shutil, struct, sys
import xml.etree.ElementTree as ET

S = None
ASK = None            # ASK(question) -> 'theirs' | 'ours' | 'stop': one thing that cannot be merged
ASK_YES = None        # ASK_YES({'names': [...], 'text': [lines], 'ask': question}) -> bool
CHOICES = ('stop', 'theirs', 'ours')
PLAN = 'merge.json'
CHOSEN = {}           # {name: answer} of this run, for the file list of easy.py
MERGE_GB = 3.5        # disk space of a whole build that merges (measured: 2.9; without a merge 1.8)

PAUSE, CONFIG, TILES = '7586dd004de05e68.rpf/5e9d2ab23d800c3a.zmt', '2a226ee66a346dc0.zmt', '6ab81b1b19b674e2.zmt'
DLCLIST = 'data/levels/americas/dlclist.xml'
DLCLIST_HASH = 'f9b450189b045f17'       # how an archive without names lists it (name64)
# what step pack adds after the merge (store_sign, bag_models, npc_bags, watch_models, top_models, studio_room): small archives of ours in data.rpf, and one line for each in the game's lists in common.rpf
SETS_LIST = 'data/ai/vehiclemodelsets_custom'      # the game has this one too, we add two sets to it: ours to change, but no sign of an earlier install of ours
MARKS = {'data.rpf': ('data/ws_store_sign.rpf', 'data/ws_store_desk.rpf', 'data/ws_store_desk_metadata.rpf', 'data/ws_bags.rpf',
                      'data/ws_npc_bags.rpf', 'data/ws_hat_shapes.rpf', 'data/ws_hat_shape_files.rpf', 'data/ws_npc_bag_models', 'data/ws_npc_bag_models.zmt', 'data/ws_npc_bag_maps', 'data/ws_npc_bag_maps.zmt',
                      'data/ws_watches.rpf', 'data/ws_watches_2.rpf', 'data/ws_watch_models', 'data/ws_watch_models.zmt',
                      'data/ws_tops.rpf', 'data/ws_tops_models', 'data/ws_tops_models.zmt',
                      'data/leonida_studio_shell.rpf', 'data/leonida_studio_models.rpf', 'data/leonida_studio_defs.rpf', 'data/leonida_studio_maps.rpf',
                      *(f'data/leonida_effete_{x}.rpf' for x in ('room_shell', 'room_stills', 'room_water', 'room_sky', 'room_models', 'room_defs', 'room_maps', 'models', 'maps', 'occl', 'far', 'nav', 'nav_swaps', 'people')),
                      *(f'data/leonida_vehicle_{x}.rpf' for x in ('badge_r', 'badges', 'plate_paragon', 'meta')), 'data/leonida_store_cars.rpf', SETS_LIST),
         'common.rpf': ('changesets/ccs_core_vehicle.meta', 'data/levels/americas/navmesh.meta', 'data/levels/americas/americas.meta', 'data/levels/americas/area.meta', 'data/levels/americas/interiors.meta', 'changesets/ccs_core_metaped.meta', 'changesets/ccs_core_metaped_nonrpf.meta', 'changesets/ccs_core_anim_early.meta')}
SCENES = 'abca4118fff70722.rpf'         # in script.rpf: levels/americas/script/parseddata_final.rpf, one entry per store
ENTRIES = {'data.rpf': {'pause': PAUSE, 'gameconfig': CONFIG, 'swatches': TILES}, 'common.rpf': {'dlclist': DLCLIST}, 'script.rpf': {'scenes': SCENES}}
INPUT = {'pause': 'pause_xml', 'gameconfig': 'gameconfig_zmt', 'swatches': 'swatches_zmt'}       # its name in supported.json
ARCHIVE_INPUT = {'data.rpf': 'data_rpf', 'common.rpf': 'common_rpf', 'script.rpf': 'script_rpf'}
# a game that differs from supported.json only in these can be merged; the two text tables are only read, so theirs do
MERGEABLE = {*INPUT.values(), *ARCHIVE_INPUT.values(), 'text_final_global', 'text_final_menu'}
ARCHIVE_NAMES = {'data.rpf': 'data', 'common.rpf': 'common', 'script.rpf': 'script'}          # the name of a whole archive in --choose
NAMES = [n for e in ENTRIES.values() for n in e] + list(ARCHIVE_NAMES.values())
TITLES = {'pause': 'the pause menu', 'gameconfig': "the game's size limits (gameconfig)",
          'swatches': 'the small square pictures of the wardrobe (swatches)', 'dlclist': 'the list of extra packs (dlclist.xml)',
          'scenes': 'the clothing stores (scenes in script.rpf)', 'data': 'the whole file rpf\\data.rpf', 'common': 'the whole file rpf\\common.rpf',
          'script': 'the whole file rpf\\script.rpf'}
LOSS_THEIRS = {
    'pause': 'the pause menu gets no rows from us: you cannot open the wardrobe from it',
    'gameconfig': 'the game has too little room for our pieces: pieces can vanish from your character and your wardrobe, and '
                  'tiles stay hidden. Not recommended',
    'swatches': 'our pieces have no picture tile in the wardrobe',
    'scenes': 'the racks in the stores do not have our clothes, so you cannot buy them there',
    'script': 'the racks in the stores do not have our clothes, so you cannot buy them there',
    'dlclist': 'the game does not load our pack: none of our pieces, outfits and sections are in the game',
    'data': 'no pause-menu rows, no room for our pieces (they can vanish from your character and your wardrobe) and no '
            'picture tiles. Not recommended',
    'common': 'the game does not load our pack: none of our pieces, outfits and sections are in the game'}
LOSS_OURS = {
    'pause': "the other mod's changes to the pause menu are gone",
    'gameconfig': "the other mod's size limits are gone, and it may crash or stop working",
    'swatches': "the other mod's tiles are gone",
    'scenes': "the other mod's changes to these stores are gone",
    'script': 'everything the other mod changed in this file is gone, and it may stop working',
    'dlclist': 'packs the other mod adds to this list are not loaded',
    'data': 'everything the other mod changed in this file is gone, and it may stop working',
    'common': 'everything the other mod changed in this file is gone, and it may stop working'}


class CannotMerge(Exception):
    """The reason, in words for the player."""


def archives(c):
    """The archives this version of the mod changes: script.rpf only when our clothes are sold in the stores."""
    return [a for a in ENTRIES if a != 'script.rpf' or c.stores]


# --------------------------------------------------------------------------------------------------------- the base
def label(arch): return '<mods>/rpf/' + arch


def base_of(mods, arch):
    """(kind, file, sha256) of the archive in the mods folder to build on. kind: 'game' (no other mod), 'mods' (another
    mod's file is in place), 'backup' (our own file is in place, the other mod's is in our backup), 'gone' (no file is in
    place any more, the other mod's is in our backup)."""
    if not mods: return 'game', None, None
    cur = os.path.join(mods, 'rpf', arch); sp = os.path.join(mods, S.STATE)
    st = {}
    if os.path.exists(sp):
        with open(sp) as f: st = json.load(f)
    mine, kept = st.get('installed', {}).get(label(arch)), st.get('backed_up', {}).get(label(arch))
    there = os.path.exists(cur)
    if there:
        h = S.sha256(cur)
        if h != mine: return 'mods', cur, h
    if mine and kept:
        p = os.path.join(st['backup'], kept['file'])
        if not os.path.isfile(p) or S.sha256(p) != kept['sha256']:
            raise S.Fail(f"the backup of the other mod's {arch} is missing or damaged. Install that mod again, then run this again")
        return 'backup' if there else 'gone', p, kept['sha256']
    return 'game', None, None


def fits(mods, arch, m):
    """The archive in the mods folder is the one that plan / manifest entry m was made on."""
    kind, _, sha = base_of(mods, arch)
    return sha == m['sha256'] or (kind == 'gone' and sha == m.get('dropped'))


# ------------------------------------------------------------------------------------------------- reading archives
def cat(exe, path):
    """Decoded bytes of an entry, or None when the archive has no such entry."""
    r = S.start([S.VICERPF, 'cat', '--exe', exe, path], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def digest(exe, arch, tmp, nested=None):
    """{entry: sha256 of its decoded content} of an archive, or of an archive inside it. `vicerpf diff` misses changes
    that keep the size, so the contents are read."""
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        t = S.vicerpf(exe, 'extract', '-o', tmp, f'{arch}/{nested}' if nested else arch)
        if not re.search(r'\b0 failed', t): raise S.Fail('not every entry could be read')
        top = os.path.join(tmp, os.path.basename(arch), *([nested] if nested else [])); out = {}
        for r, _, fs in os.walk(top):
            for f in fs:
                p = os.path.join(r, f); out[os.path.relpath(p, top).replace('\\', '/')] = S.sha256(p)
        if not out: raise S.Fail('no entry could be read')
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def changed(a, b): return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def read(path):
    with open(path, 'rb') as f: return f.read()


def is_clean(name, path):
    """This copy of an entry is the game's own, wherever it was read from."""
    return S.sha256(path) == S.supported()['sha256'][INPUT[name]]


# ---------------------------------------------------------------------------------------------------- the pause menu
ROW = 'PREFAB_List_Item_'
LARP = ROW + 'LarpSettings'
MAX_ROWS = 11
ROOT_LIST, GAME_LIST = 'STACK_Navigation_Root_Index', 'STACK_Navigation_SaveGame_Index'      # the pause menu, Pause > Game
GAME_ROWS = [ROW + n for n in ('Map', 'Game', 'Offers', 'Help', 'PhotoMode', 'Settings')] + ['PRE_Item_Counter_Narration']


def canon(el): return el.tag, (el.text or '').strip(), sorted(el.attrib.items()), [canon(c) for c in el]


def rows_of(root, which=ROOT_LIST):
    for el in root.iter():
        if el.findtext('Name') == which and el.find('Children') is not None: return el.find('Children')
    if which == ROOT_LIST: raise CannotMerge('its pause menu is built differently: the list of rows was not found')
    return None


def row(rows, name): return next((r for r in rows if r.findtext('Name') == name), None)


def row_names(rows): return [r.findtext('Name') or '' for r in rows]


def channel(r):
    """The script event channel a row sends on: what tells our rows (of any version) from another mod's."""
    for b in r.iterfind('BehaviorSet/Behaviors/*'):
        if b.findtext('Name') == 'selectable': return b.findtext('ScriptEventOp/EventChannel')
    return None


def put(rows, old, new):
    i = list(rows).index(old); rows.remove(old); rows.insert(i, copy.deepcopy(new))


def merge_pause(c, theirs, out, log, res):
    """Their menu (XML) + our rows, made by the same pause_rows.py as always. Returns (state, our rows were in it)."""
    want = res['want']
    with open(S.PAUSE_ROWS, encoding='utf-8') as f: table = json.load(f)['rows']
    root = ET.parse(theirs).getroot()
    if want['own']:                              # this version has no row: only one that an older install left has to go
        ours = {(ROW + r['row'], r['channel']) for r in table}
        if not any((x.findtext('Name'), channel(x)) in ours for x in root.iter() if (x.findtext('Name') or '').startswith(ROW)): return 'kept', False
    rows = rows_of(root); sub = rows_of(root, GAME_LIST)
    names = row_names(rows)
    if want['vise'] and names == GAME_ROWS:      # VISE adds our row to a list that is still the game's own
        S.log('    pause rows: its list is the game\'s own, so VISE adds our row'); return 'kept', False
    res['vise'] = res['own'] = False
    for n in ('Help', 'Settings'):
        if names.count(ROW + n) != 1: raise CannotMerge(f'its pause menu has no {n} row, and our rows are made from it')
    had = False
    for r in table:                              # rows of ours that are in it already: out, and made again below
        for lst in (rows, sub) if sub is not None else (rows,):
            for old in [x for x in lst if x.findtext('Name') == ROW + r['row']]:
                if channel(old) != r['channel']:
                    raise CannotMerge(f'it has its own pause-menu row named {r["row"]}, different from ours')
                lst.remove(old); had = True
                S.log(f'    our row {r["row"]} was in it already' + ('' if r['row'] in want['rows'] else ', left out: its mod is not installed'))
    # our rows are copies of the game's Help and Settings rows. Where another mod changed those two, the game's own go in
    # for the copying and the changed ones go back afterwards. Without a clean copy of the menu theirs have to do.
    ref = c.g['pause_xml'] if 'pause_xml' not in c.bad else theirs if is_clean('pause', theirs) else None
    keep = {}
    if ref:
        game = rows_of(ET.parse(ref).getroot())
        for n in ('Help', 'Settings'):
            old = row(rows, ROW + n); keep[ROW + n] = copy.deepcopy(old); put(rows, old, row(game, ROW + n))
    else: S.log('    no original pause menu to copy from: our rows are made from its Help row')
    old = row(rows, LARP)
    if old is not None and want['larp_row']: keep[LARP] = copy.deepcopy(old); rows.remove(old)
    count = lambda x: sum(n.startswith(ROW) for n in x)
    n_list = count(row_names(rows)) + bool(want['larp_row'])
    under = want['homestead']
    if not under and n_list + len(want['rows']) > MAX_ROWS:
        if sub is None or row(sub, ROW + 'Exit') is None:
            raise CannotMerge(f'its rows and ours together are {n_list + len(want["rows"])}, and the pause menu shows {MAX_ROWS} at most')
        under = True; S.log(f'    {n_list} rows without ours: the list shows {MAX_ROWS} at most, so ours go under Game')
    res['under_game'] = under
    # pause_rows.py swaps these two (the first-4-KiB rule). Swapped already: back to the game's order first, or the
    # second swap would give the game's own first 4 KiB again
    lp = root.find('UIScreen/LayoutParams')
    k = [x.tag for x in lp] if lp is not None else []
    if 'horizontalAlignment' not in k or 'verticalAlignment' not in k: raise CannotMerge('its pause menu has another page layout')
    hi, vi = k.index('horizontalAlignment'), k.index('verticalAlignment')
    if hi == vi + 1: v = lp[vi]; lp.remove(v); lp.insert(hi, v)
    src = c.B('merge_pause_in.xml')
    ET.ElementTree(root).write(src, encoding='utf-8', xml_declaration=True)
    try:
        S.py('pause_rows.py', src, out, S.PAUSE_ROWS, ','.join(want['rows']), *(['--larp-row'] if want['larp_row'] else []),
             *(['--under-game'] if under else []), out=log)
    except S.Fail as e:
        S.log(f'    {e}'); raise CannotMerge('our rows do not fit into its pause menu')
    tree = ET.parse(out); rows = rows_of(tree.getroot())
    for n, r in keep.items(): put(rows, row(rows, n), r)
    ET.indent(tree, space='  ')
    with open(out, 'wb') as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n'); tree.write(f, encoding='utf-8', xml_declaration=False)
    S.log(f'    pause rows: theirs {count(names)}, together {count(row_names(rows))}' + (', ours under Game' if under else ''))
    return 'merged', had


# -------------------------------------------------------------------------------------------- gameconfig, swatches
def tool(name):
    if S.TOOLS not in sys.path: sys.path.append(S.TOOLS)
    return __import__(name)


def our_pools():
    with open(os.path.join(S.RECIPE, 'pool', 'pools.txt'), encoding='utf-8') as f:
        sets = [l.strip().split('=') for l in f if l.strip() and not l.startswith('#')]
    return {int(a, 16): int(b) for a, b in sets}


def merge_config(c, theirs, out, log, _):
    """Their gameconfig; each pool we set gets the higher of the two sizes, in every config set that names it."""
    P = tool('poolwrite')
    try:
        g = P.GameConfig(read(theirs))
    except Exception:
        raise CannotMerge('its gameconfig has a form this setup does not know')
    todo, had = {}, True
    for key, want in our_pools().items():
        if not g.find(key, 0): raise CannotMerge(f'its gameconfig does not name the size limit 0x{key:08X} that our pieces need')
        for i in range(len(g.sets)):
            have = [e[1] for e in g.find(key, i)]
            if not have: continue
            new = max(want, *have)
            if min(have) < new: todo.setdefault(i, []).append(f'0x{key:08X}={new}')
            if set(have) != {want}: had = False
            S.log(f'    size limit 0x{key:08X} (config set {i}): theirs {"/".join(map(str, have))}, ours {want}, together {new}')
    cur = theirs
    for i, sets in todo.items():
        nxt = c.B(f'merge_config_{i}.zmt')
        try:
            S.py('poolwrite.py', cur, nxt, '--config-set', i, '--force', *[a for s in sets for a in ('--set', s)], out=log)
        except S.Fail as e:
            S.log(f'    {e}'); raise CannotMerge('its gameconfig could not be changed safely')
        cur = nxt
    shutil.copyfile(cur, out)
    return 'merged', had


def our_tiles(c): return [*c.R3, c.FOX, c.ROBES, c.R4, c.OUTF, c.R('records', 'game_tiles.json')]         # as step_awards


def tile(W, q, i):
    """How a tile looks, wherever its layer (drawing and inks) is stored in the file."""
    e = q.by_id.get(i)
    if e is None: return None
    x = q.p.ref(struct.unpack_from('<Q', e, 0x18)[0])
    return bytes(e[:0x18]) + bytes(e[0x20:]), bytes(q.p.bdata[x[0]][x[1]:x[1] + W.LSZ]) if x else None


def merge_tiles(c, theirs, out, log, _):
    """Their tiles + ours. A tile that is theirs (new, or not the game's any more) stays; the game has some for our pieces too."""
    W = tool('swatchwrite')
    try:
        data = read(theirs); t = W.Swatches(data)
        if bytes(t.p.build()) != data: raise ValueError('rebuild')
    except Exception:
        raise CannotMerge('its tile file has a form this setup does not know')
    ids = set()
    for p in our_tiles(c):
        with open(p, encoding='utf-8') as f: ids |= {W.hx(i['id']) for i in json.load(f)['items']}
    tail = struct.pack('<IIQ', 0, 0, int(S.WS_TEXTURE, 16)) + bytes(W.ESZ - 24)
    mine = lambda i: struct.pack('<II', i, 0) + tail
    had = sum(t.by_id.get(i) == mine(i) for i in ids)
    try:                                         # a trial with the tools of the steps awards and salon, so that the question comes now
        S.py('swatchwrite.py', '--texture', S.WS_TEXTURE, theirs, c.B('merge_tiles_1.zmt'), *our_tiles(c), out=log)
        S.py('salonwrite.py', 'swatches', c.R('salon'), c.B('merge_tiles_1.zmt'), c.B('merge_tiles_2.zmt'), S.WS_TEXTURE, out=log)
    except S.Fail as e:
        S.log(f'    {e}'); raise CannotMerge('our tiles could not be added to its file')
    shutil.copyfile(theirs, out)
    S.log(f'    tiles: theirs {len(t.by_id)}; the steps awards and salon add ours to them')
    return 'merged', bool(had)


def tile_source(c):
    """For the step awards: the tile file ours are added to."""
    return planned(c, 'swatches') if state(c, 'swatches') == 'merged' else c.g['swatches_zmt']


def keep_tiles(c, path):
    """The finished tile file, made from the other mod's by the steps as always: a tile that mod made or changed comes back."""
    if state(c, 'swatches') != 'merged': return
    W = tool('swatchwrite'); data = read(planned(c, 'swatches')); t, q = W.Swatches(data), W.Swatches(read(path)); stay = []
    ws = struct.pack('<IIQ', 0, 0, int(S.WS_TEXTURE, 16)) + bytes(W.ESZ - 24)       # our plain picture (an older install by hand): ours to renew
    if 'swatches_zmt' not in c.bad:
        g = W.Swatches(read(c.g['swatches_zmt']))
        stay = [i for i, e in t.by_id.items() if e[8:] != ws and tile(W, t, i) != tile(W, g, i) and tile(W, q, i) != tile(W, t, i)]
        at = {id(e): (r, k) for r in q.rows for k, e in enumerate(r) if e}
        for i in stay:                           # layers are only added to the file, so the old one is still where it was; the pink corner is drawn into it (badge.py), so its content comes back too
            r, k = at[id(q.by_id[i])]; r[k] = q.by_id[i] = e = t.by_id[i]; ref = struct.unpack_from('<Q', e, 0x18)[0]; a, b = t.p.ref(ref), q.p.ref(ref)
            if a: q.p.bdata[b[0]][b[1]:b[1] + W.LSZ] = t.p.bdata[a[0]][a[1]:a[1] + W.LSZ]
    else: S.log('  tiles: no original file to compare with, so pieces of the salon page get our tile')
    if set(q.by_id) == set(t.by_id) and all(tile(W, q, i) == tile(W, t, i) for i in q.by_id): new = data       # all in it already
    else: new = bytes(q.build())
    with open(path, 'wb') as f: f.write(new)
    z = W.Swatches(read(path))
    if not set(t.by_id) <= set(z.by_id) or set(z.by_id) != set(q.by_id) or any(tile(W, z, i) != tile(W, t, i) for i in stay):
        raise S.Fail('the tiles of the other mod and ours could not be put together')
    S.log(f'  tiles: merged with the other mod, {len(t.by_id)} of theirs, together {len(z.by_id)}' + (f', {len(stay)} put back to theirs' if stay else ''))


# ------------------------------------------------------------------------------------------------------ dlclist.xml
def packs(data):
    """[path, ...] of a pack list."""
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        raise CannotMerge('its pack list is not a readable XML file')
    if root.tag != 'SMandatoryPacksData' or len(root.findall('Packs')) != 1: raise CannotMerge('its pack list has another form')
    return [(i.findtext('Path') or '').strip() for i in root.find('Packs')]


def merge_list(c, theirs, out, log, _):
    data, our = read(theirs), read(our_list())
    norm = lambda p: p.replace('\\', '/').rstrip('/').lower()
    have = packs(data)
    missing = [p for p in packs(our) if norm(p) not in [norm(h) for h in have]]
    new = data
    if missing:                                  # as text, so that their comments and spacing stay
        nl = b'\r\n' if b'\r\n' in data else b'\n'
        item = re.search(rb'[ \t]*<Item>.*</Item>', our, re.S).group(0).replace(b'\r\n', b'\n').replace(b'\n', nl)
        new = re.sub(rb'<Packs\s*/>', lambda m: b'<Packs></Packs>', data)
        i = new.rfind(b'</Packs>')
        if i < 0: raise CannotMerge('its pack list is written in a form this setup cannot add to')
        j = i                                    # before the closing tag's own indent
        while j and new[j - 1:j] in (b' ', b'\t'): j -= 1
        new = new[:j] + item + nl + new[j:] if new[j - 1:j] == b'\n' else new[:i] + nl + item + nl + new[i:]
    if packs(new) != have + missing: raise CannotMerge('our pack could not be added to its pack list')
    with open(out, 'wb') as f: f.write(new)
    S.log(f'    pack list: theirs {len(have)}, together {len(have) + len(missing)}')
    return 'merged', not missing


# ------------------------------------------------------------------------------------------------------ the stores
def scene_list(c):
    """{name: entry in script.rpf} of the stores our clothes are sold in."""
    return json.loads(S.last(S.py('immersive.py', 'needs', c.R('immersive'))))['scenes']


def merge_scenes(c, base, clean, log):
    """Their stores with our lists on the racks. The files to start from go to merge_scenes_in: theirs where the other mod changed a
    store, the game's elsewhere. The step stores makes the finished ones from them, by the same tool as always."""
    exe, R = c.g['exe'], c.R('immersive'); game, into, made, test = (c.B('merge_scenes_' + n) for n in ('game', 'in', 'made', 'test'))
    for d in (game, into, made, test): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    want = scene_list(c); at = lambda d, n: os.path.join(d, n + '.zmt')
    if clean:
        for n, e in want.items():
            b = cat(exe, f"{c.g['script_rpf']}/{SCENES}/{e}.zmt")
            if not b: raise S.Fail(f'could not read the store {n}')
            with open(at(game, n), 'wb') as f: f.write(b)
        S.py('immersive.py', 'scenes', R, game, made, out=log)
    diff, had = [], False
    for n, e in want.items():
        b = cat(exe, f'{base}/{SCENES}/{e}.zmt')
        if not b: raise CannotMerge('one of the stores is missing in it')
        if clean and b == read(at(made, n)): had = True; b = read(at(game, n))      # our own work is in it already
        elif not clean or b != read(at(game, n)): diff.append(n)
        with open(at(into, n), 'wb') as f: f.write(b)
    if not diff: return 'ours', had
    S.log(f'    stores: {len(diff)} of our {len(want)} ' + ('are changed by the other mod too' if clean else 'taken from it (there is no original to compare with)'))
    try:
        S.py('immersive.py', 'racks', R, into, test, out=log)
    except S.Fail as e:
        S.log(f'    {e}'); raise CannotMerge('it changed the racks of a store, and our clothes do not fit on them')
    return 'merged', had


def scene_source(c):
    """For the step stores: the folder with the files to start from, None = the game's, '' = the stores stay the other mod's."""
    return {'ours': None, 'merged': c.B('merge_scenes_in')}.get(state(c, 'scenes'), '')


MERGERS = {'pause': merge_pause, 'gameconfig': merge_config, 'swatches': merge_tiles, 'dlclist': merge_list}


# ------------------------------------------------------------------------------------------------------- the questions
def decide(name, reason, ours=True):
    """Ask about one thing that cannot be merged: (question, answer). ours=False: our version cannot be made, because it
    is made from the game's own and that one is changed."""
    q = {'name': name, 'what': TITLES[name], 'why': reason, 'theirs': LOSS_THEIRS[name],
         'ours': LOSS_OURS[name] + ' as long as Leonida Outfitters is installed (Uninstall puts its file back)' if ours else None}
    S.log(f'  CANNOT MERGE {q["what"]}: {reason}')
    a = ASK(q) if ASK else 'stop'
    if a == 'ours' and not ours: S.log('    ours is not possible here'); a = 'stop'
    CHOSEN[name] = a
    S.log(f'    choice: {a}')
    return q, a


def ask_options(choose, default):
    """ASK for the command line: --choose name=theirs,... and --on-conflict."""
    picked = {}
    for x in [x for x in choose.split(',') if x]:
        n, _, v = x.partition('=')
        if n not in NAMES or v not in CHOICES:
            raise S.Fail(f'--choose {x}: give <name>=<theirs|ours|stop>; names: {", ".join(NAMES)}')
        picked[n] = v
    return lambda q: picked.get(q['name'], default)


def stop_text(qs):
    t = ["another mod's files and ours cannot be put together by themselves. Nothing was changed."]
    for q in qs:
        t += [f'  {q["what"]}: {q["why"]}.', f'    {q["name"]}=theirs  keeps the other mod\'s version: {q["theirs"]}.']
        if q['ours']: t.append(f'    {q["name"]}=ours    uses ours: {q["ours"]}.')
    t.append('  To choose, build again with --choose ' + ','.join(f'{q["name"]}=theirs' for q in qs)
             + ' (or =ours), or with --on-conflict theirs|ours for everything')
    return '\n'.join(t)


def names_and(xs): xs = list(xs); return ', '.join(xs[:-1]) + ' and ' + xs[-1] if len(xs) > 1 else ''.join(xs)


def ask_merge(kinds):
    """One question for all of it: another mod's work is here, does the player want it merged?"""
    by = {k: [a for a in kinds if kinds[a][0] == k] for k in ('changed', 'mods')}
    if not (by['changed'] or by['mods']): return
    text, advice = [], []
    if by['changed']:
        f, many = names_and(by['changed']), len(by['changed']) > 1
        text.append(f'Your {f} {"are" if many else "is"} not the original{"s" if many else ""}. This indicates that a mod you have installed has made changes to {"them" if many else "it"}.')
        advice.append(f'To install without merging, put the original {f} back into your game folder, then run Install.bat again.')
    if by['mods']:
        f = names_and(by['mods'])
        text.append(f'{"There is also" if by["changed"] else "There is already"} a {f} in your mods folder, from another mod or from an install by hand.')
        advice.append(f'To install without merging, take {f} out of the folder rpf in your mods folder, then run Install.bat again.')
    one = len(by['changed'] + by['mods']) == 1
    q = {'names': [k for k in by if by[k]], 'text': text,
         'ask': f'Would you like to merge the Leonida Outfitters data with {"it" if one else "them"}?'}
    if not (ASK_YES and ASK_YES(q)):
        e = S.Fail(' '.join(text) + ' It was not merged, so nothing was changed'); e.advice = '\n'.join(advice)
        raise e


def ask_gone(archs):
    """Our file and the other mod's are both gone from mods\\rpf, but our backup has theirs. True: use it."""
    f, many = names_and(archs), len(archs) > 1
    return not ASK_YES or ASK_YES({'names': ['gone'], 'text': [
        f'An earlier install merged Leonida Outfitters with another mod\'s {f}. {"They are" if many else "It is"} no longer in your mods folder, '
        f'but the backup still has that mod\'s version.'], 'ask': 'Do you still use that mod?'})


# --------------------------------------------------------------------------------------------------------- the plan
def damaged(arch):
    e = S.Fail(f'your {arch} cannot be read completely. It is damaged, or was changed in a way this setup cannot read')
    e.advice = f'Nothing was changed. Put the original {arch} back into your game folder, then run Install.bat again.'
    return e


def their_entry(c, base, name, ent):
    """Their copy of an entry as a file (the pause menu as XML), None when the archive has none."""
    exe = c.g['exe']; t = cat(exe, f'{base}/{ent}')
    if t is None: return None
    src = c.B(f'merge_{name}_theirs{os.path.splitext(ent)[1]}')
    with open(src, 'wb') as f: f.write(t)
    if name != 'pause': return src
    x = os.path.join(c.work, 'merge_xml'); shutil.rmtree(x, ignore_errors=True)
    try:
        S.vicerpf(exe, 'convert', '-o', x, f'{base}/{ent}'); return S.find_one(x, '.xml')
    except S.Fail:
        raise CannotMerge('its pause menu cannot be read')


def room(c, kinds):
    """Stops when a merge would fill the disk. What the build has written so far counts; their file can be bigger than the game's."""
    used = 0
    for r, _, fs in os.walk(c.work):
        for f in fs:
            try: used += os.path.getsize(os.path.join(r, f))
            except FileNotFoundError: pass        # start_ours() is writing there: a part file has just got its real name
    more = sum(max(0, os.path.getsize(p) - os.path.getsize(os.path.join(c.game, a))) for a, (k, p, _) in kinds.items() if k in ('mods', 'backup'))
    need, free = max(1e9, MERGE_GB * 1e9 - used) + 4 * more, shutil.disk_usage(c.work).free
    if free < need: raise S.Fail(f'not enough free disk space here to merge: {free / 1e9:.1f} GB free, {need / 1e9:.1f} GB needed')


def plan(c, want):
    """Writes the plan: per archive the base and, when it is another mod's, per entry ours / merged / theirs / kept
    (kept: the pause menu needs nothing from us, VISE adds our row). want: the pause menu this PC needs."""
    exe, log, stops = c.g['exe'], c.L('merge'), []
    if os.path.exists(c.B(PLAN)): os.remove(c.B(PLAN))
    CHOSEN.clear()
    bdir, tmp = os.path.join(c.work, 'base'), os.path.join(c.work, 'digest')
    shutil.rmtree(bdir, ignore_errors=True)
    kinds = {a: base_of(c.mods, a) for a in archives(c)}
    gone = [a for a in kinds if kinds[a][0] == 'gone']; dropped = {}
    if gone:
        use = ask_gone(gone); S.log(f'  {names_and(gone)}: only in the backup of the earlier install; {"used" if use else "that mod is gone: not used"}')
        for a in gone:
            if use: kinds[a] = ('backup', *kinds[a][1:])
            else: dropped[a] = kinds[a][2]; kinds[a] = ('game', None, None)
    for a in kinds:
        if ARCHIVE_INPUT[a] not in c.bad: continue
        if kinds[a][0] == 'game': kinds[a] = ('changed', os.path.join(c.game, a), None)
        else: S.log(f'  {a} in the game folder is changed too; the game uses the one in the mods folder instead')
    ask_merge(kinds)
    if any(k[0] != 'game' for k in kinds.values()): room(c, kinds)
    res = {'pause': {'want': want, 'vise': want['vise'], 'own': want['own'], 'under_game': want['homestead']}}
    words = {'mods': 'in the mods folder', 'backup': 'in the backup of the earlier install', 'changed': 'the file in the game folder is changed'}
    for arch in kinds:
        entries = ENTRIES[arch]
        kind, path, sha = kinds[arch]
        a = res[arch] = {'base': kind, 'sha256': sha, 'entries': {}, 'had_ours': []}
        if arch in dropped: a['dropped'] = dropped[arch]
        if kind == 'game':
            S.log(f'  {arch}: no other mod changes it; built on the game\'s own file'); continue
        S.log(f'  {arch}: another mod has its own version ({words[kind]}); built on that one')
        game = os.path.join(c.game, arch)
        if kind == 'changed': base = game; a['game_sha256'] = c.hashes[ARCHIVE_INPUT[arch]]
        else:
            os.makedirs(bdir, exist_ok=True)
            base = os.path.join(bdir, arch); shutil.copyfile(path, base)
            take_out(c, arch, base)
        ours_ok = ARCHIVE_INPUT[arch] not in c.bad
        try:
            a['digest'] = digest(exe, base, tmp)
        except S.Fail as e:
            if e.advice: raise                   # a crash of our tool says nothing about their file
            S.log(f'    {e}')
            if kind == 'changed': raise damaged(arch)
            q, ans = decide(ARCHIVE_NAMES[arch], 'the setup cannot read this file', ours_ok)
            if ans == 'stop': stops.append(q)
            a['entries'] = {n: ans for n in entries}; a['whole'] = ans
            if ans == 'theirs' and 'pause' in entries: res['pause'].update(vise=False, own=False)
            continue
        if ours_ok:
            g = digest(exe, game, tmp); d = changed(g, a['digest'])
            S.log(f'    against the game\'s: {len(d)} entries differ ({sum(x not in g for x in d)} new, {sum(x not in a["digest"] for x in d)} missing)')
        for name, ent in entries.items():
            # clean: our version can be made, from the game's own copy. dlclist.xml: the game has none, ours is our own file
            clean = ours_ok if name == 'scenes' else name not in INPUT or INPUT[name] not in c.bad
            try:
                if name == 'scenes':
                    st, had = merge_scenes(c, base, clean, log); a['entries'][name] = st
                    if had: a['had_ours'].append(name)
                    if st == 'merged': S.log(f'  merged {TITLES[name]}')
                    continue
                src = their_entry(c, base, name, ent)
                if name not in INPUT:
                    if src is None: a['entries'][name] = 'ours'; continue
                elif src is None: raise CannotMerge('the other mod removed it')
                elif clean and is_clean(name, src): a['entries'][name] = 'ours'; continue       # only we change it
                st, had = MERGERS[name](c, src, planned(c, name), log, res['pause'])
                a['entries'][name] = st
                if had: a['had_ours'].append(name)
                if st == 'merged': S.log(f'  merged {TITLES[name]}' + (' (our part was in it already: not added twice)' if had else ''))
            except CannotMerge as e:
                if name == 'pause' and want['own']: a['entries'][name] = 'kept'; continue      # we need nothing from it
                q, ans = decide(name, str(e), clean)
                if ans == 'stop': stops.append(q)
                a['entries'][name] = ans
                if name == 'pause': res['pause'].update(vise=want['vise'] and ans == 'ours', own=False, under_game=want['homestead'])
    if stops: raise S.Fail(stop_text(stops))
    with open(c.B(PLAN), 'w') as f: json.dump(res, f, indent=1)


def load(c):
    if not os.path.exists(c.B(PLAN)): return None
    with open(c.B(PLAN)) as f: return json.load(f)


def foreign(pl): return [a for a in ENTRIES if pl and a in pl and pl[a]['base'] != 'game']


def check_current(c, pl):
    """A kept work folder: the plan must still fit the mods folder and the game folder."""
    if [a for a in ENTRIES if a in pl] != archives(c): raise S.Fail('this work folder was made for another version of the mod: run the step "merge" too')
    for arch in archives(c):
        m, k = pl[arch], ARCHIVE_INPUT[arch]
        if not fits(c.mods, arch, m) or (m['base'] == 'game' and k in c.bad) or (m['base'] == 'changed' and m['game_sha256'] != c.hashes[k]):
            raise S.Fail(f'{arch} is not the one this work folder was made for: run the step "merge" too')


def state(c, name):
    """ours / merged / theirs / kept."""
    pl = load(c); arch = next(a for a, e in ENTRIES.items() if name in e)
    return pl[arch]['entries'].get(name, 'ours') if pl and arch in pl else 'ours'


def pause_state(c, want):
    """For the step pause: (state, {'vise', 'own', 'under_game'}). kept: nothing of ours goes in."""
    pl = load(c)
    if 'data.rpf' not in foreign(pl): return 'kept' if want['vise'] or want['own'] else 'ours', {'vise': want['vise'], 'own': want['own'], 'under_game': want['homestead']}
    if pl['pause']['want'] != want: raise S.Fail('the pause-menu rows changed: run the step "merge" too')
    st = state(c, 'pause')
    return 'kept' if st == 'ours' and (want['vise'] or want['own']) else st, pl['pause']


def planned(c, name):
    """The merged file of an entry."""
    return c.B('merge_' + name + {'pause': '.zmt.xml', 'dlclist': '.xml'}.get(name, '.zmt'))


def take(c, name, out):
    """For the step that makes this entry: the merged file, or theirs when it stays. False: the step makes ours as always."""
    st = state(c, name)
    if st == 'ours': return False
    src = planned(c, name) if st == 'merged' else c.B(f'merge_{name}_theirs.zmt')
    if os.path.exists(src): shutil.copyfile(src, out)
    else: open(out, 'wb').close()                # theirs, in an archive that cannot be read
    S.log(f'  {TITLES[name]}: {"merged with the other mod" if st == "merged" else "the other mod's, by your choice"}')
    return True


def our_list(): return os.path.join(S.RECIPE, 'common', *DLCLIST.split('/'))


def holster_guns(c):
    """[[path in data.rpf, file]]: the pistol models that step pack set right (setup.holster_guns), made from the data.rpf that is built on."""
    if not os.path.exists(c.B('holster_guns.json')): return []
    with open(c.B('holster_guns.json'), encoding='utf-8') as f: return json.load(f)


def files(c, pl, arch):
    """[(name, path in the archive, file)] to put into the base, by the plan of this archive."""
    own = {'pause': c.B('pause_menu_main.xml'), 'gameconfig': c.B('gameconfig_final.zmt'), 'swatches': c.B('swatches_final.zmt'),
           'dlclist': our_list()}
    st = {n: pl[arch]['entries'][n] for n in ENTRIES[arch]}
    if st.get('pause') == 'ours' and (pl['pause']['want']['vise'] or pl['pause']['want']['own']): st['pause'] = 'kept'
    if arch == 'script.rpf':
        return [('scenes', f'{SCENES}/{e}.zmt', os.path.join(c.B('stores'), 'scenes_out', n + '.zmt')) for n, e in scene_list(c).items()] if st['scenes'] != 'theirs' else []
    put_in = [(n, ent + ('.xml' if n == 'pause' else ''), own[n] if st[n] == 'ours' or n == 'swatches' else planned(c, n))
              for n, ent in ENTRIES[arch].items() if st[n] in ('ours', 'merged')]
    return put_in + [('pistols', e, f) for e, f in holster_guns(c)] if put_in and arch == 'data.rpf' else put_in


def base_dir(c, a): return c.game if a.get('whole') == 'ours' or a['base'] == 'changed' else os.path.join(c.work, 'base')


def in_order(c, arch, tgt):
    """Some tools put a new file at the end of an archive's table. The game searches the table in order and would find neither that file nor ours after it, so the rows are sorted; every file in it stays as it is."""
    new = tgt + '.ws-new'
    r = S.start([os.path.join(os.path.dirname(S.VICERPF), 'rpfsort.exe'), tgt, new], capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'GAME_EXE': c.g['exe']})
    if r.returncode == 0 and os.path.exists(new): os.replace(new, tgt); S.log(f'  {arch}: the other mod\'s table was out of order, put in order ({r.stdout.strip()})')
    elif r.returncode:
        if os.path.exists(new): os.remove(new)
        S.log(f'  {arch}: its table could not be looked at ({(r.stderr.strip().splitlines() or ["no message"])[0]})')


def pack(c, pl, arch, tgt):
    """Another mod's archive + the planned entries -> tgt. No file is written when nothing of ours goes in."""
    if os.path.exists(tgt): os.remove(tgt)
    put_in = files(c, pl, arch)
    if not put_in:
        S.log(f'  {arch}: the other mod\'s file stays as it is, by your choice'); return
    src, out = os.path.join(c.work, 'mergemod'), os.path.join(c.work, 'mergeout')
    for d in (src, out): shutil.rmtree(d, ignore_errors=True)
    for _, rel, f in put_in:
        p = os.path.join(src, arch, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copyfile(f, p)
    S.vicerpf(c.g['exe'], 'mod', 'pack', '-o', out, base_dir(c, pl[arch]), src, out=c.L('pack'))
    shutil.move(os.path.join(out, arch), tgt)
    in_order(c, arch, tgt)
    for d in (src, out): shutil.rmtree(d, ignore_errors=True)


def problems(exe, path):
    r = S.start([S.VICERPF, 'verify', '--exe', exe, '--data', '--deep', path], capture_output=True, text=True,
                encoding='utf-8', errors='replace')
    t = S.last(r.stdout) if r.stdout.strip() else 'no answer'; m = re.search(r'(\d+) problems', t)
    return (int(m.group(1)) if m else 10 ** 9), t


def mark_of(arch, d):
    """The entry of MARKS that a line of digest() is, by its name or by the hash of it (with or without .rpf), else None."""
    h = tool('scenewrite').name64; k = d.lower(); n = k.split('/')[0].split('.')[0]
    return next((m for m in MARKS.get(arch, ()) if k == m or n in (f'{h(m):016x}', f'{h(m.removesuffix(".rpf")):016x}')), None)


def marks_there(c, arch, base):
    """True when their file has our marks already (our own file of an earlier install, changed later by another mod or without a record):
    an entry of MARKS there that the game does not have, or has with other contents."""
    exe = c.g['exe']
    if arch == 'data.rpf': return any(mark_of(arch, d) not in (None, SETS_LIST) for d in digest(exe, base, os.path.join(c.work, 'digest')))
    h = tool('scenewrite').name64; return any(t and t != cat(exe, f"{c.g[ARCHIVE_INPUT[arch]]}/{h(m):016x}") for m in MARKS[arch] for t in [cat(exe, f'{base}/{h(m):016x}')])


def our_archives(): return sorted({m.removesuffix('.rpf').removesuffix('.zmt') for m in MARKS['data.rpf']} - {SETS_LIST})


def without_ours(data):
    """A list of the game without the lines of ours that an earlier install put in: whole items that name one of our archives. Every other byte stays."""
    names = b'|'.join(re.escape(n.encode()) for n in our_archives())
    return re.sub(rb'[ \t]*<Item>\s*<filename>(?:platform:|\$\(target\))/(?:' + names + rb')(?:\.rpf|\.zmt)?</filename>(?:(?!</?Item>).)*</Item>[ \t]*(?:\r?\n)?', b'', data, flags=re.S)


def take_out(c, arch, base):
    """base: the copy of another mod's archive in the work folder. When that mod built on a file of an earlier install of ours, our old parts are in it: they come out
    here, so that the steps after this one add the new ones like in a file that never had any (data.rpf and common.rpf need not fit each other: a player can have only
    one of the two left). Any trouble leaves the copy as it was."""
    exe, h, new = c.g['exe'], tool('scenewrite').name64, base + '.ws-new'
    try:
        if arch == 'common.rpf':
            lists = {}
            for m in MARKS[arch]:
                t = cat(exe, f'{base}/{h(m):016x}'); w = without_ours(t) if t else t
                if w != t: ET.fromstring(w); lists[m] = w
            if not lists: return
            d = os.path.join(c.work, 'takeout'); shutil.rmtree(d, ignore_errors=True)
            for m, w in lists.items():
                p = os.path.join(d, *m.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'wb') as f: f.write(w)
            S.vicerpf(exe, 'repack', '--out', new, base, d, out=c.L('merge')); shutil.rmtree(d, ignore_errors=True)
            if any(cat(exe, f'{new}/{h(m):016x}') != w for m, w in lists.items()): raise S.Fail('a list reads back differently')
            n = len(lists)
        elif arch == 'data.rpf':
            top = [l.strip().split('/', 1)[1] for l in S.vicerpf(exe, 'ls', base).splitlines() if '/' in l]
            old = [e for e in top if mark_of(arch, e) not in (None, SETS_LIST)]
            if not old: return
            S.vicerpf(exe, 'edit', *(x for e in old for x in ('--rm', e)), '-o', new, base, out=c.L('merge')); n = len(old)
        else: return
        os.replace(new, base); S.log(f'    parts of an earlier install of ours were in it: taken out ({n} {"lists" if arch == "common.rpf" else "files"}), the new ones go in later')
    except (S.Fail, OSError, ET.ParseError, IndexError) as e:
        if os.path.exists(new): os.remove(new)
        S.log(f'    parts of an earlier install of ours could not be taken out ({e})')


def only_added(old, new):
    """Every line of old is still in new, in the same order."""
    it = iter(new.splitlines()); return all(l in it for l in old.splitlines())


def verify(c, pl, arch, path, marks=0):
    """Everything of theirs kept, only the planned entries differ, and those hold what was planned. marks: step pack put marks of ours in
    as well (MARKS). Returns the faults."""
    exe, a, bad = c.g['exe'], pl[arch], []
    put_in = files(c, pl, arch)
    if not put_in: return [] if not os.path.exists(path) else [arch + ' (should have been left out)']
    base, tmp = os.path.join(base_dir(c, a), arch), os.path.join(c.work, 'digest')
    whose = 'the game' if a.get('whole') == 'ours' else 'the other mod'
    meant = {rel.split('/')[0] for _, rel, _ in put_in} if arch != 'common.rpf' else {DLCLIST, DLCLIST_HASH}
    diff = changed(a.get('digest') or digest(exe, base, tmp), digest(exe, path, tmp))
    # a list without a known name is extracted as <hash>.<what the content looks like>
    extra = [d for d in diff if d not in meant and not (arch == 'common.rpf' and d.split('.')[0] == DLCLIST_HASH)]
    if marks:                                    # ours, and in a list of the game only lines are added
        found = {d: mark_of(arch, d) for d in extra}; extra = [d for d in extra if not found[d]]; ours = sorted(m for m in found.values() if m)
        S.log(f'  {arch}: store sign, backpacks, street bags and studio room: {", ".join(os.path.basename(m) for m in ours) or "NONE FOUND"}'); bad += [] if ours or marks_there(c, arch, base) else [arch + ' marks']
        for m in ours if arch == 'common.rpf' else ():
            e = f'{tool("scenewrite").name64(m):016x}'; a0, a1 = (cat(exe, f'{x}/{e}') for x in (base, path))
            if not a0 or not a1 or not only_added(a0, a1): S.log(f'  {m}: lines of {whose}\'s are gone'); bad += [m]
    S.log(f'  {arch} vs {whose}\'s: {len(diff)} entries differ, {len(extra)} of them not meant')
    bad += [arch + ' entries'] if extra else []
    for nested in sorted(d for d in diff if d.endswith('.rpf') and d in meant):
        inner = {rel.split('/')[1].removesuffix('.xml') for _, rel, _ in put_in if rel.startswith(nested + '/')}
        d = changed(digest(exe, base, tmp, nested), digest(exe, path, tmp, nested)); more = set(d) - inner
        S.log(f'    inside {nested}: {len(d)} entries differ' + (f' ({len(more)} NOT MEANT)' if more else '')); bad += [f'entries of {nested}'] if more else []
    for name, rel, f in put_in:
        if name == 'pause':
            x = os.path.join(c.work, 'merge_xml'); shutil.rmtree(x, ignore_errors=True)
            S.vicerpf(exe, 'convert', '-o', x, f'{path}/{PAUSE}')
            same = canon(ET.parse(S.find_one(x, '.xml')).getroot()) == canon(ET.parse(f).getroot())
            # the first-4-KiB rule of verify_packed, against the original menu and against the one in the game folder
            head = lambda d: hashlib.sha256((d or b'')[:4096]).hexdigest()
            new = cat(exe, f'{path}/{PAUSE}') or b''
            ok4 = len(new) > 4096 and head(new) not in (S.supported()['pause_head'], head(cat(exe, os.path.join(c.game, arch) + '/' + PAUSE)))
            S.log(f'  pause menu first 4 KiB differ from the game\'s: {"yes" if ok4 else "NO"}'); bad += [] if ok4 else ['pause menu']
        else:
            same = cat(exe, f'{path}/{rel}') == read(f)
        if name not in ('scenes', 'pistols') or not same: S.log(f'  read back {name} ({a["entries"].get(name, "ours")}): {"= planned" if same else "DIFFERENT"}')
        bad += [] if same else [name]
    if arch == 'data.rpf': S.log(f'  read back pistols in holsters: {sum(n == "pistols" for n, _, _ in put_in)} models')
    if arch == 'script.rpf': S.log(f'  read back scenes ({a["entries"]["scenes"]}): {len(put_in)} stores')
    n, t = problems(exe, path)
    n0 = problems(exe, base)[0] if n else 0      # a fault their own file has already is not ours to judge
    S.log(f'  verify {arch}: {t}' + (f' ({whose}\'s own file: {n0})' if n else '')); bad += [arch] if n > n0 else []
    return bad


# --------------------------------------------------------------------------------------------------------- install
def summary(pl):
    """For manifest.json: what install checks and tells."""
    return {label(x): {k: pl[x].get(k) for k in ('base', 'sha256', 'entries', 'had_ours', 'whole', 'game_sha256', 'dropped')} for x in ENTRIES if x in pl}


def check_install(game, mods, man, force):
    """The archives must still be the ones the build was made on. Returns the labels of another mod's files that were
    merged (or decided on) in the build: no conflict. They are backed up like any other."""
    known = set()
    for arch in [a for a in ENTRIES if label(a) in man.get('merge', {})]:          # none: built by an older setup, handled as before
        m = man['merge'][label(arch)]
        if m['base'] == 'changed' and S.sha256(os.path.join(game, arch)) != m['game_sha256']:
            raise S.Fail(f'{arch} in the game folder is not the one this build was made on. Build again')
        if fits(mods, arch, m):
            if base_of(mods, arch)[0] == 'mods': known.add(label(arch))
        elif man.get('looked_at_mods'):
            raise S.Fail(f'rpf\\{arch} in the mods folder is not the one this build was made on. Build again, so that nothing of it is lost')
        elif not force:
            S.log(f'  {arch}: another mod has its own; build with --mods to merge it instead of replacing it')
    return known


def forget(man):
    """Labels whose backup belongs to a mod that is gone: uninstall must not bring it back."""
    return {l for l, m in man.get('merge', {}).items() if m.get('dropped')}


def notes(man):
    """What the player has to know afterwards."""
    by = {}
    for l, m in man.get('merge', {}).items():
        if any(s in ('ours', 'merged') for s in m['entries'].values()): by.setdefault(m['base'], []).append(l.split('/')[-1])
    out = []
    if by.get('changed'):
        out.append(f'{names_and(by["changed"])} was merged with the mod that changed it. Your own file was not touched. After you update or remove '
                   'that mod, run Install.bat again.')
    other = [a for a in ENTRIES if a in by.get('mods', []) + by.get('backup', [])]
    if other:
        out.append(f'{names_and(other)} in your mods folder was merged with another mod. After you update that mod, run Install.bat again. '
                   'To remove that mod, run Uninstall.bat first, then remove it and run Install.bat again.')
    return out
