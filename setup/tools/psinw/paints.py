"""paints.py: a list of skin paints (decoration presets) of our own, made only of layers of the player's own game.

    python -I paints.py write <game decoration_presets.zmt> <paints.tsv> <out.zmt>
    python -I paints.py check <game decoration_presets.zmt> <paints.tsv> <out.zmt>     reads both files back; exit 1 = not as the list says

paints.tsv: our name <tab> the game's paint it is taken from <tab> numbers of the layers that stay, with spaces (* = all) <tab> the worn part it is painted on (nothing = as in the game).   id of a paint = joaat(our name)
Why a file of its own: the game's store of paints (exe 0x8F02DD8, file type DECORATION_PRESETS_FILE = 0x1E4) ADDS the rows of every such file to the
ones it has, sorts them and drops doubles (0x56E4C60). So our pack brings a small file and the game's own stays as it is. NEVER take that file
back while the game runs: the store's unload (0x25CB170) empties the whole list, the game's paints too.
The key of a finished paint (+0xC0) is 0 in the file; the game makes it from the row, name included (0x9ED2A0)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u32, u64

ROW, ROOT, REC, LAYER, LINK = 0x40E79F52, 0x12A022AA, 0xE0, 0x140, 0x20      # LINK: one per layer, +8 = the layer's number


def joaat(s):
    h = 0
    for c in s.encode(): h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; return (h + (h << 15)) & 0xFFFFFFFF


def wanted(path):
    out = []
    for l in open(path, encoding='utf-8'):
        if l.strip() and l[0] != '#': n, src, lay, part = (l.rstrip('\n').split('\t') + [''])[:4]; out.append((joaat(n), int(src, 16), None if lay == '*' else [int(x) for x in lay.split()], int(part or '0', 16)))
    if not out or len({x[0] for x in out}) != len(out): sys.exit('BAD: the list is empty or names a paint twice')
    return out


def rows(p):
    "{id: (block, offset)} and the root's place"
    b, o = p.ref(p.root_ref); R = p.bdata[b]; assert p.blocks[b][0] == ROOT and o == 0 and len(R) == p.structs[ROOT][0] == 56, 'another root'
    assert p.structs[ROW][0] == REC, 'another row size'
    n, r = u32(R, 12), p.ref(u64(R, 16)); assert n and r and r[1] + n * REC <= len(p.bdata[r[0]]), 'the list of rows'
    return {u32(p.bdata[r[0]], r[1] + i * REC + 4): (r[0], r[1] + i * REC) for i in range(n)}


def parts(p, at):
    "[(block type, [bytes of each layer]), (block type, [bytes of each link])]"
    d = p.bdata[at[0]]; out = []
    for f, z in ((0xA0, LAYER), (0xB0, LINK)):
        n, r = u32(d, at[1] + f + 4), p.ref(u64(d, at[1] + f + 8)); b = p.bdata[r[0]]; assert p.structs[p.blocks[r[0]][0]][0] == z, 'another layer size'
        out.append((p.blocks[r[0]][0], [bytes(b[r[1] + z * i:r[1] + z * i + z]) for i in range(n)]))
    return out


def make(p, want):
    "(rows, layers, links) as they must stand in our file; the references in the rows are filled in by write()"
    P, out = rows(p), []
    for k, src, use, part in want:
        if k in P: sys.exit(f'BAD: the game has a paint {k:08X} itself')
        if src not in P: sys.exit(f'BAD: the game has no paint {src:08X}')
        (tl, lay), (tk, link) = parts(p, P[src]); b, o = P[src]; use = list(range(len(lay))) if use is None else use; assert len(lay) == len(link) and max(use) < len(lay), f'{src:08X}: other layers'
        L, K = [lay[i] for i in use], [link[i][:8] + struct.pack('<Q', j) + link[i][16:] for j, i in enumerate(use)]
        assert all(u32(link[i], 8) == i for i in use), f'{src:08X}: the layers are not numbered as expected'
        assert not any(x[0x110:0x120].strip(b'\0') for x in L) and not any(x[16:].strip(b'\0') for x in K), f'{src:08X}: a layer has a list of its own'
        r = bytearray(p.bdata[b][o:o + REC]); struct.pack_into('<I', r, 4, k); part and struct.pack_into('<I', r, 0x6C, part); assert u64(r, 0xC0) == 0; out.append((k, r, L, K, tl, tk))
    return sorted(out, key=lambda x: x[0])


def write(src, lst, dst):
    p = Psin(open(src, 'rb').read()); M = make(p, wanted(lst)); lay, link, rec = bytearray(), bytearray(), bytearray()
    for k, r, L, K, _, _ in M:
        for f, bi, buf, x in ((0xA0, 0, lay, L), (0xB0, 1, link, K)): struct.pack_into('<IIQ', r, f, len(x), len(x), p.mkref(bi, len(buf))); buf += b''.join(x)
        rec += r
    root = bytearray(56); struct.pack_into('<IIQ', root, 8, len(M), len(M), p.mkref(2, 0)); p.bdata = [lay, link, rec, root]
    p.blocks = [[t, len(b)] for t, b in zip((M[0][4], M[0][5], ROW, ROOT), p.bdata)]; p.root_ref = p.mkref(3, 0)
    x = p.sec(b'LRSC'); struct.pack_into('<Q', p.d, x[1] + 0x18, p.root_ref); open(dst, 'wb').write(p.build()); print(f'{len(M)} paints of our own')


def check(src, lst, dst):
    p, q = Psin(open(src, 'rb').read()), Psin(open(dst, 'rb').read()); M = make(p, wanted(lst)); Q = rows(q); bad = []
    if list(Q) != [m[0] for m in M]: bad.append('other paints than the list')
    if q.structs.keys() != p.structs.keys() or bytes(q.d[q.sec(b'LSCH')[1]:][:q.sec(b'LSCH')[2]]) != bytes(p.d[p.sec(b'LSCH')[1]:][:p.sec(b'LSCH')[2]]): bad.append('another schema')
    for k, r, L, K, _, _ in M if not bad else ():
        b, o = Q[k]; got = bytearray(q.bdata[b][o:o + REC]); have = parts(q, Q[k])
        for f in (0xA0, 0xB0): got[f:f + 16] = r[f:f + 16] = bytes(16)
        if got != r or have[0][1] != L or have[1][1] != K: bad.append(f'{k:08X}: not as in the game')
    from psin import checksum
    d = bytearray(q.d); checksum(d)
    if bytes(d) != bytes(q.d): bad.append('checksum')
    print('BAD ' + '; '.join(bad) if bad else f'OK {len(Q)} paints of our own, each as in the game'); return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 4 or a[0] not in ('write', 'check'): sys.exit(__doc__)
    sys.exit(write(*a[1:]) if a[0] == 'write' else check(*a[1:]))
