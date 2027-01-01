"""Leonida Outfitters: two shapes of the Crew T-Shirt for wear under body armor (twin_models.py), made on the player's PC and put into the two archives the
setup has just built. The colours that wear them are named afterwards, by twin_kits.py, and only when `there` finds the shapes in the finished archives.
  into(vicerpf, exe, game, data, common, work) -> {'data': n, 'common': n}: what `vicerpf diff` against the game shows more
  there(vicerpf, exe, data, common) -> '' when both lists and all models are in, else what is missing
  data.rpf    + data/ws_tops.rpf (three files a shape), + data/ws_tops_models.zmt (the list that makes them known)
  common.rpf  changesets/ccs_core_metaped.meta names our archive, changesets/ccs_core_metaped_nonrpf.meta names our list
twin.json holds paths, file hashes, tag lists and the moved points only, no file of the game. All or nothing: a source file with another hash leaves both
archives as they are. The list writer, the reader and wssign.exe are those of tools/npcbags."""
import hashlib, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'npcbags')]
import prop_build as P, twin_models as T
from h64 import name64
ENTRY, LIST = 'data/ws_tops', 'data/ws_tops_models'
META = ((P.META[0][0], P.META[0][1], [(ENTRY + '.rpf', None)]), (P.META[1][0], P.META[1][1], [(LIST, 'METAPED_ASSETS')]))
ERRORS = (P.B.Unknown, RuntimeError, OSError, ValueError, KeyError, AssertionError)
def shapes():
    with open(os.path.join(HERE, 'twin.json'), encoding='utf-8') as f: return json.load(f)
def make(vicerpf, exe, game, work):
    """-> ([[name, file]], number of models)"""
    rpf = T.make(vicerpf, P.WSSIGN, exe, os.path.abspath(game).replace(os.sep, '/'), work)      # reads every model back
    return [[ENTRY, rpf], [LIST + '.zmt', os.path.join(work, 'ws_tops_models.zmt')]], sum(len(r['files']) for r in shapes().values())
def into(vicerpf, exe, game, data, common, work, say=print):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); d2, c2, lists = (os.path.join(work, x) for x in ('data.rpf', 'common.rpf', 'common'))
    try:
        want = {}; more = 0; files, n = make(vicerpf, exe, game, work)
        for name, before, add in META:
            h = '%016x' % name64(name); t = P.run(vicerpf, 'cat', '--exe', exe, f'{common}/{h}', exe=exe); more += b'platform:/data/ws_' not in t      # a list one of our other parts changed already is counted there
            want[h] = P.listed(t, before, add); p = os.path.join(lists, *name.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f: f.write(want[h])
        P.run(vicerpf, 'repack', '--exe', exe, '--out', c2, common, lists, exe=exe)
        for h, t in want.items():
            if P.run(vicerpf, 'cat', '--exe', exe, f'{c2}/{h}', exe=exe) != t: raise RuntimeError('a list reads back differently')
        P.run(P.WSSIGN, 'add', data, d2, *(f'{x}={p}' for x, p in files), exe=exe)      # checks itself: rows where the game's search finds them, all other entries byte for byte the same
    except ERRORS as e:
        say(f'  shirts under armor: left out ({e})'); shutil.rmtree(work, ignore_errors=True); return {'data': 0, 'common': 0}
    os.replace(d2, data); os.replace(c2, common); shutil.rmtree(work, ignore_errors=True); say(f'  shirts under armor: {n} models')
    return {'data': len(files) + n, 'common': more}
def there(vicerpf, exe, data, common):
    try:
        for name, _, add in META:
            t = P.run(vicerpf, 'cat', '--exe', exe, f'{common}/{name64(name):016x}', exe=exe)
            if t.count(b'<filename>platform:/' + add[0][0].encode() + b'</filename>') != 1: return f'{add[0][0]} is not in {name}'
        l = P.run(vicerpf, 'cat', '--exe', exe, f'{data}/{name64(LIST):016x}.zmt', exe=exe)
        for n, r in shapes().items():
            if name64(n).to_bytes(8, 'little') not in l: return f'{n} is not in our list'
            for s, f in r['files'].items():
                if hashlib.sha256(P.run(vicerpf, 'cat', '--exe', exe, f'{data}/{name64(ENTRY):016x}.rpf/{name64(n + s):016x}', exe=exe)).hexdigest() != f['made']: return f'{n}{s} reads back differently'
    except ERRORS as e: return str(e) or type(e).__name__
    return ''
if __name__ == '__main__':      # top_build.py <vicerpf> <exe> <game> <data.rpf> <common.rpf> <work folder> <result.json>   |   top_build.py --there <vicerpf> <exe> <data.rpf> <common.rpf>
    a = sys.argv[1:]
    if len(a) == 5 and a[0] == '--there': why = there(*a[1:]); print(why or 'THERE'); sys.exit(bool(why))
    if len(a) != 7: sys.exit(__doc__)
    done = into(*a[:6])
    with open(a[6], 'w', encoding='utf-8') as f: json.dump(done, f)
