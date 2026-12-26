"""Leonida Outfitters, studio room: the interior's definition (.ztyp), its place on the map (.zmap), its collision (.zbn) and its
inside mesh (.zmt), each written into a copy of a stock file of the player's own game. Places, sizes and names are ours
(data/room.json); every record is a copy of a stock one. Structures and members go by the game's own hashes."""
import math, struct
from gamefile import BASE, Edit, Out, Stop, copy, joaat, name64, need, slots
A, S, E, R, P, V, SET, ROOT = 0x82D6FC83, 0x10506455, 0xCE501483, 0x0B1811F1, 0x995072CA, 0x7BEF699E, 0xD6A799F9, 0xD98BB561      # model record, interior, piece, room, opening, light volume, set, root
HEAD, INST = 0xD3593FA6, 0x09CC28BE                      # of a map file: its head, a placed interior
EXT, LIGHT = 0x27922C43, 0xF54B227B                      # light extension of a piece, one light of it
RECORDS, PIECES, ROOMS, OPENINGS, SETS, CORNERS = 0x018A3B1B, 0xCCAB9307, 0xCD20D7A8, 0x89F7E992, 0x45BCB930, 0x4F42AEB3
LO_, HI_ = 0xD9EF8236, 0xE78AA618                        # least and greatest corner of a box
LAYER, ZONE = 0x9BE468C1, 0x7B879430                     # the layer most stock interiors carry; the zone of the pattern map
FLAG = 0x01000000                                        # a bit that records inside an interior never have
class W:
    """a structure as bytes with named members"""
    def __init__(s, sch, t, raw=None): s.sch, s.t = sch, t; s.b = bytearray(raw if raw else sch[t][0])
    def off(s, m): m = m if isinstance(m, int) else joaat(m); return next(o for n, o, *_ in s.sch[s.t][1] if n == m)
    def put(s, m, f, *v): struct.pack_into('<' + f, s.b, s.off(m), *v)
    def clear_refs(s):
        for off, kind, _ in slots(s.sch, s.t): n = 8 if kind == 7 else 16; s.b[off:off + n] = bytes(n)
        return s
def turn(q, v):
    x, y, z, w = q; a = (y * v[2] - z * v[1], z * v[0] - x * v[2], x * v[1] - y * v[0]); b = (y * a[2] - z * a[1], z * a[0] - x * a[2], x * a[1] - y * a[0]); return [v[i] + 2 * w * a[i] + 2 * b[i] for i in range(3)]

def records(src, t):
    size = src.sch[t][0]; return [(k + 1 | o << 20, a + o) for k, (ty, a, n) in enumerate(src.p.blocks) if ty == t for o in range(0, n - size + 1, size)]
def find_model(src, model):
    name = next(o for n, o, *_ in src.sch[A][1] if n == joaat('name')); hit = [r for r, at in records(src, A) if struct.unpack_from('<I', src.d, at + name)[0] == joaat(model)]
    need(hit, f'the model {model} is not in the game file it should be in'); return hit[0]

