"""The three small icons of the choice box (Wardrobe / Salon / Tattoo Parlor), made on the player's own PC from the
player's own copy of the game. The download holds no picture of the game. Reads the game file, never changes it.
    icons.py <game folder> <output folder>      runs this step alone (for a test)
Each file is one icon twice, side by side: white, and dark for the chosen row (the plugin shows one half)."""
import os, shutil, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import setup as S

SOURCE = 'textures.rpf/textures/ui/ui_hud.rpf/blips.ztd'
NAMES = ('blip_capacity_clothing', 'blip_store_barber', 'blip_store_tattoo')
FOLDER = 'WardrobeStudio/icons'
WHITE, DARK = (0xEA, 0xEA, 0xF6), (0x1B, 0x1A, 0x1D)


def rels(mods): return [S.place(mods, f'{FOLDER}/{n}.png') for n in NAMES]


def alpha_of(path):
    """(width, height, rows of alpha bytes) of an 8-bit RGBA PNG."""
    b = open(path, 'rb').read()
    if b[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError('not a PNG')
    w, h, depth, kind, _, _, lace = struct.unpack('>IIBBBBB', b[16:29])
    if (depth, kind, lace) != (8, 6, 0) or not (8 <= w <= 1024 and 8 <= h <= 1024): raise ValueError('not a plain RGBA picture')
    data, i = b'', 8
    while i + 8 <= len(b):
        n = struct.unpack('>I', b[i:i + 4])[0]
        if b[i + 4:i + 8] == b'IDAT': data += b[i + 8:i + 8 + n]
        i += n + 12
    raw = zlib.decompress(data); line = w * 4; prev = bytearray(line); rows = []
    if len(raw) != (line + 1) * h: raise ValueError('picture is cut short')
    for y in range(h):
        f = raw[y * (line + 1)]; cur = bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for x in range(line):
            a = cur[x - 4] if x >= 4 else 0; u = prev[x]; c = prev[x - 4] if x >= 4 else 0
            if f == 1: p = a
            elif f == 2: p = u
            elif f == 3: p = (a + u) // 2
            elif f == 4:
                e = a + u - c; pa, pb, pc = abs(e - a), abs(e - u), abs(e - c)
                p = a if pa <= pb and pa <= pc else u if pb <= pc else c
            elif f == 0: break
            else: raise ValueError('unknown PNG filter')
            cur[x] = (cur[x] + p) & 255
        rows.append(bytes(cur[3::4])); prev = cur
    if not any(any(r) for r in rows): raise ValueError('empty picture')
    return w, h, rows


def write_pair(path, w, h, rows):
    raw = b''.join(b'\0' + b''.join(bytes(c) + bytes((a,)) for c in (WHITE, DARK) for a in r) for r in rows)
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w * 2, h, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def make(game, work, out):
    """{icon name: file in `out`} of the icons that could be made. Never raises: a row without its icon still works."""
    done = {}; raw = os.path.join(work, 'icons_raw')
    try:
        shutil.rmtree(raw, ignore_errors=True); os.makedirs(raw); os.makedirs(out, exist_ok=True)
        S.vicerpf(os.path.join(game, S.EXE), 'convert', '-o', raw, os.path.join(game, 'textures.rpf') + SOURCE[len('textures.rpf'):])
        found = {f[:-4]: os.path.join(r, f) for r, _, fs in os.walk(raw) for f in fs if f[:-4] in NAMES and f.endswith('.png')}
        for n in NAMES:
            try:
                p = os.path.join(out, n + '.png'); write_pair(p, *alpha_of(found[n])); done[n] = p
            except Exception as e: S.log(f'  icon {n} not made: {type(e).__name__}: {e}')
    except Exception as e: S.log(f'  icons not made: {type(e).__name__}: {e}')
    finally: shutil.rmtree(raw, ignore_errors=True)
    S.log(f'  icons of the choice box: {len(done)} of {len(NAMES)} made from the game')
    return done


if __name__ == '__main__':
    import tempfile, time
    t = time.time(); w = tempfile.mkdtemp(prefix='ws-icons-')
    try: d = make(sys.argv[1], w, sys.argv[2])
    finally: shutil.rmtree(w, ignore_errors=True)
    print(f'{len(d)} of {len(NAMES)} icons, {time.time() - t:.1f} s'); sys.exit(0 if len(d) == len(NAMES) else 1)
