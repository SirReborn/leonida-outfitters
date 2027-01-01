"""Leonida Outfitters: a wig hides the own hair. A wig asks for 612D31EA first, the empty shape every hair style of the game has; the own hair comes back
when the wig comes off. No other piece is changed (SHAPE, WIDE, POINT and BLOUSE are empty: kept for shapes of our own, which must not reach a character).
  python -I fit_kits.py <our kits.zmt> <game character_kits_streamed.zmt> <out.zmt> --lib=<setup/tools/psinw>
  python -I fit_kits.py --check <in> <out> <game> --lib=<...>"""
import os, struct, sys
sys.dont_write_bytecode = True; sys.path[:0] = [a[6:] for a in sys.argv if a.startswith('--lib=')] + [os.path.dirname(os.path.abspath(__file__))]
import kitbundlewrite as W
import kitstate as S
from kitretag import KIT, Copier, joaat
from psin import Psin
from twin_kits import name64
BASE, CLOSED, HIGH, LONG, NO_HAIR, SKIN = 0x44E21C90, 0x3E73C25E, 0xA4909A72, 0x6E40CCF6, 0x612D31EA, 0xB4D9D470
SHAPE = {}
WIDE, APRON = {}, joaat('ws_fit_apron')
POINT = {}
BLOUSE, TUCKED, CROP = (), joaat('ws_fit_belly'), 0x612F4A3DBA520E2E
BELLY = (*range(38, 45), *range(48, 56), 59, *range(64, 70), *range(74, 80), *range(108, 116), 140, 183, 223, 231, 232, 233)      # polygon groups of Lucia's upper body
WIGS = {0xE5AB6768: (), 0x09CEAB10: (0x54685207, 0x9ED83011), 0xD8BB7EA3: (0x54685207, 0x9ED83011)}      # 44CB5CFA takes its rule from D8BB7EA3. What they ask already
def load(*f):
    q = [Psin(open(x, 'rb').read()) for x in f]; return q + [S.records(x) for x in q]
class Kits:
    def __init__(s, p, g, R, G): s.p, s.g, s.R, s.G = p, g, R, G
    def at(s, i): return (s.p, *s.R[i][1:]) if i in s.R else (s.g, *s.G[i][1:])
    def chain(s, i):
        while i: yield i; q, b, o = s.at(i); i = S.u32(q.bdata[b], o + 4)
    def row(s, i, k):
        q, b, o = s.at(i); return next(((q, x, y) for x, y in S.states(q, b, o) if S.u32(q.bdata[x], y) == k), None)
    def first(s, i, k, get):
        """the nearest piece of the chain whose state k has it -> what `get` gives"""
        for j in s.chain(i):
            r = s.row(j, k); v = get(r[0], r[0].bdata[r[1]], r[2]) if r else None
            if v: return v
MAPS = {0x28: (S.EXTE, 0x10), 0x58: (S.MASKE, 0x24), S.STAGS: (S.TAGE, 0x18)}
def whole(K, cp, new, i, k, name):
    """a state `name` for piece i: all of its state k, what the templates give written in, references copied into our file"""
    x = None
    for j in K.chain(i):
        r = K.row(j, k)
        if not r: continue
        q, b, o = r
        if any(S.u16(q.bdata[b], o + m + 0x10) for m in (0x70, 0x88)): raise AssertionError(f'{j:08X}: a wear state of another form')
        if x is None: x = bytearray(0xB8); struct.pack_into('<I', x, 0, name); x[4:8] = q.bdata[b][o + 4:o + 8]; [x.__setitem__(slice(m, m + 8), q.bdata[b][o + m:o + m + 8]) for m in (*MAPS, 0x70, 0x88)]
        for f in (8, 0x10, 0x18, 0x20):
            if not S.u64(x, f): x[f:f + 8] = q.bdata[b][o + f:o + f + 8]
        if not S.u32(x, 0x40): x[0x40:0x44] = q.bdata[b][o + 0x40:o + 0x44]
        if not S.u32(x, 0x48) and S.asked(q, q.bdata[b], o): a = S.asked(q, q.bdata[b], o); struct.pack_into('<IIQ', x, 0x48, len(a), len(a), new.put(S.HASH, struct.pack(f'<{len(a)}I', *a)))
        for m, (t, z) in MAPS.items():      # masks: of the topmost piece that has the state, the others: of the nearest
            n = S.u16(q.bdata[b], o + m + 0x10)
            if n and (m == 0x58 or not S.u16(x, m + 0x10)): ref = S.u64(q.bdata[b], o + m + 8); S.set_map(K.p, x, m, cp.copy(ref, n) if q is K.g else ref, n)
    assert x and S.u64(x, 8) and S.u32(x, 0x40), f'{i:08X}: nothing to copy'
    return x
