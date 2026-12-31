"""Leonida Outfitters: makes the other character's version of a watch, out of the player's own copy of the game.
Standard library only; holds a few numbers of ours and nothing of the game's.

A watch of the game is modelled round a point of its own and rides on the wrist by five bones that stand in the watch
file itself (Watch_L_Wrist, Watch_R_Wrist, Watch_Buckle, Watch_Strap_Bottom, Watch_Strap_Top). These five are the same
in every man's watch and the same in every woman's watch. So the other version is
  1. the whole watch made smaller or larger round its middle, the way the game does it itself (man -> woman 0.852, 0.7 mm
     toward the dial: Triple Chronograph, Square Smartwatch). Points are stored as steps on a grid, so only the grid
     changes, no point is written; then the boxes and balls round them;
  2. the five bones, copied from any watch of the other body (the donor);
  3. the new name.
The file keeps its length and its order.   convert(src, donor, name, to) -> bytes;  to = 'f' or 'm'."""
import hashlib, math, struct
SYS, GFX = 0x50000000, 0x60000000
FIT = {'f': (0.852, -0.0007), 'm': (1 / 0.852, 0.0007 / 0.852)}      # size, shift along the watch's own y (dial = minus)
BONES = (0x311432BD, 0xC10394B9, 0xBEAF70F9, 0x8012DC74, 0xA0C2B1B7)
class Unknown(Exception): pass
def joaat(s):
    x = 0
    for c in s.lower().encode(): x = (x + c) & 0xFFFFFFFF; x = (x + (x << 10)) & 0xFFFFFFFF; x ^= x >> 6
    x = (x + (x << 3)) & 0xFFFFFFFF; x ^= x >> 11; return (x + (x << 15)) & 0xFFFFFFFF
def fnv(b):
    h = 0xCBF29CE484222325
    for i in range(0, len(b) - 7, 8): h = (h ^ int.from_bytes(b[i:i + 8], 'little')) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h

class File:
    """a decoded .zdd with one drawable; virt = length of its first part"""
    def __init__(s, src, virt):
        s.d = bytearray(src); s.virt = virt
        if s.u16(0x38) != 1: raise Unknown('more than one drawable')
        s.dr = s.at(s.at(0x30)); s.sk = s.at(s.dr + 0x18)
        if s.sk is None or s.u16(s.sk + 0x6C) != 5: raise Unknown('not the five bones of a watch')
        s.bone, s.inv, s.loc = (s.at(s.sk + o) for o in (0x28, 0x30, 0x38))
        if tuple(s.u32(s.bone + 0x50 * i + 0x1C) for i in range(5)) != BONES: raise Unknown('other bones than a watch has')
    def u16(s, o): return struct.unpack_from('<H', s.d, o)[0]
    def u32(s, o): return struct.unpack_from('<I', s.d, o)[0]
    def f(s, o, n): return struct.unpack_from('<%df' % n, s.d, o)
    def put(s, o, *v): struct.pack_into('<%df' % len(v), s.d, o, *v)
    def at(s, o):
        q = struct.unpack_from('<Q', s.d, o)[0]
        a = q - SYS if SYS <= q < GFX else q - GFX + s.virt if GFX <= q < 0x70000000 else None
        if a is not None and a >= len(s.d): raise Unknown('a pointer out of the file')
        return a
    def parts(s):
        """(level, model, geometry, points at, description, triangles at, their length)"""
        for lod in range(4):
            l = s.at(s.dr + 0x50 + 8 * lod)
            for mi in range(s.u16(l + 8) if l else 0):
                m = s.at(s.at(l) + 8 * mi)
                for gi in range(s.u16(m + 0x36)):
                    g = s.at(s.at(m + 8) + 8 * gi); vb = s.at(g + 8); ml = s.at(s.at(g + 0x40))
                    yield lod, m, g, s.at(vb + 0x18), s.at(vb + 0x40), s.at(ml + 0x18), s.u32(ml + 8) * (s.u16(ml + 0xC) & 0xFFF)

def places(s, vd, fm):
    n = s.u32(fm + 0x138) >> 10; o = vd + s.u32(fm); lo, sc = s.f(vd + 0x60, 3), s.f(vd + 0x70, 3); order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[s.u32(vd + 0x6C)]; out = []
    for (w,) in struct.iter_unpack('<Q', bytes(s.d[o:o + 8 * n])):
        p = [0.] * 3
        for k, x in enumerate((w >> 8 & 0xFFFFFF, (w >> 32 & 0xFFFF) << 8 | w & 255, w >> 48)): p[order[k]] = x * sc[k] + lo[k]
        out.append(p)
    return out

