"""rules.py <psin.zmt>...: check a PSIN file against the in-place loader rules (psin-loader-rules.md). Read-only."""
import sys, struct, collections
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # ws-setup: relative
from psin import Psin, u16, u32, u64, checksum

# primitive element sizes from the exe's type table 0x65A0F60 (byte 0 of each 4-B entry)
PSIZE = {1:1,2:16,3:16,4:4,6:8,7:8,8:8,9:4,10:8,11:4,12:8,13:16,16:1,17:1,18:2,19:2,20:4,21:4,22:8,23:8,32:2,33:4,
         34:16,35:8,48:8,49:16,50:12,51:16,52:16,53:48,54:64,55:48,56:64,57:16,65:8,66:8,67:16,68:16,70:8,71:8,72:16,
         73:16,74:4,75:4,76:4,77:4,78:2,79:8,81:16,82:16,85:16,86:16,87:8,88:8,89:8,90:8,91:16,92:16,93:16,94:16,
         96:1,97:2,98:4,102:16,103:16,112:24,113:24,114:16,115:16,116:16,117:16,118:16,119:16}
# member type -> (op, offset of the u64 ref inside the member) as emitted by 0xC0F8E0
REFOP = {4:(2,0),7:(2,0),66:(2,0),71:(2,0),88:(2,0),90:(2,0),102:(2,0),103:(2,0),10:(3,0),82:(5,0),86:(5,0),
         113:(5,8),92:(7,8),94:(8,8),115:(9,8),117:(9,8),118:(9,8),119:(9,8),68:(10,0),73:(11,0)}

