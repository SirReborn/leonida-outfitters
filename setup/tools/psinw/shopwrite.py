"""shopwrite: the game's catalog_shop_sp.zmt + record files -> a catalog_shop_sp.zmt that files each record's item
in the same menu sections as its template.

    python -I shopwrite.py [--wardrobe] <game catalog_shop_sp.zmt> <out.zmt> <records.json>...

--wardrobe: file only into the wardrobe menus (trees whose top node is menu_wardrobe: 18A93C8A, 584369CB = Jason's,
78A16518, D1F7F979), never into a store menu, so an added piece is not put on sale anywhere.

Same record files as catwrite.py ({"items": [{"id", "like"}]}). The wardrobe sorts owned items into its sections
through this file (handoff/catalog-route-log.md, 21:15): menus (root 0x21102E94, struct 0xA0FDCBA2 {u32 id, node
refs 0x60744126}) are trees of nodes (0x89140876 {u32 key, child refs 0x60744126 at +0x18, items 0x4DF9D633 at +0x28
= inline 0x2A3854F6 {u32 item, ...}}); per menu, a map (root 0xE85AA04F, struct 0xBE8EEB8D {u32 menu id, 0xA8A86A60 =
SORTED inline 0xCD89D43A {u32 item, u32 leaf node key}}). 0x8B4AFEEF = joaat("menu_wardrobe").

For every menu whose map holds the template: the new id goes into the map (sorted) with the template's leaf, and a
copy of the template's entry (key = new id) goes at the end of that leaf node's item list. A changed array is written
as a new copy at the end of its block (packed: no padding) and its {ref, count, capacity} repointed, so nothing else moves. Ids already in a
map are left alone (dedup, like catwrite).
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, SIZE, u16, u32, u64
from catwrite import load_records

ROOT, MENUS, MAPS = 0xCBAF3E8B, 0x10, 0x20      # root offsets of the menu and map arrays (type 82)
MENU_SZ, MENU_NODES = 40, 0x08                    # 0xA0FDCBA2
NODE_SZ, NODE_KIDS, NODE_ITEMS = 56, 0x18, 0x28   # 0x89140876
ENTRY_SZ = 24                                     # 0x2A3854F6
MAP_SZ, MAP_PAIRS = 24, 0x08                      # 0xBE8EEB8D
PAIR_SZ = 8                                       # 0xCD89D43A
MENU_WARDROBE = 0x8B4AFEEF                        # joaat("menu_wardrobe"): key of a wardrobe tree's top node


class Shop:
    def __init__(s, data):
        s.p = Psin(data)
        t, s.rbi, s.roff = s.p.at(s.p.root_ref)
        assert t == ROOT, f'root type {t:08X}: not a catalog_shop_sp'

    # an array header (type 82) at (block, offset): u64 ref, u16 count, u16 capacity
    def arr(s, bi, off):
        b = s.p.bdata[bi]
        r, n = u64(b, off), u16(b, off + 8)
        x = s.p.ref(r)
        return (None, 0, r) if x is None or n == 0 else (x, n, r)

    def elems(s, bi, off, size):
        x, n, _ = s.arr(bi, off)
        return [] if x is None else [(x[0], x[1] + i * size) for i in range(n)]

    def raw(s, loc, size):
        return bytes(s.p.bdata[loc[0]][loc[1]:loc[1] + size])

    def put_arr(s, bi, off, elem_bi, data, n, old_ref):
        # PACKED, no padding: the game relocates each block in place as a packed array of its type (catwrite.append)
        b = s.p.bdata[elem_bi]
        t = s.p.blocks[elem_bi][0]
        st = s.p.structs[t][0] if t in s.p.structs else SIZE[t]
        assert len(b) % st == 0 and len(data) % st == 0, f'block {elem_bi}: not whole elements of {st}'
        at = len(b)
        b += data
        struct.pack_into('<QHH', s.p.bdata[bi], off, s.p.mkref(elem_bi, at, old_ref), n, n)

    def node_refs(s, bi, off):
        """The nodes an array of node references (type 7 elements) points at."""
        out = []
        for loc in s.elems(bi, off, 8):
            x = s.p.ref(u64(s.p.bdata[loc[0]], loc[1]))
            if x is not None:
                out.append(x)
        return out

    def nodes(s, menu_loc):
        """Every node of a menu tree, depth first: (block, offset)."""
        out, todo, seen = [], s.node_refs(menu_loc[0], menu_loc[1] + MENU_NODES), set()
        while todo:
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            out.append(n)
            todo += s.node_refs(n[0], n[1] + NODE_KIDS)
        return out

    def wardrobe_menus(s):
        out = set()
        for l in s.elems(s.rbi, s.roff + MENUS, MENU_SZ):
            tops = [u32(s.p.bdata[n[0]], n[1]) for n in s.node_refs(l[0], l[1] + MENU_NODES)]
            if tops == [MENU_WARDROBE]:
                out.add(u32(s.p.bdata[l[0]], l[1]))
        return out

    def add(s, records, only=None):
        menus = {u32(s.p.bdata[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MENUS, MENU_SZ)}
        maps = {u32(s.p.bdata[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MAPS, MAP_SZ)}
        report, tree_cache = [], {}
        pending_pairs = {}   # map loc -> {item: leaf}
        pending_items = {}   # node loc -> [entry bytes]
        for mid, mloc in maps.items():
            pairs = {}
            for l in s.elems(mloc[0], mloc[1] + MAP_PAIRS, PAIR_SZ):
                b = s.p.bdata[l[0]]
                pairs[u32(b, l[1])] = u32(b, l[1] + 4)
            pending_pairs[mloc] = pairs
        sizes0 = {m: len(p) for m, p in pending_pairs.items()}
        for src, rec in records:
            new_id, like = rec['id'], rec['like']
            done = []
            for mid, mloc in maps.items():
                pairs = pending_pairs[mloc]
                if like not in pairs:
                    continue
                if only is not None and mid not in only:
                    done.append(f'{mid:08X}: store menu, left out')
                    continue
                if new_id in pairs:
                    done.append(f'{mid:08X}: already there')
                    continue
                leaf = pairs[like]
                pairs[new_id] = leaf
                if mid not in menus:
                    done.append(f'{mid:08X}: map only (no menu tree)')
                    continue
                if mid not in tree_cache:
                    tree_cache[mid] = s.nodes(menus[mid])
                hit = 0
                for n in tree_cache[mid]:
                    if u32(s.p.bdata[n[0]], n[1]) != leaf:
                        continue
                    ents = s.elems(n[0], n[1] + NODE_ITEMS, ENTRY_SZ)
                    keys = [u32(s.p.bdata[e[0]], e[1]) for e in ents] + \
                           [u32(x, 0) for x in pending_items.get(n, [])]
                    tmpl = next((e for e in ents if u32(s.p.bdata[e[0]], e[1]) == like), None)
                    if tmpl is None or new_id in keys:
                        continue
                    e = bytearray(s.raw(tmpl, ENTRY_SZ))
                    struct.pack_into('<I', e, 0, new_id)
                    assert u32(e, 8) == 0, 'runtime pointer set in the data'
                    pending_items.setdefault(n, []).append(bytes(e))
                    hit += 1
                done.append(f'{mid:08X}: leaf {leaf:08X}, {hit} node(s)')
            report.append(f'{new_id:08X} ({src}) like {like:08X}: ' + ('; '.join(done) if done else 'template in NO menu, SKIPPED'))
        # write: nodes' item lists, then the maps (sorted)
        for n, extra in pending_items.items():
            x, cnt, r = s.arr(n[0], n[1] + NODE_ITEMS)
            old = s.raw(x, cnt * ENTRY_SZ) if x else b''
            ebi = x[0] if x else next(i for i, (t, _) in enumerate(s.p.blocks) if t == 0x2A3854F6)
            s.put_arr(n[0], n[1] + NODE_ITEMS, ebi, old + b''.join(extra), cnt + len(extra), r)
        changed = []
        for mloc, pairs in pending_pairs.items():
            if len(pairs) == sizes0[mloc]:
                continue
            x, _, r = s.arr(mloc[0], mloc[1] + MAP_PAIRS)
            assert len(pairs) <= 0xFFFF
            data = b''.join(struct.pack('<II', k, pairs[k]) for k in sorted(pairs))
            s.put_arr(mloc[0], mloc[1] + MAP_PAIRS, x[0], data, len(pairs), r)
            changed.append(f'map {u32(s.p.bdata[mloc[0]], mloc[1]):08X}: {sizes0[mloc]} -> {len(pairs)}')
        return report, changed, sum(len(v) for v in pending_items.values())


def main():
    wardrobe = '--wardrobe' in sys.argv
    sys.argv = [a for a in sys.argv if a != '--wardrobe']
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    w = Shop(open(sys.argv[1], 'rb').read())
    only = w.wardrobe_menus() if wardrobe else None
    if wardrobe:
        print('wardrobe menus: ' + ' '.join(f'{m:08X}' for m in sorted(only)))
    report, changed, n_entries = w.add(load_records(sys.argv[3:]), only)
    data = w.p.build()
    open(sys.argv[2], 'wb').write(data)
    for line in report + changed:
        print(line)
    print(f'{n_entries} menu entries added; wrote {sys.argv[2]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
