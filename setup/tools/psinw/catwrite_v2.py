"""catwrite_v2: catwrite.py with the game's block rules (fixes the FILLOUT_UI_DATA crash of 2026-12-11).

    python -I catwrite_v2.py <game catalog_sp.zmt> <out.zmt> <records.json>...
    python -I catwrite_v2.py --no-cap ...      (allow a block to grow past 1 MiB; not what Rockstar's writer does)

Same records, same dedup, same output layout as catwrite.py EXCEPT where copied arrays/structs are put:

1. STRIDE ALIGNMENT (the crash fix). The game fixes references up IN PLACE, block by block, treating every struct
   block as a packed array of its type: exe 0x4E95360 loops `for (p = base; p < base + size; p += stride)` and runs
   the struct's fix-up ops (0x4E95680) at p. A struct that does not start at a multiple of the stride from its
   block's start is never fixed up: its references stay raw file refs, which the game then dereferences
   (0x1A87D70 at 0x1A87E61 read *elem.ptr). catwrite.py placed copies at 16-byte boundaries, so in block 7
   (type 0x102B3CF2, stride 0x18) 2 of 3 copies were off-stride -> exactly the 7 faulting items.
   v2 puts every copy at a multiple of the element stride (schema struct size, or the primitive size), and keeps
   every block size a multiple of its stride (as all of the game's own blocks are).
2. 1 MiB BLOCK CAP (native layout, not required by the loader). Rockstar's writer starts a new block of the same
   type once a block would pass 0x100000 bytes (block 7 = 0xFFFF0 = 43,690 x 0x18, then block 8). The loader has no
   such limit (refs carry a 36-bit offset, 0x4E95B70 / 0x407FAE0), but v2 copies the convention: a copy goes into
   the block of the same type that still has room (the one its template lives in first), else into a NEW block of
   that type appended at the end of the block table (existing block numbers, so every existing ref, stay valid).
   The two map blocks (items 0x101, properties 0x106) are rewritten whole from offset 0, like the game's (> 1 MiB).
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
from psin import Psin, SIZE, u16, u32, u64
from psinmap import own_block

CAP = 0x100000
ITEM_MAP = (0x0622EDA3, 0xC53812FF)   # root member (struct) . member (map)
PROP_MAP = (None, 0x50B297C8)          # root member (map)
ID_MEMBERS = (0xE9806307, 0x6C42F444)  # members of a value that hold the item's own id


class WriterV2:
    """Standalone (does not import catwrite.py, so later edits there cannot change v2's output)."""

    def __init__(s, data, cap=True):
        s.p = Psin(data)
        t, s.root_bi, s.root_off = s.p.at(s.p.root_ref)
        assert t == 0x756E62E7, f'root type {t:08X}: not a catalog_sp'
        s.root_t = t
        s.cap = cap
        s.new_blocks = []

    # ---- maps (as catwrite.py 2026-12-11 20:08) ----
    def member(s, stype, name):
        return next(m for m in s.p.structs[stype][1] if m.name == name)

    def map_at(s, path):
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
        pbi, poff = s.p.ref(u64(b, off + 8))
        ptype = s.p.blocks[pbi][0]
        size = s.p.structs[ptype][0]
        count = u16(b, off + 16)
        if poff or count * size != len(s.p.bdata[pbi]): own_block(s.p, pbi, poff, count * size)
        return bi, off, pbi, ptype, size, count

    def pairs(s, path):
        _, _, pbi, _, size, count = s.map_info(path)
        b = s.p.bdata[pbi]
        return {u32(b, i * size): bytes(b[i * size:(i + 1) * size]) for i in range(count)}

    def put_pairs(s, path, pairs):
        bi, off, pbi, _, size, _ = s.map_info(path)
        keys = sorted(pairs)
        assert len(keys) <= 0xFFFF, 'a map holds at most 65,535 pairs (u16 count)'
        s.p.bdata[pbi] = bytearray(b''.join(pairs[k] for k in keys))
        struct.pack_into('<HH', s.p.bdata[bi], off + 16, len(keys), len(keys))

    def new_pair(s, ptype, pair, new_id, sets):
        size, mems = s.p.structs[ptype]
        vm = next(m for m in mems if m.name == 0x063FA3F2)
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
        it = s.map_info(ITEM_MAP)[3]
        pt = s.map_info(PROP_MAP)[3]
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

    def stride(s, bi):
        t = s.p.blocks[bi][0]
        if t in s.p.structs:
            return s.p.structs[t][0]
        return SIZE[t] if t in SIZE else {7: 8, 0x4D: 4, 0x4A: 4}.get(t, 16)

    def place(s, bi, raw):
        """raw (whole elements of block bi's type) into block bi or a same-type block with room: (block, offset)."""
        t = s.p.blocks[bi][0]
        st = s.stride(bi)
        assert st and len(raw) % st == 0, f'copy of {len(raw)} B is not whole elements of {t:08X} (stride {st})'
        cands = [bi] + [i for i, (tt, _) in enumerate(s.p.blocks) if tt == t and i != bi]
        for i in cands:
            b = s.p.bdata[i]
            assert len(b) % st == 0, f'block {i} ({t:08X}) size {len(b):#x} not a multiple of {st:#x}'
            if not s.cap or len(b) + len(raw) <= CAP:
                at = len(b)
                b += raw
                return i, at
        # every block of this type is full: a new one at the end of the table
        s.p.blocks.append([t, 0])
        s.p.bdata.append(bytearray(raw))
        s.new_blocks.append(len(s.p.blocks) - 1)
        return len(s.p.blocks) - 1, 0

    # same as catwrite.Writer.copy_struct, but every copy goes through place() and its ref names the block it got
    def copy_struct(s, stype, raw):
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
                nb, at = s.place(x[0], s.copy_struct(t, src))
                struct.pack_into('<Q', out, o, s.p.mkref(nb, at, r))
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
                assert stride == s.stride(x[0]), f'array {m.name:08X}: element size {stride} != block stride'
                src = bytes(s.p.bdata[x[0]][x[1]:x[1] + count * stride])
                if el.ty == 5:
                    items = b''.join(s.copy_struct(el.extra, src[i * stride:(i + 1) * stride]) for i in range(count))
                elif el.ty == 7:
                    items = b''.join(s.copy_struct_ref(u64(src, i * 8)) for i in range(count))
                else:
                    items = src
                nb, at = s.place(x[0], items)
                nr = s.p.mkref(nb, at, r)
                struct.pack_into('<Q', out, o if m.ty == 82 else o + 8, nr)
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
        nb, at = s.place(x[0], s.copy_struct(t, bytes(s.p.bdata[x[0]][x[1]:x[1] + sz])))
        return struct.pack('<Q', s.p.mkref(nb, at, r))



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
    args = sys.argv[1:]
    cap = True
    if args and args[0] == '--no-cap':
        cap, args = False, args[1:]
    if len(args) < 3:
        sys.exit(__doc__)
    w = WriterV2(open(args[0], 'rb').read(), cap=cap)
    n0, n1, report = w.add(load_records(args[2:]))
    data = w.p.build()
    open(args[1], 'wb').write(data)
    for line in report:
        print(line)
    for i in w.new_blocks:
        print(f'new block {i} (type {w.p.blocks[i][0]:08X}, {len(w.p.bdata[i]):#x} B) at the end of the table')
    print(f'items {n0} -> {n1}; wrote {args[1]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