def definition(room, shell, models, src, frame, bright=False):
    """room: room.json; shell: shell.json; models: model -> (definition, flags of a placed piece); src(definition name) -> Src; frame: the
    stock definition whose header, description and size the new one keeps"""
    T = src(frame); sch = T.sch; D = src('ds23_har_1'); out = Out(sch); z = Edit(D.d); top = z.at(z.u('Q', 0x20)); recs = z.refs(top + z.f(ROOT, RECORDS)); o = next(z.at(r) for r in recs if z.p.ref(r)[0] == S)
    raw = lambda t, at: D.d[at:at + sch[t][0]]; O = lambda m: o + z.f(S, m); ROOM, SHELL = room['room'], shell['name']; LO, HI = room['solid_box']
    def fixed(t, at, w, m, tt, oo, n):
        if n: out.put_ref(t, at, w.off(m), tt, oo); struct.pack_into('<HH', out.b[t], at + w.off(m) + 8, n, n)
    # 1. model records, in the order of their names as in stock files
    items = []
    for m in sorted({p[0] for p in room['places']} | {SHELL}):
        if m == SHELL:
            r = next(r for r in recs if z.p.ref(r)[0] == A and z.u('I', z.at(r) + z.f(A, 'name')) == joaat('ds23_har_1_gf_shop_shl')); w = W(sch, A, raw(A, z.at(r))); shell_record(w, shell); items.append((m, A, out.alloc(A, w.b))); continue
        s = src(models[m][0]); t, at = copy(out, s, find_model(s, m)); b = out.b[A]; h = W(sch, A)
        for k, f in ((h.off('flags'), 'I'), (h.off(0xC067A638), 'Q')): v, = struct.unpack_from('<' + f, b, at + k); struct.pack_into('<' + f, b, at + k, v & ~FLAG)
        items.append((m, t, at))
    # 2. the pieces; the pattern is a plain wall picture without extension
    proto = raw(E, z.at(z.refs(O(PIECES))[8]))
    def piece(name, model, pos, q, tint, flags, state=0, ext=None):
        w = W(sch, E, proto); need(not any(w.b[w.off('Extensions'):w.off('Extensions') + 12]), 'the pattern of a piece is not as expected'); w.put(0x1B60404D, 'Q', name64(name)); w.put(0x77DD4010, '4f', -q[0], -q[1], -q[2], q[3])      # stored inverse
        w.put(0xC8A7B90A, 'Q', name64(model)); w.put(0xA023A02C, 'I', joaat(model)); w.put(0x01166164, '3f', *pos); w.put('flags', 'I', flags); w.put(0x3C852527, 'I', tint); w.put(0x11867B6F, 'I', state); at = out.alloc(E, w.b)
        if ext: k = out.alloc(7, bytes(8)); out.put_ref(7, k, 0, *ext); fixed(E, at, w, 'Extensions', 7, k, 1)
        return at
    base = [piece(f'{ROOM} shell', SHELL, (0, 0, 0), (0, 0, 0, 1), 0, int(shell['flags'], 16))]; sets = {int(k, 16): [] for k in room['sets']}; of = {m: int(k, 16) for k, l in room['sets'].items() for m in l}; mirrors = []
    for i, (m, pos, q, tint) in enumerate(room['places']):
        n = math.sqrt(sum(x * x for x in q)); q = [x / n for x in q]; state = 0; ext = None
        if bright and m == room['bright']['model']: state = int(room['bright']['state'], 16); ext = bright_light(out, src(room['bright']['from']), m, state)
        (sets[of[m]] if m in of else base).append(piece(f'{ROOM} piece {i}', m, pos, q, tint, models[m][1], state, ext))
        if m in room['mirrors']: (x0, z0), (x1, z1), y = room['mirrors'][m]; mirrors.append([[a + b for a, b in zip(pos, turn(q, v))] for v in ((x1, y, z1), (x1, y, z0), (x0, y, z0), (x0, y, z1))])
    def reflist(ty, ats):
        k = out.alloc(7, bytes(8 * len(ats))); [out.put_ref(7, k, 8 * j, ty, x) for j, x in enumerate(ats)]; return k
    ints = lambda l: out.alloc(0x15, struct.pack(f'<{len(l)}I', *l))
    # 3. rooms: outside and ours
    a, n = z.arr(O(ROOMS)); need(n == 2, 'the pattern interior is not as expected'); rs = sch[R][0]; rat = out.alloc(R, D.d[a:a + 2 * rs]); rb = out.b[R]
    vol = W(sch, V, raw(V, z.arr(a + rs + z.f(R, 0x4B496F93))[0])); vol.put(0x672D4771, '4f', *[v - .05 for v in LO], LO[0] - .05); vol.put(0x98474238, '4f', *[v + .05 for v in HI], HI[0] + .05); vol.put(0xEA55969B, '4f', 0, 0, -.29, 0); vol.put('guid', 'Q', name64(ROOM + ' light volume')); vat = out.alloc(V, vol.b)
    for i in range(2):
        w = W(sch, R, rb[rat + rs * i:rat + rs * (i + 1)]).clear_refs(); w.put(LO_, '4f', *LO, LO[0]); w.put(HI_, '4f', *HI, HI[0]); w.put(0x41E225B3, 'I', len(mirrors))
        if i: w.put('name', 'I', joaat(room['inside'])); w.put(0xA261E0A9, 'I', joaat(room['light'][0])); w.put(0xC208509C, 'I', joaat(room['light'][1]))
        rb[rat + rs * i:rat + rs * (i + 1)] = w.b
        if i: k = ints(range(len(base))); fixed(R, rat + rs * i, w, 0x8E05312C, 0x15, k, len(base)); fixed(R, rat + rs * i, w, 0x4B496F93, V, vat, 1)
    # 4. the openings of the mirrors
    pa, _ = z.arr(O(OPENINGS)); ps = sch[P][0]; pats = out.alloc(P, raw(P, pa) * len(mirrors))
    for i, c in enumerate(mirrors):
        at = pats + ps * i; w = W(sch, P, out.b[P][at:at + ps]).clear_refs(); w.b[:8] = struct.pack('<Q', name64(f'{ROOM} mirror {i}')); need(struct.unpack_from('<3I', w.b, 8) == (1, 0, 0x584), 'the pattern of a mirror is not as expected'); out.b[P][at:at + ps] = w.b
        k = out.alloc(0x33, b''.join(struct.pack('<4f', *v, 0) for v in c)); fixed(P, at, w, CORNERS, 0x33, k, 4)
    # 5. sets of pieces that can be switched
    sa, _ = z.arr(O(SETS)); ss = sch[SET][0]; sat = out.alloc(SET, raw(SET, sa) * len(sets))
    for i, (g, l) in enumerate(sets.items()):
        at = sat + ss * i; w = W(sch, SET, out.b[SET][at:at + ss]).clear_refs(); w.put('name', 'I', g); out.b[SET][at:at + ss] = w.b
        fixed(SET, at, w, PIECES, 7, reflist(E, l), len(l)); fixed(SET, at, w, 0xDDFC2211, 0x15, ints([1] * len(l)), len(l))
    # 6. the interior, 7. the root
    w = W(sch, S, raw(S, o)).clear_refs(); w.put(0x8BFB6095, 'Q', name64(ROOM)); [w.put(k, 'I', joaat(ROOM)) for k in (0x66D9CB52, 'name', 0xD3C717FC)]; g = name64(ROOM + ' guid'); w.put('guid', 'Q', g); w.put('ID', 'Q', g)
    w.put(LO_, '3f', *room['content_box'][0]); w.put(HI_, '3f', *room['content_box'][1]); iat = out.alloc(S, w.b)
    fixed(S, iat, w, PIECES, 7, reflist(E, base), len(base)); fixed(S, iat, w, ROOMS, R, rat, 2); fixed(S, iat, w, OPENINGS, P, pats, len(mirrors)); fixed(S, iat, w, SETS, SET, sat, len(sets))
    items.append((room['definition'], S, iat)); items.sort(); rt = W(sch, ROOT, raw(ROOT, top)).clear_refs(); at = out.alloc(ROOT, rt.b); k = out.alloc(7, bytes(8 * len(items))); [out.put_ref(7, k, 8 * j, t, x) for j, (_, t, x) in enumerate(items)]; fixed(ROOT, at, rt, RECORDS, 7, k, len(items))
    return layout(T, out, (ROOT, at))
