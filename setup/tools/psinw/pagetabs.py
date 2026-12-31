r"""pagetabs.py: tabs inside the long lists of our own page (C5EC48EB Jason, 424C6125 Lucia).

    python -I pagetabs.py <in shop.zmt> <out.zmt> <out labels.json> [<page_tabs.tsv>]
    python -I pagetabs.py --check <in shop.zmt> <out.zmt> <out labels.json> [<page_tabs.tsv>]

Runs after splitwrite.py. First page_moves.tsv next to the table, when there is one (who, id, from, to, after): a piece goes from one
list of the page to another, behind the piece `after` ('-' = at the end); only the list changes, never the id (from = to: only its place in the list). A piece that is not on
this page is passed over ('^' = in front). A list may run empty only when page_lists.tsv says remove. Then the tabs. page_tabs.tsv: who, leaf, list, tab, id (id = one piece or outfit; tab order = order of first
appearance). A list is a grid (kind 89BA4F9A); with tabs it holds no pieces itself, its children of kind 70734FA0 do (as the
game's Tops / T-Shirts and our Police list). Pieces keep the order they had in the list. A tab none of whose pieces is on
this page is not made; a list of which only one tab is left stays a plain list. Keys: joaat("ws_tab_<jason|lucia>_<leaf>_<n>").
The stock pairs {item, leaf} follow. Last page_lists.tsv, when there is one (who, leaf, do, name): remove = the emptied list goes; name = a new name
under a key of our own, joaat("ws_list_<who>_<leaf>"), because the old key can be the game's own and stand in the home wardrobe
too; hoist = the sub menu above holds only this list: it becomes the list itself and takes its tabs. The home wardrobe trees are not touched. labels.json goes to textwrite.py add."""
import csv, json, os, struct, sys
TOOLS = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TOOLS)
HERE = os.path.join(os.path.dirname(os.path.dirname(TOOLS)), 'recipe', 'shop')
from storewrite import Shop, R_INV, R_TPL, T_PAIR, T_ENTRY, joaat
from psinedit import arr, append, set_arr, last_block
from psin import u32
GRID, TAB = 0x89BA4F9A, 0x70734FA0
TYPES = {'Jason': 0xC5EC48EB, 'Lucia': 0x424C6125}


