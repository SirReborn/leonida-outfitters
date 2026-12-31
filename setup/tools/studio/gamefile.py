"""Leonida Outfitters, studio room: reading and writing the game's resource files (.ztyp, .zmap, .zmt) by the description that
each file carries of itself, the two hashes of the game, and the table of contents of an archive written in clear.
Standard library only. The reader follows vicerpf's src/pso/resource.rs (MIT)."""
import struct
BASE = 0x50000000; MASK = (1 << 36) - 1
class Stop(Exception):
    """the one-line reason why the room is not built"""
def need(ok, why):
    if not ok: raise Stop(why)

def joaat(s):
    h = 0
    for c in s.lower().encode(): h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; return (h + (h << 15)) & 0xFFFFFFFF
def name64(s):
    M = (1 << 64) - 1; d = s.lower().encode(); c1, c2 = 0x87C37B91114253D5, 0x4CF5AD432745937F; h1 = h2 = 0; n = len(d) // 16
    rot = lambda x, r: (x << r | x >> 64 - r) & M
    def mix(k): k ^= k >> 33; k = k * 0xFF51AFD7ED558CCD & M; k ^= k >> 33; k = k * 0xC4CEB9FE1A85EC53 & M; return k ^ k >> 33
    for i in range(n):
        k1, k2 = struct.unpack_from('<QQ', d, 16 * i)
        h1 ^= rot(k1 * c1 & M, 31) * c2 & M; h1 = (rot(h1, 27) + h2) * 5 + 0x52DCE729 & M; h2 ^= rot(k2 * c2 & M, 33) * c1 & M; h2 = (rot(h2, 31) + h1) * 5 + 0x38495AB5 & M
    t = d[16 * n:]; k1, k2 = int.from_bytes(t[:8], 'little'), int.from_bytes(t[8:], 'little')
    h2 ^= rot(k2 * c2 & M, 33) * c1 & M; h1 ^= rot(k1 * c1 & M, 31) * c2 & M; h1 ^= len(d); h2 ^= len(d); h1 = h1 + h2 & M; h2 = h2 + h1 & M
    h1, h2 = mix(h1), mix(h2); return h1 + h2 & M

class Pso:
    """structs: hash -> (size, [(member, offset, type, ref, extra)]); blocks: [(type, place, length)], block n = blocks[n - 1]"""
    def __init__(s, d, virt):
        need(d[0x10:0x14] == b'0DRP', 'a game file is not of the expected kind'); s.d, s.virt = d, virt
        ns, _, nr = struct.unpack_from('<HHH', d, 0x48); sp, _, rp = struct.unpack_from('<QQQ', d, 0x28); s.blocks, s.structs = [], {}
        for i in range(nr):
            t, n, p = struct.unpack_from('<IIQ', d, rp - BASE + 16 * i); s.blocks.append((t, s.ptr(p) if n else 0, n))
        for i in range(ns):
            o = sp - BASE + 32 * i; name, = struct.unpack_from('<I', d, o); mp, size, _, cnt = struct.unpack_from('<QIHH', d, o + 16); m = []
            for k in range(cnt): nm, off, ty, _, ref, extra = struct.unpack_from('<IIBBHI', d, mp - BASE + 16 * k); m.append((nm, off, ty, ref, extra))
            s.structs[name] = (size, m)
    def ptr(s, p):
        if BASE <= p < 0x60000000: return p - BASE
        if 0x60000000 <= p < 0x70000000: return p - 0x60000000 + s.virt
        raise Stop('a pointer in a game file is not as expected')
    def ref(s, r):
        if r & ((1 << 56) - 1) == 0: return None
        t, at, n = s.blocks[(r & 0xFFFFF) - 1]; return t, at + (r >> 20 & MASK)
class Src:
    """a stock definition to copy structures from"""
    def __init__(s, d, name): s.d, s.name = d, name; s.p = Pso(d, len(d)); s.sch = s.p.structs
class Edit:
    """a file changed in place; its length and its blocks stay"""
    def __init__(s, d, virt=None): s.d = bytearray(d); s.p = Pso(bytes(d), virt or len(d))
    def u(s, f, o): return struct.unpack_from('<' + f, s.d, o)[0]
    def put(s, f, o, *v): struct.pack_into('<' + f, s.d, o, *v)
    def at(s, ref): return s.p.ref(ref)[1]
    def f(s, st, m):
        m = m if isinstance(m, int) else joaat(m)
        for nm, off, *_ in s.p.structs[st][1]:
            if nm == m: return off
        raise Stop('a member is missing in a game file')
    def arr(s, o): n = s.u('H', o + 8); return (s.at(s.u('Q', o)), n) if n else (None, 0)
    def refs(s, o): a, n = s.arr(o); return [s.u('Q', a + 8 * i) for i in range(n)]
    def cut(s, o, n): s.put('HH', o + 8, n, n) if n else s.put('QII', o, 0, 0, 0)

