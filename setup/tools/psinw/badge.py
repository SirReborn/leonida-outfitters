"""badge: the pink corner on the tiles of the pieces this mod adds, in the shape and place of the game's own blue "exclusive" corner.

    python -I badge.py tiles <in shop_swatches.zmt> <out.zmt> <the game's shop_swatches.zmt> <the game's catalog_sp.zmt> <folder recipe\\badge>
    python -I badge.py untag <in catalog_sp.zmt> <out.zmt> <the game's catalog_sp.zmt>

tiles: the corner is one more mask of the piece's own tile, tinted pink, drawn by the game's tile shader. Only ids that are in neither of the
game's two files are touched. folder: which.txt ("all" or one id a line), pictures.tsv (picture -> the same picture with the corner),
mask_weight.tsv (how much of a tile a mask covers). Where the corner goes, by the record's flags (+0x44):
  picture tile                 the same picture with the corner in it
  no layer / nothing in slot 0 a corner mask in slot 0, tint 0
  0x10 (slots 1-3 in use)      a corner mask in slot 3, tint 3; when all are full the one that shows least makes room
  halves / thirds              our own copy of that mask with the corner in blue, tint 2 (slot 1: tint 3)
  one plain mask in slot 0     flag 0x10 set, a corner mask in slot 3 (believed, the trial shows it)
  a true-colour pattern (0x8) or a three-channel mask (0x2) in slot 0: not known how to add one, no corner
untag: our records were copied from pieces of the game together with their tags, so 1,000 of them wore the game's blue corner and the line
"Free with Ultimate Edition". The three tags are taken off the pieces that are not the game's; its own keep them."""
import collections, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import u16, u32, u64

PINK = 0xFFA67CFE                      # 0xAABBGGRR: FE7CA6, the pink of the "WS" picture, at full strength
CORNER, HALVES_B, THIRDS_B = 0x76BCD94C26A4333C, 0x692F787C0408466C, 0x039BE746CF6728E4     # name64 of lo_badge_corner / _halves / _thirds
HALVES, THIRDS = 0x809DD704E3B79A8A, 0x556D13B5E3F033D9
TAGS = {0xE286433D: 'blue corner', 0x52E8F0C7: 'Ultimate Edition', 0x400BDAA6: 'Vintage Vice City Pack'}


def catalog_ids(path):
    from catwrite_v2 import WriterV2, ITEM_MAP
    w = WriterV2(open(path, 'rb').read()); return set(w.pairs(ITEM_MAP))


def corner(L, colour, weight):
    """(layer record with the corner or None, how)"""
    if L is None:
        L = bytearray(88); struct.pack_into('<3f', L, 76, 1.0, 1.0, 1.0); how = 'colour only'
    else: L = bytearray(L); how = None
    T = [u64(L, 8 * i) for i in range(4)]; t = [u32(L, 40 + 4 * i) for i in range(4)]; f = u32(L, 68)
    if struct.unpack_from('<f', L, 76)[0] != 1.0: return None, 'its mask is tiled'
    if f & 0x10:
        if T[1] == THIRDS: return None, 'thirds over a fabric'
        if T[3]:
            rgb = lambda c: [c >> s & 255 for s in (0, 8, 16)]
            shows = lambda i: weight.get(T[i], .5) * (t[i] >> 24) * (8 + sum(abs(a - b) for a, b in zip(rgb(t[i]), rgb(colour))))
            i = min((i for i in (1, 2, 3)), key=shows)
            if T[i] in (HALVES, THIRDS) and shows(i): return None, 'every slot shows something'
            how = 'slot 3, the faintest mask left out'
            for k in range(i, 3): T[k], t[k] = T[k + 1], t[k + 1]
        T[3], t[3] = CORNER, PINK; how = how or 'slot 3'
        if f & 0x20: f &= ~0x20; how += ', fabric not turned'      # 0x20 = the fabric lies a quarter turn round (its angle 3C72FD1C); it would take the corner with it
    elif not T[0]: T[0], t[0] = CORNER, PINK; how = how or 'print on a colour'
    elif T[0] in (HALVES, THIRDS) and not f & 0xE:
        if t[2] >> 24: return None, 'stripes in three colours'
        T[0], t[2] = HALVES_B if T[0] == HALVES else THIRDS_B, PINK; how = 'stripes'
    elif f & 8: return None, 'true-colour pattern'
    elif f & 2: return None, 'three-channel mask'
    elif f & 1 or any(T[1:]) or t[1] >> 24 or t[2] >> 24 or t[3] >> 24: return None, 'one mask, more than one colour'
    else: T[3], t[3], f = CORNER, PINK, f | 0x10; how = 'one mask, slots switched on'          # believed: 0x10 = slots 1 to 3 are drawn
    struct.pack_into('<I', L, 68, f); struct.pack_into('<4Q', L, 0, *T); struct.pack_into('<4I', L, 40, *t)
    return bytes(L), how


