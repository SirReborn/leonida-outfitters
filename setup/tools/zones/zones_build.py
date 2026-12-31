"""zones_build.py <shapes.zmt> <layers.zmt> <manifest.zmt> <zones.json> <out folder>     the areas of our store as three small files of the game's own form

shapes, layers, manifest: the player's own game files (they are only the form; nothing of the game's is shipped). What is in them for us is our own
numbers from zones.json. Only shapes reachable from the root count: the list of shapes is cut to ours and every other shape is cleared.
Every place that is written is checked first; a game file that is not as expected stops with a message and nothing is written.
Needs psin.py (tools/psinw of the setup) beside it or in PSINW."""
import json, math, os, struct, sys
for d in (os.environ.get('PSINW'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'psinw')):
    if d and os.path.isdir(d): sys.path.insert(0, d)
from psin import Psin, u16, u32, u64

NODE, BOX, ROLE, WHO, ROLEV = 0xB55501C9, 0x101F5ED6, 0x96AB858F, 0x927A23DF, 0x1C9B2A2C
PUBLIC, RESTRICTED = 0xBC176B53, 0x16122FC4
MAIN = 0x113A2F4E           # a game shop: public, with the table of who reacts there (guard, shopkeeper, staff)
PLAIN = (0x826C3CA7, 0x69100D61, 0x70EAF135)      # its off-limits boxes: one component, in the shop's group
ROWS, ROWLEN = [2, 4, 11], 64      # guard, shopkeeper, staff


def need(ok, what):
    if not ok: sys.exit(f'STOP: the game file is not as expected ({what})')


def joaat(t):
    h = 0
    for c in t.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def world(z, x, y, h):
    c, s = math.cos(math.radians(z['turn'])), math.sin(math.radians(z['turn'])); a = z['at']
    return a[0] + x * c - y * s, a[1] + x * s + y * c, a[2] + h


def bounds(z):
    p = [world(z, x, y, h) for q in z['zones'] for x in q['x'] for y in q['y'] for h in q['z']]
    return [min(v[i] for v in p) for i in range(3)], [max(v[i] for v in p) for i in range(3)]


def shapes(src, z):
    p = Psin(open(src, 'rb').read()); rb, ro = p.ref(p.root_ref); r = p.bdata[rb]
    need(p.blocks[rb][0] == 0xD52B2D2F, 'root')
    n, cap, ref = u32(r, ro + 0x10), u32(r, ro + 0x14), u64(r, ro + 0x18); nb, no = p.ref(ref); d = p.bdata[nb]
    need(p.blocks[nb][0] == NODE and n == cap and no == 0 and len(d) == 224 * n and n >= 6, 'list of shapes')
    row = {u32(d, 224 * i + 0x10): bytes(d[224 * i:224 * i + 224]) for i in range(n)}
    def comps(q):
        k = u32(q, 0x20); lb, lo = p.ref(u64(q, 0x28)); return [p.ref(u64(p.bdata[lb], lo + 8 * i)) for i in range(k)]
    def geo(q): return p.ref(u64(q, 0x18))
    def kinds(q): return [p.blocks[b][0] for b, _ in comps(q)]
    # rows we may use: the shop, its three boxes, and two more plain boxes of the file, each with everything of its own
    need(MAIN in row and all(k in row for k in PLAIN), 'the shop used as a form')
    plain = [k for k, q in row.items() if kinds(q) == [ROLE] and p.blocks[geo(q)[0]][0] == BOX]
    order = [k for k in PLAIN if k in plain] + [k for k in plain if k not in PLAIN]
    need(sorted(kinds(row[MAIN])) == sorted([ROLE, WHO]) and len(order) >= 6, 'its parts')
    ours = z['zones']; need(not ours[0]['off'] and len(ours) <= len(order), 'zones.json')
    spare = geo(row[order[len(ours) - 1]])      # the shop's own form is a polygon: it gets the box of a row that is not used
    pick = [(MAIN, spare)] + [(k, geo(row[k])) for k in order[:len(ours) - 1]]
    group = joaat(ours[0]['name']); new = bytearray(); seen = set()
    for q, (k, g) in zip(ours, pick):
        b = bytearray(row[k]); need(g not in seen, 'a box of its own'); seen.add(g)
        struct.pack_into('<IIQ', b, 0x10, joaat(q['name']), joaat(q['name'] + ' id'), p.mkref(g[0], g[1], u64(row[order[0]], 0x18)))
        e = p.bdata[g[0]]; mid = world(z, *(sum(q[a]) / 2 for a in 'xyz')); half = [(q[a][1] - q[a][0]) / 2 for a in 'xyz']
        struct.pack_into('<4f', e, g[1] + 0x10, *mid, mid[0]); struct.pack_into('<4f', e, g[1] + 0x20, 0, 0, math.radians(z['turn']), 0); struct.pack_into('<4f', e, g[1] + 0x30, *half, half[0])
        for cb, co in comps(b):
            c = p.bdata[cb]; need((cb, co) not in seen, 'a part of its own'); seen.add((cb, co))
            if p.blocks[cb][0] == ROLE:
                vb, vo = p.ref(u64(c, co + 8)); need(u16(c, co + 0x10) == 1 and p.blocks[vb][0] == ROLEV and u32(p.bdata[vb], vo + 0x10) in (PUBLIC, RESTRICTED), 'role')
                struct.pack_into('<I', p.bdata[vb], vo + 0x10, RESTRICTED if q['off'] else PUBLIC); struct.pack_into('<I', c, co + 0x18, group)
            else:
                tb, to = p.ref(u64(c, co + 0x38)); need(u32(c, co + 8) == MAIN and u16(c, co + 0x40) == len(ROWS) and [u32(p.bdata[tb], to + ROWLEN * i) for i in range(len(ROWS))] == ROWS, 'who reacts'); struct.pack_into('<I', c, co + 8, group)
        new += b
    d[:] = new; name = joaat(z['block'])
    struct.pack_into('<I', r, ro + 8, name); struct.pack_into('<II', r, ro + 0x10, len(ours), len(ours)); p.blocks[nb][1] = len(d)
    return p.build()


