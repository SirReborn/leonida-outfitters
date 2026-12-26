"""Leonida Outfitters: the list that makes our own body pictures (contact lenses, nail designs) known to the game (METAPED_ASSETS, PSIN root 1EDEE47E, maps 1, 2 and 3).
A part of the body whose picture stands in no such list, and which has no garment preset, is not drawn at all (exe 0x2790680 -> 0x257FF60).
  python -I picture_list.py <pattern list of the game> <our store.ttpf> <pictures.tsv> <out.zmt>
pictures.tsv: name64 of the picture in the store <tab> its name <tab> mean color RRGGBB, or "shine" for a picture that only a material names (no row of its own);
"normal" in place of the color = a normal map (map 2), which a wear state's third field names;
a material: name64 <tab> its name <tab> material <tab> name64 of its shine picture <tab> name64 of its second picture (one of the game's, named only).
A wear state's fourth field names a MATERIAL, not a picture: the material's row names the pictures by role (179EB44A = shine: red metal, green rough).
The pattern lends only the file's own description of its structures; every row is ours. The pictures of the store and of the tsv must be the same ones."""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'npcbags')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bag_register as R
from h64 import name64
from psin import Psin
SHINE, SECOND, ROLES = 0x179EB44A, 0x4CF41EF4, 0x103
def names(store):
    "name64 of every picture in a .ttpf"
    with open(store, 'rb') as f:
        assert f.read(4) == b'RDS5', store; n, _ = struct.unpack('<IQ', f.read(12)); f.seek((struct.unpack('<Q', f.read(8))[0] & 0xffffff) << 8); m, _, t, _ = struct.unpack('<4sIII', f.read(16)); assert m == b'ETPF', store
        f.seek(16 * t, 1); return struct.unpack(f'<{t}Q', f.read(8 * t))
def color(h): return 0xFF000000 | int(h[4:6], 16) << 16 | int(h[2:4], 16) << 8 | int(h[:2], 16)      # FF, B, G, R: as in the game's rows of eye pictures
def lines(p): return [l.rstrip('\r\n').split('\t') for l in open(p, encoding='utf-8') if l.strip() and l[0] != '#']
def read(p):
    "{picture: (name, color or shine)}, {material: (name, shine picture, second picture)}"
    T, M = {}, {}
    for r in lines(p):
        k = int(r[0], 16); assert k not in T and k not in M, 'twice in pictures.tsv: ' + r[1]
        if r[2] == 'material': M[k] = (r[1], int(r[3], 16), int(r[4], 16))
        else: assert len(r) == 3; T[k] = (r[1], r[2])
    return T, M
def build(pattern, rows, mats, normals=()):
    """rows = {name64: color u32}, mats = {name64: (shine picture, second picture)}, normals = name64 of normal maps -> the file"""
    p = Psin(pattern); R.shape(p, {R.ROOT: 80, 0x100: 96, R.GROUP: 1552, **({ROLES: 16} if mats else {})})
    n, a = R.table({k: struct.pack('<11Q', 1, 0, 0, k, 1, 0, 0, 1, 0, 0, c) for k, c in rows.items()}, 96); M = {1: (n, len(rows), 0)}; blocks = [(R.GROUP, a)]
    if normals:
        n, c = R.table({k: struct.pack('<11Q', 1, 0, 0, k, 1, 0, 0, 1, 0, 0, 0) for k in normals}, 96); M[2] = (n, len(normals), len(a)); a += c; blocks = [(R.GROUP, a)]
    if mats:
        roles, v = b'', {}
        for k in sorted(mats): v[k] = struct.pack('<11Q', 1, 0, 0, k, 1, 0, 0, 1, Psin.mkref(1, len(roles)), 2 << 16 | 2, 0); roles += struct.pack('<IIQIIQ', SHINE, 0, mats[k][0], SECOND, 0, mats[k][1])
        n, b = R.table(v, 96); M[3] = (n, len(mats), len(a)); blocks = [(R.GROUP, a + b), (ROLES, roles)]
    return R.finish(p, blocks, M)
def back(data):
    "({name64: color}, {name64: (shine picture, second picture)}, {normal maps}), found the way the game looks (group = bits above the lowest seven, then control byte)"
    p = Psin(data); i = next(i for i, b in enumerate(p.blocks) if b[0] == R.ROOT); assert all(struct.unpack_from('<IIQ', p.bdata[i], 16 * m) == (0, 0, 0) for m in (0, 4)); res = []
    for m in (1, 3, 2):
        n, c, ref = struct.unpack_from('<IIQ', p.bdata[i], 16 * m); out = {}; res.append(out)
        if not n: assert not c; continue
        b, o = p.ref(ref); d = p.bdata[b]
        for g in range(n):
            q = o + g * 1552
            for s in range(16):
                if d[q + s] < 128:
                    v = struct.unpack_from('<12Q', d, q + 16 + 96 * s); assert v[0] == v[4] and v[0] & 127 == d[q + s] and (v[0] >> 7) % n == g and v[1:4] + v[5:9] == (1, 0, 0, 1, 0, 0, 1)
                    if m == 1: assert v[9:11] == (0, 0); out[v[0]] = v[11]; continue
                    if m == 2: assert v[9:] == (0, 0, 0); out[v[0]] = 0; continue
                    assert v[10:] == (2 << 16 | 2, 0); rb, ro = p.ref(v[9]); r = struct.unpack_from('<IIQIIQ', p.bdata[rb], ro); assert p.blocks[rb][0] == ROLES and (r[0], r[1], r[3], r[4]) == (SHINE, 0, SECOND, 0); out[v[0]] = (r[2], r[5])
        assert len(out) == c
    return res[0], res[1], set(res[2])
def main(pattern, store, tsv, out):
    T, M = read(tsv); assert set(T) == set(names(store)), 'the store and pictures.tsv name other pictures'; assert all(name64(n[0]) == k for k, n in [*T.items(), *M.items()]), 'a name does not give its number'
    shine = {k for k, (_, c) in T.items() if c == 'shine'}; assert shine == {a for _, a, _ in M.values()}, 'a shine picture no material names, or a material without its picture'
    normals = {k for k, (_, c) in T.items() if c == 'normal'}; rows = {k: color(c) for k, (_, c) in T.items() if k not in shine | normals}; mats = {k: (a, b) for k, (_, a, b) in M.items()}; d = bytes(build(open(pattern, 'rb').read(), rows, mats, normals)); assert back(d) == (rows, mats, normals), 'reads back otherwise'
    open(out, 'wb').write(d); print(len(rows), 'pictures and', len(mats), 'materials and', len(normals), 'normal maps in the list', len(d), 'bytes')
if __name__ == '__main__': main(*sys.argv[1:])