def main(path):
    raw = open(path, 'rb').read()
    p = Psin(raw); d = p.d
    out = collections.OrderedDict(); fails = collections.defaultdict(list)
    def bad(rule, msg):
        if len(fails[rule]) < 5: fails[rule].append(msg)
        out[rule] = out.get(rule, 0) + 1
    lr = p.sec(b'LRSC'); lo = lr[1]
    nstruct, nenum, nblock = u16(d, lo+0x40), u16(d, lo+0x42), u16(d, lo+0x44)
    lenm = p.sec(b'LENM') if any(t == b'LENM' for t,_,_ in p.secs) else None
    # R-LRSC
    if lr[2] != 0x58: bad('LRSC_len', f'LRSC len {lr[2]:#x} != 0x58')
    if nblock != len(p.blocks): bad('LRSC_blocks', f'LRSC +0x44 block count {nblock} != table {len(p.blocks)}')
    if nstruct != len(p.structs): bad('LRSC_structs', f'LRSC +0x40 {nstruct} != LSCH {len(p.structs)}')
    if d[lo+8:lo+12] != b'0DRP': bad('LRSC_magic', d[lo+8:lo+12])
    # checksum
    c = bytearray(raw); checksum(c)
    if bytes(c) != raw: bad('CHKS', 'checksum/length field does not match')
    def stride(t):
        return p.structs[t][0] if t in p.structs else PSIZE.get(t)
    # blocks
    for bi, (t, n) in enumerate(p.blocks):
        if t > 0xFF and t not in p.structs: bad('block_type', f'block {bi+1} type {t:08X} not in LSCH')
        st = stride(t)
        if st and n % st: bad('block_whole', f'block {bi+1} type {t:08X} size {n:#x} % {st:#x} = {n % st:#x}')
    root = p.ref(p.root_ref)
    if root is None or root[1] != 0 or p.blocks[root[0]][0] not in p.structs: bad('root', f'root ref {p.root_ref:#x}')
    # every ref field the walker visits (stride positions of struct blocks + type-7 / 82 primitive blocks)
    top = collections.Counter(); nref = 0
    def fields(t, base):
        for m in p.structs[t][1]:
            if m.name == 0x100: continue
            if m.ty == 5 and m.extra in p.structs:
                yield from fields(m.extra, base + m.off)
            elif m.ty in (80, 83, 84):
                bad('inline_array', f'type {m.ty} in {t:08X} (not checked here)')
            else:
                yield m, base + m.off, p.structs[t][1]
    def chk_ref(r, where, el=None, count=1):
        nonlocal nref
        if (r & 0x00FFFFFFFFFFFFFF) == 0:
            if r: top[r >> 56] += 1
            return
        nref += 1; top[r >> 56] += 1
        bi, off = (r & 0xFFFFF) - 1, (r >> 20) & 0xFFFFFFFFF
        if not (0 <= bi < nblock): bad('ref_block', f'{where}: block {bi+1} out of 1..{nblock}'); return
        tt, n = p.blocks[bi]; st = stride(tt)
        if st and off % st: bad('ref_onstride', f'{where}: -> block {bi+1} ({tt:08X}) +{off:#x} not k*{st:#x}')
        if off + (st or 1) * max(count, 1) > n: bad('ref_inside', f'{where}: -> block {bi+1} +{off:#x} x{count} past {n:#x}')
        if el is not None and st and el != st: bad('ref_eltype', f'{where}: element size {el} vs block stride {st}')
    for bi, (t, n) in enumerate(p.blocks):
        b = p.bdata[bi]
        if t <= 0xFF:
            if t == 7:
                for o in range(0, n, 8): chk_ref(u64(b, o), f'blk{bi+1}+{o:#x}')
            elif t in REFOP: bad('prim_ref_block', f'block {bi+1} primitive type {t} carries refs (not checked)')
            continue
        if t not in p.structs: continue
        st = p.structs[t][0]
        for k in range(0, n - st + 1, st):
            for m, mo, mems in fields(t, 0):
                o = k + mo
                if m.ty == 12:
                    if u32(b, o): bad('type12_nonzero', f'blk{bi+1}+{o:#x} {m.name:08X} = {u32(b,o):#x} (callback op 4)')
                    continue
                if m.ty not in REFOP: continue
                op, ro = REFOP[m.ty]
                r = u64(b, o + ro)
                where = f'blk{bi+1}({t:08X})+{o:#x} {m.name:08X}'
                if m.ty in (82, 86):
                    cnt, cap = u16(b, o + 8), u16(b, o + 10)
                    if cnt != cap: bad('arr_count_cap', f'{where}: count {cnt} cap {cap} (loader sets cap=count)')
                    el = mems[m.refi] if m.refi < len(mems) else None
                    es = (p.structs[el.extra][0] if (el.ty == 5 and el.extra in p.structs) else (None if el.ty == 5 else PSIZE.get(el.ty))) if el else None
                    if cnt == 0 and (r & 0x00FFFFFFFFFFFFFF): bad('arr_empty_ref', where)
                    if cnt: chk_ref(r, where, es, cnt)
                    elif r: chk_ref(r, where)
                elif m.ty == 92:
                    a, c2 = u32(b, o), u32(b, o + 4)
                    if a != c2: bad('t92_copy', f'{where}: +0 {a} != +4 {c2} (loader copies +4 to +0)')
                    el = mems[m.refi] if m.refi < len(mems) else None
                    es = (p.structs[el.extra][0] if (el.ty == 5 and el.extra in p.structs) else (None if el.ty == 5 else PSIZE.get(el.ty))) if el else None
                    chk_ref(r, where, es, c2)
                elif m.ty == 113:
                    flag, cnt, cap = b[o], u16(b, o + 16), u16(b, o + 18)
                    out.setdefault('map_flag_values', set()).add(flag)
                    if cnt != cap: bad('map_count_cap', f'{where}: count {cnt} cap {cap}')
                    x = p.ref(r)
                    if cnt and x:
                        tb, to = x; pt = p.blocks[tb][0]; ps = stride(pt)
                        keys = [u32(p.bdata[tb], to + i * ps) for i in range(cnt)]
                        if any(keys[i] >= keys[i+1] for i in range(cnt - 1)): bad('map_sorted', f'{where}: keys not strictly ascending (u32)')
                        if to != 0 or cnt * ps != len(p.bdata[tb]): out['map_not_whole_block'] = out.get('map_not_whole_block', 0) + 1
                    chk_ref(r, where, None, cnt)
                else:
                    chk_ref(r, where)
    print(f'== {path}')
    print(f'   blocks {len(p.blocks)} (LRSC {nblock}), structs {len(p.structs)} (LRSC {nstruct}), enums LRSC {nenum}, refs checked {nref}')
    print(f'   ref top bytes: {dict(top)}')
    for k, v in out.items():
        if k in fails: print(f'   FAIL {k}: {v}'); [print('      ', x) for x in fails[k]]
        else: print(f'   info {k}: {v}')
    if not fails: print('   ALL RULES OK')

for a in sys.argv[1:]: main(a)
