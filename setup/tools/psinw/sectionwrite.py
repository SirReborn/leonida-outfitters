"""sectionwrite: OWN SUB-CATEGORIES in the wardrobe (user vision: Footwear / Boots > Cowboy Boots ...).

    python -I sectionwrite.py <catalog_shop_sp.zmt from shopwrite> <out.zmt> <labels out.json> <sections.tsv> <records.json>...

Run it after shopwrite and BEFORE tabwrite (tabwrite then gives the new sub-categories their "Wardrobe Studio" tab).
Rule: node +0x04 is the node's kind; 0xB9FDE434 = a list whose child
nodes are a sub menu, 0x89BA4F9A = a grid of pieces. In the wardrobe menus only, each section named in
sections.tsv (format: its header) that is a grid with pieces and no children becomes a list, and gets one child grid
per sub-category that has at least one piece, in the table's order; pieces keep their order. The item -> leaf maps
follow. New node keys: joaat("ws_sec_<section key hex>_<row number>"); their names go to <labels out.json> (merge
it with tabwrite's labels into the text table idb_shop_menu_wardrobe000).
A piece's name = the game's (itemnames.py); an added piece takes its template's (`like`).
"""
import glob, json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import u32, u64
from shopwrite import Shop, MENUS, MAPS, MENU_SZ, MENU_NODES, NODE_SZ, NODE_KIDS, NODE_ITEMS, ENTRY_SZ, MAP_SZ, MAP_PAIRS, PAIR_SZ
from catwrite import load_records
from tabwrite import joaat, GRID, NODE_T, ENTRY_T, REF_T

LIST = 0xB9FDE434
TEXT = os.environ['WS_GAME_TEXT']   # ws-setup: the game's text tables as JSON, converted from the player's game

# the sections of the table by the ids of their menu nodes: another mod may have changed the game's words (a translation), never these
SECTION_KEYS = {(0xBCBE8C8A, 0x70A02003): 'Footwear / Boots'}

def main():
    if len(sys.argv) < 6: sys.exit(__doc__)
    s = Shop(open(sys.argv[1], 'rb').read()); B = s.p.bdata
    rows = {}
    for ln in open(sys.argv[4], encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln.strip() or ln.startswith('#') or ln.startswith('section\t'): continue
        sec, name, match = (ln.split('\t') + ['', ''])[:3]
        rows.setdefault(sec.strip(), []).append((name.strip(), match.strip()))
    # ws-setup: rows match by id lists (sections_ids.tsv); piece names only for a regex row (none in this recipe)
    if any(m not in ('*',) and not m.startswith('id:') for r in rows.values() for _, m in r):
        import itemnames; names = {k: v[0] for k, v in itemnames.load().items()}
    else: names = {}
    like = {r['id']: r['like'] for _, r in load_records(sys.argv[5:])}
    def piece_name(i):
        seen = set()
        while i not in names and i in like and i not in seen: seen.add(i); i = like[i]
        return names.get(i, '')
    text = {}
    for f in glob.glob(os.path.join(glob.escape(TEXT), '**', '*.json'), recursive=True):
        if 'shop_menu' in f or 'global' in f:
            for k, v in json.load(open(f, encoding='utf-8')).items():
                if re.fullmatch(r'0x[0-9A-Fa-f]{8}', k): text.setdefault(int(k, 16), v)
    blk = lambda t: next(i for i, (bt, _) in enumerate(s.p.blocks) if bt == t)
    nbi, ebi, rbi = blk(NODE_T), blk(ENTRY_T), blk(REF_T)
    menus = {u32(B[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MENUS, MENU_SZ)}
    maps = {u32(B[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MAPS, MAP_SZ)}
    key = lambda n: u32(B[n[0]], n[1])
    kind = lambda n: u32(B[n[0]], n[1] + 4)
    labels, log, found = {}, [], set()
    for mid in sorted(s.wardrobe_menus()):
        if mid not in menus or mid not in maps: continue
        moved = {}
        todo = [(n, [], ()) for n in s.node_refs(menus[mid][0], menus[mid][1] + MENU_NODES)]
        seen = set()
        while todo:
            n, path, ids = todo.pop()
            if n in seen: continue
            seen.add(n)
            p = path + [text.get(key(n), f'[{key(n):08X}]')]
            kids = s.node_refs(n[0], n[1] + NODE_KIDS)
            ids += (key(n),)
            todo += [(k, p, ids) for k in kids]
            sec = SECTION_KEYS.get(ids[1:]) or ' / '.join(p[1:])     # without the top "Wardrobe"
            if sec not in rows: continue
            found.add(sec)
            ents = [s.raw(e, ENTRY_SZ) for e in s.elems(n[0], n[1] + NODE_ITEMS, ENTRY_SZ)]
            if kind(n) != GRID or kids or not ents:
                log.append(f'menu {mid:08X}: {sec}: kind {kind(n):08X}, {len(kids)} children, {len(ents)} pieces: LEFT ALONE'); continue
            parts = [[] for _ in rows[sec]]; lost = []
            for e in ents:
                i = u32(e, 0); nm = piece_name(i)
                for r, (_, m) in enumerate(rows[sec]):
                    if m == '*' or (m.startswith('id:') and f'{i:08X}' in m[3:].upper().replace(' ', '').split(',')) \
                       or (m != '*' and not m.startswith('id:') and nm and re.search(m, nm, re.I)):
                        parts[r].append(e); break
                else: lost.append(i)
            assert not lost, f'{sec}: {len(lost)} pieces fit no row (add a "*" row): ' + ' '.join(f'{i:08X}' for i in lost[:8])
            new = []
            for r, part in enumerate(parts):
                if not part: continue
                k = joaat(f'ws_sec_{key(n):08x}_{r}'); labels[f'0x{k:08X}'] = rows[sec][r][0]
                node = bytearray(NODE_SZ); struct.pack_into('<II', node, 0, k, GRID)
                at = len(B[nbi]); B[nbi] += node
                s.put_arr(nbi, at + NODE_ITEMS, ebi, b''.join(part), len(part), 0)
                new.append((nbi, at))
                for e in part: moved[u32(e, 0)] = k
            struct.pack_into('<I', B[n[0]], n[1] + 4, LIST)
            struct.pack_into('<QHH', B[n[0]], n[1] + NODE_ITEMS, 0, 0, 0)
            s.put_arr(n[0], n[1] + NODE_KIDS, rbi, b''.join(struct.pack('<Q', s.p.mkref(k[0], k[1])) for k in new), len(new), 0)
            log.append(f'menu {mid:08X}: {sec}: ' + ', '.join(f'{rows[sec][r][0]} {len(pt)}' for r, pt in enumerate(parts) if pt))
        if moved:
            mloc = maps[mid]
            locs = s.elems(mloc[0], mloc[1] + MAP_PAIRS, PAIR_SZ)
            for l in locs:
                i = u32(B[l[0]], l[1])
                if i in moved: struct.pack_into('<I', B[l[0]], l[1] + 4, moved.pop(i))
            assert not moved, f'menu {mid:08X}: moved pieces missing from the map'
    for sec in rows:
        if sec not in found: log.append(f'{sec}: NOT FOUND in any wardrobe menu')
    out = s.p.build()
    open(sys.argv[2], 'wb').write(out)
    json.dump(labels, open(sys.argv[3], 'w', encoding='utf-8'), indent=1)
    for l in log: print(l)
    print(f'{len(labels)} sub-category nodes; wrote {sys.argv[2]} ({len(out)} bytes), {sys.argv[3]}')

if __name__ == '__main__':
    main()
