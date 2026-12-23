"""kitretag.py: RETAG kit assets in an add-on MetaPed kit file: give a piece another MetaPed Category (+0x18).

    python -I kitretag.py <our kit.zmt> <game character_kits_streamed.zmt> <out.zmt> <id>=<category> ...
    python -I kitretag.py --check <in.zmt> <out.zmt> <game character_kits_streamed.zmt> <id>=<category> ...
    <id> may be <new id>:<id>: the piece is COPIED under an id of our own and only the copy gets the category.

Why: which other categories a worn piece takes off is a rule
per CATEGORY (packs/base/data/kit_settings.zmt, GarmentRegionInfo.CategoriesToRemove 0x11D0F338; e.g. gorehead
0x3D1D8833 takes off the whole head), and a worn piece's category is its kit asset's Category 0xB53667BE (u32 at +0x18
of the 0x58-byte record 0xF795E8BA), not anything in the item database. So a piece is retagged in OUR kit file.
<category>: 8 hex digits, or a name (joaat of the lower-case name), e.g. gorehead.

What is written, per <id>:
  - id already in our file (either asset section): the 4 bytes at record +0x18 are changed in place. Nothing else.
  - id only in the GAME's resident file (e.g. the mannequin heads 8B39C3FD / 75A0FFA5): the record and every object it
    reaches (states, drawables, tag maps ...) are deep-copied from the game file into NEW blocks appended after our
    blocks (same schema; the two LSCH sections must be identical), the record itself is appended at the end of OUR
    asset section 0 (which must end its block, as kitwrite writes it), section 0's count +1, then +0x18 is changed.
    Every existing block keeps its bytes (block of section 0 only grows at its end), so no existing ref moves.
    The merge (exe 0x558F600) keeps the NEWER copy of a KitName that two files hold; that ours is the newer is
    BELIEVED (add-on pack loads after the base pack), not proven: the in-game probe is the review log line
    "sits in: <category>" for that piece.
  - <new id>:<id>: always a copy of the GAME's record (as above), with the new id written at +0x00. The game's own
    record is not touched and its id never gets into our file. Use this for every piece that the game itself wears
    (the shop mannequins wear the mannequin heads): a record of ours under the game's id counts for every ped, so a
    retag in place changed the mannequins too (shop mannequins without heads, 2026-12-19).
    When the game's resident file does not hold <id> but OUR input file does (a piece that only passers-by wear), the copy is made from ours
    (helmets as hats, 2026-12-23). The source record stays as it is.
  - id in neither file, a new id that is already taken, or the template of a copied asset resident nowhere: refused.

--check: proves the output against its input: LSCH identical; every input block is a byte prefix of the same output
block; only section 0's block of the kit records grew (by 0x58 per copied asset) and only section 0's count in the
root changed; every retagged record and its whole object graph equals its source (our file or the game file) byte for
byte except reference fields and the 4 Category bytes; the Category is the one asked for; new blocks are whole
elements. Ends "CHECK OK" or lists every problem. Also run rules.py (only the input's 2 inline_array FAILs),
fixcheck.py 0, kitwrite.py --dump diff (only the retagged ids' lines change / are added).
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64
from kitwrite import PSIZE, REFTY_FORBIDDEN

KIT, ROOT = 0xF795E8BA, 0x8DCB4CF5
REC, CAT = 0x58, 0x18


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
    t = t[2:] if t.lower().startswith('0x') else t
    return int(t, 16) if len(t) == 8 and all(c in '0123456789abcdefABCDEF' for c in t) else joaat(t)


def parse_pairs(args):
    """[(id in our file, source id, category)]; the two ids differ only for a copy under an id of our own."""
    out = []
    for a in args:
        i, _, c = a.partition('=')
        assert c, f'{a}: expected <id>=<category> or <new id>:<id>=<category>'
        new, _, src = i.partition(':')
        out.append((int(new, 16), int(src or new, 16), hx_or_name(c)))
    assert len({n for n, _, _ in out}) == len(out), 'an id is named twice'
    return out


def stride(p, t):
    return p.structs[t][0] if t in p.structs else PSIZE[t]


def root_of(p):
    bi, off = p.ref(p.root_ref)
    assert p.blocks[bi][0] == ROOT, 'root is not 8DCB4CF5'
    return bi, off


def records(p):
    """{id: (section, block, offset)} of both asset sections."""
    rb, ro = root_of(p)
    root = p.bdata[rb]
    out = {}
    for sct in (0, 1):
        o = ro + sct * 0x30 + 8
        n, ref = u32(root, o + 4), u64(root, o + 8)
        if not n: continue
        bi, bo = p.ref(ref)
        assert p.blocks[bi][0] == KIT
        for k in range(n):
            out.setdefault(u32(p.bdata[bi], bo + REC * k), (sct, bi, bo + REC * k))
    return out


def lsch(p):
    s = p.sec(b'LSCH')
    return bytes(p.d[s[1]:s[1] + s[2]])


class Copier:
    """Deep copy of objects from source PSIN g into new blocks of destination PSIN p (same schema)."""
    def __init__(s, p, g):
        s.p, s.g, s.new, s.memo, s.n = p, g, {}, {}, 0

    def block(s, t):
        if t not in s.new:
            s.new[t] = len(s.p.blocks)
            s.p.blocks.append([t, 0]); s.p.bdata.append(bytearray())
        return s.new[t]

    def copy(s, r, count):
        x = s.g.ref(r)
        if x is None: return 0
        sbi, soff = x
        t = s.g.blocks[sbi][0]
        st = stride(s.g, t)
        assert soff % st == 0, ('source off-stride', hex(t), soff)
        assert soff + st * count <= s.g.blocks[sbi][1], ('source past block end', hex(t))
        key = (sbi, soff, count)
        if key in s.memo: return s.memo[key]
        assert t != KIT and t != 7, f'unexpected sub-object type {t:08X}'
        bi = s.block(t)
        at = len(s.p.bdata[bi])
        s.p.bdata[bi] += s.g.bdata[sbi][soff:soff + st * count]
        s.p.blocks[bi][1] = len(s.p.bdata[bi])
        nr = Psin.mkref(bi, at, r)          # keeps the source ref's flag byte
        s.memo[key] = nr
        s.n += count
        if t > 0xFF:
            for k in range(count):
                s.fix(t, bi, at + k * st)
        return nr

    def fix(s, t, bi, base):
        """Struct t at p.bdata[bi]+base holds SOURCE refs: copy what they reach, write the new refs."""
        for m in s.p.structs[t][1]:
            if m.name == 0x100: continue
            o = base + m.off
            buf = s.p.bdata[bi]
            if m.ty == 5:
                s.fix(m.extra, bi, o)
            elif m.ty in (80, 83, 84):
                el = s.p.structs[t][1][m.refi]
                if el.ty == 5:
                    for k in range(m.extra & 0xFFFF):
                        s.fix(el.extra, bi, o + k * s.p.structs[el.extra][0])
                else:
                    assert el.ty not in REFTY_FORBIDDEN and el.ty not in (7, 92, 113), ('inline array of refs', hex(t))
            elif m.ty == 92:
                n0, n = u32(buf, o), u32(buf, o + 4)
                assert n0 == n, ('92 counts', hex(t))
                nr = s.copy(u64(buf, o + 8), n) if n else 0
                struct.pack_into('<Q', s.p.bdata[bi], o + 8, nr)
            elif m.ty == 113:
                n, cap = u16(buf, o + 0x10), u16(buf, o + 0x12)
                assert n == cap, ('113 counts', hex(t))
                nr = s.copy(u64(buf, o + 8), n) if n else 0
                struct.pack_into('<Q', s.p.bdata[bi], o + 8, nr)
            elif m.ty == 7:
                struct.pack_into('<Q', s.p.bdata[bi], o, s.copy(u64(buf, o), 1))
            elif m.ty in REFTY_FORBIDDEN:
                assert u64(buf, o) == 0, ('unhandled ref type', m.ty, hex(t))


def build(ours_path, game_path, out_path, pairs):
    p = Psin(open(ours_path, 'rb').read())
    g = Psin(open(game_path, 'rb').read())
    assert lsch(p) == lsch(g), 'schemas differ: not the same kit format'
    ours, game = records(p), records(g)
    rb, ro = root_of(p)
    cp = Copier(p, g)
    o = Psin(open(ours_path, 'rb').read())       # our own file once more, as a source that does not change while we write
    own, cpo = records(o), Copier(p, o); cpo.new = cp.new   # both write into the same new blocks
    for i, src, cat in pairs:
        if i != src:
            assert i not in ours and i not in game, f'{i:08X}: the new id is already taken'
            assert src in game or src in own, f'{src:08X}: neither in the game file nor in ours'
        if i in ours:
            sct, bi, off = ours[i]
            old = u32(p.bdata[bi], off + CAT)
            struct.pack_into('<I', p.bdata[bi], off + CAT, cat)
            print(f'{i:08X}: in our file (section {sct}), Category {old:08X} -> {cat:08X} (4 bytes in place)')
            continue
        assert src in game or (i != src and src in own), f'{src:08X}: in neither our file nor the game file'
        f, cpx, name = (g, cp, 'the game file') if src in game else (o, cpo, 'our file')
        gs, gbi, goff = (game if src in game else own)[src]
        tpl = u32(f.bdata[gbi], goff + 4)
        assert tpl == 0 or tpl in ours or tpl in game, f'{i:08X}: template {tpl:08X} resident nowhere'
        n0 = u32(p.bdata[rb], ro + 8 + 4)
        assert n0, 'our section 0 is empty (writer only extends an existing section 0)'
        sbi, soff = p.ref(u64(p.bdata[rb], ro + 8 + 8))
        assert soff + REC * n0 == len(p.bdata[sbi]), 'our section 0 does not end its block: cannot append in place'
        at = len(p.bdata[sbi])
        p.bdata[sbi] += f.bdata[gbi][goff:goff + REC]
        p.blocks[sbi][1] = len(p.bdata[sbi])
        before = cpx.n
        cpx.fix(KIT, sbi, at)
        old = u32(p.bdata[sbi], at + CAT)
        assert u32(p.bdata[sbi], at) == src, f'{src:08X}: the id is not at +0x00'
        struct.pack_into('<I', p.bdata[sbi], at, i)
        struct.pack_into('<I', p.bdata[sbi], at + CAT, cat)
        struct.pack_into('<II', p.bdata[rb], ro + 8, n0 + 1, n0 + 1)
        ours[i] = (0, sbi, at)
        print(f'{i:08X}: copied from {name} ({src:08X}, its section {gs}, template {tpl:08X}), {cpx.n - before} '
              f'sub-objects, appended to our section 0 ({n0} -> {n0 + 1}); Category {old:08X} -> {cat:08X}')
    out = p.build()
    open(out_path, 'wb').write(out)
    print(f'wrote {out_path}: {len(out)} bytes; new blocks: '
          + (', '.join(f'{t:08X} ({p.blocks[b][1]} B)' for t, b in cp.new.items()) or 'none'))


def check(in_path, out_path, game_path, pairs):
    a, b, g = (Psin(open(x, 'rb').read()) for x in (in_path, out_path, game_path))
    errs = []
    def err(m):
        errs.append(m); print('ERR', m)
    if lsch(a) != lsch(b): err('LSCH differs')
    want = {i: cat for i, _, cat in pairs}
    ra, rb_ = records(a), records(b)
    grow = {}
    for bi in range(len(a.blocks)):
        if a.blocks[bi][0] != b.blocks[bi][0]: err(f'block {bi} type changed')
        if b.bdata[bi][:len(a.bdata[bi])] != a.bdata[bi] and a.blocks[bi][0] != ROOT:
            # an in-place retag changes 4 bytes inside a kit block: allowed only at +0x18 of a retagged record
            diff = [o for o in range(len(a.bdata[bi])) if a.bdata[bi][o] != b.bdata[bi][o]]
            ok = {ra[i][2] + CAT + k for i in want if i in ra and ra[i][1] == bi for k in range(4)}
            if not set(diff) <= ok: err(f'block {bi}: bytes changed outside retagged Category fields: {diff[:8]}')
        if len(b.bdata[bi]) != len(a.bdata[bi]): grow[bi] = len(b.bdata[bi]) - len(a.bdata[bi])
    # root: only section 0's two counts may change
    arb, aro = root_of(a); brb, bro = root_of(b)
    rd = [o for o in range(0xC0) if a.bdata[arb][aro + o] != b.bdata[brb][bro + o]]
    if not set(rd) <= set(range(8, 16)): err(f'root bytes changed outside section 0 counts: {rd}')
    copied = [i for i in want if i not in ra]
    if a.ref(u64(a.bdata[arb], aro + 16)):
        s0 = a.ref(u64(a.bdata[arb], aro + 16))[0]
        exp = {s0: REC * len(copied)} if copied else {}
        if grow != exp: err(f'blocks that grew: {grow}, expected {exp}')
    na, nb = u32(a.bdata[arb], aro + 12), u32(b.bdata[brb], bro + 12)
    if nb != na + len(copied): err(f'section 0 count {na} -> {nb}, expected +{len(copied)}')
    for bi in range(len(a.blocks), len(b.blocks)):
        t, n = b.blocks[bi]
        if n % stride(b, t): err(f'new block {bi} ({t:08X}) not whole elements')
    # graph comparison: out record vs its source
    nobj = [0]
    def cmp(sp, sref, dref, n, path):
        sx, dx = sp.ref(sref), b.ref(dref)
        if sx is None or dx is None:
            if (sx is None) != (dx is None): err(f'{path}: null mismatch')
            return
        t = sp.blocks[sx[0]][0]
        if b.blocks[dx[0]][0] != t: err(f'{path}: block type differs'); return
        st = stride(b, t)
        if dx[1] % st or dx[1] + n * st > b.blocks[dx[0]][1]: err(f'{path}: dst ref off-stride / past end'); return
        sb = sp.bdata[sx[0]][sx[1]:sx[1] + n * st]
        db = b.bdata[dx[0]][dx[1]:dx[1] + n * st]
        nobj[0] += n
        if t <= 0xFF:
            if sb != db: err(f'{path}: data differs')
            return
        for k in range(n):
            walk(sp, t, sb, db, k * st, f'{path}[{k}]', None)
    def walk(sp, t, sb, db, base, path, skip):
        spots = set(skip or ())
        def rec(t2, b2):
            for m in b.structs[t2][1]:
                if m.name == 0x100: continue
                o = b2 + m.off
                if m.ty == 5: rec(m.extra, o)
                elif m.ty in (80, 83, 84):
                    el = b.structs[t2][1][m.refi]
                    if el.ty == 5:
                        for k in range(m.extra & 0xFFFF): rec(el.extra, o + k * b.structs[el.extra][0])
                elif m.ty in (92, 113):
                    spots.update(range(o + 8, o + 16))
                    n = u32(sb, o + 4) if m.ty == 92 else u16(sb, o + 0x10)
                    cmp(sp, u64(sb, o + 8), u64(db, o + 8), n, f'{path}.{m.name:08X}')
                elif m.ty == 7:
                    spots.update(range(o, o + 8))
                    cmp(sp, u64(sb, o), u64(db, o), 1, f'{path}.{m.name:08X}')
        rec(t, base)
        for k in range(base, base + stride(b, t)):
            if k not in spots and sb[k] != db[k]:
                err(f'{path}: byte +{k - base:#x} differs'); break
    rg = records(g)
    for i, sid, cat in pairs:
        if i not in rb_: err(f'{i:08X}: not in the output'); continue
        if i != sid:
            if i in ra or i in rg: err(f'{i:08X}: the new id was already taken')
            if sid in rb_ and sid not in ra: err(f'{sid:08X}: the game\'s own id got into our file')
            if sid not in rg and sid not in ra: err(f'{sid:08X}: neither in the game file nor in the input'); continue
        _, dbi, doff = rb_[i]
        got = u32(b.bdata[dbi], doff + CAT)
        if got != cat: err(f'{i:08X}: Category {got:08X}, wanted {cat:08X}')
        src, (_, sbi, soff) = (a, ra[i]) if i in ra else (g, rg[sid]) if sid in rg else (a, ra[sid])
        sb = src.bdata[sbi][soff:soff + REC]; db = b.bdata[dbi][doff:doff + REC]
        if u32(sb, 0) != sid or u32(db, 0) != i: err(f'{i:08X}: id field {u32(db, 0):08X}')
        walk(src, KIT, sb, db, 0, f'{i:08X}', [*range(CAT, CAT + 4), *(range(4) if i != sid else ())])
        print(f'{i:08X}: Category {got:08X}; record + graph compared with the {"input" if src is a else "game"} '
              f'file (all bytes equal except refs{", the id" if i != sid else ""} and the Category)')
    # every other record unchanged in place
    for i, (sct, bi, off) in ra.items():
        if i in want: continue
        if rb_.get(i) != (sct, bi, off) or a.bdata[bi][off:off + REC] != b.bdata[bi][off:off + REC]:
            err(f'{i:08X}: other record moved or changed'); break
    print(f'{len(ra)} -> {len(rb_)} assets, {nobj[0]} objects compared, {len(b.blocks) - len(a.blocks)} new blocks')
    print('CHECK OK' if not errs else f'CHECK FAILED: {len(errs)} problem(s)')
    return not errs


def main(a):
    if a and a[0] == '--check':
        sys.exit(0 if check(a[1], a[2], a[3], parse_pairs(a[4:])) else 1)
    if len(a) < 4:
        sys.exit(__doc__)
    build(a[0], a[1], a[2], parse_pairs(a[3:]))


if __name__ == '__main__':
    main(sys.argv[1:])