# sizes of the plain types
PRIM = {1: 1, 16: 1, 17: 1, 18: 2, 19: 2, 20: 4, 21: 4, 22: 8, 23: 8, 32: 2, 33: 4, 48: 8, 49: 12, 50: 12, 51: 16, 52: 16, 53: 48, 54: 64, 74: 4, 75: 4, 96: 1, 97: 2, 98: 4, 7: 8, 79: 8, 8: 8, 101: 32}
class Out:
    """a new data area: one growing block per type; references are (type, offset) until layout() numbers the blocks"""
    def __init__(s, sch): s.sch = sch; s.b = {}; s.fix = []; s.memo = {}
    def size(s, t): return s.sch[t][0] if t in s.sch else PRIM.get(t)
    def alloc(s, t, data):
        b = s.b.setdefault(t, bytearray())
        if t not in s.sch: b.extend(bytes(-len(b) % 16))
        at = len(b); b.extend(data); return at
    def put_ref(s, t, at, o, ty, off, top=0): s.fix.append((t, at + o, ty, off, top))
def slots(sch, t, base=0):
    """(offset, kind, member) of every reference in a structure, those of structs inside it too"""
    r = []; mem = sch[t][1]
    for nm, off, ty, rf, ex in mem:
        if nm == 0x100: continue
        if ty == 5: r += slots(sch, ex, base + off)
        elif ty in (7, 82, 92, 113): r.append((base + off, ty, nm))
        elif ty == 80:
            el = mem[rf]
            if el[2] == 5: r += [y for k in range(ex) for y in slots(sch, el[4], base + off + k * sch[el[4]][0])]
            else: need(el[2] not in (7, 82, 92, 113), 'a structure of a game file is not known')
    return r
def copy(out, src, ref, count=1):
    """a structure of a stock file with everything it points to -> (type, offset in out)"""
    t, at = src.p.ref(ref); key = (src.name, t, at, count)
    if key in out.memo: return out.memo[key]
    n = out.size(t); need(n is not None and (t not in src.sch or src.sch[t][0] == n), 'a structure of a game file is not known')
    raw = src.d[at:at + n * count]; o = out.alloc(t, raw); out.memo[key] = (t, o)
    if t == 7: S = [(0, 7, 0)]
    elif t in src.sch: S = slots(src.sch, t)
    else: S = []
    for k in range(count):
        for off, kind, _ in S:
            p = k * n + off; fo = p if kind in (7, 82) else p + 8
            if kind == 7: q, c = struct.unpack_from('<Q', raw, p)[0], 1
            elif kind == 82: q, c = struct.unpack_from('<QH', raw, p)
            elif kind == 92: c, _, q = struct.unpack_from('<IIQ', raw, p)
            else: q, c = struct.unpack_from('<QH', raw, p + 8)
            if q & ((1 << 56) - 1) == 0: continue
            if c == 0: struct.pack_into('<Q', out.b[t], o + fo, 0); continue
            tt, oo = copy(out, src, q, c); out.put_ref(t, o, fo, tt, oo, q >> 56)
    return t, o

class Toc:
    """rows of an archive's table in clear: [{column: (place in the file, size)}]; names: (place, how many) of the list of picture names"""
    def __init__(s, d):
        s.d = d; end, = struct.unpack_from('<I', d, 8); na, = struct.unpack_from('<H', d, 0x1A); nb, = struct.unpack_from('<I', d, 0x1C); nc, nt, ne = struct.unpack_from('<HHI', d, 0x20); iw = d[0x2C]
        s.chunks = [struct.unpack_from('<H', d, 0x40 + 8 * i)[0] for i in range(na)]; need(1 not in s.chunks and d[0x2E] >> 1 == 0, 'the table of a new archive is not in clear')
        b = 0x40 + (na * 8 + 15) // 16 * 16; s.names = next(((b + o + 8, *struct.unpack_from('<I', d, b + o)) for t, _, o in (struct.unpack_from('<HHI', d, 0x40 + 8 * i) for i in range(na)) if t == 4), None); c = (b + nb + 15) // 16 * 16; cols = [struct.unpack_from('<QIIHHI', d, c + 24 * i) for i in range(nc)]; D = c + 24 * nc; m = nc - nt; E = (D + iw * ne * m + 7) // 8 * 8; T = (end + iw * ne * nt + 7) // 8 * 8; s.rows = []
        for e in range(ne):
            r = {}
            for k, (h, _, o, st, _, _) in enumerate(cols):
                at, base = (D + iw * (e * m + k), E) if k < m else (end + iw * (e * nt + k - m), T); ix = int.from_bytes(d[at:at + iw], 'little')
                if ix != (1 << 8 * iw) - 1: r[h] = (base + o + st * ix, st)
            s.rows.append(r)
