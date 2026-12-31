"""psinedit: small generic edit helpers on top of psin.Psin, shared by pricewrite.py and storewrite.py.

- ref_fields(p): every ref field the game's block walker converts, as (block, offset, kind) where kind is the
  member type (82 / 92 / 113 = array-like with a count, 7 = plain ref). Same grid as fixcheck.converted_set.
- insert(p, bi, at, data): insert bytes into block bi at offset `at`; EVERY ref in the file that points into block
  bi at an offset >= at is moved by len(data) (so maps that share a block stay valid), except the fields listed in
  `keep` (e.g. the edited map's own ref when inserting at its start).
- append(p, bi, data) -> offset: packed append at the end of a block (no padding).
- arr(p, b, o) / set_arr(...): read / write a type-82 {u64 ref, u16 count, u16 capacity} member.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, SIZE, u16, u32, u64

REF_AT = {7: 0, 82: 0, 92: 8, 113: 8}


def _ref_offsets(p, stype, base=0, out=None):
    out = [] if out is None else out
    for m in p.structs[stype][1]:
        if m.name == 0x100:
            continue
        if m.ty == 5 and m.extra in p.structs:
            _ref_offsets(p, m.extra, base + m.off, out)
        elif m.ty in REF_AT:
            out.append(base + m.off + REF_AT[m.ty])
    return out


def ref_fields(p):
    out = []
    for bi, (t, n) in enumerate(p.blocks):
        if t == 7:
            out.extend((bi, o) for o in range(0, n - 7, 8))
            continue
        if t <= 0xFF or t not in p.structs:
            continue
        st = p.structs[t][0]
        offs = _ref_offsets(p, t)
        for k in range(0, n - st + 1, st):
            out.extend((bi, k + o) for o in offs)
    return out


def refs_to(p, bi):
    """The fields of ref_fields(p) that point into block bi. A whole column is read at once: insert() asks for every insertion."""
    out, want = [], bi + 1
    for fb, (t, n) in enumerate(p.blocks):
        if t == 7:
            st, offs = 8, (0,)
        elif t <= 0xFF or t not in p.structs:
            continue
        else:
            st, offs = p.structs[t][0], _ref_offsets(p, t)
        if n < st or not offs:
            continue
        if st % 8 or any(o % 8 for o in offs):
            out.extend((fb, k + o) for k in range(0, n - st + 1, st) for o in offs if u64(p.bdata[fb], k + o) & 0xFFFFF == want)
            continue
        with memoryview(p.bdata[fb]) as raw, raw[:n // st * st] as rows, rows.cast('Q') as q:
            for o in offs:
                with q[o // 8::st // 8] as col:
                    out.extend((fb, i * st + o) for i, r in enumerate(col.tolist()) if r & 0xFFFFF == want)
    return out


def insert(p, bi, at, data, keep=()):
    n = len(data)
    keep = set(keep)
    for fb, fo in refs_to(p, bi):
        if (fb, fo) in keep:
            continue
        b = p.bdata[fb]
        r = u64(b, fo)
        x = p.ref(r)
        if x is None or x[0] != bi or x[1] < at:
            continue
        struct.pack_into('<Q', b, fo, p.mkref(bi, x[1] + n, r))
    p.bdata[bi][at:at] = data
    p.blocks[bi][1] = len(p.bdata[bi])


def append(p, bi, data):
    off = len(p.bdata[bi])
    p.bdata[bi] += data
    p.blocks[bi][1] = len(p.bdata[bi])
    return off


def last_block(p, t):
    """The last block of element type t (appends go there, as catwrite / shopwrite do)."""
    return max(i for i, (bt, _) in enumerate(p.blocks) if bt == t)


def arr(b, o):
    """type 82 member at b[o]: (ref, count, capacity)."""
    return u64(b, o), u16(b, o + 8), u16(b, o + 10)


def set_arr(p, b, o, bi, off, count):
    struct.pack_into('<QHH', b, o, p.mkref(bi, off) if count else 0, count, count)