def lifted(p, push):
    """a point of the strap moved away from the middle of the wrist: push = mm, then four angles round the arm (0 = strap end,
    90 = buckle): nothing before the first, all of it from the second to the third, nothing after the fourth"""
    mm, a, b, c, e = push; r = math.hypot(p[1], p[2] + 1.); t = math.degrees(math.atan2(p[1], p[2] + 1.))
    if not a < t < e: return p
    w = min((t - a) / (b - a), (e - t) / (e - c), 1.); w = w * w * (3 - 2 * w) * mm / 1000 / r
    return [p[0], p[1] * (1 + w), p[2] + (p[2] + 1.) * w]

def put_places(s, vd, fm, new):
    """the points back on their grid; the grid grows only when a point left it"""
    top = (1 << 24) - 1, (1 << 24) - 1, 65535; order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[s.u32(vd + 0x6C)]; lo, sc = list(s.f(vd + 0x60, 3)), list(s.f(vd + 0x70, 3))
    for i in range(3):
        q = [p[order[i]] for p in new]; a, b = min(q), max(q)
        if a < lo[i] - sc[i] or b > lo[i] + sc[i] * (top[i] + 1): a, b = min(a, lo[i]), max(b, lo[i] + sc[i] * top[i]); lo[i] = a - 1e-6; sc[i] = (b - a + 2e-6) / top[i]
    s.put(vd + 0x60, *lo); s.put(vd + 0x70, *sc); lo, sc = s.f(vd + 0x60, 3), s.f(vd + 0x70, 3); o = vd + s.u32(fm)
    for j, p in enumerate(new):
        a, b, c = (min(max(round((p[order[i]] - lo[i]) / sc[i]), 0), top[i]) for i in range(3)); struct.pack_into('<Q', s.d, o + 8 * j, a << 8 | b & 255 | b >> 8 << 32 | c << 48)

