r"""splitwrite.py: split the big lists of our own page menus (C5EC48EB Jason, 424C6125 Lucia), pack round 11.

    python -I splitwrite.py <in shop.zmt> <out.zmt> <out labels.json> [<split tsv>]
    python -I splitwrite.py --check <in shop.zmt> <out.zmt> <out labels.json> [<split tsv>]

Runs LAST on the shop file (after the --new-type steps and pageorder.py). split tsv (default split_pieces.tsv): who, list,
new list, id. Order of the new lists = order in split_order.txt; order of the pieces = as they stood in the old list.
A list inside a sub menu is replaced in place by its new lists, side by side; a list right under a section (Tops /
T-Shirts) becomes a sub menu (kind B9FDE434) holding them. Keys: joaat("ws_split_<jason|lucia>_<old key hex>_<n>") (both characters share some old keys). The type's stock
pairs {item, leaf} follow. The home wardrobe trees are not touched. labels.json goes to textwrite.py add (menu text)."""
import csv, json, os, struct, sys
from collections import Counter
TOOLS = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TOOLS)
HERE = os.path.join(os.path.dirname(os.path.dirname(TOOLS)), 'recipe', 'shop')
from storewrite import Shop, R_INV, R_TPL, T_PAIR, T_ENTRY, joaat
from psinedit import arr, append, set_arr, last_block
from psin import u32, u64
OWN = {'^Underwear': 0xD7A3592C}   # '^' = a list of its own next to the old one, with the game's own menu key and text (Jason's Underwear)
GRID, LIST = 0x89BA4F9A, 0xB9FDE434
TYPES = {'Jason': 0xC5EC48EB, 'Lucia': 0x424C6125}


MORE = False      # --game-page: the lists of the page that holds the game's own clothes too (game_page_split_*)


def files(name): return [os.path.join(HERE, name)] + ([os.path.join(HERE, 'game_page_' + name)] if MORE else [])


def lines(name): return [l for p in files(name) for l in open(p, encoding='utf-8')]


def table(name): return [r for p in files(name) for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)]


def rule_order():
    out, cur = {}, None
    for l in lines('split_order.txt'):
        l = l.rstrip('\n')
        if l.startswith('@'):
            who, path = l[1:].split(' ', 1); cur = out.setdefault((who, path.strip()), [])
        elif '\t' in l and not l.startswith('#'):
            n = l.split('\t')[0].strip()
            if n not in cur: cur.append(n)
    return out