def load(tsv):
    """{(tree, leaf): (who, list, [tab names], {item: tab name})}"""
    out = {}
    for r in csv.DictReader(open(tsv, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
        w = out.setdefault((TYPES[r['who']], int(r['leaf'], 16)), (r['who'], r['list'], [], {})); i = int(r['id'], 16)
        assert i not in w[3], f"{r['who']} {r['list']}: {r['id']} twice"
        if r['tab'] not in w[2]: w[2].append(r['tab'])
        w[3][i] = r['tab']
    return out


def plan(s, want):
    """[(tree, leaf, block, offset, [(tab key, name, [entry bytes])])], lists left plain"""
    out, plain = [], []; B = s.p.bdata; types = [u32(B[b], o) for b, o in s.records(R_TPL, 40)]; nodes = {t: s.nodes(t) for t in types}
    used = {n[2] for t in types for n in nodes[t]}; other = {(n[0], n[1]) for t in types if t not in TYPES.values() for n in nodes[t]}
    for (t, leaf), (who, path, names, to) in want.items():
        hit = [n for n in nodes[t] if n[2] == leaf]; assert len(hit) == 1, f'{who} {path}: {len(hit)} lists with key {leaf:08X}'
        nb, no = hit[0][:2]; assert (nb, no) not in other, f'{who} {path}: node shared with another tree'
        assert u32(B[nb], no + 4) == GRID and not arr(B[nb], no + 0x18)[1], f'{who} {path}: not a plain list'
        r, n, _ = arr(B[nb], no + 0x28); assert n, f'{who} {path}: empty'; eb, eo = s.p.ref(r)
        ents = [bytes(B[eb][eo + 24 * i:eo + 24 * i + 24]) for i in range(n)]
        miss = [f'{u32(e, 0):08X}' for e in ents if u32(e, 0) not in to]; assert not miss, f'{who} {path}: {len(miss)} pieces without a tab: {miss[:8]}'
        parts = [(joaat(f'ws_tab_{who.lower()}_{leaf:08x}_{i}'), nm, [e for e in ents if to[u32(e, 0)] == nm]) for i, nm in enumerate(names)]
        parts = [p for p in parts if p[2]]
        if len(parts) < 2: plain.append(f'{who} {path}'); continue
        for k, _, _ in parts: assert k not in used, f'key {k:08X} taken'; used.add(k)
        assert sum(len(p[2]) for p in parts) == n and len(parts) <= 8; out.append((t, leaf, nb, no, parts))
    return out, plain


def load_moves(tsv):
    p = os.path.join(os.path.dirname(tsv), 'page_moves.tsv'); out = {t: [] for t in TYPES.values()}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            out[TYPES[r['who']]].append((int(r['id'], 16), int(r['from'], 16), int(r['to'], 16), None if r['after'] == '-' else '^' if r['after'] == '^' else int(r['after'], 16)))
    for t, l in out.items(): assert len({m[0] for m in l}) == len(l), f'{t:08X}: a piece moved twice'
    return out


def load_lists(tsv):
    """{tree: {leaf: (do, name, own key)}}"""
    p = os.path.join(os.path.dirname(tsv), 'page_lists.tsv'); out = {t: {} for t in TYPES.values()}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            k = int(r['leaf'], 16); assert r['do'] in ('remove', 'name', 'hoist') and k not in out[TYPES[r['who']]], r
            out[TYPES[r['who']]][k] = (r['do'], r['name'], joaat(f"ws_list_{r['who'].lower()}_{k:08x}"))
    return out


def moved_lists(lists, mv):
    """{leaf: [item, ...]} after the moves, [(item, from, to)] that were done; entries are looked up by item"""
    new, done = {k: list(v) for k, v in lists.items()}, []
    for i, a, b, after in mv:
        assert a in new and b in new, f'{i:08X}: no such list {a:08X} / {b:08X}'
        if i not in new[a]: continue
        new[a].remove(i); assert i not in new[b], f'{i:08X} is in {b:08X} already'
        at = 0 if after == '^' else new[b].index(after) + 1 if after in new[b] else len(new[b]); new[b].insert(at, i); done.append((i, a, b))
    return new, done


def move(s, mv, ls):
    """write the moves into both page trees and their stock lists; -> number of pieces moved"""
    B = s.p.bdata; n_all = 0
    for t, l in mv.items():
        if not l: continue
        node, ent = {}, {}
        for nb, no, k, _ in s.nodes(t):
            r, n, _ = arr(B[nb], no + 0x28); node[k] = (nb, no)
            if n: eb, eo = s.p.ref(r)
            ent[k] = [bytes(B[eb][eo + 24 * i:eo + 24 * i + 24]) for i in range(n)]
        old = {k: [u32(e, 0) for e in v] for k, v in ent.items()}; new, done = moved_lists(old, l); by = {(k, u32(e, 0)): e for k, v in ent.items() for e in v}
        src = {(b, i): a for i, a, b in done}; n_all += sum(a != b for _, a, b in done)
        for k in {x for d in done for x in d[1:]}:
            gone = ls[t].get(k, ('',))[0] == 'remove'; assert bool(new[k]) != gone, f'{t:08X}: list {k:08X}: ' + ('not empty, but marked remove' if gone else 'runs empty')
            if gone: set_arr(s.p, B[node[k][0]], node[k][1] + 0x28, 0, 0, 0); continue
            assert u32(B[node[k][0]], node[k][1] + 4) in (GRID, TAB) and old[k], f'{k:08X}: not a list with pieces'
            EB = last_block(s.p, T_ENTRY); raw = b''.join(by[src.get((k, i), k), i] for i in new[k]); set_arr(s.p, B[node[k][0]], node[k][1] + 0x28, EB, append(s.p, EB, raw), len(new[k]))
        to = {(i, a): b for i, a, b in done}; rb, ro, _ = s.stock_record(t, 'default'); left = dict(to); out = []
        for i, k in s.pairs(rb, ro): left.pop((i, k), 0); out.append((i, to.get((i, k), k)))
        assert not left, f'{t:08X}: {len(left)} moved pieces not in the stock list'; assert len(set(out)) == len(out)
        pb = last_block(s.p, T_PAIR); set_arr(s.p, B[rb], ro, pb, append(s.p, pb, b''.join(struct.pack('<II', *x) for x in out)), len(out))
        for bi, o in s.records(R_INV, 40):
            if u32(B[bi], o + 4) == t: assert not any((i, k) in to for m in (8, 0x18) for i, k in s.pairs(bi, o + m)), 'a store list names a moved piece'
    return n_all


def relist(s, ls):
    """page_lists.tsv: remove, name, hoist; -> labels of the renamed lists"""
    B = s.p.bdata; labels = {}; every = {n[2] for b, o in s.records(R_TPL, 40) for n in s.nodes(u32(B[b], o))}
    def kids(nb, no):
        r, n, _ = arr(B[nb], no + 0x18); kb, ko = s.p.ref(r) if n else (0, 0); return [struct.unpack_from('<Q', B[kb], ko + 8 * i)[0] for i in range(n)]
    for t, l in ls.items():
        ren = {}
        for k, (do, name, own) in l.items():
            N = s.nodes(t); hit = [n for n in N if n[2] == k]; assert len(hit) == 1, f'{t:08X}: {len(hit)} lists {k:08X}'
            nb, no, _, path = hit[0]; pb, po = next((n[0], n[1]) for n in N if list(n[3]) == list(path[:-1]))
            if do == 'name': assert own not in every, f'key {own:08X} taken'; every.add(own); struct.pack_into('<I', B[nb], no, own); labels[f'0x{own:08X}'] = name; ren[k] = own; continue
            ch = kids(pb, po)
            if do == 'remove':
                assert not kids(nb, no) and not s.entries(nb, no), f'{k:08X}: not empty'; left = [q for q in ch if s.p.ref(q) != (nb, no)]; assert left and len(left) == len(ch) - 1
                RB = last_block(s.p, 7); set_arr(s.p, B[pb], po + 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in left)), len(left))
            else:
                mine = kids(nb, no); assert len(ch) == 1 and mine and not s.entries(nb, no) and u32(B[pb], po + 4) == 0xB9FDE434, f'{k:08X}: cannot take the place of its sub menu'
                RB = last_block(s.p, 7); struct.pack_into('<I', B[pb], po + 4, GRID); set_arr(s.p, B[pb], po + 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in mine)), len(mine))
        rb, ro, _ = s.stock_record(t, 'default'); st = s.pairs(rb, ro); away = {k for k, v in l.items() if v[0] != 'name'}; assert not any(k in away for _, k in st), 'a stock pair names a list that is gone'
        for bi, o in s.records(R_INV, 40):
            if u32(B[bi], o + 4) == t: assert not any(k in l for m in (8, 0x18) if (bi, o + m) != (rb, ro) for _, k in s.pairs(bi, o + m)), 'a store list names a list that changes'
        if any(k in ren for _, k in st): pb = last_block(s.p, T_PAIR); set_arr(s.p, B[rb], ro, pb, append(s.p, pb, b''.join(struct.pack('<II', i, ren.get(k, k)) for i, k in st)), len(st))
    return labels