def convert(src, donor, name, to, push=None):
    """src, donor = (file, virt); donor = the same kind of file (+hi, plain or +lo) of any watch of the body it is for; push: see lifted"""
    s, o = File(*src), File(*donor); k, dy = FIT[to]; move = (0., dy, k - 1.)      # points stand 1 m under their middle: z' = k (z + 1) - 1
    here, want = (tuple(round(x, 4) for x in q.f(q.bone, 7)) for q in (s, o))
    if here == want: raise Unknown('the watch is already one of this body')
    # 1 grid, boxes, balls
    done = set(); was, now = [], []
    for lod, m, g, vd, fm, md, ln in s.parts():
        if (s.d[fm + 0xD0], s.d[fm + 0x104]) != (8, 0x10): raise Unknown('the form of the points')
        order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[s.u32(vd + 0x6C)]; lo, sc = s.f(vd + 0x60, 3), s.f(vd + 0x70, 3)
        s.put(vd + 0x60, *(lo[i] * k + move[order[i]] for i in range(3))); s.put(vd + 0x70, *(x * k for x in sc))
        if m not in done:
            done.add(m); n = s.u16(m + 0x36); b = s.at(m + 0x18)      # box of the model, then one for each part when there are several
            for i in range(n + 1 if n > 1 else 1):
                for q in (b + 32 * i, b + 32 * i + 16):
                    x, y, z, w = s.f(q, 4)
                    if w != x: raise Unknown('the form of the boxes')
                    s.put(q, x * k, y * k + move[1], z * k + move[2], x * k)
        P = places(s, vd, fm)
        if push:
            new = [lifted(p, push) for p in P]; was += P; now += new; put_places(s, vd, fm, new); P = places(s, vd, fm); n = s.u16(m + 0x36); b = s.at(m + 0x18)
            gi = [s.at(s.at(m + 8) + 8 * i) for i in range(n)].index(g)
            for i in (0, gi + 1) if n > 1 else (0,): lo, hi = s.f(b + 32 * i, 3), s.f(b + 32 * i + 16, 3); lo = [min(lo[j], *(p[j] for p in P)) for j in range(3)]; hi = [max(hi[j], *(p[j] for p in P)) for j in range(3)]; s.put(b + 32 * i, *lo, lo[0]); s.put(b + 32 * i + 16, *hi, hi[0])
        d = s.d; nc, nt, nr = s.u16(md), s.u32(md + 4), s.u32(md + 8); h = md + 12; r = h + 16 * nc + 4 * nt; wide = 12 + 16 * nc + 4 * nt + 2 * nr > ln
        first = []; last = up = 0
        for c in range(nc): v = s.u16(h + 16 * c + 4); up += 65536 * (v < last); last = v; first.append(up + v)
        first.append(nr)
        for c in range(nc):
            q = [P[s.u32(r + 4 * i) if wide else s.u16(r + 2 * i)] for i in range(first[c], first[c + 1])]; mid = [math.floor((min(p[i] for p in q) + max(p[i] for p in q)) * 8) for i in range(3)]
            rad = max(math.dist(p, [(x + .5) / 16 for x in mid]) for p in q) * 1.002 + 1e-4; hf = struct.unpack('<H', struct.pack('<e', rad))[0]; hf += struct.unpack('<e', struct.pack('<H', hf))[0] < rad
            x, y, z = (v + 2048 for v in mid); struct.pack_into('<H', d, h + 16 * c + 2, hf); struct.pack_into('<IH', d, h + 16 * c + 8, x | y << 12, z)
        n = s.u32(fm + 0x138) >> 10; struct.pack_into('<Q', d, g + 0x30, fnv(d[vd:vd + 128 + 8 * n] + d[md:md + ln]) & ~0xFF | d[g + 0x30])      # a mark of its own, so it is never taken for the first watch
    dr = s.dr; x, y, z, rad = s.f(dr + 0x20, 4); s.put(dr + 0x20, x * k, y * k + dy, z * k, rad * k)      # here the 1 m is already added
    for q in (dr + 0x30, dr + 0x40): x, y, z = s.f(q, 3); s.put(q, x * k, y * k + dy, z * k)
    if push:
        v = [(p[0], p[1], p[2] + 1.) for p in now]; c = s.f(dr + 0x20, 3); s.put(dr + 0x2C, s.f(dr + 0x2C, 1)[0] + max(0., max(math.dist(p, c) for p in v) - max(math.dist((p[0], p[1], p[2] + 1.), c) for p in was)) + 1e-6)      # the ball keeps its spare room
        s.put(dr + 0x30, *(min(a, *(p[i] for p in v)) for i, a in enumerate(s.f(dr + 0x30, 3)))); s.put(dr + 0x40, *(max(a, *(p[i] for p in v)) for i, a in enumerate(s.f(dr + 0x40, 3))))
    t = s.at(dr + 0xB0)      # turned boxes: point in the box's own axes = rows * point
    if t is not None:
        for i in range(s.u16(t + 0x48)):
            b = s.at(t + 0x40) + 80 * i; M = s.f(b + 32, 12); u = [sum(M[4 * r + c] * move[c] for c in range(3)) for r in range(3)]
            for q in (b, b + 16): v = s.f(q, 3); s.put(q, *(v[r] * k + u[r] for r in range(3)))
            if push:      # what stood in the box still does
                own = lambda p: [sum(M[4 * r + c] * p[c] for c in range(3)) for r in range(3)]; lo, hi = list(s.f(b, 3)), list(s.f(b + 16, 3)); a, e = lo[:], hi[:]
                for p, q in zip(was, now):
                    if p is q: continue
                    x = own(p)
                    if all(a[r] - 1e-4 <= x[r] <= e[r] + 1e-4 for r in range(3)): x = own(q); lo = [min(lo[r], x[r]) for r in range(3)]; hi = [max(hi[r], x[r]) for r in range(3)]
                s.put(b, *lo); s.put(b + 16, *hi)
    # 2 bones
    for i in range(5):
        s.d[s.bone + 0x50 * i:s.bone + 0x50 * i + 28] = o.d[o.bone + 0x50 * i:o.bone + 0x50 * i + 28]
        for a, b in ((s.inv, o.inv), (s.loc, o.loc)): s.d[a + 64 * i:a + 64 * i + 64] = o.d[b + 64 * i:b + 64 * i + 64]
    s.d[s.sk + 0x68:s.sk + 0x6C] = o.d[o.sk + 0x68:o.sk + 0x6C]
    # 3 name
    struct.pack_into('<I', s.d, s.at(0x20), joaat(name)); a = s.at(dr + 0xA8); e = s.d.index(0, a); n = name.encode() + b'.#dr'
    if s.d[a:e][-4:] != b'.#dr' or len(n) > e - a: raise Unknown('the new name is longer than the old one')
    s.d[a:e] = n + bytes(e - a - len(n)); return bytes(s.d)
