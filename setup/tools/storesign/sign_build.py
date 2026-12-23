"""Leonida Outfitters: the marks of our store on Ocean Beach, made out of the player's own game. Used by desk.py (test
installer) and by the setup (store_sign.patch). Nothing here changes a file of the game.
  archives() -> [(entry in data.rpf, file)]: the sign over the door and the glass (ws_store_sign), the letters behind the
                desk (ws_store_desk with the models, ws_store_desk_metadata with the interior's definition)
  lists()    -> the changed list files of common.rpf: our archives before the game's own (the first one listed wins;
                seen in the game 2026-12-22 for the street)
Never fails a setup because the game is another version: what is unknown is left out, with the reason. The letters behind the
desk go in whole or not at all: model and definition belong together."""
import os, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sign_model, desk_ztyp
HERE = os.path.dirname(os.path.abspath(__file__)); WSSIGN = os.path.join(HERE, 'wssign.exe'); RECIPES = os.path.join(HERE, 'recipe')
INNER = '94573ef9ff6d3697'      # sb2_merged.rpf in levels.rpf
MODELS = {'sign': 'e9a3a43d22f32c96', 'glass': 'a2b717ccd9e0361c'}      # sb_39_building_03_branding_02.zdr, sb_39_building_03.zdr
SIGN, DESK, DEFS = 'data/ws_store_sign', 'data/ws_store_desk', 'data/ws_store_desk_metadata'
SHOP, SHOP_DEFS, DEFINITION = '678bfd8d92ef46b6', 'eed6a09e224e0cf3', '73838034f16653d0'      # int_clt_interiors.rpf, int_clt_interiors_metadata.rpf, the .ztyp with int_clt_1_gfa
# list file of common.rpf: its entry, its path, the archive of the game our own must stand before
STREET = ('b3beb7cb5530ac53', ('data', 'levels', 'americas', 'area.meta'), b'platform:/levels/americas/map/environment/island_01/city/SB2/sb2_metadata.rpf')
ROOMS = ('d2840a212f6c426c', ('data', 'levels', 'americas', 'interiors.meta'), b'platform:/levels/americas/interiors/instanced/int_clt_interiors.rpf')
LIST = {SIGN: STREET, DESK: ROOMS, DEFS: ROOMS}
LOW = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
def run(*a, exe=None):
    r = subprocess.run([str(x) for x in a], capture_output=True, creationflags=LOW, env={**os.environ, **({'GAME_EXE': exe} if exe else {})})
    if r.returncode: raise RuntimeError((r.stderr or r.stdout).decode('utf8', 'replace').strip()[-600:])
    return r.stdout
def recipe(f): return json.load(open(os.path.join(RECIPES, f), encoding='utf-8'))
def write(p, d): open(p, 'wb').write(d); return p
def archives(vicerpf, exe, levels, work, sign='A', glass=True, desk=True, say=print):
    os.makedirs(work, exist_ok=True); args = []; out = []; j = lambda f: os.path.join(work, f); cat = lambda i, n: run(vicerpf, 'cat', '--exe', exe, f'{levels}/{i}.rpf/{n}')
    def make(entry, inner, args):
        p = j(entry.split('/')[1] + '.rpf')
        if os.path.exists(p): os.remove(p)
        say('  store sign: ' + '; '.join(run(WSSIGN, 'make', levels, inner, p, *args, exe=exe).decode().split('\n')[:-1])); return entry, p
    for what, rec in (('sign', f'sign_{sign}.json' if sign else None), ('glass', 'glass.json' if glass else None)):
        if not rec: continue
        try: new, virt = sign_model.rebuild(cat(INNER, MODELS[what] + '.zdr'), recipe(rec))
        except (sign_model.Unknown, RuntimeError) as e: say(f'  store sign: {what} left out ({e})'); continue
        args.append(f'{MODELS[what]}={write(j(what + ".zdr"), new)}={virt}')
    if args: out.append(make(SIGN, INNER, args))
    if desk:
        try:
            h = lambda n: f'{desk_ztyp.name64(n):016x}'; old = h(desk_ztyp.OLD); src = cat(SHOP, old + '.zdr'); args = []
            for name, rec in ((old, 'desk_base'), (f'{h(desk_ztyp.TT)}:{old}', 'desk_old'), (f'{h(desk_ztyp.LO)}:{old}', 'desk_lo')):
                new, virt = sign_model.rebuild(src, recipe(rec + '.json')); args.append(f'{name}={write(j(rec + ".zdr"), new)}={virt}')
            new = desk_ztyp.rebuild(cat(SHOP_DEFS, DEFINITION + '.ztyp')); d = f'{DEFINITION}={write(j("desk.ztyp"), new)}={len(new)}'
            out += [make(DESK, SHOP, args), make(DEFS, SHOP_DEFS, [d])]
        except (sign_model.Unknown, desk_ztyp.Unknown, RuntimeError) as e: say(f'  store sign: letters behind the desk left out ({e})')
    return out
def line(entry): return b'platform:/' + entry.encode() + b'.rpf'
def lists(read, entries):
    """read(entry of common.rpf) -> its bytes; -> {path parts: new bytes}, None when a place is not there"""
    new = {}
    for e in entries:
        meta, path, before = LIST[e]; old = new.get(path) or read(meta)
        if line(e) in old: return None
        if old.count(before) != 1: return None
        i = old.find(before); a = old.rfind(b'<Item>', 0, i); a = old.rfind(b'\n', 0, a) + 1; z = old.index(b'</Item>', i) + 7; z = old.index(b'\n', z) + 1
        new[path] = old[:a] + old[a:z].replace(before, line(e)) + old[a:]
    return new
def fit(read, new, say=print):
    """what of `new` has its place in the lists -> (archives, lists); the letters behind the desk go before the sign goes"""
    for part, what in ((new, None), ([x for x in new if x[0] == SIGN], 'letters behind the desk'), ([x for x in new if x[0] != SIGN], 'sign and glass')):
        ch = lists(read, [e for e, _ in part]) if part else None
        if ch:
            if what: say(f'  store sign: {what} left out (the place in the list files is not there)')
            return part, ch
    return [], {}
def add(exe, data, out, new):
    """data.rpf with our archives in it, all else the same; checked by the tool with the game's own way of looking"""
    return run(WSSIGN, 'add', data, out, *(f'{e}={p}' for e, p in new), exe=exe).decode().strip()
