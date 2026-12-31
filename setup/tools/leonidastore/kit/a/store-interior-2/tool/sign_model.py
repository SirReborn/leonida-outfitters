"""Leonida Outfitters: puts our sign into the player's own copy of a model of the game (.zdr, decoded: the virtual
block, then the physical one). Standard library only. The recipe holds our shapes only: points, triangles, and the
numbers of the triangles of the old sign that go. A model with another hash than the recipe's is refused (Unknown):
the caller then leaves the sign out and keeps the store.

A recipe's part: drop = runs [first, last] of the old triangles that go ("all" = every one);
points = [x, y, z] in units of 0.01 mm or the number of an old point (its place is taken as it is); normals = 32-bit
words; streams = {slot: one value for all or a list}, hex bytes; triangles = three numbers into points.
Layout of the file: vi-native-db/FUNCTIONS.md and vicerpf docs/FORMAT.md "Models"; the way of writing follows VISE's
drawable_write.py (MIT)."""
import hashlib, json, math, struct, sys

SYS, GFX = 0x50000000, 0x60000000
class Unknown(Exception): pass

def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]
def u64(d, o): return struct.unpack_from('<Q', d, o)[0]

class Part:
    """one geometry: its structures in the virtual block and its points and triangles"""
    def __init__(s, S, G, at):
        sp = lambda o: u64(S, o) - SYS
        s.at = at; s.vb = sp(at + 8); s.fmt = sp(s.vb + 0x40); s.desc = sp(at + 0x40); s.ib = sp(s.desc)
        s.vd, s.id = u64(S, s.vb + 0x18) - GFX, u64(S, s.ib + 0x18) - GFX
        s.vlen, s.ilen = u32(S, s.vb + 8) * 4, u32(S, s.ib + 8) * 4
        s.n = u32(S, s.fmt + 0x138) >> 10
        s.slots = [(k, u32(S, s.fmt + 4 * k), S[s.fmt + 0xD0 + k], S[s.fmt + 0x104 + k]) for k in range(52) if S[s.fmt + 0xD0 + k]]
        s.head = G[s.vd:s.vd + 128]
        s.streams = {k: [bytes(G[s.vd + o + i * z:s.vd + o + i * z + z]) for i in range(s.n)] for k, o, z, _ in s.slots}
        nc, nt, nr = u32(G, s.id) & 0xFFFF, u32(G, s.id + 4), u32(G, s.id + 8)
        h = s.id + 12; t = h + 16 * nc; r = t + 4 * nt
        if 12 + 16 * nc + 4 * nt + 2 * nr > s.ilen: raise Unknown('wide references')
        first = [u16(G, h + 16 * c + 4) for c in range(nc)]; s.tris = []
        for i in range(nt):
            w = u32(G, t + 4 * i); b = first[w >> 21]
            s.tris.append(tuple(u16(G, r + 2 * (b + (w >> k & 127))) for k in (0, 7, 14)))
        s.lo, s.scale, s.axes = struct.unpack_from('<3f', s.head, 0x60), struct.unpack_from('<3f', s.head, 0x70), u32(s.head, 0x6C)
        s.order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[s.axes]      # which axis the stored fields A, B, C are
        s.pos = [s.unpack(w) for w in s.streams[0]]
    def unpack(s, b):
        w, = struct.unpack('<Q', b); f = (w >> 8 & 0xFFFFFF, (w >> 32 & 0xFFFF) << 8 | w & 255, w >> 48); p = [0.] * 3
        for k in range(3): p[s.order[k]] = f[k] * s.scale[k] + s.lo[k]
        return tuple(p)
    def pack(s, p):
        f = [round((p[s.order[k]] - s.lo[k]) / s.scale[k]) for k in range(3)]
        if any(not -1 <= f[k] <= (1 << (24, 24, 16)[k]) for k in range(3)): return None
        a, b, c = (min(max(f[k], 0), (1 << (24, 24, 16)[k]) - 1) for k in range(3))
        return struct.pack('<Q', a << 8 | b & 255 | b >> 8 << 32 | c << 48)

