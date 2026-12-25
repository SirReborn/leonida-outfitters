"""salonwrite.py: the salon and tattoo pieces of Wardrobe Studio, put into tables made from the player's own game.

    python -I salonwrite.py lists    <recipe folder> <out folder>                       lists for catwrite, labelset, awardwrite, unlockwrite, pricewrite, textwrite, kitwrite
    python -I salonwrite.py catalog  <recipe folder> <in.zmt> <out.zmt>                 item records (labels: labelset.py afterwards)
    python -I salonwrite.py shop     <recipe folder> <in.zmt> <out.zmt>                 tabs, tiles and our four stores in the game's salon and tattoo pages
    python -I salonwrite.py price    <recipe folder> <in.zmt> <out.zmt>                 rate 0 in our own stores (a game piece costs the same as ever in every other store)
    python -I salonwrite.py swatches <recipe folder> <in.zmt> <out.zmt> <standard tile>  tile pictures and colours
    python -I salonwrite.py addlist  <recipe folder> <in.txt> <out.txt>                 clothing list of the plugin without the pieces that are styles now
    python -I salonwrite.py check    <recipe folder> <catalog> <shop> <price> <swatches> <salon kits> <tattoo kits> <big kits>   reads the finished tables against the recipe

The recipe holds the final state only: ids, template ids, our names, places, colours and camera places. Every record, kit and
drawing comes out of the player's own game files. It must run once on tables without salon pieces."""
import collections, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64
from psinedit import append, arr, last_block, ref_fields, set_arr
from textwrite import key_of

LEFT_OUT = {0x72F90962}                        # not part of the pack; a recipe that names it is refused
KIND = 0xF75ED224                              # the kind of the game's own price modifier that names a shop (475B9DFC)
COSTS = sorted((0xC96FEC6B, 0x039094F0))       # cost_shop_default, cost_fee
H = lambda x: int(x, 16)
X = lambda i: '%08X' % i


def rows(folder, name):
    out = [l.split('\t') for l in open(os.path.join(folder, name), encoding='utf-8').read().split('\n') if l and l[0] != '#']
    for r in out:
        for c in r:
            for w in c.split():
                if len(w) == 8 and w.upper() in {X(i) for i in LEFT_OUT}: raise SystemExit(f'{name}: names a piece that is not part of the pack')
    return out


Item = collections.namedtuple('Item', 'id like state price tile name variant')


def items(folder):
    out = [Item(H(r[0]), H(r[1]), *r[2:7]) for r in rows(folder, 'items.tsv')]
    assert len({i.id for i in out}) == len(out), 'an id twice'
    return out


def lists(folder, to):
    I = items(folder); J = lambda n, d: json.dump(d, open(os.path.join(to, n), 'w', encoding='utf-8'), ensure_ascii=False)
    def put(n, L): open(os.path.join(to, n), 'w', encoding='utf-8', newline='\n').write(''.join(l + '\n' for l in L))
    lab = lambda i, k: f'ws_item_{i.id:08x}_{k}'
    J('salon_records.json', {'name': 'salon', 'items': [{'id': '0x' + X(i.id), 'like': '0x' + X(i.like)} for i in I if i.state == 'new']})
    J('salon_labels.json', {'items': {'0x' + X(i.id): {'name': '0x' + i.name[1:], 'variant': '0x' + i.variant[1:]} if i.name[0] == '@' else
                                      {'name': lab(i, 'name'), 'variant': lab(i, 'variant')} for i in I}})
    t = {lab(i, k): i.name if k == 'name' or not i.variant else i.variant for i in I if i.name[0] != '@' for k in ('name', 'variant')}
    two = {H(r[0]): r[1] for r in rows(folder, 'second_lines.tsv')}; assert set(two) <= {i.id for i in I}      # secondline.py
    J('salon_second.json', {'0x' + X(i): f'ws_item_{i:08x}_second' for i in two}); t.update({f'ws_item_{i:08x}_second': v for i, v in two.items()})
    more = rows(folder, 'texts.tsv')
    t.update({'0x' + k: v for n, k, v in more if n == 'cos'}); J('salon_text.json', t); J('salon_menu.json', {'0x' + k: v for n, k, v in more if n == 'menu'})
    put('salon_prices.tsv', [f'{X(i.id)}\t-\tfree' for i in I if i.price == 'free'])
    cam = rows(folder, 'cameras.tsv'); assert {r[0] for r in cam} <= {'big', 'salon', 'tattoos'}
    for n in ('big', 'salon', 'tattoos'): put(f'salon_cameras_{n}.tsv', [f'{k}\tlist\t{v}' for m, k, v in cam if m == n])
    for n in ('kits_salon.txt', 'kits_tattoos.txt'): put(n, [r[0] for r in rows(folder, n)])
    rows(folder, 'beard_bundles.tsv')
    print(f'{len(I)} pieces, {len(t)} names')


