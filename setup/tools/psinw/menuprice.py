"""menuprice: a price for what our own pages sell and no store does (Immersive with the pause menu pages).

    python -I menuprice.py build <dir> <the game's price.zmt> <catalog.zmt> <outfits.tsv> <out dir>    dir: shop.zmt, price.zmt, added.txt (the last step of the stores)
    python -I menuprice.py check <dir> <the game's price.zmt> <catalog.zmt> <outfits.tsv> <out dir>    exit 1 = something is wrong

A piece that has a store price keeps it. What the game itself gives away stays free. The rest, by the first rule that finds 3 prices:
  piece, style, tattoo   the middle price of its own list, then of its kind (catalog), then of the sections above it
  outfit                 90 % of what its pieces cost one by one, down to a full $5
Our two price modifiers (free in our own page stores: the game's styles, taking a tattoo off) get rate 1: the page asks what a salon asks.
Every piece that gets a price also gets the mark g in the add list: the plugin never gives it away."""
import collections, os, statistics, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from psin import u16, u32, u64
from psinedit import append, arr, last_block, set_arr
from pricewrite import Price, COST_FREE, COST_SHOP_DEFAULT, M_BAC, M_PM, COSTS_AT, T_COST
from storewrite import Shop
from catwrite_v2 import WriterV2, ITEM_MAP

PAGES = (0xC5EC48EB, 0x424C6125, 0x50D3744E, 0x1546FB62, 0x5552F91C, 0x3C360116)      # clothes, salon, tattoo parlor: Jason, Lucia
OUR_MODIFIERS = (0xD7F758F0, 0x1766D9DD)
ENOUGH, SHARE, STEP = 3, 0.9, 5


def rd(*p):
    with open(os.path.join(*p), 'rb') as f: return f.read()


def outfits(p):
    out = {}
    for l in open(p, encoding='utf-8'):
        r = l.rstrip('\n').split('\t')
        if l[0] != '#' and len(r) > 1 and r[1] != '-': out[int(r[0], 16)] = [int(x, 16) for x in r[1].split(',')]
    return out


class Costs:
    def __init__(s, raw): s.q = Price(raw); s.bi = s.q.map(M_BAC)[0]
    def of(s, i):
        h = s.q.find(M_BAC, i)[1]
        return None if h is None else [(c[2], c[5]) for c in s.q.costs_of(s.bi, h)]
    def usd(s, i): return next((c[1][0][1] for c in s.of(i) or () if c[0] == COST_SHOP_DEFAULT and c[1]), None)
    def rates(s):
        bi, off, n, sz = s.q.map(M_PM); b = s.q.p.bdata[bi]; out = {}
        for i in range(n):
            r, k, _ = arr(b, off + i * sz + 0x30)
            if k: x = s.q.p.ref(r); out[u32(b, off + i * sz)] = [(x[0], x[1] + 8 * j + 4, struct.unpack_from('<f', s.q.p.bdata[x[0]], x[1] + 8 * j + 4)[0]) for j in range(k)]
        return out


def kinds(raw):
    """{item: its kind in the catalog}"""
    w = WriterV2(raw); p = w.p; m = next(m for m in p.structs[w.map_info(ITEM_MAP)[3]][1] if m.name == 0x063FA3F2)
    at = m.off + next(x.off for x in p.structs[m.extra][1] if x.name == 0x7A5C560D)
    return {k: u32(raw_, at) for k, raw_ in w.pairs(ITEM_MAP).items()}


def not_ours(out_tsv):
    "the game's own clothes the page lists as well (shop/game_page.tsv): they have the game's price and no say in the middle prices of ours"
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(out_tsv))), 'shop', 'game_page.tsv')
    return {int(l.split()[0], 16) for l in open(p, encoding='utf-8') if l.strip() and l[0] != '#'} if os.path.isfile(p) else set()


def places(s, but=()): return [(t, tuple(path), i) for t in PAGES for b, o, _, path in s.nodes(t) for i in s.entries(b, o) if i not in but]


def _own_looks(out_tsv):
    "the characters' own looks (30-salons/own.tsv) stay free"
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(out_tsv))), 'immersive', '30-salons', 'own.tsv')
    return {int(l.split('\t')[2], 16) for l in open(p, encoding='utf-8').read().split('\n')[1:] if l} if os.path.isfile(p) else set()


