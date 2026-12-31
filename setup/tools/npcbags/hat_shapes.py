"""Leonida Outfitters: hats of ours hold the hair under them. Every hat of the game has a row in a map (model name -> hidden hair shape); a hat with a
new name has none, and hair comes through. The game looks through every map it has loaded (0x694620), so ours is a small map of its own beside the
game's: data/ws_hat_shapes.rpf in data.rpf, one entry, named in changesets/ccs_core_anim_early.meta behind the game's three maps, as the game's own
minigame pack brings one. The game's maps stay as they are. Row of the entry: a copy of the row of the vehicles map (player's own packs.rpf), with our name.
hat_shapes.tsv: model, shape file of the game, piece, 17 numbers (19 with margins). With numbers the hat gets a shape file OF ITS OWN: the game's file read from the
player's packs.rpf, only places, turns and ellipsoid size written over (none of it is shipped), in data/ws_hat_shape_files.rpf. Without, the game's file is named.
Why: a file holds two bodies that keep hair IN (kinds 0x10 and up): a capsule = the inside of the crown, and an ellipsoid under the brim where hair may hang.
Read in the game's shader: hair must be inside BOTH, each acts only over its own middle plane. The capsule's middle stands lower on our hats than on the game's and
it is narrower than his head there: it pressed the hair into the scalp (bare band; seen in game 12-28). So ours stands 0.5 m over the hat, where it does nothing. The ellipsoid
has its middle 6 cm under the plane of the brim root and is as narrow there as keeps hair 3 mm under the cloth (hat-hair-shape-2\\mk_table.py).
margin: second byte of the word at +0x5C of a body, 1/255 m: how far under its middle plane it begins to act. Two more numbers in a line (capsule, ellipsoid) set it."""
import os, struct
from h64 import name64
HERE = os.path.dirname(os.path.abspath(__file__))
ENTRY, MAP = 'data/ws_hat_shapes', 'ws_secondary_motion_asset_map'
FILES, SHAPES = 'data/ws_hat_shape_files', 'd36aafde6d1460da'      # ours; packs.rpf: characters_secondary_motion.rpf
INNER, PATTERN = '5a8d38aea5325467', '87d9f7ae3352e8a9'      # packs.rpf: vehicles_secondary_motion_asset_map.rpf, its one entry
META = ('changesets/ccs_core_anim_early.meta', b'<filename>$(target)/packs/base/secondary_motion/material_databases/hair_material_database</filename>', '$(target)/' + ENTRY + '.rpf')
own = lambda model: name64('ws_hairshape_' + model[3:])
def table(names=None):
    """[(model, name64 of the game's shape, numbers or None)] of hat_shapes.tsv, only models in `names`"""
    o = []
    with open(os.path.join(HERE, 'hat_shapes.tsv'), encoding='utf-8') as f:
        for l in f:
            q = l.rstrip('\r\n').split('\t')
            if not q[0] or q[0][0] == '#' or names is not None and q[0] not in names: continue
            v = [float(x) for x in q[3].split()] if len(q) > 3 and q[3] else None
            if v and len(v) not in (17, 19): raise ValueError(f'hat_shapes.tsv: {q[0]} has {len(v)} numbers')
            o.append((q[0], int(q[1], 16) if len(q[1]) == 16 and not q[1].startswith('hat') else name64(q[1]), v))
    if len({x[0] for x in o}) != len(o): raise ValueError('hat_shapes.tsv: a model stands there twice')
    return o
def shape(game, v):
    """the game's file with our places: v = capsule x y z, turn x y z w; ellipsoid x y z, turn x y z w, half axes; may be: margins of both"""
    b = bytearray(game); u = lambda o: struct.unpack_from('<I', b, o)[0]
    if len(b) != 800 or u(0x28) != 2 or u(0x30) != 0x500001E0 or [(u(0x1E0 + 0x90 * i + 0x28), u(0x1E0 + 0x90 * i + 0x80)) for i in (0, 1)] != [(0x4B4BCE89, 0x11), (0x4B4BCE89, 0x10)]: raise ValueError('the game\'s shape file has another form')
    for o, (x, q) in ((0x1E0, (v[:3], v[3:7])), (0x270, (v[7:10], v[10:14]))): struct.pack_into('<8f', b, o, *x, x[0], *q)
    for o, m in zip((0x1E0, 0x270), v[17:]):
        if not 0 < m < 256 or m != int(m): raise ValueError(f'a margin is a whole number from 1 to 255, not {m}')
        b[o + 0x5D] = int(m)
    d = v[14:17]; struct.pack_into('<3f', b, 0x270 + 0x50, *d); struct.pack_into('<8f', b, 0x270 + 0x60, *(-x for x in d), -d[0], *d, d[0])
    return bytes(b)