def layer(src, z):
    p = Psin(open(src, 'rb').read()); rb, ro = p.ref(p.root_ref); r = p.bdata[rb]; need(p.blocks[rb][0] == 0x5852702F, 'layers')
    ref, n = u64(r, ro), u16(r, ro + 8); b, o = p.ref(ref); d = p.bdata[b]; old = 'default/businesslongrangestream/business_TR_KYL_Key_Lento'
    at = [o + 320 * i for i in range(n) if bytes(d[o + 320 * i:o + 320 * i + 256]).split(b'\0')[0].decode() == old + '.pso.meta']; need(len(at) == 1, 'layer'); k = at[0]
    need(u32(d, k + 0x104) == joaat(old) and u32(d, k + 0x108) == 2 and struct.unpack_from('<f', d, k + 0x130)[0] == 1000.0, 'layer values')
    lo, hi = bounds(z); fn = (z['block'] + '.pso.meta').encode(); one = bytearray(d[k:k + 320])
    one[:256] = fn + b'\0' * (256 - len(fn)); struct.pack_into('<II', one, 0x100, joaat(z['world'] + '/' + z['block']), joaat(z['block']))
    struct.pack_into('<4f', one, 0x110, *lo, lo[0]); struct.pack_into('<4f', one, 0x120, *hi, hi[0])
    d[:] = one; p.blocks[b][1] = len(d); struct.pack_into('<QHH', r, ro, p.mkref(b, 0, ref), 1, 1)
    return p.build()


def manifest(src, z):
    p = Psin(open(src, 'rb').read()); rb, ro = p.ref(p.root_ref); r = p.bdata[rb]; need(p.blocks[rb][0] == 0xB00FFAFC, 'manifest')
    ref, n = u64(r, ro + 8), u16(r, ro + 16); b, o = p.ref(ref); d = p.bdata[b]
    at = [o + 280 * i for i in range(n) if bytes(d[o + 280 * i + 0x14:o + 280 * i + 0x114]).split(b'\0')[0] == b'default.pso.meta']; need(len(at) == 1, 'manifest row'); k = at[0]
    need(d[k + 0xC] == 1, 'manifest values'); one = bytearray(d[k:k + 280]); struct.pack_into('<I', one, 0x114, joaat(z['world'] + '/default'))
    d[:] = one; p.blocks[b][1] = len(d); struct.pack_into('<I', r, ro, joaat(z['world'])); struct.pack_into('<QHH', r, ro + 8, p.mkref(b, 0, ref), 1, 1)
    return p.build()


if __name__ == '__main__':
    if len(sys.argv) != 6: sys.exit(__doc__)
    s, l, m, j, out = sys.argv[1:]; z = json.load(open(j, encoding='utf-8')); made = {'block.zmt': shapes(s, z), 'default.zmt': layer(l, z), 'layermanifest.zmt': manifest(m, z)}
    os.makedirs(out, exist_ok=True)
    for n, b in made.items(): open(os.path.join(out, n), 'wb').write(b)
    print(f"{len(z['zones'])} areas of our store, {sum(q['off'] for q in z['zones'])} off limits, in {z['world']}")
