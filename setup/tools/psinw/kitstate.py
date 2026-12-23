"""kitstate.py: write wear-state lists, body masks and layers on kit assets of an add-on MetaPed kit file.

    python -I kitstate.py <our kit.zmt> <game character_kits_streamed.zmt> <out.zmt> <ops.tsv>
    python -I kitstate.py --check <in.zmt> <out.zmt> <game character_kits_streamed.zmt> <ops.tsv>
    --tag <kit tag> in front: `list` writes this tag instead of the wear-state list

ops.tsv (tab separated, no head line, '#' = comment), one op per line:
    <id> list  <state>,<state>,...          the player wear-state list (kit tag 1C65C1AA) becomes exactly this
    <id> mask  <layer>=<64 hex digits>      every wear state of the asset hides these polygon groups (256 bits) of <layer>
    <id> layer <layer>                      every wear state of the asset gets this KitLayer
    <id> states <model id>                  an asset with no wear states of its own first gets a copy of this game asset's
    <id> statetag <tag>=<value>             every wear state of the asset gets this kit tag with this one value
    <id> palette <hash>                     the asset gets this colour palette (kit field 5ECF9331)
    <id> tint <a>,<b>,<c>                   and these three tints, 0 to 255 (C4D75D79, F4FB3DEC, AB5D2A85)
    <id> preset <hash>                      the asset gets this garment preset (kit field E13EBAF8): fabric and dye of a piece whose picture is the black stand-in
    <id> picture <16 hex digits>            every wear state of the asset gets this picture (state field EAD733FC, name64)
    <id> model <drawable>,<normal>,<material>   the asset's wear states get this model, normal map and material (16 hex digits each)
    <id> settag <tag>=<value>               the asset itself gets this kit tag with this one value
    <id> droptag <tag>                      the asset itself loses this kit tag
All other names are 8 hex digits.

Formats: record F795E8BA (0x58): states list +8 {n, n, ref}, tag map +0x28 {.., ref +8, count u16 +0x10, cap u16 +0x12}.
  tag entry 00000100 (0x18): key, pad, list {n, n, ref to u32 (4A)}; state 37E52277 (0xB8): layer +0x40, mask map +0x58
  {.., ref +8, count +0x10, cap +0x12}; mask entry 00000102 (0x24): layer, 32 bytes. Maps are sorted by key.
How: an id that is only in the game's file is first copied whole into our section 0 (kitretag.Copier, as kitretag does).
A changed map / list is written as a NEW array in new blocks; only the reference (and count) in the record / state changes,
so no existing reference moves. An asset without wear states of its own cannot take a mask / layer / state tag: refused, unless 'states' gives it some.
The replace group (tag D4A5BD74: which pieces push each other out) is read by the game from the wear state only (0x874720), first the
asset's own state, then the template's: write it with 'statetag', not with --tag.
--check decodes both files completely and compares every asset: only the asked fields may differ."""
import struct
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kitretag import Copier, KIT, Psin, REC, lsch, records, root_of, stride, u16, u32, u64

T_LIST, STATE, TAGE, MASKE, HASH = 0x1C65C1AA, 0x37E52277, 0x100, 0x102, 0x4A
PAL, TINT, PRE, PIC, STAGS = 0x1C, 0x20, 0x24, 0x10, 0xA0     # record: palette u32, three u8 tints, garment preset u32; wear state: picture u64, its tag map


def ops_of(path):
    out = {}
    for l in open(path, encoding='utf-8'):
        l = l.rstrip('\n')
        if not l or l[0] == '#': continue
        i, kind, v = l.split('\t')[:3]
        d = out.setdefault(int(i, 16), {'list': None, 'mask': {}, 'layer': None, 'states': None, 'statetag': {}, 'palette': None, 'tint': None, 'preset': None, 'picture': None})
        if kind == 'list':
            assert d['list'] is None, i; d['list'] = [int(x, 16) for x in v.split(',')]
            assert d['list'] and len(set(d['list'])) == len(d['list']), i
        elif kind == 'mask':
            k, b = v.split('='); b = bytes.fromhex(b); assert len(b) == 32 and any(b) and int(k, 16) not in d['mask'], i
            d['mask'][int(k, 16)] = b
        elif kind == 'layer': d['layer'] = int(v, 16)
        elif kind == 'states': d['states'] = int(v, 16)
        elif kind == 'model': assert 'model' not in d, i; d['model'] = tuple(int(x, 16) for x in v.split(',')); assert len(d['model']) == 3 and all(len(x) == 16 for x in v.split(',')), i
        elif kind == 'settag':
            k, x = (int(y, 16) for y in v.split('=')); assert x and k != T_LIST and k not in d.get('settag', {}), i; d.setdefault('settag', {})[k] = x
        elif kind == 'droptag': d.setdefault('droptag', []).append(int(v, 16))
        elif kind == 'statetag':
            k, x = (int(y, 16) for y in v.split('=')); assert x and k not in d['statetag'], i; d['statetag'][k] = x
        elif kind == 'palette': assert d['palette'] is None, i; d['palette'] = int(v, 16)
        elif kind == 'preset': assert d['preset'] is None, i; d['preset'] = int(v, 16)
        elif kind == 'picture': assert d['picture'] is None and len(v) == 16, i; d['picture'] = int(v, 16)
        elif kind == 'tint':
            assert d['tint'] is None, i; d['tint'] = bytes(int(x) for x in v.split(',')); assert len(d['tint']) == 3, i
        else: raise SystemExit('unknown op ' + kind)
    return out


