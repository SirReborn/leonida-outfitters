"""tilecheck.py: every piece of every outfit on our pages must have a tile of its own on the same page.

    python -I tilecheck.py <shop.zmt> <price.zmt> <exceptions.tsv> <shop type hex> [<shop type hex> ...]

Members = the Bundles record of each outfit key listed in a grid of the page. exceptions.tsv: "<id> <page type> <reason>", tab
separated, '#' = comment; an exception that is not needed any more is reported too, and is no fault. Last line: TILES OK / TILES MISSING."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from storewrite import Shop
from pricewrite import Price, M_BUNDLES
from psinedit import arr
from psin import u32
s = Shop(open(sys.argv[1], 'rb').read()); pr = Price(open(sys.argv[2], 'rb').read()); p = pr.p; bi = pr.map(M_BUNDLES)[0]
ok = {}
for l in open(sys.argv[3], encoding='utf-8'):
    if l.strip() and l[0] != '#': f = l.rstrip('\n').split('\t'); assert len(f) == 3 and f[2]; ok[int(f[0], 16), int(f[1], 16)] = f[2]
missing, used, n_out, n_mem = {}, set(), 0, 0
for t in (int(x, 16) for x in sys.argv[4:]):
    tiles = {e for n in s.nodes(t) for e in s.entries(n[0], n[1])}
    for k in sorted(tiles):
        hit = pr.find(M_BUNDLES, k)[1]
        if hit is None: continue
        r, n, _ = arr(p.bdata[bi][hit:hit + 64], 0x20)
        if not n: continue
        b, o = p.ref(r); mem = [u32(p.bdata[b], o + 48 * i) for i in range(n)]
        if mem == [k]: continue       # a single piece's own bundle
        n_out += 1; n_mem += n
        for m in mem:
            if m in tiles: continue
            if (m, t) in ok: used.add((m, t))
            else: missing.setdefault((m, t), []).append(k)
for (m, t), ks in sorted(missing.items()): print(f'{m:08X} has no tile on page {t:08X}: worn by {len(ks)} outfits, e.g. {ks[0]:08X}')
for m, t in sorted(set(ok) - used): print(f'exception not needed: {m:08X} on {t:08X}')
print(f'{n_out} outfits, {n_mem} members, {len(used)} exceptions used, {len(missing)} without a tile')
print('TILES OK' if n_out and not missing else 'TILES MISSING')      # an exception that is not needed is only told: the game's own clothes can bring the tile
