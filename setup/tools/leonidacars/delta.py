"""delta.py: a file as "copy from the player's own files, plus our own bytes". Source = the named files of the game one behind the other.
Format of the recipe: zlib(op table '<QI' * n) ; op (at, n): at = place in the source, or 2**63 = the next n bytes are ours, or 2**62+b = n times the byte b."""
import struct, zlib, json, hashlib
OURS, FILL = 1 << 63, 1 << 62
def apply(src, ops, own):
    out = []; k = 0
    for at, n in ops:
        if at == OURS: out.append(own[k:k + n]); k += n
        elif at & FILL: out.append(bytes([at & 255]) * n)
        else: out.append(src[at:at + n])
    if k != len(own): raise ValueError('recipe and own bytes do not fit')
    return b''.join(out)
def pack(ops, own): t = b''.join(struct.pack('<QI', *o) for o in ops); return struct.pack('<II', len(t), len(own)) + zlib.compress(t + own, 9)
def unpack(b): n, m = struct.unpack_from('<II', b); t = zlib.decompress(b[8:]); assert len(t) == n + m; return list(struct.iter_unpack('<QI', t[:n])), t[n:]