def states(p, b, o):
    """[(block, offset)] of the record's wear states"""
    n, r = u32(p.bdata[b], o + 12), p.ref(u64(p.bdata[b], o + 16))
    if not n: return []
    assert p.blocks[r[0]][0] == STATE
    return [(r[0], r[1] + 0xB8 * k) for k in range(n)]


class New:
    def __init__(s, p): s.p, s.b = p, {}

    def put(s, t, data):
        if t not in s.b:
            s.b[t] = len(s.p.blocks); s.p.blocks.append([t, 0]); s.p.bdata.append(bytearray())
        bi = s.b[t]; at = len(s.p.bdata[bi]); s.p.bdata[bi] += data; s.p.blocks[bi][1] = len(s.p.bdata[bi])
        return Psin.mkref(bi, at)


def entries(p, buf, o, t, size):
    """raw entries of the map at buf+o"""
    n = u16(buf, o + 0x10); assert n == u16(buf, o + 0x12)
    if not n: return []
    b, at = p.ref(u64(buf, o + 8)); assert p.blocks[b][0] == t and stride(p, t) == size
    return [bytes(p.bdata[b][at + size * k:at + size * (k + 1)]) for k in range(n)]


def set_map(p, buf, o, ref, n):
    struct.pack_into('<Q', buf, o + 8, ref); struct.pack_into('<HH', buf, o + 0x10, n, n)


