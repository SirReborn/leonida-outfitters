"""ownclass.py: neckties, bow ties, neck bows and stethoscopes get an item class of their own in catalog_sp.

    python -I ownclass.py write <own_class.tsv> <in.zmt> <out.zmt>
    python -I ownclass.py check <own_class.tsv> <in.zmt> <out.zmt>     reads both files back; exit 1 = something else changed

Why: the wardrobe's try-on takes shirts and jackets off for every piece of class Necklaces D6F7C02E (shared func_5E48F7). The new class
is a copy of that class under another id: same slot, same path, so a tie owned from before stays owned and the mark for "worn" stays
where it was. The scripts do not know the class, so nothing is undressed and the camera goes by the item's tag. EVERY piece needs the
torso tag 8850E18F (recipe/catalog/camera_tags.tsv); the check asks for it."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from salonslots import Cat, F_CLASS, ITEM_MAP, X, joaat, u16, u32, u64, values

NECKLACES, OWN, TAGS, TORSO = 0xD6F7C02E, joaat('ws_class_neckties'), 0xF964BFB7, 0x8850E18F
ids = lambda path: [int(l.split('\t')[0], 16) for l in open(path, encoding='utf-8') if l.strip() and l[0] != '#']


def write(src, dst, P):
    w = Cat(open(src, 'rb').read()); assert OWN not in w.cls and NECKLACES in w.cls
    c = bytearray(w.cls[NECKLACES]); struct.pack_into('<I', c, 0, OWN)
    for o, z in ((8, 8), (40, 4)): w.put(c, o, w.rows(c, o, z), (c, o))      # lists of its own, no two records on one array
    w.cls[OWN] = c; w.save_classes(); I = w.pairs(ITEM_MAP); fc = w.field(ITEM_MAP, F_CLASS)
    for i in P:
        b = bytearray(I[i]); assert u32(b, fc) == NECKLACES, f'{X(i)}: class {X(u32(b, fc))}'; struct.pack_into('<I', b, fc, OWN); I[i] = bytes(b)
    w.put_pairs(ITEM_MAP, I)
    for n in range(len(w.p.blocks)): w.p.blocks[n][1] = len(w.p.bdata[n])
    open(dst, 'wb').write(w.p.build()); print(f'{len(P)} pieces -> class {X(OWN)}')


def check(a, b, P):
    p, q = Cat(open(a, 'rb').read()), Cat(open(b, 'rb').read()); u, v = values(p), values(q); bad = []
    if set(v) ^ set(u) != {('class', OWN)}: bad.append(f'records: {[X(k[1]) for k in set(u) ^ set(v)][:9]}')
    if {k for k in u if k in v and u[k] != v[k]} != {(ITEM_MAP, i) for i in P}: bad.append('other records changed')
    if list(q.cls) != sorted(q.cls): bad.append('classes not sorted')
    if u['class', NECKLACES][1:] != v['class', OWN][1:]: bad.append('the class differs from Necklaces')
    I, fc, ft = q.pairs(ITEM_MAP), q.field(ITEM_MAP, F_CLASS), q.field(ITEM_MAP, TAGS)
    for i in P:
        z0, z1 = dict(u[ITEM_MAP, i][-1][1]), dict(v[ITEM_MAP, i][-1][1])
        if u32(I[i], fc) != OWN or {m for m in z0 if z0[m] != z1[m]} != {F_CLASS}: bad.append(f'{X(i)}: other fields changed')
        if TORSO not in [u32(r, 0) for r in q.rows(I[i], ft, 8)]: bad.append(f'{X(i)}: no torso tag')
    for x in bad: print('BAD', x)
    print(f'{len(u)} records before, {len(v)} after, {len(P)} pieces in class {X(OWN)}'); print('BAD' if bad else 'OK'); return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 4 or a[0] not in ('write', 'check'): sys.exit(__doc__)
    if a[0] == 'write': write(a[2], a[3], ids(a[1]))
    else: sys.exit(check(a[2], a[3], ids(a[1])))
