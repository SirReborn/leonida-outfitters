"""poolwrite.py: read and change POOL SIZES in the game's gameconfig (data.rpf/data/gameconfig.zmt).

  python -I poolwrite.py <gameconfig.zmt> --list [--all-sets] [name or 0xHASH ...]
  python -I poolwrite.py <gameconfig.zmt> <out.zmt> --set 0x4FB9004E=20000 [--set CInventoryItem=9000 ...]
                         [--config-set N] [--max N] [--force]
  python -I poolwrite.py --diff <game.zmt> <new.zmt>          (every byte that differs, decoded)

A pool is named by the joaat of its (lower-cased) class name: `0x4FB9004E`, `4FB9004E` and `CClothingItem` are the
same thing. Names shown by --list come from an optional poolnames.tsv next to this file (hash TAB name; none is
shipped, so names show "-"). Research: handoff/research-out/inventory-cap.md.

File layout (PSIN; struct names are hashes):
  root 0x9C4B0290 { array 0xDC91C85C of config sets 0x638B44E7 (0x20 B) }
  set  { u32 0x9C9EBD31 build bits, u32 0x28E1239F platform bits, u64 0x35977D02 extra bits,
         ref 0xB442A806 -> 0xFBC958E3 (0x558 B) }
  0xFBC958E3 +0x08: 0x279B988A { array 0xD566F590 of 0x239608BB { u32 name hash, i32 size } }
The game reads the sets in file order and each set that matches the running build / platform overwrites the entries
before it (UNVERIFIED: the merge order was not read in the exe; moot for CClothingItem, which only set 0 names). Set 0 is the base set
(matches every build) and holds almost every pool; this tool writes set 0 unless --config-set says otherwise and
WARNS when a later set also names the pool (that entry would win on the platform it matches).

The write is VALUE ONLY: the i32 of the entry and the checksum (CHKS, last 8 bytes of the file: length + hash).
Same file size, same layout, no reference moves. After writing, the tool reads the output back and proves that it
differs from the input in exactly the wanted value bytes + CHKS.

Limits the tool enforces (from the exe, build 1794606036; see the README):
  * 131,070 = the largest pool the engine's pool class can index (17-bit free list, 0x1FFFE = end mark).
  * --max N (default 65,000): the tool's own ceiling, because inventory items keep their children in arrays with
    16-bit counts. --force lifts it up to 131,070.
rules.py cannot end `ALL RULES OK` on this file (it stops at inline arrays, type 80, on the GAME'S OWN file too), so
the proof here is: unchanged rebuild byte-identical, the diff above, fixcheck 0, and rules.py output equal to the
game file's.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64, checksum

ROOT, SET, CFG, POOLS, ENTRY = 0x9C4B0290, 0x638B44E7, 0xFBC958E3, 0x279B988A, 0x239608BB
M_SETS, M_CFGREF, M_POOLS_IN_CFG, M_ARRAY = 0xDC91C85C, 0xB442A806, 0x351C1D6C, 0xD566F590
M_NAME, M_SIZE = 0x46D34109, 0xB2510AA8
ENGINE_MAX = 0x1FFFE   # pool free list: 17-bit index, 0x1FFFE = end of list (exe 0x16CBE00)
DEFAULT_MAX = 65000    # under the u16 child counts of an inventory item (exe 0x2EBB590)


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def load_names():
    names = {}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'poolnames.tsv')
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            c = line.rstrip('\n').split('\t')
            if len(c) >= 2 and not line.startswith('#'):
                try: names[int(c[0], 16)] = c[1]
                except ValueError: pass
    return names


def pool_key(text):
    t = text.strip()
    h = t[2:] if t.lower().startswith('0x') else t
    if len(h) == 8 and all(c in '0123456789abcdefABCDEF' for c in h):
        return int(h, 16)
    if t.lower().startswith('0x'):
        return int(t, 16)
    return joaat(t)


def member(p, stype, name):
    return next(m for m in p.structs[stype][1] if m.name == name)


class GameConfig:
    """Finds every pool entry: sets[i] = dict(build, platform, extra, entries=[(name, size, file offset of size)])."""

    def __init__(s, data):
        p = s.p = Psin(data)
        d = p.d
        # file offset of each block's data
        at = (8 + 16 * len(p.blocks) + 15) & ~15
        s.boff = []
        for t, n in p.blocks:
            s.boff.append(at); at = (at + n + 15) & ~15
        root = p.at(p.root_ref)
        assert root and root[0] == ROOT, 'not a gameconfig: root %r' % (root,)
        for st, sz in ((SET, 0x20), (ENTRY, 8)):
            assert p.structs[st][0] == sz, 'struct %08X size changed' % st
        assert member(p, ENTRY, M_NAME).off == 0 and member(p, ENTRY, M_SIZE).off == 4
        assert member(p, ENTRY, M_SIZE).ty == 20, 'size member is not an i32'
        o_cfg = member(p, SET, M_CFGREF).off
        o_pools = member(p, CFG, M_POOLS_IN_CFG).off + member(p, POOLS, M_ARRAY).off
        rb = p.bdata[root[1]]
        ro = root[2] + member(p, ROOT, M_SETS).off
        sref, scount, scap = u64(rb, ro), u16(rb, ro + 8), u16(rb, ro + 10)
        st = p.at(sref)
        assert st and st[0] == SET and scount == scap
        s.sets = []
        for i in range(scount):
            sb = p.bdata[st[1]]; so = st[2] + i * 0x20
            cset = dict(build=u32(sb, so), platform=u32(sb, so + 4), extra=u64(sb, so + 8), entries=[])
            c = p.at(u64(sb, so + o_cfg))
            if c is not None:
                assert c[0] == CFG, 'set %d: config struct %08X' % (i, c[0])
                cb = p.bdata[c[1]]; co = c[2] + o_pools
                aref, n, cap = u64(cb, co), u16(cb, co + 8), u16(cb, co + 10)
                assert n == cap
                if n:
                    a = p.at(aref)
                    assert a and a[0] == ENTRY and a[2] % 8 == 0 and a[2] + 8 * n <= p.blocks[a[1]][1]
                    eb = p.bdata[a[1]]
                    for k in range(n):
                        eo = a[2] + 8 * k
                        fo = s.boff[a[1]] + eo
                        assert d[fo:fo + 8] == eb[eo:eo + 8]
                        cset['entries'].append((u32(eb, eo), struct.unpack_from('<i', eb, eo + 4)[0], fo + 4))
            s.sets.append(cset)

    def find(s, key, si):
        return [e for e in s.sets[si]['entries'] if e[0] == key]


def set_label(i, c):
    return 'set %2d  build %08X  platform %08X  extra %016X  %4d pools' % (
        i, c['build'], c['platform'], c['extra'], len(c['entries']))


def cmd_list(path, args):
    g = GameConfig(open(path, 'rb').read()); names = load_names()
    all_sets = '--all-sets' in args
    want = [pool_key(a) for a in args if not a.startswith('--')]
    print('%s: %d bytes, %d config sets' % (path, len(g.p.d), len(g.sets)))
    for i, c in enumerate(g.sets):
        print(set_label(i, c))
    for i, c in enumerate(g.sets):
        if i and not all_sets and not want: continue
        rows = [e for e in c['entries'] if not want or e[0] in want]
        if not rows: continue
        print('-- set %d: name hash, name, size, file offset of the size' % i)
        seen = {}
        for name, size, fo in rows:
            dup = '   (DUPLICATE in this set; first value %d)' % seen[name] if name in seen else ''
            seen.setdefault(name, size)
            print('0x%08X\t%s\t%d\t0x%X%s' % (name, names.get(name, '-'), size, fo, dup))
    for w in want:
        if not any(e[0] == w for c in g.sets for e in c['entries']):
            print('0x%08X\t%s\tNOT IN THE FILE (the exe uses its built-in default)' % (w, names.get(w, '-')))


def diff(a, b):
    """[(offset, old bytes, new bytes)] runs of differing bytes; None when lengths differ."""
    if len(a) != len(b): return None
    out, i, n = [], 0, len(a)
    while i < n:
        if a[i] != b[i]:
            j = i
            while j < n and a[j] != b[j]: j += 1
            out.append((i, bytes(a[i:j]), bytes(b[i:j]))); i = j
        else:
            i += 1
    return out


def cmd_diff(pa, pb):
    a, b = open(pa, 'rb').read(), open(pb, 'rb').read()
    ga, gb = GameConfig(a), GameConfig(b); names = load_names()
    if len(a) != len(b):
        print('DIFFERENT SIZE: %d vs %d' % (len(a), len(b))); return 1
    where = {}
    for i, c in enumerate(ga.sets):
        for name, size, fo in c['entries']:
            for k in range(4): where[fo + k] = (i, name, fo)
    chks = len(a) - 8
    changed, other = {}, 0
    for i in range(len(a)):
        if a[i] == b[i]: continue
        if i >= chks: changed['CHKS'] = 1
        elif i in where: changed[where[i]] = 1
        else:
            other += 1
            if other <= 10: print('UNEXPECTED byte at 0x%X: %02X -> %02X' % (i, a[i], b[i]))
    for k in changed:
        if k == 'CHKS':
            print('CHKS  0x%X: %s -> %s' % (chks, a[chks:].hex(), b[chks:].hex()))
        else:
            si, name, fo = k
            print('set %d  0x%08X %s  at 0x%X: %d -> %d' % (si, name, names.get(name, '-'), fo,
                  struct.unpack_from('<i', a, fo)[0], struct.unpack_from('<i', b, fo)[0]))
    nb = sum(1 for i in range(len(a)) if a[i] != b[i])
    c = bytearray(b); checksum(c)
    print('%d bytes differ; %d outside pool sizes and CHKS; checksum of the new file %s' % (
        nb, other, 'OK' if bytes(c) == b else 'WRONG'))
    return 1 if other or bytes(c) != b else 0


def cmd_write(src, dst, args):
    sets, si, limit, force = [], 0, DEFAULT_MAX, False
    it = iter(args)
    for a in it:
        if a == '--set': sets.append(next(it))
        elif a.startswith('--set='): sets.append(a[6:])
        elif a == '--config-set': si = int(next(it))
        elif a == '--max': limit = int(next(it))
        elif a == '--force': force = True
        else: sys.exit('unknown argument ' + a)
    if not sets: sys.exit('nothing to do: give --set NAME=SIZE')
    if os.path.abspath(src) == os.path.abspath(dst): sys.exit('refusing to overwrite the input')
    raw = open(src, 'rb').read()
    g = GameConfig(raw); names = load_names()
    assert g.p.build() == raw, 'unchanged rebuild is not byte-identical: this file is not understood, nothing written'
    c0 = bytearray(raw); checksum(c0)
    assert bytes(c0) == raw, 'the input file\'s own checksum is wrong'
    out = bytearray(raw); want = {}
    for spec in sets:
        k, _, v = spec.partition('=')
        key, val = pool_key(k), int(v, 0)
        if val < 1: sys.exit('%s: size must be at least 1' % spec)
        if val > ENGINE_MAX: sys.exit('%s: over 131,070, the most a pool can index (17-bit free list)' % spec)
        if val > limit and not force:
            sys.exit('%s: over %d (--max). Give --force only after reading the README\'s limits.' % (spec, limit))
        hits = g.find(key, si)
        if not hits:
            sys.exit('0x%08X (%s): not in config set %d. This tool changes values only; it does not add entries.'
                     % (key, k, si))
        for name, size, fo in hits:
            struct.pack_into('<i', out, fo, val); want[fo] = (name, size, val)
            print('set %d  0x%08X %s  at 0x%X: %d -> %d' % (si, name, names.get(name, '-'), fo, size, val))
        if len(hits) > 1:
            print('  NOTE: this set names the pool %d times; all of them were changed' % len(hits))
        for j, c in enumerate(g.sets):
            if j > si:
                for name, size, fo in c['entries']:
                    if name == key:
                        print('  WARNING: set %d (build %08X platform %08X extra %X) also names this pool (size %d) '
                              'and is read later: on a build it matches, THAT value wins' % (
                                  j, c['build'], c['platform'], c['extra'], size))
    checksum(out)
    # proof: only the wanted value bytes and CHKS differ; the copy decodes to the new values
    runs = diff(raw, out)
    chks = len(raw) - 8
    for off, old, new in runs:
        for i in range(off, off + len(old)):
            assert i >= chks or any(fo <= i < fo + 4 for fo in want), 'unexpected change at 0x%X' % i
    g2 = GameConfig(bytes(out))
    assert g2.p.build() == bytes(out), 'the written file does not rebuild to itself'
    for (i, a), b in zip(enumerate(g.sets), g2.sets):
        assert (a['build'], a['platform'], a['extra']) == (b['build'], b['platform'], b['extra'])
        assert len(a['entries']) == len(b['entries'])
        for ea, eb in zip(a['entries'], b['entries']):
            exp = want[ea[2]][2] if ea[2] in want else ea[1]
            assert ea[0] == eb[0] and ea[2] == eb[2] and eb[1] == exp, 'read back mismatch at 0x%X' % ea[2]
    open(dst, 'wb').write(out)
    nb = sum(len(o) for _, o, _ in runs)
    print('wrote %s: %d bytes (same as the input), %d bytes differ = %d size value(s) + CHKS (%s -> %s)' % (
        dst, len(out), nb, len(want), raw[chks:].hex(), bytes(out[chks:]).hex()))
    print('read back OK: every other pool entry of all %d sets unchanged' % len(g.sets))


def main(argv):
    if len(argv) >= 3 and argv[0] == '--diff':
        sys.exit(cmd_diff(argv[1], argv[2]))
    if len(argv) >= 2 and '--list' in argv:
        rest = [a for a in argv if a != '--list']
        return cmd_list(rest[0], rest[1:])
    if len(argv) >= 3 and not argv[1].startswith('--'):
        return cmd_write(argv[0], argv[1], argv[2:])
    sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