def build(ours_path, game_path, out_path, ops):
    p, g = (Psin(open(x, 'rb').read()) for x in (ours_path, game_path))
    assert lsch(p) == lsch(g), 'schemas differ'
    R, G = records(p), records(g); rb, ro = root_of(p); cp, new = Copier(p, g), New(p); copied = 0
    for i, op in ops.items():
        if i not in R:
            assert i in G, f'{i:08X}: in neither file'
            _, gb, go = G[i]; n0 = u32(p.bdata[rb], ro + 12); sb, so = p.ref(u64(p.bdata[rb], ro + 16))
            assert so + REC * n0 == len(p.bdata[sb]), 'section 0 does not end its block'
            at = len(p.bdata[sb]); p.bdata[sb] += g.bdata[gb][go:go + REC]; p.blocks[sb][1] = len(p.bdata[sb])
            cp.fix(KIT, sb, at); struct.pack_into('<II', p.bdata[rb], ro + 8, n0 + 1, n0 + 1); R[i] = (0, sb, at); copied += 1
        _, b, o = R[i]; B = p.bdata[b]
        if op['states'] is not None:
            assert not states(p, b, o), f'{i:08X}: has wear states of its own'
            _, gb, go = G[op['states']]; n, ref = u32(g.bdata[gb], go + 12), u64(g.bdata[gb], go + 16); assert n
            struct.pack_into('<IIQ', B, o + 8, n, n, Copier(p, g).copy(ref, n))   # own Copier: the copy is shared with nothing
        if op.get('settag') or op.get('droptag'):
            have = entries(p, B, o + 0x28, TAGE, 0x18); assert all(any(u32(e, 0) == k for e in have) for k in op.get('droptag', [])), f'{i:08X}: has no such tag to drop'
            es = [e for e in have if u32(e, 0) not in op.get('settag', {}) and u32(e, 0) not in op.get('droptag', [])]
            es = sorted(es + [struct.pack('<IIIIQ', k, 0, 1, 1, new.put(HASH, struct.pack('<I', x))) for k, x in op.get('settag', {}).items()], key=lambda e: u32(e, 0))
            set_map(p, B, o + 0x28, new.put(TAGE, b''.join(es)), len(es))
        if op.get('model'):                                                               # copies of one game asset share their states: this one gets its own
            st = states(p, b, o); assert st, f'{i:08X}: no wear state of its own'
            r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in st)); struct.pack_into('<Q', B, o + 16, r)
            for sb, so in states(p, b, o):
                struct.pack_into('<Q', p.bdata[sb], so + 8, op['model'][0]); struct.pack_into('<QQ', p.bdata[sb], so + 0x18, *op['model'][1:])
        if op['list']:
            es = [e for e in entries(p, B, o + 0x28, TAGE, 0x18) if u32(e, 0) != T_LIST]
            n = len(op['list']); r = new.put(HASH, struct.pack(f'<{n}I', *op['list']))
            es = sorted(es + [struct.pack('<IIIIQ', T_LIST, 0, n, n, r)], key=lambda e: u32(e, 0))
            set_map(p, B, o + 0x28, new.put(TAGE, b''.join(es)), len(es))
        if op['palette'] is not None: struct.pack_into('<I', B, o + PAL, op['palette'])
        if op['tint'] is not None: B[o + TINT:o + TINT + 3] = op['tint']
        if op['preset'] is not None: struct.pack_into('<I', B, o + PRE, op['preset'])
        if op['mask'] or op['layer'] is not None or op['statetag'] or op['picture'] is not None:
            st = states(p, b, o); assert st, f'{i:08X}: no wear state of its own'
            if op['picture'] is not None:                                             # two copies of one game asset share their states: this one gets its own
                r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in st)); struct.pack_into('<Q', B, o + 16, r); st = states(p, b, o)
            for sb, so in st:
                S = p.bdata[sb]
                if op['layer'] is not None: struct.pack_into('<I', S, so + 0x40, op['layer'])
                if op['picture'] is not None: struct.pack_into('<Q', S, so + PIC, op['picture'])
                if op['mask']:
                    es = [e for e in entries(p, S, so + 0x58, MASKE, 0x24) if u32(e, 0) not in op['mask']]
                    es = sorted(es + [struct.pack('<I', k) + v for k, v in op['mask'].items()], key=lambda e: u32(e, 0))
                    set_map(p, S, so + 0x58, new.put(MASKE, b''.join(es)), len(es))
                if op['statetag']:
                    es = [e for e in entries(p, S, so + STAGS, TAGE, 0x18) if u32(e, 0) not in op['statetag']]
                    es = sorted(es + [struct.pack('<IIIIQ', k, 0, 1, 1, new.put(HASH, struct.pack('<I', v))) for k, v in op['statetag'].items()], key=lambda e: u32(e, 0))
                    set_map(p, S, so + STAGS, new.put(TAGE, b''.join(es)), len(es))
    open(out_path, 'wb').write(p.build())
    print(f'{len(ops)} assets changed ({copied} copied from the game file first); lists {sum(1 for o in ops.values() if o["list"])}, '
          f'masks {sum(1 for o in ops.values() if o["mask"])}, layers {sum(1 for o in ops.values() if o["layer"] is not None)}, '
          f'state tags {sum(1 for o in ops.values() if o["statetag"])}, colours {sum(1 for o in ops.values() if o["palette"] is not None or o["tint"])}, presets {sum(1 for o in ops.values() if o["preset"] is not None)}, pictures {sum(1 for o in ops.values() if o["picture"] is not None)}; new blocks '
          + ', '.join(f'{t:X} ({p.blocks[b][1]} B)' for t, b in {**cp.new, **new.b}.items()))


def decode(p, t, b, o):
    """any object as plain data: references replaced by what they reach"""
    raw = bytearray(p.bdata[b][o:o + stride(p, t)]); kids = {}
    def walk(t2, base):
        for m in p.structs[t2][1]:
            if m.name == 0x100: continue
            q = base + m.off
            if m.ty == 5: walk(m.extra, q)
            elif m.ty in (80, 83, 84):
                el = p.structs[t2][1][m.refi]
                if el.ty == 5:
                    for k in range(m.extra & 0xFFFF): walk(el.extra, q + k * p.structs[el.extra][0])
            elif m.ty in (7, 92, 113):
                at, n = (q, 1) if m.ty == 7 else (q + 8, u32(raw, q + 4) if m.ty == 92 else u16(raw, q + 0x10))
                r = p.ref(u64(raw, at)); raw[at:at + 8] = b'\0' * 8
                if r is None: assert m.ty == 7 or n == 0; continue
                tt = p.blocks[r[0]][0]; st = stride(p, tt)
                assert r[1] % st == 0 and r[1] + st * n <= len(p.bdata[r[0]]), ('bad ref', hex(t2), hex(q))
                kids[q] = (tt, [decode(p, tt, r[0], r[1] + st * k) for k in range(n)]) if tt > 0xFF else (tt, bytes(p.bdata[r[0]][r[1]:r[1] + st * n]))
    walk(t, 0)
    return bytes(raw), kids


