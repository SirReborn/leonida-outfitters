"""Leonida Outfitters: the watches only one of the two had, made for the other one on the player's PC (watch_fit.py), put into the two archives the setup has just built.
  into(vicerpf, exe, game, data, common, work) -> {'data': n, 'common': n, 'watches': [made]}: what `vicerpf diff` against the game shows more
  data.rpf    + data/ws_watches.rpf and ws_watches_2.rpf (three files a watch), + data/ws_watch_models.zmt (the list that makes them known)
  common.rpf  changesets/ccs_core_metaped.meta names our archives, changesets/ccs_core_metaped_nonrpf.meta names our list
watches.json holds paths, file hashes and tag lists only, nothing of the game. A watch whose file is another than the known one is left out, the
others are made: its tiles then show nothing on the wrist. The reader of list files, the list writer and wssign.exe are those of tools/npcbags."""
import hashlib, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'npcbags')]
import bag_register as R, prop_build as P, watch_fit as F
from h64 import name64
HOMES = {'5c28dc11f0dbc6b3': 'data/ws_watches', 'cd7a054a02ce9125': 'data/ws_watches_2'}      # the game's two archives with watches in packs.rpf: ours. An entry of ours is a copy of its source's row, so one archive for each
LIST = 'data/ws_watch_models'
def meta(archives):
    """the lines for the two lists of the game; archives: the names of ours that were made (a list file among them is passed over)"""
    return ((P.META[0][0], P.META[0][1], [(n + '.rpf', None) for n in archives if n[-4:] != '.zmt']), (P.META[1][0], P.META[1][1], [(LIST, 'METAPED_ASSETS')]))
LAST = 1        # last number of a row in the model list: 1 for every watch of the game (0x17 for bags and most clothes)
ERRORS = (F.Unknown, P.B.Unknown, RuntimeError, OSError, ValueError, KeyError, AssertionError)
def make(vicerpf, exe, game, work, say, only=None):
    """-> ([[name, archive]], list file, [watches made], number of models)"""
    with open(os.path.join(HERE, 'watches.json'), encoding='utf-8') as f: J = json.load(f)
    seen = {}; made = []; args = {}; os.makedirs(work, exist_ok=True)
    def cat(p):
        if p not in seen: seen[p] = P.run(vicerpf, 'cat', '--exe', exe, f'{game}/{p}', exe=exe)
        return seen[p]
    def take(f):
        b = cat(f['archive'])
        if hashlib.sha256(b).hexdigest() != f['sha256']: raise F.Unknown('another file than the one this was made for')
        return b, f['virtual']
    for w in J['watches']:
        if only and w['name'] not in only: continue
        try: files = {s: F.convert(take(f), take(J['donor'][w['to']][s]), w['name'], w['to'], w.get('push')) for s, f in w['files'].items()}
        except (F.Unknown, RuntimeError) as e: say(f"  watch {w['name']}: left out ({e})"); continue
        for s, b in files.items():
            h = '%016x' % name64(w['name'] + s); p = os.path.join(work, h + '.zdd'); src = w['files'][s]
            with open(p, 'wb') as f: f.write(b)
            args.setdefault(src['archive'].split('/')[1][:-4], []).append(f"{h}:{os.path.basename(src['archive'])[:-4]}={p}={src['virtual']}")
        made.append((w['name'], w['tags']))
    if not made: raise F.Unknown('no watch could be made')
    out = [[n, os.path.join(work, os.path.basename(n) + '.rpf')] for k, n in HOMES.items() if k in args]
    for k, a in args.items(): P.run(P.WSSIGN, 'make', f'{game}/packs.rpf', k, dict(out)[HOMES[k]], *a, exe=exe)
    p = os.path.join(work, 'lists', *(LIST + '.zmt').split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f: f.write(R.models(cat(f"packs.rpf/{J['patterns']['models']}.zmt"), made, LAST))
    return out, p, [n for n, _ in made], sum(map(len, args.values()))
def into(vicerpf, exe, game, data, common, work, say=print, only=None):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); d2, c2, lists = (os.path.join(work, x) for x in ('data.rpf', 'common.rpf', 'common'))
    try:
        want = {}; more = 0; rpfs, zmt, made, n = make(vicerpf, exe, game, work, say, only)
        for name, before, add in meta([x for x, _ in rpfs]):
            h = '%016x' % name64(name); t = P.run(vicerpf, 'cat', '--exe', exe, f'{common}/{h}', exe=exe); more += b'platform:/data/ws_' not in t      # a list one of our other parts changed already is counted there
            want[h] = P.listed(t, before, add); p = os.path.join(lists, *name.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f: f.write(want[h])
        P.run(vicerpf, 'repack', '--exe', exe, '--out', c2, common, lists, exe=exe)
        for h, t in want.items():
            if P.run(vicerpf, 'cat', '--exe', exe, f'{c2}/{h}', exe=exe) != t: raise RuntimeError('a list reads back differently')
        P.run(P.WSSIGN, 'add', data, d2, *(f'{x}={f}' for x, f in rpfs), f'{LIST}.zmt={zmt}', exe=exe)      # checks itself: rows where the game's search finds them, all other entries byte for byte the same
    except ERRORS as e:
        say(f'  watches for both: left out ({e})'); shutil.rmtree(work, ignore_errors=True); return {'data': 0, 'common': 0, 'watches': []}
    os.replace(d2, data); os.replace(c2, common); shutil.rmtree(work, ignore_errors=True); say(f'  watches for both: {len(made)} watches, {n} models')
    return {'data': len(rpfs) + 1 + n, 'common': more, 'watches': made}
if __name__ == '__main__':      # watch_build.py <vicerpf> <exe> <game> <data.rpf> <common.rpf> <work folder> <result.json>
    if len(sys.argv) != 8: sys.exit(__doc__)
    done = into(*sys.argv[1:7])
    with open(sys.argv[7], 'w', encoding='utf-8') as f: json.dump(done, f)