def shell_record(w, shell):
    name = shell['name']; lo, hi = shell['box']
    for k in (0x8BFB6095, 0x99D56B7B, 0x3594390A): w.put(k, 'Q', name64(name))
    for k in (0x66D9CB52, 'name', 0xD3C717FC, 0x9A77C7C5): w.put(k, 'I', joaat(name))
    g = name64(name + ' guid'); w.put('guid', 'Q', g); w.put('ID', 'Q', g); r = math.dist(lo, hi) / 2
    w.put(LO_, '3f', *lo); w.put(HI_, '3f', *hi); w.put(0xD61872FF, '3f', *[(a + b) / 2 for a, b in zip(lo, hi)]); w.put(0x82E8C5DE, 'f', r); w.put(0xAD5D5B4C, 'f', 8 + r)
def bright_light(out, s, model, state):
    """the light a stock interior gives this ceiling panel, without the planes that cut it"""
    u = lambda f, at: struct.unpack_from('<' + f, s.d, at)[0]
    for _, at in records(s, E):
        if u('I', at + 0x44) == joaat(model) and u('I', at + 0x4C) == state and u('H', at + 0x30) == 1:
            r = u('Q', s.p.ref(u('Q', at + 0x28))[1]); need(s.p.ref(r)[0] == EXT, 'the light of the ceiling panel is not as expected'); n0 = len(out.b.get(LIGHT, b''))
            for k in [k for k in out.memo if k[0] == s.name and k[1] == LIGHT or k == (s.name, *s.p.ref(r), 1)]: out.memo.pop(k)      # each panel its own light
            x = copy(out, s, r); b = out.b[LIGHT]; c = W(s.sch, LIGHT); size = s.sch[LIGHT][0]; n = 8 * s.sch[0xD11E1A9B][0]
            for p in range(n0, len(b), size): b[p + c.off(0x5D5B85C4):p + c.off(0x5D5B85C4) + n] = bytes(n); f = p + c.off('flags'); struct.pack_into('<I', b, f, struct.unpack_from('<I', b, f)[0] & ~0x40000)
            return x
    raise Stop('the light of the ceiling panel is not in the game file it should be in')
