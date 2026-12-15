"""limits.py (outfits-native-1): every count a pack build can run out of, for one set of built files.

    python -I limits.py <dir with shop.zmt price.zmt catalog.zmt awards.zmt unlocks.zmt kit.zmt names.zldbmt menu.zldbmt added.txt> [label]

Counts with a u16 field (65,535 at most; the game's arrays and maps are {ref, u16 count, u16 capacity}):
catalog items / properties, price Bundles / BundleAcquireCosts / BundlesUI pairs, award E3A29974's unlock list, the
unlock index, every shop tree's default stock pairs and the largest node entry list. Other sizes reported as they are
(kit bundle section, text labels + hash-map groups, file sizes, add list lines). Exits 1 when a u16 count is over.
"""
import collections, os, sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))  # ws-setup: relative
from psin import Psin, u16, u32, u64
from pricewrite import Price, M_BUNDLES, M_BAC
from storewrite import Shop, R_TPL, R_DEF
from psinedit import arr
from textwrite import Table
import kitbundlewrite as KB
from catwrite import Writer, ITEM_MAP, PROP_MAP

D = sys.argv[1]
rd = lambda n: open(os.path.join(D, n), 'rb').read()
rows, over = [], []


def row(what, n, limit=0xFFFF):
    rows.append((what, n, limit))
    if limit and n > limit: over.append(what)


w = Writer(rd('catalog.zmt'))
row('catalog_sp items', len(w.pairs(ITEM_MAP)))
row('catalog_sp properties', len(w.pairs(PROP_MAP)))
pr = Price(rd('price.zmt'))
row('price Bundles pairs', pr.map(M_BUNDLES)[2])
row('price BundleAcquireCosts pairs', pr.map(M_BAC)[2])
row('price BundlesUI pairs', pr.map(0xD0)[2])
q = Psin(rd('awards.zmt'))
hits = [(bi, o) for bi, (t, _) in enumerate(q.blocks) if t == 0x100 for o in range(0, len(q.bdata[bi]), 112)
        if u32(q.bdata[bi], o) == 0xE3A29974]
ab, ao = q.bdata[hits[0][0]], hits[0][1] + 0x30
row('award E3A29974 unlock list', u16(ab, ao + 8))
_u = Psin(rd('unlocks.zmt')); _b = next(i for i, (t_, _) in enumerate(_u.blocks) if t_ == 0x4A)
n_unlock = len({u32(_u.bdata[_b], i * 4) for i in range(len(_u.bdata[_b]) // 4)})   # = genrecords.unlock_ids
row('unlock index (catalog_unlocks_sp)', n_unlock)
# RUNTIME pools (pack-round-5, missing-tiles.md): the unlock flag pool 0xF83AF4A4 must be LARGER than the unlock index
# (0x2B24F80 silently creates no entry past it: the store hides those tiles); the CClothingItem pool 0x4FB9004E is
# reported. Needs gameconfig.zmt in the same dir (the gameconfig that ships with this pack); without it: FAIL.
pool_fail = []
if os.path.exists(os.path.join(D, 'gameconfig.zmt')):
    from poolwrite import GameConfig
    gc = GameConfig(rd('gameconfig.zmt'))
    def pool(h):
        v = [e[1] for c in gc.sets for e in c['entries'] if e[0] == h]
        return v[0] if len(v) == 1 else v
    up, cp = pool(0xF83AF4A4), pool(0x4FB9004E)
    rows.append((f'RUNTIME unlock flag pool 0xF83AF4A4 (gameconfig) vs unlock index {n_unlock:,}', up, 0))
    rows.append(('RUNTIME CClothingItem pool 0x4FB9004E (gameconfig)', cp, 0))
    if not isinstance(up, int) or n_unlock >= up:
        pool_fail.append(f'unlock index {n_unlock:,} is not below the unlock flag pool {up}')
else:
    pool_fail.append('no gameconfig.zmt given: unlock index not checked against the unlock flag pool')
s = Shop(rd('shop.zmt'))
for bi, o in s.records(R_DEF, 24):
    t = u32(s.p.bdata[bi], o)
    if t in (0x584369CB, 0xD1F7F979, 0xC5EC48EB, 0x424C6125):
        row(f'shop {t:08X} default stock pairs', arr(s.p.bdata[bi], o + 8)[1])
        big = max(((arr(s.p.bdata[nb], no + 0x28)[1], k) for nb, no, k, _ in s.nodes(t)), default=(0, 0))
        row(f'shop {t:08X} largest node entry list ({big[1]:08X})', big[0])
row('shop templates', len(s.records(R_TPL, 40)))
k = Psin(rd('kit.zmt'))
row('kit file bundle section 0 (u32 count)', len(KB.bundles(k, 0)), 0)
for nm in ('names.zldbmt', 'menu.zldbmt'):
    t = Table(rd(nm))
    row(f'{nm} labels (u32 count; hash-map groups {t.groups})', len(t.labels), 0)
for nm in ('shop.zmt', 'price.zmt', 'catalog.zmt', 'awards.zmt', 'unlocks.zmt', 'kit.zmt', 'names.zldbmt'):
    row(f'{nm} bytes', len(rd(nm)), 0)
row('add list lines', len(open(os.path.join(D, 'added.txt'), encoding='utf-8').read().splitlines()), 0)
print(f'limits {sys.argv[2] if len(sys.argv) > 2 else D}')
for what, n, lim in rows:
    print(f'  {what:60s} {n:>12,}' + (f'  of {lim:,} ({100 * n / lim:.0f} %)' if lim else ''))
print('OVER: ' + ', '.join(over) if over else 'all u16 counts under 65,535')
print('POOL FAIL: ' + '; '.join(pool_fail) if pool_fail else f'unlock index {n_unlock:,} < unlock flag pool {up:,} (headroom {up - n_unlock:,}): OK')
sys.exit(1 if over or pool_fail else 0)