def build(rows):
    """[(model, shape)] -> the map. Groups of 16 places; at least two of each stay free (a full one would let the game search for ever)."""
    if not rows: raise ValueError('no hats')
    g = 1
    while True:
        G = [[] for _ in range(g)]
        for m, s in sorted(rows, key=lambda r: name64(r[0])): k = name64(m); G[(k >> 7) & (g - 1)].append((k, s))
        if max(map(len, G)) <= 14 and len(rows) <= 11 * g: break
        g *= 2
        if g > 256: raise ValueError('too many hats')
    tail = 0x60 + 0x210 * g; at = tail + 0x20; ref = lambda o: 0x50000000 | o
    b = bytearray(at + 16 * len(rows)); struct.pack_into('<QQIIQ', b, 0, 0, ref(tail), g, len(rows), ref(0x60)); struct.pack_into('<QQ', b, tail, 0, 1)
    for i, x in enumerate(G):
        o = 0x60 + 0x210 * i; b[o:o + 16] = b'\x80' * 16
        for n, (k, s) in enumerate(x):
            b[o + n] = k & 0x7F; struct.pack_into('<4Q', b, o + 16 + 32 * n, k, 0, 0, ref(at)); struct.pack_into('<IQ', b, at, 1 << 3, s); at += 16      # 0 cloths, 1 other file
    return bytes(b)
def archives(run, vicerpf, wssign, exe, game, work, names=None):
    """-> [[entry, path]] of our archives, [] without hats: the map, and our own shape files. run(*a, exe=) -> bytes, raises RuntimeError"""
    T = table(names)
    if not T: return []
    os.makedirs(work, exist_ok=True); m, a, o, z = (os.path.join(work, x) for x in ('hat_shapes.zsmam', 'hat_shapes_1.rpf', 'ws_hat_shapes.rpf', 'ws_hat_shape_files.rpf'))
    src = {}; args = []; want = {}
    for n, g, v in T:
        if not v: continue
        if g not in src: src[g] = run(vicerpf, 'cat', '--exe', exe, f'{game}/packs.rpf/{SHAPES}.rpf/{g:016x}', exe=exe)
        k = own(n); want[k] = shape(src[g], v); p = os.path.join(work, f'{k:016x}.zsm'); args.append(f'{k:016x}:{g:016x}={p}={len(want[k])}')
        with open(p, 'wb') as f: f.write(want[k])
    d = build([(n, own(n) if v else g) for n, g, v in T])
    with open(m, 'wb') as f: f.write(d)
    run(wssign, 'make', f'{game}/packs.rpf', INNER, a, f'{PATTERN}={m}={len(d)}', exe=exe)
    run(vicerpf, 'edit', '--exe', exe, a, '--mv', f'{PATTERN}.zsmam={MAP}.zsmam', '-o', o, exe=exe)
    if run(vicerpf, 'cat', '--exe', exe, f'{o}/{name64(MAP):016x}', exe=exe) != d: raise RuntimeError('the map of hair shapes reads back differently')
    if not args: return [[ENTRY, o]]
    run(wssign, 'make', f'{game}/packs.rpf', SHAPES, z, *args, exe=exe)
    for k, b in want.items():
        if run(vicerpf, 'cat', '--exe', exe, f'{z}/{k:016x}', exe=exe) != b: raise RuntimeError('a hair shape reads back differently')
    return [[ENTRY, o], [FILES, z]]
def listed(old, entries=(ENTRY, FILES)):
    """the list with a line for each archive of ours behind the game's three maps"""
    _, before, name = META
    if old.count(before) != 1 or b'$(target)/' + ENTRY.encode() in old: raise ValueError('the place in the list of maps')
    nl = b'\r\n' if b'\r\n' in old else b'\n'; i = old.rfind(b'\n', 0, old.rfind(b'<Item>', 0, old.find(before))) + 1
    return old[:i] + nl.join([x for e in entries for x in (b'    <Item>', b'      <filename>$(target)/' + e.encode() + b'.rpf</filename>', b'      <flags>Persistent</flags>', b'    </Item>')] + [b'']) + old[i:]