def layout(T, out, root):
    """the new data into the data area of the frame: header, description and length stay the game's, so nothing moves across the 64 KiB cut"""
    d = bytearray(T.d); nr, = struct.unpack_from('<H', d, 0x4C); tab = struct.unpack_from('<Q', d, 0x38)[0] - BASE; order = [t for t, *_ in T.p.blocks if t in out.b]; need(set(order) == set(out.b), 'the frame of the definition is not as expected')
    for t, a, n in T.p.blocks: d[a:a + n] = bytes(n)
    d[tab:tab + 16 * nr] = bytes(16 * nr); num = {t: i + 1 for i, t in enumerate(order)}; p = 0x60; pos = {}
    for t, at, ty, off, high in out.fix: struct.pack_into('<Q', out.b[t], at, num[ty] | off << 20 | high << 56)
    for t in sorted(order, key=lambda t: -len(out.b[t])): pos[t] = p; d[p:p + len(out.b[t])] = out.b[t]; p = (p + len(out.b[t]) + 15) // 16 * 16
    need(p <= tab and len(d) == len(T.d), 'the frame of the definition is too small')
    for i, t in enumerate(order): struct.pack_into('<IIQ', d, tab + 16 * i, t, len(out.b[t]), BASE + pos[t])
    struct.pack_into('<H', d, 0x4C, len(order)); struct.pack_into('<Q', d, 0x20, num[root[0]] | root[1] << 20); return bytes(d)

def map_file(room, src, virt):
    """a stock map with one interior in it: ours in its place, everything else out"""
    z = Edit(src, virt); h = z.at(z.u('Q', 0x20)); H = lambda m: h + z.f(HEAD, m); name, arch, at = room['map'], room['room'], room['at']; sets = [int(k, 16) for k in room['sets']]
    z.put('I', H('name'), joaat(name)); z.put('Q', H(0x8BFB6095), name64(name)); z.put('I', H(0x6C0F9C8C), joaat(room['group'])); z.put('4I', H(0x86AAB4BF), 0, 0, 0, 0); z.cut(H(0x75D16ADF), 0)      # no child maps
    for m in (0xE5CDB664, 0x2B52E465, 0x9FA5986C, 0x2F42B680, 0x65876A4D): z.put('Q', H(m), 0)
    for m in (0xA99C4651, 0x9E8D32A0, 0xEC16451D, 0x36C898AA, 0x6E54651D, 0x4C0ACB96): z.put('I', H(m), 0)
    z.put('I', H(0x6A675035), 9)                         # the flags of the stock maps with nothing but an interior (wrong flags crash the game)
    l = z.refs(H(PIECES)); need(z.p.ref(l[0])[0] == INST, 'the pattern map is not as expected'); z.cut(H(PIECES), 1); e = z.at(l[0]); I = lambda m: e + z.f(INST, m)
    z.put('Q', e + 8, name64(name + ' id')); z.put('4f', I('rotation'), 0, 0, 0, 1); z.put('Q', I(0xC8A7B90A), name64(arch)); z.put('I', I(0xA023A02C), joaat(arch)); z.put('Q', I(0x330689B3), name64(arch)); z.put('3f', I('position'), *at); z.cut(I('Extensions'), 0)
    z.put('I', I(0x1F837FB7), len(room['mirrors'])); z.put('I', I(0x951BDD14), 0); z.put('I', I(0xFFEC781A), LAYER); need(z.u('I', I(0x7850BF1A)) == ZONE, 'the zone of the pattern map is not as expected')
    for k in (0xEE70DDD8, 0x4578D050, 0x04407B31, 0x7A9BF9CC, 0x02B246C3): [z.cut(I(k) + 16 * j, 0) for j in range(4)]
    z.cut(I(0x72631399), 0)                              # no objects tied to pieces: else the room crashes on arrival
    # the names of the sets go to the start of their block, over the emptied list of child maps
    k = I(0x53DF8649); t, x = z.p.ref(z.u('Q', k)); bn = z.u('Q', k) & 0xFFFFF; at0 = z.p.blocks[bn - 1][1]; need(t == 0x4A and x - at0 == 12 and len(sets) <= 3, 'the pattern map is not as expected')
    z.put('I', x, sets[0]); z.put('Q', k, bn); [z.put('I', at0 + 4 * i, s) for i, s in enumerate(sets)]; z.cut(k, len(sets))
    f = H(0x9920DC29) + 8; t, a = z.p.ref(z.u('Q', f)); n = z.u('H', f + 8); need(t == 0xBA049770 and n == 16, 'the pattern map is not as expected'); z.d[a:a + 368 * n] = bytes(368 * n); z.cut(f, 0)      # no far copies of the pattern's furniture
    (l0, l1), (c0, c1) = room['loading_box'], room['content_box']; add = lambda v: [a + b for a, b in zip(at, v)]
    for m, v in ((0xDD22821F, add(l0)), (0xA22EA335, add(l1)), (0x1C75BCF1, add(c0)), (0x6D074437, add(c1))): z.put('4f', H(m), *v, v[0])
    return bytes(z.d)