def clusters(pos, tris):
    """groups of at most 128 triangles and 128 points, each with a ball around it (no facing cone: 0 = always drawn)"""
    out = []; refs, loc, cur = [], {}, []
    for t in tris:
        new = {v for v in t if v not in loc}
        if cur and (len(cur) >= 128 or len(refs) + len(new) > 128): out.append((refs, cur)); refs, loc, cur = [], {}, []
        for v in t:
            if v not in loc: loc[v] = len(refs); refs.append(v)
        cur.append(tuple(loc[v] for v in t))
    out.append((refs, cur))
    head = struct.pack('<3I', 0x80000000 | len(out), sum(len(c) for _, c in out), sum(len(r) for r, _ in out)); T = R = b''; fr = ft = 0
    for i, (r, c) in enumerate(out):
        q = [pos[v] for v in r]; mid = [math.floor((min(p[k] for p in q) + max(p[k] for p in q)) * 8) for k in range(3)]
        rad = max(math.dist(p, [(m + .5) / 16 for m in mid]) for p in q) * 1.001 + 1e-3
        hf = struct.unpack('<H', struct.pack('<e', rad))[0]; hf += struct.unpack('<e', struct.pack('<H', hf))[0] < rad
        x, y, z = (m + 2048 for m in mid)
        head += struct.pack('<HHHHII', len(r) - 1 | len(c) - 1 << 7, hf, fr, ft, x | y << 12, z)
        T += b''.join(struct.pack('<I', a | b << 7 | d << 14 | i << 21) for a, b, d in c); R += struct.pack('<%dH' % len(r), *r); fr += len(r); ft += len(c)
    if fr > 0xFFFF or ft > 0xFFFF: raise ValueError('too many triangles')
    d = head + T + R
    return d + bytes(-len(d) % 16), len(out), ft, fr

def fnv(b):
    h = 0xCBF29CE484222325
    for x in b: h = (h ^ x) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h

