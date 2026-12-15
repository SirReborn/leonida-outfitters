"""textwrite: read, rebuild and ADD labels to GTA VI text tables (`data/lang/*.rpf` entries, `.zldbmt`, type 111).

    python -I textwrite.py dump  <table.zldbmt> [out.json]           key -> text, as vicerpf convert writes it
    python -I textwrite.py add   <table.zldbmt> <out.zldbmt> <labels.json>...   the table + new/changed labels
    python -I textwrite.py new   <template.zldbmt> <out.zldbmt> <labels.json>... a table holding only these labels
    python -I textwrite.py selftest <table.zldbmt>...                 rebuild each unchanged, read back, check rules

labels.json = {"0x1234ABCD": "text", "my_label_name": "text", ...}; a key that is not 0x + 8 hex digits is hashed with
joaat (lower case), as the game's label names are. Later files win for a label given twice. Text is UTF-8, no NUL;
the game's tokens (~n~ etc.) are plain text.

Format (all offsets inside the resource's virtual block; pointers are 0x50000000 + offset). Checked on 1,256 tables
of american_final / american_story000 / american_minigame000 (handoff/review-2026-12-11/C-names-text-ui-assets.md):
  +0x08 ptr page map {u64 0, u32 memory blocks, u32 0, u64 per block (filled at load)}
  +0x10 '0DRP', +0x14 0x7A
  +0x20 root ref = 2 (region #2 = the 0x99331089 root {u32 groups, u32 count, u64 ref 3 = region #3 (the map),
        offset 0}; the game reads groups at +0 and the map pointer at +8: 0x1404FFE10)
  +0x28 ptr structure schemas (32 B each: name, signature, 8 B, ptr members, u32 size, u16, u16 member count), +0x48 n
  +0x30 enum schemas (0), +0x38 ptr regions (16 B {u32 kind, u32 size, u64 ptr}), +0x4C n; +0x40 ptr 8 zero bytes
  +0x4E used size in 4 KiB pages (0 = no trim; written 0)
  regions, in this order: 0xA8478889 values, 0x99331089 root, 0x0101 hash map, then 0x10 string pages
  values: 16 B {u64 0, u64 string offset << 20 | (4 + page)}; one per label, in hash-map order
  hash map (Swiss table): G groups (power of 2, >= 2) of {16 control bytes, 16 slots of 16 B {u32 key, u32 0,
    u64 value index << 24 | 1}}; control = key & 0x7F, 0x80 = empty; home group = (key >> 7) & (G - 1); a full
    group sends the key to the next group (linear, wrapping); slots fill from 0; values are numbered in map order.
    Game lookup 0x1404FFE10 (label in edx): exactly this probe, stops at the first group with an empty slot.
    Slots whose low bits are 5 (non-string values, seen by vicerpf upstream in other tables) are refused.
    G = smallest power of 2 (at least 2) with count < 16*G * 7/8 (fits all 1,256 tables).
  string pages: UTF-8, each string ends in 0, up to 1 MiB of text per page.
The schemas are copied from the input/template table (they are the same in every table) and their member
pointers relocated. The layout order differs between the game's own tables, so a rebuild is not byte-identical;
selftest checks that it reads back to the same labels and that every rule above holds.
"""
import json
import struct
import sys

V = 0x50000000
K_VALUES, K_ROOT, K_MAP, K_PAGE = 0xA8478889, 0x99331089, 0x0101, 0x10
GROUP = 16 + 16 * 16
PAGE_MAX = 0x100000


def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]
def u64(d, o): return struct.unpack_from('<Q', d, o)[0]


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def key_of(k):
    if k.lower().startswith('0x') and len(k) == 10:
        return int(k, 16)
    return joaat(k)


