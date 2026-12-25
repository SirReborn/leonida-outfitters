"""oneline.py: piercings and grillz that say their name once on the tattoo page.

    python -I oneline.py write <in catalog_sp.zmt> <out.zmt> <one_line.tsv>
    python -I oneline.py check <catalog_sp.zmt> <one_line.tsv>

The page (script shared, func_9BBCBD) shows two lines for a piercing or grillz with the text 00DCA6E6: that one big, 73186832 small.
In the game's own these are name and color ("Nose Ring" / "Silver"); ours have the whole name in both. Without 00DCA6E6 the page shows
73186832 alone, as it does for a single tattoo. Only that entry goes; the texts 73186832 and 1E32A1BB stay as they are."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite import PROP_MAP
from psin import u64
from secondline import KIND, open_, texts
ids = lambda f: [int(l.split('\t')[0], 16) for l in open(f, encoding='utf-8') if l.strip() and l[0] != '#']


def write(src, dst, lines):
    w, props, at, size = open_(src); p = w.p; L = ids(lines)
    if len(set(L)) != len(L): raise SystemExit('a piece twice in the list')
    for i in L:
        if i not in props: raise SystemExit(f'{i:08X}: no record in this catalog')
        raw = bytearray(props[i]); T = texts(w, raw, at, size); by = {t[0]: t[1] for t in T}
        if len(T) != 3 or set(by) != {KIND, 0x73186832, 0x1E32A1BB} or by[KIND] != by[0x1E32A1BB]: raise SystemExit(f'{i:08X}: other texts than expected: {[f"{t[0]:08X}" for t in T]}')
        keep = [t[3] for t in T if t[0] != KIND]; r = u64(raw, at); bi = p.ref(r)[0]
        struct.pack_into('<QHH', raw, at, p.mkref(bi, w.append(bi, b''.join(keep)), r), len(keep), len(keep)); props[i] = bytes(raw)
    w.put_pairs(PROP_MAP, props)
    for k in range(len(p.blocks)): p.blocks[k][1] = len(p.bdata[k])
    with open(dst, 'wb') as f: f.write(p.build())
    print(f'{len(L)} pieces say their name once')


def check(path, lines):
    w, props, at, size = open_(path); L = ids(lines)
    bad = [f'{i:08X}' for i in L if i not in props or sorted(t[0] for t in texts(w, props[i], at, size) if t[1]) != [0x1E32A1BB, 0x73186832]]
    if bad: raise SystemExit(f'{len(bad)} pieces with other texts, first {bad[0]}: ONE LINE BAD')
    print(f'{len(L)} pieces say their name once: ONE LINE OK')


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] not in ('write', 'check'): sys.exit(__doc__)
    {'write': write, 'check': check}[sys.argv[1]](*sys.argv[2:])
