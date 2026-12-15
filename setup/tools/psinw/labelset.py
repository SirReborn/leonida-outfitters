"""labelset: give items of a catalog_sp.zmt their OWN text labels (name / variant), in place.

    python -I labelset.py [--skip-missing] <catalog_sp.zmt> <out.zmt> <labels.json>...

labels.json = {"items": {"0x4EB00FDC": {"name": "ws_item_name_4eb00fdc", "variant": "ws_item_variant_4eb00fdc"}}}
A value is a label name (hashed with joaat, lower case) or "0x" + 8 hex digits. "name" goes into the item's
localization types 0x00DCA6E6 and 0x1E32A1BB (both are the item name on every clothing item checked), "variant"
into 0x73186832 (the colour line). Run it on catwrite's output: catwrite gives every added item its own copies of
these arrays, so only that item changes. A hash array another item also points at is refused (editing it would
rename that item too), and so is an item without that localization type (no array to put the label in).

Where the labels live (handoff/review-2026-12-11/C-names-text-ui-assets.md): catalog_sp root map 0x50B297C8 (item id
-> 0xBE8D71A3 value), member 0xC9B8217D "localization" = array of {u32 0x3165B05D type, 0x33429E55 values = array
of u32 text-label hashes}; the wardrobe shows the text of those hashes from the loaded text tables (idb_clothing +
its extensions). The text itself goes into a text table: textwrite.py.
"""
import json
import os
import struct
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite import Writer, PROP_MAP
from psin import u16, u32, u64
from textwrite import key_of

NAME_TYPES = (0x00DCA6E6, 0x1E32A1BB)
VARIANT_TYPES = (0x73186832,)


SKIP_MISSING = '--skip-missing' in sys.argv   # bulk: an item without that label type is skipped, not an error
if SKIP_MISSING: sys.argv.remove('--skip-missing')


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    w = Writer(open(sys.argv[1], 'rb').read()); p = w.p
    props = w.pairs(PROP_MAP)
    _, _, _, pt, _, _ = w.map_info(PROP_MAP)
    vm = next(m for m in p.structs[pt][1] if m.name == 0x063FA3F2)
    loc = next(m for m in p.structs[vm.extra][1] if m.name == 0xC9B8217D)
    el = p.structs[vm.extra][1][loc.refi]; est = p.structs[el.extra][0]

    def arrays(iid):
        """[(type, (block, offset) of its u32 hash array, count)]"""
        raw = props[iid][vm.off:]
        x = p.ref(u64(raw, loc.off)); n = u16(raw, loc.off + 8)
        out = []
        if not x:
            return out
        for j in range(n):
            e = p.bdata[x[0]][x[1] + j * est:x[1] + (j + 1) * est]
            out.append((u32(e, 0), p.ref(u64(e, 8)), u16(e, 16)))
        return out

    users = Counter(a[1] for iid in props for a in arrays(iid) if a[1])
    want = {}
    for path in sys.argv[3:]:
        for k, v in json.load(open(path, encoding='utf-8'))['items'].items():
            want[int(k, 16)] = v
    done = 0
    for iid, v in want.items():
        if iid not in props:
            sys.exit(f'{iid:08X}: no properties entry in this catalog (add the record with catwrite first)')
        arr = arrays(iid)
        for field, types in (('name', NAME_TYPES), ('variant', VARIANT_TYPES)):
            if field not in v:
                continue
            h = key_of(v[field])
            hit = [a for a in arr if a[0] in types]
            if not hit and SKIP_MISSING:
                print(f'{iid:08X}: SKIPPED, has no {field} label array (keeps what its template shows)'); continue
            if not hit:
                sys.exit(f'{iid:08X}: has no {field} label to replace (types {[f"{t:08X}" for t in types]})')
            for t, at, n in hit:
                if not at or n < 1:
                    sys.exit(f'{iid:08X}: type {t:08X} has an empty value array')
                if users[at] > 1:
                    sys.exit(f'{iid:08X}: type {t:08X} array is shared by {users[at]} items; refusing (would rename them too)')
                old = u32(p.bdata[at[0]], at[1])
                struct.pack_into('<I', p.bdata[at[0]], at[1], h)
                print(f'{iid:08X} {t:08X} ({field}): {old:08X} -> {h:08X}')
                done += 1
    data = p.build()
    open(sys.argv[2], 'wb').write(data)
    print(f'{done} labels set; wrote {sys.argv[2]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
