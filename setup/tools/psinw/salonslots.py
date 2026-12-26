"""salonslots.py: brows, lashes and (with --hair) body, armpit and leg hair get a class and a slot of their own in catalog_sp.

    python -I salonslots.py write [--hair] <slots.tsv> <in.zmt> <out.zmt>
    python -I salonslots.py check [--hair] <slots.tsv> <in.zmt> <out.zmt>     reads both files back; exit 1 = something else changed

Item ids, kits, prices and names stay. The new class fits the new slot AND the slot it had
before, and its default pathset names the new path first and the old one second: a new piece goes into the new slot, a piece
owned from before is still found in the old one. The new slot's number must be the lower one (scripts take the first that fits).
Without --hair body, armpit and leg hair stay in the chest hair class (its preview takes the clothes off: shared func_82275E);
then only the limit of one piece in that slot goes. With --hair the plugin has to ask for that preview itself (viewfix.cpp);
the limit goes there too: pieces owned from before lie in the old slot, more than one, until the plugin has moved them."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite_v2 import ITEM_MAP, WriterV2
from psin import u16, u32, u64

CLASSES, PATHSETS, PATHS, VALUE = 0x2DE9C089, 0x41DF471B, 0x30EF6F16, 0x063FA3F2
WARDROBE, WARDROBE_ITEM, HAIR_SLOT, NO_LIMIT = 0xA7980DB2, 0x350BCC77, 0xDA736954, struct.pack('<HHI', 0xFFFF, 0, 0xFFFFFFFF)
MAKEUP_CLASS, MAKEUP_PATH, MAKEUP_PATHSET = 0x4BDD4939, 0xD1D76CD2, 0xC42E4D4B
F_CLASS, F_COUNTS, F_SLOT, F_PATH, F_PATHS = 0x7A5C560D, 0xBB4D7354, 0xAC2F285C, 0xAD8A7AB5, 0xEA3428A7


def joaat(s):
    h = 0
    for c in s.encode(): h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; return (h + (h << 15)) & 0xFFFFFFFF


# kind: old class, old slot, old path (None = the game has none: made), new slot, new path (None = made)
KIND = {'brows': (0x33F2E126, 0x6D815602, None, joaat('ws_slotid_eyebrows'), None),
        'lashes': (0x4BDD4939, 0xD1845892, 0xD1D76CD2, joaat('slotid_wardrobe_eyelashes'), 0x1C979967),      # the game's own unused slot
        **{k: (0x4BDD4939, 0xD1845892, 0xD1D76CD2, joaat('ws_slot_' + k), None) for k in ('lips', 'eyeliner', 'eyeshadow', 'blush')},
        **{k: (0x4BDD4939, 0xD1845892, 0xD1D76CD2, joaat('ws_slot_' + k), None) for k in ('brow_colour', 'contact_lenses')}}
KIND['freckles'] = (0x4BDD4939, 0xD1845892, 0xD1D76CD2, joaat('ws_slot_freckles'), None)
FRESH = {'freckles', 'brow_colour', 'contact_lenses'}      # never sold in another slot: these fit their own slot only, as the game's own classes do
HAIR = {k: (0x2282608F, HAIR_SLOT, 0x09EFDBBA, joaat(f'ws_slot_{k}_hair'), None) for k in ('body', 'armpit', 'leg')}
name = lambda what, k: joaat(f'ws_{what}_{k}')
X = lambda v: '%08X' % v


def pieces(path):
    out = {}
    for l in open(path, encoding='utf-8'):
        if l.strip() and l[0] != '#':
            k, i = l.split()[:2]; assert (k in KIND or k in HAIR) and int(i, 16) not in out, l; out[int(i, 16)] = k
    return out


class Cat(WriterV2):
    def __init__(s, data):
        super().__init__(data); s.S = s.p.structs
        m = s.member(s.root_t, CLASSES); s.cm = s.root_off + m.off
        r, n = u64(s.p.bdata[s.root_bi], s.cm), u16(s.p.bdata[s.root_bi], s.cm + 8)
        s.cb, o = s.p.ref(r); d = s.p.bdata[s.cb]; z = s.S[s.p.blocks[s.cb][0]][0]
        assert o == 0 and n * z == len(d) and z == 56; s.cls = {u32(d, i * z): bytearray(d[i * z:(i + 1) * z]) for i in range(n)}; assert len(s.cls) == n
    def rows(s, b, o, z):
        n = u16(b, o + 8)
        if not n: return []
        bi, off = s.p.ref(u64(b, o)); return [bytes(s.p.bdata[bi][off + i * z:off + (i + 1) * z]) for i in range(n)]
    def put(s, b, o, rows, like):
        "rows as a new array of the same block type as the array at (like buffer, offset)"
        bi, _ = s.p.ref(u64(*like)); nb, at = s.place(bi, b''.join(rows)); struct.pack_into('<QHH', b, o, s.p.mkref(nb, at, u64(*like)), len(rows), len(rows))
    def save_classes(s):
        k = sorted(s.cls); s.p.bdata[s.cb] = bytearray(b''.join(bytes(s.cls[i]) for i in k)); struct.pack_into('<HH', s.p.bdata[s.root_bi], s.cm + 8, len(k), len(k))
    def field(s, mp, m):
        "(offset of member m in a pair of the map, offset of the value)"
        pt = s.map_info(mp)[3]; v = next(x for x in s.S[pt][1] if x.name == VALUE); return v.off + next(x for x in s.S[v.extra][1] if x.name == m).off
    def record(s, mp, like, new, m, rows):
        P = s.pairs(mp); assert like in P and new not in P, X(new); b = bytearray(s.new_pair(s.map_info(mp)[3], P[like], new, {})); o = s.field(mp, m); s.put(b, o, rows, (b, o)); P[new] = bytes(b); s.put_pairs(mp, P)


def kinds(hair): return {**KIND, **(HAIR if hair else {})}


def write(src, dst, piece, hair):
    w = Cat(open(src, 'rb').read()); K = kinds(hair); W = w.cls[WARDROBE]; ps_off = 8
    path = lambda slot: [struct.pack('<II', 0x4F31C2D3, 0x3DABBFA7), struct.pack('<II', WARDROBE_ITEM, slot)]
    offers = {u32(r, 0): r[4:] for r in w.rows(W, 24, 12)}
    like_ps = w.cls[MAKEUP_CLASS]; row_ps = w.rows(like_ps, ps_off, 8); assert len(row_ps) == 1 and u32(row_ps[0], 0) == 0xE4DF46D5 and u32(row_ps[0], 4) == MAKEUP_PATHSET, 'make-up class: other pathset'
    for k, (oc, os_, op, ns, np) in K.items():
        assert (ns < os_ or k in FRESH) and os_ in offers and [u32(r, 0) for r in w.rows(w.cls[oc], 40, 4)] == [os_], k
        assert ns not in offers or (k == 'lashes' and not any(ns in [u32(r, 0) for r in w.rows(c, 40, 4)] for c in w.cls.values())), f'{k}: the slot is in use'
        offers[ns] = NO_LIMIT_ROW(offers, 0x6D815602)
        if np is None: np = name('path', k); w.record((None, PATHS), MAKEUP_PATH, np, F_PATH, path(ns))
        if op is None: op = name('path_before', k); w.record((None, PATHS), MAKEUP_PATH, op, F_PATH, path(os_))
        ps = name('pathset', k); w.record((None, PATHSETS), MAKEUP_PATHSET, ps, F_PATHS, [struct.pack('<I', np)] + ([] if k in FRESH else [struct.pack('<I', op)]))
        c = bytearray(w.cls[oc]); nc = name('class', k); assert nc not in w.cls; struct.pack_into('<I', c, 0, nc)
        w.put(c, ps_off, [struct.pack('<II', 0xE4DF46D5, ps)], (like_ps, ps_off)); w.put(c, 40, [struct.pack('<I', ns)] + ([] if k in FRESH else [struct.pack('<I', os_)]), (c, 40)); w.cls[nc] = c
    offers[HAIR_SLOT] = NO_LIMIT_ROW(offers, 0x6D815602)
    w.put(W, 24, [struct.pack('<I', s) + offers[s] for s in sorted(offers)], (W, 24)); w.save_classes()
    I = w.pairs(ITEM_MAP); fc, fn = w.field(ITEM_MAP, F_CLASS), w.field(ITEM_MAP, F_COUNTS)
    for i, k in piece.items():
        if k not in K: continue
        oc, os_, _, ns, _ = K[k]; b = bytearray(I[i]); assert u32(b, fc) == oc, f'{X(i)}: class {X(u32(b, fc))}'
        r = w.rows(b, fn, 16); assert len(r) == 1 and u32(r[0], 8) == os_, X(i); struct.pack_into('<I', b, fc, name('class', k))
        w.put(b, fn, [r[0][:8] + struct.pack('<I', ns) + r[0][12:]] + ([] if k in FRESH else [r[0]]), (b, fn)); I[i] = bytes(b)
    w.put_pairs(ITEM_MAP, I)
    for n in range(len(w.p.blocks)): w.p.blocks[n][1] = len(w.p.bdata[n])
    open(dst, 'wb').write(w.p.build()); print(', '.join(f'{sum(v == k for v in piece.values())} {k}' for k in K), '-> own slots; the chest hair slot holds more than one')


def NO_LIMIT_ROW(offers, like): r = offers[like]; assert struct.unpack('<hxxi', r) == (-1, -1); return r


def values(w):
    "everything of the file by value: {(what, key): value}"
    S, B = w.S, w.p.bdata
    def one(t, b, o):
        out = []
        for m in S[t][1]:
            if m.name == 0x100: continue
            q = o + m.off
            if m.ty == 5 and m.extra in S: out.append((m.name, one(m.extra, b, q)))
            elif m.ty == 7:
                x = w.p.at(u64(B[b], q)); out.append((m.name, None if x is None else one(*x) if x[0] in S else ('raw', x[0])))
            elif m.ty in (82, 92):
                n, r = (u16(B[b], q + 8), u64(B[b], q)) if m.ty == 82 else (u32(B[b], q), u64(B[b], q + 8)); x = w.p.at(r); el = S[t][1][m.refi]
                if not n or x is None: out.append((m.name, ())); continue
                z = w.stride(x[1])
                out.append((m.name, tuple(one(el.extra, x[1], x[2] + i * z) for i in range(n)) if el.ty == 5 else tuple(one(*w.p.at(u64(B[x[1]], x[2] + 8 * i))) if u64(B[x[1]], x[2] + 8 * i) & (2 ** 56 - 1) else None for i in range(n)) if el.ty == 7 else bytes(B[x[1]][x[2]:x[2] + n * z])))
            elif m.ty == 113: out.append((m.name, 'map', u16(B[b], q + 16)))
            else:
                nx = min([x.off for x in S[t][1] if x.name != 0x100 and x.off > m.off] + [S[t][0]]); out.append((m.name, bytes(B[b][q:o + nx])))
        return tuple(out)
    out = {('class', k): None for k in w.cls}
    for i in range(len(B[w.cb]) // 56): out['class', u32(B[w.cb], i * 56)] = one(w.p.blocks[w.cb][0], w.cb, i * 56)
    root = [(None, m.name) for m in S[w.root_t][1] if m.ty == 113 and m.name != 0x100] + [(a.name, m.name) for a in S[w.root_t][1] if a.ty == 5 and a.name != 0x100 for m in S[a.extra][1] if m.ty == 113 and m.name != 0x100]
    for mp in root:
        bi, off = w.map_at(mp); n = u16(B[bi], off + 16); x = w.p.at(u64(B[bi], off + 8))
        for i in range(n if x else 0): z = S[x[0]][0]; out[mp, u32(B[x[1]], x[2] + i * z)] = one(x[0], x[1], x[2] + i * z)
    return out


def check(a, b, piece, hair):
    p, q = Cat(open(a, 'rb').read()), Cat(open(b, 'rb').read()); K = kinds(hair); bad = []; u, v = values(p), values(q)
    print(f'{len(u)} records before, {len(v)} after'); assert list(q.cls) == sorted(q.cls), 'classes not sorted'
    new = set(v) - set(u); changed = {k for k in u if k in v and u[k] != v[k]}
    want_new = {('class', name('class', k)) for k in K} | {((None, PATHSETS), name('pathset', k)) for k in K} | {((None, PATHS), name('path', k)) for k in K if K[k][4] is None} | {((None, PATHS), name('path_before', k)) for k in K if K[k][2] is None}
    want_ch = {('class', WARDROBE)} | {(ITEM_MAP, i) for i, k in piece.items() if k in K}
    if set(u) - set(v): bad.append('records lost')
    if new != want_new: bad.append(f'new records: {[X(k[1]) for k in new ^ want_new][:9]}')
    if changed != want_ch: bad.append(f'changed records: {[X(k[1]) for k in changed ^ want_ch][:9]}')
    o0, o1 = ({u32(r, 0): struct.unpack('<hxxi', r[4:]) for r in w.rows(w.cls[WARDROBE], 24, 12)} for w in (p, q)); row = [u32(r, 0) for r in q.rows(q.cls[WARDROBE], 24, 12)]
    if row != sorted(set(row)): bad.append('wardrobe slots not sorted')
    add = {K[k][3]: (-1, -1) for k in K}; add[HAIR_SLOT] = (-1, -1)
    if o1 != {**o0, **add}: bad.append('wardrobe slots')
    I0, I1 = p.pairs(ITEM_MAP), q.pairs(ITEM_MAP); fc, fn, fp = q.field(ITEM_MAP, F_CLASS), q.field(ITEM_MAP, F_COUNTS), q.field((None, PATHSETS), F_PATHS); PS, PA = q.pairs((None, PATHSETS)), q.pairs((None, PATHS)); fa = q.field((None, PATHS), F_PATH)
    for i, k in piece.items():
        if k not in K: continue
        c = q.cls[u32(I1[i], fc)]; ps = u32(q.rows(c, 8, 8)[0], 4); ways = [u32(q.rows(PA[u32(r, 0)], fa, 8)[-1], 4) for r in q.rows(PS[ps], fp, 4)]; fit = [u32(r, 0) for r in q.rows(c, 40, 4)]; cnt = [(u64(r, 0), u32(r, 8)) for r in q.rows(I1[i], fn, 16)]
        w0 = [K[k][3]] + ([] if k in FRESH else [K[k][1]])
        if not ways == fit == [s for _, s in cnt] == w0 or [n for n, _ in cnt] != [1] * len(w0): bad.append(f'{X(i)} {k}: paths {ways} fits {fit} counts {cnt}')
        z0, z1 = dict(u[ITEM_MAP, i][-1][1]) if isinstance(u[ITEM_MAP, i][-1][1], tuple) else None, dict(v[ITEM_MAP, i][-1][1]) if isinstance(v[ITEM_MAP, i][-1][1], tuple) else None
        if z0 is None or {m for m in z0 if z0[m] != z1[m]} != {F_CLASS, F_COUNTS}: bad.append(f'{X(i)}: other fields changed')
    use = {}
    for k, r in q.cls.items():
        for x in q.rows(r, 40, 4): use.setdefault(u32(x, 0), []).append(X(k))
    for k in K: print(f'{k:7s} class {X(name("class", k))} slot {X(K[k][3])} (used by {use[K[k][3]]}), before {X(K[k][1])} (used by {use[K[k][1]]}), {sum(x == k for x in piece.values())} pieces')
    for x in bad: print('BAD', x)
    print('BAD' if bad else 'OK'); return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]; hair = '--hair' in a; a = [x for x in a if x != '--hair']
    if len(a) != 4 or a[0] not in ('write', 'check'): sys.exit(__doc__)
    P = pieces(a[1])
    if a[0] == 'write': write(a[2], a[3], P, hair)
    else: sys.exit(check(a[2], a[3], P, hair))
