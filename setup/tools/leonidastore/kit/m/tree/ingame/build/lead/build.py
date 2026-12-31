"""Own interior, smallest tests (2026-12-24). Everything is made from the player's own game files; nothing here is guessed: the
layouts are proven in cmp2.py / cmp5.py against 626 placed interiors. Run: python -I build.py   (then check.py)
 test A: ws_rooms_a_maps.rpf   = one new map file, the stock salon ds23_har_1 a second time, at A
 test B: ws_rooms_b_maps.rpf + ws_rooms_b_defs.rpf + ws_rooms_b_models.rpf = our own small closed room at B
"""
import os, struct, subprocess, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'store-interior-2', 'tool'))
from pso import Pso
from toc import Toc
from desk_ztyp import joaat, name64
GAME = '@G@'; LEV = GAME + '/levels.rpf'; J = lambda *p: os.path.join(HERE, *p)
V = '@V@'; W = J('tool', 'target', 'release', 'wssign.exe')
A_AT, B_AT = (-220.0, -188.0, -57.0), (-220.0, -268.0, -57.0); REACH = 50.0      # the map loads within REACH m (box) of its place
GROUP = 'ws_rooms'; SALON_MAP, SALON, SALON_DEF = 'ds_23_interior_ds23_har_1_gf_milo_', 'ds23_har_1_gf', 'ds23_har_1'
A_MAP = GROUP + '_interior_ds23_har_1_gf_milo_'; ROOM, ROOM_DEF = 'ws_room_1_gfa', 'ws_room_1'; B_MAP = GROUP + '_interior_ws_room_1_gfa_milo_'
LAYER, ZONE = 0x9BE468C1, 0x7B879430      # the layer most stock interiors carry (453 of 626); the zone of the salon's district
LO, HI = (-2.55, -3.0, 0.0), (2.55, 6.9, 3.6)      # the inside of room B: the salon's own shell
CHAIR, HEAD, INST, ENT, S, P, SET, ARCH = 0x749E2617, 0xD3593FA6, 0x09CC28BE, 0xCE501483, 0x10506455, 0x995072CA, 0xD6A799F9, 0x82D6FC83
def cat(path):
    r = subprocess.run([V, 'cat', path], capture_output=True)
    if r.returncode or not r.stdout: sys.exit('STOP: cannot read ' + path + r.stderr.decode())
    return r.stdout
class Edit:
    """writes values into a PSO file in place: no byte moves, so the game's own block layout stays as it is"""
    def __init__(s, d, virt=None): s.d = bytearray(d); s.p = Pso(bytes(d), virt)
    def u(s, f, o): return struct.unpack_from('<' + f, s.d, o)[0]
    def put(s, f, o, *v): struct.pack_into('<' + f, s.d, o, *v)
    def at(s, ref): return s.p.ref(ref)[1]
    def f(s, st, m): 
        o = s.p.off(st, m if isinstance(m, int) else joaat(m)); assert o is not None, (hex(st), m); return o
    def arr(s, o): return (s.at(s.u('Q', o)), s.u('H', o + 8)) if s.u('H', o + 8) else (None, 0)
    def refs(s, o): a, n = s.arr(o); return [s.u('Q', a + 8 * i) for i in range(n)]
    def cut(s, o, n): s.put('HH', o + 8, n, n) if n else s.put('QII', o, 0, 0, 0)