def tiles(src, dst, game, catalog, folder):
    from swatchwrite import Swatches, LSZ
    lines = lambda n: [l.split() for l in open(os.path.join(folder, n), encoding='utf-8') if l.strip() and l[0] != '#']
    s = Swatches(open(src, 'rb').read()); g = Swatches(open(game, 'rb').read()); before = dict(s.by_id); lay0 = bytes(s.p.bdata[s.lbi])
    slot = {u32(e, 0): (a, b) for a, r in enumerate(s.rows) for b, e in enumerate(r) if e}
    flags = {u64(e, 0x18) >> 56 for e in before.values() if u64(e, 0x18)}; assert len(flags) == 1; flags = flags.pop() << 56      # the top byte of every layer reference
    ours = set(before) - set(g.by_id) - catalog_ids(catalog)
    which = [l[0].strip() for l in lines('which.txt')]
    todo = sorted(ours) if which == ['all'] else [int(x, 16) for x in which]
    bad = [f'{i:08X}' for i in todo if i not in ours]; assert not bad, f'not a tile of ours: {bad[:5]}'
    pic = {int(a[0], 16): int(a[1], 16) for a in lines('pictures.tsv')}; weight = {int(a[0], 16): float(a[1]) for a in lines('mask_weight.tsv')}
    done, how = {}, collections.Counter()
    for i in todo:
        e = bytearray(before[i]); x = s.p.ref(u64(e, 0x18)); p = u64(e, 0x10); lb = s.p.bdata[s.lbi]
        if p:
            if p not in pic or x: how['NO CORNER: a picture of the game' if not x else 'NO CORNER: picture and layer'] += 1; continue
            struct.pack_into('<Q', e, 0x10, pic[p]); how['picture'] += 1
        else:
            L, h = corner(bytes(lb[x[1]:x[1] + LSZ]) if x else None, u32(e, 8), weight)
            if L is None: how['NO CORNER: ' + str(h)] += 1; continue
            how[h] += 1
            if x: lb[x[1]:x[1] + LSZ] = L                      # every record has one owner: changed in place
            else: struct.pack_into('<Q', e, 0x18, s.p.mkref(s.lbi, len(lb), flags)); lb += L
            done[i] = L
        a, b = slot[i]; s.rows[a][b] = s.by_id[i] = bytes(e); done.setdefault(i, None)
    data = s.build(); q = Swatches(data); ql = q.p.bdata[q.lbi]
    # read back: the game's tiles and layer records as they were, nothing but the asked-for entries changed
    gone = {(q.p.ref(u64(q.by_id[i], 0x18)) or (0, -1))[1] for i in done}
    assert set(q.by_id) == set(before) and all(q.by_id[i] == e for i, e in before.items() if i not in done), 'another tile changed'
    assert all(bytes(ql[o:o + LSZ]) == lay0[o:o + LSZ] for o in range(0, len(lay0), LSZ) if o not in gone), 'another layer record changed'
    for i, e in g.by_id.items(): assert before[i] == q.by_id[i], f'{i:08X}: a tile of the game'
    for i, L in done.items():
        x = q.p.ref(u64(q.by_id[i], 0x18)); assert q.by_id[i][:0x10] == before[i][:0x10] and (L is None or bytes(ql[x[1]:x[1] + LSZ]) == L)
    open(dst, 'wb').write(data)
    print(f'pink corner on {len(done)} of {len(todo)} tiles of ours: ' + '; '.join(f'{k}: {n}' for k, n in how.most_common()) + f'; {len(before) - len(done)} other tiles unchanged; wrote {dst} ({len(data)} bytes)')


def untag(src, dst, game):
    from catwrite_v3 import WriterV3, ITEM_MAP
    own = catalog_ids(game); w = WriterV3(open(src, 'rb').read()); p = w.p; it, o = w.tag_member(); P = w.pairs(ITEM_MAP); n = collections.Counter(); users = collections.Counter()
    for v in P.values():
        if u16(v, o + 8): users[p.ref(u64(v, o))] += 1
    changed = 0
    for i, v in P.items():
        c = u16(v, o + 8)
        if i in own or not c: continue
        r = p.ref(u64(v, o)); b = p.bdata[r[0]]; old = [bytes(b[r[1] + 8 * k:r[1] + 8 * k + 8]) for k in range(c)]
        new = [e for e in old if u32(e, 0) not in TAGS]
        if len(new) == c: continue
        assert users[r] == 1, f'{i:08X}: shared tag array'
        for e in old:
            if u32(e, 0) in TAGS: n[TAGS[u32(e, 0)]] += 1
        v = bytearray(v); b[r[1]:r[1] + 8 * len(new)] = b''.join(new)       # the array only gets shorter, in its own place
        struct.pack_into('<QHH', v, o, u64(v, o) if new else 0, len(new), len(new)); P[i] = bytes(v); changed += 1
    w.put_pairs(ITEM_MAP, P); data = p.build(); open(dst, 'wb').write(data)
    print(f'game tags taken off {changed} pieces of ours: ' + ', '.join(f'{k} {c}' for k, c in n.items()) + f'; wrote {dst} ({len(data)} bytes)')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 6 and a[0] == 'tiles': tiles(*a[1:])
    elif len(a) == 4 and a[0] == 'untag': untag(*a[1:])
    else: sys.exit(__doc__)