def catalog(folder, src, dst):
    from catwrite_v2 import ITEM_MAP, PROP_MAP, WriterV2
    w = WriterV2(open(src, 'rb').read()); it, props = w.pairs(ITEM_MAP), w.pairs(PROP_MAP); I = items(folder)
    for i in I:
        if (i.id in it) != (i.state == 'restyle'): raise SystemExit(f'{X(i.id)}: the catalog {"has it already" if i.id in it else "has no such record"}')
        if i.state == 'restyle': del it[i.id]; props.pop(i.id, None)       # a clothing record without a place: made again as a style
    w.put_pairs(ITEM_MAP, it); w.put_pairs(PROP_MAP, props)
    n0, n1, rep = w.add([('salon', {'id': i.id, 'like': i.like, 'set': {}}) for i in I])
    if n1 - n0 != len(I) or any('SKIPPED' in x or 'already' in x for x in rep): raise SystemExit('records left out')
    for k in range(len(w.p.blocks)): w.p.blocks[k][1] = len(w.p.bdata[k])
    open(dst, 'wb').write(w.p.build()); print(f'{len(I)} records, {sum(i.state == "restyle" for i in I)} of them were clothing records')


def tree_rows(folder):
    out = collections.OrderedDict()
    for t, k, kind, ent, kids in rows(folder, 'tree.tsv'): out.setdefault(H(t), collections.OrderedDict())[H(k)] = (kind, [] if ent == '-' else ent.split(), [] if kids == '-' else kids.split())
    return out


def stock_rows(folder):
    out = []
    for a, b, c in rows(folder, 'stock.tsv'):
        if a == 'store': out.append((H(b), H(c), set(), set()))
        else: out[-1][2 if a == '+' else 3].add((H(b), H(c)))
    return out


def mirror_rows(folder):
    "the home mirror sells from the default stock of its list: {list: {(piece, node)}}"
    out = {}
    for t, i, k in rows(folder, 'mirror.tsv') if os.path.isfile(os.path.join(folder, 'mirror.tsv')) else (): out.setdefault(H(t), set()).add((H(i), H(k)))
    return out


def whole(words, old): return [y for w in words for y in (old if w == '*' else [H(w)])]


def shop(folder, src, dst):
    from storewrite import ITEM, Shop, T_ENTRY, T_PAIR
    sh = Shop(open(src, 'rb').read()); p = sh.p; T = tree_rows(folder); log = []
    for st, t, _, _ in stock_rows(folder): sh.new_store(st, t, log)
    sh = Shop(p.build()); p = sh.p; B = p.bdata; mine = {}
    NB, EB, RB = last_block(p, 0x89140876), last_block(p, T_ENTRY), last_block(p, 7)
    raw = lambda i: struct.pack('<II16x', i, ITEM)
    for t, R in T.items():
        N = {k: (b, o) for b, o, k, _ in sh.nodes(t)}; old = {}
        for k, (kind, _, _) in R.items():
            if (k in N) != (kind == '='): raise SystemExit(f'{X(t)}: node {X(k)} is {"there already" if k in N else "not there"}')
            if k in N: b, o = N[k]; r, n, _ = arr(B[b], o + 0x28); x = p.ref(r) if n else None; old[k] = {u32(B[x[0]], x[1] + 24 * j): bytes(B[x[0]][x[1] + 24 * j:x[1] + 24 * j + 24]) for j in range(n)} if n else {}
        olds = {}
        for k in old:
            b, o = N[k]; r, n, _ = arr(B[b], o + 0x18); q = []
            if n: x = p.ref(r); q = [u32(B[y[0]], y[1]) for y in (p.ref(u64(B[x[0]], x[1] + 8 * j)) for j in range(n))]
            olds[k] = q
        for k, (kind, _, _) in R.items():
            if k not in N: N[k] = (NB, append(p, NB, struct.pack('<II48x', k, H(kind))))
        got = set(); S = mine[t] = set()
        for k, (_, ent, kids) in R.items():
            b, o = N[k]; have = old.get(k, {}); E = whole(ent, list(have)); K = whole(kids, olds.get(k, []))
            if E != list(have): set_arr(p, B[b], o + 0x28, EB, append(p, EB, b''.join(have.get(i) or raw(i) for i in E)), len(E))
            if K != olds.get(k, []): set_arr(p, B[b], o + 0x18, RB, append(p, RB, b''.join(struct.pack('<Q', p.mkref(*N[c])) for c in K)), len(K))
            S |= {(i, k) for i in E if i not in have}; got |= set(K)
        lost = [k for k in R if R[k][0] != '=' and k not in got]
        if lost: raise SystemExit(f'{X(t)}: node {X(lost[0])} hangs nowhere')
    PB = last_block(p, T_PAIR)
    for st, t, more, less in stock_rows(folder):
        L = sorted((mine[t] - set(sh.pairs(*sh.stock_record(t, 'default')[:2])) - less) | more); b, o, _ = sh.stock_record(t, st)
        assert len(L) <= 65535; set_arr(p, B[b], o, PB, append(p, PB, b''.join(struct.pack('<II', *x) for x in L)), len(L)); log.append(f'store {X(st)}: {len(L)} pieces')
    for t, more in mirror_rows(folder).items():
        b, o, _ = sh.stock_record(t, 'default'); L = sorted(set(sh.pairs(b, o)) | more); assert more <= mine[t]
        set_arr(p, B[b], o, PB, append(p, PB, b''.join(struct.pack('<II', *x) for x in L)), len(L))
    open(dst, 'wb').write(p.build()); print('; '.join(log[-4:]))