def own(K, new, i, more=()):
    """the piece gets a list of wear states of its own, `more` behind it (copies can share one list)"""
    b, o = K.R[i][1:]; st = [bytes(K.p.bdata[x][y:y + 0xB8]) for x, y in S.states(K.p, b, o)] + [bytes(x) for x in more]
    assert len({S.u32(x, 0) for x in st}) == len(st), f'{i:08X}: has that wear state already'
    struct.pack_into('<IIQ', K.p.bdata[b], o + 8, len(st), len(st), new.put(S.STATE, b''.join(st)))
def setmap(K, new, buf, o, m, es):
    es = sorted(es, key=lambda e: S.u32(e, 0)); S.set_map(K.p, buf, o + m, new.put(MAPS[m][0], b''.join(es)), len(es))
def bundle(p, k):
    bi, off = W.root_bytes(p); n, ref = S.u32(p.bdata[bi], off + W.SEC0), S.u64(p.bdata[bi], off + W.SEC0 + 8); b, bo, t = W.blk_of(p, ref)[:3]; assert t == W.BUNDLE
    return [(b, bo + W.REC * j) for j in range(n) if S.u32(p.bdata[b], bo + W.REC * j) == k]
def members(p, b, o):
    """places of an outfit's (piece, wear state) pairs"""
    n = S.u32(p.bdata[b], o + 0x38); x, y = p.ref(S.u64(p.bdata[b], o + 0x40)); return [(x, y + 8 * j) for j in range(n)]
def build(a, game, out):
    p, g, R, G = load(a, game); assert S.lsch(p) == S.lsch(g), 'schemas differ'; K = Kits(p, g, R, G); cp, new = Copier(p, g), S.New(p)
    names = S.state_names(p, R) | S.state_names(g, G); assert not names & {APRON, TUCKED}, 'done already'; assert NO_HAIR in names
    draw = lambda q, B, o: S.u64(B, o + 8)
    for i in (*SHAPE, *WIDE, *BLOUSE): assert i in R and i not in G, f'{i:08X} is not a colour of ours'
    for i, (n, was) in SHAPE.items():
        assert K.first(i, BASE, draw) == was, f'{i:08X}: another shape than expected'; own(K, new, i); q, b, o = K.row(i, BASE); struct.pack_into('<Q', p.bdata[b], o + 8, name64(n))
    for i, (n, was) in WIDE.items():
        assert K.first(i, BASE, draw) == was, f'{i:08X}: another shape than expected'; x = whole(K, cp, new, i, BASE, APRON); struct.pack_into('<Q', x, 8, name64(n)); own(K, new, i, [x])
    for i in BLOUSE:
        assert not S.states(p, *R[i][1:]), f'{i:08X}: has wear states of its own'; assert K.first(i, CLOSED, draw) == CROP, f'{i:08X}: another shape than expected'
        assert not K.first(i, CLOSED, lambda q, B, o: S.answers(q, B, o)[1]), f'{i:08X}: has answers'
        x = whole(K, cp, new, i, CLOSED, TUCKED); es = S.entries(p, x, 0x58, S.MASKE, 0x24); old = [e for e in es if S.u32(e, 0) == SKIN]; assert len(old) == 1
        m = int.from_bytes(old[0][4:], 'little') | sum(1 << z for z in BELLY); setmap(K, new, x, 0, 0x58, [e for e in es if e is not old[0]] + [old[0][:4] + m.to_bytes(32, 'little')])
        y = whole(K, cp, new, i, CLOSED, CLOSED); obj = bytearray(b'\0' * 8 + b'\1' + b'\0' * 23); S.set_map(p, obj, 8, new.put(S.PAIR, b''.join(struct.pack('<II', *e) for e in sorted({HIGH: TUCKED, LONG: CLOSED}.items()))), 2)
        setmap(K, new, y, 0, 0x28, [e for e in S.entries(p, y, 0x28, S.EXTE, 0x10) if S.u32(e, 0) != S.T_ANS] + [struct.pack('<IIQ', S.T_ANS, 0, new.put(S.ANSWERS, bytes(obj)))]); own(K, new, i, [y, x])
    rb, ro = S.root_of(p)
    for i, was in WIGS.items():
        assert tuple(K.first(i, BASE, S.asked) or ()) == was, f'{i:08X}: asks something else than expected'
        if i not in R:
            _, gb, go = G[i]; n = S.u32(p.bdata[rb], ro + 12); sb, so = p.ref(S.u64(p.bdata[rb], ro + 16)); assert so + S.REC * n == len(p.bdata[sb]), 'section 0 does not end its block'
            at = len(p.bdata[sb]); p.bdata[sb] += g.bdata[gb][go:go + S.REC]; p.blocks[sb][1] = len(p.bdata[sb]); cp.fix(KIT, sb, at); struct.pack_into('<II', p.bdata[rb], ro + 8, n + 1, n + 1); R[i] = (0, sb, at)
        own(K, new, i); q, b, o = K.row(i, BASE); a = (NO_HAIR, *was); struct.pack_into('<IIQ', p.bdata[b], o + 0x48, len(a), len(a), new.put(S.HASH, struct.pack(f'<{len(a)}I', *a)))
    for k, (i, was, now) in POINT.items():
        at = bundle(p, k); assert len(at) == 1, f'{k:08X}: the outfit is not there once'; hit = [(x, y) for x, y in members(p, *at[0]) if struct.unpack_from('<II', p.bdata[x], y) == (i, was)]; assert len(hit) == 1, f'{k:08X}: wears the piece differently'
        struct.pack_into('<I', p.bdata[hit[0][0]], hit[0][1] + 4, now)
    with open(out, 'wb') as f: f.write(p.build())
    print(f'{len(SHAPE) + len(WIDE) + len(BLOUSE)} colours, {len(WIGS)} wigs, {len(POINT)} outfit')
