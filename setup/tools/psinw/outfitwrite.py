"""outfitwrite.py (extension of pricewrite.py, 2026-12-13; moved here from tools/re/scratch-outfits; used by the
NOT tested in game yet):
an OUTFIT = a multi-item catalog_price_sp Bundle shaped like the game's own wardrobe outfits (e.g. F3189102
"Satin Suit, T-Shirt & Brogues").

    python -I outfitwrite.py <catalog_price_sp.zmt> <out.zmt> <outfits.tsv>

outfits.tsv, one outfit per line (tab or space separated, '#' = comment):
    <bundle key hex | name> <item,item,...> <tag,tag,... | -> <ui template bundle hex> <name label hex> [<subtitle label hex> [<equipped 0|1>]]
  - bundle key: 8 hex digits, or a name (key = joaat(name)), e.g. ws_outfit_fox_fursuit
  - tags: Tags list entries {key, type 0x42D03BDE}; the game's Jason outfits use C196D54A (outfit; makes the
    script treat the bundle as category 857A36BB), BA83522E (Jason), FB9183FC, 94C8748A. `-` = that default set.
  - ui template: an existing bundle with a BundlesUI pair (e.g. F3189102); its texture list (A26A72DD) is copied,
    so the page shows THAT outfit's picture until we have our own.
  - labels: hashes for UI property types 00DCA6E6 (name) and 1E32A1BB (short name) = <name label>,
    73186832 (subtitle) = <subtitle label> (default: the name label). The text goes into our text table (textwrite).
Writes, each in key order (the exe binary-searches): a Bundles pair {Key, Tags [...], Items [one 5E46DBC5 per item:
Equipped (default 0 = the shape of the 44 cash-priced store outfits; the 53 free wardrobe outfits have 1), Quantity 1, MinQuantity 0, no slots, no children], 1A119766 [E4DF46D5 "default"]} and a BundlesUI pair
(00000104: {Key, BE8D71A3 {Key, C9B8217D [102B3CF2 {type, 33429E55 [label]}...], A26A72DD [C583E822 copies]}}).
The cost is NOT written here: run pricewrite after it with a line `<bundle> - <dollars>` or `<bundle> - free`
(pricewrite then sees the bundle and only adds its BundleAcquireCosts pair).
Check every output as usual: rules.py ALL RULES OK, fixcheck.py 0, pricewrite --dump diff.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # ws-setup: relative
from psin import u16, u32
from psinedit import append, last_block, arr, set_arr
from pricewrite import Price, joaat, M_BUNDLES, T_ITEM, T_HASH, DEFAULT

M_UI = 0xD0                     # root +0xD0 E1070AC4 = BundlesUI (pairs 00000104, value BE8D71A3 at +8)
T_TAG, T_PROP, T_TEX = 0xA875CC64, 0x102B3CF2, 0xC583E822
TAG_TYPE = 0x42D03BDE
JASON_OUTFIT_TAGS = [0x94C8748A, 0xBA83522E, 0xC196D54A, 0xFB9183FC]   # = F3189102's Tags
P_NAME, P_SUB, P_SHORT = 0x00DCA6E6, 0x73186832, 0x1E32A1BB


class Outfits(Price):
    def add_outfit_bundle(s, key, items, tags, equipped=0):
        hb = last_block(s.p, T_HASH)
        ho = append(s.p, hb, struct.pack('<I', DEFAULT))
        eb = last_block(s.p, T_ITEM)
        eo = None
        for it in items:
            e = bytearray(48)
            struct.pack_into('<IBBH', e, 0, it, equipped, 0, 1)   # Key, Equipped, pad, Quantity u16 at +6
            o = append(s.p, eb, bytes(e))
            eo = o if eo is None else eo
        pr = bytearray(64)
        struct.pack_into('<I', pr, 0, key)
        struct.pack_into('<I', pr, 8, key)
        if tags:
            tb = last_block(s.p, T_TAG)
            to = append(s.p, tb, b''.join(struct.pack('<II', t, TAG_TYPE) for t in sorted(tags)))
            set_arr(s.p, pr, 0x10, tb, to, len(tags))
        set_arr(s.p, pr, 0x20, eb, eo, len(items))
        set_arr(s.p, pr, 0x30, hb, ho, 1)
        s.insert_pair(M_BUNDLES, bytes(pr))

    def add_ui(s, key, like, name, sub):
        _, hit = s.find(M_UI, like)
        assert hit is not None, f'{like:08X} has no BundlesUI pair'
        bi, _, _, _ = s.map(M_UI)
        tpl = s.p.bdata[bi]
        # texture list: packed copy of the template's C583E822 elements
        tr, tn, _ = arr(tpl, hit + 8 + 0x18)
        pr = bytearray(48)
        struct.pack_into('<I', pr, 0, key)
        struct.pack_into('<I', pr, 8, key)
        if tn:
            xb, xo = s.p.ref(tr)
            raw = bytes(s.p.bdata[xb][xo:xo + 24 * tn])
            nb = last_block(s.p, T_TEX)
            no = append(s.p, nb, raw)
            set_arr(s.p, pr, 8 + 0x18, nb, no, tn)
        # properties: name, subtitle, short name; each its own one-hash array
        hb = last_block(s.p, T_HASH)
        props = b''
        for ty, lab in ((P_NAME, name), (P_SUB, sub), (P_SHORT, name)):
            ho = append(s.p, hb, struct.pack('<I', lab))
            e = bytearray(24)
            struct.pack_into('<I', e, 0, ty)
            set_arr(s.p, e, 8, hb, ho, 1)
            props += bytes(e)
        pb = last_block(s.p, T_PROP)
        po = append(s.p, pb, props)
        set_arr(s.p, pr, 8 + 0x08, pb, po, 3)
        s.insert_pair(M_UI, bytes(pr))


def bundles(data):
    """{outfit key: [item ids]} of every outfit of a catalog_price_sp (tag C196D54A); for the outfit tiles (swatchwrite recipe)"""
    s = Price(data); bi, off, n, sz = s.map(M_BUNDLES); b = s.p.bdata[bi]; out = {}
    for i in range(n):
        o = off + i * sz; r, c, _ = arr(b, o + 0x10); x = s.p.ref(r) if c else None
        if 0xC196D54A not in [u32(s.p.bdata[x[0]], x[1] + 8 * j) for j in range(c if x else 0)]: continue
        r, c, _ = arr(b, o + 0x20); x = s.p.ref(r) if c else None
        out[u32(b, o)] = [u32(s.p.bdata[x[0]], x[1] + 48 * j) for j in range(c if x else 0)]
    return out


def hx_or_name(t):
    return int(t, 16) if len(t) == 8 and all(c in '0123456789abcdefABCDEF' for c in t) else joaat(t)


def main(a):
    o = Outfits(open(a[0], 'rb').read())
    for ln in open(a[2], encoding='utf-8'):
        ln = ln.split('#')[0].split()
        if not ln:
            continue
        key = hx_or_name(ln[0])
        items = [int(x, 16) for x in ln[1].split(',')]
        tags = JASON_OUTFIT_TAGS if ln[2] == '-' else [int(x, 16) for x in ln[2].split(',')]
        like, name = int(ln[3], 16), int(ln[4], 16)
        sub = int(ln[5], 16) if len(ln) > 5 else name
        eq = int(ln[6]) if len(ln) > 6 else 0
        assert o.find(M_BUNDLES, key)[1] is None, f'{key:08X} is a bundle already'
        o.add_outfit_bundle(key, items, tags, eq)
        o.add_ui(key, like, name, sub)
        print(f'{key:08X}: outfit bundle, {len(items)} items, tags {",".join(f"{t:08X}" for t in tags)}, UI like {like:08X}')
    open(a[1], 'wb').write(o.p.build())
    print('wrote', a[1])


if __name__ == '__main__':
    main(sys.argv[1:])