# ------------------------------------------------------------------------------------------------------------- prices
def _merge(s, m, new):
    """many new pairs into a sorted map of the price table at once"""
    bi, off, n, sz = s.map(m); b = s.p.bdata[bi]; end = off + n * sz; grow = len(new) * sz; own = (s.rb, s.ro + m + 8)
    for fb, fo in ref_fields(s.p):
        if (fb, fo) == own: continue
        r = u64(s.p.bdata[fb], fo); x = s.p.ref(r)
        if x is None or x[0] != bi or x[1] < off: continue
        assert x[1] >= end, 'a reference into the middle of the map'
        struct.pack_into('<Q', s.p.bdata[fb], fo, s.p.mkref(bi, x[1] + grow, r))
    allp = sorted([bytes(b[off + i * sz:off + (i + 1) * sz]) for i in range(n)] + new, key=lambda d: u32(d, 0)); assert len({u32(d, 0) for d in allp}) == len(allp), 'key twice'
    b[off:end] = b''.join(allp); s.p.blocks[bi][1] = len(b); s.set_count(m, n + len(new))


def modifiers(folder):
    out = []
    for r in rows(folder, 'free_in_our_stores.tsv'):
        if r[0] == 'modifier': out.append((H(r[1]), sorted(map(H, r[2].split(','))), []))
        else: out[-1][2].append(H(r[0]))
    return out


def price(folder, src, dst):
    from pricewrite import CASH, M_BPM, M_PM, T_HASH, Price
    s = Price(open(src, 'rb').read()); p = s.p; M = modifiers(folder)
    def u32s(v): b = last_block(p, T_HASH); return b, append(p, b, struct.pack(f'<{len(v)}I', *v))
    new = []
    for key, _, _ in M:
        assert s.find(M_PM, key)[1] is None, 'the modifier is there already'
        x = bytearray(72); struct.pack_into('<IIIII', x, 0, key, 0, key, KIND, 0); new.append(bytes(x))
    _merge(s, M_PM, new); want = collections.OrderedDict()
    for key, stores, ids in M:
        bi = s.map(M_PM)[0]; o = s.find(M_PM, key)[1]
        for at, v in ((0x10, stores), (0x20, COSTS)): set_arr(p, p.bdata[bi], o + at, *u32s(v), len(v))
        b = last_block(p, 0x7A7E808D); set_arr(p, p.bdata[bi], o + 0x30, b, append(p, b, struct.pack('<If', CASH, 0.0)), 1)
        for i in ids: want.setdefault(i, []).append(key)
    miss = [k for k in want if s.find(M_BPM, k)[1] is None]; _merge(s, M_BPM, [struct.pack('<IIII16x', k, 0, k, 0) for k in miss]); bi = s.map(M_BPM)[0]; made = {}
    for k, keys in want.items():
        o = s.find(M_BPM, k)[1]; r, n, _ = arr(p.bdata[bi], o + 0x10); old = ()
        if n: x = p.ref(r); old = struct.unpack_from(f'<{n}I', p.bdata[x[0]], x[1])
        v = (*old, *keys); assert len(set(v)) == len(v)
        if v not in made: made[v] = u32s(v)
        set_arr(p, p.bdata[bi], o + 0x10, *made[v], len(v))
    open(dst, 'wb').write(p.build()); print(f'{len(M)} price modifiers on {len(want)} pieces of the game')


