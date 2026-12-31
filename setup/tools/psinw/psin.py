"""PSIN (LSCH kind) reader/writer for GTA VI catalog files. Format as vicerpf's src/pso.rs documents it (MIT).

File = IFF sections {tag, u32 BE length incl. header}: PSIN (block table + blocks), LSCH (schema), LENM, ..., LRSC
(+0x18 = root reference), CHKS. PSIN body: N x {u32 type, u32 size, 0xAA x 8}, then the blocks, each at a multiple
of 16 in the file. A reference is u64: block number (from 1) in bits 0-19, offset in the block in bits 20-55, flags in
the top byte; null when its low 56 bits are 0. References never hold file offsets, so a block can grow: only its size
in the table changes and the blocks after it move.
"""
import os, struct

# A DRAFT is a file that only our own next tool reads: its checksum is left open (zeros). The last tool of each chain
# runs without it and writes the real one, which the checks read back. Default: the real checksum, every time.
DRAFT = os.environ.get('WS_DRAFT') == '1'


def be32(d, o): return struct.unpack_from('>I', d, o)[0]
def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]
def u64(d, o): return struct.unpack_from('<Q', d, o)[0]
def a16(n): return (n + 15) & ~15

SIZE = {1: 1, 16: 1, 17: 1, 96: 1, 18: 2, 19: 2, 32: 2, 97: 2, 20: 4, 21: 4, 33: 4, 74: 4, 75: 4, 98: 4,
        22: 8, 23: 8, 48: 8, 7: 8,
        50: 12, 49: 16, 51: 16, 52: 16, 82: 16, 92: 16, 53: 48, 54: 64,
        77: 4, 79: 8, 12: 8, 101: 8}  # from catalog_sp's schema offsets: 77 hash, 79 u64 hash, 12/101 runtime pointers


class Member:
    def __init__(s, b, q):
        s.name, s.off = u32(b, q), u32(b, q + 4)
        s.ty, s.sub, s.refi, s.extra = b[q + 8], b[q + 9], u16(b, q + 10), u32(b, q + 12)

    def __repr__(s):
        return f'<{s.name:08X} +{s.off:#x} ty{s.ty} ref{s.refi} x{s.extra:08X}>'


class Psin:
    def __init__(s, data):
        d = s.d = bytearray(data)
        assert d[:4] == b'PSIN'
        s.secs = []  # [tag, offset, length]
        p = 0
        while p + 8 <= len(d):
            n = be32(d, p + 4)
            if n < 8 or p + n > len(d): break
            s.secs.append([bytes(d[p:p + 4]), p, n])
            p += n
        assert p == len(d), f'trailing bytes at {p:#x}'
        lsch = s.sec(b'LSCH')
        body = d[lsch[1] + 8:lsch[1] + lsch[2]]
        hdrs, q = [], 0
        while q + 32 <= len(body) and body[q + 16:q + 24] == b'\xaa' * 8:
            hdrs.append((u32(body, q), u32(body, q + 24), u16(body, q + 30)))
            q += 32
        s.structs = {}
        for name, sz, cnt in hdrs:
            s.structs[name] = (sz, [Member(body, q + 16 * k) for k in range(cnt)])
            q += 16 * cnt
        # block table
        s.blocks = []  # [type, size] ; data kept separately so blocks can grow
        p = 8
        while p + 16 <= len(d) and d[p + 8:p + 16] == b'\xaa' * 8:
            s.blocks.append([u32(d, p), u32(d, p + 4)])
            p += 16
        at = a16(8 + 16 * len(s.blocks))
        s.bdata = []
        end = at
        for t, n in s.blocks:
            s.bdata.append(bytearray(d[at:at + n]))
            end = at + n; at = a16(end)
        psin = s.sec(b'PSIN')
        assert end <= psin[2] <= at, (at, psin[2])  # another mod's packer may leave out the filler after the last block; build() writes it again
        lrsc = s.sec(b'LRSC')
        s.root_ref = u64(d, lrsc[1] + 0x18)
        # the loader takes its counts from LRSC (+0x40 structs, +0x44 blocks), not from the table
        assert u16(d, lrsc[1] + 0x44) == len(s.blocks) and u16(d, lrsc[1] + 0x40) == len(s.structs), 'LRSC counts'

    def sec(s, tag):
        return next(x for x in s.secs if x[0] == tag)

    # ---- references ----
    @staticmethod
    def ref(r):
        """(block index from 0, offset) or None."""
        if (r & 0x00FFFFFFFFFFFFFF) == 0: return None
        return (r & 0xFFFFF) - 1, (r >> 20) & 0xFFFFFFFFF

    @staticmethod
    def mkref(bi, off, flags=0):
        return (flags & 0xFF00000000000000) | (off << 20) | (bi + 1)

    def at(s, r):
        x = s.ref(r)
        return None if x is None else (s.blocks[x[0]][0], x[0], x[1])

    # ---- write ----
    def build(s, sign=True):
        d = s.d
        n = len(s.blocks)
        out = bytearray(b'PSIN\0\0\0\0')
        for (t, _), b in zip(s.blocks, s.bdata):
            out += struct.pack('<II', t, len(b)) + b'\xaa' * 8
        out += b'p' * (a16(len(out)) - len(out))  # after the table: 'p' filler (as the game's files)
        for b in s.bdata:
            out += b'\0' * (a16(len(out)) - len(out))  # between blocks: zeros
            out += b
        out += b'\0' * (a16(len(out)) - len(out))  # the section ends at the last block, aligned
        struct.pack_into('>I', out, 4, len(out))
        for tag, o, ln in s.secs:
            if tag == b'PSIN': continue
            if tag == b'LRSC':   # block count: a block past it is never fixed up by the game
                sec = bytearray(d[o:o + ln]); struct.pack_into('<H', sec, 0x44, n); out += sec
                continue
            out += d[o:o + ln]
        if sign: checksum(out)
        return bytes(out)


def checksum(d):
    i = bytes(d).rfind(b'CHKS')
    if i < 0 or i + 16 > len(d): return
    d[i + 8:i + 16] = b'\0' * 8
    if DRAFT: return
    h = 0x3FAC7125
    for c in memoryview(d).cast('b'):   # signed bytes; * 1025 = (h << 10) + h
        h = (h + c) * 1025 & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    struct.pack_into('>II', d, i + 8, len(d), h)
