"""Leonida Outfitters: turns a bag that people in the game carry (a world object, .zdr/.zft decoded) into a piece of
clothing (.zdd), out of the player's own copy of the game. Standard library only. The recipe (bags.json) holds our
numbers only: which copy of each triangle stays, which point falls onto which neighbour in the far levels, where the bag
sits on the body, how its shoulder straps are laid and what they ride on. The shell is a clothing bag of the game: its
structures stay, its points, triangles, pictures and name are replaced. A file with another hash is refused (Unknown):
the caller leaves that bag out and keeps the rest.
Layout: vicerpf docs/FORMAT.md "Models"; writing as sign_model.py (seen working in game)."""
import base64, hashlib, json, math, struct, sys, zlib
SYS, GFX, STEP = 0x50000000, 0x60000000, 0x10000
class Unknown(Exception): pass
def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]
def u64(d, o): return struct.unpack_from('<Q', d, o)[0]
def joaat(s):
    x = 0
    for c in s.lower().encode(): x = (x + c) & 0xFFFFFFFF; x = (x + (x << 10)) & 0xFFFFFFFF; x ^= x >> 6
    x = (x + (x << 3)) & 0xFFFFFFFF; x ^= x >> 11; return (x + (x << 15)) & 0xFFFFFFFF
def fnv(b):
    h = 0xCBF29CE484222325
    for i in range(0, len(b) - 7, 8): h = (h ^ int.from_bytes(b[i:i + 8], 'little')) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h
def norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-12 else (0., 0., 1.)
def turn(v, m): return tuple(v[0] * m[k] + v[1] * m[3 + k] + v[2] * m[6 + k] for k in range(3))      # row vector x 3x3
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

# ---- the packed directions of a point ----
def unoct(a, b, top):
    x, y = a / top * 2 - 1, b / top * 2 - 1; z = 1 - abs(x) - abs(y)
    if z < 0: x, y = x - math.copysign(-z, x), y - math.copysign(-z, y)      # looks down: folded back toward the middle, as in every model of the game
    return norm((x, y, z))
def duff(n):
    g = math.copysign(1., n[2]); k = -1 / (g + n[2]); return (1 + g * n[0] * n[0] * k, g * n[0] * n[1] * k, -g * n[0]), (n[0] * n[1] * k, g + n[1] * n[1] * k, -n[1])
def normal(w): return unoct(w & 1023, w >> 10 & 1023, 1023.) if w >> 31 else unoct(w & 255, w >> 8 & 255, 255.)
def enc_normal(n, t, hand):
    s = abs(n[0]) + abs(n[1]) + abs(n[2]); x, y = n[0] / s, n[1] / s
    if n[2] < 0: x, y = math.copysign(1 - abs(y), x), math.copysign(1 - abs(x), y)
    a, b = (min(1023, max(0, round((q + 1) / 2 * 1023))) for q in (x, y)); e1, e2 = duff(unoct(a, b, 1023.))
    r = round(-math.atan2(dot(t, e2), dot(t, e1)) / (2 * math.pi) * 1024) & 1023
    return 1 << 31 | hand << 30 | r << 20 | b << 10 | a
def unit10(w): return tuple((w >> 10 * k & 1023) / 1023 * 2 - 1 for k in range(3))
def enc10(v, top): return top << 30 | sum(min(1023, max(0, round((v[k] + 1) / 2 * 1023))) << 10 * k for k in range(3))

