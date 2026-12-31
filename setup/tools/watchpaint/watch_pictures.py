r"""Leonida Outfitters: the pictures of our two watches, Crowex Octane 'Gator' and B&G Ark Royal Quantum 'Apex', painted on the player's PC while the pack is built. Nothing of the game is shipped.

    python -I watch_pictures.py make <game folder> <game exe> <vicerpf.exe> <work folder> <out.ttpf>      six pictures, one small store
    python -I watch_pictures.py join <our ped store.ttpf> <the small store.ttpf> <out.ttpf>               both in one
    python -I watch_pictures.py part gator|apex <work folder>                                             one watch (used by make)

The game's own pictures are read by vicerpf, checked by their sum (another picture = nothing is made), painted (watch_paint.py, quantum_paint.py) and packed by vicerpf into places
of the SAME kind in a copy of the game's small ped store; then only ours are taken out. Kinds as on the game's own worn watches: colour BC7 sRGB, relief BC5, shine BC1."""
import os, shutil, struct, subprocess, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'psinw'), os.path.join(HERE, '..', 'npcbags')]
import ttpfbig
from h64 import name64
SMALL = 'pack/core_restofworld/data/ttdb/peds/ttdb_peds.ttpf'
SOURCE = {      # our word: (store, picture in it, sum of its points)
    'midas_d': ('data/ttdb/peds/ttdb_peds_3_3.ttpf', 'b16d0b793cc4b4eb', 0x22a72a41), 'midas_n': ('data/ttdb/peds/ttdb_peds_2_3.ttpf', '218f9239afebe36e', 0xdb7668a0),
    'midas_s': ('data/ttdb/peds/ttdb_peds_3_3.ttpf', '8d08af02e548178b', 0x4015308d), 'kal_d': ('data/ttdb/peds/ttdb_peds_2_3.ttpf', 'ef0cd011394342d2', 0xbfc702f4),
    'quantum_d': ('data/ttdb/peds/ttdb_peds_0_3.ttpf', 'd7651992cd9f035c', 0x7f1cc72d), 'quantum_n': ('data/ttdb/peds/ttdb_peds_2_3.ttpf', '29b47f2b0468f07a', 0x1829f4f0),
    'quantum_s': ('data/ttdb/peds/ttdb_peds_3_3.ttpf', 'ec5f1c9a3c30e67f', 0x872c1102)}
COLOUR, RELIEF, TALL, SHINE = (0x60ffc3ff, 0x200313), (0x603fc0ff, 0x2200299), (0x50ffc1ff, 0x220029b), (0x507fc1ff, 0x320023b)      # kinds of places: 1024 BC7, 256 BC5, 512 x 1024 BC5, 512 BC1
OURS = {'ws_watch_octane_gator': ('gator', COLOUR, RELIEF), 'ws_watch_quantum_apex': ('apex', COLOUR, TALL)}      # colour, relief; shine is the same kind for both
def read(p, want=None):
    "as ttpfbig.read, for a ped store: there a descriptor has bits in its third and fourth number. {name: (d0, d1, d2 high, d3, chunks)}"
    f, vs, w, ver, ex, D, N, _ = ttpfbig.head(p); vp = [(x >> 30) & 0x3fffff for x in w]; starts = sorted({d[2] & 0x1fffff for d in D}) + [vp[-1]]; nxt = dict(zip(starts, starts[1:])); at = {}
    for i in range(1, len(w) - 1): at.setdefault(vp[i], i)
    out = {}
    for d, h in zip(D, N):
        if want and h not in want: continue
        a = d[2] & 0x1fffff; i = at[a]; C = []
        while i < len(w) - 1 and vp[i] < nxt[a]: o = (w[i] & 0xffffff) << 8; e = (w[i + 1] & 0xffffff) << 8; f.seek(o); C.append(((w[i] >> 26) & 15, vp[i + 1] - vp[i], f.read(e - o)[:e - o - (w[i] >> 52)])); i += 1
        out[h] = (d[0], d[1], d[2] & ~0x1fffff, d[3], C)
    f.close(); return out
def write(path, T):
    ttpfbig.write(path, [(h, t[0], t[1], t[4]) for h, t in T.items()])
    with open(path, 'rb') as f: b = bytearray(f.read())
    at = (struct.unpack_from('<Q', b, 0x10)[0] & 0xffffff) << 8
    for i, h in enumerate(sorted(T)): o = at + 16 + 16 * i; d2, d3 = struct.unpack_from('<2I', b, o + 8); assert d2 >> 21 == 0 and d3 == 0; struct.pack_into('<2I', b, o + 8, d2 | T[h][2], T[h][3])
    with open(path, 'wb') as f: f.write(b)
    assert read(path) == T, 'reads back otherwise'