def make_map(src, virt, name, arch, at, lo, hi, doors, sets, keep_rt):
    z = Edit(src, virt); h = z.at(z.u('Q', 0x20)); H = lambda m: h + z.f(HEAD, m)
    z.put('I', H('name'), joaat(name)); z.put('Q', H(0x8BFB6095), name64(name)); z.put('I', H(0x6C0F9C8C), joaat(GROUP))
    z.put('4I', H(0x86AAB4BF), 0, 0, 0, 0); z.cut(H(0x75D16ADF), 0)                      # no child maps (far view, far lamps)
    for m in (0xE5CDB664, 0x2B52E465, 0x9FA5986C, 0x2F42B680, 0x65876A4D): z.put('Q', H(m), 0)
    for m in (0xA99C4651, 0x9E8D32A0, 0xEC16451D, 0x36C898AA, 0x6E54651D, 0x4C0ACB96): z.put('I', H(m), 0)
    z.put('I', H(0x6A675035), 9)                                                         # as the stock maps with nothing but the interior
    l = z.refs(H(0xCCAB9307)); assert z.p.ref(l[0])[0] == INST; z.cut(H(0xCCAB9307), 1); e = z.at(l[0]); E = lambda m: e + z.f(INST, m)
    z.put('Q', e + 8, name64(name + ' id')); z.put('4f', E('rotation'), 0, 0, 0, 1); z.put('Q', E(0xC8A7B90A), name64(arch)); z.put('I', E(0xA023A02C), joaat(arch))
    z.put('Q', E(0x330689B3), name64(arch)); z.put('3f', E('position'), *at); z.cut(E('Extensions'), 0); z.put('I', E(0x1F837FB7), doors); z.put('I', E(0x951BDD14), 0)
    z.put('I', E(0xFFEC781A), LAYER); assert z.u('I', E(0x7850BF1A)) == ZONE      # layer and zone: the pair must stand in chunk 7 of the archive's table
    a, n = z.arr(E(0x53DF8649)); assert n >= len(sets)
    for i, x in enumerate(sets): z.put('I', a + 4 * i, x)
    z.cut(E(0x53DF8649), len(sets))
    if not keep_rt:
        for k in (0xEE70DDD8, 0x4578D050, 0x04407B31, 0x7A9BF9CC, 0x02B246C3):
            for j in range(4): z.cut(E(k) + 16 * j, 0)
    box = [c + p for c, p in zip(lo, at)], [c + p for c, p in zip(hi, at)]
    for m, v in ((0xDD22821F, [p - REACH for p in at]), (0xA22EA335, [p + REACH for p in at]), (0x1C75BCF1, box[0]), (0x6D074437, box[1])): z.put('4f', H(m), *v, v[0])
    return bytes(z.d)
def make_def(src):
    """the salon's definition cut down, under our name: floor and walls, lamps, ceiling, one mirror with its opening, one chair in its set"""
    z = Edit(src); inside = [r for r in z.refs(z.at(z.u('Q', 0x20)) + z.f(0xD98BB561, 0x018A3B1B)) if z.p.ref(r)[0] == S]; assert len(inside) == 1
    o = z.at(inside[0]); O = lambda m: o + z.f(S, m); assert z.u('I', O('name')) == joaat(SALON)
    z.put('Q', O(0x8BFB6095), name64(ROOM)); [z.put('I', O(m), joaat(ROOM)) for m in (0x66D9CB52, 'name', 0xD3C717FC)]
    old = z.u('Q', O('guid')); assert z.u('Q', O('ID')) == old; new = name64(ROOM + ' guid'); z.put('Q', O('guid'), new); z.put('Q', O('ID'), new)
    e = z.refs(O(0xCCAB9307)); model = lambda r: z.u('I', z.at(r) + z.f(ENT, 0xA023A02C)); pos = lambda r: struct.unpack_from('<3f', z.d, z.at(r) + z.f(ENT, 'position'))
    want = ['ds23_har_1_gf_shop_shl', 'ds23_har_1_detail', 'ds23_har_1_gf_shop_lp', 'dn23_har_1_green_ceiling', 'prop_am_light_pendant_orb_02a', 'mint_am_mirror_wall_05a']
    pick = [min((r for r in e if model(r) == joaat(w)), key=lambda r: abs(pos(r)[1] - 1.02) + abs(pos(r)[0] - 1.57)) for w in want]
    a, _ = z.arr(O(0xCCAB9307))
    for i, r in enumerate(pick): z.put('Q', a + 8 * i, r); z.put('Q', z.at(r) + 8, name64(f'{ROOM} piece {i}'))
    z.cut(O(0xCCAB9307), len(pick))
    a, n = z.arr(O(0xCD20D7A8)); assert n == 2; size = z.p.structs[0x0B1811F1][0]
    for i in range(2):
        r = a + size * i; b, k = z.arr(r + z.f(0x0B1811F1, 0x8E05312C)); z.put('I', r + z.f(0x0B1811F1, 0x41E225B3), 1)
        if i:
            z.put('I', r + z.f(0x0B1811F1, 'name'), joaat('ws_room'))
            for j in range(len(pick)): z.put('I', b + 4 * j, j)
        z.cut(r + z.f(0x0B1811F1, 0x8E05312C), len(pick) if i else 0)
    a, _ = z.arr(O(0x89F7E992)); assert z.u('I', a + 16) & 4; z.put('Q', a, name64(ROOM + ' mirror')); z.cut(O(0x89F7E992), 1)
    c, _ = z.arr(a + z.f(P, 0x4F42AEB3))                                                 # the opening only over our one mirror
    for i in range(4): x, y, h = struct.unpack_from('<3f', z.d, c + 16 * i); z.put('f', c + 16 * i + 4, 0.55 if y < 3 else 1.49)
    a, n = z.arr(O(0x45BCB930)); assert n == 1 and z.u('I', a + z.f(SET, 'name')) == CHAIR; b, _ = z.arr(a + z.f(SET, 0xCCAB9307)); z.put('Q', z.at(z.u('Q', b)) + 8, name64(ROOM + ' chair'))
    z.cut(a + z.f(SET, 0xCCAB9307), 1); z.cut(a + z.f(SET, 0xDDFC2211), 1); assert z.u('I', z.arr(a + z.f(SET, 0xDDFC2211))[0]) == 1
    return bytes(z.d)