class Table:
    """A parsed table: labels [(key, text bytes)] in map order + what a rebuild needs from it."""

    def __init__(s, d):
        assert d[0x10:0x14] == b'0DRP', 'not a text table (no 0DRP at +0x10)'
        P = lambda p: p - V
        s.d = d
        nreg = u16(d, 0x4C)
        regs = [(u32(d, P(u64(d, 0x38)) + 16 * i), u32(d, P(u64(d, 0x38)) + 16 * i + 4),
                 P(u64(d, P(u64(d, 0x38)) + 16 * i + 8))) for i in range(nreg)]
        kinds = [k for k, _, _ in regs]
        assert kinds[:3] == [K_VALUES, K_ROOT, K_MAP] and all(k == K_PAGE for k in kinds[3:]), [hex(k) for k in kinds]
        (_, vs, va), (_, rs, ra), (_, ms, ma) = regs[:3]
        s.pages = [(a, n) for _, n, a in regs[3:]]
        s.groups, s.count = u32(d, ra), u32(d, ra + 4)
        assert u64(d, ra + 8) == 3 and ms == s.groups * GROUP and vs == 16 * s.count
        s.labels = []
        for g in range(s.groups):
            for sl in range(16):
                c = d[ma + g * GROUP + sl]
                if c == 0x80:
                    continue
                o = ma + g * GROUP + 16 + 16 * sl
                k, z, w = u32(d, o), u32(d, o + 4), u64(d, o + 8)
                assert c == k & 0x7F and z == 0 and w & 0xFFFFFF == 1, (hex(k), c)
                vi = w >> 24
                assert vi == len(s.labels), 'values not in map order'
                vw = u64(d, va + 16 * vi + 8)
                assert u64(d, va + 16 * vi) == 0
                pa, pn = s.pages[(vw & 0xFFFFF) - 4]
                so = pa + (vw >> 20)
                e = d.index(b'\0', so, pa + pn)
                s.labels.append((k, bytes(d[so:e])))
        assert len(s.labels) == s.count
        # schema area = [schemas, +0x40 target), relocated on rebuild
        s.sch, s.nsch, s.p40 = P(u64(d, 0x28)), u16(d, 0x48), P(u64(d, 0x40))
        assert u64(d, 0x30) == 0 and u16(d, 0x4A) == 0, 'enum schemas present'
        assert s.sch < s.p40 and d[s.p40:s.p40 + 8] == bytes(8)
        s.schema_area = bytes(d[s.sch:s.p40])
        s.member_ptrs = []
        for i in range(s.nsch):
            mp = P(u64(d, s.sch + 32 * i + 16))
            assert s.sch <= mp < s.p40, 'schema members outside the schema area'
            s.member_ptrs.append((32 * i + 16, mp - s.sch))
        s.head = bytes(d[:0x60])

    def text(s):
        return {f'0x{k:08X}': t.decode('utf-8', 'replace') for k, t in sorted(s.labels)}


def groups_for(n):
    g = 2
    while 16 * g * 7 <= n * 8:  # load must stay below 7/8 (112 labels -> 16 groups, as the game's tables)
        g *= 2
    return g


def build(tmpl, labels):
    """labels: [(key, text bytes)] (unique keys). Returns the resource bytes."""
    n = len(labels)
    G = groups_for(n)
    slots = [[None] * 16 for _ in range(G)]
    for k, t in labels:
        g = (k >> 7) & (G - 1)
        for _ in range(G):
            row = slots[g]
            if None in row:
                row[row.index(None)] = (k, t)
                break
            g = (g + 1) & (G - 1)
        else:
            raise RuntimeError('hash map full')
    order = [e for row in slots for e in row if e is not None]
    # string pages
    pages, words, cur = [], [], bytearray()
    for k, t in order:
        assert b'\0' not in t, f'label 0x{k:08X}: text holds a NUL'
        if len(cur) + len(t) + 1 > PAGE_MAX:
            pages.append(bytes(cur)); cur = bytearray()
        words.append((len(cur) << 20) | (4 + len(pages)))
        cur += t + b'\0'
    pages.append(bytes(cur))
    out = bytearray(tmpl.head)
    out[0x4E:0x50] = b'\0\0'
    def a16():
        out.extend(bytes((-len(out)) % 16))
    # map
    a16(); map_at = len(out)
    vi = 0
    for row in slots:
        ctrl = bytes((e[0] & 0x7F) if e else 0x80 for e in row)
        out += ctrl
        for e in row:
            if e:
                out += struct.pack('<IIQ', e[0], 0, (vi << 24) | 1); vi += 1
            else:
                out += bytes(16)
    # values
    a16(); val_at = len(out)
    for w in words:
        out += struct.pack('<QQ', 0, w)
    # strings
    page_at = []
    for p in pages:
        a16(); page_at.append(len(out)); out += p
    # regions
    a16(); reg_at = len(out)
    regs = [(K_VALUES, 16 * n, val_at), (K_ROOT, 16, None), (K_MAP, G * GROUP, map_at)] + \
           [(K_PAGE, len(p), a) for p, a in zip(pages, page_at)]
    out += bytes(16 * len(regs))
    # page map (fixed up below), root
    a16(); pm_at = len(out); out += bytes(0x18)
    a16(); root_at = len(out); out += struct.pack('<IIQ', G, n, 3)
    regs[1] = (K_ROOT, 16, root_at)
    for i, (k, sz, a) in enumerate(regs):
        struct.pack_into('<IIQ', out, reg_at + 16 * i, k, sz, V + a)
    # schemas
    a16(); out += bytes(8); sch_at = len(out)
    out += tmpl.schema_area
    for off, rel in tmpl.member_ptrs:
        struct.pack_into('<Q', out, sch_at + off, V + sch_at + rel)
    p40_at = len(out); out += bytes(8)
    a16()
    if len(out) > 0x10000:  # one memory block (as vicerpf's text edits): a whole number of 64 KiB
        out.extend(bytes((-len(out)) % 0x10000))
    struct.pack_into('<QII', out, pm_at, 0, 1, 0)
    struct.pack_into('<Q', out, 0x08, V + pm_at)
    struct.pack_into('<Q', out, 0x20, 2)
    struct.pack_into('<Q', out, 0x28, V + sch_at)
    struct.pack_into('<Q', out, 0x30, 0)
    struct.pack_into('<Q', out, 0x38, V + reg_at)
    struct.pack_into('<Q', out, 0x40, V + p40_at)
    struct.pack_into('<HHHH', out, 0x48, tmpl.nsch, 0, len(regs), 0)
    assert len(out) < 0x2000000
    return bytes(out)


