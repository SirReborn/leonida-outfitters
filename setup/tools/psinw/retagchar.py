"""retagchar: the character tag of a few of OUR catalog items, Jason (male) -> Lucia (female), in place.
    python -I retagchar.py <in catalog.zmt> <out.zmt> <ids.tsv (column id)>
Why: shared func_71A6C4 (called by the shop page's entry builder func_804BB2) refuses an item tagged BA83522E when the
player ped is not male, and one tagged 207EC4AF when it is. Only the one key is replaced; type, count, every other tag, class and slots stay.
Every record made by catwrite_v2 has its own tag array; an array a second item points at is refused. Arrays stay sorted by key."""
import csv, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite_v2 import WriterV2, ITEM_MAP
from psin import u16, u32, u64
J, L, T = 0xBA83522E, 0x207EC4AF, 0x42D03BDE
w = WriterV2(open(sys.argv[1], 'rb').read()); p = w.p
it = w.map_info(ITEM_MAP)[3]; mems = p.structs[it][1]
vm = next(m for m in mems if m.name == 0x063FA3F2); tm = next(m for m in p.structs[vm.extra][1] if m.name == 0xF964BFB7)
o = vm.off + tm.off; items = w.pairs(ITEM_MAP)
spans = [(x, u16(v, o + 8), k) for k, v in items.items() if u16(v, o + 8) for x in [p.ref(u64(v, o))] if x]
for r in csv.DictReader(open(sys.argv[3], encoding='utf-8'), delimiter='\t'):
    i = int(r['id'], 16); v = items[i]; (b, at), n = p.ref(u64(v, o)), u16(v, o + 8)
    other = [f'{k:08X}' for (x, c, k) in spans if k != i and x[0] == b and x[1] < at + 8 * n and at < x[1] + 8 * c]
    assert not other, f'{i:08X}: tag array shared with {other[:5]}'
    old = [(u32(p.bdata[b], at + 8 * q), u32(p.bdata[b], at + 8 * q + 4)) for q in range(n)]
    assert old.count((J, T)) == 1 and (L, T) not in old, f'{i:08X} {old}'
    new = sorted([(L, T) if e == (J, T) else e for e in old])
    struct.pack_into(f'<{2 * n}I', p.bdata[b], at, *[y for e in new for y in e])
    print(f'{i:08X}: tags {",".join(f"{k:08X}" for k, _ in old)} -> {",".join(f"{k:08X}" for k, _ in new)}')
open(sys.argv[2], 'wb').write(p.build()); print('wrote', sys.argv[2])