def expect(d, op, model=None):
    """the decoded source record with the op applied"""
    raw, kids = bytearray(d[0]), dict(d[1])
    def put_map(raw, kids, o, t, es):
        es.sort(key=lambda e: u32(e[0], 0)); kids[o] = (t, es); struct.pack_into('<HH', raw, o + 0x10, len(es), len(es))
    if op.get('settag') or op.get('droptag'):
        put_map(raw, kids, 0x28, TAGE, [x for x in kids.get(0x28, (0, []))[1] if u32(x[0], 0) not in op.get('settag', {}) and u32(x[0], 0) not in op.get('droptag', [])]
                + [(struct.pack('<IIIIQ', k, 0, 1, 1, 0), {8: (HASH, struct.pack('<I', v))}) for k, v in op.get('settag', {}).items()])
    if op.get('model'):
        m = op['model']; kids[8] = (kids[8][0], [(bytes(sr[:8]) + struct.pack('<Q', m[0]) + bytes(sr[16:24]) + struct.pack('<QQ', *m[1:]) + bytes(sr[40:]), sk) for sr, sk in kids[8][1]])
    if op['list']:
        n = len(op['list']); e = (struct.pack('<IIIIQ', T_LIST, 0, n, n, 0), {8: (HASH, struct.pack(f'<{n}I', *op['list']))})
        put_map(raw, kids, 0x28, TAGE, [x for x in kids.get(0x28, (0, []))[1] if u32(x[0], 0) != T_LIST] + [e])
    if model:
        assert 8 not in kids or not kids[8][1]; raw[8:16] = model[0][8:16]; kids[8] = model[1][8]
    if op['palette'] is not None: struct.pack_into('<I', raw, PAL, op['palette'])
    if op['tint'] is not None: raw[TINT:TINT + 3] = op['tint']
    if op['preset'] is not None: struct.pack_into('<I', raw, PRE, op['preset'])
    if op['mask'] or op['layer'] is not None or op['statetag'] or op['picture'] is not None:
        out = []
        for sr, sk in kids[8][1]:
            sr, sk = bytearray(sr), dict(sk)
            if op['layer'] is not None: struct.pack_into('<I', sr, 0x40, op['layer'])
            if op['picture'] is not None: struct.pack_into('<Q', sr, PIC, op['picture'])
            if op['mask']:
                put_map(sr, sk, 0x58, MASKE, [x for x in sk.get(0x58, (0, []))[1] if u32(x[0], 0) not in op['mask']] + [(struct.pack('<I', k) + v, {}) for k, v in op['mask'].items()])
            if op['statetag']:
                put_map(sr, sk, STAGS, TAGE, [x for x in sk.get(STAGS, (0, []))[1] if u32(x[0], 0) not in op['statetag']]
                        + [(struct.pack('<IIIIQ', k, 0, 1, 1, 0), {8: (HASH, struct.pack('<I', v))}) for k, v in op['statetag'].items()])
            out.append((bytes(sr), sk))
        kids[8] = (kids[8][0], out)
    return bytes(raw), kids


def check(in_path, out_path, game_path, ops):
    a, b, g = (Psin(open(x, 'rb').read()) for x in (in_path, out_path, game_path)); errs = []
    A, Bx, G = records(a), records(b), records(g)
    if lsch(a) != lsch(b): errs.append('LSCH differs')
    if set(Bx) != set(A) | set(ops): errs.append('asset set differs')
    if list(Bx)[:len(A)] != list(A): errs.append('asset order differs')
    for i in Bx:
        src = decode(a, KIT, *A[i][1:]) if i in A else decode(g, KIT, *G[i][1:])
        if i in ops: src = expect(src, ops[i], decode(g, KIT, *G[ops[i]['states']][1:]) if ops[i]['states'] is not None else None)
        if decode(b, KIT, *Bx[i][1:]) != src: errs.append(f'{i:08X} is not source + op')
    (ab, ao), (bb, bo) = root_of(a), root_of(b)
    d = [o for o in range(0xC0) if a.bdata[ab][ao + o] != b.bdata[bb][bo + o]]
    if not set(d) <= set(range(8, 16)): errs.append(f'root bytes changed: {d}')
    for e in errs[:20]: print('ERR', e)
    print(f'{len(A)} -> {len(Bx)} assets, every one decoded and compared, {len(ops)} changed as asked')
    print('CHECK OK' if not errs else f'CHECK FAILED: {len(errs)}')
    return not errs


if __name__ == '__main__':
    v = sys.argv[1:]
    if v[:1] == ['--tag']: T_LIST = int(v[1], 16); v = v[2:]      # another list of the asset than the wear states, e.g. its camera places
    if len(v) == 5 and v[0] == '--check': sys.exit(0 if check(v[1], v[2], v[3], ops_of(v[4])) else 1)
    if len(v) != 4: sys.exit(__doc__)
    build(v[0], v[1], v[2], ops_of(v[3]))
