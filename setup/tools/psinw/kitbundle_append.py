"""kitbundle_append.py (outfits-native-1, 2026-12-14): tools/psinw/kitbundlewrite.py for a kit file that ALREADY has
costume bundles in section 0 (ours since the Fox Fursuit: 3D11B50F), and for thousands of bundles.

    python -I kitbundle_append.py <our kit.zmt> <game character_kits_streamed.zmt> <out.zmt> <bundles.tsv>

Same TSV and the same record shape as kitbundlewrite.py (its functions are imported; read its docstring). The one
change: kitbundlewrite.py refuses a file whose section 0 holds bundles. Here the existing records stay where they
are, and the new A9D57751 records are APPENDED to the block that holds them (that block must end with exactly those
records, else refused), so the section stays one contiguous array: root +0x68 = {n_old + n_new, same ref}. Every
other new element (tag elements, values, int lists, members) goes into new blocks as in kitbundlewrite.py.
Check as for kitbundlewrite: rules.py (the input's own 2 inline_array FAILs only), fixcheck.py 0,
`kitbundlewrite.py --dump` (old bundles unchanged + the new ones), `kitbundlewrite.py --same <in> <out>` lists only the
bundle block as differing, and that block's old bytes are a prefix of the new (checked here before writing).
"""
import os, struct, sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))  # ws-setup: relative
from psin import Psin, u16, u32, u64
import kitbundlewrite as KB
from kitbundlewrite import (BUNDLE, MEMBER, REC, T_CATS, SEC0, root_bytes, blk_of, arr92, map113, bundles,
                            kit_categories, Out, hx_or_name, joaat)


def main(a):
    ours_path, game_path, out_path, tsv = a[:4]
    p = Psin(open(ours_path, 'rb').read())
    g = Psin(open(game_path, 'rb').read())
    ls_p, ls_g = p.sec(b'LSCH'), g.sec(b'LSCH')
    assert p.d[ls_p[1]:ls_p[1] + ls_p[2]] == g.d[ls_g[1]:ls_g[1] + ls_g[2]], 'schemas differ: not the same kit format'
    rb, ro = root_bytes(p)
    n_old, ref_old = u32(p.bdata[rb], ro + SEC0), u64(p.bdata[rb], ro + SEC0 + 8)
    assert n_old == u32(p.bdata[rb], ro + SEC0 + 4)
    if n_old:
        bb, bo, t = blk_of(p, ref_old)
        assert t == BUNDLE and bo + REC * n_old == len(p.bdata[bb]), \
            'the existing section-0 records do not end their block: cannot append in place'
    old_block = bytes(p.bdata[bb]) if n_old else None
    game_b = {u32(r, 0): r for r in bundles(g, 0)}
    cats_of = kit_categories(p, g)
    have = {u32(r, 0) for s_ in (0, 1) for r in bundles(p, s_)} | set(game_b)
    o = Out(p)
    recs = []
    for ln in open(tsv, encoding='utf-8'):
        f = ln.split('#')[0].split()
        if not f: continue
        key, tpl = hx_or_name(f[0]), int(f[1], 16)
        mem = []
        for m in ([] if f[2] == '-' else f[2].split(',')):      # '-' = no piece (bare outfit)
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
        assert key not in have, f'{key:08X} exists'
        have.add(key)
        t = game_b[tpl]
        rec = bytearray(t)
        struct.pack_into('<I', rec, 0, key)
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
        struct.pack_into('<Q', rec, 0x10, o.put(et, new_els))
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
        mr = o.put(MEMBER, b''.join(struct.pack('<II', i, st) for i, st in mem)) if mem else 0
        struct.pack_into('<IIQ', rec, 0x38, len(mem), len(mem), mr)
        recs.append(bytes(rec))
    if n_old:
        p.bdata[bb] += b''.join(recs)
        p.blocks[bb][1] = len(p.bdata[bb])
        assert bytes(p.bdata[bb][:len(old_block)]) == old_block
        first = ref_old
    else:
        first = o.put(BUNDLE, b''.join(recs))
    n = n_old + len(recs)
    struct.pack_into('<IIQ', p.bdata[rb], ro + SEC0, n, n, first)
    out = p.build()
    open(out_path, 'wb').write(out)
    print(f'wrote {out_path}: {len(out)} bytes; section 0: {n_old} bundle(s) kept + {len(recs)} new = {n}; '
          f'new blocks {", ".join(f"{t:08X}" for t in o.new)}')


if __name__ == '__main__':
    main(sys.argv[1:])
