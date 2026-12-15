"""catwrite_v3: catwrite_v2 + extra item TAGS per added record (camera tags, job camera-tag-1, 2026-12-14).

    python -I catwrite_v3.py [--no-cap] [--tags <tags.tsv>] <game catalog_sp.zmt> <out.zmt> <records.json>...

Without --tags the output is byte-identical to catwrite_v2.py (v3 only adds a step after v2's add).

--tags <tsv>: lines `<item id hex> <tag hex> [<tag type hex, default 42D03BDE>] [comment...]` ('#' = comment line).
For every ADDED record named there, the record's own copy of the template's Tags array (member 0xF964BFB7, elements
0xA875CC64 {u32 key 0xE9806307, u32 type 0x3165B05D}) gets the tag. Rules kept (all as in the game's own file):
  - the array stays sorted by key (all 5,656 multi-tag items of the game's catalog_sp are);
  - count = capacity (loader rule, rules.py arr_count_cap);
  - the new array is whole 8-byte elements in a block of type 0xA875CC64 (v2's place(), stride rule);
  - the template's array is never touched: right after v2 copies the record, its own copy (the tail of its block)
    is rewritten in place with the extra element (else a fresh copy is placed and reported).
A tag already present is not added twice. An id that is not added by THIS call (kept / skipped) is reported, untouched.

Why: the wardrobe scene's camera area (shared func_60DD24) checks the item's tags (func_056B0F) BEFORE its class:
tag 0x8850E18F -> "Torso", 0x2360C723 -> "legs" (class Feet -> 0x8F375C8B = same legs framing), 0xB8A3C323 -> "shorts"
(only when the class gives "legs"). The class (= worn slot) stays as it is. Report:
wardrobe-studio/handoff/research-out/camera-tag.md.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite_v2 import WriterV2, ITEM_MAP, load_records  # noqa: E402
from psin import u16, u32, u64  # noqa: E402

TAGS = 0xF964BFB7
TAG_EL = 0xA875CC64
TAG_ITEM_PROPERTY = 0x42D03BDE


def load_tags(path):
    out = {}
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        f = line.split('\t') if '\t' in line else line.split()
        if f[0].lower() == 'id':
            continue
        typ = int(f[2], 16) if len(f) > 2 and f[2] and all(c in '0123456789abcdefABCDEF' for c in f[2]) else TAG_ITEM_PROPERTY
        out.setdefault(int(f[0], 16), []).append((int(f[1], 16), typ))
    return out


class WriterV3(WriterV2):
    def __init__(s, data, cap=True, tags_by_id=None):
        super().__init__(data, cap=cap)
        s.tags_by_id = tags_by_id or {}
        s.tag_report = []
        s._o = None

    def tag_member(s):
        if s._o is None:
            it = s.map_info(ITEM_MAP)[3]
            mems = s.p.structs[it][1]
            vm = next(m for m in mems if m.name == 0x063FA3F2)
            vmem = next(m for m in s.p.structs[vm.extra][1] if m.name == TAGS)
            assert vmem.ty == 82, f'Tags member type {vmem.ty} (expected 82)'
            el = s.p.structs[vm.extra][1][vmem.refi]
            assert el.ty == 5 and el.extra == TAG_EL and s.p.structs[TAG_EL][0] == 8, 'Tags element is not A875CC64'
            s._o = (it, vm.off + vmem.off)
        return s._o

    def new_pair(s, ptype, pair, new_id, sets):
        out = super().new_pair(ptype, pair, new_id, sets)
        it, o = s.tag_member()
        if ptype != it or new_id not in s.tags_by_id:
            return out
        return s.with_tags(bytearray(out), o, new_id, s.tags_by_id[new_id])

    def with_tags(s, pair, o, iid, want):
        r, c = u64(pair, o), u16(pair, o + 8)
        x = s.p.ref(r) if c else None
        old = []
        if x is not None:
            b = s.p.bdata[x[0]]
            old = [(u32(b, x[1] + 8 * i), u32(b, x[1] + 8 * i + 4)) for i in range(c)]
        new = sorted(set(old) | set(want))
        if new == old:
            s.tag_report.append(f'{iid:08X}: tags already there')
            return bytes(pair)
        assert len({k for k, _ in new}) == len(new), f'{iid:08X}: one key with two types'
        raw = b''.join(struct.pack('<II', k, t) for k, t in new)
        if x is not None and x[1] + 8 * c == len(s.p.bdata[x[0]]):
            del s.p.bdata[x[0]][x[1]:]      # the record's own fresh copy is the block's tail: rewrite it in place
            bi, how = x[0], 'in place'
        else:
            bi = x[0] if x is not None else next(i for i, (t, _) in enumerate(s.p.blocks) if t == TAG_EL)
            how = 'new copy (old copy left unreferenced)' if x is not None else 'new array'
        nb, at = s.place(bi, raw)
        struct.pack_into('<QHH', pair, o, s.p.mkref(nb, at, r), len(new), len(new))
        s.tag_report.append(f'{iid:08X}: tags ' + ','.join(f'{k:08X}' for k, _ in old) + ' -> '
                            + ','.join(f'{k:08X}' for k, _ in new) + f' ({how})')
        return bytes(pair)


def main():
    args = sys.argv[1:]
    cap, tagfile = True, None
    while args and args[0].startswith('--'):
        if args[0] == '--no-cap':
            cap, args = False, args[1:]
        elif args[0] == '--tags':
            tagfile, args = args[1], args[2:]
        else:
            sys.exit(__doc__)
    if len(args) < 3:
        sys.exit(__doc__)
    tags = load_tags(tagfile) if tagfile else {}
    w = WriterV3(open(args[0], 'rb').read(), cap=cap, tags_by_id=tags)
    n0, n1, report = w.add(load_records(args[2:]))
    done = {int(l[:8], 16) for l in w.tag_report}
    report += w.tag_report + [f'{i:08X}: not added by this call, tags NOT set' for i in sorted(set(tags) - done)]
    data = w.p.build()
    open(args[1], 'wb').write(data)
    for line in report:
        print(line)
    for i in w.new_blocks:
        print(f'new block {i} (type {w.p.blocks[i][0]:08X}, {len(w.p.bdata[i]):#x} B) at the end of the table')
    print(f'items {n0} -> {n1}; wrote {args[1]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
