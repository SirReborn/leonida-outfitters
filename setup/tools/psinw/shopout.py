"""shopout: take pieces out of every shop list (catalog_shop_sp), nothing else. The pieces keep their records, models and names, so the save is not touched: with the tick on again they are back.
The home wardrobe is a list like the others: an owned piece of an unchecked kind is hidden there too (user, 2026-12-29).

    python -I shopout.py --list <in added.txt> <out> <kinds.tsv> <kinds>       the list of 'Own everything from the start'
    python -I shopout.py <in shop.zmt> <out.zmt> <kinds.tsv> <kind>[,<kind>...]        kinds.tsv: item hex <tab> kind <tab> name

Takes the rows out of: the menu leaves (24 B entries), the default stock, each store's include and exclude list (8 B pairs). Lists are closed up in place and
their counts made smaller: no block grows or moves. A leaf that had only such pieces goes out of its parent's list too, and so does a parent left with nothing."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import u16, u32, u64
from psinedit import arr
from storewrite import Shop, R_TPL, R_DEF, R_INV


def shrink(s, B, o, size, keep):
    """close up the list whose {ref, count, cap} is at B[o]; keep(block, offset) says what stays. Returns (taken out, left)."""
    r, n, cap = arr(B, o)
    if not n: return 0, 0
    b, at = s.p.ref(r); D = s.p.bdata[b]; F = s.first[b]      # read from the file as it came: two menus may share one list
    rows = [bytes(F[at + i * size:at + (i + 1) * size]) for i in range(n) if keep(F, at + i * size)]
    if len(rows) == n: return 0, n
    D[at:at + n * size] = b''.join(rows) + bytes((n - len(rows)) * size)
    struct.pack_into('<QHH', B, o, r if rows else 0, len(rows), len(rows))
    return n - len(rows), len(rows)


def take_out(data, ids):
    s = Shop(data); s.p.bdata = [x if isinstance(x, bytearray) else bytearray(x) for x in s.p.bdata]
    s.first = [bytes(x) for x in s.p.bdata]
    n = dict(entries=0, stock=0, stores=0, empty=0); done = set()
    stay = lambda D, o: u32(D, o) not in ids

    def walk(B, o):      # o = the list of child refs; True when something is left under it
        r, k, _ = arr(B, o)
        if not k: return
        cb, co = s.p.ref(r); gone = set()
        for i in range(k):
            ref = u64(s.p.bdata[cb], co + 8 * i); x = s.p.ref(ref)
            if x is None or x in done: continue
            done.add(x); X = s.p.bdata[x[0]]; had = arr(X, x[1] + 0x28)[1], arr(X, x[1] + 0x18)[1]
            walk(X, x[1] + 0x18); t, _ = shrink(s, X, x[1] + 0x28, 24, stay); n['entries'] += t
            if any(had) and not arr(X, x[1] + 0x28)[1] and not arr(X, x[1] + 0x18)[1]: gone.add(ref)
        n['empty'] += shrink(s, B, o, 8, lambda D, q: u64(D, q) not in gone)[0]
    for bi, o in s.records(R_TPL, 40): walk(s.p.bdata[bi], o + 8)
    for bi, o in s.records(R_DEF, 24): n['stock'] += shrink(s, s.p.bdata[bi], o + 8, 8, stay)[0]
    for bi, o in s.records(R_INV, 40):
        for m in (0x08, 0x18): n['stores'] += shrink(s, s.p.bdata[bi], o + m, 8, stay)[0]
    return s, n


def main(a):
    only_list = a[0] == '--list'; a = a[only_list:]
    kinds = [l.rstrip('\n').split('\t') for l in open(a[2], encoding='utf-8') if l.strip() and l[0] != '#']; want = set(a[3].split(','))
    if want - {k[1] for k in kinds}: raise SystemExit(f'no such kind: {sorted(want - {k[1] for k in kinds})}')
    ids = {int(k[0], 16) for k in kinds if k[1] in want}
    if only_list:
        with open(a[0], encoding='utf-8') as f: old = f.read().splitlines(True)
        new = [l for l in old if l[:1] == '#' or not l.strip() or int(l.split()[0], 16) not in ids]
        with open(a[1], 'w', encoding='utf-8', newline='') as f: f.write(''.join(new))
        print(f'out of the add list: {len(old) - len(new)} lines'); return
    with open(a[0], 'rb') as f: s, n = take_out(f.read(), ids)
    with open(a[1], 'wb') as f: f.write(s.p.build())
    print(f"out of the shops: {len(ids)} pieces ({','.join(sorted(want))}): {n['entries']} menu rows, {n['stock']} in the default stock, {n['stores']} in single stores, {n['empty']} empty pages")


if __name__ == '__main__': main(sys.argv[1:])
