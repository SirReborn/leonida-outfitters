"""unlockwrite: the game's catalog_unlocks_sp.zmt + record files -> a catalog_unlocks_sp.zmt with the records' ids ADDED.

    python -I unlockwrite.py <game catalog_unlocks_sp.zmt> <out.zmt> <records.json>...

Why: the game's wardrobe lists an owned piece only when UNLOCK_IS_VISIBLE / UNLOCK_IS_UNLOCKED (item id, 0) are true,
and an item id missing from this list gives 0/0 (InventoryProbe CHECK lines, 2026-12-11 20:24).

Layout (story000:/data/itemdatabase/catalog_unlocks_sp.zmt, PSIN): root 0xF06F9EE3 {struct 0x0260AC58 at +0}:
+0 u32 VERSION (10622), +8 array (type 82, 16 B) 0xD7010B19 = {u64 ref, u16 count, u16 capacity} of u32 hashes
(type 74), sorted, filling block 2 (type 0x4A) exactly. The ids are item ids. Nothing else refers into that block,
so ids are inserted in order and the block grows.
"""
import bisect
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u64


def hx(v):
    return int(v, 16) if isinstance(v, str) else int(v)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    p = Psin(open(sys.argv[1], 'rb').read())
    _, rbi, roff = p.at(p.root_ref)
    root = p.bdata[rbi]
    arr = roff + 8
    ref, n, cap = u64(root, arr), u16(root, arr + 8), u16(root, arr + 10)
    _, bi, off = p.at(ref)
    blk = p.bdata[bi]
    assert off == 0 and len(blk) == 4 * n and n == cap, (off, len(blk), n, cap)
    ids = list(struct.unpack_from(f'<{n}I', blk, 0))
    assert ids == sorted(ids), 'game list not sorted'
    have = set(ids)
    added = []
    for path in sys.argv[3:]:
        for it in json.load(open(path, encoding='utf-8'))['items']:
            i = hx(it['id'])
            if i in have:
                print(f'{i:08X}: already in the list')
                continue
            bisect.insort(ids, i)
            have.add(i)
            added.append(i)
    assert len(ids) <= 0xFFFF
    p.bdata[bi] = bytearray(struct.pack(f'<{len(ids)}I', *ids))
    p.blocks[bi][1] = len(p.bdata[bi])
    struct.pack_into('<HH', root, arr + 8, len(ids), len(ids))
    data = p.build()
    open(sys.argv[2], 'wb').write(data)
    # check: read back
    q = Psin(data)
    _, rbi2, roff2 = q.at(q.root_ref)
    r2 = q.bdata[rbi2]
    n2 = u16(r2, roff2 + 16)
    _, b2, _ = q.at(u64(r2, roff2 + 8))
    back = list(struct.unpack_from(f'<{n2}I', q.bdata[b2], 0))
    assert back == ids and set(back) >= have
    print(f'unlock ids {n} -> {len(ids)} (added {", ".join(f"{i:08X}" for i in added)}); wrote {sys.argv[2]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