# ---- the world object ----
class Prop:
    def __init__(s, src, r):
        if len(src) != r['size'] or hashlib.sha256(src).hexdigest() != r['sha256']: raise Unknown('not the bag the numbers were made for')
        v = r['virtual']; S, G = src[:v], src[v:]; at = r['geometry']; p = lambda o: u64(S, o) - SYS      # place of the first level's only part
        vb = p(at + 8); f = p(vb + 0x40); vd = u64(S, vb + 0x18) - GFX; ib = u64(S, p(p(at + 0x40)) + 0x18) - GFX; s.n = u32(S, f + 0x138) >> 10
        s.slots = {k: (S[f + 0xD0 + k], S[f + 0x104 + k]) for k in range(52) if S[f + 0xD0 + k]}; s.codes = {}
        off = {k: u32(S, f + 4 * k) for k in s.slots}; back = {o: k for k, o in off.items()}
        for i in range(23):
            w = u32(G, vd + 4 * i)
            if w: s.codes[back[w >> 8 << 1]] = w & 255
        s.st = {k: [G[vd + off[k] + i * z:vd + off[k] + i * z + z] for i in range(s.n)] for k, (z, _) in s.slots.items()}
        lo, ax, sc = struct.unpack_from('<3f', G, vd + 0x60), u32(G, vd + 0x6C), struct.unpack_from('<3f', G, vd + 0x70); o = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[ax]; s.pos = []
        for b in s.st[0]:
            w, = struct.unpack('<Q', b); q = (w >> 8 & 0xFFFFFF, (w >> 32 & 0xFFFF) << 8 | w & 255, w >> 48); e = [0.] * 3
            for k in range(3): e[o[k]] = q[k] * sc[k] + lo[k]
            s.pos.append(tuple(e))
        nc, nt, nr = u32(G, ib) & 0xFFFF, u32(G, ib + 4), u32(G, ib + 8); h = ib + 12; t = h + 16 * nc; e = t + 4 * nt; wide = nr > 0xFFFF
        fr = ft = 0; first = []; ft0 = []; a = b = -1      # both running numbers are 16 bits and wrap in a large part
        for c in range(nc):
            x, y = u16(G, h + 16 * c + 4), u16(G, h + 16 * c + 6)
            if x < a: fr += 65536
            if y < b: ft += 65536
            a, b = x, y; first.append(fr + x); ft0.append(ft + y)
        ft0.append(nt); s.tris = []
        for c in range(nc):
            for i in range(ft0[c], ft0[c + 1]):
                w = u32(G, t + 4 * i); s.tris.append(tuple(u16(G, e + 2 * (first[c] + (w >> k & 127))) for k in (0, 7, 14)))
        if len(s.tris) != r['triangles'] or max(map(max, s.tris)) + 1 != s.n: raise Unknown('triangles read differently')

