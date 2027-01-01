"""Leonida Outfitters: the six bags (and, when listed, the shoulder holster) of the game that our pieces wear, made again out of the player's own game (bag_model.py) and put
into the two archives the setup has just built.
  into(vicerpf, exe, game, data, common, work) -> {'data': n, 'common': n}: what `vicerpf diff` against the game shows more
  data.rpf    + data/ws_bags.rpf: 18 models (21 with the holster) under the game's own names (only the sling bag is worn by a piece of the game too)
  common.rpf  changesets/ccs_core_metaped.meta: our archive stands before the game's metapeds_b.rpf (the first one listed wins)
All or nothing: with an unknown model or list both files stay as they are and the bags still work as the game
has them. Archives that hold an older ws_bags.rpf of ours get the new one in its place; the list is right then already."""
import hashlib, json, os, shutil, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bag_model as M
WSSIGN = next((p for p in (os.path.join(HERE, 'wssign.exe'), os.path.join(HERE, '..', 'storesign', 'wssign.exe')) if os.path.exists(p)), 'wssign.exe')
INNER, HAND, OLD = '93159f61256ff5ae', '349c9e7328f87e97', '1cebf10b5a58ca1e'      # metapeds_b.rpf and metapeds_hand.rpf in packs.rpf; ws_bags.rpf in data.rpf
ENTRY, META = 'data/ws_bags', '354d79246107818b'      # ours; the list in common.rpf
PATH = ('changesets', 'ccs_core_metaped.meta'); BEFORE = b'<filename>$(target)/packs/base/models/metapeds_b.rpf</filename>'
LINE = b'<filename>platform:/' + ENTRY.encode() + b'.rpf</filename>'; LOW = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
def run(*a, exe):
    r = subprocess.run([str(x) for x in a], capture_output=True, creationflags=LOW, env={**os.environ, 'GAME_EXE': exe})
    if r.returncode: raise RuntimeError((r.stderr or r.stdout).decode('utf8', 'replace').strip()[-600:])
    return r.stdout
def listed(old):
    """the list with our archive in front of the game's; everything else stays"""
    if LINE in old or old.count(BEFORE) != 1: raise M.Unknown('the place in the list of clothing archives')
    i = old.find(BEFORE); a = old.rfind(b'\n', 0, old.rfind(b'<Item>', 0, i)) + 1; z = old.index(b'\n', old.index(b'</Item>', i)) + 1
    return old[:a] + old[a:z].replace(BEFORE, LINE) + old[a:]
def archive(vicerpf, exe, packs, work):
    os.makedirs(work, exist_ok=True); args = []; out = os.path.join(work, 'ws_bags.rpf')
    t = json.load(open(os.path.join(HERE, 'models.json'), encoding='utf-8')); skins = {}; cat = lambda a, n: run(vicerpf, 'cat', '--exe', exe, f'{packs}/{a}.rpf/{n}.zdd', exe=exe)
    for who, m in t['skin'].items():
        src = cat(HAND, m['name'])
        if hashlib.sha256(src).hexdigest() != m['sha256']: raise M.Unknown('the bare body is another one')
        skins[who] = M.Skin(src, m['virtual'], M.MAN if who == 'man' else M.WOMAN)
    swap = {int(a, 16): {int(b, 16): x for b, x in w.items()} for a, w in t['garment'].items()}
    for m in t['bags']:
        new = M.rebuild(cat(m.get('from', INNER), m['name']), m['virtual'], M.MAN if m['body'] == 'man' else M.WOMAN, m['stiff'], skins[m['body']], m['sha256'], m.get('chest', False),
                        m.get('blades', False), swap if m.get('garment') else None)
        if hashlib.sha256(new).hexdigest() != m['new']: raise M.Unknown(f"{m['name']} came out differently")
        p = os.path.join(work, m['name'] + '.zdd')
        with open(p, 'wb') as f: f.write(new)
        args.append(m['name'] + (':' + m['row'] if 'row' in m else '') + f"={p}={m['virtual']}")      # row: an entry of metapeds_b.rpf of the same form, for a model of another archive
    if os.path.exists(out): os.remove(out)
    run(WSSIGN, 'make', packs, INNER, out, *args, exe=exe); return out, len(args)
def into(vicerpf, exe, game, data, common, work, say=print):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); d2, c2, lists = (os.path.join(work, x) for x in ('data.rpf', 'common.rpf', 'common'))
    try:
        old = run(vicerpf, 'cat', '--exe', exe, f'{common}/{META}', exe=exe); again = LINE in old; new = old if again else listed(old); base = data
        rpf, n = archive(vicerpf, exe, os.path.join(game, 'packs.rpf'), work)
        if again:
            base = os.path.join(work, 'without.rpf'); run(vicerpf, 'edit', '--exe', exe, data, '--rm', OLD + '.rpf', '-o', base, exe=exe)
        else:
            p = os.path.join(lists, *PATH); os.makedirs(os.path.dirname(p))
            with open(p, 'wb') as f: f.write(new)
            run(vicerpf, 'repack', '--exe', exe, '--out', c2, common, lists, exe=exe)
            if run(vicerpf, 'cat', '--exe', exe, f'{c2}/{META}', exe=exe) != new: raise RuntimeError('the list reads back differently')
        run(WSSIGN, 'add', base, d2, f'{ENTRY}={rpf}', exe=exe)      # checks itself: all other entries byte for byte the same
        if again: os.remove(base)
    except (M.Unknown, RuntimeError, OSError, ValueError, KeyError, IndexError, StopIteration, struct.error) as e:
        say(f'  backpacks: left as the game has them ({e})'); return {'data': 0, 'common': 0}
    os.replace(d2, data)
    if not again: os.replace(c2, common)
    say(f'  backpacks: {n} models sit on the back and the shoulders' + (' (in place of the older ones)' if again else '')); return {'data': 1 + n, 'common': 1}