# -------------------------------------------------------------------------------------------------------------- tiles
def swatches(folder, src, dst, standard):
    from swatchwrite import Swatches
    q = Swatches(open(src, 'rb').read()); n = collections.Counter(); ws = int(standard, 16)
    def replace(i, e):
        "change a tile in its own place"
        old = q.by_id.pop(i); row = next(r for r in q.rows if old in r); row[row.index(old)] = q.by_id[i] = bytes(e)
    def tile(i, t):
        t = t.split(); how = t[0]; n[how] += 1; there = i in q.by_id
        if how == 'keep': assert there, X(i); return                      # the game has a tile for it
        if how in ('pic', 'ws', 'rgb'):
            col, tex = (0, int(t[1], 16)) if how == 'pic' else (0, ws) if how == 'ws' else (H(t[1]), None)
            if not there: q.add(i, i, col, plain=True, texture=tex); return
            e = bytearray(40); struct.pack_into('<I', e, 0, i); struct.pack_into('<I', e, 8, col)
            if tex: struct.pack_into('<Q', e, 0x10, tex)
            replace(i, e); return
        if how == 'like':
            like = H(t[1])
            if there:
                e = bytearray(q.by_id[like]); struct.pack_into('<I', e, 0, i); x = q.p.ref(u64(e, 0x18))
                if x: lb = q.p.bdata[q.lbi]; o = len(lb); lb += lb[x[1]:x[1] + 88]; struct.pack_into('<Q', e, 0x18, q.p.mkref(q.lbi, o, u64(e, 0x18)))
                replace(i, e)
            else: q.add(i, like, H(t[2]) if len(t) > 2 else None)
            if len(t) > 3: x = q.p.ref(u64(q.by_id[i], 0x18)); struct.pack_into('<I', q.p.bdata[x[0]], x[1] + 40, H(t[3]))
            return
        if how == 'draw' and there: return                                # made from a file that had our tattoos already (merge.py)
        assert how == 'draw', X(i)                          # a tattoo: the tile of a sold one with its own drawing (of the game) and inks
        q.add(i, SOLD_TATTOO); L = q.p.bdata[q.lbi]; o = q.p.ref(u64(q.by_id[i], 0x18))[1]
        struct.pack_into('<Q', L, o + 0x20, int(t[1], 16)); L[o + 0x38:o + 0x44] = bytes.fromhex(t[3]); L[o + 0x44] = H(t[2])
    for i in items(folder): tile(i.id, i.tile)
    for r in rows(folder, 'tiles.tsv'):
        if H(r[0]) not in q.by_id: tile(H(r[0]), r[1])
    open(dst, 'wb').write(q.build()); print('tiles: ' + ', '.join(f'{k} {v}' for k, v in n.items()))


SOLD_TATTOO = 0xB73C7141                       # record, unlock and tile template of our tattoos


def addlist(folder, src, dst):
    gone = {X(i.id) for i in items(folder) if i.state == 'restyle'}; L = open(src, encoding='utf-8', newline='').read().splitlines(True)
    keep = [l for l in L if not l.split() or l.split()[0].upper().replace('0X', '') not in gone]
    open(dst, 'w', encoding='utf-8', newline='').write(''.join(keep)); print(f'{len(L) - len(keep)} of {len(gone)} styles were in the clothing list')