def own_looks(out_tsv):
    "those and the pieces of free_page_only.tsv marked free"
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(out_tsv))), 'immersive', '30-salons', 'free_page_only.tsv')
    return _own_looks(out_tsv) | ({int(l.split()[1], 16) for l in open(p, encoding='utf-8') if l.split()[2:] == ['free']} if os.path.isfile(p) else set())


def todo(c, native, P, out_tsv): return {i for _, _, i in P if c.of(i) == [(COST_FREE, [])] and native.of(i) is None} - own_looks(out_tsv)


def plan(src, native, cat, out_tsv):
    """{item: (dollars, rule)} of everything on our pages that is still free and not a gift of the game"""
    c, n, P, K, O = Costs(rd(src, 'price.zmt')), Costs(rd(native)), places(Shop(rd(src, 'shop.zmt')), not_ours(out_tsv)), kinds(rd(cat)), outfits(out_tsv)
    want = todo(c, n, P, out_tsv); have = {}
    for _, _, i in P:
        if i not in O and i not in have and c.usd(i): have[i] = c.usd(i)
    group = collections.defaultdict(set)
    for t, path, i in P:
        if i not in have: continue
        group['kind', K.get(i)].add(i)
        for k in range(1, len(path) + 1): group[t, path[:k]].add(i)
    where = collections.defaultdict(list)
    for t, path, i in P: where[i].append((t, path))
    # pieces an outfit wears and no list shows count too: the outfit must not be the cheap way to them
    loose = {x for o in O if o in want for x in O[o]} - set(where)
    res = {}
    def middle(keys): 
        v = [have[i] for k in keys for i in group.get(k, ())]
        return int(statistics.median(v)) if len(v) >= ENOUGH else 0
    for i in sorted((want - set(O)) | {x for x in loose if c.of(x) == [(COST_FREE, [])] and n.of(x) is None}):
        W = where[i]; deep = max((len(p) for _, p in W), default=0)
        steps = [('list', [(t, p) for t, p in W]), ('kind', [('kind', K.get(i))])] + [('section', [(t, p[:k]) for t, p in W]) for k in range(deep - 1, 0, -1)]
        usd, rule = next(((middle(k), r) for r, k in steps if middle(k)), (0, ''))
        if not usd: usd, rule = int(statistics.median(have.values())), 'all'
        res[i] = (usd, rule)
    kept = os.path.join(os.path.dirname(os.path.abspath(out_tsv)), 'menu_prices_kept.tsv')      # middle prices that stay when looks leave the lists around them
    pinned = {}
    for l in open(kept, encoding='utf-8') if os.path.isfile(kept) else ():
        r = l.rstrip('\n').split('\t')
        if l[0] != '#' and int(r[0], 16) in res: res[int(r[0], 16)] = (int(r[1]), 'kept')
        if l[0] != '#' and int(r[0], 16) in O: pinned[int(r[0], 16)] = int(r[1])
    for o in sorted(want & set(O)):
        total = sum(res[x][0] if x in res else c.usd(x) or 0 for x in O[o])
        res[o] = (max(STEP, int(total * SHARE / STEP) * STEP), 'outfit') if total else (int(statistics.median(have.values())), 'all')
        if o in pinned and pinned[o] <= total: res[o] = (pinned[o], 'outfit')      # an outfit whose watch changed keeps its price
    return res


