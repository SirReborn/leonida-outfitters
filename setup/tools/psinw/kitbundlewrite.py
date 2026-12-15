"""kitbundlewrite.py: add COSTUME BUNDLES (kit "outfits", record 0xA9D57751) to an add-on MetaPed kit file.

    python -I kitbundlewrite.py <our kit.zmt> <game character_kits_streamed.zmt> <out.zmt> <bundles.tsv>
    python -I kitbundlewrite.py --dump <kit.zmt> [key hex ...]     every bundle: section, key, tags, lists, members
    python -I kitbundlewrite.py --same <a.zmt> <b.zmt>             every block of a is byte-identical in b (b may have more)

Why (handoff/research-out/outfit-entries-native-page.md): a wardrobe / shop OUTFIT entry (catalog_price_sp bundle
tagged C196D54A) lists and wears only when its key passes func_378981 = `_DOES_KIT_EXIST(0, key)` or
`_DOES_OUTFIT_EXIST(0, key)`. Each of the game's 107 multi-item outfits has a costume bundle of the SAME key in the
bundle section 0 (root +0x68) of packs/base/data/character_kits_streamed.zmt; the CHARACTER_KITS on-loaded callback
(exe 0x3E46D00, at 0x3E4714D) merges that section into OUTFIT store 0 ([0xAB56730] = kit manager 0xAB566B0 + 0x80),
which `_DOES_OUTFIT_EXIST` searches (0x3E479C0 -> 0x6D2A80 -> 0x3E22FC0). Wearing then applies that bundle with each
member in its own StateName (func_768241 -> func_605D1D, outfit flag 1). Our add-on kit file is a second
CHARACTER_KITS file, merged the same way (always-loaded-kits.md), so a bundle written into ITS section 0 is resident.

bundles.tsv, one bundle per line (tab or space separated, '#' = comment):
    <key hex | name> <template bundle hex> <item:state,item:state,...> [<category,category,... | auto>]
  - key: 8 hex digits, or a name (key = joaat(lower-case name)), e.g. ws_outfit_fox_fursuit
  - template: a costume bundle of the GAME file (e.g. C5D3E806, Jason, 5 members). Copied from it: the tag map
    (2D497CDB kit type, 33045A8D categories, 3A57A0FC, A752F342 ...), the 9A289423 int-list map, +0x04, +0x48, +0x4C.
  - members: item hex : state (hex, or a name such as base -> joaat). Members may be any resident kit asset (ours or
    the game's). The game's own costume twins may hold a piece that is in no catalog (7 of 107, e.g. 41102F7B).
  - categories: the 33045A8D values. `auto` (default) = the MetaPed category (+0x18) of each member's kit asset, in
    member order, distinct (the shape of 59+ of the game's 107 twins: their list = the members' categories).
    The 9A289423 lists (D0CB1E53 / FC1147BD on the game's twins, one int per category, all 0 on 100 of 107) are
    written with one 0 per category; a template whose lists hold anything but 0 is refused.
Layout written (new blocks appended after the existing ones, so every existing block and ref is unchanged):
  A9D57751 records (0x50 B, contiguous) | 00000100 tag elements (0x18 B {key, +8 array {n, n, ref}}) | 0000004A u32
  values | 00000104 int-list elements | 00000014 i32 values | 67E54CB2 members (8 B {item, state}); root +0x68 =
  {n, n, ref first record}. Refused when our file already has bundles in section 0 (they would have to be moved).
Check every output: rules.py (only the input's own 2 inline_array FAILs may remain), fixcheck.py 0, --dump, --same.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64

BUNDLE, MEMBER, ROOT = 0xA9D57751, 0x67E54CB2, 0x8DCB4CF5
REC = 0x50
T_CATS = 0x33045A8D
SEC0 = 0x68          # root +0x60 = inline array of 2 x 4C70A132 {+8 array 593BC9C3}; section 0 array at +0x68


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def hx_or_name(t):
    return int(t, 16) if len(t) == 8 and all(c in '0123456789abcdefABCDEF' for c in t) else joaat(t)


def root_bytes(p):
    bi, off = p.ref(p.root_ref)
    assert p.blocks[bi][0] == ROOT
    return bi, off


def blk_of(p, r):
    x = p.ref(r)
    return None if x is None else (x[0], x[1], p.blocks[x[0]][0])


def arr92(p, buf, o, es):
    """(type, [raw element bytes]) of the type-92 array at buf+o {u32 n, u32 n, u64 ref}."""
    n = u32(buf, o)
    assert u32(buf, o + 4) == n
    x = blk_of(p, u64(buf, o + 8))
    if not n or x is None: return None, []
    return x[2], [bytes(p.bdata[x[0]][x[1] + es * i:x[1] + es * (i + 1)]) for i in range(n)]


def map113(p, rec, o):
    """(flag bytes, element type, [raw elements]) of the type-113 map at rec+o {8 B, u64 ref, u16 n, u16 cap}."""
    n, cap = u16(rec, o + 0x10), u16(rec, o + 0x12)
    assert n == cap
    x = blk_of(p, u64(rec, o + 8))
    if not n or x is None: return bytes(rec[o:o + 8]), None, []
    sz = p.structs[x[2]][0]
    return bytes(rec[o:o + 8]), x[2], [bytes(p.bdata[x[0]][x[1] + sz * i:x[1] + sz * (i + 1)]) for i in range(n)]


def bundles(p, section=0):
    bi, off = root_bytes(p)
    root = p.bdata[bi][off:off + 0xC0]
    o = SEC0 + 0x30 * section
    n, ref = u32(root, o), u64(root, o + 8)
    if not n: return []
    b, bo, t = blk_of(p, ref)
    assert t == BUNDLE
    return [bytes(p.bdata[b][bo + REC * k:bo + REC * (k + 1)]) for k in range(n)]


def describe(p, rec):
    def tags(o, es):
        _, et, els = map113(p, rec, o)
        out = []
        for e in els:
            vt, vals = arr92(p, e, 8, es)
            out.append(f'{u32(e, 0):08X}=' + '|'.join(f'{u32(v, 0):X}' for v in vals))
        return out
    _, mem = arr92(p, rec, 0x38, 8)
    return (f'{u32(rec, 0):08X}\t' + ' '.join(tags(8, 4)) + '\t' + ' '.join(tags(0x20, 4)) + '\t' +
            ' '.join(f'{u32(m, 0):08X}:{u32(m, 4):08X}' for m in mem) +
            f'\t+04 {u32(rec, 4):08X} +48 {u32(rec, 0x48):08X} +4C {u32(rec, 0x4C):08X}')


def kit_categories(*ps):
    """{kit asset id: MetaPed category (+0x18)} over both asset sections of the given kit files."""
    out = {}
    for p in ps:
        bi, off = root_bytes(p)
        root = p.bdata[bi][off:off + 0xC0]
        for sct in (0, 1):
            o = sct * 0x30 + 8
            n, ref = u32(root, o + 4), u64(root, o + 8)
            if not n: continue
            b, bo, _ = blk_of(p, ref)
            for k in range(n):
                r = p.bdata[b][bo + 0x58 * k:bo + 0x58 * (k + 1)]
                out.setdefault(u32(r, 0), u32(r, 0x18))
    return out


class Out:
    def __init__(s, p):
        s.p = p; s.new = {}
    def put(s, t, raw):
        if t not in s.new:
            s.new[t] = len(s.p.blocks); s.p.blocks.append([t, 0]); s.p.bdata.append(bytearray())
        bi = s.new[t]
        stride = s.p.structs[t][0] if t > 0xFF else {74: 4, 20: 4}[t]
        assert len(raw) % stride == 0
        at = len(s.p.bdata[bi]); assert at % stride == 0
        s.p.bdata[bi] += raw; s.p.blocks[bi][1] = len(s.p.bdata[bi])
        return Psin.mkref(bi, at)


def main(a):
    if a[0] == '--dump':
        p = Psin(open(a[1], 'rb').read())
        want = {int(x, 16) for x in a[2:]}
        for sct in (0, 1):
            for rec in bundles(p, sct):
                if want and u32(rec, 0) not in want: continue
                print(f'{sct}\t' + describe(p, rec))
        return
    if a[0] == '--same':
        x, y = Psin(open(a[1], 'rb').read()), Psin(open(a[2], 'rb').read())
        bad = [i for i in range(len(x.blocks)) if x.blocks[i] != y.blocks[i] or x.bdata[i] != y.bdata[i]]
        rb = root_bytes(x)[0]
        diff_root = [o for o in range(0xC0) if x.bdata[rb][o] != y.bdata[rb][o]]
        print(f'{len(x.blocks)} blocks in a, {len(y.blocks)} in b; differing blocks: {[f"{i}" for i in bad]}; '
              f'root bytes that differ: {diff_root}')
        print('LSCH identical' if x.d[x.sec(b"LSCH")[1]:][:x.sec(b"LSCH")[2]] == y.d[y.sec(b"LSCH")[1]:][:y.sec(b"LSCH")[2]] else 'LSCH DIFFERS')
        return
    ours_path, game_path, out_path, tsv = a[:4]
    p = Psin(open(ours_path, 'rb').read())
    g = Psin(open(game_path, 'rb').read())
    ls_p, ls_g = p.sec(b'LSCH'), g.sec(b'LSCH')
    assert p.d[ls_p[1]:ls_p[1] + ls_p[2]] == g.d[ls_g[1]:ls_g[1] + ls_g[2]], 'schemas differ: not the same kit format'
    assert not bundles(p, 0), 'our file has bundles in section 0 already (writer only creates the section)'
    game_b = {u32(r, 0): r for r in bundles(g, 0)}
    cats_of = kit_categories(p, g)
    ours_have = {u32(r, 0) for s_ in (0, 1) for r in bundles(p, s_)}
    o = Out(p)
    recs = []
    for ln in open(tsv, encoding='utf-8'):
        f = ln.split('#')[0].split()
        if not f: continue
        key, tpl = hx_or_name(f[0]), int(f[1], 16)
        mem = []
        for m in f[2].split(','):
            i, _, st = m.partition(':')
            mem.append((int(i, 16), hx_or_name(st) if st else joaat('base')))
        for i, _ in mem:
            assert i in cats_of, f'{i:08X}: not a resident kit asset (in neither file)'
        if len(f) < 4 or f[3] == 'auto':
            cats = []
            for i, _ in mem:
                c = cats_of[i]
                if c not in cats: cats.append(c)
        else:
            cats = [int(x, 16) for x in f[3].split(',')]
        assert tpl in game_b, f'{tpl:08X}: no bundle of that key in section 0 of the game file'
        assert key not in game_b and key not in ours_have and key not in [u32(r, 0) for r in recs], f'{key:08X} exists'
        t = game_b[tpl]
        rec = bytearray(t)
        struct.pack_into('<I', rec, 0, key)
        # tag map (+0x08): template elements, 33045A8D values replaced by ours
        flag, et, els = map113(g, t, 8)
        new_els = b''
        for e in els:
            vt, vals = arr92(g, e, 8, 4)
            e = bytearray(e)
            if u32(e, 0) == T_CATS:
                vals = [struct.pack('<I', c) for c in cats]
            vr = o.put(vt, b''.join(vals)) if vals else 0
            struct.pack_into('<IIQ', e, 8, len(vals), len(vals), vr)
            new_els += bytes(e)
        er = o.put(et, new_els)
        struct.pack_into('<Q', rec, 0x10, er)
        # int-list map (+0x20): one 0 per category in each list
        flag2, et2, els2 = map113(g, t, 0x20)
        new2 = b''
        for e in els2:
            vt, vals = arr92(g, e, 8, 4)
            assert all(u32(v, 0) == 0 for v in vals), f'template {tpl:08X}: 9A289423 holds non-zero values'
            e = bytearray(e)
            vr = o.put(vt, b'\0' * 4 * len(cats)) if cats else 0
            struct.pack_into('<IIQ', e, 8, len(cats), len(cats), vr)
            new2 += bytes(e)
        if els2:
            struct.pack_into('<Q', rec, 0x28, o.put(et2, new2))
        # members (+0x38)
        mr = o.put(MEMBER, b''.join(struct.pack('<II', i, st) for i, st in mem))
        struct.pack_into('<IIQ', rec, 0x38, len(mem), len(mem), mr)
        recs.append(bytes(rec))
        print(f'{key:08X}: costume bundle like {tpl:08X}, {len(mem)} members '
              f'({", ".join(f"{i:08X}:{st:08X}" for i, st in mem)}), categories {",".join(f"{c:08X}" for c in cats)}')
    first = o.put(BUNDLE, b''.join(recs))
    rb, ro = root_bytes(p)
    struct.pack_into('<IIQ', p.bdata[rb], ro + SEC0, len(recs), len(recs), first)
    out = p.build()
    open(out_path, 'wb').write(out)
    print(f'wrote {out_path}: {len(out)} bytes, {len(recs)} bundle(s) in section 0, '
          f'new blocks {", ".join(f"{t:08X}" for t in o.new)}')


if __name__ == '__main__':
    main(sys.argv[1:])