def collision(room, src):
    """a stock collision that is a plain closed box (8 points, 12 triangles, a search tree of 9) at our size, and the disc as a cylinder"""
    LO, HI = room['solid_box']; d = bytearray(src); q = lambda o: struct.unpack_from('<Q', d, o)[0] - BASE; put = lambda o, *v: struct.pack_into('<%df' % len(v), d, o, *v); F = lambda o, n: struct.unpack_from('<%df' % n, d, o); k = q(q(0x70))
    m = [(a + b) / 2 for a, b in zip(LO, HI)]; pad = .001; r = math.dist(HI, m) + .02; step = [((b - a) / 2 + pad) * 2 / 65534 for a, b in zip(LO, HI)]; nv, nt = struct.unpack_from('<2I', d, k + 0xD0); b = q(k + 0x130); nn, cap = struct.unpack_from('<2I', d, b + 0x58)
    need((nv, nt, nn, cap) == (8, 12, 9, 9) and struct.unpack_from('<I', d, k + 0x84)[0] == nv and F(b + 0x40, 3) == F(k + 0x90, 3), 'the pattern of the collision is not as expected')
    for o in (0, k): put(o + 0x14, r); put(o + 0x20, *[v + pad for v in HI]); put(o + 0x30, *[v - pad for v in LO]); put(o + 0x40, *m); put(o + 0x50, *m)
    put(k + 0x90, *step); put(k + 0xA0, *m); put(b, *[v - pad for v in LO]); put(b + 16, *[v + pad for v in HI]); put(b + 32, *m); put(b + 48, *[1 / s for s in step]); put(b + 64, *step)
    # the disc: one cylinder more, its two points and one more leaf in the tree. The longer arrays go to the end of the file, their old places are cleared
    radius, top = room['disc']; step, mid = F(k + 0x90, 3), F(k + 0xA0, 3); pt = lambda p: struct.pack('<3h', *[round((p[i] - mid[i]) / step[i]) for i in range(3)]); old = lambda o, n: (q(o), bytes(d[q(o):q(o) + n])); (tp, tri), (vp, ver), (np, nod) = old(k + 0x88, 16 * nt), old(k + 0xB0, 6 * nv), old(b + 0x50, 16 * nn)
    tri += struct.pack('<HBBfH3H', nv, 0, 4, radius, nv + 1, *[0xFFFF] * 3); ver += pt((0, 0, 0)) + pt((0, 0, top)); s2, m2 = F(b + 0x40, 3), F(b + 0x20, 3); f = lambda v, r: [max(-32768, min(32767, r((v[i] - m2[i]) / s2[i]))) for i in range(3)]
    n0 = struct.unpack_from('<6h2H', nod, 0); need(n0[6:] == (nn, 0), 'the pattern of the collision is not as expected'); root = struct.pack('<6h2H', *n0[:6], nn + 2, 0); leaf = struct.pack('<6h2H', *f((-radius, -radius, 0), math.floor), *f((radius, radius, top), math.ceil), nt, 1)
    for at, n in ((tp, 16 * nt), (vp, 6 * nv), (np, 16 * nn)): d[at:at + n] = bytes(n)
    def end(o, x): d.extend(bytes(-len(d) % 16)); struct.pack_into('<Q', d, o, BASE + len(d)); d.extend(x)
    end(k + 0x88, tri); end(k + 0xB0, ver); end(b + 0x50, root + nod + leaf); d.extend(bytes(-len(d) % 16)); struct.pack_into('<I', d, k + 0x84, nv + 2); struct.pack_into('<2I', d, k + 0xD0, nv + 2, nt + 1); struct.pack_into('<2I', d, b + 0x58, nn + 2, nn + 2); return bytes(d)