# -------------------------------------------------------------------------------------------------------------- check
def check(folder, cat, shp, prc, sw, ks, kt, kb):
    import kitstate as KS
    from catwrite_v2 import ITEM_MAP, PROP_MAP, WriterV2
    from pricewrite import M_BPM, M_PM, Price
    from storewrite import Shop
    from swatchwrite import Swatches
    rd = lambda f: open(f, 'rb').read(); bad = []; I = items(folder); no = lambda what, L: bad.append(f'{what}: {len(L)}, first {L[0]}') if L else None
    w = WriterV2(rd(cat)); it, pr = w.pairs(ITEM_MAP), w.pairs(PROP_MAP)
    no('without a record', [X(i.id) for i in I if i.id not in it or i.id not in pr]); no('of another class', [X(i.id) for i in I if i.id in it and u32(it[i.id], 0x18) != u32(it[i.like], 0x18)])
    if sw != '-':                                  # -: the tiles are another mod's, by the player's choice (merge.py)
        q = Swatches(rd(sw)); no('without a tile', [X(i.id) for i in I if i.id not in q.by_id])
    s = Shop(rd(shp)); B = s.p.bdata; T = tree_rows(folder); shown = {}
    for t, R in T.items():
        N = {}; kids = collections.defaultdict(list); twice = []
        for b, o, k, path in s.nodes(t): twice += [X(k)] if k in N else []; N[k] = (b, o); kids[path[-2] if len(path) > 1 else 0].append(k)
        no('node twice', twice); shown[t] = {(i, k) for k, (b, o) in N.items() for i in s.entries(b, o)}
        for k, (kind, ent, kk) in R.items():
            if k not in N: bad.append(f'node {X(k)} not there'); continue
            E, K = [X(i) for i in s.entries(*N[k])], [X(i) for i in kids[k]]
            for have, want in ((E, ent), (K, kk)):
                if '*' in want: j = want.index('*'); z = len(want) - 1 - j; have = have[:j] + ['*'] + have[len(have) - z:]
                if have != want: bad.append(f'node {X(k)}: other content')
    stock = {}
    for st, t, _, _ in stock_rows(folder):
        inc = s.pairs(*s.stock_record(t, st)[:2]); stock[st] = {i for i, _ in inc} | {i for i, _ in s.pairs(*s.stock_record(t, 'default')[:2])}
        no(f'store {X(st)} stocks what no tab shows', [X(i) for i, k in inc if (i, k) not in shown[t]]); no(f'store {X(st)} list out of order', [1] if inc != sorted(inc) else [])
    for t, more in mirror_rows(folder).items(): d = s.pairs(*s.stock_record(t, 'default')[:2]); no('home mirror: piece not in stock or on no tile', [X(i) for i, k in more if (i, k) not in d or (i, k) not in shown[t]]); no('home mirror: list out of order', [1] if d != sorted(d) else [])
    twin = {H(r[0]) for r in rows(folder, 'twins.tsv')} if os.path.isfile(os.path.join(folder, 'twins.tsv')) else set()      # the same hair twice: a record for the saves, no tile, no store
    every = set().union(*stock.values()); no('pieces that no store of ours has', [X(i.id) for i in I if i.id not in every | twin]);
    no('twins on sale or on a tile', [X(i) for i in twin if i in every or any(i == k for S in shown.values() for k, _ in S)]); no('twins without a record', [X(i) for i in twin - {i.id for i in I}]); no('no part of the pack, but stocked', [1] * len(every & LEFT_OUT))
    pz = Price(rd(prc)); ids = lambda k: (lambda bi, o: (lambda r: struct.unpack_from(f'<{r[1]}I', pz.p.bdata[pz.p.ref(r[0])[0]], pz.p.ref(r[0])[1]) if r[1] else ())(arr(pz.p.bdata[bi], o + 0x10)))(pz.map(M_BPM)[0], pz.find(M_BPM, k)[1])
    for key, _, L in modifiers(folder): no('modifier missing', [1] if pz.find(M_PM, key)[1] is None else []); no('pieces without the modifier', [X(i) for i in L if key not in ids(i)])
    cam = rows(folder, 'cameras.tsv'); kits = set()
    for n, f in (('salon', ks), ('tattoos', kt), ('big', kb)):
        p = Psin(rd(f)); R = KS.records(p); no('kits left out on purpose are in ' + n, [1] * len(set(R) & LEFT_OUT))
        if n != 'big' and kits & set(R): bad.append(f'{len(kits & set(R))} kits in both files')
        kits |= set(R) if n != 'big' else set()
        def tag(i):
            _, b, o = R[i]; e = next((e for e in KS.entries(p, p.bdata[b], o + 0x28, KS.TAGE, 0x18) if u32(e, 0) == 0xDE05465F), None)
            if not e: return ()
            x = p.ref(u64(e, 16)); return struct.unpack_from(f'<{u32(e, 8)}I', p.bdata[x[0]], x[1])
        no(f'camera places in {n}', [k for m, k, v in cam if m == n and (H(k) not in R or tag(H(k)) != tuple(map(H, v.split(','))))])
    if bad: print('\n'.join(bad)); print('SALON BAD'); return 1
    print(f'{len(I)} styles, colours and tattoos: record, tile, tab, store, price and camera place are as in the recipe'); print('SALON OK'); return 0


if __name__ == '__main__':
    cmds = {f.__name__: f for f in (lists, catalog, shop, price, swatches, addlist, check)}
    if len(sys.argv) < 4 or sys.argv[1] not in cmds: sys.exit(__doc__)
    sys.exit(cmds[sys.argv[1]](*sys.argv[2:]) or 0)
