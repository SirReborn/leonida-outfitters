# Schema-driven reader for PSO resources (zmap / ztyp), after vicerpf src/pso/resource.rs
import struct

class Pso:
    """structs: hash -> (size, [(name, off, type, ref, extra)]); blocks: [(type, at, size)] (region n = blocks[n-1])"""
    def __init__(s, d, virt=None):
        s.d = d
        assert d[0x10:0x14] == b'0DRP', 'not a PSO resource'
        s.virt = virt
        n_s, n_e, n_r = struct.unpack_from('<HHH', d, 0x48)
        sp, ep, rp = struct.unpack_from('<QQQ', d, 0x28)
        s.root = struct.unpack_from('<Q', d, 0x20)[0]
        raw = []
        for i in range(n_r):
            t, n, p = struct.unpack_from('<IIQ', d, rp - 0x50000000 + 16 * i)
            raw.append((t, n, p))
        if s.virt is None:
            s.virt = s._virt(raw)
        s.blocks = [(t, s.ptr(p) if n else 0, n) for t, n, p in raw]
        s.structs = {}
        for i in range(n_s):
            o = sp - 0x50000000 + 32 * i
            name, = struct.unpack_from('<I', d, o)
            mp, size, _, cnt = struct.unpack_from('<QIHH', d, o + 16)
            m = []
            for k in range(cnt):
                nm, off, ty, sub, ref, extra = struct.unpack_from('<IIBBHI', d, mp - 0x50000000 + 16 * k)
                m.append((nm, off, ty, ref, extra))
            s.structs[name] = (size, m)

    def _virt(s, raw):
        # The virtual size is not stored in an extracted file. Physical regions are packed from 0x60000000, so the
        # physical block is at least as long as their end; callers pass the exact size from `ls -l` when there are any.
        if any(0x60000000 <= p < 0x70000000 and n for t, n, p in raw):
            raise ValueError('needs the virtual size')
        return len(s.d)

    def ptr(s, p):
        if 0x50000000 <= p < 0x60000000: return p - 0x50000000
        if 0x60000000 <= p < 0x70000000: return p - 0x60000000 + s.virt
        raise ValueError('pointer %x' % p)

    def ref(s, r):
        if r & ((1 << 56) - 1) == 0: return None
        t, at, n = s.blocks[(r & 0xFFFFF) - 1]
        return t, at + ((r >> 20) & ((1 << 36) - 1))

    def off(s, st, name):
        for nm, off, ty, ref, extra in s.structs[st][1]:
            if nm == name: return off
        return None

    def mem(s, st, name):
        for m in s.structs[st][1]:
            if m[0] == name: return m
        return None
