"""Leonida Outfitters, studio room: writes the room's shell (walls, floor, ceiling, paper backdrop, disc) as a model file.
Points, triangles and colours are ours (data/shell.json). The frame of the file and the numbers of the four materials are taken
from the player's own copies of five stock room shells; the pictures are only named, they stay in the game.
Way of writing: tools/storesign/sign_model.py; its layout follows VISE's drawable_write.py (MIT)."""
import math, struct
from gamefile import joaat, name64, need
SYS, GFX = 0x50000000, 0x60000000; TINT, DIFF = 0x2C8D7182, 0xC8E8C282; BITS = (24, 24, 16)
PICTURES, SURFACE, NO_PICTURE = 0x97C27D974803FFEC, 0xD07A10F04686160D, 0x5D7A3A87CC19967D      # columns of an archive's table; the game's stand-in, which its own rows never name
def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]
def u64(d, o): return struct.unpack_from('<Q', d, o)[0]
def ptr(d, o): q = u64(d, o); return q - SYS if SYS <= q < SYS + len(d) else None

def shaders(S):
    """[{at, name, tex: parameter -> picture, rec: parameter -> name record, n, nt, table}] of a model's virtual block"""
    g = ptr(S, 0x10); a = ptr(S, g + 0x10); out = []
    for i in range(u16(S, g + 0x18)):
        s = ptr(S, a + 8 * i); t, tx = ptr(S, s + 0x20), ptr(S, s + 0x10); tex, rec = {}, {}; nt, n = S[t + 1], S[t + 4]
        for k in range(nt):
            h, w = u32(S, t + 8 + 8 * k), u32(S, t + 12 + 8 * k); o = ptr(S, tx + 8 * (w >> 2)) if tx is not None else None
            if o is not None and ptr(S, o + 0x30) is not None: rec[h] = ptr(S, o + 0x30); tex[h] = u64(S, rec[h] + 8)
        out.append(dict(at=s, name=u32(S, s), tex=tex, rec=rec, nt=nt, n=n, table=bytes(S[t:t + 8 + 8 * n])))
    return out
def own_row(S):
    """fix for the archive of the shell, whose row is a copy of a stock model's: the row names the pictures this model uses, and carries the
    surface numbers of the part with the largest box, as the rows of the game do. The list of names keeps its length: ours take the place of the pattern's"""
    sp = lambda o: u64(S, o) - SYS
    def fix(t, d):
        need(len(t.rows) == 1 and t.names, 'the table of the shell is not as expected'); row = t.rows[0]; at, n = t.names; own = sorted({x for s in shaders(S) for h, x in s['tex'].items() if h != TINT and x != NO_PICTURE})
        p = row[PICTURES][0]; o, k = struct.unpack_from('<II', d, p); k, wide = k & 0x1FFFFFFF, k >> 29; need(k == len(own) and wide == 2, 'the picture list of the pattern model is not as expected')
        old = struct.unpack_from(f'<{n}Q', d, at); used = {old[i] for i in struct.unpack_from(f'<{k}H', d, p + o)}; free = sorted((x for x in old if x not in own), key=lambda x: x in used)
        new = sorted(own + free[:n - k]); struct.pack_into(f'<{n}Q', d, at, *new); struct.pack_into(f'<{k}H', d, p + o, *(new.index(x) for x in own))
        m = sp(sp(sp(0x50))); box = [struct.unpack_from('<8f', S, sp(m + 0x18) + 32 * (i + 1)) for i in range(u16(S, m + 0x10))]; big = max(range(len(box)), key=lambda i: math.prod(box[i][4 + j] - box[i][j] for j in range(3)))
        p = row[SURFACE][0]; o, k = struct.unpack_from('<II', d, p); need(k == 4, 'the surface numbers of the pattern model are not as expected'); at = sp(sp(0xB0)) + 16 * big; d[p + o:p + o + 16] = S[at:at + 16]
    return fix
