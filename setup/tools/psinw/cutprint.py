"""cutprint: small print pictures for our tiles, cut out of the player's own texture stores while the pack is built. Nothing of the game is shipped.

    python -I cutprint.py <cuts.tsv> <game folder> <game exe> <vicerpf.exe> <work folder> <out.ttpf>
    python -I cutprint.py join <store.ttpf> <more.ttpf> <out.ttpf>        both stores in one

A line of cuts.tsv: <name of the new picture> <store, below the game folder> <picture in it, name64> <x0,y0,x1,y1 in it> <x,y,w,h in the 256 x 256
picture> <rule>. The rules say what is kept, everything else is clear:
  own                 the picture's own transparency (tattoos)
  own:<x0,y0,x1,y1;...> the same, with these places cleared (parts of other drawings)
  mask                the blue part of a colour mask; the lights go into green, so the tile's first ink colours it
  mask:<name>         the outline that line of the table has, the colours of this picture (the two lie alike)
  oval                the oval that fills the rectangle
A rule may end in /r90 /r180 /r270 (the finished picture turned clockwise) or /m (mirrored).
vicerpf reads the pictures and packs them as BC7 (into copies of the game's smallest picture store); only the standard library is used here."""
import concurrent.futures, os, shutil, struct, subprocess, sys, zlib
from operator import mul
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ttpfbig

N = 256; SMALL = 'pack/core_restofworld001/data/ttdb/ui/ttdb_ui.ttpf'


def read_png(path, rows):
    """(width, height, RGBA bytes of the first rows)"""
    d = open(path, 'rb').read(); p = 8; z = b''
    while p < len(d):
        n, k = struct.unpack_from('>I4s', d, p)
        if k == b'IHDR': w, h, depth, kind, _, _, lace = struct.unpack_from('>IIBBBBB', d, p + 8)
        elif k == b'IDAT': z += d[p + 8:p + 8 + n]
        p += 12 + n
    b = {2: 3, 6: 4}.get(kind)
    if depth != 8 or lace or not b: raise ValueError(f'{path}: a PNG of another kind ({depth} bit, {kind})')
    s = w * b; rows = min(rows, h); raw = zlib.decompressobj().decompress(z, rows * (s + 1)); old = bytearray(s); out = bytearray()
    for y in range(rows):
        f = raw[y * (s + 1)]; r = bytearray(raw[y * (s + 1) + 1:(y + 1) * (s + 1)])
        if f == 1:
            for x in range(b, s): r[x] = r[x] + r[x - b] & 255
        elif f == 2: r = bytearray(u + v & 255 for u, v in zip(r, old))
        elif f == 3:
            for x in range(s): r[x] = r[x] + ((r[x - b] if x >= b else 0) + old[x] >> 1) & 255
        elif f == 4:
            for x in range(s):
                l, c = (r[x - b], old[x - b]) if x >= b else (0, 0); u = old[x]; e, g, i = abs(u - c), abs(l - c), abs(l + u - 2 * c)
                r[x] = r[x] + (l if e <= g and e <= i else u if g <= i else c) & 255
        out += r; old = r
    if b == 3: out, rgb = bytearray(b'\xff') * (w * rows * 4), out; out[0::4], out[1::4], out[2::4] = rgb[0::3], rgb[1::3], rgb[2::3]
    return w, h, out


