"""scenewrite.py: set attribute values in a parseddata scene file (script.rpf/levels/americas/script/
parseddata_final.rpf/<scene>.zmt), keeping both encodings of a value consistent.

Layout: root = 5 arrays {u32 count, u32 capacity, u64 ref}:
+0x00 attributes (struct 85B4C631, 16 B: u32 member joaat, u32 value joaat, u32 data, u8 kind, u8 1, 2 B pad),
+0x10 (empty), +0x20 vec3 values (AEB623D8), +0x30 strings (u64 name64 each), +0x40 element nodes (01393259).
Kind 5 = string / hash: value = joaat(text), data = index into the string array (that array holds name64(text),
which is what vicerpf's XML shows). Kind 3 = int: value = joaat(decimal text), data = the int. Kind 2 = float:
value = joaat("%f"), data = float bits. Kind 1 = vec3: data = index into the vec3 array.

usage:
  scenewrite.py dump <scene.zmt>
  scenewrite.py <in.zmt> <out.zmt> [--str MEMBER=text]... [--int MEMBER=value]...
    --str: the member must occur exactly once in the file (kind 5); the text is added to the string array
           (appended; an existing equal name64 is reused).
    --int: every attribute of that member (kind 3) gets the value; MEMBER=value@old changes only the ones that
           hold `old` now (ints in decimal or 0x hex).
  scenewrite.py roundtrip <scene.zmt>     (no-op rebuild must be byte-identical)
  scenewrite.py verify <scene.zmt>        (every kind 1 / 2 / 3 value hash = joaat of its data's text; exit 1 if not)

Placement options (applied after --str / --int,
in the order given):
    --place X,Y,Z[,H]  move the whole scene rigidly. Anchor = the vec of the FIRST `position` (01166164) attribute
           (the first stand point of the first browse / keeper point) and the FIRST `heading` (43F5CF44) attribute.
           Every vec3 that is not 0,0,0 is moved: v' = Rz(dH) * (v - anchor) + (X,Y,Z); every heading gets + dH
           (wrapped to -pi..pi). H in RADIANS like the file (dH = H - first heading); without H only a translation.
           Rotation sense assumes headings count counter-clockwise (RAGE habit; not proved from data: check in game).
           Vec3 entries are moved once each, so vecs shared by several attributes stay shared.
    --vec N=x,y,z      set the vec3 of attribute number N (numbers from `dump`); refuses a vec index that another
           attribute also uses.
    --float N=v        set float attribute number N (e.g. a heading).
Value hashes (all 1,012 game scenes, 41,673 attributes, 0 mismatches): kind 1 = joaat("%f,%f,%f"), kind 2 =
joaat("%f"), kind 3 = joaat(decimal signed int). `verify` checks exactly this.
"""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def name64(s):
    """MurmurHash3 x64_128 (seed 0) of the lower-case text, low 64 bits (vicerpf `hash name64`)."""
    data = s.lower().encode(); M = 0xFFFFFFFFFFFFFFFF
    c1, c2 = 0x87c37b91114253d5, 0x4cf5ad432745937f
    rotl = lambda x, r: ((x << r) | (x >> (64 - r))) & M
    def fmix(k):
        k ^= k >> 33; k = (k * 0xff51afd7ed558ccd) & M; k ^= k >> 33
        k = (k * 0xc4ceb9fe1a85ec53) & M; k ^= k >> 33; return k
    h1 = h2 = 0; n = len(data); nb = n // 16
    for i in range(nb):
        k1, k2 = struct.unpack_from('<QQ', data, i * 16)
        k1 = (k1 * c1) & M; k1 = rotl(k1, 31); k1 = (k1 * c2) & M; h1 ^= k1
        h1 = rotl(h1, 27); h1 = (h1 + h2) & M; h1 = (h1 * 5 + 0x52dce729) & M
        k2 = (k2 * c2) & M; k2 = rotl(k2, 33); k2 = (k2 * c1) & M; h2 ^= k2
        h2 = rotl(h2, 31); h2 = (h2 + h1) & M; h2 = (h2 * 5 + 0x38495ab5) & M
    tail = data[nb * 16:]; k1 = k2 = 0
    for i in range(len(tail) - 1, -1, -1):
        if i >= 8: k2 ^= tail[i] << ((i - 8) * 8)
        else: k1 ^= tail[i] << (i * 8)
    if len(tail) > 8:
        k2 = (k2 * c2) & M; k2 = rotl(k2, 33); k2 = (k2 * c1) & M; h2 ^= k2
    if len(tail) > 0:
        k1 = (k1 * c1) & M; k1 = rotl(k1, 31); k1 = (k1 * c2) & M; h1 ^= k1
    h1 ^= n; h2 ^= n
    h1 = (h1 + h2) & M; h2 = (h2 + h1) & M
    h1 = fmix(h1); h2 = fmix(h2)
    h1 = (h1 + h2) & M
    return h1


ROOT_TYPE = 0xDE396FE2