def make_box(src):
    """int_igm_1's collision, a plain closed box (8 points, 12 triangles), at our size. Points and tree are 16-bit steps of the box"""
    d = bytearray(src); q = lambda o: struct.unpack_from('<Q', d, o)[0] - 0x50000000; put = lambda o, *v: struct.pack_into('<%df' % len(v), d, o, *v)
    F = lambda o, n: struct.unpack_from('<%df' % n, d, o); assert struct.unpack_from('<H', d, 0x98)[0] == 1; k = q(q(0x70))
    m = [(a + b) / 2 for a, b in zip(LO, HI)]; half = [(b - a) / 2 for a, b in zip(LO, HI)]; pad = .001; r = math.dist(HI, m) + .02
    for b in (0, k):
        put(b + 0x14, r); put(b + 0x20, *[v + pad for v in HI]); put(b + 0x30, *[v - pad for v in LO]); put(b + 0x40, *m); put(b + 0x50, *m)
    step = [(h + pad) * 2 / 65534 for h in half]; t = q(k + 0x138 + 0x10 - 0x10) if False else None
    old = F(k + 0x90, 4); assert all(abs(old[i] * 65534 / 2 - (111.001, 32.001, 12.001)[i]) < .01 for i in range(3)), old
    put(k + 0x90, *step); put(k + 0xA0, *m)
    b = next(i for i in range(0, len(d) - 64, 16) if i > k + 0x100 and F(i + 0x40, 3) == old[:3] and abs(F(i + 0x30, 1)[0] - 65534 / 222.002) < .05)      # the tree's own box
    put(b, *[v - pad for v in LO]); put(b + 16, *[v + pad for v in HI]); put(b + 32, *m); put(b + 48, *[1 / s for s in step]); put(b + 64, *step)
    return bytes(d)
def solid(v, tri, nodes, order):
    """the numbers of an inside-test tree: per node middle + (2 r)^2, area vector, moments"""
    rng = []
    def leaves(i):
        skip, cnt = order[i]
        return list(range(skip, skip + cnt)) if cnt else [t for c in kids(i) for t in leaves(c)]
    def size(i): return 1 if order[i][1] else order[i][0]
    def kids(i): return (i + 1, i + 1 + size(i + 1))
    for i in range(nodes):
        T = [[v[k] for k in tri[t]] for t in leaves(i)]; ar = []; ce = []
        for a, b, c in T:
            u = [b[k] - a[k] for k in range(3)]; w = [c[k] - a[k] for k in range(3)]
            ar.append([(u[1] * w[2] - u[2] * w[1]) / 2, (u[2] * w[0] - u[0] * w[2]) / 2, (u[0] * w[1] - u[1] * w[0]) / 2]); ce.append([(a[k] + b[k] + c[k]) / 3 for k in range(3)])
        s = [math.sqrt(sum(x * x for x in n)) for n in ar]; mid = [sum(x * c[k] for x, c in zip(s, ce)) / sum(s) for k in range(3)]; far = max(math.dist(p, mid) for t in T for p in t)
        rng.append((mid + [(2 * far) ** 2], [sum(n[k] for n in ar) for k in range(3)], [[sum((c[j] - mid[j]) * n[k] for n, c in zip(ar, ce)) for k in range(3)] for j in range(3)]))
    return rng
