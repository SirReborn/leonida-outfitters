"""pageorder.py: on the given shop types (our own pages) the listed items go to the end of every grid, nothing else moves.

    python -I pageorder.py <in shop.zmt> <out.zmt> <ids.txt> <shop type hex> [<shop type hex> ...]
    python -I pageorder.py --check <in shop.zmt> <out.zmt> <ids.txt> <shop type hex> [...]

Why: --new-type keeps the order of the source tree, where the game's own tab stands before ours. Game pieces that join our
page would push every tile number of ours down. ids.txt: first column = item hex. Only the 24-byte entries inside one
grid's own array change places (stable), so no reference or count changes. The types must not share arrays with other types."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from storewrite import Shop
from psinedit import arr
from psin import u32


def spans(s, t):
    for nb, no, key, _ in s.nodes(t):
        r, n, _ = arr(s.p.bdata[nb], no + 0x28)
        if n: eb, eo = s.p.ref(r); yield key, eb, eo, n


def every_type(s):
    from storewrite import R_TPL
    return [u32(s.p.bdata[b], o) for b, o in s.records(R_TPL, 40)]


def main(a):
    chk = a[0] == '--check'; a = a[1:] if chk else a
    ids = {int(l.split()[0], 16) for l in open(a[2], encoding='utf-8') if l.strip() and l[0] != '#'}
    mine = [int(x, 16) for x in a[3:]]; s = Shop(open(a[0], 'rb').read())
    if chk:
        q = Shop(open(a[1], 'rb').read()); bad = 0
        assert every_type(s) == every_type(q)
        for t in every_type(s):
            x, y = s.nodes(t), q.nodes(t); assert [n[2:] for n in x] == [n[2:] for n in y]
            for m, n in zip(x, y):
                e, f = s.entries(m[0], m[1]), q.entries(n[0], n[1])
                want = [i for i in e if i not in ids] + [i for i in e if i in ids] if t in mine else e
                bad += f != want
        print('CHECK OK' if not bad else f'CHECK FAIL {bad}'); return bad
    used = {(eb, eo): t for t in every_type(s) if t not in mine for _, eb, eo, _ in spans(s, t)}
    seen, moved = set(), 0
    for t in mine:
        for key, eb, eo, n in spans(s, t):
            assert (eb, eo) not in used and (eb, eo) not in seen, f'{t:08X} {key:08X}: array shared'
            seen.add((eb, eo)); b = s.p.bdata[eb]; e = [bytes(b[eo + 24 * i:eo + 24 * i + 24]) for i in range(n)]
            f = [x for x in e if u32(x, 0) not in ids] + [x for x in e if u32(x, 0) in ids]
            if f != e: b[eo:eo + 24 * n] = b''.join(f); moved += 1
    d = s.p.build(); open(a[1], 'wb').write(d); print(f'{moved} grids reordered, {len(seen)} grids read; wrote {a[1]} ({len(d)} bytes)')


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
