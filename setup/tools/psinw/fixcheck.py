"""fixcheck.py <any PSIN .zmt> [id ...]: emulate the game's in-place PSIN fix-up (exe 0x4E95360 / 0x4E95680) and check
which reference fields the game would leave RAW (unconverted file refs = wild pointers at runtime).

Game behaviour (static RE, build 1794606036):
  0x4E95360: for each block b (table at psofile+0x38, 16-B {u32 type, u32 size, u64 base}):
      type <= 0xFF -> 0x4E96010 (primitive block; type 7 = array of refs, each 8-B slot converted)
      else stride = structdef(type)+0x18; if the struct has fix-up ops: for p = base; p < base+size; p += stride:
           0x4E95680(p)  -> applies the struct's fix-up ops at p + member offset (ref -> pointer via 0x4E95B70)
  0x4E95B70: ptr = blockbase[(ref & 0xFFFFF) - 1] + bits 20..55 of ref (bextr 0x2414); refs whose block index is out
  of range are left alone.
So a ref field is converted ONLY if it sits at (k * stride + member offset) inside a struct block.

This script: (1) marks every ref field the walker converts, (2) walks the data from the root like the game reads it
(following refs), and reports every reached non-null ref field that the walker did NOT convert.
"""
import sys
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # ws-setup: relative
from psin import Psin, SIZE, u16, u32, u64

REF_TYPES = {7: 0, 82: 0, 92: 8, 113: 8}   # member type -> offset of the u64 ref inside the member


def ref_offsets(p, stype, base=0, out=None):
    """Offsets (inside one struct) of every ref field, through embedded structs."""
    out = [] if out is None else out
    for m in p.structs[stype][1]:
        if m.name == 0x100:
            continue
        if m.ty == 5 and m.extra in p.structs:
            ref_offsets(p, m.extra, base + m.off, out)
        elif m.ty in REF_TYPES:
            out.append(base + m.off + REF_TYPES[m.ty])
    return out


def stride_of(p, t):
    return p.structs[t][0] if t in p.structs else SIZE.get(t, 0)


def converted_set(p):
    conv, notes = set(), []
    for bi, (t, n) in enumerate(p.blocks):
        if t <= 0xFF:
            if t == 7:
                conv.update((bi, o) for o in range(0, n - 7, 8))
            continue
        if t not in p.structs:
            notes.append(f'block {bi} type {t:08X}: no schema struct')
            continue
        st = p.structs[t][0]
        offs = ref_offsets(p, t)
        if n % st:
            notes.append(f'block {bi} type {t:08X}: size {n:#x} NOT a multiple of stride {st:#x} '
                         f'(last walker element overruns the block by {st - n % st} B)')
        if not offs:
            continue
        for k in range(0, n, st):
            for o in offs:
                conv.add((bi, k + o))
    return conv, notes


def walk(p, conv, bi, off, stype, path, bad, seen):
    key = (bi, off, stype)
    if key in seen:
        return
    seen.add(key)
    b = p.bdata[bi]
    for m in p.structs[stype][1]:
        if m.name == 0x100:
            continue
        o = off + m.off
        if m.ty == 5 and m.extra in p.structs:
            walk(p, conv, bi, o, m.extra, path + [f'{m.name:08X}'], bad, seen)
            continue
        if m.ty not in REF_TYPES:
            continue
        ro = o + REF_TYPES[m.ty]
        r = u64(b, ro)
        x = p.ref(r)
        if x is None:
            continue
        here = path + [f'{m.name:08X}']
        if (bi, ro) not in conv:
            bad.append((here, bi, ro, r))
            continue   # the game would follow a raw ref: stop here
        tb, to = x
        tt = p.blocks[tb][0]
        if m.ty == 7:
            if tt in p.structs:
                walk(p, conv, tb, to, tt, here, bad, seen)
            continue
        if m.ty == 82:
            count = u16(b, o + 8)
        elif m.ty == 92:
            count = u32(b, o)
        else:  # 113 map
            count = u16(b, o + 16)
        el = p.structs[stype][1][m.refi] if m.ty != 113 else None
        if m.ty == 113:
            et = tt
        elif el.ty == 5:
            et = el.extra
        elif el.ty == 7:
            # array of refs: each slot is a ref in a primitive block 7
            for i in range(count):
                so = to + 8 * i
                rr = u64(p.bdata[tb], so)
                y = p.ref(rr)
                if y is None:
                    continue
                if (tb, so) not in conv:
                    bad.append((here + [f'[{i}]'], tb, so, rr))
                    continue
                yt = p.blocks[y[0]][0]
                if yt in p.structs:
                    walk(p, conv, y[0], y[1], yt, here + [f'[{i}]'], bad, seen)
            continue
        else:
            continue  # primitive elements: nothing to follow
        if et not in p.structs:
            continue
        st = p.structs[et][0]
        for i in range(count):
            walk(p, conv, tb, to + i * st, et, here + [f'[{i}]'], bad, seen)


def check(path, ids=()):
    p = Psin(open(path, 'rb').read())
    conv, notes = converted_set(p)
    t, rbi, roff = p.at(p.root_ref)
    bad, seen = [], set()
    walk(p, conv, rbi, roff, t, ['root'], bad, seen)
    # alignment invariant: every ref into a struct block lands on an element boundary
    mis = 0
    for here, bi, ro, r in bad:
        pass
    return p, conv, notes, bad


def main():
    path = sys.argv[1]
    ids = {int(x, 16) for x in sys.argv[2:]}
    p, conv, notes, bad = check(path)
    print(f'{path}: {len(p.blocks)} blocks, {len(conv)} ref fields converted by the block walker')
    for n in notes:
        print('  NOTE', n)
    print(f'  reached ref fields left RAW (would be wild pointers): {len(bad)}')
    # attribute to property-map / item-map entries: path[1] = member, path[2] = [index]
    from collections import defaultdict
    per = defaultdict(list)
    # index -> key: read the map pairs
    for here, bi, ro, r in bad:
        per[tuple(here[:3])].append((here, bi, ro, r))
    t, rbi, roff = p.at(p.root_ref)
    for k, lst in per.items():
        key = None
        # find the pair key: root map member path like ['root','50B297C8','[i]']
        try:
            mem = int(k[1], 16)
            idx = int(k[2].strip('[]'))
            for m in p.structs[t][1]:
                if m.name == mem and m.ty == 113:
                    x = p.ref(u64(p.bdata[rbi], roff + m.off + 8))
                    st = p.structs[p.blocks[x[0]][0]][0]
                    key = u32(p.bdata[x[0]], x[1] + idx * st)
        except Exception:
            pass
        flag = ' <== listed id' if key in ids else ''
        print(f'  {"/".join(k)} key={key and f"{key:08X}"}: {len(lst)} raw refs{flag}')
        for here, bi, ro, r in lst[:3]:
            print(f'      {"/".join(here)} at block {bi} +{ro:#x} raw={r:016X} (block off mod stride '
                  f'{(ro) % stride_of(p, p.blocks[bi][0]) if stride_of(p, p.blocks[bi][0]) else "-"})')


if __name__ == '__main__':
    main()
