"""Leonida Outfitters: is every bag, hat and boot model of ours in the finished data.rpf? Read from the archive itself, not from anybody's count.
  look(vicerpf, exe, game, data) -> (files wanted, files missing, [pieces whose own game file is another one than we know], [pieces that are missing for no such reason])
A piece = a bag for both characters, a hat with all its wear styles, a pair of boots with both heights; named as the player sees it (model_names.json)."""
import hashlib, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
from h64 import name64
def load(n):
    p = os.path.join(HERE, n)
    if not os.path.isfile(p): return {}
    with open(p, encoding='utf-8') as f: return json.load(f)
def piece(m): return re.sub(r'_[mf]$', '', m) if m.startswith('ws_bag_') else re.sub(r'_(low|back|side|ws\d+)$', '', m)
def wanted():
    """{entry name: (piece, {file of the game: its sha256})}"""
    J = load('bags.json'); out = {}; shell = {s['archive']: s['sha256'] for s in J.get('shell', [])}
    for k, r in J.get('bags', {}).items():
        src = {r['archive']: r['sha256'], **shell}
        for w in r['bodies']: out.update({'%016x' % name64(f'ws_bag_{k}_{w}' + s['suffix']): (f'ws_bag_{k}', src) for s in J['shell']})
    for part in ('hats', 'boots'):
        for n, r in load(part + '.json').get(part, {}).items(): out.update({'%016x' % name64(n + s): (piece(n), {f['archive']: f['sha256']}) for s, f in r['files'].items()})
    return out
def look(vicerpf, exe, game, data):
    W = wanted(); run = lambda *a: subprocess.run([vicerpf, a[0], '--exe', exe, a[1]], capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    r = run('ls', f"{data}/{name64('data/ws_npc_bags'):016x}.rpf"); there = {l.strip().rsplit('/', 1)[-1].split('.')[0] for l in r.stdout.decode('utf-8', 'replace').splitlines()} if r.returncode == 0 else set()
    gone = {}; seen = {}
    for h, (p, src) in W.items():
        if h not in there: gone.setdefault(p, {}).update(src)
    def other(a, sha):      # True: the game has another file there, or none. A tool that does not run is no answer: then it is our fault, not the game's
        if a not in seen:
            r = run('cat', f'{game}/{a}'); seen[a] = hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else 'none' if b' is not in ' in r.stderr else sha
        return seen[a] != sha
    N = load('model_names.json'); name = lambda p: ', '.join(N.get(p, [p])); theirs = [p for p, src in gone.items() if any(other(a, s) for a, s in src.items())]
    return len(W), sum(h not in there for h in W), sorted(name(p) for p in theirs), sorted(name(p) for p in gone if p not in theirs)
