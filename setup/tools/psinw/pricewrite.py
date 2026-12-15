"""pricewrite: the game's catalog_price_sp.zmt + a small TSV -> a catalog_price_sp.zmt with those bundles priced.

    python -I pricewrite.py <game catalog_price_sp.zmt> <out.zmt> <prices.tsv>
    python -I pricewrite.py --dump <catalog_price_sp.zmt> <out.tsv>      (every bundle / cost / modifier, for diffs)
    python -I pricewrite.py --roundtrip <catalog_price_sp.zmt>            (parse + rebuild, must be byte-identical)

prices.tsv: one line per bundle, tab or space separated, '#' = comment:
    <bundle key hex> <item id hex or -> <dollars> [cost name or hash, default cost_shop_default]
    <bundle key hex> <item id hex or -> free
For clothing the bundle key IS the item id (item '-' = same as the key).
`free` (new bundles only): the game's free shape, as 02A08F78 "Frontier Golf T-Shirt / Black" and the other 233
cost_free-only bundles: one cost {cost_free 3B79583B, Quantity 1, cost_type_price, Items [] (ref 0, count 0,
capacity 0), Unlocks []}, no cash item. A bundle that already has a cost pair is refused unless it is free already.

What it writes (layout: handoff/research-out/shop-items-and-prices.md section 3 and 7):
- bundle key not in `Bundles` (root +0x10, 64-B pairs 0x100, value 1C94E5E3): a new pair {Key, Tags [], Items [one
  5E46DBC5 {item, Equipped 1, Quantity 1, MinQuantity 0}], 1A119766 [E4DF46D5 "default"]}, the game's shape for
  every clothing bundle. Inserted in key order (the exe binary-searches the map).
- no `BundleAcquireCosts` pair (root +0x28, 40-B pairs 0x101): a new pair {Key, Costs [one 1E28ED16 {cost name,
  Quantity 1, cost_type_price 537EE473, Items [{currency_cash 7C407083, dollars}], Unlocks []}]}, in key order.
  This map shares its block with AwardAcquireCosts: every ref behind the insertion point is moved (psinedit.insert).
- a pair exists and has a cost of that name: its currency_cash quantity is set to the dollars (in place when no other
  cost shares the item array, else a new copy). A pair without a cost of that name gets one more cost (new array).
New elements are appended packed to the last block of their type; map count = capacity; CHKS by psin.build.
No BundlePriceModifiers pair is written (the piece is then never discounted; the game's clothing has one).
Speed (2026-12-14, pack round 4): rows whose bundle and cost pair are both new are inserted in ONE merge per map
(one ref pass) instead of one psinedit.insert per pair: 7,940 rows 2 s instead of ~30 min, output byte-identical to
the old path (proof: the setup's whole 10-step price chain = setup build 3's files).
`--sequential` (any position) runs the old path.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64
from psinedit import insert, append, last_block, arr, set_arr, ref_fields

M_BUNDLES, M_BAC, M_AAC, M_ISP, M_PM, M_BPM, M_APM, M_IPM = 0x10, 0x28, 0x40, 0x58, 0x70, 0x88, 0xA0, 0xB8
MAPNAME = {M_BUNDLES: 'Bundles', M_BAC: 'BundleAcquireCosts', M_AAC: 'AwardAcquireCosts', M_ISP: 'ItemSellPrices',
           M_BPM: 'BundlePriceModifiers', M_APM: 'AwardPriceModifiers', M_IPM: 'ItemPriceModifiers'}
T_ITEM, T_HASH, T_COST, T_CITEM = 0x5E46DBC5, 0x4D, 0x1E28ED16, 0x005E3366
COST_SHOP_DEFAULT, COST_TYPE_PRICE, CASH, DEFAULT = 0xC96FEC6B, 0x537EE473, 0x7C407083, 0xE4DF46D5
COST_FREE = 0x3B79583B
FREE = None              # dollars value of a `free` row
COSTS_AT = 0x18          # Costs array inside a 0x101 pair (value at +8, Costs at value +0x10)
NAMES = {0xC96FEC6B: 'cost_shop_default', 0x3B79583B: 'cost_free', 0x039094F0: 'cost_fee', 0x0C4302CE: 'cost_voucher',
         0x04867D25: 'cost_coupon', 0x30AA1CF3: 'sell_shop_default', 0x7C407083: 'currency_cash'}


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


class Price:
    def __init__(s, data):
        s.p = Psin(data)
        x = s.p.ref(s.p.root_ref)
        assert s.p.blocks[x[0]][0] == 0x42162344, 'not a catalog_price_sp root'
        s.rb, s.ro = x

    # ---- maps ----
    def map(s, m):
        """(block, offset, count, pair size) of a root map."""
        root = s.p.bdata[s.rb]
        r, n = u64(root, s.ro + m + 8), u16(root, s.ro + m + 0x10)
        if not n:
            return None, 0, 0, 0
        bi, off = s.p.ref(r)
        return bi, off, n, s.p.structs[s.p.blocks[bi][0]][0]

    def set_count(s, m, n):
        struct.pack_into('<HH', s.p.bdata[s.rb], s.ro + m + 0x10, n, n)

    def find(s, m, key):
        """(index, pair offset or None): binary search like the exe."""
        bi, off, n, sz = s.map(m)
        b = s.p.bdata[bi] if bi is not None else b''
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            k = u32(b, off + mid * sz)
            if k == key:
                return mid, off + mid * sz
            if k < key:
                lo = mid + 1
            else:
                hi = mid
        return lo, None

    def pairs(s, m):
        bi, off, n, sz = s.map(m)
        for i in range(n):
            yield u32(s.p.bdata[bi], off + i * sz), bi, off + i * sz

    def insert_pair(s, m, data):
        key = u32(data, 0)
        idx, hit = s.find(m, key)
        assert hit is None, f'{key:08X} already in {MAPNAME[m]}'
        bi, off, n, sz = s.map(m)
        assert len(data) == sz
        # the map's own ref stays where it is; every ref behind the insertion point (later maps in the same block,
        # nothing else points into pair blocks) moves by one pair
        insert(s.p, bi, off + idx * sz, data, keep={(s.rb, s.ro + m + 8)})
        s.set_count(m, n + 1)

    # ---- elements ----
    def elems(s, b, o, t):
        r, n, _ = arr(b, o)
        if not n:
            return None, None, []
        bi, off = s.p.ref(r)
        sz = s.p.structs[t][0] if t in s.p.structs else 4
        return bi, off, [off + i * sz for i in range(n)]

    def costs_of(s, pbi, po):
        """[(cost block, cost offset, name, quantity, type, [(item, qty)])] of a 0x101 pair."""
        out = []
        b = s.p.bdata[pbi]
        cbi, _, cs = s.elems(b, po + COSTS_AT, T_COST)
        for co in cs:
            cb = s.p.bdata[cbi]
            ibi, _, its = s.elems(cb, co + 0x10, T_CITEM)
            items = [(u32(s.p.bdata[ibi], io), u32(s.p.bdata[ibi], io + 4)) for io in its]
            out.append((cbi, co, u32(cb, co), u32(cb, co + 4), u32(cb, co + 8), items))
        return out

    def citem_users(s, bi, off):
        """how many cost Items arrays cover (bi, off): sharing check before an in-place edit."""
        n = 0
        for m in (M_BAC, M_AAC, M_ISP):
            for _, pbi, po in s.pairs(m):
                for cbi, co, *_ in s.costs_of(pbi, po):
                    r, c, _ = arr(s.p.bdata[cbi], co + 0x10)
                    x = s.p.ref(r)
                    if x and x[0] == bi and x[1] <= off < x[1] + 8 * c:
                        n += 1
        return n

    # ---- new records ----
    def new_cost(s, name, dollars):
        c = bytearray(48)
        struct.pack_into('<III', c, 0, name, 1, COST_TYPE_PRICE)
        if dollars is FREE:          # Items and Unlocks stay {0, 0, 0}: the game's empty arrays (see 02A08F78)
            return bytes(c)
        ib = last_block(s.p, T_CITEM)
        io = append(s.p, ib, struct.pack('<II', CASH, dollars))
        set_arr(s.p, c, 0x10, ib, io, 1)
        return bytes(c)

    def add_bundle(s, key, item):
        hb = last_block(s.p, T_HASH)
        ho = append(s.p, hb, struct.pack('<I', DEFAULT))
        e = bytearray(48)
        struct.pack_into('<IBBH', e, 0, item, 1, 0, 1)        # Key, Equipped, pad, Quantity (u16 at +6); MinQuantity 0
        eb = last_block(s.p, T_ITEM)
        eo = append(s.p, eb, bytes(e))
        pr = bytearray(64)
        struct.pack_into('<I', pr, 0, key)
        struct.pack_into('<I', pr, 8, key)
        set_arr(s.p, pr, 0x20, eb, eo, 1)
        set_arr(s.p, pr, 0x30, hb, ho, 1)
        s.insert_pair(M_BUNDLES, bytes(pr))

    def add_cost_pair(s, key, name, dollars):
        cb = last_block(s.p, T_COST)
        co = append(s.p, cb, s.new_cost(name, dollars))
        pr = bytearray(40)
        struct.pack_into('<I', pr, 0, key)
        struct.pack_into('<I', pr, 0x10, key)
        set_arr(s.p, pr, COSTS_AT, cb, co, 1)
        s.insert_pair(M_BAC, bytes(pr))

    def set_price(s, key, name, dollars, log):
        _, hit = s.find(M_BAC, key)
        bi, _, _, _ = s.map(M_BAC)
        costs = s.costs_of(bi, hit)
        if dollars is FREE:
            if [(c[2], c[5]) for c in costs] == [(COST_FREE, [])]:
                log.append(f'{key:08X}: free already (cost_free only), unchanged')
                return
            raise SystemExit(f'{key:08X}: has a price already; `free` is written for new bundles only')
        for cbi, co, cname, q, ct, items in costs:
            if cname != name:
                continue
            cb = s.p.bdata[cbi]
            ibi, _, its = s.elems(cb, co + 0x10, T_CITEM)
            for k, io in enumerate(its):
                if u32(s.p.bdata[ibi], io) != CASH:
                    continue
                old = u32(s.p.bdata[ibi], io + 4)
                if s.citem_users(ibi, io) == 1:
                    struct.pack_into('<I', s.p.bdata[ibi], io + 4, dollars)
                    log.append(f'{key:08X}: {NAMES.get(name, f"{name:08X}")} cash {old} -> {dollars} (in place)')
                else:   # shared: give this cost its own copy of the item list
                    lst = b''.join(struct.pack('<II', it, dollars if j == k else qq) for j, (it, qq) in enumerate(items))
                    nb = last_block(s.p, T_CITEM)
                    no = append(s.p, nb, lst)
                    set_arr(s.p, s.p.bdata[cbi], co + 0x10, nb, no, len(items))
                    log.append(f'{key:08X}: {NAMES.get(name, f"{name:08X}")} cash {old} -> {dollars} (shared list: new copy)')
                return
            raise SystemExit(f'{key:08X}: cost {name:08X} has no currency_cash item: {items}')
        # no cost of that name: new Costs array = the old costs + one
        old = b''.join(bytes(s.p.bdata[cbi][co:co + 48]) for cbi, co, *_ in costs)
        nb = last_block(s.p, T_COST)
        no = append(s.p, nb, old + s.new_cost(name, dollars))
        set_arr(s.p, s.p.bdata[bi], hit + COSTS_AT, nb, no, len(costs) + 1)
        log.append(f'{key:08X}: added cost {NAMES.get(name, f"{name:08X}")} cash {dollars}')

    # ---- batched inserts (2026-12-14, pack round 4) ----
    # The old path (apply_sequential) inserts each new pair with psinedit.insert, which walks EVERY ref of the file
    # per pair: 7,940 rows ~30 min. apply() keeps the same order of appends (hash, item entry, cost per row) and
    # only defers the pair inserts of rows whose bundle AND cost pair are new: they are merged into their map once
    # per map (one ref pass). Same bytes as the old path (proof: pack-round-4 report, the setup's 10-step chain).
    def flush(s, pend):
        for m in (M_BUNDLES, M_BAC):
            if not pend[m]:
                continue
            bi, off, n, sz = s.map(m)
            b = s.p.bdata[bi]
            end = off + n * sz
            new = sorted(pend[m], key=lambda d: u32(d, 0))
            old = [bytes(b[off + i * sz:off + (i + 1) * sz]) for i in range(n)]
            merged, i, j = [], 0, 0
            while i < len(old) or j < len(new):
                if j == len(new) or (i < len(old) and u32(old[i], 0) < u32(new[j], 0)):
                    merged.append(old[i]); i += 1
                else:
                    assert i == len(old) or u32(old[i], 0) != u32(new[j], 0), 'key twice'
                    merged.append(new[j]); j += 1
            grow = len(new) * sz
            own = (s.rb, s.ro + m + 8)
            for fb, fo in ref_fields(s.p):
                if (fb, fo) == own:
                    continue
                r = u64(s.p.bdata[fb], fo)
                x = s.p.ref(r)
                if x is None or x[0] != bi or x[1] < off:
                    continue
                # the old path moves a ref by every pair inserted at or before it; only refs at or behind the
                # map's end exist in the game's file (checked here: a ref into the map's middle stops the run)
                assert x[1] >= end, f'ref into the middle of {MAPNAME[m]}: use --sequential'
                struct.pack_into('<Q', s.p.bdata[fb], fo, s.p.mkref(bi, x[1] + grow, r))
            b[off:end] = b''.join(merged)
            s.p.blocks[bi][1] = len(b)
            s.set_count(m, n + len(new))
            pend[m] = []

    def apply(s, rows):
        log = []
        pend = {M_BUNDLES: [], M_BAC: []}
        pkeys = set()
        for row in rows:
            key, item, dollars, name = row
            if key not in pkeys and s.find(M_BAC, key)[1] is None:
                newb = s.find(M_BUNDLES, key)[1] is None
                if newb:   # = add_bundle with the pair insert deferred
                    hb = last_block(s.p, T_HASH)
                    ho = append(s.p, hb, struct.pack('<I', DEFAULT))
                    e = bytearray(48)
                    struct.pack_into('<IBBH', e, 0, item, 1, 0, 1)
                    eb = last_block(s.p, T_ITEM)
                    eo = append(s.p, eb, bytes(e))
                    pr = bytearray(64)
                    struct.pack_into('<I', pr, 0, key)
                    struct.pack_into('<I', pr, 8, key)
                    set_arr(s.p, pr, 0x20, eb, eo, 1)
                    set_arr(s.p, pr, 0x30, hb, ho, 1)
                    pend[M_BUNDLES].append(bytes(pr))
                    log.append(f'{key:08X}: new bundle (item {item:08X})')
                cb = last_block(s.p, T_COST)   # = add_cost_pair, insert deferred
                co = append(s.p, cb, s.new_cost(name, dollars))
                pr = bytearray(40)
                struct.pack_into('<I', pr, 0, key)
                struct.pack_into('<I', pr, 0x10, key)
                set_arr(s.p, pr, COSTS_AT, cb, co, 1)
                pend[M_BAC].append(bytes(pr))
                pkeys.add(key)
                log.append(f'{key:08X}: new cost pair {NAMES.get(name, f"{name:08X}")} '
                           + ('[] (free)' if dollars is FREE else f'cash {dollars}'))
                continue
            s.flush(pend)
            pkeys.clear()
            log += s.apply_sequential([row])
        s.flush(pend)
        return log

    def apply_sequential(s, rows):
        log = []
        for key, item, dollars, name in rows:
            if s.find(M_BUNDLES, key)[1] is None:
                s.add_bundle(key, item)
                log.append(f'{key:08X}: new bundle (item {item:08X})')
            if s.find(M_BAC, key)[1] is None:
                s.add_cost_pair(key, name, dollars)
                log.append(f'{key:08X}: new cost pair {NAMES.get(name, f"{name:08X}")} '
                           + ('[] (free)' if dollars is FREE else f'cash {dollars}'))
            else:
                s.set_price(key, name, dollars, log)
        return log

    # ---- dump ----
    def dump(s):
        out = []
        for _, bi, po in s.pairs(M_BUNDLES):
            b = s.p.bdata[bi]
            ibi, _, its = s.elems(b, po + 0x20, T_ITEM)
            items = ','.join(f'{u32(s.p.bdata[ibi], io):08X}x{u16(s.p.bdata[ibi], io + 6)}'
                             f'{"e" if s.p.bdata[ibi][io + 4] else ""}' for io in its)
            hbi, _, hs = s.elems(b, po + 0x30, T_HASH)
            tags = ','.join(f'{u32(s.p.bdata[hbi], h):08X}' for h in hs)
            out.append(f'Bundles\t{u32(b, po):08X}\t{items}\t{tags}\ttags={arr(b, po + 0x10)[1]}')
        for m in (M_BAC, M_AAC, M_ISP):
            for key, bi, po in s.pairs(m):
                cs = s.costs_of(bi, po)
                txt = ' | '.join(f'{NAMES.get(n, f"{n:08X}")} q{q} t{t:08X} [' +
                                 ','.join(f'{NAMES.get(i, f"{i:08X}")}*{qq}' for i, qq in items) + ']'
                                 for _, _, n, q, t, items in cs)
                out.append(f'{MAPNAME[m]}\t{key:08X}\t{txt}')
        for m in (M_BPM, M_APM, M_IPM):
            for key, bi, po in s.pairs(m):
                hbi, _, hs = s.elems(s.p.bdata[bi], po + 0x10, T_HASH)
                out.append(f'{MAPNAME[m]}\t{key:08X}\t' + ','.join(f'{u32(s.p.bdata[hbi], h):08X}' for h in hs))
        return out


def read_rows(path):
    rows = []
    for ln in open(path, encoding='utf-8'):
        ln = ln.split('#')[0].split()
        if not ln:
            continue
        key = int(ln[0], 16)
        item = key if ln[1] == '-' else int(ln[1], 16)
        name = COST_SHOP_DEFAULT
        if len(ln) > 3:
            name = int(ln[3], 16) if all(c in '0123456789abcdefABCDEFx' for c in ln[3]) and len(ln[3]) >= 8 \
                else joaat(ln[3])
        if ln[2].lower() == 'free':
            assert len(ln) == 3, f'free row takes no cost name: {ln}'
            rows.append((key, item, FREE, COST_FREE))
            continue
        rows.append((key, item, int(ln[2]), name))
    return rows


def main(a):
    if a[0] == '--dump':
        open(a[2], 'w', encoding='utf-8', newline='\n').write('\n'.join(Price(open(a[1], 'rb').read()).dump()) + '\n')
        return
    if a[0] == '--roundtrip':
        raw = open(a[1], 'rb').read()
        print('round trip byte-identical:', Price(raw).p.build() == raw)
        return
    seq = '--sequential' in a          # the old one-insert-per-row path (slow; kept for proofs)
    a = [x for x in a if x != '--sequential']
    pr = Price(open(a[0], 'rb').read())
    for line in (pr.apply_sequential if seq else pr.apply)(read_rows(a[2])):
        print(line)
    open(a[1], 'wb').write(pr.p.build())
    print('wrote', a[1])


if __name__ == '__main__':
    main(sys.argv[1:])
