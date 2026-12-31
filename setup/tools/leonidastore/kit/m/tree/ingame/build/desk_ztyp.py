"""Leonida Outfitters: our own letters behind the desk, in our branch only. Changes the player's own copy of the interior's
definition (.ztyp, decoded). Standard library only; nothing of the game in here, only names.

The shop interior int_clt_1_gfa is shared by four branches. Its always-on list keeps every entry and every number (the rooms
name entries by number); the model int_clt_1_branding in it loses its letters (sign_model.py). The letters come back as two new
models, each a new entry at the END of a prop group, with the place, turn and flags of int_clt_1_branding:
  TT, the player's own old letters -> the groups of the three other branches
  LO, ours                         -> the group of our branch (6EDFF370)
Way of writing: an array that grows moves to the end of its block, the grown block to the end of the file (as VISE's
map_types.py, MIT, and vicerpf do). An unknown file is refused (Unknown): the caller then leaves the letters out."""
import hashlib, math, struct
BASE = 0x50000000
class Unknown(Exception): pass
SHA, SIZE = 'd1748263beb78c0047bf1a2bc41a2fb01c57ad3d47d382e245640d852e6e5247', 371408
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

OLD, TT, LO = 'int_clt_1_branding', 'ws_clt_1_desk_old', 'ws_clt_1_desk_lo'
GROUPS = {0x2C620FB9: TT, 0x0C10216F: TT, 0xE0287C95: TT, 0x6EDFF370: LO}      # sb_17, nm_02, nb_lel_02; ours sb_39
# structures and fields by the game's own hashes; offsets are read from the file's own description
ARCH, INTERIOR, GROUP, ENTITY = 0x82D6FC83, 0x10506455, 0xD6A799F9, 0xCE501483
KEY, ASSET, NAME, ARCHES, LIST, ROOMS_OF, GROUPS_OF, GUID, IDF, POS, MODEL = 0x8BFB6095, 0x99D56B7B, joaat('name'), 0x018A3B1B, 0xCCAB9307, 0xDDFC2211, 0x45BCB930, 0x9A7B6E6D, 0x1B60404D, 0xC8A7B90A, 0xA023A02C
SAME = (0x66D9CB52, 0xD3C717FC, 0x9A77C7C5)      # further places of an archetype that hold its name

class File:
    def __init__(s, d):
        s.d = bytearray(d)
        if s.d[0x10:0x14] != b'0DRP': raise Unknown('not a definition file')
        ns, _, nr = struct.unpack_from('<3H', s.d, 0x48); sp, s.table = s.u64(0x28) - BASE, s.u64(0x38) - BASE; s.st, s.room = {}, {}
        for i in range(ns):
            o = sp + 32 * i; at, size, _, n = struct.unpack_from('<QIHH', s.d, o + 16); at -= BASE; f = {}
            for k in range(n):
                nm, off = struct.unpack_from('<Ii', s.d, at + 16 * k)
                if nm != 0x100: f[nm] = off
            s.st[s.u32(o)] = (size, f)
        s.bl = [[a, n, p - BASE] for a, n, p in (struct.unpack_from('<IIQ', s.d, s.table + 16 * i) for i in range(nr))]      # type, length, place
    def u16(s, o): return struct.unpack_from('<H', s.d, o)[0]
    def u32(s, o): return struct.unpack_from('<I', s.d, o)[0]
    def u64(s, o): return struct.unpack_from('<Q', s.d, o)[0]
    def at(s, ref):
        b, off = ref & 0xFFFFF, ref >> 20 & (1 << 36) - 1; t, n, p = s.bl[b - 1]
        if not b or off >= n: raise Unknown('a reference outside its block')
        return p + off
    def kind(s, ref): return s.bl[(ref & 0xFFFFF) - 1][0]
    def f(s, st, name): return s.st[st][1][name]
    def grow(s, b, extra):
        """block b, with `extra` behind its last byte, at the end of the file -> reference to the start of extra"""
        t, n, p = s.bl[b - 1]; m = n + len(extra)
        if s.room.get(b, 0) < m:      # to the end of the file, with room for the next ones
            old = bytes(s.d[p:p + n]); s.d += bytes(-len(s.d) % 16); p = len(s.d); s.room[b] = m + 4096 + (-m % 16); s.d += old + bytes(s.room[b] - n)
        s.d[p + n:p + m] = extra; s.bl[b - 1] = [t, m, p]; struct.pack_into('<IIQ', s.d, s.table + 16 * (b - 1), t, m, BASE + p); return b | n << 20
    def refs(s, arr):
        r, n = s.u64(arr), s.u16(arr + 8); o = s.at(r) if n else 0; return [s.u64(o + 8 * i) for i in range(n)]
    def push(s, find, items, size):
        """array at find() (asked again after the move, its own block may be the one that moved) gets items (bytes) at its end"""
        arr = find(); r, n = s.u64(arr), s.u16(arr + 8); o = s.at(r); keep = bytes(s.d[o:o + n * size]); new = s.grow(r & 0xFFFFF, keep + b''.join(items))
        arr = find(); struct.pack_into('<QHH', s.d, arr, new, n + len(items), n + len(items))