class Scene:
    def __init__(s, data):
        p = s.p = Psin(data)
        bi, off = p.ref(p.root_ref)
        assert p.blocks[bi][0] == ROOT_TYPE and off == 0, 'not a parseddata scene root'
        s.rb = p.bdata[bi]
        s.arr = []
        for k in range(5):
            cnt, cap, ref = struct.unpack_from('<IIQ', s.rb, 16 * k)
            s.arr.append((cnt, cap, None if p.ref(ref) is None else p.ref(ref)[0]))
        s.ab = s.arr[0][2]; s.sb = s.arr[3][2]
        assert p.blocks[s.ab][0] == 0x85B4C631 and len(p.bdata[s.ab]) == 16 * s.arr[0][0]
        assert len(p.bdata[s.sb]) == 8 * s.arr[3][0]

    def attrs(s):
        b = s.p.bdata[s.ab]
        return [(i,) + struct.unpack_from('<IIIBB', b, 16 * i) for i in range(len(b) // 16)]

    def strings(s):
        b = s.p.bdata[s.sb]
        return [struct.unpack_from('<Q', b, 8 * i)[0] for i in range(len(b) // 8)]

    def set_attr(s, i, value, data):
        struct.pack_into('<II', s.p.bdata[s.ab], 16 * i + 4, value, data)

    def add_string(s, text):
        h = name64(text)
        st = s.strings()
        if h in st: return st.index(h)
        s.p.bdata[s.sb] += struct.pack('<Q', h)
        n = len(st) + 1
        struct.pack_into('<II', s.rb, 16 * 3, n, n)   # count = capacity (rules.py R: count == capacity)
        return n - 1

    # ---- vec3 / float values (kind 1 / kind 2) ----
    def vecs(s):
        vb = s.arr[2][2]
        if vb is None: return []
        b = s.p.bdata[vb]
        return [struct.unpack_from('<fff', b, 12 * i) for i in range(len(b) // 12)]

    def set_vec(s, idx, xyz):
        struct.pack_into('<fff', s.p.bdata[s.arr[2][2]], 12 * idx, *xyz)
        x, y, z = struct.unpack_from('<fff', s.p.bdata[s.arr[2][2]], 12 * idx)   # as stored (float32)
        h = joaat('%f,%f,%f' % (x, y, z))
        for i, m, v, d, kind, fl in s.attrs():
            if kind == 1 and d == idx: s.set_attr(i, h, d)

    def set_float(s, i, val):
        bits = struct.unpack('<I', struct.pack('<f', val))[0]
        s.set_attr(i, joaat('%f' % struct.unpack('<f', struct.pack('<I', bits))[0]), bits)

    def place(s, X, Y, Z, H=None):
        import math
        at = s.attrs()
        pos = [x for x in at if x[1] == 0x01166164 and x[4] == 1]
        hdg = [x for x in at if x[1] == 0x43F5CF44 and x[4] == 2]
        assert pos, 'no position attribute to anchor on'
        ax, ay, az = s.vecs()[pos[0][3]]
        h0 = struct.unpack('<f', struct.pack('<I', hdg[0][3]))[0] if hdg else 0.0
        dh = 0.0 if H is None else H - h0
        c, sn = math.cos(dh), math.sin(dh)
        used = sorted({x[3] for x in at if x[4] == 1})
        vv = s.vecs()
        for idx in used:
            x, y, z = vv[idx]
            if x == 0 and y == 0 and z == 0: continue
            dx, dy = x - ax, y - ay
            s.set_vec(idx, (X + c * dx - sn * dy, Y + sn * dx + c * dy, Z + (z - az)))
        if dh:
            for x in hdg:
                h = struct.unpack('<f', struct.pack('<I', x[3]))[0] + dh
                h = (h + math.pi) % (2 * math.pi) - math.pi
                s.set_float(x[0], h)
        return (ax, ay, az, h0, dh, len(used))

    # ---- new points: the scene as a tree, written back in the order the game's own writer uses ----
    def tree(s):
        """[name, [(member, value, kind, data, tail)], [children]] of the first node; data of a vec3 / text = the value itself"""
        A, S, V = s.attrs(), s.strings(), s.vecs(); b, ab = s.p.bdata[s.arr[4][2]], s.p.bdata[s.ab]
        def mk(i):
            name, _, child, _, _, first, n, _ = struct.unpack_from('<IHHHHHBB', b, 16 * i); at, kids = [], []
            for k in range(first, first + n) if n else ():
                _, m, v, d, kind, _ = A[k]
                at.append((m, v, kind, struct.pack('<fff', *V[d]) if kind == 1 else S[d] if kind == 5 else d, bytes(ab[16 * k + 13:16 * k + 16])))
            while child != 65535: kids.append(mk(child)); child = struct.unpack_from('<H', b, 16 * child + 8)[0]
            return [name, at, kids]
        return mk(0)

    def set_tree(s, root):
        ids, order, vec, st, at, rec = {}, [], {}, {}, bytearray(), {}
        def num(x):
            if x is None: return 65535
            if id(x) not in ids: ids[id(x)] = len(ids); order.append(x)
            return ids[id(x)]
        def emit(x, par, nx, pv):
            i = num(x); first = len(at) // 16 if par is not None else 65535
            for m, v, kind, d, tail in x[1]:
                if kind == 1: d = vec.setdefault(d, len(vec))
                elif kind == 5: d = st.setdefault(d, len(st))
                at.extend(struct.pack('<IIIB', m, v, d, kind) + tail)
            ch = num(x[2][0]) if x[2] else 65535
            rec[i] = struct.pack('<IHHHHHBB', x[0], num(par), ch, num(nx), num(pv), first, len(x[1]), 1)
        emit(root, None, None, None); stack = [root]
        while stack:
            p = stack.pop(); k = p[2]
            for q, c in enumerate(k): emit(c, p, k[q + 1] if q + 1 < len(k) else None, k[q - 1] if q else None)
            stack.extend(k)
        new = bytes(at), b''.join(vec), b''.join(struct.pack('<Q', h) for h in st), b''.join(rec[i] for i in range(len(rec)))
        for k, b, z in zip((0, 2, 3, 4), new, (16, 12, 8, 16)):
            s.p.bdata[s.arr[k][2]] = bytearray(b); struct.pack_into('<II', s.rb, 16 * k, len(b) // z, len(b) // z)

    def verify(s):
        vv = s.vecs(); bad = []
        for i, m, v, d, kind, fl in s.attrs():
            if kind == 1: t = '%f,%f,%f' % vv[d]
            elif kind == 2: t = '%f' % struct.unpack('<f', struct.pack('<I', d))[0]
            elif kind == 3: t = str(struct.unpack('<i', struct.pack('<I', d))[0])
            else: continue
            if joaat(t) != v: bad.append((i, t))
        return bad


def main(a):
    if a[0] == 'dump':
        sc = Scene(open(a[1], 'rb').read()); st = sc.strings()
        for i, m, v, d, kind, fl in sc.attrs():
            extra = f' str[{d}]=name64 {st[d]:016X}' if kind == 5 else ''
            print(f'{i:3d} {m:08X} kind {kind} value {v:08X} data {d:08X}{extra}')
        print('strings:', len(st), 'arrays:', sc.arr)
        return
    if a[0] == 'roundtrip':
        d = open(a[1], 'rb').read(); out = Scene(d).p.build()
        print('roundtrip', 'IDENTICAL' if out == d else 'DIFFERENT'); return 0 if out == d else 1
    if a[0] == 'verify':
        bad = Scene(open(a[1], 'rb').read()).verify()
        print('verify', 'OK' if not bad else f'{len(bad)} value hashes wrong: {bad[:5]}'); return 1 if bad else 0
    src, dst = a[0], a[1]
    sc = Scene(open(src, 'rb').read())
    it = iter(a[2:])
    for opt in it:
        arg = next(it)
        if opt == '--place':
            v = [float(x) for x in arg.split(',')]
            r = sc.place(*v)
            print(f'placed: anchor {r[0]:.3f},{r[1]:.3f},{r[2]:.3f} heading {r[3]:.3f} -> {arg} (turn {r[4]:+.4f} rad, '
                  f'{r[5]} vec3 entries)')
            continue
        if opt in ('--vec', '--float'):
            n, val = arg.split('=', 1); n = int(n)
            at = sc.attrs()[n]
            if opt == '--vec':
                assert at[4] == 1, f'attr {n} is not a vec3'
                assert sum(1 for x in sc.attrs() if x[4] == 1 and x[3] == at[3]) == 1, f'vec {at[3]} is shared'
                sc.set_vec(at[3], tuple(float(x) for x in val.split(',')))
            else:
                assert at[4] == 2, f'attr {n} is not a float'
                sc.set_float(n, float(val))
            print(f'attr {n} ({at[1]:08X}) = {val}')
            continue
        mem, val = arg.split('=', 1)
        m = int(mem, 16)
        hits = [x for x in sc.attrs() if x[1] == m]
        if opt == '--str':
            assert len(hits) == 1 and hits[0][4] == 5, f'{mem}: {len(hits)} attrs / not a string'
            idx = sc.add_string(val)
            sc.set_attr(hits[0][0], joaat(val), idx)
            print(f'{mem} = "{val}" joaat {joaat(val):08X} name64 {name64(val):016X} string index {idx} (attr {hits[0][0]})')
        elif opt == '--int':
            assert hits and all(x[4] == 3 for x in hits), f'{mem}: no int attrs'
            if '@' in val:
                val, old = val.split('@'); old = int(old, 0) & 0xFFFFFFFF
                hits = [x for x in hits if x[3] == old]
                assert hits, f'{mem}: no attr holds {old:#x}'
            v = int(val, 0)
            for x in hits:
                sc.set_attr(x[0], joaat(str(v)), v & 0xFFFFFFFF)
            print(f'{mem} = {v} in {len(hits)} attrs (joaat("{v}") = {joaat(str(v)):08X})')
        else:
            raise SystemExit('unknown option ' + opt)
    out = sc.p.build()
    open(dst, 'wb').write(out)
    print('wrote', dst, len(out), 'bytes')


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1:]) or 0)