def rebuild(src, recipe):
    """-> (new file, its virtual size)"""
    if len(src) != recipe['size'] or hashlib.sha256(src).hexdigest() != recipe['sha256']: raise Unknown('not the model the sign was made for')
    v = recipe['virtual']; S, G = bytearray(src[:v]), src[v:]; sp = lambda o: u64(S, o) - SYS
    if 'name' in recipe:      # a model of a new name: the name written inside goes along (never longer than the old one)
        a, b = (x.encode() + b'.#dr\0' for x in recipe['name']); i = S.find(a)
        if i < 0 or S.count(a) != 1 or len(b) > len(a): raise Unknown('the name inside')
        S[i:i + len(a)] = b.ljust(len(a), b'\0')
    model = sp(sp(sp(0x50))); geos = sp(model + 8); boxes = sp(model + 0x18); new = {}
    for key, part in recipe['parts'].items():
        gi = int(key); g = Part(S, G, sp(geos + 8 * gi)); drop = set()
        for a, b in ([[0, len(g.tris) - 1]] if part['drop'] == 'all' else part['drop']): drop.update(range(a, b + 1))
        keep = [t for i, t in enumerate(g.tris) if i not in drop]
        used = sorted({x for t in keep for x in t}); num = {x: i for i, x in enumerate(used)}
        st = {k: [g.streams[k][x] for x in used] for k, *_ in g.slots}
        place = [g.pos[p] if isinstance(p, int) else tuple(c / 1e5 for c in p) for p in part['points']]
        if not keep:      # nothing old stays: a box of our own
            g.head = bytearray(g.head)
            for k in range(3):
                q = [p[g.order[k]] for p in place]; lo = math.floor(min(q) * 1024) / 1024; sc = max((max(q) - lo) / ((1 << (24, 24, 16)[k]) - 2), 1e-9)
                struct.pack_into('<f', g.head, 0x60 + 4 * k, lo); struct.pack_into('<f', g.head, 0x70 + 4 * k, sc)
            g.lo, g.scale = struct.unpack_from('<3f', g.head, 0x60), struct.unpack_from('<3f', g.head, 0x70)
        for p, q in zip(part['points'], place):
            w = g.streams[0][p] if isinstance(p, int) and keep else g.pack(q)
            if w is None: raise ValueError('a point outside the part')
            st[0].append(w)
        n = len(place)
        st[4] += [struct.pack('<I', x) for x in part['normals']]
        for k, *_ in g.slots:
            if k in (0, 4): continue
            x = part['streams'][str(k)]; st[k] += [bytes.fromhex(x)] * n if isinstance(x, str) else [bytes.fromhex(y) for y in x]
        tris = [tuple(num[x] for x in t) for t in keep] + [tuple(len(used) + x for x in t) for t in part['triangles']]
        total = len(used) + n; vb = bytearray(g.head); off = {}; at = 128
        if any(len(q) != total for q in st.values()): raise ValueError('streams differ in length')
        old = {o: k for k, o, *_ in g.slots}
        for k, o, z, _ in sorted(g.slots, key=lambda s: s[1]): off[k] = at; at += total * z
        for w in range(0, 92, 4):
            x = u32(vb, w)
            if x: struct.pack_into('<I', vb, w, off[old[x >> 7]] << 7 | x & 127)
        for k in sorted(off, key=off.get): vb += b''.join(st[k])
        pos = [g.unpack(b) for b in st[0]]; ib, nc, nt, nr = clusters(pos, tris)
        for k, o in off.items(): struct.pack_into('<I', S, g.fmt + 4 * k, o)
        words = sum(z for _, _, z, _ in g.slots) // 4
        struct.pack_into('<I', S, g.fmt + 0x138, total << 10 | words << 4 | u32(S, g.fmt + 0x138) & 15)
        struct.pack_into('<I', S, g.vb + 8, len(vb) // 4); struct.pack_into('<I', S, g.ib + 8, len(ib) // 4)
        struct.pack_into('<II', S, g.desc + 8, nc | nt << 16, nr << 8); struct.pack_into('<Q', S, g.at + 0x30, fnv(vb + ib) & ~0xFF)
        new[g.vd] = (bytes(vb), g.vlen); new[g.id] = (ib, g.ilen)
        lo = [min(p[k] for p in pos) for k in range(3)]; hi = [max(p[k] for p in pos) for k in range(3)]
        many = u16(S, model + 0x10) > 1
        struct.pack_into('<8f', S, boxes + 32 * (gi + many), *lo, lo[0], *hi, hi[0])
        # the turned boxes of the part (table at +0xB0: list 3 = first and end box of each part, list 4 = 80 bytes a box:
        # least and greatest along its own three axes, then the axes). Each new point goes to the nearest old box.
        t = sp(0xB0); first, end = struct.unpack_from('<2H', S, sp(t + 0x30) + 4 * gi); bx = []
        for i in range(first, end):
            o = sp(t + 0x40) + 0x50 * i; q = struct.unpack_from('<20f', S, o); ax = (q[8:11], q[12:15], q[16:19]); c = [(q[k] + q[4 + k]) / 2 for k in range(3)]
            bx.append((o, ax, [sum(ax[k][j] * c[k] for k in range(3)) for j in range(3)], []))
        for p in pos: min(bx, key=lambda x: math.dist(x[2], p))[3].append(p)
        for o, ax, _, mine in bx:
            for k in range(3):
                q = [sum(p[j] * ax[k][j] for j in range(3)) for p in mine]
                if q: struct.pack_into('<f', S, o + 4 * k, min(q) - .002); struct.pack_into('<f', S, o + 0x10 + 4 * k, max(q) + .002)
        if 'grow' in recipe:      # a model of a new name may be larger: its box and ball are set below
            if any(lo[k] < recipe['grow'][0][k] or hi[k] > recipe['grow'][1][k] for k in range(3)): raise ValueError('outside its new box')
            continue
        for a, b, x in ((0, 0x30, min), (0, 0x40, max)):      # the whole model must not grow: its box, ball and far distance stay
            for k in range(3):
                if x(u := struct.unpack_from('<f', S, b + 4 * k)[0], (lo if x is min else hi)[k]) != u and abs(u - (lo if x is min else hi)[k]) > 1e-3: raise ValueError('larger than the old model')
    if 'grow' in recipe:
        lo, hi = recipe['grow']; mid = [(a + b) / 2 for a, b in zip(lo, hi)]; r = math.dist(lo, hi) / 2
        if 'name' not in recipe or any(lo[k] > struct.unpack_from('<f', S, 0x30 + 4 * k)[0] or hi[k] < struct.unpack_from('<f', S, 0x40 + 4 * k)[0] for k in range(3)): raise ValueError('a new box must hold the old one, for a model of a new name')
        struct.pack_into('<4f', S, 0x20, *mid, r); struct.pack_into('<3f', S, 0x30, *lo); struct.pack_into('<3f', S, 0x40, *hi)
        if u16(S, model + 0x10) > 1: struct.pack_into('<8f', S, boxes, *lo, lo[0], *hi, hi[0])
    # the physical block again, every buffer in its old order; pointers follow
    ptrs = [o for o in range(0, len(S) - 7, 8) if GFX <= u64(S, o) < GFX + len(G)]; T = sorted({u64(S, o) - GFX for o in ptrs}); out = bytearray(); to = {}
    if any(a < t < a + n for t in T for a, (_, n) in new.items()): raise Unknown('a pointer into the middle of a buffer')
    for i, t in enumerate(T):
        out += bytes(-len(out) % 16); to[t] = len(out); out += new[t][0] if t in new else G[t:T[i + 1] if i + 1 < len(T) else len(G)]
    out += bytes(-len(out) % 0x10000)      # one memory block: the game loads whole 64 KiB steps and the rest apart, no buffer may lie across that cut
    for o in ptrs: struct.pack_into('<Q', S, o, GFX + to[u64(S, o) - GFX])
    return bytes(S) + bytes(out), v

if __name__ == '__main__':      # sign_model.py <old .zdr> <recipe.json> <new .zdr>; code 3 = another model than the one known
    if len(sys.argv) != 4: sys.exit(__doc__)
    try: d, v = rebuild(open(sys.argv[1], 'rb').read(), json.load(open(sys.argv[2], encoding='utf-8')))
    except Unknown as e: print('sign left out:', e); sys.exit(3)
    open(sys.argv[3], 'wb').write(d); print(f'{len(d)} bytes, virtual {v}')
