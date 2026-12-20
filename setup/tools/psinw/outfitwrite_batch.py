"""outfitwrite_batch.py (outfits-native-1, 2026-12-14): tools/psinw/outfitwrite.py for thousands of outfits.

    python -I outfitwrite_batch.py <catalog_price_sp.zmt> <out.zmt> <outfits.tsv>
    python -I outfitwrite_batch.py --sequential <catalog_price_sp.zmt> <out.zmt> <outfits.tsv>   (= outfitwrite.py)

Same input lines and the same records as outfitwrite.py (it imports its Outfits class). The only change: the pair
inserts into Bundles (root +0x10) and BundlesUI (root +0xD0) are deferred and merged into each map ONCE (one ref
pass per map, as pricewrite.py's batched path does), instead of one psinedit.insert (a walk over every ref of the
file) per pair. Every append happens in the same order as in outfitwrite.py, so the bytes are the same: proved by
running both on the same input (build.sh "proof"; cmp must say nothing).
"""
import os, struct, sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))  # ws-setup: relative
from psin import u16, u32, u64
from psinedit import append, last_block, arr, set_arr, ref_fields
from pricewrite import M_BUNDLES, MAPNAME
import outfitwrite as OW
from outfitwrite import Outfits, hx_or_name, JASON_OUTFIT_TAGS, M_UI

MAPNAME.setdefault(M_UI, 'BundlesUI')


class Batch(Outfits):
    def __init__(s, data):
        super().__init__(data)
        s.pend = {M_BUNDLES: [], M_UI: []}

    def insert_pair(s, m, data):          # deferred (outfitwrite calls this once per Bundles / BundlesUI pair)
        assert s.find(m, u32(data, 0))[1] is None, f'{u32(data, 0):08X} already in {MAPNAME[m]}'
        s.pend[m].append(bytes(data))

    def add_outfit_bundle(s, key, items, tags, equipped=0):
        if items:
            return super().add_outfit_bundle(key, items, tags, equipped)
        # round 11, bare outfit: the same record with an empty Items array (count 0, ref 0)
        hb = last_block(s.p, OW.T_HASH); ho = append(s.p, hb, struct.pack('<I', OW.DEFAULT))
        pr = bytearray(64)
        struct.pack_into('<I', pr, 0, key); struct.pack_into('<I', pr, 8, key)
        tb = last_block(s.p, OW.T_TAG)
        to = append(s.p, tb, b''.join(struct.pack('<II', t, OW.TAG_TYPE) for t in sorted(tags)))
        set_arr(s.p, pr, 0x10, tb, to, len(tags))
        set_arr(s.p, pr, 0x30, hb, ho, 1)
        s.insert_pair(M_BUNDLES, bytes(pr))

    def flush(s):
        for m in (M_BUNDLES, M_UI):
            if not s.pend[m]:
                continue
            bi, off, n, sz = s.map(m)
            b = s.p.bdata[bi]
            end = off + n * sz
            new = sorted(s.pend[m], key=lambda d: u32(d, 0))
            assert len({u32(d, 0) for d in new}) == len(new), 'key twice in the new pairs'
            old = [bytes(b[off + i * sz:off + (i + 1) * sz]) for i in range(n)]
            merged, i, j = [], 0, 0
            while i < len(old) or j < len(new):
                if j == len(new) or (i < len(old) and u32(old[i], 0) < u32(new[j], 0)):
                    merged.append(old[i]); i += 1
                else:
                    assert i == len(old) or u32(old[i], 0) != u32(new[j], 0), 'key twice'
                    merged.append(new[j]); j += 1
            assert n + len(new) <= 0xFFFF, f'{MAPNAME[m]}: {n + len(new)} pairs, over the u16 count'
            grow = len(new) * sz
            own = (s.rb, s.ro + m + 8)
            for fb, fo in ref_fields(s.p):
                if (fb, fo) == own:
                    continue
                r = u64(s.p.bdata[fb], fo)
                x = s.p.ref(r)
                if x is None or x[0] != bi or x[1] < off:
                    continue
                assert x[1] >= end, f'ref into the middle of {MAPNAME[m]}: use --sequential'
                struct.pack_into('<Q', s.p.bdata[fb], fo, s.p.mkref(bi, x[1] + grow, r))
            b[off:end] = b''.join(merged)
            s.p.blocks[bi][1] = len(b)
            s.set_count(m, n + len(new))
            print(f'{MAPNAME[m]}: {n} -> {n + len(new)} pairs')
            s.pend[m] = []


def main(a):
    seq = a[0] == '--sequential'
    if seq: a = a[1:]
    o = (Outfits if seq else Batch)(open(a[0], 'rb').read())
    keys, n = set(), 0
    for ln in open(a[2], encoding='utf-8'):
        ln = ln.split('#')[0].split()
        if not ln:
            continue
        key = hx_or_name(ln[0])
        items = [] if ln[1] == '-' else [int(x, 16) for x in ln[1].split(',')]   # '-' = no piece (bare outfit)
        tags = JASON_OUTFIT_TAGS if ln[2] == '-' else [int(x, 16) for x in ln[2].split(',')]
        like, name = int(ln[3], 16), int(ln[4], 16)
        sub = int(ln[5], 16) if len(ln) > 5 else name
        eq = int(ln[6]) if len(ln) > 6 else 0
        assert o.find(M_BUNDLES, key)[1] is None and key not in keys, f'{key:08X} is a bundle already'
        keys.add(key)
        o.add_outfit_bundle(key, items, tags, eq)
        o.add_ui(key, like, name, sub)
        n += 1
    if not seq:
        o.flush()
    open(a[1], 'wb').write(o.p.build())
    print(f'wrote {a[1]}: {n} outfit bundles ({"sequential" if seq else "batched"})')


if __name__ == '__main__':
    main(sys.argv[1:])
