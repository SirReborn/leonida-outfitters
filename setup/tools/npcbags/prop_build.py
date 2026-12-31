"""Leonida Outfitters: bags that people in the game carry, as clothing (prop_bag.py), put into the two archives the setup has just built.
  into(vicerpf, exe, game, data, common, work) -> {'data': n, 'common': n, 'bags': [made]}: what `vicerpf diff` against the game shows more
  data.rpf    + data/ws_npc_bags.rpf (three files a bag and body), + data/ws_npc_bag_models.zmt and ..._maps.zmt (the lists that make them known)
  common.rpf  changesets/ccs_core_metaped.meta names our archive, changesets/ccs_core_metaped_nonrpf.meta names our two lists
A prop with another hash is left out, the others are made. An unknown shell, list or pattern: both archives stay as they are; the tiles then
show no bag on the body."""
import json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bag_register as R, prop_bag as B
from h64 import name64
WSSIGN = os.path.join(HERE, 'wssign.exe')      # the one that gives an entry of a new name the row of a pattern
INNER, ENTRY, LISTS = '93159f61256ff5ae', 'data/ws_npc_bags', ('data/ws_npc_bag_models', 'data/ws_npc_bag_maps')      # metapeds_b.rpf in packs.rpf; ours
META = (('changesets/ccs_core_metaped.meta', b'<filename>$(target)/packs/base/models/metapeds_b.rpf</filename>', [(ENTRY + '.rpf', None)]),
        ('changesets/ccs_core_metaped_nonrpf.meta', b'<filename>$(target)/packs/base/models/metapeds_b</filename>', [(x, 'METAPED_ASSETS') for x in LISTS]))
LOW = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
def shapes(vicerpf, exe, game, work, text, say):
    """hats of ours hold the hair under them (hat_shapes.py): text(list name) -> the list as it is now. -> ([[entry, archive]], list name, new list, entries it adds: archives, map, a file for each own shape) or None"""
    try:
        import hat_shapes as S
        with open(os.path.join(HERE, 'hats.json'), encoding='utf-8') as f: names = set(json.load(f)['hats'])
        none = names - {x[0] for x in S.table()}
        if none: say(f'  hair under hats: no shape for {", ".join(sorted(none))}')
        got = S.archives(run, vicerpf, WSSIGN, exe, game, work, names)
        if got: t = S.listed(text(S.META[0]), [x[0] for x in got]); say(f'  hair under hats: {len(S.table(names))} hat models hold it'); return got, S.META[0], t, len(got) + 1 + sum(1 for x in S.table(names) if x[2])
    except (ImportError, RuntimeError, OSError, ValueError, KeyError) as e: say(f'  hair under hats: left out ({e})')
    return None
def run(*a, exe, cwd=None):
    r = subprocess.run([str(x) for x in a], capture_output=True, creationflags=LOW, cwd=cwd, env={**os.environ, 'GAME_EXE': exe})
    if r.returncode: raise RuntimeError((r.stderr or r.stdout).decode('utf8', 'replace').strip()[-600:])
    return r.stdout
def listed(old, before, add):
    """the list with our lines in front of the game's line `before`; everything else stays"""
    if old.count(before) != 1 or any(b'platform:/' + n.encode() + b'<' in old for n, _ in add): raise B.Unknown('the place in a list of clothing files')
    nl = b'\r\n' if b'\r\n' in old else b'\n'; i = old.find(before); a = old.rfind(b'\n', 0, old.rfind(b'<Item>', 0, i)) + 1; t = b''
    for n, kind in add: t += nl.join([b'    <Item>', b'      <filename>platform:/' + n.encode() + b'</filename>'] + ([b'      <fileType>' + kind.encode() + b'</fileType>'] if kind else []) + [b'      <flags>Persistent</flags>', b'    </Item>', b''])
    return old[:a] + t + old[a:]
