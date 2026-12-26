"""salonplaces.py: every salon kind with a class and slot of its own goes through every place a kind needs to be sold, worn and kept.

    python -I salonplaces.py <recipe\\salon> <catalog> <shop> <price> <awards> <unlocks> [--plugin=<WardrobeStudio.asi>]     exit 1 = a place is missing

Why: 2026-12-25 body hair and contacts could be looked at and not bought, and nothing here said so. Places, per kind of salonslots.py:
class, pathset, path, slot offered by the wardrobe; per piece: class and slots, a cost, the unlock records, and for a piece on a tile its store.
A class that still fits DA736954 (chest hair) is always drawn as owned by the page's own script (func_5E6FE0): Select does nothing on such a tile.
Only the plugin can put that right (viewfix.cpp), so a kind may fit it only when it is named in SOLD_BY_PLUGIN.
--plugin: the plugin has the same class, slot and old slot in its list (salonslots.inc), and the script change for SOLD_BY_PLUGIN: the one for every
salon (since 2026-12-25). The change before it was on in our own salon only, and the game's salons of the Immersive versions could not sell them."""
import collections, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import salonslots as S
from psin import Psin, u16, u32, u64
from psinedit import arr
from salonslots import X, joaat

SOLD_BY_PLUGIN = {'body', 'armpit', 'leg'}      # viewfix.cpp keepOwned
PLUGIN_PATCH = bytes.fromhex('D7326E01D9855EB1B3854E4056C16919AADD0B8982FD5714A0C420A639563BB1B385F46CA0C11ACD6FF26919E0')      # viewfix.cpp kOwnedOurs
OUR_SALON_ONLY = bytes((0x20, 0xA6, 0x7C, 0xD0, 0x43, 0x6F, 0xF2, 0x56))
PRICES, COSTS = 0x063FA3F2, 0x68DB4C30
ALWAYS_OWNED = S.HAIR_SLOT


def words(path): d = open(path, 'rb').read(); return set(struct.unpack(f'<{len(d) // 4}I', d[:len(d) // 4 * 4]))


def with_cost(path):
    "pieces with at least one cost"
    p = Psin(open(path, 'rb').read()); T = p.structs; out = set()
    for t, (z, M) in T.items():
        v = next((m for m in M if m.name == PRICES and m.ty == 5 and m.extra in T), None); f = v and next((m for m in T[v.extra][1] if m.name == COSTS), None)
        if not f: continue
        for bi, b in enumerate(p.blocks):
            if b[0] == t: d = p.bdata[bi]; out |= {u32(d, i * z) for i in range(len(d) // z) if u16(d, i * z + v.off + f.off + 8)}
    return out


def main(folder, cat, shop, price, awards, unlocks, plugin=None):
    from salonwrite import stock_rows
    from storewrite import Shop
    w = S.Cat(open(cat, 'rb').read()); K = S.kinds(True); piece = S.pieces(os.path.join(folder, 'slots.tsv')); bad = []
    no = lambda what, L: bad.append(f'{what}: {len(L)}, {" ".join(list(map(str, L))[:6])}') if L else None
    offers = {u32(r, 0) for r in w.rows(w.cls[S.WARDROBE], 24, 12)}; PS, PA, I = w.pairs((None, S.PATHSETS)), w.pairs((None, S.PATHS)), w.pairs(S.ITEM_MAP)
    fc, fn, fp, fa = w.field(S.ITEM_MAP, S.F_CLASS), w.field(S.ITEM_MAP, S.F_COUNTS), w.field((None, S.PATHSETS), S.F_PATHS), w.field((None, S.PATHS), S.F_PATH)
    uses = collections.defaultdict(set)
    for c, r in w.cls.items():
        for x in w.rows(r, 40, 4): uses[u32(x, 0)].add(c)
    cost, aw, un = with_cost(price), words(awards), words(unlocks)
    sh = Shop(open(shop, 'rb').read()); p = sh.p; tiles, stores = collections.defaultdict(set), {}
    for st, t, _, _ in stock_rows(folder):
        stores[st] = t, set(sh.pairs(*sh.stock_record(t, st)[:2])) | set(sh.pairs(*sh.stock_record(t, 'default')[:2]))
        for b, o, k, _ in sh.nodes(t):
            r, n, _ = arr(p.bdata[b], o + 0x28)
            if n: x = p.ref(r); tiles[st] |= {(i, k) for i in (u32(p.bdata[x[0]], x[1] + 24 * j) for j in range(n)) if i in piece}
    asi = open(plugin, 'rb').read() if plugin else None
    for k, (oc, os_, _, ns, _) in K.items():
        c = S.name('class', k); mine = [i for i, q in piece.items() if q == k]; fit = [ns] + ([] if k in S.FRESH else [os_])
        if c not in w.cls: bad.append(f'{k}: no class {X(c)}'); continue
        r = w.cls[c]; ps = [u32(x, 4) for x in w.rows(r, 8, 8)]; way = [u32(x, 0) for q in ps if q in PS for x in w.rows(PS[q], fp, 4)]
        if [u32(x, 0) for x in w.rows(r, 40, 4)] != fit: bad.append(f'{k}: the class fits other slots')
        if [u32(w.rows(PA[q], fa, 8)[-1], 4) if q in PA else 0 for q in way] != fit: bad.append(f'{k}: the paths do not lead to its slots')
        if ns not in offers: bad.append(f'{k}: the wardrobe does not offer slot {X(ns)}')
        if uses[ns] != {c}: bad.append(f'{k}: slot {X(ns)} is used by another class too')
        no(f'{k}: no item record', [X(i) for i in mine if i not in I]); mine = [i for i in mine if i in I]
        no(f'{k}: item with another class or slot', [X(i) for i in mine if u32(I[i], fc) != c or [u32(x, 8) for x in w.rows(I[i], fn, 16)] != fit])
        no(f'{k}: no cost', [X(i) for i in mine if i not in cost]); no(f'{k}: no unlock record', [X(i) for i in mine if i not in aw or i not in un])
        if ALWAYS_OWNED in fit and k not in SOLD_BY_PLUGIN: bad.append(f'{k}: fits {X(ALWAYS_OWNED)}: the page draws it as owned, it cannot be bought')
        for st, (t, have) in stores.items(): no(f'{k}: on a tile, not in store {X(st)}', [X(i) for i, n in tiles[st] if piece[i] == k and (i, n) not in have])
        n = sum(len({i for i, _ in tiles[st] if piece[i] == k}) for st in stores)
        if not n: bad.append(f'{k}: on no tile of our stores')
        if asi and struct.pack('<III', c, ns, 0 if k in S.FRESH else os_) not in asi: bad.append(f'{k}: the plugin does not know class {X(c)} with slot {X(ns)}')
        print(f'{k:15s} class {X(c)} slot {X(ns)}: {len(mine)} pieces, on {n} tiles')
    if asi and PLUGIN_PATCH not in asi: bad.append(('the plugin sells tiles that are always drawn as owned in our own salon only, not in the game\'s: ' if OUR_SALON_ONLY in asi else
                                                    'the plugin has no change for tiles that are always drawn as owned: ') + ', '.join(sorted(SOLD_BY_PLUGIN)))
    if bad: print('\n'.join(bad)); print('PLACES BAD'); return 1
    print('PLACES OK'); return 0


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; plug = next((x[9:] for x in sys.argv[1:] if x.startswith('--plugin=')), None)
    if len(a) != 6: sys.exit(__doc__)
    sys.exit(main(*a, plug))