def write_png(path, w, h, px):
    part = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    raw = b''.join(b'\0' + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    with open(path, 'wb') as f: f.write(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + part(b'IDAT', zlib.compress(raw, 6)) + part(b'IEND', b''))


def weights(n, m):
    """for each of m new pixels out of n old ones: (first, weights); a triangle filter, wider when it gets smaller"""
    k = n / m; r = max(k, 1.0); out = []
    for i in range(m):
        c = (i + .5) * k; a, b = max(int(c - r), 0), min(int(c + r) + 1, n)
        w = [max(0.0, 1 - abs(j + .5 - c) / r) for j in range(a, b)]; t = sum(w); out.append((a, [v / t for v in w]))
    return out


def cut(row, load, like):
    """the 256 x 256 RGBA picture of one line"""
    name, store, tex, box, to, rule = row; rule, _, turn = rule.partition('/'); x0, y0, x1, y1 = map(int, box.split(',')); X, Y, W, H = map(int, to.split(','))
    w, h, p = load(store, tex); assert 0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h and X >= 0 <= Y and X + W <= N >= Y + H, name
    other = load(*like[rule[5:]])[2] if rule.startswith('mask:') else p; q = []                # rows of [red * a, green * a, blue * a, a]
    clear = [tuple(map(int, v.split(','))) for v in rule[4:].split(';')] if rule.startswith('own:') else []
    for y in range(y0, y1):
        if rule == 'own' or clear:      # nothing to work out but the clear places
            o = 4 * (y * w + x0); e = o + 4 * (x1 - x0); a = [v / 255 for v in p[o + 3:e:4]]
            for c in clear:
                if c[1] <= y < c[3] and c[2] > x0 and c[0] < x1: u, v = max(c[0], x0) - x0, min(c[2], x1) - x0; a[u:v] = [0.0] * (v - u)
            q.append(list(zip(*[map(mul, p[o + j:e:4], a) for j in range(3)], a))); continue
        line = []
        for x in range(x0, x1):
            o = 4 * (y * w + x); r, g, b, a = p[o:o + 4]; a /= 255
            if any(c[0] <= x < c[2] and c[1] <= y < c[3] for c in clear): a = 0.0
            if rule[:4] == 'mask': a = min(max((other[o + 2] - 90) / 110, 0), 1)
            if rule == 'mask': r = b = 0
            if rule == 'oval': d = (((x + .5 - x0) * 2 / (x1 - x0) - 1) ** 2 + ((y + .5 - y0) * 2 / (y1 - y0) - 1) ** 2) ** .5; a = min(max((1 - d) * (x1 - x0) / 2, 0), 1)
            line.append((r * a, g * a, b * a, a))
        q.append(line)
    wx = [(a, a + len(k), k) for a, k in weights(x1 - x0, W)]; q = [[[sum(map(mul, m[a:b], k)) for a, b, k in wx] for m in zip(*l)] for l in q]      # the same sums, plane by plane: many times faster
    q = [list(zip(*[[sum(map(mul, m, k)) for m in zip(*[l[c] for l in q[a:a + len(k)]])] for c in range(4)])) for a, k in weights(y1 - y0, H)]
    t = [sum(v[c] for l in q for v in l) for c in range(4)]; assert t[3] > 20, name + ': nothing there'
    mean = bytes(min(int(t[c] / t[3] + .5), 255) for c in range(3)); out = bytearray(mean + b'\0') * (N * N)      # clear parts keep the mean colour: no dark rim
    for y, l in enumerate(q):
        for x, (r, g, b, a) in enumerate(l):
            if a > .004: out[4 * ((Y + y) * N + X + x):4 * ((Y + y) * N + X + x) + 4] = bytes(min(int(v + .5), 255) for v in (r / a, g / a, b / a, a * 255))
    if turn:
        o = memoryview(bytes(out)).cast('I'); M = N - 1; at = {'r90': lambda x, y: (M - x) * N + y, 'r180': lambda x, y: (M - y) * N + M - x, 'r270': lambda x, y: x * N + M - y, 'm': lambda x, y: y * N + M - x}[turn]
        out = struct.pack(f'={N * N}I', *(o[at(x, y)] for y in range(N) for x in range(N)))
    return bytes(out)


def table_of(path): return [l.rstrip('\r\n').split('\t') for l in open(path, encoding='utf-8') if l.strip() and l[0] != '#']


def main(table, *a):
    """the lines in up to four programs side by side, then one store"""
    *a, work, dst = a; n = min(4, os.cpu_count() or 1, len(table_of(table))); T = []; me = [sys.executable, '-I', '-X', 'utf8', os.path.abspath(__file__)]
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    job = [subprocess.Popen([*me, table, *a, os.path.join(work, str(k)), os.path.join(work, f'{k}.ttpf'), f'{k}/{n}'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace') for k in range(n)]
    said = [p.communicate()[0] for p in job]
    if any(p.returncode for p in job): raise SystemExit('cutprint: ' + ' '.join(t[-500:] for p, t in zip(job, said) if p.returncode))
    for k in range(n): T += ttpfbig.read(os.path.join(work, f'{k}.ttpf')).values()
    from scenewrite import name64
    ttpfbig.write(dst, T); assert set(ttpfbig.read(dst)) == {name64(r[0]) for r in table_of(table)}
    shutil.rmtree(work, ignore_errors=True); print(f'{len(T)} pictures cut out of the game\'s own, {os.path.getsize(dst)} bytes')


def part(table, game, exe, vicerpf, work, dst, which):
    from scenewrite import name64
    rows = table_of(table); like = {r[0]: (r[1], r[2]) for r in rows}; k, n = map(int, which.split('/')); rows = rows[k::n]
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    def run(*a):
        r = subprocess.run([vicerpf, a[0], *(['pack'] if a[0] == 'mod' else []), '--exe', exe, *a[1:]], capture_output=True, text=True, errors='replace')
        if r.returncode: raise SystemExit(f'vicerpf {a[0]}: ' + (r.stdout + r.stderr)[-400:])
    need = sorted({p for r in rows for p in [(r[1], r[2])] + ([like[r[5][5:]]] if r[5].startswith('mask:') else [])})
    at = lambda s, t: os.path.join(work, 'read', t)
    def fetch(k): run('convert', '-o', at(*k), f'{game}/{k[0]}/{k[1]}')
    with concurrent.futures.ThreadPoolExecutor(4) as ex: list(ex.map(fetch, need))
    seen = {}; last = {}
    for r in rows:
        for t in [r[2]] + ([like[r[5][5:]][1]] if r[5].startswith('mask:') else []): last[t] = max(last.get(t, 0), int(r[3].split(',')[3]))
    def load(s, t):
        if t not in seen: seen[t] = read_png(next(os.path.join(d, f) for d, _, fs in os.walk(at(s, t)) for f in fs if f.lower() == t + '.png'), last[t])
        return seen[t]
    small = os.path.join(game, *SMALL.split('/')); slots = sorted(k for k, v in ttpfbig.read(small).items() if v[2] >> 3 & 0x7F == 98 and v[1] & 0xFFFFFFF == 0x3FC0FF)
    assert slots, 'no place in the small store'; where = {}
    for i, r in enumerate(rows):
        rel = f'pack/t{i // len(slots):03d}/ttdb_ui.ttpf'; s = slots[i % len(slots)]; os.makedirs(os.path.join(work, 'src', rel), exist_ok=True)
        f = os.path.join(work, 'game', rel); os.makedirs(os.path.dirname(f), exist_ok=True)
        if not os.path.exists(f): shutil.copyfile(small, f)
        write_png(os.path.join(work, 'src', rel, f'{s:016x}.png'), N, N, cut(r, load, like)); where.setdefault(rel, []).append((s, name64(r[0])))
    run('mod', '-o', os.path.join(work, 'packed'), os.path.join(work, 'game'), os.path.join(work, 'src')); T = []
    for rel, l in where.items():
        got = ttpfbig.read(os.path.join(work, 'packed', *rel.split('/')))
        for s, n in l: _, d0, d1, ch = got[s]; assert len(ch) == 1; T.append((n, d0, d1 & ~(0x7F << 3) | 99 << 3, ch))       # 99 = BC7 sRGB, as the game's own tile pictures
    ttpfbig.write(dst, T)


def join(a, b, dst):
    x, y = ttpfbig.read(a), ttpfbig.read(b); assert not set(x) & set(y), 'a picture is in both stores'
    ttpfbig.write(dst, list(x.values()) + list(y.values())); z = ttpfbig.read(dst); assert z == {**x, **y}; print(f'{len(x)} + {len(y)} pictures')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == 'join': join(*a[1:])
    elif len(a) == 6: main(*a)
    elif len(a) == 7: part(*a)
    else: sys.exit(__doc__)