def make(vicerpf, exe, game, work, say, only=None):
    """-> (archive, [list files], [bags made], number of models)"""
    J = json.load(open(os.path.join(HERE, 'bags.json'), encoding='utf-8')); cat = lambda p: run(vicerpf, 'cat', '--exe', exe, f'{game}/{p}', exe=exe)
    shells = {s['suffix']: (cat(s['archive']), s['virtual'], s['sha256']) for s in J['shell']}; pat = {s['suffix']: s['file'] for s in J['shell']}; args = []; models = []; maps = []; made = []
    for k, r in J['bags'].items():
        if only and k not in only: continue
        try:
            src = cat(r['archive']); files = {w: B.build(src, shells, r, w, f'ws_bag_{k}_{w}') for w in r['bodies']}
        except (B.Unknown, RuntimeError) as e: say(f'  bag {k}: left out ({e})'); continue
        for w, o in files.items():
            n = f'ws_bag_{k}_{w}'; models.append((n, J['tags'][w]))
            for s, d in o.items():
                h = '%016x' % name64(n + s); p = os.path.join(work, h + '.zdd')
                with open(p, 'wb') as f: f.write(d)
                args.append(f'{h}:{pat[s]}={p}={shells[s][1]}')
        m = r['maps']; maps.append((int(m['1e77bf4c'], 16), name64(f'ws_bag_{k}_muv_m'), {0x179EB44A: int(m['c6f46e79'], 16), 0x4CF41EF4: int(m['739e3d0d'], 16)})); made.append(k)
    if not made: raise B.Unknown('no bag could be made')
    if os.path.isfile(os.path.join(HERE, 'hats.json')): import hat_add; hat_add.into(cat, work, args, models, say)      # hats modelled by us: same archive, same list
    if os.path.isfile(os.path.join(HERE, 'boots.json')): import boot_add; boot_add.into(cat, work, args, models, say)    # boots modelled by us: same archive, same list
    out = os.path.join(work, 'ws_npc_bags.rpf'); full = os.path.abspath(work) + os.sep      # one line for all models: bare names, the tool runs in the folder. Windows takes 32,767 characters
    for i, x in enumerate(args):      # short file names: the line holds one entry for each model file, Windows takes 32,767 characters
        h, p = x.split('=', 1); p, v = p.rsplit('=', 1); q = os.path.join(work, '%x' % i); os.replace(p, q); args[i] = f'{h}={q}={v}'
    run(WSSIGN, 'make', os.path.abspath(f'{game}/packs.rpf'), INNER, os.path.abspath(out), *(a.replace('=' + work + os.sep, '=').replace('=' + full, '=') for a in args), exe=exe, cwd=full); files = []
    for name, d in zip(LISTS, (R.models(cat(f"packs.rpf/{J['patterns']['models']}.zmt"), models), R.maps(cat(f"packs.rpf/{J['patterns']['maps']}.zmt"), maps))):
        p = os.path.join(work, 'lists', *(name + '.zmt').split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); files.append(p)
        with open(p, 'wb') as f: f.write(d)
    return out, files, made, len(args)
def into(vicerpf, exe, game, data, common, work, say=print, only=None):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); d2, c2, lists = (os.path.join(work, x) for x in ('data.rpf', 'common.rpf', 'common'))
    try:
        want = {}; more = 0
        for name, before, add in META:
            h = '%016x' % name64(name); t = run(vicerpf, 'cat', '--exe', exe, f'{common}/{h}', exe=exe); more += b'platform:/data/ws_' not in t      # a list bag_build.py changed already is counted there
            want[h] = listed(t, before, add); p = os.path.join(lists, *name.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f: f.write(want[h])
        rpf, files, made, n = make(vicerpf, exe, game, work, say, only)
        hold = shapes(vicerpf, exe, game, os.path.join(work, 'shapes'), lambda x: run(vicerpf, 'cat', '--exe', exe, f'{common}/{name64(x):016x}', exe=exe), say)
        if hold:
            want['%016x' % name64(hold[1])] = hold[2]; more += 1
            with open(os.path.join(lists, *hold[1].split('/')), 'wb') as f: f.write(hold[2])
        run(vicerpf, 'repack', '--exe', exe, '--out', c2, common, lists, exe=exe)
        for h, t in want.items():
            if run(vicerpf, 'cat', '--exe', exe, f'{c2}/{h}', exe=exe) != t: raise RuntimeError('a list reads back differently')
        run(WSSIGN, 'add', data, d2, f'{ENTRY}={rpf}', *(f'{n}.zmt={p}' for n, p in zip(LISTS, files)), *(f'{e}={p}' for e, p in (hold[0] if hold else [])), exe=exe)      # checks itself: rows where the game's search finds them, all other entries byte for byte the same
    except (B.Unknown, RuntimeError, OSError, ValueError, KeyError, AssertionError) as e:
        say(f'  bags of the street: left out ({e})'); shutil.rmtree(work, ignore_errors=True); return {'data': 0, 'common': 0, 'bags': []}
    os.replace(d2, data); os.replace(c2, common); shutil.rmtree(work, ignore_errors=True); say(f'  bags of the street: {len(made)} bags, {n} models')
    return {'data': 3 + n + (hold[3] if hold else 0), 'common': more, 'bags': made}
if __name__ == '__main__':      # prop_build.py <vicerpf> <exe> <game> <data.rpf> <common.rpf> <work folder> <result.json>: own process, so that no other psin.py or bag module is in the way
    if len(sys.argv) != 8: sys.exit(__doc__)
    done = into(*sys.argv[1:7])
    with open(sys.argv[7], 'w', encoding='utf-8') as f: json.dump(done, f)