def build(src, native, cat, out_tsv, out):
    os.makedirs(out, exist_ok=True); res = plan(src, native, cat, out_tsv); c = Costs(rd(src, 'price.zmt')); q, bi = c.q, c.bi
    for i, (usd, _) in res.items():
        hit = q.find(M_BAC, i)[1]; cb = last_block(q.p, T_COST)
        set_arr(q.p, q.p.bdata[bi], hit + COSTS_AT, cb, append(q.p, cb, q.new_cost(COST_SHOP_DEFAULT, usd)), 1)
    rates = c.rates()
    for m in OUR_MODIFIERS:
        for b, o, _ in rates[m]: struct.pack_into('<f', q.p.bdata[b], o, 1.0)
    with open(os.path.join(out, 'price.zmt'), 'wb') as f: f.write(q.p.build())
    ls = rd(src, 'added.txt').decode('ascii').split('\n'); n = 0; mine = {f'{i:08X}' for i in res}
    for k, l in enumerate(ls):
        f = l.split()
        if f and f[0].upper() in mine and f[-1] != 'g': ls[k] = l.rstrip('\r') + ' g' + ('\r' if l.endswith('\r') else ''); n += 1
    with open(os.path.join(out, 'added.txt'), 'wb') as f: f.write('\n'.join(ls).encode('ascii'))
    with open(os.path.join(out, 'menuprice.tsv'), 'w', encoding='utf-8', newline='\n') as f: f.write('item\tprice\trule\n'); f.writelines(f'{i:08X}\t{u}\t{r}\n' for i, (u, r) in res.items())
    r = collections.Counter(x[1] for x in res.values()); print(f'{len(res)} prices for what no store sells ({r["outfit"]} outfits, {len(res) - r["outfit"]} pieces and styles), {n} marks g')


def check(src, native, cat, out_tsv, out):
    bad = 0
    def ok(what, cond, x=''):
        nonlocal bad; bad += not cond; print('ok  ' if cond else 'BAD ', what, x)
    res = plan(src, native, cat, out_tsv); a, b, n = Costs(rd(src, 'price.zmt')), Costs(rd(out, 'price.zmt')), Costs(rd(native)); P = places(Shop(rd(src, 'shop.zmt')), not_ours(out_tsv)); O = outfits(out_tsv)
    left = todo(b, n, P, out_tsv); ok('nothing of ours is free on our pages, but the characters\' own looks', not left, [f'{i:08X}' for i in sorted(left)[:5]])
    key = lambda l: tuple(l.split('\t')[:2]); la, lb = ({key(l): l for l in Price(rd(d, 'price.zmt')).dump()} for d in (src, out))
    diff = {k for k in la.keys() | lb.keys() if la.get(k) != lb.get(k)}; name = next(k[0] for k in la if k[0].startswith('BundleAcquireCosts'))
    own = {k for k in diff if k[0] == name}
    ok('the characters\' own looks are free', all([x[0] for x in b.of(i)] == [COST_FREE] for i in own_looks(out_tsv)), len(own_looks(out_tsv)))
    ok('only these prices changed', own == {(name, f'{i:08X}') for i in res}, (len(own), len(res)))
    ok('each has one cash cost', all([x[0] for x in b.of(i)] == [COST_SHOP_DEFAULT] and b.usd(i) == u > 0 for i, (u, _) in res.items()))
    ra, rb = a.rates(), b.rates()
    ok('our two modifiers at rate 1, the others the same', all(x[2] == 1.0 for m in OUR_MODIFIERS for x in rb[m]) and {k: [x[2] for x in v] for k, v in ra.items() if k not in OUR_MODIFIERS} == {k: [x[2] for x in v] for k, v in rb.items() if k not in OUR_MODIFIERS})
    ok('nothing else in the file changed', all(k in own or k[1] in {f'{m:08X}' for m in OUR_MODIFIERS} for k in diff), [k for k in diff if k not in own][:4])
    sums = [(o, b.usd(o), sum(b.usd(x) or 0 for x in O[o])) for o in O if o in res]
    ok('no outfit costs more than its pieces', all(u <= max(t, STEP) or not t for _, u, t in sums), len(sums))
    marks = {l.split()[0].upper(): l.split()[-1] == 'g' for l in rd(out, 'added.txt').decode('ascii').splitlines() if l.split()}
    give = [i for i, g in marks.items() if not g and b.usd(int(i, 16))]
    ok('no piece with a price is given away by the plugin', not give, give[:5])
    ok('the add list keeps its lines', [l.split()[:3] for l in rd(src, 'added.txt').decode('ascii').splitlines()] == [l.split()[:3] for l in rd(out, 'added.txt').decode('ascii').splitlines()])
    print('MENU PRICES OK' if not bad else f'{bad} BAD'); return 1 if bad else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 6 or a[0] not in ('build', 'check'): sys.exit(__doc__)
    sys.exit({'build': build, 'check': check}[a[0]](*a[1:]) or 0)