def inside_mesh(room, src):
    """the mesh that tells inside from outside: a stock one of a plain box at our size, the numbers of its tree worked out again"""
    lo, hi = room['solid_box']; z = Edit(src); r = z.at(z.u('Q', 0x20)); st = 0xEC238D86; a, n = z.arr(r + z.f(st, ROOMS)); need(n == 1, 'the pattern of the inside mesh is not as expected'); g = a + z.f(0x2A27943C, 0x415DD96E); G = lambda m: z.arr(g + z.f(0x08C010E1, m))
    (vo, nv), (to, nt), (co, nn), (oo, _), (mo, _) = (G(m) for m in (0xC2515038, 0xE4C293EF, 0x3494302F, 0xC618B2B7, 0x4F3FA9F0)); size = lambda t: z.p.structs[t][0]; ts, os_, ms = size(0xD4D0A753), size(0x7A8062AC), size(0x789C82FA)
    tri = [struct.unpack_from('<3' + ('I' if ts == 12 else 'H'), z.d, to + ts * i) for i in range(nt)]; order = [struct.unpack_from('<2' + {4: 'H', 8: 'I'}[os_], z.d, oo + os_ * i) for i in range(nn)]
    v = [struct.unpack_from('<3f', z.d, vo + 16 * i) for i in range(nv)]; mid = [(min(p[k] for p in v) + max(p[k] for p in v)) / 2 for k in range(3)]; v = [tuple(lo[k] if p[k] < mid[k] else hi[k] for k in range(3)) for p in v]
    length = lambda i: 1 if order[i][1] else order[i][0]; kids = lambda i: (i + 1, i + 1 + length(i + 1)); leaves = lambda i: list(range(order[i][0], order[i][0] + order[i][1])) if order[i][1] else [t for c in kids(i) for t in leaves(c)]
    for i, p in enumerate(v): z.put('3f', vo + 16 * i, *p)
    for i in range(nn):                                  # per node: middle and (2 r)^2, area vector, moments
        T = [[v[k] for k in tri[t]] for t in leaves(i)]; ar, ce = [], []
        for p, q, s in T:
            u, w = [q[k] - p[k] for k in range(3)], [s[k] - p[k] for k in range(3)]; ar.append([(u[1] * w[2] - u[2] * w[1]) / 2, (u[2] * w[0] - u[0] * w[2]) / 2, (u[0] * w[1] - u[1] * w[0]) / 2]); ce.append([(p[k] + q[k] + s[k]) / 3 for k in range(3)])
        s = [math.sqrt(sum(x * x for x in n)) for n in ar]; c = [sum(x * y[k] for x, y in zip(s, ce)) / sum(s) for k in range(3)]; far = max(math.dist(p, c) for t in T for p in t); area = [sum(n[k] for n in ar) for k in range(3)]
        z.put('4f', co + 16 * i, *c, (2 * far) ** 2); z.put('4f', mo + ms * i, *area, area[0]); [z.put('4f', mo + ms * i + 16 + 16 * j, *[sum((y[j] - c[j]) * n[k] for n, y in zip(ar, ce)) for k in range(3)], 0) for j in range(3)]
    b0, b1 = [x - .01 for x in lo], [x + .01 for x in hi]
    for o in (r + z.f(st, 0xDE231D21), g + z.f(0x08C010E1, 0x1180F0B8)): z.put('4f', o, *b0, b0[0]); z.put('4f', o + 16, *b1, b1[0])
    return bytes(z.d)