def write(a):
    s = Shop(open(a[0], 'rb').read()); B = s.p.bdata; ls = load_lists(a[3]); nm_ = move(s, load_moves(a[3]), ls); todo, plain = plan(s, load(a[3])); labels, moved = {}, {t: {} for t in TYPES.values()}
    for t, leaf, nb, no, parts in todo:
        NB, RB, EB = last_block(s.p, 0x89140876), last_block(s.p, 7), last_block(s.p, T_ENTRY); refs = []
        for k, nm, part in parts:
            o = append(s.p, NB, struct.pack('<II48x', k, TAB)); set_arr(s.p, B[NB], o + 0x28, EB, append(s.p, EB, b''.join(part)), len(part))
            refs.append(s.p.mkref(NB, o)); labels[f'0x{k:08X}'] = nm
            for e in part: moved[t].setdefault((u32(e, 0), leaf), k)
        set_arr(s.p, B[nb], no + 0x28, 0, 0, 0); set_arr(s.p, B[nb], no + 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in refs)), len(refs))
    for t, mv in moved.items():
        rb, ro, _ = s.stock_record(t, 'default'); left = dict(mv); out = []
        for i, l in s.pairs(rb, ro): out.append((i, left.pop((i, l), mv.get((i, l), l))))
        assert not left, f'{t:08X}: {len(left)} moved pieces not in the stock list'
        pb = last_block(s.p, T_PAIR); set_arr(s.p, B[rb], ro, pb, append(s.p, pb, b''.join(struct.pack('<II', *x) for x in out)), len(out))
        old = {l for _, l in mv}
        for bi, o in s.records(R_INV, 40):
            if u32(B[bi], o + 4) == t: assert not any(l in old for m in (8, 0x18) for _, l in s.pairs(bi, o + m)), 'a store list names a list that has tabs now'
    nt_ = len(labels); labels.update(relist(s, ls))
    d = s.p.build(); open(a[1], 'wb').write(d); json.dump(labels, open(a[2], 'w', encoding='utf-8', newline='\n'), indent=1)
    if plain: print('one tab only, left plain: ' + '; '.join(plain))
    print(f'{nm_} pieces moved; {sum(map(len, ls.values()))} lists joined or renamed; {len(todo)} lists with {nt_} tabs, {sum(map(len, moved.values()))} pieces; wrote {a[1]} ({len(d)} bytes)')


