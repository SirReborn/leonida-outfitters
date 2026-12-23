"""name64 (murmur3 x64 low half of lowercase text, as vicerpf core/src/hash.rs, MIT) and a resolver
built from entry names of an `ls -r -l` listing plus derived texture-set names."""
M = (1 << 64) - 1


def rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & M


def fmix(k):
    k ^= k >> 33; k = (k * 0xff51afd7ed558ccd) & M
    k ^= k >> 33; k = (k * 0xc4ceb9fe1a85ec53) & M
    return k ^ (k >> 33)


def name64(s):
    data = s.lower().encode()
    C1, C2 = 0x87c37b91114253d5, 0x4cf5ad432745937f
    h1 = h2 = 0
    nb = len(data) // 16
    for i in range(nb):
        k1 = int.from_bytes(data[i * 16:i * 16 + 8], 'little')
        k2 = int.from_bytes(data[i * 16 + 8:i * 16 + 16], 'little')
        h1 ^= (rotl((k1 * C1) & M, 31) * C2) & M
        h1 = (((rotl(h1, 27) + h2) & M) * 5 + 0x52dce729) & M
        h2 ^= (rotl((k2 * C2) & M, 33) * C1) & M
        h2 = (((rotl(h2, 31) + h1) & M) * 5 + 0x38495ab5) & M
    tail = data[nb * 16:]
    k1 = k2 = 0
    for i, b in enumerate(tail):
        if i < 8: k1 |= b << (8 * i)
        else: k2 |= b << (8 * (i - 8))
    if len(tail) > 8:
        h2 ^= (rotl((k2 * C2) & M, 33) * C1) & M
    if tail:
        h1 ^= (rotl((k1 * C1) & M, 31) * C2) & M
    n = len(data)
    h1 ^= n; h2 ^= n
    h1 = (h1 + h2) & M; h2 = (h2 + h1) & M
    h1 = fmix(h1); h2 = fmix(h2)
    h1 = (h1 + h2) & M
    return h1


def xmlhex(s):
    """kit XML shows the u64 as its little-endian bytes"""
    return int.from_bytes(bytes.fromhex(s), 'little') if s else 0


if __name__ == '__main__':
    import sys
    for a in sys.argv[1:]:
        print('%016x' % name64(a), a)