def make_inside(src, lo, hi, write=True):
    z = Edit(src); r = z.at(z.u('Q', 0x20)); st = 0xEC238D86; a, n = z.arr(r + z.f(st, 0xCD20D7A8)); assert n == 1; g = a + z.f(0x2A27943C, 0x415DD96E); G = lambda m: z.arr(g + z.f(0x08C010E1, m))
    vo, nv = G(0xC2515038); to, nt = G(0xE4C293EF); co, nn = G(0x3494302F); oo, _ = G(0xC618B2B7); mo, _ = G(0x4F3FA9F0); ts = z.p.structs[0xD4D0A753][0]
    v = [struct.unpack_from('<3f', z.d, vo + 16 * i) for i in range(nv)]; tri = [tuple(struct.unpack_from('<3' + {6: 'H', 8: 'H', 12: 'I'}[ts], z.d, to + ts * i)) for i in range(nt)]
    os_ = z.p.structs[0x7A8062AC][0]; order = [struct.unpack_from('<2' + {4: 'H', 8: 'I'}[os_], z.d, oo + os_ * i) for i in range(nn)]; ms = z.p.structs[0x789C82FA][0]
    if write: v = [tuple(lo[k] if p[k] < (0, 0, 12)[k] else hi[k] for k in range(3)) for p in v]
    num = solid(v, tri, nn, order)
    if not write: return num, [(struct.unpack_from('<4f', z.d, co + 16 * i), struct.unpack_from('<%df' % (ms // 4), z.d, mo + ms * i)) for i in range(nn)]
    for i, p in enumerate(v): z.put('3f', vo + 16 * i, *p)
    for i, (c, ar, m) in enumerate(num):
        z.put('4f', co + 16 * i, *c); z.put('4f', mo + ms * i, *ar, ar[0])
        for j in range(3): z.put('4f', mo + ms * i + 16 + 16 * j, *m[j], 0)
    b = [x - .01 for x in lo], [x + .01 for x in hi]
    for o in (r + z.f(st, 0xDE231D21), g + z.f(0x08C010E1, 0x1180F0B8)): z.put('4f', o, *b[0], b[0][0]); z.put('4f', o + 16, *b[1], b[1][0])
    return bytes(z.d)
NAME, HASH, BL, VLD, VL2, EA, CHILD, GRP, BOX, KEYS = 0x73BCB72DCE74F11F, 0xB7076B6245D35FB5, 0x5A9C2ED48D5E0959, 0x658E1EF6E7B629CA, 0x938FA71DA04CF30D, 0xEA2E64902A50E4B8, 0x2B551F38BCA38F34, 0xEACDFB5A68C99445, 0x354D34A2F99040D1, 0x14BB5EE5D9F29CA6
def archive(out, inner, items, fix):
    """items: (pattern name, type, bytes, virtual size); fix(toc, bytes) writes our names and numbers into the clear table"""
    a = [W, 'make', LEV, '%016x' % name64(inner), out]
    for i, (n, ty, b, virt) in enumerate(items):
        f = J('src', os.path.basename(out) + '.%d.bin' % i); open(f, 'wb').write(b); a.append('%016x@%d=%s=%d' % (name64(n), ty, f, virt))
    r = subprocess.run(a, capture_output=True, text=True); print(r.stdout.strip() or r.stderr.strip())
    if r.returncode: sys.exit('STOP: wssign make')
    d = bytearray(open(out, 'rb').read()); t = Toc(bytes(d)); assert 1 not in t.ch and d[0x2E] >> 1 == 0, 'the table is not in clear'
    fix(t, d); open(out, 'wb').write(d)
def map_row(name, arch_def, file, virt):
    def fix(t, d):
        assert len(t.rows) == 1; r = t.rows[0]; z = Edit(file, virt); u = lambda f, o: struct.unpack_from('<' + f, d, o); put = lambda f, o, *v: struct.pack_into('<' + f, d, o, *v)
        h = z.at(z.u('Q', 0x20)); g = lambda m, f='3f': struct.unpack_from('<' + f, z.d, h + z.f(HEAD, m)); e = z.at(z.refs(h + z.f(HEAD, 0xCCAB9307))[0]); E = lambda m, f: struct.unpack_from('<' + f, z.d, e + z.f(INST, m))
        s0, s1, c0, c1 = (g(m) for m in (0xDD22821F, 0xA22EA335, 0x1C75BCF1, 0x6D074437)); at = E('position', '3f'); q = E('rotation', '4f'); key, = E(0xC8A7B90A, 'Q'); jo, = E(0xA023A02C, 'I'); idn, = struct.unpack_from('<Q', z.d, e + 8)
        assert HASH not in r; put('Q', r[NAME][0], name64(name)); put('I', r[GRP][0], joaat(GROUP))
        o = r[BL][0]; a, n = u('2I', o); assert n == 2
        for i in range(2):
            k, _, b, l = u('HHII', o + a + 12 * i); assert k == i and l == 104; b += o; put('104x', b)
            if k: 
                put('I6f', b, 0x100, s1[1], c0[0], c0[2], s0[1], s0[2], 0); put('I', b + 0x18, g(0x6A675035, 'I')[0]); put('6f', b + 0x24, s1[2], c0[1], c1[1], c1[0], s1[0], c1[2]); put('f', b + 0x3C, s0[0])
            else:
                put('I2f', b, 0, c0[0], c1[1]); put('4f', b + 0x18, c1[2], c1[0], c0[2], at[2]); put('I2fI3f', b + 0x28, jo, at[0], at[1], E(0x1F837FB7, 'I')[0], q[2], q[3], c0[1]); put('3Q', b + 0x50, key, idn, key)
        # two columns the game does not read, kept true all the same
        put('5I', r[VLD][0], 0, 0, 0, 0, 0); put('I12f2I', r[VLD][0] + 20, 9, *s0, *s1, *c0, *c1, 0, 1)
        if VL2 in r: x = r[VL2][0]; put('QQIIQ3f6f', x, idn, 0, E(0x1F837FB7, 'I')[0], jo, key, *at, *c0, *c1); put('4f', x + 0x44, *q); put('I', x + 0x58, 0)
        if CHILD in r: put('II', r[CHILD][0], u('I', r[CHILD][0])[0], 0)
        x = r[EA][0]; _, a, n = u('3I', x); a += x; l = list(u('%dI' % n, a)); assert joaat(SALON_DEF) in l; l[l.index(joaat(SALON_DEF))] = joaat(arch_def); put('%dI' % n, a, *l)
    return fix
def build():
    src = cat(LEV + '/levels/americas/map/environment/island_01/city/downtown_south/ds_metadata.rpf/' + SALON_MAP + '.zmap'); virt = 0x6AB0; assert len(src) == 0x6AB0 + 0x700, (len(src), hex(virt))
    ztyp = cat(LEV + '/levels/americas/interiors/unique/ds_interiors_metadata.rpf/ds23_har_1.ztyp'); I = LEV + '/levels/americas/interiors/instanced/int_igm_interiors.rpf/int_igm_1_gfa_bespoke'
    z = Edit(ztyp); o = z.at([r for r in z.refs(z.at(z.u('Q', 0x20)) + z.f(0xD98BB561, 0x018A3B1B)) if z.p.ref(r)[0] == S][0]); box = [struct.unpack_from('<3f', z.d, o + z.f(S, m)) for m in (0xD9EF8236, 0xE78AA618)]; print('salon box', box)
    DS = 'levels/americas/map/environment/island_01/city/downtown_south/ds_metadata'; IG = 'levels/americas/interiors/instanced/int_igm_interiors'
    a = make_map(src, virt, A_MAP, SALON, A_AT, *box, 4, [CHAIR], True); b = make_map(src, virt, B_MAP, ROOM, B_AT, *box, 1, [CHAIR], False)
    archive(J('out', 'ws_rooms_a_maps.rpf'), DS, [(SALON_MAP, 73, a, virt)], map_row(A_MAP, SALON_DEF, a, virt))
    archive(J('out', 'ws_rooms_b_maps.rpf'), DS, [(SALON_MAP, 73, b, virt)], map_row(B_MAP, ROOM_DEF, b, virt))
    d = make_def(ztyp)
    def fd(t, y): r = t.rows[0]; struct.pack_into('<Q', y, r[NAME][0], name64(ROOM_DEF)); struct.pack_into('<I', y, r[HASH][0], joaat(ROOM_DEF))
    archive(J('out', 'ws_rooms_b_defs.rpf'), IG + '_metadata', [('int_igm_1', 74, d, len(d))], fd)
    zbn, zmt = make_box(cat(I + '.zbn')), make_inside(cat(I + '.zmt'), LO, HI)
    def fm(t, y):
        for r in t.rows:
            struct.pack_into('<Q', y, r[NAME][0], name64(ROOM))
            if HASH in r: struct.pack_into('<I', y, r[HASH][0], joaat(ROOM)); x = r[KEYS][0]; a, n = struct.unpack_from('<2I', y, x); assert n == 1; struct.pack_into('<Q', y, x + a, name64(ROOM))
            else: struct.pack_into('<6f', y, r[BOX][0], *struct.unpack_from('<3f', zbn, 0x30), *struct.unpack_from('<3f', zbn, 0x20))
    archive(J('out', 'ws_rooms_b_models.rpf'), IG, [('int_igm_1_gfa_bespoke', 6, zbn, len(zbn)), ('int_igm_1_gfa_bespoke', 11, zmt, len(zmt))], fm)
if __name__ == '__main__': build()
