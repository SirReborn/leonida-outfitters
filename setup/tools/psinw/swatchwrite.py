"""swatchwrite: the game's shop_swatches.zmt + record files -> a shop_swatches.zmt with a tile for each record's id.

    python -I swatchwrite.py [--plain 0xAABBGGRR | --texture NAME64HEX] <game shop_swatches.zmt> <out.zmt> <records.json>...
    python -I swatchwrite.py check <shop_swatches.zmt>...        read-only: map rules of a file

Why: the wardrobe's square tile of a piece is a "dynamic art" swatch looked up BY ITEM ID in
data.rpf/data/dynamic_art/shop_swatches.zmt (handoff/review-2026-12-11/C-names-text-ui-assets.md, C1). An added id
has no entry. Each record gets a copy of its template's (`like`) entry under the new id, with its own copy of the
template's layer record (the game's file never shares one: 7,465 refs, 7,465 records). Optional per record:
`"swatch": {"colour": "0xAARRGGBB"}` = another base colour (member FBA9FC9E).
--plain: every record gets the SAME plain tile instead: that colour only, no texture, no layer record (the form of
307 of the game's own entries). THE COLOUR IS 0xAABBGGRR (in-game 2026-12-12: 0xFFFE7CA6 showed as purple A67CFE,
so red is the LOW byte; Reborn's logo pink FE7CA6 = 0xFFA67CFE).
--texture: every record gets the same PICTURE tile: texture name64 only, colour 0, no layer (the form of 986 game
entries). The standard tile of an added piece = "WS" (name64 of ws_tile_default 13B81404B91CB06B, in our pack's
own store, ttpfnew.py).

Layout (PSIN, root 0xA29CFCD8 in block 4): +0 u32 groups, +4 u32 count, +8 ref -> block 2 = map 0x76D87206
(item id -> 0xBD8EE89E); +0x10 the same for map 0xBFD148D4 (block 3, left alone).
Map block = groups of 0x101 (656 B): 16 control bytes + 16 slots of 40 B {u32 key, 4 B, value 32 B}.
  value: +0 u32 ARGB colour, +4 u32, +8 u64 texture name64, +0x10 ref -> layer record 0x36ECFC5F (88 B, block 1) or
  null, +0x18 u32, +0x1C u32.   (entry offsets = value offsets + 8)
  control = key & 0x7F, 0x80 = empty (slot all zero); home group = (key >> 7) & (groups - 1); a full group sends
  the key to the next one (wrapping); slots fill from 0; groups = smallest power of 2 (>= 2) with
  count < 16 * groups * 7/8. All of this holds for both maps of the game's file (`check`). Same table as the text
  tables' (textwrite.py). Past 7/8 the map is rebuilt with twice the groups, entries in their old order.
New layer records are appended to block 1 PACKED (whole 88-B elements, psin-loader-rules.md).
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u32, u64

ESZ = 40
GRP = 16 + 16 * ESZ
LAYER, LSZ = 0x36ECFC5F, 88
MAPT = 0x101
ROOT = 0xA29CFCD8


def hx(v):
    return int(v, 16) if isinstance(v, str) else int(v)


def groups_for(n):
    g = 2
    while 16 * g * 7 <= n * 8:
        g *= 2
    return g


def read_map(b):
    """[[entry bytes or None] * 16] per group."""
    assert len(b) % GRP == 0
    rows = []
    for g in range(len(b) // GRP):
        row = []
        for s in range(16):
            e = bytes(b[g * GRP + 16 + ESZ * s:g * GRP + 16 + ESZ * (s + 1)])
            c = b[g * GRP + s]
            if c == 0x80:
                assert e == bytes(ESZ), f'group {g} slot {s}: empty slot holds data'
                row.append(None)
            else:
                assert c == u32(e, 0) & 0x7F, f'group {g} slot {s}: control byte'
                row.append(e)
        rows.append(row)
    return rows


def insert(rows, e):
    G = len(rows)
    g = (u32(e, 0) >> 7) & (G - 1)
    for _ in range(G):
        if None in rows[g]:
            rows[g][rows[g].index(None)] = e
            return
        g = (g + 1) & (G - 1)
    raise RuntimeError('map full')


def write_map(rows):
    out = bytearray()
    for row in rows:
        out += bytes((u32(e, 0) & 0x7F) if e else 0x80 for e in row)
        for e in row:
            out += e if e else bytes(ESZ)
    return out


def check_rows(rows, strict_size=True):
    G = len(rows)
    assert G >= 2 and G & (G - 1) == 0, f'{G} groups: not a power of 2'
    full = [None not in r for r in rows]
    seen = set()
    for g, row in enumerate(rows):
        hole = False
        for e in row:
            if e is None:
                hole = True
                continue
            assert not hole, f'group {g}: hole before an entry'
            k = u32(e, 0)
            assert k not in seen, f'{k:08X} twice'
            seen.add(k)
            h = (k >> 7) & (G - 1)
            assert all(full[(h + i) & (G - 1)] for i in range((g - h) & (G - 1))), f'{k:08X} unreachable'
    if strict_size:
        assert G == groups_for(len(seen)), (G, len(seen), groups_for(len(seen)))
    return seen


class Swatches:
    def __init__(s, data):
        p = s.p = Psin(data)
        t, s.rbi, roff = p.at(p.root_ref)
        assert t == ROOT and roff == 0 and len(p.bdata[s.rbi]) == 32, 'not a shop_swatches root'
        r = p.bdata[s.rbi]
        s.groups, s.count = u32(r, 0), u32(r, 4)
        mt, s.mbi, moff = p.at(u64(r, 8))
        assert mt == MAPT and moff == 0 and p.structs[MAPT][0] == GRP
        s.lbi = next(i for i, (bt, _) in enumerate(p.blocks) if bt == LAYER)
        assert p.structs[LAYER][0] == LSZ and len(p.bdata[s.lbi]) % LSZ == 0
        s.rows = read_map(p.bdata[s.mbi])
        assert len(s.rows) == s.groups
        s.keys = check_rows(s.rows)
        assert len(s.keys) == s.count
        s.by_id = {u32(e, 0): e for row in s.rows for e in row if e}
        # every layer ref is on the element grid and in bounds
        nl = len(p.bdata[s.lbi]) // LSZ
        for e in s.by_id.values():
            x = p.ref(u64(e, 0x18))
            assert x is None or (x[0] == s.lbi and x[1] % LSZ == 0 and x[1] // LSZ < nl), f'{u32(e, 0):08X}: layer ref'

    def add(s, new_id, like, colour=None, plain=False, texture=None):
        p = s.p
        e = bytearray(ESZ) if plain else bytearray(s.by_id[like])
        struct.pack_into('<I', e, 0, new_id)
        if colour is not None:
            struct.pack_into('<I', e, 8, colour)
        if texture is not None:   # 2026-12-14: set before the insert (was: a scan of every slot per record afterwards)
            struct.pack_into('<Q', e, 0x10, texture)
        x = p.ref(u64(e, 0x18))
        if x is not None:
            lb = p.bdata[s.lbi]
            off = len(lb)
            lb += lb[x[1]:x[1] + LSZ]
            struct.pack_into('<Q', e, 0x18, p.mkref(s.lbi, off, u64(e, 0x18)))
        e = bytes(e)
        if groups_for(s.count + 1) != len(s.rows):  # past 7/8: twice the groups, old order
            old = [x for row in s.rows for x in row if x]
            s.rows = [[None] * 16 for _ in range(groups_for(s.count + 1))]
            for x in old:
                insert(s.rows, x)
        insert(s.rows, e)
        s.by_id[new_id] = e
        s.count += 1

    def build(s):
        p = s.p
        p.bdata[s.mbi] = write_map(s.rows)
        p.blocks[s.mbi][1] = len(p.bdata[s.mbi])
        p.blocks[s.lbi][1] = len(p.bdata[s.lbi])
        struct.pack_into('<II', p.bdata[s.rbi], 0, len(s.rows), s.count)
        return p.build()


def main():
    a = sys.argv[1:]
    plain = texture = None
    if a and a[0] == '--plain':
        plain = hx(a[1]); a = a[2:]
    if a and a[0] == '--texture':
        texture = int(a[1], 16); plain = 0; a = a[2:]
    if len(a) >= 2 and a[0] == 'check':
        for path in a[1:]:
            sw = Swatches(open(path, 'rb').read())
            assert sw.p.build() == bytes(open(path, 'rb').read()), 'rebuild differs'
            print(f'{path}: {sw.count} tiles in {sw.groups} groups, {len(sw.p.bdata[sw.lbi]) // LSZ} layer records, '
                  f'every map rule holds, rebuild is byte-identical')
        return
    if len(a) < 3:
        sys.exit(__doc__)
    src = open(a[0], 'rb').read()
    sw = Swatches(src)
    before = dict(sw.by_id)
    n0, l0 = sw.count, len(sw.p.bdata[sw.lbi]) // LSZ
    added, skipped = [], []
    for path in a[2:]:
        for it in json.load(open(path, encoding='utf-8'))['items']:
            i, like = hx(it['id']), hx(it['like'])
            if i in sw.by_id:
                print(f'{i:08X}: has a tile already')
                continue
            if plain is not None:
                sw.add(i, like, plain, plain=True, texture=texture)
                added.append((i, None)); continue
            if like not in sw.by_id:
                skipped.append(i)
                print(f'{i:08X}: template {like:08X} has no tile: none added')
                continue
            col = it.get('swatch', {}).get('colour')
            sw.add(i, like, None if col is None else hx(col))
            added.append((i, like))
    data = sw.build()
    # read back: all game tiles unchanged, each new one = its template's but for id (+ colour) and its own layer copy
    q = Swatches(data)
    assert q.count == n0 + len(added)
    assert all(q.by_id[k] == e for k, e in before.items()), 'a game tile changed'
    ql, pl = q.p.bdata[q.lbi], Psin(src)
    ol = pl.bdata[q.lbi]
    assert ql[:len(ol)] == ol, 'game layer records changed'
    for i, like in added:
        if like is None:
            assert q.by_id[i] == struct.pack('<IIIIQ', i, 0, plain, 0, texture or 0) + bytes(ESZ - 24); continue
        e, t = q.by_id[i], before[like]
        assert e[12:0x18] == t[12:0x18] and e[0x20:] == t[0x20:]
        xe, xt = q.p.ref(u64(e, 0x18)), q.p.ref(u64(t, 0x18))
        assert (xe is None) == (xt is None)
        if xe:
            assert xe[1] >= len(ol) and ql[xe[1]:xe[1] + LSZ] == ql[xt[1]:xt[1] + LSZ]
    open(a[1], 'wb').write(data)
    print(f'tiles {n0} -> {q.count} in {q.groups} groups, layer records {l0} -> {len(ql) // LSZ}; '
          f'added {", ".join(f"{i:08X} like {l:08X}" if l is not None else f"{i:08X} plain" for i, l in added[:20]) or "none"}{" ..." if len(added) > 20 else ""}; '
          f'{len(skipped)} without a template tile; wrote {a[1]} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
