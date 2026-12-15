"""tabwrite: give every wardrobe section that holds ADDED pieces a "Wardrobe Studio" tab (user vision 2026-12-12).

    python -I tabwrite.py <catalog_shop_sp.zmt from shopwrite> <out.zmt> <labels out.json> <records.json>...

Rule found in the game's data (handoff/wardrobe-menu-sections.md, "Tabs"): node +0x04 (`_0xA302AB2E`) is the node's
KIND. 0x89BA4F9A = a grid; a grid whose children are nodes of kind 0x70734FA0 shows them as TABS (Tops / T-Shirts:
Plain, Brands ...); 0xB9FDE434 = a list whose children are a sub menu (Bottoms / Shorts).

In the wardrobe menus only (top node menu_wardrobe), for each node holding items of the record files:
  - a TAB (kind 70734FA0): the added items move to ONE new tab of its parent grid, "Wardrobe Studio";
  - a GRID with items and no children (kind 89BA4F9A): it gets two tabs, "Default" (its own items) and
    "Wardrobe Studio" (the added ones), and holds no items itself any more (as the game's tabbed grids);
  - any other kind: left alone (reported).
The item -> leaf maps follow. New node keys: joaat("ws_default_<grid key hex>") / joaat("ws_added_<grid key hex>");
their texts go to <labels out.json> for a text table idb_shop_menu_wardrobe000 (the game names a node by its key in
idb_shop_menu). New nodes are appended to the node block, new arrays to the end of their blocks (packed).
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import u16, u32, u64
from shopwrite import Shop, MENUS, MAPS, MENU_SZ, MENU_NODES, NODE_SZ, NODE_KIDS, NODE_ITEMS, ENTRY_SZ, MAP_SZ, MAP_PAIRS, PAIR_SZ
from catwrite import load_records

GRID, TAB = 0x89BA4F9A, 0x70734FA0
NODE_T, ENTRY_T, REF_T = 0x89140876, 0x2A3854F6, 7
NAME_DEFAULT, NAME_ADDED = 'Default', 'Wardrobe Studio'

def joaat(k):
    h = 0
    for c in k.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; h = (h + (h << 15)) & 0xFFFFFFFF
    return h

def main():
    if len(sys.argv) < 5: sys.exit(__doc__)
    s = Shop(open(sys.argv[1], 'rb').read())
    ours = {r['id'] for _, r in load_records(sys.argv[4:])}
    blk = lambda t: next(i for i, (bt, _) in enumerate(s.p.blocks) if bt == t)
    nbi, ebi, rbi = blk(NODE_T), blk(ENTRY_T), blk(REF_T)
    B = s.p.bdata
    menus = {u32(B[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MENUS, MENU_SZ)}
    maps = {u32(B[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MAPS, MAP_SZ)}
    labels, log = {}, []

    def new_node(key, entries):
        n = bytearray(NODE_SZ)
        struct.pack_into('<II', n, 0, key, TAB)
        at = len(B[nbi]); B[nbi] += n
        if entries: s.put_arr(nbi, at + NODE_ITEMS, ebi, b''.join(entries), len(entries), 0)
        return (nbi, at)
    def set_items(n, entries):
        if entries: s.put_arr(n[0], n[1] + NODE_ITEMS, ebi, b''.join(entries), len(entries), u64(B[n[0]], n[1] + NODE_ITEMS))
        else: struct.pack_into('<QHH', B[n[0]], n[1] + NODE_ITEMS, 0, 0, 0)
    def set_kids(n, kids):
        data = b''.join(struct.pack('<Q', s.p.mkref(k[0], k[1])) for k in kids)
        s.put_arr(n[0], n[1] + NODE_KIDS, rbi, data, len(kids), u64(B[n[0]], n[1] + NODE_KIDS))
    def entries(n): return [s.raw(e, ENTRY_SZ) for e in s.elems(n[0], n[1] + NODE_ITEMS, ENTRY_SZ)]
    key = lambda n: u32(B[n[0]], n[1])
    kind = lambda n: u32(B[n[0]], n[1] + 4)

    for mid in sorted(s.wardrobe_menus()):
        if mid not in menus or mid not in maps: continue
        parent, order, todo = {}, [], [(n, None) for n in s.node_refs(menus[mid][0], menus[mid][1] + MENU_NODES)]
        while todo:
            n, p = todo.pop()
            if n in parent: continue
            parent[n] = p; order.append(n)
            todo += [(k, n) for k in s.node_refs(n[0], n[1] + NODE_KIDS)]
        moved, plan = {}, {}   # item -> new leaf key ; grid node -> {'tabs': [existing tab nodes], 'added': [entries], 'own': entries or None}
        for n in order:
            ents = entries(n)
            mine = [e for e in ents if u32(e, 0) in ours]
            if not mine: continue
            rest = [e for e in ents if u32(e, 0) not in ours]
            if kind(n) == TAB and parent[n] is not None and kind(parent[n]) == GRID:
                g = plan.setdefault(parent[n], {'added': [], 'own': None})
                g['added'] += mine
                set_items(n, rest)
            elif kind(n) == GRID and not s.node_refs(n[0], n[1] + NODE_KIDS):
                g = plan.setdefault(n, {'added': [], 'own': None})
                g['added'] += mine; g['own'] = rest
            else:
                log.append(f'menu {mid:08X}: node {key(n):08X} kind {kind(n):08X} holds {len(mine)} added item(s): LEFT ALONE')
        for g, d in plan.items():
            gk = key(g)
            ka = joaat(f'ws_added_{gk:08x}'); labels[f'0x{ka:08X}'] = NAME_ADDED
            kids = s.node_refs(g[0], g[1] + NODE_KIDS)
            assert all(key(k) != ka for k in kids), 'run on a file that already has the tabs'
            if d['own'] is not None:
                kd = joaat(f'ws_default_{gk:08x}'); labels[f'0x{kd:08X}'] = NAME_DEFAULT
                kids = [new_node(kd, d['own'])]
                for e in d['own']: moved[u32(e, 0)] = kd
                set_items(g, [])
            kids = kids + [new_node(ka, d['added'])]
            for e in d['added']: moved[u32(e, 0)] = ka
            set_kids(g, kids)
            log.append(f'menu {mid:08X}: grid {gk:08X}: ' + (f'Default {len(d["own"])} + ' if d['own'] is not None else f'{len(kids) - 1} tabs + ') + f'Wardrobe Studio {len(d["added"])}')
        mloc = maps[mid]
        x, cnt, r = s.arr(mloc[0], mloc[1] + MAP_PAIRS)
        pairs = {}
        for l in s.elems(mloc[0], mloc[1] + MAP_PAIRS, PAIR_SZ): pairs[u32(B[l[0]], l[1])] = u32(B[l[0]], l[1] + 4)
        miss = [i for i in moved if i not in pairs]
        assert not miss, f'menu {mid:08X}: {len(miss)} moved items not in the map'
        pairs.update(moved)
        data = b''.join(struct.pack('<II', k, pairs[k]) for k in sorted(pairs))
        for i, l in enumerate(s.elems(mloc[0], mloc[1] + MAP_PAIRS, PAIR_SZ)):   # same count: rewrite in place
            B[l[0]][l[1]:l[1] + PAIR_SZ] = data[i * PAIR_SZ:(i + 1) * PAIR_SZ]
    out = s.p.build()
    open(sys.argv[2], 'wb').write(out)
    json.dump(labels, open(sys.argv[3], 'w', encoding='utf-8'), indent=1)
    for l in log: print(l)
    print(f'{len(labels)} new tab nodes keys; wrote {sys.argv[2]} ({len(out)} bytes), {sys.argv[3]}')

if __name__ == '__main__':
    main()