def clusters(pos, tris):
    """groups of at most 128 triangles and 128 points, each with a ball around it (no facing cone: 0 = always drawn)"""
    out = []; refs, loc, cur = [], {}, []
    for t in tris:
        new = {v for v in t if v not in loc}
        if cur and (len(cur) >= 128 or len(refs) + len(new) > 128): out.append((refs, cur)); refs, loc, cur = [], {}, []
        for v in t:
            if v not in loc: loc[v] = len(refs); refs.append(v)
        cur.append(tuple(loc[v] for v in t))
    out.append((refs, cur)); fr = ft = 0; T = R = b''
    head = struct.pack('<3I', 0x80000000 | len(out), sum(len(c) for _, c in out), sum(len(r) for r, _ in out))
    for i, (r, c) in enumerate(out):
        q = [pos[v] for v in r]; mid = [math.floor((min(p[k] for p in q) + max(p[k] for p in q)) * 8) for k in range(3)]
        rad = max(math.dist(p, [(m + .5) / 16 for m in mid]) for p in q) * 1.001 + 1e-3
        hf = u16(struct.pack('<e', rad), 0); hf += struct.unpack('<e', struct.pack('<H', hf))[0] < rad; x, y, z = (m + 2048 for m in mid)
        head += struct.pack('<HHHHII', len(r) - 1 | len(c) - 1 << 7, hf, fr, ft, x | y << 12, z)
        T += b''.join(struct.pack('<I', a | b << 7 | d << 14 | i << 21) for a, b, d in c); R += struct.pack('<%dH' % len(r), *r); fr += len(r); ft += len(c)
    d = head + T + R; return d + bytes(-len(d) % 16), len(out), ft, fr
def fnv(b):
    h = 0xCBF29CE484222325
    for x in b: h = (h ^ x) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h