def numbers(t, n): d = zlib.decompress(base64.b64decode(t)); return struct.unpack('<%dH' % n if n else '<%dH' % (len(d) // 2), d)
def levels(prop, r):
    """triangle lists of the four levels, in point numbers of the prop"""
    bits = zlib.decompress(base64.b64decode(r['keep'])); T = [t for i, t in enumerate(prop.tris) if bits[i >> 3] >> (i & 7) & 1]; q = numbers(r['fall'], 0); m = list(range(prop.n)); out = []; at = 0
    for cut in r['cuts']:
        for i in range(at, cut): m[q[2 * i]] = q[2 * i + 1]
        at = cut
        def root(x):
            while m[x] != x: x = m[x]
            return x
        L = []
        for t in T:
            t = tuple(root(x) for x in t); w = {prop.pos[x] for x in t}
            if len(w) == 3: L.append(t)
        out.append(L)
    return out

def placed(prop, r, b, ride):
    """every point on the body: place, turning (3x3 by rows, bag turning and strap turning together), bones"""
    if 'parts' in r: return hung(prop, r, b, ride)
    M = b['place']; SB = set(r['strap_bones']); K = len(b.get('L') or b.get('R') or ()); out = []
    for i in range(prop.n):
        p = prop.pos[i]; q = turn(p, M); q = (q[0] + M[9], q[1] + M[10], q[2] + M[11]); j = prop.st[20][i] + prop.st[21][i]; w = prop.st[16][i] + prop.st[17][i]; tot = sum(w)
        s = sum(w[k] for k in range(8) if j[k] in SB) / tot; R = M[:9]; bw = {b['stiff']: 1.}; sd = 'L' if q[0] > 0 else 'R'; ln = b.get(sd)
        if s > 0 and ln:
            best = 1e9; at = 0.
            for k in range(K - 1):
                A, B = ln[k][:3], ln[k + 1][:3]; e = (B[0] - A[0], B[1] - A[1], B[2] - A[2]); d = (q[0] - A[0], q[1] - A[1], q[2] - A[2]); u = min(1., max(0., dot(d, e) / dot(e, e))); d = tuple(d[c] - u * e[c] for c in range(3)); x = dot(d, d)
                if x < best: best, at = x, k + u
            k = min(int(at), K - 2); u = at - k; e = min(1., max(0., min(at, K - 1 - at) / 2.)); e = e * e * (3 - 2 * e) * s; X = []
            for c in (k, k + 1): l = ln[c]; y = turn((q[0] - l[0], q[1] - l[1], q[2] - l[2]), l[6:15]); X.append((y[0] + l[3], y[1] + l[4], y[2] + l[5]))
            q = tuple(q[c] + ((X[0][c] * (1 - u) + X[1][c] * u) - q[c]) * e for c in range(3))
            Z = [(ln[k][6 + c] * (1 - u) + ln[k + 1][6 + c] * u) * e + (1 - e) * (c in (0, 4, 8)) for c in range(9)]
            R = sum((turn(M[3 * c:3 * c + 3], Z) for c in range(3)), ())
            for l, f in ((k, s * (1 - u)), (k + 1, s * u)):
                for h, y in ride[sd][l]: bw[h] = bw.get(h, 0) + y * f
            bw[b['stiff']] -= s
        out.append((q, R, bw))
    return out

def hung(prop, r, b, ride):
    """placed() for a bag with straps of any kind: r['parts'] = the strap of every point (0 = the bag itself), b['lines'] = one line of stations a strap"""
    M = b['place']; part = zlib.decompress(base64.b64decode(r['parts'])); out = []
    if len(part) != prop.n: raise Unknown('another number of points')
    for i in range(prop.n):
        q = turn(prop.pos[i], M); q = (q[0] + M[9], q[1] + M[10], q[2] + M[11]); R = M[:9]; bw = {b['stiff']: 1.}
        if part[i]:
            ln = b['lines'][part[i] - 1]; rd = ride['lines'][part[i] - 1]; K = len(ln); best = 1e9; at = 0.
            for k in range(K - 1):
                A, B = ln[k][:3], ln[k + 1][:3]; e = (B[0] - A[0], B[1] - A[1], B[2] - A[2]); d = (q[0] - A[0], q[1] - A[1], q[2] - A[2]); u = min(1., max(0., dot(d, e) / dot(e, e))); d = tuple(d[c] - u * e[c] for c in range(3)); x = dot(d, d)
                if x < best: best, at = x, k + u
            k = min(int(at), K - 2); u = at - k; e = min(1., max(0., min(at, K - 1 - at) / 2.)); e = e * e * (3 - 2 * e); X = []
            for c in (k, k + 1): l = ln[c]; y = turn((q[0] - l[0], q[1] - l[1], q[2] - l[2]), l[6:15]); X.append((y[0] + l[3], y[1] + l[4], y[2] + l[5]))
            q = tuple(q[c] + ((X[0][c] * (1 - u) + X[1][c] * u) - q[c]) * e for c in range(3))
            Z = [(ln[k][6 + c] * (1 - u) + ln[k + 1][6 + c] * u) * e + (1 - e) * (c in (0, 4, 8)) for c in range(9)]
            R = sum((turn(M[3 * c:3 * c + 3], Z) for c in range(3)), ()); bw = {}
            for l, f in ((k, 1 - u), (k + 1, u)):
                for h, y in rd[l]: bw[h] = bw.get(h, 0) + y * f
        out.append((q, R, bw))
    return out

def quarter(bw, bones, n=4):
    t = sorted(((y, h) for h, y in bw.items() if y > .002), key=lambda x: (-x[0], x[1]))[:n]; s = sum(y for y, _ in t); q = [math.floor(y / s * 255) for y, _ in t]; q[0] += 255 - sum(q)
    return bytes([bones.index(h) for _, h in t] + [0] * (n - len(t))), bytes(q + [0] * (n - len(t)))

def clusters(pos, tris):
    """groups of at most 128 triangles and 128 points, each with a ball around it (no facing cone); neighbours first"""
    near = {}; key = [pos[t[0]] for t in tris]
    for i, t in enumerate(tris):
        for v in t: near.setdefault(v, []).append(i)
    order = sorted(range(len(tris)), key=lambda i: (key[i], i)); done = [False] * len(tris); out = []; at = 0
    while True:
        while at < len(order) and done[order[at]]: at += 1
        if at == len(order): break
        refs, loc, cur, line, i = [], {}, [], [order[at]], 0
        while i < len(line) and len(cur) < 128:
            t = line[i]; i += 1
            if done[t]: continue
            new = [v for v in tris[t] if v not in loc]
            if len(refs) + len(new) > 128: continue
            for v in new: loc[v] = len(refs); refs.append(v)
            cur.append(tuple(loc[v] for v in tris[t])); done[t] = True
            for v in tris[t]: line += [x for x in near[v] if not done[x]]
        out.append((refs, cur))
    # small groups that lie side by side go together
    big = []
    for g in out:
        if big and len(big[-1][0]) + len(g[0]) <= 128 and len(big[-1][1]) + len(g[1]) <= 128: n = len(big[-1][0]); big[-1] = (big[-1][0] + g[0], big[-1][1] + [tuple(x + n for x in t) for t in g[1]])
        else: big.append(g)
    head = struct.pack('<3I', 0x80000000 | len(big), sum(len(c) for _, c in big), sum(len(r) for r, _ in big)); T = R = b''; fr = ft = 0
    for i, (r, c) in enumerate(big):
        q = [pos[v] for v in r]; mid = [math.floor((min(p[k] for p in q) + max(p[k] for p in q)) * 8) for k in range(3)]
        rad = max(math.sqrt(sum((p[k] - (mid[k] + .5) / 16) ** 2 for k in range(3))) for p in q) * 1.001 + 1e-3
        hf = struct.unpack('<H', struct.pack('<e', rad))[0]; hf += struct.unpack('<e', struct.pack('<H', hf))[0] < rad; x, y, z = (m + 2048 for m in mid)
        head += struct.pack('<HHHHII', len(r) - 1 | len(c) - 1 << 7, hf, fr, ft, x | y << 12, z)
        T += b''.join(struct.pack('<I', a | b << 7 | d << 14 | i << 21) for a, b, d in c); R += struct.pack('<%dH' % len(r), *r); fr += len(r); ft += len(c)
    if fr > 0xFFFF or ft > 0xFFFF: raise ValueError('too many triangles')
    d = head + T + R; return d + bytes(-len(d) % 16), len(big), ft, fr

def shell(src, v, sha, name, prop, r, names, pts, lods):
    """one file of the shell with the bag in it; lods = one triangle list for each of its levels"""
    if hashlib.sha256(src).hexdigest() != sha: raise Unknown('the shell is another file')
    S, G = bytearray(src[:v]), src[v:]; sp = lambda o: u64(S, o) - SYS; dr = sp(sp(0x30)); new = {}; lo, hi = [9.] * 3, [-9.] * 3
    struct.pack_into('<I', S, sp(0x20), joaat(name)); o = sp(dr + 0xA8); e = S.index(0, o); t = name.encode() + b'.#dr'
    if len(t) > e - o: raise ValueError('name too long')
    S[o:e] = t + bytes(e - o - len(t))
    # pictures: the four the prop itself draws with, by the name of the shader's field
    a = sp(sp(dr + 0x10) + 0x10); seen = {}
    for i in range(u16(S, sp(dr + 0x10) + 0x18)):
        s = sp(a + 8 * i); tx, pr = sp(s + 0x10), sp(s + 0x20)
        for k in range(S[pr + 1]):
            q = sp(sp(tx + 8 * (u32(S, pr + 12 + 8 * k) // 4)) + 0x30) + 8; h = int(r['maps']['%08x' % u32(S, pr + 8 + 8 * k)], 16)
            if seen.setdefault(q, h) != h: raise ValueError('two fields share a picture')
            struct.pack_into('<Q', S, q, h)
    boxes = []
    for lod, tris in enumerate(lods):
        m = sp(sp(sp(dr + 0x50 + 8 * lod))); at = sp(sp(m + 8)); vb = sp(at + 8); f = sp(vb + 0x40); ds = sp(at + 0x40); ib = sp(ds); vd = u64(S, vb + 0x18) - GFX; idd = u64(S, ib + 0x18) - GFX
        if u16(S, m + 0x10) != 1 or len(names) > S[m + 0x30]: raise ValueError('shell of another form')
        bl = sp(m + 0x28); struct.pack_into('<%dI' % len(names), S, bl, *names); struct.pack_into('<H', S, m + 0x14, len(names)); S[m + 0x30] = len(names); struct.pack_into('<I', S, at + 0x2C, len(names))
        used = sorted({x for t in tris for x in t}); num = {x: i for i, x in enumerate(used)}; n = len(used); P = [pts[x][0] for x in used]; st = {}
        slots = {k: (S[f + 0xD0 + k], S[f + 0x104 + k]) for k in range(52) if S[f + 0xD0 + k]}; old = {u32(S, f + 4 * k): k for k in slots}
        h = bytearray(G[vd:vd + 128]); word = {old[u32(h, w) >> 8 << 1]: w for w in range(0, 92, 4) if u32(h, w)}; code = {k: u32(h, w) & 255 for k, w in word.items()}
        if any(k not in prop.slots and k != 33 for k in slots): raise ValueError('the bag lacks something the shell draws with')
        mn = [min(p[k] for p in P) for k in range(3)]; mx = [max(p[k] for p in P) for k in range(3)]; order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[u32(h, 0x6C)]; l0, sc = [], []
        for k in range(3): lo[k] = min(lo[k], mn[k]); hi[k] = max(hi[k], mx[k]); struct.pack_into('<f', h, 0x60 + 4 * k, mn[order[k]] - 1e-5); l0.append(struct.unpack_from('<f', h, 0x60 + 4 * k)[0])      # by field, not by axis
        for k in range(3): struct.pack_into('<f', h, 0x70 + 4 * k, (mx[order[k]] - l0[k] + 1e-5) / ((1 << (24, 24, 16)[k]) - 1)); sc.append(struct.unpack_from('<f', h, 0x70 + 4 * k)[0])
        w0 = []; back = []
        for p in P:
            A, B, C = (min((1 << (24, 24, 16)[k]) - 1, max(0, round((p[order[k]] - l0[k]) / sc[k]))) for k in range(3)); w0.append(struct.pack('<Q', A << 8 | B & 255 | B >> 8 << 32 | C << 48))
            e = {order[k]: x * sc[k] + l0[k] for k, x in enumerate((A, B, C))}; back.append((e[0], e[1], e[2]))
        st[0] = w0; N, T9, T11, I, W, J, U = [], [], [], [], [], [], []
        for x in used:
            _, R, bw = pts[x]; w = u32(prop.st[4][x], 0); nn = norm(turn(normal(w), R)); a9, a11 = u32(prop.st[9][x], 0), u32(prop.st[11][x], 0); t = norm(turn(unit10(a9), R)); t2 = norm(turn(unit10(a11), R))
            if w >> 31: 
                e1, e2 = duff(normal(w)); g = -(w >> 20 & 1023) * 2 * math.pi / 1024; tn = tuple(e1[c] * math.cos(g) + e2[c] * math.sin(g) for c in range(3)); hand = w >> 30 & 1
            else: tn = unit10(a9); hand = a9 >> 30 & 1
            N.append(struct.pack('<I', enc_normal(nn, turn(tn, R), hand))); T9.append(struct.pack('<I', enc10(t, a9 >> 30))); T11.append(struct.pack('<I', enc10(t2, a11 >> 30))); j, w = quarter(bw, names); I.append(j); W.append(w)
        st[4], st[9], st[11], st[20], st[16] = N, T9, T11, I, W
        for k in slots:
            if k in st: continue
            if k in (17, 21): st[k] = [bytes(4)] * n
            elif k == 33: st[k] = [(b'\0\0' + b'\x80' * 14)[:slots[k][0]]] * n
            else: st[k] = [prop.st[k][x] for x in used]; slots[k] = prop.slots[k]; code[k] = prop.codes[k]
        o = 128
        for k in sorted(slots, key=lambda k: min(q for q, y in old.items() if y == k)):
            z, form = slots[k]
            if any(len(q) != z for q in st[k]) or len(st[k]) != n: raise ValueError(f'stream {k}')
            struct.pack_into('<I', S, f + 4 * k, o); S[f + 0xD0 + k] = z; S[f + 0x104 + k] = form; struct.pack_into('<I', h, word[k], o >> 1 << 8 | code[k]); h += b''.join(st[k]); o += n * z
        h += bytes(-len(h) % 16); words = sum(z for z, _ in slots.values()) // 4; buf, nc, nt, nr = clusters(back, [tuple(num[x] for x in t) for t in tris])
        struct.pack_into('<I', S, f + 0x138, n << 10 | words << 4 | u32(S, f + 0x138) & 15)
        for q, d in ((vb + 8, o // 4), (at + 0x58, o // 4), (ib + 8, len(buf) // 4)): struct.pack_into('<I', S, q, d)
        struct.pack_into('<II', S, ds + 8, nc | nt << 16, nr << 8); struct.pack_into('<Q', S, at + 0x30, fnv(h + buf) & ~0xFF)
        struct.pack_into('<8f', S, sp(m + 0x18), *mn, mn[0], *mx, mx[0]); boxes.append((mn, mx)); new[vd] = bytes(h); new[idd] = buf
    c = [(lo[k] + hi[k]) / 2 for k in range(3)]; rad = math.sqrt(sum((hi[k] - c[k]) ** 2 for k in range(3))); up = (0, 0, 1.)
    struct.pack_into('<4f', S, dr + 0x20, c[0], c[1], c[2] + 1, rad); struct.pack_into('<3f', S, dr + 0x30, *(lo[k] + up[k] - .001 for k in range(3))); struct.pack_into('<3f', S, dr + 0x40, *(hi[k] + up[k] + .001 for k in range(3)))
    t = sp(dr + 0xB0)
    for lod, (mn, mx) in enumerate(boxes):
        a, z = struct.unpack_from('<2H', S, sp(t + 0x30) + 4 * lod)
        for i in range(a, z): struct.pack_into('<20f', S, sp(t + 0x40) + 80 * i, *(x - .001 for x in mn), 0, *(x + .001 for x in mx), 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)
    # the physical part again in its old order, 16 byte steps, ending on a full 64 KiB step (= one block, nothing across a cut)
    ptr = [o for o in range(0, len(S) - 7, 8) if GFX <= u64(S, o) < GFX + len(G)]; T = sorted({u64(S, o) - GFX for o in ptr}); out = bytearray(); to = {}
    if set(T) != set(new): raise ValueError('the shell holds more than points and triangles')
    for t in T: to[t] = len(out); out += new[t]
    out += bytes(-len(out) % STEP)
    for o in ptr: struct.pack_into('<Q', S, o, GFX + to[u64(S, o) - GFX])
    return bytes(S) + bytes(out)

def build(prop_file, shells, r, body, name):
    """-> {'+hi': file, '': file, '+lo': file}; r = the bag's numbers, shells = {suffix: (file, virtual, sha256)}"""
    p = Prop(prop_file, r); L = levels(p, r); b = r['bodies'][body]; out = {}; pts = {}
    for s, which in (('+hi', (0,)), ('', (1, 2)), ('+lo', (3,))):      # the far file knows fewer bones
        k = '+lo' if s == '+lo' else ''; pts[k] = pts.get(k) or placed(p, r, b, b['ride'][k]); out[s] = shell(*shells[s], name, p, r, b['ride'][k]['bones'], pts[k], [L[i] for i in which])
    return out