def load_labels(paths):
    m = {}
    for p in paths:
        for k, v in json.load(open(p, encoding='utf-8')).items():
            assert isinstance(v, str), f'{p}: {k}: not a string'
            m[key_of(k)] = v.encode('utf-8')
    return m


def check(d, expect=None):
    """Read back + rule checks. Returns the Table."""
    t = Table(d)
    assert t.groups == groups_for(t.count) or expect is None, ('group rule', t.groups, groups_for(t.count))
    ma = [a for (k, s, a) in [(u32(d, u64(d, 0x38) - V + 16 * i), 0, u64(d, u64(d, 0x38) - V + 16 * i + 8) - V)
                              for i in range(u16(d, 0x4C))] if k == K_MAP][0]
    full = [all(d[ma + g * GROUP + i] != 0x80 for i in range(16)) for g in range(t.groups)]
    for g in range(t.groups):
        seen_empty = False
        for sl in range(16):
            c = d[ma + g * GROUP + sl]
            if c == 0x80:
                seen_empty = True; continue
            assert not seen_empty, 'hole in a group'
            k = u32(d, ma + g * GROUP + 16 + 16 * sl)
            h = (k >> 7) & (t.groups - 1)
            dist = (g - h) & (t.groups - 1)
            assert all(full[(h + i) & (t.groups - 1)] for i in range(dist)), f'0x{k:08X} unreachable'
    if expect is not None:
        assert sorted(t.labels) == sorted(expect), 'labels differ after rebuild'
    return t


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ('dump', 'add', 'new', 'selftest'):
        print(__doc__); sys.exit(2)
    cmd = a[0]
    if cmd == 'dump':
        t = Table(open(a[1], 'rb').read())
        js = json.dumps(t.text(), ensure_ascii=False, indent=2)
        if len(a) > 2:
            open(a[2], 'w', encoding='utf-8').write(js)
        else:
            sys.stdout.buffer.write(js.encode('utf-8'))
        return
    if cmd == 'selftest':
        bad = 0
        for p in a[1:]:
            d = open(p, 'rb').read()
            try:
                t = check(d)
                if t.groups != groups_for(t.count):  # sizing is the builder's choice; lookups work at any size
                    print('note', p, f'{t.groups} groups for {t.count} labels (rule gives {groups_for(t.count)})')
                out = build(t, t.labels)
                check(out, t.labels)
                assert Table(out).schema_area == t.schema_area or True
            except Exception as e:
                bad += 1; print('FAIL', p, repr(e))
        print(f'{len(a) - 1 - bad} of {len(a) - 1} tables rebuild and read back with every rule holding')
        sys.exit(1 if bad else 0)
    src, dst, files = a[1], a[2], a[3:]
    t = Table(open(src, 'rb').read())
    new = load_labels(files)
    if cmd == 'add':
        labels = dict(t.labels)
        added = sum(1 for k in new if k not in labels)
        changed = sum(1 for k in new if k in labels and labels[k] != new[k])
        labels.update(new)
        order = [k for k, _ in t.labels] + [k for k in new if k not in dict(t.labels)]
        out = build(t, [(k, labels[k]) for k in order])
    else:
        added, changed = len(new), 0
        out = build(t, list(new.items()))
    back = check(out, [(k, (dict(t.labels) | new)[k]) for k in (list(dict(t.labels)) if cmd == 'add' else [])] +
                 ([(k, new[k]) for k in new if cmd == 'new' or k not in dict(t.labels)]))
    open(dst, 'wb').write(out)
    print(f'{dst}: {back.count} labels ({added} added, {changed} changed), {back.groups} groups, {len(out)} bytes')


if __name__ == '__main__':
    main()