# columns of an archive's table
NAME, HASH, BLOCKS, OLD1, OLD2, ASKED, CHILD, GROUP, BOX, KEYS = 0x73BCB72DCE74F11F, 0xB7076B6245D35FB5, 0x5A9C2ED48D5E0959, 0x658E1EF6E7B629CA, 0x938FA71DA04CF30D, 0xEA2E64902A50E4B8, 0x2B551F38BCA38F34, 0xEACDFB5A68C99445, 0x354D34A2F99040D1, 0x14BB5EE5D9F29CA6
def map_row(room, file, virt):
    """the row of a map file repeats its numbers; the game reads them there first"""
    def fix(t, d):
        need(len(t.rows) == 1 and HASH not in t.rows[0], 'the table of the pattern map is not as expected'); r = t.rows[0]; z = Edit(file, virt); u = lambda f, o: struct.unpack_from('<' + f, d, o); put = lambda f, o, *v: struct.pack_into('<' + f, d, o, *v)
        h = z.at(z.u('Q', 0x20)); g = lambda m, f='3f': struct.unpack_from('<' + f, z.d, h + z.f(HEAD, m)); e = z.at(z.refs(h + z.f(HEAD, PIECES))[0]); I = lambda m, f: struct.unpack_from('<' + f, z.d, e + z.f(INST, m))
        s0, s1, c0, c1 = (g(m) for m in (0xDD22821F, 0xA22EA335, 0x1C75BCF1, 0x6D074437)); at, q = I('position', '3f'), I('rotation', '4f'); key, = I(0xC8A7B90A, 'Q'); jo, = I(0xA023A02C, 'I'); doors, = I(0x1F837FB7, 'I'); idn, = struct.unpack_from('<Q', z.d, e + 8)
        put('Q', r[NAME][0], name64(room['map'])); put('I', r[GROUP][0], joaat(room['group'])); o = r[BLOCKS][0]; a, n = u('2I', o); need(n == 2, 'the table of the pattern map is not as expected')
        for i in range(2):
            k, _, b, l = u('HHII', o + a + 12 * i); need(k == i and l == 104, 'the table of the pattern map is not as expected'); b += o; put('104x', b)
            if k: put('I6f', b, 0x100, s1[1], c0[0], c0[2], s0[1], s0[2], 0); put('I', b + 0x18, g(0x6A675035, 'I')[0]); put('6f', b + 0x24, s1[2], c0[1], c1[1], c1[0], s1[0], c1[2]); put('f', b + 0x3C, s0[0])
            else: put('I2f', b, 0, c0[0], c1[1]); put('4f', b + 0x18, c1[2], c1[0], c0[2], at[2]); put('I2fI3f', b + 0x28, jo, at[0], at[1], doors, q[2], q[3], c0[1]); put('3Q', b + 0x50, key, idn, key)
        put('5I', r[OLD1][0], 0, 0, 0, 0, 0); put('I12f2I', r[OLD1][0] + 20, 9, *s0, *s1, *c0, *c1, 0, 1)      # two columns the game does not read, kept true all the same
        if OLD2 in r: x = r[OLD2][0]; put('QQIIQ3f6f', x, idn, 0, doors, jo, key, *at, *c0, *c1); put('4f', x + 0x44, *q); put('I', x + 0x58, 0)
        if CHILD in r: put('I', r[CHILD][0] + 4, 0)
        x = r[ASKED][0]; _, a, n = u('3I', x); put(f'{n}I', x + a, joaat(room['definition']), *[0] * (n - 1)); put('I', x + 8, 1)      # the definitions the map asks for: ours alone
    return fix
def definition_row(room):
    def fix(t, d): r = t.rows[0]; struct.pack_into('<Q', d, r[NAME][0], name64(room['definition'])); struct.pack_into('<I', d, r[HASH][0], joaat(room['definition']))
    return fix
def solid_rows(room, zbn):
    def fix(t, d):
        for r in t.rows:
            struct.pack_into('<Q', d, r[NAME][0], name64(room['room']))
            if HASH in r: struct.pack_into('<I', d, r[HASH][0], joaat(room['room'])); x = r[KEYS][0]; a, n = struct.unpack_from('<2I', d, x); need(n == 1, 'the table of the pattern collision is not as expected'); struct.pack_into('<Q', d, x + a, name64(room['room']))
            else: struct.pack_into('<6f', d, r[BOX][0], *struct.unpack_from('<3f', zbn, 0x30), *struct.unpack_from('<3f', zbn, 0x20))
    return fix
