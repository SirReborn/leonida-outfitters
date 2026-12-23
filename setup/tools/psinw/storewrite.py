"""storewrite: put pieces on sale in a store (catalog_shop_sp stock), on top of any catalog_shop_sp.zmt (e.g. batch 2's,
which keeps our wardrobe sections and tabs).

    python -I storewrite.py <in catalog_shop_sp.zmt> <out.zmt> <stock.tsv>
    python -I storewrite.py --batch <in catalog_shop_sp.zmt> <out.zmt> <stock.tsv>   (2026-12-14: many lines; each
        changed leaf list / stock pair list written once (Shop.add_many): same --dump as line by line, no orphaned
        copies, so not the same bytes. Without --batch the output is byte-identical to before.)
    python -I storewrite.py --dump <catalog_shop_sp.zmt> <out.tsv>     (every leaf entry and stock pair, for diffs)
    python -I storewrite.py --roundtrip <catalog_shop_sp.zmt>
    python -I storewrite.py --new-type <in.zmt> <out.zmt> <new type name | hash> <source type> <items.txt> [--flatten-tabs]
        NEW RECORD step: a new ShopType = a new ShopTemplate (copy of <source type>'s tree pruned to the items listed)
        + a new ShopDefaultInventory stocking every kept entry ({item, leaf}); both inserted in key order. items.txt:
        first column = item hex per line, '#' = comment (e.g. WardrobeStudio_added.txt). --flatten-tabs: a grid
        whose kept children are only tabs gets their items directly (no tab bar). Type hash = joaat(lower-case name)
        (the game's rule: st_clothing_male 0x39C5D33F, st_wardrobe_male 0x584369CB ...). See Shop.new_type.
    python -I storewrite.py --new-grid <in.zmt> <out.zmt> <shop type> <parent node> <new node key> [<after child>] [--kind <hex>]
        NEW SECTION: an empty grid node (kind 89BA4F9A) under <parent node> (a branch); stock it with a stock.tsv
        line naming the new key as leaf (2026-12-13: Accessories / Gloves 5F01CF25, see Shop.new_grid).
        --kind B9FDE434 (2026-12-14): a LIST node instead (its children show as a sub menu); give it grid children.
        <after child> 00000000 (2026-12-14, pack round 4): the new node becomes the FIRST child.
    python -I storewrite.py --new-store <in.zmt> <out.zmt> <store name | hash> <shop type name | hash> [<store> <type>]...
        NEW STORE (2026-12-12): a ShopInventory record (+0x30 array, 40 B:
        {u32 store id, u32 ShopType, +0x08 include pairs {u64 ref, u16 count, u16 cap, 4 pad}, +0x18 exclude pairs})
        with EMPTY include / exclude lists, inserted in key order (the array is binary-searched). Store id =
        joaat(lower-case name) or the hex given. Stock then = the ShopType's ShopDefaultInventory (shared func_37AB3E);
        give the store pieces of its own afterwards with a stock.tsv line naming the store id.

stock.tsv: one line per piece, tab or space separated, '#' = comment:
    <shop type: name like st_clothing_male, or hash> <store id hex | default> <item hex> <leaf node key hex | ->
- `default`: one {Item, Menu} pair in ShopDefaultInventory[shop type] = every store of that type stocks it.
- a store id: the pair goes in that store's ShopInventory INCLUDE list (record +0x08); the store must exist.
- leaf `-`: the leaf of the shop type's menu tree that already holds the item (an existing game piece). A given leaf
  that does not hold the item gets a copy of the clothing entry {item, D3B360C4 "Item", 0, 0, 0, 0} at the end of
  its item list (needed for a piece the store tree has never had, e.g. our own).
Layout: root CBAF3E8B {+0x10 ShopTemplate A0FDCBA2[],
+0x20 ShopDefaultInventory BE8EEB8D[], +0x30 ShopInventory 792235FD[]}; node 89140876 {Key, kind, ..., +0x18 child
refs, +0x28 items 2A3854F6[]}; pair CD89D43A {Item, Menu}. The record arrays are only read, never resized (they stay
sorted); a changed list is written as a new copy at the end of the last block of its type (packed) and its
{ref, count, capacity} repointed, the way shopwrite.py does it. Pair lists are kept sorted by item.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64
from psinedit import append, insert, last_block, arr, set_arr
from pricewrite import joaat

R_TPL, R_DEF, R_INV = 0x10, 0x20, 0x30
T_ENTRY, T_PAIR = 0x2A3854F6, 0xCD89D43A
ITEM = 0xD3B360C4
TYPES = {joaat(n): n for n in ('st_clothing_male', 'st_clothing_female', 'st_wardrobe_male', 'st_wardrobe_female',
                               'st_hairdresser_male', 'st_hairdresser_female', 'st_tattoo_male', 'st_tattoo_female')}


class Shop:
    def __init__(s, data):
        s.p = Psin(data)
        x = s.p.ref(s.p.root_ref)
        assert s.p.blocks[x[0]][0] == 0xCBAF3E8B, 'not a catalog_shop_sp root'
        s.rb, s.ro = x

    def records(s, m, size):
        r, n, _ = arr(s.p.bdata[s.rb], s.ro + m)
        bi, off = s.p.ref(r)
        return [(bi, off + i * size) for i in range(n)]

    def pairs(s, bi, o):
        r, n, _ = arr(s.p.bdata[bi], o)
        if not n:
            return []
        pb, po = s.p.ref(r)
        return [(u32(s.p.bdata[pb], po + 8 * i), u32(s.p.bdata[pb], po + 8 * i + 4)) for i in range(n)]

    def template(s, stype):
        for bi, o in s.records(R_TPL, 40):
            if u32(s.p.bdata[bi], o) == stype:
                return bi, o
        raise SystemExit(f'no ShopTemplate {stype:08X}')

    def nodes(s, stype):
        """every node of a shop type's tree: [(block, offset, key, path)]"""
        out = []
        def kids(bi, o, path):
            r, n, _ = arr(s.p.bdata[bi], o)
            if not n:
                return
            kb, ko = s.p.ref(r)
            for i in range(n):
                x = s.p.ref(u64(s.p.bdata[kb], ko + 8 * i))
                if x is None:
                    continue
                key = u32(s.p.bdata[x[0]], x[1])
                out.append((x[0], x[1], key, path + [key]))
                kids(x[0], x[1] + 0x18, path + [key])
        tb, to = s.template(stype)
        kids(tb, to + 0x08, [])
        return out

    def entries(s, bi, o):
        r, n, _ = arr(s.p.bdata[bi], o + 0x28)
        if not n:
            return []
        eb, eo = s.p.ref(r)
        return [u32(s.p.bdata[eb], eo + 24 * i) for i in range(n)]

    def stock_record(s, stype, store):
        if store == 'default':
            for bi, o in s.records(R_DEF, 24):
                if u32(s.p.bdata[bi], o) == stype:
                    return bi, o + 0x08, None
            raise SystemExit(f'no ShopDefaultInventory {stype:08X}')
        for bi, o in s.records(R_INV, 40):
            if u32(s.p.bdata[bi], o) == store:
                t = u32(s.p.bdata[bi], o + 4)
                if t != stype:
                    raise SystemExit(f'store {store:08X} is of type {t:08X}, not {stype:08X}')
                return bi, o + 0x08, o + 0x18
        raise SystemExit(f'no ShopInventory {store:08X}')

    def add(s, stype, store, item, leaf, log):
        nodes = s.nodes(stype)
        if leaf is None:
            hits = [n for n in nodes if item in s.entries(n[0], n[1])]
            if not hits:
                raise SystemExit(f'{item:08X} is in no leaf of {stype:08X}: give the leaf key')
            nb, no, leaf, _ = hits[0]
        else:
            hit = [n for n in nodes if n[2] == leaf]
            if not hit:
                raise SystemExit(f'no node {leaf:08X} in {stype:08X}')
            nb, no, _, _ = hit[0]
            # a node with child nodes AND entries of its own is a native shape (Jason's wardrobe "Outfits" 0EBAFD9B:
            # 50 outfit entries + child "Saved Outfits"; 2026-12-13): allowed. A pure branch node is refused.
            if arr(s.p.bdata[nb], no + 0x18)[1] and not arr(s.p.bdata[nb], no + 0x28)[1]:
                raise SystemExit(f'node {leaf:08X} has child nodes and no entries of its own: not a leaf')
            if item not in s.entries(nb, no):
                r, n, _ = arr(s.p.bdata[nb], no + 0x28)
                old = b''
                if n:
                    eb, eo = s.p.ref(r)
                    old = bytes(s.p.bdata[eb][eo:eo + 24 * n])
                new = struct.pack('<II16x', item, ITEM)
                tb = last_block(s.p, T_ENTRY)
                to = append(s.p, tb, old + new)
                set_arr(s.p, s.p.bdata[nb], no + 0x28, tb, to, n + 1)
                log.append(f'{TYPES.get(stype, f"{stype:08X}")}: leaf {leaf:08X} + entry {item:08X} ({n} -> {n + 1})')
        rb, ro, xo = s.stock_record(stype, store)
        cur = s.pairs(rb, ro)
        where = 'ShopDefaultInventory' if store == 'default' else f'store {store:08X} include list'
        if (item, leaf) in cur:
            log.append(f'{item:08X} already in {where}: skipped')
            return
        if store != 'default':
            if (item, leaf) in s.pairs(*s.stock_record(stype, 'default')[:2]):
                raise SystemExit(f'{item:08X} is in the default list of {stype:08X} already')
            if any(i == item for i, _ in s.pairs(rb, xo)):
                raise SystemExit(f'{item:08X} is in the exclude list of store {store:08X}')
        lst = sorted(cur + [(item, leaf)], key=lambda x: x[0])   # stable: game order of equal items kept
        pb = last_block(s.p, T_PAIR)
        po = append(s.p, pb, b''.join(struct.pack('<II', i, m) for i, m in lst))
        set_arr(s.p, s.p.bdata[rb], ro, pb, po, len(lst))
        log.append(f'{TYPES.get(stype, f"{stype:08X}")}: {where} + {{{item:08X}, {leaf:08X}}} ({len(cur)} -> {len(lst)})')

    def add_many(s, lines, log):
        """--batch (2026-12-14, pack round 4): the same result as add() line by line, but every changed leaf list and
        every changed stock pair list is written ONCE (add() writes a whole new copy of the leaf list and of the pair
        list per line: for 16,000 lines that is quadratic and leaves ~1 GB of orphaned copies). Same entries in the same
        order, same pairs in the same order (stable sort by item), so `--dump` is identical to the line-by-line
        result; the bytes differ only by the orphaned copies the old path leaves behind."""
        B = s.p.bdata
        trees, ents, pairs, nents, npairs = {}, {}, {}, 0, 0
        for stype, store, item, leaf in lines:
            if stype not in trees:
                trees[stype] = {n[2]: n for n in s.nodes(stype)}
            nodes = trees[stype]
            if leaf is None:
                hits = [n for n in nodes.values() if item in s.entries(n[0], n[1])]
                if not hits:
                    raise SystemExit(f'{item:08X} is in no leaf of {stype:08X}: give the leaf key')
                leaf = hits[0][2]
            n = nodes.get(leaf)
            if n is None:
                raise SystemExit(f'no node {leaf:08X} in {stype:08X}')
            nb, no = n[0], n[1]
            if (nb, no) not in ents:
                if arr(B[nb], no + 0x18)[1] and not arr(B[nb], no + 0x28)[1]:
                    raise SystemExit(f'node {leaf:08X} has child nodes and no entries of its own: not a leaf')
                ents[(nb, no)] = [leaf, s.entries(nb, no), []]
            e = ents[(nb, no)]
            if item not in e[1] and item not in e[2]:
                e[2].append(item)
                nents += 1
            rb, ro, xo = s.stock_record(stype, store)
            if (rb, ro) not in pairs:
                pairs[(rb, ro)] = [stype, store, s.pairs(rb, ro), []]
            pr = pairs[(rb, ro)]
            if (item, leaf) in pr[2] or (item, leaf) in pr[3]:
                log.append(f'{item:08X} already in the stock list: skipped')
                continue
            if store != 'default':
                if (item, leaf) in s.pairs(*s.stock_record(stype, 'default')[:2]):
                    raise SystemExit(f'{item:08X} is in the default list of {stype:08X} already')
                if any(i == item for i, _ in s.pairs(rb, xo)):
                    raise SystemExit(f'{item:08X} is in the exclude list of store {store:08X}')
            pr[3].append((item, leaf))
            npairs += 1
        for (nb, no), (leaf, old, new) in ents.items():
            if not new:
                continue
            r, n, _ = arr(B[nb], no + 0x28)
            ob = b''
            if n:
                eb, eo = s.p.ref(r)
                ob = bytes(B[eb][eo:eo + 24 * n])
            tb = last_block(s.p, T_ENTRY)
            to = append(s.p, tb, ob + b''.join(struct.pack('<II16x', i, ITEM) for i in new))
            set_arr(s.p, B[nb], no + 0x28, tb, to, n + len(new))
            log.append(f'leaf {leaf:08X} + {len(new)} entries ({n} -> {n + len(new)})')
        for (rb, ro), (stype, store, cur, new) in pairs.items():
            if not new:
                continue
            lst = sorted(cur + new, key=lambda x: x[0])   # stable: as add() line by line
            pb = last_block(s.p, T_PAIR)
            po = append(s.p, pb, b''.join(struct.pack('<II', i, m) for i, m in lst))
            set_arr(s.p, B[rb], ro, pb, po, len(lst))
            where = 'ShopDefaultInventory' if store == 'default' else f'store {store:08X} include list'
            log.append(f'{TYPES.get(stype, f"{stype:08X}")}: {where} + {len(new)} pairs ({len(cur)} -> {len(lst)})')
        log.append(f'batch: {len(lines)} lines, {nents} leaf entries, {npairs} stock pairs')

    def new_type(s, stype, src, keep, flatten, log, keep_tabs=()):
        """NEW RECORD step: a new ShopTemplate + ShopDefaultInventory pair under the new key `stype`.
        Tree = copy of `src`'s tree pruned to the nodes that hold (or have below them) an item of `keep`; each kept
        node keeps only the entries of `keep` items (entry bytes copied as they are, in source order). Node keys are
        the source's (the game reuses node keys across templates: 840 keys sit in more than one tree), new node
        objects. flatten: a node whose kept children are all childless tabs (kind 70734FA0) takes their entries
        and loses the tabs (a plain grid, the shape the men's clothing store uses). Default stock = one {item, leaf}
        pair per kept entry, sorted by item. Both records are inserted in key order (the exe binary-searches)."""
        if any(u32(s.p.bdata[b], o) == stype for b, o in s.records(R_TPL, 40) + s.records(R_DEF, 24)):
            raise SystemExit(f'{stype:08X} has a ShopTemplate / ShopDefaultInventory already')
        B = s.p.bdata
        TAB = 0x70734FA0

        def prune(nb, no):
            kids = []
            r, n, _ = arr(B[nb], no + 0x18)
            if n:
                kb, ko = s.p.ref(r)
                for i in range(n):
                    x = s.p.ref(u64(B[kb], ko + 8 * i))
                    if x is not None:
                        k = prune(*x)
                        if k:
                            kids.append(k)
            ents = []
            r, n, _ = arr(B[nb], no + 0x28)
            if n:
                eb, eo = s.p.ref(r)
                ents = [bytes(B[eb][eo + 24 * i:eo + 24 * i + 24]) for i in range(n)]
                ents = [e for e in ents if u32(e, 0) in keep]
            if not kids and not ents:
                return None
            nd = {'key': u32(B[nb], no), 'kind': u32(B[nb], no + 4), 'raw': bytearray(B[nb][no:no + 56]),
                  'kids': kids, 'ents': ents}
            if flatten and nd['key'] not in keep_tabs and kids and all(k['kind'] == TAB and not k['kids'] for k in kids):
                seen = {u32(e, 0) for e in ents}
                for k in kids:
                    for e in k['ents']:
                        if u32(e, 0) not in seen:
                            seen.add(u32(e, 0)); ents.append(e)
                nd['kids'] = []
                log.append(f'flatten: node {nd["key"]:08X} takes {sum(len(k["ents"]) for k in kids)} entries of tab(s) '
                           + ', '.join(f'{k["key"]:08X}' for k in kids))
            return nd

        tb, to = s.template(src)
        roots = []
        r, n, _ = arr(B[tb], to + 0x08)
        if n:
            kb, ko = s.p.ref(r)
            for i in range(n):
                x = s.p.ref(u64(B[kb], ko + 8 * i))
                k = prune(*x) if x is not None else None
                if k:
                    roots.append(k)
        if not roots:
            raise SystemExit(f'no kept item is in the tree of {src:08X}')
        NB, RB, EB = last_block(s.p, 0x89140876), last_block(s.p, 7), last_block(s.p, T_ENTRY)
        pairs, keys, stats = [], set(), [0, 0]

        def write(nd):
            refs = [s.p.mkref(NB, write(k)) for k in nd['kids']]
            raw = nd['raw']
            if refs:
                set_arr(s.p, raw, 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in refs)), len(refs))
            else:
                set_arr(s.p, raw, 0x18, 0, 0, 0)
            if nd['ents']:
                set_arr(s.p, raw, 0x28, EB, append(s.p, EB, b''.join(nd['ents'])), len(nd['ents']))
                pairs.extend((u32(e, 0), nd['key']) for e in nd['ents'])
            else:
                set_arr(s.p, raw, 0x28, 0, 0, 0)
            if nd['key'] in keys:
                raise SystemExit(f'node key {nd["key"]:08X} twice in the new tree')
            keys.add(nd['key'])
            stats[0] += 1; stats[1] += len(nd['ents'])
            return append(s.p, NB, bytes(raw))

        rrefs = [s.p.mkref(NB, write(k)) for k in roots]
        rec = bytearray(B[tb][to:to + 40])
        struct.pack_into('<I', rec, 0, stype)
        set_arr(s.p, rec, 0x08, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in rrefs)), len(rrefs))
        set_arr(s.p, rec, 0x18, 0, 0, 0)
        pairs.sort(key=lambda x: x[0])
        drec = bytearray(24)
        struct.pack_into('<I', drec, 0, stype)
        pb = last_block(s.p, T_PAIR)
        set_arr(s.p, drec, 0x08, pb, append(s.p, pb, b''.join(struct.pack('<II', i, m) for i, m in pairs)), len(pairs))
        for m, size, data, what in ((R_TPL, 40, rec, 'ShopTemplate'), (R_DEF, 24, drec, 'ShopDefaultInventory')):
            recs = s.records(m, size)
            rb = recs[0][0]
            assert all(b == rb for b, _ in recs) and all(o == recs[0][1] + i * size for i, (_, o) in enumerate(recs))
            idx = sum(1 for b, o in recs if u32(B[b], o) < stype)
            insert(s.p, rb, recs[0][1] + idx * size, bytes(data))
            struct.pack_into('<HH', B[s.rb], s.ro + m + 8, len(recs) + 1, len(recs) + 1)   # ref (and its flags) kept
            log.append(f'{what} {stype:08X} inserted at index {idx} ({len(recs)} -> {len(recs) + 1})')
        log.append(f'new shop type {stype:08X} from {src:08X}: {stats[0]} nodes, {stats[1]} entries, '
                   f'{len(pairs)} default stock pairs, {len({i for i, _ in pairs})} distinct items')

    def new_store(s, store, stype, log):
        recs = s.records(R_INV, 40)
        B = s.p.bdata
        if any(u32(B[b], o) == store for b, o in recs):
            raise SystemExit(f'store {store:08X} has a ShopInventory record already')
        if not any(u32(B[b], o) == stype for b, o in s.records(R_DEF, 24)):
            raise SystemExit(f'no ShopDefaultInventory {stype:08X}: make the shop type first (--new-type)')
        rb = recs[0][0]
        assert all(b == rb for b, _ in recs) and all(o == recs[0][1] + i * 40 for i, (_, o) in enumerate(recs))
        idx = sum(1 for b, o in recs if u32(B[b], o) < store)
        insert(s.p, rb, recs[0][1] + idx * 40, struct.pack('<II32x', store, stype))
        struct.pack_into('<HH', B[s.rb], s.ro + R_INV + 8, len(recs) + 1, len(recs) + 1)
        log.append(f'ShopInventory {store:08X} (type {stype:08X}, empty lists) inserted at index {idx} '
                   f'({len(recs)} -> {len(recs) + 1})')

    def new_grid(s, stype, parent, key, after, log, kind=0x89BA4F9A):
        """NEW SECTION (2026-12-13, outfit-entry-test-2): an empty grid node (kind 89BA4F9A, every other field 0, the
        shape of the game's untabbed grids, e.g. Accessories / Watches before tabwrite) added as a child of `parent`
        in `stype`'s tree, after the child `after` (None = last). Stock it afterwards with a stock.tsv line naming
        `key` as the leaf. The node's name = the text of `key` in idb_shop_menu (the game names a node by its key):
        pick a key the game already has a text for (e.g. 5F01CF25 "Gloves"), or add one to our menu text table.
        kind (2026-12-14, pack round 3): another node kind, e.g. B9FDE434 = a LIST whose children show as a sub menu
        (Accessories / Gloves as a list holding the grid Gloves / Costume). Default 89BA4F9A as before."""
        B = s.p.bdata
        nodes = s.nodes(stype)
        if any(n[2] == key for n in nodes):
            raise SystemExit(f'node {key:08X} is in {stype:08X} already')
        hit = [n for n in nodes if n[2] == parent]
        if not hit:
            raise SystemExit(f'no node {parent:08X} in {stype:08X}')
        pb_, po_ = hit[0][0], hit[0][1]
        if arr(B[pb_], po_ + 0x28)[1]:
            raise SystemExit(f'node {parent:08X} holds entries: not a branch')
        r, n, _ = arr(B[pb_], po_ + 0x18)
        refs = []
        if n:
            kb, ko = s.p.ref(r)
            refs = [u64(B[kb], ko + 8 * i) for i in range(n)]
        keys = [u32(B[x[0]], x[1]) for x in (s.p.ref(q) for q in refs)]
        at = len(refs) if after is None else 0 if after == 0 else keys.index(after) + 1   # after 0 = first (2026-12-14)
        NB, RB = last_block(s.p, 0x89140876), last_block(s.p, 7)
        no = append(s.p, NB, struct.pack('<II48x', key, kind))
        refs.insert(at, s.p.mkref(NB, no))
        set_arr(s.p, B[pb_], po_ + 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in refs)), len(refs))
        what = 'grid' if kind == 0x89BA4F9A else f'node (kind {kind:08X})'
        log.append(f'{TYPES.get(stype, f"{stype:08X}")}: node {parent:08X} + {what} {key:08X} at child {at} ({n} -> {n + 1})')

    def dump(s):
        out = []
        for bi, o in s.records(R_TPL, 40):
            st = u32(s.p.bdata[bi], o)
            for nb, no, key, path in s.nodes(st):
                for it in s.entries(nb, no):
                    out.append(f'leaf\t{st:08X}\t{key:08X}\t{it:08X}')
        for bi, o in s.records(R_DEF, 24):
            st = u32(s.p.bdata[bi], o)
            out += [f'default\t{st:08X}\t{i:08X}\t{m:08X}' for i, m in s.pairs(bi, o + 8)]
        for bi, o in s.records(R_INV, 40):
            sid, st = u32(s.p.bdata[bi], o), u32(s.p.bdata[bi], o + 4)
            out += [f'include\t{st:08X}\t{sid:08X}\t{i:08X}\t{m:08X}' for i, m in s.pairs(bi, o + 8)]
            out += [f'exclude\t{st:08X}\t{sid:08X}\t{i:08X}\t{m:08X}' for i, m in s.pairs(bi, o + 0x18)]
        return out


