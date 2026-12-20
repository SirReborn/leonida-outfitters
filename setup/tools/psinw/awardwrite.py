"""awardwrite: the game's catalog_awards_sp.zmt + record files -> a catalog_awards_sp.zmt whose rank-1 award also
unlocks the records' items: visible, unlocked and purchasable. (Not the template's flags: a template can be a loot or a
reward item without purchasable, and the store then says "Currently sold out".)

    python -I awardwrite.py <game catalog_awards_sp.zmt> <out.zmt> <records.json>...

Why: no native sets "unlocked"/"visible". On every save load
the game clears the unlock flag table and re-applies the awards of each rank reached; rank 1 gives award 0xE3A29974,
whose unlock list sets uf_visible + uf_unlocked + uf_purchasable on 25,015 items (the 0x8E the wardrobe needs).
catalog_unlocks_sp is only the index of ids (unlockwrite.py); this file sets the bits.

Layout (PSIN): awards = 0x100 pairs (112 B) {u32 award id, value 0xA44FDBE8 at +8}; value +0x18 = 0x36A33199, whose
+0x10 = the unlock list 0xD7010B19 (type 82: u64 ref, u16 count, u16 capacity) of 0x283BC1D8 (24 B) {u32 item id at
+0, flags at +8 (type 82) of 0xF49711FF (12 B) {u32 flag name, bool value at +4, u32 condition at +8}}, SORTED by
item id. Same record files as catwrite.py ({"items": [{"id", "like"}]}).

A record file with "flags": "purchasable" at its top level gets the purchasable flag only: for the game's own items
that another award unlocks later (a reward), so that an outfit holding one can be bought and the reward stays a reward.

For every record: the standard visible + unlocked + purchasable set that 24,106 game items have goes at the end of the last 0xF49711FF block, and the whole list (old records + new ones, sorted) is written as a new copy at the end of its
block and repointed. Everything is PACKED in whole elements (the game relocates each block in place as a packed
array of its type), so nothing else moves. Ids already in the list are left alone.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64
from catwrite import load_records

AWARD = 0xE3A29974                 # the rank-1 award (catalog_rank_definitions_sp)
PAIR_T, PAIR_SZ = 0x100, 112       # award pairs
LIST_OFF = 0x08 + 0x18 + 0x10      # pair -> value -> 0xF64F10F4 -> 0xD7010B19
REC_T, REC_SZ, REC_FLAGS = 0x283BC1D8, 24, 0x08
FLAG_T, FLAG_SZ = 0xF49711FF, 12
BUY = 0x74E82225                   # uf_purchasable: the buy transaction refuses an item without it
STD = [(0xD86924B3, 1, 0), (0x02589EF2, 1, 0), (0x74E82225, 1, 0)]   # uf_visible, uf_unlocked, uf_purchasable; no condition


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    p = Psin(open(sys.argv[1], 'rb').read())
    assert p.structs[PAIR_T][0] == PAIR_SZ and p.structs[REC_T][0] == REC_SZ and p.structs[FLAG_T][0] == FLAG_SZ
    # the award
    hits = [(bi, o) for bi, (t, _) in enumerate(p.blocks) if t == PAIR_T
            for o in range(0, len(p.bdata[bi]), PAIR_SZ) if u32(p.bdata[bi], o) == AWARD]
    assert len(hits) == 1, f'award {AWARD:08X}: {len(hits)} found'
    abi, aoff = hits[0]
    arr = aoff + LIST_OFF
    ab = p.bdata[abi]
    ref, n, cap = u64(ab, arr), u16(ab, arr + 8), u16(ab, arr + 10)
    t, rbi, roff = p.at(ref)
    assert t == REC_T and roff % REC_SZ == 0, 'unlock list not on whole records'
    rb = p.bdata[rbi]
    recs = [bytearray(rb[roff + i * REC_SZ:roff + (i + 1) * REC_SZ]) for i in range(n)]
    ids = [u32(r, 0) for r in recs]
    assert ids == sorted(ids) and len(set(ids)) == n, 'game list not sorted / has duplicates'
    by_id = dict(zip(ids, recs))
    fbi = max(i for i, (bt, _) in enumerate(p.blocks) if bt == FLAG_T)   # new flag elements go to the last block
    fb = p.bdata[fbi]
    assert len(fb) % FLAG_SZ == 0 and len(rb) % REC_SZ == 0
    def flagset(r):
        x = p.ref(u64(r, REC_FLAGS))
        b, k = p.bdata[x[0]], u16(r, REC_FLAGS + 8)
        return [(u32(b, x[1] + i * FLAG_SZ), b[x[1] + i * FLAG_SZ + 4], u32(b, x[1] + i * FLAG_SZ + 8)) for i in range(k)]
    std = next(r for r in recs if flagset(r) == STD)   # a game record with exactly the standard flags
    stdb, sbi, soff = p.at(u64(std, REC_FLAGS))
    assert stdb == FLAG_T and soff % FLAG_SZ == 0
    stdf = bytes(p.bdata[sbi][soff:soff + len(STD) * FLAG_SZ])
    buyf = next(stdf[i:i + FLAG_SZ] for i in range(0, len(stdf), FLAG_SZ) if u32(stdf, i) == BUY)
    added, given = [], set()
    work = []
    for path in sys.argv[3:]:   # the file's "flags" is read once per file, not once per record (57 s of the awards step)
        only = json.load(open(path, encoding='utf-8')).get('flags')
        work += [(src, rec, only) for src, rec in load_records([path])]
    for src, rec, only in work:
        new_id, like = rec['id'], rec['like']
        assert only in (None, 'purchasable'), f'{src}: unknown flags {only}'
        given.add(new_id)
        if new_id in by_id:
            print(f'{new_id:08X} ({src}): already in the award')
            continue
        tm, flags = by_id.get(like, std), buyf if only else stdf
        fref, fn = u64(std, REC_FLAGS), len(flags) // FLAG_SZ
        at = len(fb)
        fb += flags
        r = bytearray(tm)
        struct.pack_into('<I', r, 0, new_id)
        struct.pack_into('<QHH', r, REC_FLAGS, p.mkref(fbi, at, fref), fn, fn)
        by_id[new_id] = r
        added.append(new_id)
        names = ' '.join(f'{u32(flags, k * FLAG_SZ):08X}={flags[k * FLAG_SZ + 4]}' for k in range(fn))
        print(f'{new_id:08X} ({src}) like {like:08X}: flags {names}')
    if added:
        assert len(by_id) <= 0xFFFF, 'an array holds at most 65,535 elements'
        at = len(rb)
        rb += b''.join(by_id[k] for k in sorted(by_id))
        struct.pack_into('<QHH', ab, arr, p.mkref(rbi, at, ref), len(by_id), len(by_id))
    data = p.build()
    open(sys.argv[2], 'wb').write(data)
    # check: read back like the game would (award -> list -> flags)
    q = Psin(data)
    qb = q.bdata[abi]
    n2 = u16(qb, arr + 8)
    t2, b2, o2 = q.at(u64(qb, arr))
    assert t2 == REC_T and o2 % REC_SZ == 0 and o2 + n2 * REC_SZ <= len(q.bdata[b2])
    back, buyable = [], set()
    for i in range(n2):
        o = o2 + i * REC_SZ
        ft, xb, xo = q.at(u64(q.bdata[b2], o + REC_FLAGS))
        k = u16(q.bdata[b2], o + REC_FLAGS + 8)
        assert ft == FLAG_T and xo % FLAG_SZ == 0 and xo + k * FLAG_SZ <= len(q.bdata[xb])
        back.append(u32(q.bdata[b2], o))
        if any((u32(q.bdata[xb], xo + j * FLAG_SZ), q.bdata[xb][xo + j * FLAG_SZ + 4], u32(q.bdata[xb], xo + j * FLAG_SZ + 8)) == (BUY, 1, 0)
               for j in range(k)): buyable.add(back[-1])
    assert back == sorted(by_id) and all(len(b) % q.structs[bt][0] == 0 for (bt, _), b in zip(q.blocks, q.bdata)
                                         if bt in q.structs)
    dead = sorted(given - buyable)
    assert not dead, f'{len(dead)} record items cannot be bought: ' + ' '.join(f'{x:08X}' for x in dead[:10])
    print(f'award {AWARD:08X} unlocks {n} -> {n2} (added {len(added)}); wrote {sys.argv[2]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
