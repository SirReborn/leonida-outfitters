"""catwrite: the player's own catalog_sp.zmt + record files -> a catalog_sp.zmt with the records ADDED.

    python -I catwrite.py <game catalog_sp.zmt> <out.zmt> <records.json>...

A record file holds {"name": ..., "items": [{"id": "0x...", "like": "0x...", "set": {"<member hash>": "0x..."}}]}:
a new item `id` made as a copy of the game's item `like` (its class, slots, tags and properties), with the 32-bit
values in `set` put into the item's value struct (0x78A842AD) by member hash. Ids are the game's own 32-bit item
hashes, so the same NPC piece from two mods is one item: the first record of an id is kept, later ones are
reported and dropped, and an id the game already has is left alone.

Layout (tools/psinw/psin.py; handoff/catalog-route-log.md): the root (0x756E62E7) holds the items as a map
(type 113) 0x0622EDA3.0xC53812FF of 0x101 pairs {u32 key, 0x78A842AD value} and per-item properties as a map
0x50B297C8 of 0x106 pairs {u32 key, 0xBE8D71A3 value}. Each map fills its block and is kept sorted by key (maps are
binary-searched). Nothing else references into those blocks, so pairs are inserted in order. Arrays inside a copied
pair get copies of their elements at the end of the block they were in, PACKED (the game relocates each block as a
packed array of its type: see append), so a
new item shares no data with its template.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, SIZE, u16, u32, u64

ITEM_MAP = (0x0622EDA3, 0xC53812FF)   # root member (struct) . member (map)
PROP_MAP = (None, 0x50B297C8)          # root member (map)
ID_MEMBERS = (0xE9806307, 0x6C42F444)  # members of a value that hold the item's own id


class Writer:
    def __init__(s, data):
        s.p = Psin(data)
        t, s.root_bi, s.root_off = s.p.at(s.p.root_ref)
        assert t == 0x756E62E7, f'root type {t:08X}: not a catalog_sp'
        s.root_t = t

    # ---- schema helpers ----
    def member(s, stype, name):
        return next(m for m in s.p.structs[stype][1] if m.name == name)

    def map_at(s, path):
        """(block, offset) of the map member's 24 bytes in the root."""
        off, stype = s.root_off, s.root_t
        if path[0] is not None:
            m = s.member(stype, path[0])
            off, stype = off + m.off, m.extra
        m = s.member(stype, path[1])
        assert m.ty == 113, f'{path[1]:08X} is not a map'
        return s.root_bi, off + m.off

    def map_info(s, path):
        bi, off = s.map_at(path)
        b = s.p.bdata[bi]
        x = s.p.ref(u64(b, off + 8))
        pbi, poff = x
        ptype = s.p.blocks[pbi][0]
        size = s.p.structs[ptype][0]
        count = u16(b, off + 16)
        assert poff == 0 and count * size == len(s.p.bdata[pbi]), 'the map does not fill its block'
        return bi, off, pbi, ptype, size, count

    def pairs(s, path):
        _, _, pbi, _, size, count = s.map_info(path)
        b = s.p.bdata[pbi]
        return {u32(b, i * size): bytes(b[i * size:(i + 1) * size]) for i in range(count)}

    def put_pairs(s, path, pairs):
        bi, off, pbi, _, size, _ = s.map_info(path)
        keys = sorted(pairs)
        assert len(keys) <= 0xFFFF, 'a map holds at most 65,535 pairs'
        s.p.bdata[pbi] = bytearray(b''.join(pairs[k] for k in keys))
        struct.pack_into('<HH', s.p.bdata[bi], off + 16, len(keys), len(keys))

    # ---- deep copy ----
    def stride(s, bi):
        t = s.p.blocks[bi][0]
        return s.p.structs[t][0] if t in s.p.structs else SIZE[t]

    def append(s, bi, raw):
        """raw at the end of block bi, packed; its offset.

        The game relocates a block IN PLACE as a packed array of its type: it fixes the references of every element
        at each multiple of the element size from the block start (found 2026-12-11 with the InventoryProbe PROPS
        dump: copies off that step kept raw file refs and got bytes rewritten). So a block must stay a whole number
        of elements and nothing may be padded in: no 16-byte alignment (the game's own blocks are not 16-aligned)."""
        b = s.p.bdata[bi]
        st = s.stride(bi)
        assert len(b) % st == 0 and len(raw) % st == 0, f'block {bi}: {len(b):#x} / {len(raw):#x} not whole elements of {st}'
        at = len(b)
        b += raw
        return at

    def copy_struct(s, stype, raw):
        """A copy of struct `stype` (bytes `raw`) whose arrays and references point at copies of their own."""
        size, mems = s.p.structs[stype]
        out = bytearray(raw)
        for m in mems:
            if m.name == 0x100:
                continue
            o = m.off
            if m.ty == 5 and m.extra in s.p.structs:
                sz = s.p.structs[m.extra][0]
                out[o:o + sz] = s.copy_struct(m.extra, bytes(out[o:o + sz]))
            elif m.ty == 7:
                r = u64(out, o)
                x = s.p.ref(r)
                if x is None:
                    continue
                t = s.p.blocks[x[0]][0]
                sz = s.p.structs[t][0]
                src = bytes(s.p.bdata[x[0]][x[1]:x[1] + sz])
                at = s.append(x[0], s.copy_struct(t, src))
                struct.pack_into('<Q', out, o, s.p.mkref(x[0], at, r))
            elif m.ty in (82, 92):
                if m.ty == 82:
                    r, count = u64(out, o), u16(out, o + 8)
                else:
                    count, r = u32(out, o), u64(out, o + 8)
                x = s.p.ref(r)
                if not count or x is None:
                    continue
                el = mems[m.refi]
                assert el.name == 0x100
                stride = s.p.structs[el.extra][0] if el.ty == 5 else SIZE[el.ty]
                src = bytes(s.p.bdata[x[0]][x[1]:x[1] + count * stride])
                if el.ty == 5:
                    items = b''.join(s.copy_struct(el.extra, src[i * stride:(i + 1) * stride]) for i in range(count))
                elif el.ty == 7:
                    items = b''
                    for i in range(count):
                        items += s.copy_struct_ref(u64(src, i * 8))
                else:
                    items = src
                at = s.append(x[0], items)
                nr = s.p.mkref(x[0], at, r)
                if m.ty == 82:
                    struct.pack_into('<Q', out, o, nr)
                else:
                    struct.pack_into('<Q', out, o + 8, nr)
            elif m.ty in (12, 101):
                assert u64(out, o) == 0, f'{m.name:08X} (type {m.ty}, a runtime pointer) is set in the data: not handled'
            elif m.ty == 113:
                assert u16(out, o + 16) == 0, f'a map inside a copied item ({m.name:08X}): not handled'
        return bytes(out)

    def copy_struct_ref(s, r):
        x = s.p.ref(r)
        if x is None:
            return struct.pack('<Q', r)
        t = s.p.blocks[x[0]][0]
        sz = s.p.structs[t][0]
        at = s.append(x[0], s.copy_struct(t, bytes(s.p.bdata[x[0]][x[1]:x[1] + sz])))
        return struct.pack('<Q', s.p.mkref(x[0], at, r))

    # ---- a new item ----
    def new_pair(s, ptype, pair, new_id, sets):
        """A copy of `pair` (a 0x101 or 0x106 pair) under `new_id`."""
        size, mems = s.p.structs[ptype]
        vm = next(m for m in mems if m.name == 0x063FA3F2)  # the value
        vt, vsz = vm.extra, s.p.structs[vm.extra][0]
        value = bytearray(s.copy_struct(vt, pair[vm.off:vm.off + vsz]))
        vmems = {m.name: m for m in s.p.structs[vt][1] if m.name != 0x100}
        for name in ID_MEMBERS:
            if name in vmems:
                struct.pack_into('<I', value, vmems[name].off, new_id)
        for name, v in sets.items():
            m = vmems.get(name)
            assert m is not None and SIZE.get(m.ty, 4) >= 4, f'member {name:08X} not settable in {vt:08X}'
            struct.pack_into('<I', value, m.off, v)
        out = bytearray(pair)
        struct.pack_into('<I', out, 0, new_id)
        out[vm.off:vm.off + vsz] = value
        return bytes(out)

    def add(s, records):
        items, props = s.pairs(ITEM_MAP), s.pairs(PROP_MAP)
        n0 = len(items)
        _, _, _, it, _, _ = s.map_info(ITEM_MAP)
        _, _, _, pt, _, _ = s.map_info(PROP_MAP)
        report = []
        for src, rec in records:
            new_id, like = rec['id'], rec['like']
            if new_id in items:
                report.append(f'{new_id:08X} ({src}): already there, kept as it is')
                continue
            if like not in items:
                report.append(f'{new_id:08X} ({src}): template {like:08X} not in the catalog, SKIPPED')
                continue
            items[new_id] = s.new_pair(it, items[like], new_id, rec.get('set', {}))
            if like in props:
                props[new_id] = s.new_pair(pt, props[like], new_id, {})
            report.append(f'{new_id:08X} ({src}): added, like {like:08X}' + (' (+ properties)' if like in props else ''))
        s.put_pairs(ITEM_MAP, items)
        s.put_pairs(PROP_MAP, props)
        return n0, len(items), report


def hx(v):
    return int(v, 16) if isinstance(v, str) else int(v)


def load_records(paths):
    out = []
    for path in paths:
        j = json.load(open(path, encoding='utf-8'))
        for it in j['items']:
            out.append((j.get('name', path), {'id': hx(it['id']), 'like': hx(it['like']),
                                              'set': {hx(k): hx(v) for k, v in it.get('set', {}).items()}}))
    return out


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    w = Writer(open(sys.argv[1], 'rb').read())
    n0, n1, report = w.add(load_records(sys.argv[3:]))
    data = w.p.build()
    open(sys.argv[2], 'wb').write(data)
    for line in report:
        print(line)
    print(f'items {n0} -> {n1}; wrote {sys.argv[2]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