BOX, BOX2, MID, BALL = 0xD9EF8236, 0xE78AA618, 0xD61872FF, 0x82E8C5DE      # of an archetype: least and greatest corner, middle and radius of its ball
def rebuild(src, check=True, more=None, grow=None):
    if check and (len(src) != SIZE or hashlib.sha256(src).hexdigest() != SHA): raise Unknown('not the interior the letters were made for')
    z = File(src); root = z.u64(0x20); top = lambda: z.at(root) + z.f(0xD98BB561, ARCHES)
    arch = [r for r in z.refs(top()) if z.kind(r) == ARCH and z.u32(z.at(r) + z.f(ARCH, NAME)) == joaat(OLD)]; inside = [r for r in z.refs(top()) if z.kind(r) == INTERIOR]
    if len(arch) != 1 or len(inside) != 1: raise Unknown('the models of the interior are not as expected')
    a, h = z.at(arch[0]), name64(OLD); asz, esz = z.st[ARCH][0], z.st[ENTITY][0]
    if z.u64(a + z.f(ARCH, KEY)) != h or z.u64(a + z.f(ARCH, ASSET)) != h or any(z.u32(a + z.f(ARCH, k)) != joaat(OLD) for k in SAME): raise Unknown('names')
    # two archetypes: copies of the old model's, under the new names
    item = bytes(z.d[a:a + asz]); new = []
    for n in (TT, LO):
        b = bytearray(item)
        for k in (KEY, ASSET): struct.pack_into('<Q', b, z.f(ARCH, k), name64(n))
        for k in (NAME, *SAME): struct.pack_into('<I', b, z.f(ARCH, k), joaat(n))
        struct.pack_into('<Q', b, z.f(ARCH, GUID), name64('ws guid ' + n)); struct.pack_into('<Q', b, z.f(ARCH, IDF), name64('ws id ' + n))
        if grow and n == LO:      # our model is larger than the old one: the same box as in the model
            lo, hi = grow; struct.pack_into('<3f', b, z.f(ARCH, BOX), *lo); struct.pack_into('<3f', b, z.f(ARCH, BOX2), *hi); struct.pack_into('<3f', b, z.f(ARCH, MID), *((a + c) / 2 for a, c in zip(lo, hi))); struct.pack_into('<f', b, z.f(ARCH, BALL), math.dist(lo, hi) / 2)
        new.append(bytes(b))
    base = z.grow(arch[0] & 0xFFFFF, b''.join(new)); z.push(top, [struct.pack('<Q', base + (asz * i << 20)) for i in range(2)], 8)
    # one entry more in each branch's group
    sets = lambda: z.at(inside[0]) + z.f(INTERIOR, GROUPS_OF); ents = z.refs(z.at(inside[0]) + z.f(INTERIOR, LIST)); old = [r for r in ents if z.u32(z.at(r) + z.f(ENTITY, MODEL)) == joaat(OLD)]
    if len(old) != 1: raise Unknown('the letters stand more than once')
    item = bytes(z.d[z.at(old[0]):z.at(old[0]) + esz]); n = z.u16(sets() + 8); gsz = z.st[GROUP][0]; first = z.u64(sets())
    if z.kind(first) != GROUP: raise Unknown('the groups are not as expected')
    names = [z.u32(z.at(first) + gsz * i + z.f(GROUP, NAME)) for i in range(n)]
    if sorted(x for x in names if x in GROUPS) != sorted(GROUPS) or set(names[-len(GROUPS):]) != set(GROUPS): raise Unknown('the groups of the branches are not the last ones')
    for i, g in enumerate(names):
        if g not in GROUPS: continue
        b = bytearray(item); struct.pack_into('<Q', b, z.f(ENTITY, IDF), name64(f'ws id {GROUPS[g]} {g:08x}')); struct.pack_into('<Q', b, z.f(ENTITY, POS), name64(GROUPS[g])); struct.pack_into('<I', b, z.f(ENTITY, MODEL), joaat(GROUPS[g]))
        G = lambda f: z.at(first) + gsz * i + z.f(GROUP, f); r = z.grow(old[0] & 0xFFFFF, bytes(b))
        rooms = z.at(z.u64(G(ROOMS_OF))); room = z.d[rooms:rooms + 4 * z.u16(G(ROOMS_OF) + 8)]
        if len(room) != 4 * z.u16(G(LIST) + 8) or room != room[:4] * (len(room) // 4): raise Unknown('rooms of a group')
        z.push(lambda: G(LIST), [struct.pack('<Q', r)], 8); z.push(lambda: G(ROOMS_OF), [bytes(room[:4])], 4)
    if more: more(z, inside[0])      # store_ztyp.py: the goods and the furniture
    # the game loads size & ~0xFFFF bytes and the rest as two separate memory blocks: nothing may lie across that cut, so the
    # file ends on a full 64 KiB step (one memory block, as 663 of the game's own definitions do)
    z.d += bytes(-len(z.d) % 0x10000); return bytes(z.d)