def check(a):
    """read back on its own: the tree before with the table laid over it = the tree after"""
    s, q = (Shop(open(p, 'rb').read()) for p in a[:2]); lab = {int(k, 16): v for k, v in json.load(open(a[2], encoding='utf-8')).items()}
    want, moves, ls = load(a[3]), load_moves(a[3]), load_lists(a[3]); bad = []; nm_ = nt = nl = big = nr = 0; ty = lambda x: [u32(x.p.bdata[b], o) for b, o in x.records(R_TPL, 40)]
    if ty(s) != ty(q): bad.append('types differ')
    view = lambda x, t: [(tuple(n[3]), u32(x.p.bdata[n[0]], n[1] + 4), x.entries(*n[:2])) for n in x.nodes(t)]
    stock = lambda x, t: x.pairs(*x.stock_record(t, 'default')[:2])
    for t in ty(s):
        A, Z = view(s, t), view(q, t)
        if t not in TYPES.values():
            inv = lambda x: [sorted(x.pairs(b, o + m)) for b, o in x.records(R_INV, 40) if u32(x.p.bdata[b], o + 4) == t for m in (8, 0x18)]
            if A != Z or inv(s) != inv(q): bad.append(f'{t:08X} changed')
            continue
        new, done = moved_lists({p[-1]: e for p, _, e in A}, moves[t]); to = {(i, x): y for i, x, y in done}; nm_ += sum(a != b for _, a, b in done)
        if sorted(i for _, _, e in A for i in e) != sorted(i for v in new.values() for i in v): bad.append(f'{t:08X}: a piece lost or doubled')
        A = [(p, k, new[p[-1]]) for p, k, _ in A]; S = [(i, to.get((i, l), l)) for i, l in stock(s, t)]; exp, mv = [], {}
        for path, k, e in A:
            w = want.get((t, path[-1])); tabs = [(n, [i for i in e if w[3].get(i) == n]) for n in w[2]] if w else []; tabs = [x for x in tabs if x[1]]
            if len(tabs) < 2: exp.append((path, k, e)); continue
            nl += 1; exp.append((path, GRID, []))
            for n, l in tabs: exp.append((path + (n,), TAB, l)); nt += 1; big = max(big, len(l)); mv.update({(i, path[-1]): n for i in l})
        L = ls[t]; gone = {k for k, v in L.items() if v[0] == 'remove'}; up = {k for k, v in L.items() if v[0] == 'hoist'}; over = {p[:-1] for p, _, _ in exp if p[-1] in up}; nr += sum(v[0] == 'name' for v in L.values())
        if any(e for p, _, e in exp if p[-1] in gone): bad.append(f'{t:08X}: a removed list still holds pieces')
        exp = [(tuple(L[x][1] if x in L and L[x][0] == 'name' else x for x in p if x not in up), GRID if p in over else k, e) for p, k, e in exp if p[-1] not in gone and p[-1] not in up]
        if exp != [(tuple(lab.get(x, x) for x in p), k, e) for p, k, e in Z]: bad.append(f'{t:08X}: tree not as planned')
        keys = [n[2] for n in q.nodes(t)]; back = {v[2]: k for k, v in L.items() if v[0] == 'name'}
        if len(set(keys)) != len(keys): bad.append(f'{t:08X}: a key twice')
        if [(i, mv.get((i, l), l)) for i, l in S] != [(i, back.get(l, lab.get(l, l))) for i, l in stock(q, t)]: bad.append(f'{t:08X}: stock list not as planned')
        print(f'{t:08X}: {sum(len(x[2]) for x in A)} -> {sum(len(x[2]) for x in Z)} entries, {len(A)} -> {len(Z)} nodes')
    if nt + nr != len(lab): bad.append(f'{nt} tabs + {nr} names, {len(lab)} labels')
    print(f'{nm_} pieces moved; {nl} lists with {nt} tabs, largest {big}; ' + ('CHECK OK' if not bad else 'CHECK FAIL ' + '; '.join(bad))); return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]; c = a[:1] == ['--check']; a = a[1:] if c else a
    if len(a) < 3: sys.exit(__doc__)
    if len(a) < 4: a.append(os.path.join(HERE, 'page_tabs.tsv'))
    sys.exit(check(a) if c else write(a))