def h(x):
    return int(x, 16) if x.lower().startswith('0x') or (len(x) == 8 and all(c in '0123456789abcdefABCDEF' for c in x)) \
        else joaat(x)


def main(a):
    if a[0] == '--dump':
        open(a[2], 'w', encoding='utf-8', newline='\n').write('\n'.join(Shop(open(a[1], 'rb').read()).dump()) + '\n')
        return
    if a[0] == '--roundtrip':
        raw = open(a[1], 'rb').read()
        print('round trip byte-identical:', Shop(raw).p.build() == raw)
        return
    if a[0] == '--new-type':
        sh, log = Shop(open(a[1], 'rb').read()), []
        keep = set()
        for ln in open(a[5], encoding='utf-8'):
            ln = ln.split('#')[0].split()
            if ln:
                keep.add(int(ln[0], 16))
        tabs = {h(x) for w in a[6:] if w.startswith('--keep-tabs=') for x in w[12:].split(',')}     # lists that keep their tabs
        sh.new_type(h(a[3]), h(a[4]), keep, '--flatten-tabs' in a[6:], log, tabs)
        print('\n'.join(log))
        open(a[2], 'wb').write(sh.p.build())
        print('wrote', a[2])
        return
    if a[0] == '--new-grid':
        kind = 0x89BA4F9A
        if '--kind' in a:   # optional, anywhere after --new-grid (2026-12-14)
            i = a.index('--kind'); kind = int(a[i + 1], 16); a = a[:i] + a[i + 2:]
        sh, log = Shop(open(a[1], 'rb').read()), []
        sh.new_grid(h(a[3]), h(a[4]), h(a[5]), h(a[6]) if len(a) > 6 else None, log, kind)
        print('\n'.join(log))
        open(a[2], 'wb').write(sh.p.build())
        print('wrote', a[2])
        return
    if a[0] == '--new-grids':   # <in> <out> <list.tsv>: every line of the list as one --new-grid, in one program
        raw, log = open(a[1], 'rb').read(), []
        for ln in open(a[3], encoding='utf-8'):
            x = ln.split('#')[0].split()
            if not x:
                continue
            kind = 0x89BA4F9A
            if '--kind' in x:
                i = x.index('--kind'); kind = int(x[i + 1], 16); x = x[:i] + x[i + 2:]
            sh = Shop(raw)          # read again for each line, exactly as one call per line does
            sh.new_grid(h(x[0]), h(x[1]), h(x[2]), h(x[3]) if len(x) > 3 else None, log, kind)
            raw = sh.p.build(False)
        raw = Shop(raw).p.build()   # the checksum once, at the end
        print('\n'.join(log))
        open(a[2], 'wb').write(raw)
        print('wrote', a[2])
        return
    if a[0] == '--new-store':
        sh, log = Shop(open(a[1], 'rb').read()), []
        rest = a[3:]
        assert rest and len(rest) % 2 == 0, 'give <store> <type> pairs'
        for i in range(0, len(rest), 2):
            sh.new_store(h(rest[i]), h(rest[i + 1]), log)
        print('\n'.join(log))
        open(a[2], 'wb').write(sh.p.build())
        print('wrote', a[2])
        return
    batch = '--batch' in a              # 2026-12-14: one write per leaf / pair list (Shop.add_many)
    a = [x for x in a if x != '--batch']
    sh, log = Shop(open(a[0], 'rb').read()), []
    lines = []
    for ln in open(a[2], encoding='utf-8'):
        ln = ln.split('#')[0].split()
        if not ln:
            continue
        store = 'default' if ln[1] == 'default' else int(ln[1], 16)
        lines.append((h(ln[0]), store, int(ln[2], 16), None if ln[3] == '-' else int(ln[3], 16)))
    if batch:
        sh.add_many(lines, log)
    for x in ([] if batch else lines):
        sh.add(*x, log)
    print('\n'.join(log))
    open(a[1], 'wb').write(sh.p.build())
    print('wrote', a[1])


if __name__ == '__main__':
    main(sys.argv[1:])