def load(tsv):
    """(who, list) -> {item: new list}; leaf key of each old list from split_lists.tsv"""
    want, leaf = {}, {}
    for r in (table('split_pieces.tsv') if MORE else csv.DictReader(open(tsv, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)):
        want.setdefault((r['who'], r['list']), {})[int(r['id'], 16)] = r['new list']
    for r in table('split_lists.tsv'):
        p = r['path'].split(' / ', 1)[-1]
        if (r['who'], p) in want: leaf.setdefault((r['who'], p), set()).add(int(r['leaf'], 16))
    assert set(leaf) == set(want) and all(len(v) == 1 for v in leaf.values()), 'list without one leaf key'
    return want, {k: next(iter(v)) for k, v in leaf.items()}


def plan(s, want, leaf):
    """[(type, key, as_list, [(new key, name, [entry bytes])])]"""
    order, out = rule_order(), []
    for (who, path), to in want.items():
        t, key = TYPES[who], leaf[who, path]
        hit = [n for n in s.nodes(t) if n[2] == key]; assert len(hit) == 1, path
        nb, no, _, keys = hit[0]; B = s.p.bdata
        assert u32(B[nb], no + 4) == GRID and not arr(B[nb], no + 0x18)[1], f'{path}: not a plain list'
        r, n, _ = arr(B[nb], no + 0x28); eb, eo = s.p.ref(r)
        ents = [bytes(B[eb][eo + 24 * i:eo + 24 * i + 24]) for i in range(n)]
        miss = [f'{u32(e, 0):08X}' for e in ents if u32(e, 0) not in to]
        assert not miss, f'{who} {path}: {len(miss)} pieces without a new list: {miss[:8]}'
        names = order[who, path]; parts = []
        for i, nm in enumerate(names):
            part = [e for e in ents if to[u32(e, 0)] == nm]
            if part: parts.append((OWN.get(nm) or joaat(f'ws_split_{who.lower()}_{key:08x}_{i}'), nm, part))
        parts.sort(key=lambda p: p[1] in OWN); assert parts[0][1] not in OWN
        assert sum(len(p[2]) for p in parts) == n and max(len(p[2]) for p in parts) <= 200, (who, path)
        out.append((t, key, path.count(' / ') == 1, parts))
    return out


def write(a):
    s = Shop(open(a[0], 'rb').read()); B = s.p.bdata; want, leaf = load(a[3])
    types = [u32(B[b], o) for b, o in s.records(R_TPL, 40)]
    other = {(n[0], n[1]) for t in types if t not in TYPES.values() for n in s.nodes(t)}
    todo, labels, moved = plan(s, want, leaf), {}, {t: {} for t in TYPES.values()}
    used = {n[2] for t in types for n in s.nodes(t)}
    for t, key, as_list, parts in todo:
        nb, no, _, keys = next(n for n in s.nodes(t) if n[2] == key); assert (nb, no) not in other
        NB, RB, EB = last_block(s.p, 0x89140876), last_block(s.p, 7), last_block(s.p, T_ENTRY); refs = []; own = []
        for j, (k, nm, part) in enumerate(parts):
            assert k not in ({n[2] for n in s.nodes(t)} if nm in OWN else used), f'key {k:08X} taken'; used.add(k)   # own game keys may be shared between the two trees
            if j == 0 and not as_list: b, o = nb, no; struct.pack_into('<I', B[nb], no, k)    # the old node is the first new list
            else: b, o = NB, append(s.p, NB, struct.pack('<II48x', k, GRID))
            set_arr(s.p, B[b], o + 0x28, EB, append(s.p, EB, b''.join(part)), len(part))
            (own if nm in OWN else refs).append(s.p.mkref(b, o))
            if nm not in OWN: labels[f'0x{k:08X}'] = nm
            for e in part: assert u32(e, 0) not in moved[t]; moved[t][u32(e, 0)] = (key, k)
        puts = []
        if as_list: struct.pack_into('<I', B[nb], no + 4, LIST); set_arr(s.p, B[nb], no + 0x28, 0, 0, 0); puts.append((nb, no, refs))
        if not as_list or own:
            side = ([s.p.mkref(nb, no)] if as_list else refs) + own
            pb, po = next((n[0], n[1]) for n in s.nodes(t) if n[2] == keys[-2]); r, n, _ = arr(B[pb], po + 0x18); kb, ko = s.p.ref(r)
            new = []
            for q in (u64(B[kb], ko + 8 * i) for i in range(n)): new += side if s.p.ref(q) == (nb, no) else [q]
            assert len(new) == n + len(side) - 1; puts.append((pb, po, new))
        for pb, po, new in puts: set_arr(s.p, B[pb], po + 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', q) for q in new)), len(new))
    for t, mv in moved.items():
        rb, ro, _ = s.stock_record(t, 'default'); pairs, left, out = s.pairs(rb, ro), dict(mv), []
        for i, l in pairs:
            if i in mv and mv[i][0] == l: out.append((i, mv[i][1])); left.pop(i)
            else: out.append((i, l))
        assert not left, f'{t:08X}: {len(left)} moved pieces not in the stock list'
        pb = last_block(s.p, T_PAIR); set_arr(s.p, B[rb], ro, pb, append(s.p, pb, b''.join(struct.pack('<II', *x) for x in out)), len(out))
        old = {v[0] for v in mv.values()}
        for bi, o in s.records(R_INV, 40):
            if u32(B[bi], o + 4) == t: assert not any(l in old for m in (8, 0x18) for _, l in s.pairs(bi, o + m)), 'a store list names an old list'
    d = s.p.build(); open(a[1], 'wb').write(d); json.dump(labels, open(a[2], 'w', encoding='utf-8', newline='\n'), indent=1)
    print(f'{len(todo)} lists -> {sum(len(x[3]) for x in todo)}, {sum(map(len, moved.values()))} pieces, {len(labels)} labels; wrote {a[1]} ({len(d)} bytes)')


def check(a):
    """read back on its own: what each tree shows before and after"""
    s, q = (Shop(open(p, 'rb').read()) for p in a[:2]); lab = {int(k, 16): v for k, v in json.load(open(a[2], encoding='utf-8')).items()}
    want, leaf = load(a[3]); back = {(TYPES[w], k): (w, p) for (w, p), k in leaf.items()}; bad = []; big = Counter(); nl = 0
    ty = lambda x: [u32(x.p.bdata[b], o) for b, o in x.records(R_TPL, 40)]
    if ty(s) != ty(q): bad.append('types differ')
    kind = lambda x, n: u32(x.p.bdata[n[0]], n[1] + 4)
    stock = lambda x, t: sorted(x.pairs(*x.stock_record(t, 'default')[:2]))
    for t in ty(s):
        A, Z = s.nodes(t), q.nodes(t)
        if t not in TYPES.values():
            if [(n[2:], kind(s, n), s.entries(*n[:2])) for n in A] != [(n[2:], kind(q, n), q.entries(*n[:2])) for n in Z]: bad.append(f'{t:08X} tree changed')
            continue
        # expected flat view of the new tree
        exp = []; ren = {}
        for n in A:
            k = n[2]; e = s.entries(*n[:2]); path = n[3]
            if (t, k) not in back: exp.append((path, kind(s, n), e)); continue
            who, p = back[t, k]; to = want[who, p]; sub = p.count(' / ') == 1; names = [x for x in rule_order()[who, p] if x in {to[i] for i in e}]
            if sub: exp.append((path, LIST, []))
            for x in sorted(names, key=lambda x: x in OWN): exp.append(((path if sub and x not in OWN else path[:-1]) + [OWN.get(x, x)], GRID, [i for i in e if to[i] == x])); nl += 1
        got = [(n[3][:-1] + [lab.get(n[2], n[2])], kind(q, n), q.entries(*n[:2])) for n in Z]
        if exp != got: bad.append(f'{t:08X}: tree not as planned ({len(exp)} / {len(got)})')
        if len({n[2] for n in Z}) != len(Z): bad.append('a key twice in one tree')
        inleaf = {(i, n[2]) for n in Z for i in q.entries(*n[:2])}; st = stock(q, t); st0 = stock(s, t); in0 = {(i, n[2]) for n in A for i in s.entries(*n[:2])}
        if [i for i, _ in st] != [i for i, _ in st0] or len(set(st) - inleaf) != len(set(st0) - in0) or len(inleaf - set(st)) != len(in0 - set(st0)): bad.append(f'{t:08X}: stock list and tree do not agree')
        for n in Z: big[t] = max(big[t], len(q.entries(*n[:2])))
        print(f'{t:08X}: {sum(len(s.entries(*n[:2])) for n in A)} -> {sum(len(q.entries(*n[:2])) for n in Z)} entries, {len(A)} -> {len(Z)} nodes, largest list {big[t]}, stock pairs {len(st0)} -> {len(st)}, pairs without entry {len(set(st0)-in0)} -> {len(set(st)-inleaf)}')
    print(f'{nl} new lists; ' + ('CHECK OK' if not bad else 'CHECK FAIL ' + '; '.join(bad))); return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]; MORE = '--game-page' in a; a = [x for x in a if x != '--game-page']; c = a[:1] == ['--check']; a = a[1:] if c else a
    if len(a) < 3: sys.exit(__doc__)
    if len(a) < 4: a.append(os.path.join(HERE, 'split_pieces.tsv'))
    sys.exit(check(a) if c else write(a))