def plain(K, i, k):
    """what the engine sees of a state: every field the nearest piece gives, masks of the topmost"""
    f = lambda o, r=S.u64: K.first(i, k, lambda q, B, y: r(B, y + o)); tags = lambda q, B, y: {S.u32(e, 0): tuple(struct.unpack_from(f'<{S.u32(e, 12)}I', q.bdata[q.ref(S.u64(e, 16))[0]], q.ref(S.u64(e, 16))[1])) for e in S.entries(q, B, y + S.STAGS, S.TAGE, 0x18)}
    masks = {}
    for j in K.chain(i):
        r = K.row(j, k); v = {S.u32(e, 0): int.from_bytes(e[4:], 'little') for e in S.entries(r[0], r[0].bdata[r[1]], r[2] + 0x58, S.MASKE, 0x24)} if r else {}; masks = v or masks
    return dict(draw=f(8), look=(f(0x10), f(0x18), f(0x20)), layer=f(0x40, S.u32), asks=K.first(i, k, S.asked) or [], answers=K.first(i, k, lambda q, B, y: S.answers(q, B, y)[1]) or {}, tags=K.first(i, k, tags) or {}, masks=masks,
                ext=sorted(K.first(i, k, lambda q, B, y: [S.u32(e, 0) for e in S.entries(q, B, y + 0x28, S.EXTE, 0x10) if S.u32(e, 0) != S.T_ANS]) or []))
def check(a, c, game):
    p, g, R, G = load(a, game); q = Psin(open(c, 'rb').read()); Q = S.records(q); A, B = Kits(p, g, R, G), Kits(q, g, Q, G); bad = []; say = lambda ok, t: ok or bad.append(t)
    mine = {*SHAPE, *WIDE, *BLOUSE, *WIGS}; dec = lambda f, X, i: S.decode(f, S.KIT, *X[i][1:]); say(set(Q) == set(R) | set(WIGS), 'other pieces added or gone')
    for i in R:
        x, y = dec(p, R, i), dec(q, Q, i)
        if i not in mine: say(x == y, f'{i:08X} changed')
        else: say((x[0][:8] + x[0][24:], {k: v for k, v in x[1].items() if k != 8}) == (y[0][:8] + y[0][24:], {k: v for k, v in y[1].items() if k != 8}), f'{i:08X}: other fields changed')
    for i in mine:
        was = {k for j in A.chain(i) for k in ({S.u32(A.at(j)[0].bdata[b], o) for b, o in S.states(*A.at(j))})}
        for k in was:
            x, y = plain(A, i, k), plain(B, i, k)
            if i in SHAPE and k == BASE: x['draw'] = name64(SHAPE[i][0])
            if i in BLOUSE and k == CLOSED: x['answers'] = {HIGH: TUCKED, LONG: CLOSED}
            if i in WIGS and k == BASE: x['asks'] = [NO_HAIR, *WIGS[i]]
            say(x == y, f'{i:08X} {k:08X} is not as meant')
        if i in WIDE: x = plain(A, i, BASE); x['draw'] = name64(WIDE[i][0]); say(x == plain(B, i, APRON), f'{i:08X}: wide state')
        if i in BLOUSE: x = plain(A, i, CLOSED); x['masks'][SKIN] |= sum(1 << z for z in BELLY); say(x == plain(B, i, TUCKED), f'{i:08X}: high skirt state')
    for s in (0, 1):
        x, y = W.bundles(p, s), W.bundles(q, s); say(len(x) == len(y), 'outfits added or gone')
        for r, t in zip(x, y):
            m, n = (sorted(W.arr92(f, e, 0x38, 8)[1]) for f, e in ((p, r), (q, t))); k = S.u32(r, 0)
            if k in POINT and s == 0: i, old, now = POINT[k]; m = sorted(struct.pack('<II', i, now) if e == struct.pack('<II', i, old) else e for e in m)
            say(r == t and m == n, f'outfit {k:08X} changed')
    for t in bad[:12]: print('BAD', t)
    print('CHECK', 'FAILED' if bad else 'PASS', f'| {len(mine)} pieces as meant, {len(R) - len(mine & set(R))} others the same'); return bool(bad)
if __name__ == '__main__':
    v = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(v) != 3: sys.exit(__doc__)
    sys.exit(check(*v) if '--check' in sys.argv else build(*v))