def build(data, frame, stock, virtual):
    """data: shell.json; frame: (bytes, virtual size) of the stock shell; stock: name -> the same, for the materials;
    virtual: the size the new file's virtual block must have (that of the archive entry whose row it copies)"""
    src, v = frame; S, G = bytearray(src[:v]), src[v:]; sp = lambda o: u64(S, o) - SYS; name = data['name']; pal = name + '_pal'
    old = data['frame'].encode() + b'.#dr\0'; i = S.find(old); need(S.count(old) == 1 and len(name) + 5 <= len(old), 'the stock room shell is not as expected'); S[i:i + len(old)] = (name.encode() + b'.#dr\0').ljust(len(old), b'\0')
    model = sp(sp(sp(0x50))); geos, boxes, tab = sp(model + 8), sp(model + 0x18), sp(0xB0); L0, L3, L4 = sp(tab), sp(tab + 0x30), sp(tab + 0x40); sh = shaders(S); parts = data['parts']; new = {}; nbox = 0; oldpal = None
    need(u16(S, model + 0x10) == len(parts) == len(sh) and u16(S, tab + 0x48) == sum(len(p['boxes']) for p in parts), 'the stock room shell is not as expected')
    for gi, p in enumerate(parts):
        at = sp(geos + 8 * gi); vb_, desc = sp(at + 8), sp(at + 0x40); fmt, ib_ = sp(vb_ + 0x40), sp(desc); vd, idx = u64(S, vb_ + 0x18) - GFX, u64(S, ib_ + 0x18) - GFX; m = sh[gi]; need(u16(S, sp(model + 0x20) + 2 * gi) == gi, 'the stock room shell is not as expected')
        # material: numbers and picture names of the stock model that uses the same picture
        d2, v2 = stock[p['material']]; Y = d2[:v2]; y = next((q for q in shaders(Y) if q['name'] == m['name'] and q['tex'].get(DIFF) == int(p['picture'], 16)), None); need(y is not None and y['table'] == m['table'], 'the material of ' + p['material'] + ' is not as expected')
        t = m['table']; size = max((u32(t, 12 + 8 * k) >> 8 & 0x1FF) + 4 * (u32(t, 12 + 8 * k) >> 22 & 7) for k in range(m['nt'], m['n']) if u32(t, 8 + 8 * k) != 0xA6B9E97A); a, b = ptr(S, m['at'] + 8) + 8, ptr(Y, y['at'] + 8) + 8; S[a:a + size] = Y[b:b + size]
        for h, o in m['rec'].items():
            if h == TINT: oldpal = bytes(S[o + 8:o + 16]), bytes(S[o - 8:o - 4]); S[o + 8:o + 16] = struct.pack('<Q', name64(pal)); S[o - 8:o - 4] = struct.pack('<I', joaat(pal))
            else: r = y['rec'][h]; S[o + 8:o + 16] = Y[r + 8:r + 16]; S[o - 8:o - 4] = Y[r - 8:r - 4]
        # points, as steps of the part's own box
        head = bytearray(G[vd:vd + 128]); order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[u32(head, 0x6C)]; pts = p['points']; n = len(pts)
        for k in range(3):
            q = [x[order[k]] for x in pts]; lo = math.floor(min(q) * 1024) / 1024; struct.pack_into('<f', head, 0x60 + 4 * k, lo); struct.pack_into('<f', head, 0x70 + 4 * k, max((max(q) - lo) / ((1 << BITS[k]) - 2), 1e-9))
        lo, sc = struct.unpack_from('<3f', head, 0x60), struct.unpack_from('<3f', head, 0x70); words, pos = [], []
        for x in pts:
            f = [min(max(round((x[order[k]] - lo[k]) / sc[k]), 0), (1 << BITS[k]) - 1) for k in range(3)]; words.append(struct.pack('<Q', f[0] << 8 | f[1] & 255 | f[1] >> 8 << 32 | f[2] << 48)); w = [0.] * 3
            for k in range(3): w[order[k]] = f[k] * sc[k] + lo[k]
            pos.append(w)
        uv = b''.join(struct.pack('<2f', *q) for q in p['uv']); st = {0: b''.join(words), 4: struct.pack('<%dI' % n, *p['normals']), 24: b''.join(struct.pack('<4B', 0, 255, c, 0) for c in p['colours']), 28: uv, 29: uv}
        sl = [(k, u32(S, fmt + 4 * k), S[fmt + 0xD0 + k]) for k in range(52) if S[fmt + 0xD0 + k]]; need([k for k, *_ in sl] == list(st) and all(len(st[k]) == n * z for k, _, z in sl), 'the points of the stock room shell are not as expected')
        off = {}; at_ = 128; was = {o: k for k, o, _ in sl}; vb = head
        for k, _, z in sl: off[k] = at_; at_ += n * z
        for w in range(0, 92, 4):
            x = u32(vb, w)
            if x: struct.pack_into('<I', vb, w, off[was[x >> 7]] << 7 | x & 127)
        for k in off: vb += st[k]; struct.pack_into('<I', S, fmt + 4 * k, off[k])
        tris, group = [q[:3] for q in p['triangles']], [q[3] for q in p['triangles']]; ib, nc, nt, nr = clusters(pos, tris)
        struct.pack_into('<I', S, fmt + 0x138, n << 10 | sum(z for *_, z in sl) // 4 << 4 | u32(S, fmt + 0x138) & 15); struct.pack_into('<I', S, vb_ + 8, len(vb) // 4); struct.pack_into('<I', S, ib_ + 8, len(ib) // 4); struct.pack_into('<II', S, desc + 8, nc | nt << 16, nr << 8); struct.pack_into('<Q', S, at + 0x30, fnv(bytes(vb) + ib) & ~0xFF)
        new[vd] = bytes(vb); new[idx] = ib; lo, hi = [min(q[k] for q in pos) for k in range(3)], [max(q[k] for q in pos) for k in range(3)]; struct.pack_into('<8f', S, boxes + 32 * (gi + 1), *lo, lo[0], *hi, hi[0]); a2 = p['tile'] ** 2; struct.pack_into('<4f', S, L0 + 16 * gi, a2, a2, 0, 0); first = nbox
        for g in p['boxes']:
            q = [pos[i] for t, k in zip(tris, group) if k == g for i in t]; struct.pack_into('<20f', S, L4 + 80 * nbox, *(min(r[k] for r in q) - .002 for k in range(3)), 0, *(max(r[k] for r in q) + .002 for k in range(3)), 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0); nbox += 1
        struct.pack_into('<2H', S, L3 + 4 * gi, first, nbox)
    lo, hi = data['box']; struct.pack_into('<4f', S, 0x20, *((a + b) / 2 for a, b in zip(lo, hi)), math.dist(lo, hi) / 2); struct.pack_into('<3f', S, 0x30, *lo); struct.pack_into('<3f', S, 0x40, *hi); struct.pack_into('<8f', S, boxes, *lo, lo[0], *hi, hi[0])
    # the palette: its own record, and our colours, 16 columns in one row
    o = data['palette_record']; need(oldpal and S.count(oldpal[0]) == S.count(oldpal[1]) == 1 and u32(S, o + 8) == 64 and u16(S, o + 0x38) == 0x14, 'the palette of the stock room shell is not as expected')
    S[:] = S.replace(oldpal[0], struct.pack('<Q', name64(pal))).replace(oldpal[1], struct.pack('<I', joaat(pal))); new[u64(S, o + 0x18) - GFX] = b''.join(bytes.fromhex(c) + b'\xff' for c in data['palette']).ljust(64, b'\xff')
    # the physical block again, every buffer in its old order; pointers follow
    ptrs = [o for o in range(0, len(S) - 7, 8) if GFX <= u64(S, o) < GFX + len(G)]; T = sorted({u64(S, o) - GFX for o in ptrs}); need(set(T) == set(new), 'the stock room shell is not as expected'); out = bytearray(); to = {}
    for t in T: out += bytes(-len(out) % 16); to[t] = len(out); out += new[t]
    out += bytes(-len(out) % 0x10000); need(len(S) <= virtual, 'the size of the pattern model is not as expected'); S += bytes(virtual - len(S))
    for o in ptrs: struct.pack_into('<Q', S, o, GFX + to[u64(S, o) - GFX])
    return bytes(S) + bytes(out)
