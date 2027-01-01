"""Leonida Outfitters: all archives of ours that go into data.rpf and common.rpf, made beside the other steps of the setup, so that
the two big files are written once instead of once for the store sign, once for the backpacks, once for the bags of the street and once for the
studio room. The makers (sign_build.py, bag_build.py, prop_build.py, studio_build.py) are used as they are; what they make stays byte for byte the same.
  ours.py all  <spec.json>                 -> <work>/result.json: {archives, common, lists, counts, log}; its own process, started early
  ours.py sign | backpacks | watches | tops <spec.json>     one part -> <work>/<part>.json
  ours.py bag  <spec.json> <bag> <body>    one bag of the street for one body -> <work>/bag/<bag>_<body>.bin
A part that does not know the player's game is left out as before. Anything unexpected ends this program with an error: the setup then
goes the old way, one part after the other."""
import concurrent.futures, json, os, pickle, shutil, subprocess, sys
HERE = os.path.abspath(__file__)
ERRORS = {'RuntimeError': RuntimeError, 'OSError': OSError, 'ValueError': ValueError, 'KeyError': KeyError, 'AssertionError': AssertionError}      # what prop_build.py expects; Unknown is its own
def load(p):
    with open(p, encoding='utf-8') as f: return json.load(f)
def save(p, x):
    with open(p + '.part', 'w', encoding='utf-8') as f: json.dump(x, f)
    os.replace(p + '.part', p)
def write(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f: f.write(d)
def child(*a): return subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', HERE, *a], capture_output=True, text=True, encoding='utf-8', errors='replace')
def okay(r):
    if r.returncode: raise SystemExit(f'part failed ({r.returncode}): {(r.stderr or r.stdout).strip()[-600:]}')

def sign(s):
    """as store_sign() in setup.py, without the big file"""
    sys.path.insert(0, s['sign']['tools']); import sign_build as B
    out = {'archives': [], 'lists': {}, 'data': 0, 'common': 0, 'log': []}; say = out['log'].append; w = os.path.join(s['work'], 'sign'); exe = s['exe']
    try:
        ours = B.archives(s['vicerpf'], exe, os.path.join(s['game'], 'levels.rpf'), w, s['sign']['sign'], s['sign']['glass'], s['sign']['desk'], say)
        ours, lists = B.fit(lambda e: B.run(s['vicerpf'], 'cat', '--exe', exe, f"{s['common']}/{e}"), ours, say)
        if not lists: say('  store sign: left out, the store stays as it is'); return out
        n = len(ours) + sum(len(B.run(s['vicerpf'], 'ls', '--exe', exe, p).splitlines()) for _, p in ours); new = {}
        for path, d in lists.items(): p = os.path.join(w, 'lists', *path); write(p, d); new['/'.join(path)] = p
        return {**out, 'archives': [[e, p] for e, p in ours], 'lists': new, 'data': n, 'common': len(lists)}
    except (RuntimeError, OSError, ValueError) as e: say(f'  store sign: left out ({e}), the store stays as it is'); return {**out, 'archives': [], 'lists': {}}

def backpacks(s):
    """as into() in bag_build.py, without the big files"""
    import struct
    sys.path.insert(0, s['backpacks']); import bag_build as B
    out = {'archives': [], 'lists': {}, 'data': 0, 'common': 0, 'log': []}; w = os.path.join(s['work'], 'backpacks')
    try:
        new = B.listed(B.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['common']}/{B.META}", exe=s['exe']))
        rpf, n = B.archive(s['vicerpf'], s['exe'], os.path.join(s['game'], 'packs.rpf'), w)
        p = os.path.join(w, 'lists', *B.PATH); write(p, new)
        return {**out, 'archives': [[B.ENTRY, rpf]], 'lists': {'/'.join(B.PATH): p}, 'data': 1 + n, 'common': 1, 'log': [f'  backpacks: {n} models sit on the back and the shoulders']}
    except (B.M.Unknown, RuntimeError, OSError, ValueError, KeyError, IndexError, StopIteration, struct.error) as e: return {**out, 'log': [f'  backpacks: left as the game has them ({e})']}

def street_tools(s): sys.path.insert(0, s['street']); import prop_build as P; return P
def bag(s, k, w):
    """the slow part of prop_build.make(): one bag for one body"""
    P = street_tools(s); J = load(os.path.join(P.HERE, 'bags.json')); r = J['bags'][k]; cat = lambda p: P.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['game']}/{p}", exe=s['exe'])
    try: x = ('made', P.B.build(cat(r['archive']), {t['suffix']: (cat(t['archive']), t['virtual'], t['sha256']) for t in J['shell']}, r, w, f'ws_bag_{k}_{w}'))
    except P.B.Unknown as e: x = ('Unknown', str(e))
    except tuple(ERRORS.values()) as e: x = (next(n for n, t in ERRORS.items() if isinstance(e, t)), e.args[0] if e.args else '')
    p = os.path.join(s['work'], 'bag', f'{k}_{w}.bin'); write(p + '.part', pickle.dumps(x)); os.replace(p + '.part', p)