def total(w, h, C): return zlib.crc32(b''.join(bytes(c) for c in C[:3]), w << 16 | h)      # red, green, blue: a picture without transparency is read with and without it
def part(which, work):
    from watch_paint import read as png, write as save
    P = lambda k: png(os.path.join(work, 'read', k + '.png')); put = lambda n, *p: save(os.path.join(work, 'painted', n + '.png'), *p)
    if which == 'gator':
        import watch_paint as W
        put('ws_watch_octane_gator', *W.paint(P('midas_d'), P('kal_d'), 'f1', True, True, False, 'o')); put('ws_watch_octane_gator_relief', *W.clean(P('midas_n'))); put('ws_watch_octane_gator_shine', *W.shine(P('midas_s'), W.paint.ink))
    else:
        import quantum_paint as Q
        for n, p in zip(('', '_relief', '_shine'), Q.paint(P('quantum_d'), P('quantum_n'), P('quantum_s'), ['hide', 'lo', 'marble'])): put('ws_watch_quantum_apex' + n, *p)
def make(game, exe, vicerpf, work, dst):
    from watch_paint import read as png
    shutil.rmtree(work, ignore_errors=True)
    for d in ('read', 'painted'): os.makedirs(os.path.join(work, d))
    def run(*a):
        r = subprocess.run([vicerpf, *a], capture_output=True, text=True, errors='replace')
        if r.returncode: sys.exit(f'vicerpf {a[0]}: ' + (r.stdout + r.stderr)[-400:])
    job = {k: subprocess.Popen([vicerpf, 'convert', '--exe', exe, '-o', os.path.join(work, 'got', k), f'{game}/{s}/{t}'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for k, (s, t, _) in SOURCE.items()}
    for k, p in job.items():
        s, t, c = SOURCE[k]; f = [os.path.join(d, x) for d, _, fs in os.walk(os.path.join(work, 'got', k)) for x in fs if x.lower() == t + '.png'] if p.wait() == 0 else []
        if not f: sys.exit(f'{s}/{t} could not be read')
        n = total(*png(f[0]))
        if c != n: sys.exit(f'{s}/{t} is another picture than the known one ({n:08x})') if c is not None else print(f'sum {k} 0x{n:08x}')
        shutil.move(f[0], os.path.join(work, 'read', k + '.png'))
    job = [subprocess.Popen([sys.executable, '-I', '-X', 'utf8', '-B', os.path.abspath(__file__), 'part', w, work], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace') for w in ('gator', 'apex')]
    said = [p.communicate()[0] for p in job]
    if any(p.returncode for p in job): sys.exit('painting: ' + ' '.join(t[-400:] for t in said))
    src = os.path.join(game, *SMALL.split('/')); small = read(src); rel = 'pack/t/ttdb_peds.ttpf'; use = {}
    for n, (_, c, r) in OURS.items():
        for x, kind in (('', c), ('_relief', r), ('_shine', SHINE)):
            free = [h for h in sorted(small) if small[h][:2] == kind and h not in use]
            if not free: sys.exit('no place of the right kind in the small store')
            use[free[0]] = n + x
    os.makedirs(os.path.join(work, 'src', *rel.split('/'))); os.makedirs(os.path.join(work, 'game', 'pack', 't')); shutil.copyfile(src, os.path.join(work, 'game', *rel.split('/')))
    for h, n in use.items(): shutil.copyfile(os.path.join(work, 'painted', n + '.png'), os.path.join(work, 'src', *rel.split('/'), f'{h:016x}.png'))
    run('mod', 'pack', '--exe', exe, '-o', os.path.join(work, 'packed'), os.path.join(work, 'game'), os.path.join(work, 'src')); got = read(os.path.join(work, 'packed', *rel.split('/')), set(use)); T = {}
    for h, n in use.items():
        t = got[h]; assert t[:4] == small[h][:4] and t[4] != small[h][4], n + ': not packed as its place'
        T[name64(n)] = (t[0], t[1] | 8, *t[2:]) if t[:2] == COLOUR else t      # the same blocks marked sRGB (99), as every colour picture of the game's watches; without it they show pale
    write(dst, T); print(f'{len(T)} pictures of our own watches, {os.path.getsize(dst)} bytes')
def join(a, b, dst):
    x, y = read(a), read(b); assert not set(x) & set(y), 'a picture is in both stores'
    write(dst, {**x, **y}); print(f'{len(x)} + {len(y)} pictures')
if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 6 and a[0] == 'make': make(*a[1:])
    elif len(a) == 4 and a[0] == 'join': join(*a[1:])
    elif len(a) == 3 and a[0] == 'part': part(*a[1:])
    else: sys.exit(__doc__)
