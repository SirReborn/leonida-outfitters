"""relocate: moves, adds and takes out pieces in the wardrobe trees of catalog_shop_sp, by leaf key (pack round 8).

    python -I relocate.py <in shop.zmt> <out.zmt> <moves.tsv>

Run after tabwrite.py and before our own page types are made. moves.tsv, columns: character tree, action, item, from
leaf, to leaf, after item; rows of one tree stand together, in this order:
  remove  the entry and its stock pair {item, leaf} of the tree's default inventory go
  move    the entry leaves its leaf and joins the target leaf right after the piece named in "after"; the stock pair follows
  add     a piece taken out of the other tree by an earlier "remove" joins this tree (same entry bytes)
  untab   an emptied tab goes: item = the tab, from = the tab that stays ("Default"), to = the grid, which takes back that
          tab's entries and has no tabs any more (the game's own shape, undoing tabwrite)
Entry bytes are kept. Store trees and the other character's tree are not touched. Any row that does not fit is an error."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from storewrite import R_INV, Shop, T_ENTRY, T_PAIR, last_block, append, set_arr
from psin import u32
from psinedit import arr

IN, OUT, MOVES = sys.argv[1:4]
rows = [l.split('\t') for l in open(MOVES, encoding='utf-8').read().splitlines() if l.strip() and not l.startswith('#')]
rows = [(int(t, 16), a, *(int(x, 16) for x in r)) for t, a, *r in rows]
s = Shop(open(IN, 'rb').read()); B = s.p.bdata
removed, done = {}, {'move': 0, 'add': 0, 'remove': 0, 'untab': 0}


def check(ok, what):
    if not ok: sys.exit('relocate: ' + what)


for t in dict.fromkeys(r[0] for r in rows):
    nodes = {k: (nb, no) for nb, no, k, p in s.nodes(t)}
    ents = {}
    for k, (nb, no) in nodes.items():
        r, n, _ = arr(B[nb], no + 0x28)
        if n:
            eb, eo = s.p.ref(r); ents[k] = [bytes(B[eb][eo + 24 * i:eo + 24 * i + 24]) for i in range(n)]
        else: ents[k] = []
    old = {k: list(v) for k, v in ents.items()}
    rb, ro, _ = s.stock_record(t, 'default'); pairs = s.pairs(rb, ro); n0 = len(pairs)

    def take(it, leaf):
        e = [e for e in ents[leaf] if u32(e, 0) == it]
        check(len(e) == 1 and pairs.count((it, leaf)) == 1, f'{it:08X} is not once in leaf {leaf:08X}')
        ents[leaf].remove(e[0]); pairs.remove((it, leaf))
        return e[0]

    for _, act, it, src, dst, after in [r for r in rows if r[0] == t]:
        done[act] += 1
        if act == 'remove': removed[it] = take(it, src); continue
        if act in ('move', 'add'):
            if act == 'add':
                check(it in removed and not any(u32(e, 0) == it for v in ents.values() for e in v), f'{it:08X} cannot be added')
                e = removed[it]
            else: e = take(it, src)
            at = [i for i, x in enumerate(ents[dst]) if u32(x, 0) == after]
            check(len(at) == 1, f'{after:08X} is not once in leaf {dst:08X}')
            ents[dst].insert(at[0] + 1, e); pairs.append((it, dst)); continue
        tab, keep, grid = it, src, dst
        pb, po = nodes[grid]; r, n, _ = arr(B[pb], po + 0x18); kb, ko = s.p.ref(r)
        kids = [u32(B[a], b) for a, b in (s.p.ref(struct.unpack_from('<Q', B[kb], ko + 8 * i)[0]) for i in range(n))]
        check(kids == [keep, tab] and not ents[tab] and not ents[grid], f'tab {tab:08X} cannot go')
        ents[grid] = ents[keep]; del ents[keep], ents[tab]
        struct.pack_into('<QHH', B[pb], po + 0x18, 0, 0, 0)
        pairs = [(i, grid if l == keep else l) for i, l in pairs]
        for bi, o in s.records(R_INV, 40):   # a store's own include / exclude list must not name the lost tabs
            if u32(B[bi], o + 4) == t:
                check(not any(l in (keep, tab) for m in (8, 0x18) for i, l in s.pairs(bi, o + m)), 'a store list names a lost tab')
    for k, v in ents.items():
        check(v or not old[k], f'leaf {k:08X} would be empty')
        if v == old[k]: continue
        nb, no = nodes[k]; eb = last_block(s.p, T_ENTRY)
        set_arr(s.p, B[nb], no + 0x28, eb, append(s.p, eb, b''.join(v)), len(v))
        print(f'{t:08X}: leaf {k:08X} {len(old[k])} -> {len(v)}')
    pairs.sort(key=lambda x: x[0]); pb = last_block(s.p, T_PAIR)
    set_arr(s.p, B[rb], ro, pb, append(s.p, pb, b''.join(struct.pack('<II', *x) for x in pairs)), len(pairs))
    print(f'{t:08X}: stock pairs {n0} -> {len(pairs)}')
open(OUT, 'wb').write(s.p.build())
print('relocate: ' + ', '.join(f'{n} {a}' for a, n in done.items()))
