"""Read and write texture stores (.ttpf, RDS5 / ETPF) of any size. salon-test-3's ttpfmulti.py for more than 28 pictures.
Layout read from the game's own stores: words from +0x10; index at the next 256 bytes after them; it fills whole 4 KiB pages (raw);
the chunks follow in hash order, virtual page = pages of the index. `python -I ttpfbig.py <store>...` rebuilds each and compares (all but the packer's spare padding)."""
import struct, hashlib, sys, bisect
PG = 4096
def head(p):
    f = open(p, 'rb'); assert f.read(4) == b'RDS5'; n, = struct.unpack('<I', f.read(4)); vs, = struct.unpack('<Q', f.read(8))
    w = struct.unpack(f'<{n}Q', f.read(8*n)); f.seek((w[0] & 0xffffff) << 8); m, ver, t, ex = struct.unpack('<4sIII', f.read(16)); assert m == b'ETPF'
    D = [struct.unpack('<4I', f.read(16)) for _ in range(t)]; H = struct.unpack(f'<{t}Q', f.read(8*t)); X = f.read(ex + 8*t)
    return f, vs, w, ver, ex, D, H, X
def read(p, want=None):
    f, vs, w, ver, ex, D, H, X = head(p); out = {}; vp = [(x >> 30) & 0x3fffff for x in w]
    starts = sorted({d[2] & 0x1fffff for d in D}) + [vp[-1]]
    for d, h in zip(D, H):
        if want and h not in want: continue
        assert d[2] >> 21 == 0 and d[3] == 0, 'descriptor'
        a = d[2]; b = starts[bisect.bisect_right(starts, a)]; C = []
        for i in range(bisect.bisect_left(vp, a, 1, len(w)-1), len(w)-1):
            if vp[i] >= b: break
            o = (w[i] & 0xffffff) << 8; e = (w[i+1] & 0xffffff) << 8; f.seek(o); C.append(((w[i] >> 26) & 15, vp[i+1]-vp[i], f.read(e-o)[:e-o-(w[i] >> 52)]))
        out[h] = (h, d[0], d[1], C)
    return out
def write(path, tex, ver=0x27A, extra=None):
    tex = sorted(tex); t = len(tex); assert len({x[0] for x in tex}) == t; n = sum(len(x[3]) for x in tex) + 2
    s = [hashlib.sha256(b'%016x' % x[0]).digest() for x in tex]
    tail = extra if extra is not None else b''.join(q[:16] for q in s) + b''.join(q[16:24] for q in s); ex = len(tail) - 8*t
    isz = 16 + 24*t + len(tail); page = -(-isz // PG); at = (0x10 + 8*n + 255) // 256 * 256
    D = b''; W = [at >> 8]; pos = at + page*PG; body = []; pages0 = page; pad = codec = 0
    for h, d0, d1, C in tex:
        D += struct.pack('<4I', d0, d1, page, 0); assert page < 1 << 21
        for codec, pages, b in C:
            pad = -len(b) % 256; W.append(pad << 52 | page << 30 | codec << 26 | pos >> 8); body.append(b + bytes(pad)); pos += len(b)+pad; page += pages
    W.append(pad << 52 | page << 30 | codec << 26 | pos >> 8)   # end word: the last chunk's codec and pad, as in the game's stores
    idx = struct.pack('<4sIII', b'ETPF', ver, t, ex) + D + struct.pack(f'<{t}Q', *(x[0] for x in tex)) + tail
    hd = b'RDS5' + struct.pack('<IQ', n, page*PG | 0x16 << 56) + struct.pack(f'<{n}Q', *W)
    with open(path, 'wb') as f: f.write(hd.ljust(at, b'\0') + idx.ljust(pages0*PG, b'\0')); f.writelines(body)
if __name__ == '__main__':
    # the game's packer leaves some chunks 256 to 3840 bytes further on (fewer pages touched); all else must come out the same
    import os, tempfile
    for p in sys.argv[1:]:
        f, vs, w, ver, ex, D, H, X = head(p); src = read(p); tmp = os.path.join(tempfile.gettempdir(), 'ttpfbig.tmp'); write(tmp, list(src.values()), ver, X)
        g, vs2, w2, _, ex2, D2, H2, X2 = head(tmp); g.close(); f.close()
        same = (vs, ex, D, H, X, w[0], [x >> 26 & 0x3ffffff for x in w], w[1] & 0xffffff) == (vs2, ex2, D2, H2, X2, w2[0], [x >> 26 & 0x3ffffff for x in w2], w2[1] & 0xffffff)
        back = read(tmp) == src; os.remove(tmp); print(os.path.basename(p), len(D), 'pictures: header, index, pages the same:', same, '| chunks the same:', back)