def watches(s):
    """the slow part of into() in watch_build.py: the watches made for the other character, their archive and their list"""
    sys.path.insert(0, s['watches']); import watch_build as B; said = []; w = os.path.join(s['work'], 'watches')
    try: rpfs, zmt, made, n = B.make(s['vicerpf'], s['exe'], s['game'], w, said.append); return {'archives': [*rpfs, [B.LIST + '.zmt', zmt]], 'watches': made, 'models': n, 'log': said}
    except B.ERRORS as e: return {'archives': [], 'log': said, 'why': str(e)}

def tops(s):
    """the slow part of into() in top_build.py: the two shirt shapes for wear under armor, their archive and their list"""
    sys.path.insert(0, s['tops']); import top_build as B
    try: files, n = B.make(s['vicerpf'], s['exe'], s['game'], os.path.join(s['work'], 'tops')); return {'archives': files, 'models': n}
    except B.ERRORS as e: return {'archives': [], 'why': str(e)}

def studio(s):
    """the slow part of into() in studio_add.py: the four archives of the studio room"""
    sys.path.insert(0, s['studio']); import studio_add as A
    try: return A, A.built(s['vicerpf'], s['game'], os.path.join(s['work'], 'studio'))
    except A.ERRORS as e: return A, e

def everything(s, spec):
    w = s['work']; log = []; got = {}; archives = []; lists = {}
    with concurrent.futures.ThreadPoolExecutor(2) as parts, concurrent.futures.ThreadPoolExecutor(s['workers']) as pool:
        first = {n: parts.submit(child, n, spec) for n in ('sign', 'backpacks') if s[n]}; room = parts.submit(studio, s) if s.get('studio') else None
        wrist = pool.submit(child, 'watches', spec) if s.get('watches') else None
        shirts = pool.submit(child, 'tops', spec) if s.get('tops') else None
        if s['street']:
            P = street_tools(s); jobs = {f'ws_bag_{k}_{b}': (pool.submit(child, 'bag', spec, k, b), os.path.join(w, 'bag', f'{k}_{b}.bin')) for k, r in load(os.path.join(P.HERE, 'bags.json'))['bags'].items() for b in r['bodies']}
            def built(src, shells, r, body, name):
                f, p = jobs[name]; okay(f.result())
                with open(p, 'rb') as g: how, x = pickle.load(g)      # written a moment ago by bag()
                if how == 'made': return x
                raise P.B.Unknown(x) if how == 'Unknown' else ERRORS[how](x)
            P.B.build = built; d = os.path.join(w, 'street'); os.makedirs(d); street = None; said = []
            try: street = P.make(s['vicerpf'], s['exe'], s['game'], d, said.append)
            except (P.B.Unknown, RuntimeError, OSError, ValueError, KeyError, AssertionError) as e: why = e
        for n, f in first.items():
            okay(f.result()); got[n] = r = load(os.path.join(w, n + '.json')); log += r['log']; archives += r['archives']; lists.update(r['lists'])
        if s['street']:      # as into() in prop_build.py: its lines stand in the lists the backpacks changed
            got['street'] = {'data': 0, 'common': 0, 'bags': []}; log += said
            try:
                if street is None: raise why
                more = 0; new = {}
                for name, before, add in P.META:
                    if name in lists:
                        with open(lists[name], 'rb') as f: t = f.read()
                    else: t = P.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['common']}/{P.name64(name):016x}", exe=s['exe'])
                    more += b'platform:/data/ws_' not in t; new[name] = P.listed(t, before, add)
                for name, t in new.items(): lists[name] = p = os.path.join(d, 'changed', *name.split('/')); write(p, t)
                rpf, files, made, n = street; archives += [[P.ENTRY, rpf], *([x + '.zmt', p] for x, p in zip(P.LISTS, files))]
                def text(name):
                    if name not in lists: return P.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['common']}/{P.name64(name):016x}", exe=s['exe'])
                    with open(lists[name], 'rb') as f: return f.read()
                hold = P.shapes(s['vicerpf'], s['exe'], s['game'], os.path.join(d, 'shapes'), text, log.append)
                if hold: more += hold[1] not in lists; archives += hold[0]; lists[hold[1]] = p = os.path.join(d, 'changed', *hold[1].split('/')); write(p, hold[2])
                got['street'] = {'data': 3 + n + (hold[3] if hold else 0), 'common': more, 'bags': made}; log.append(f'  bags of the street: {len(made)} bags, {n} models')
            except (P.B.Unknown, RuntimeError, OSError, ValueError, KeyError, AssertionError) as e: log.append(f'  bags of the street: left out ({e})')
        if wrist:               # as into() in watch_build.py: its lines stand in the lists the backpacks and the bags changed
            okay(wrist.result()); r = load(os.path.join(w, 'watches.json')); got['watches'] = {'data': 0, 'common': 0, 'watches': []}; log += r['log']
            sys.path.insert(0, s['watches']); import watch_build as B
            try:
                if not r['archives']: raise RuntimeError(r['why'])
                more = 0; new = {}
                for name, before, add in B.meta([x for x, _ in r['archives']]):
                    if name in lists:
                        with open(lists[name], 'rb') as f: t = f.read()
                    else: t = B.P.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['common']}/{B.name64(name):016x}", exe=s['exe'])
                    more += b'platform:/data/ws_' not in t; new[name] = B.P.listed(t, before, add)
                for name, t in new.items(): lists[name] = p = os.path.join(w, 'watches', 'changed', *name.split('/')); write(p, t)
                archives += r['archives']; got['watches'] = {'data': len(r['archives']) + r['models'], 'common': more, 'watches': r['watches']}; log.append(f"  watches for both: {len(r['watches'])} watches, {r['models']} models")
            except B.ERRORS as e: log.append(f'  watches for both: left out ({e})')
        if shirts:              # as into() in top_build.py: its lines stand in the lists the parts above changed
            okay(shirts.result()); r = load(os.path.join(w, 'tops.json')); got['tops'] = {'data': 0, 'common': 0}
            sys.path.insert(0, s['tops']); import top_build as T
            try:
                if not r['archives']: raise RuntimeError(r['why'])
                more = 0; new = {}
                for name, before, add in T.META:
                    if name in lists:
                        with open(lists[name], 'rb') as f: t = f.read()
                    else: t = T.P.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['common']}/{T.name64(name):016x}", exe=s['exe'])
                    more += b'platform:/data/ws_' not in t; new[name] = T.P.listed(t, before, add)
                for name, t in new.items(): lists[name] = p = os.path.join(w, 'tops', 'changed', *name.split('/')); write(p, t)
                archives += r['archives']; got['tops'] = {'data': len(r['archives']) + r['models'], 'common': more}; log.append(f"  shirts under armor: {r['models']} models")
            except T.ERRORS as e: log.append(f'  shirts under armor: left out ({e})')
        if room:                # as into() in studio_add.py: its lines go to the end of the lists, also of those the store sign changed
            got['studio'] = {'data': 0, 'common': 0}; A, files = room.result()
            try:
                if isinstance(files, Exception): raise files
                more = 0; new = {}
                for m in (A.ROOMS, A.AREA):
                    if m in lists:
                        with open(lists[m], 'rb') as f: t = f.read()
                    else: t = A.run(s['vicerpf'], 'cat', '--exe', s['exe'], f"{s['common']}/{A.h(m)}", exe=s['exe']); more += 1
                    new[m] = A.listed(t, m)
                n = A.inside(s['vicerpf'], s['exe'], files)
                for m, t in new.items(): lists[m] = p = os.path.join(w, 'studio', 'changed', *m.split('/')); write(p, t)
                archives += [[e, p] for e, p in files]; got['studio'] = {'data': n, 'common': more}; log.append(f'  studio room: {len(files)} archives')
            except A.ERRORS as e: log.append(f'  studio room: left out ({e}); the plugin shows its own room, as before')
    common = os.path.join(w, 'common'); shutil.copytree(s['commons'], common)
    for name, p in lists.items(): q = os.path.join(common, *name.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(p, q)
    save(os.path.join(w, 'result.json'), {'archives': archives, 'common': common, 'lists': sorted(lists), 'log': log,
                                          'counts': {n: {k: v for k, v in r.items() if k in ('data', 'common', 'bags', 'watches')} for n, r in got.items()}})

if __name__ == '__main__':
    what, spec = sys.argv[1:3]; S = load(spec)
    if what == 'all': everything(S, spec)
    elif what == 'bag': bag(S, *sys.argv[3:5])
    else: save(os.path.join(S['work'], what + '.json'), {'sign': sign, 'backpacks': backpacks, 'watches': watches, 'tops': tops}[what](S))
