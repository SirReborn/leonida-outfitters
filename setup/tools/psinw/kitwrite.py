"""kitwrite.py: build an ADD-ON MetaPed kit file (CHARACTER_KITS, PSIN .zmt) holding only chosen kit assets.

    python -I kitwrite.py <game character_kits_streamed.zmt> <out.zmt> <zkit dir> <id>[@<model>] ... [--ids=<file>]
    python -I kitwrite.py --dump <kit.zmt | .zkit>           (every asset: section, id, template, category)

Why (always-loaded-kits.md): the game registers `packs/base/data/character_kits_streamed` as data-file type
CHARACTER_KITS (459, cs-joaat 0x43DD7DA3) in `common.rpf/changesets/ccs_core_metaped_nonrpf.meta`. That mounter
(vtable .rdata 0x62EB300, load 0x58AD850 -> 0x58AD890, on-loaded 0x3E46D00) keeps every loaded file by name hash and
MERGES each file's asset and bundle sections into the kit stores (0x558F600 / 0x558FA50). So a second file of that
type, registered by our pack's changeset, makes its kits resident like the game's own, and ships none of Rockstar's
other records.

Input: the game's zmt is used only as the container template (its LSCH / LENM / LSNS / LGID / LRSC sections, i.e.
the schema the engine checks, R9 of psin-loader-rules.md); none of its blocks are kept. The assets are copied from
the NPC .zkit PSO resources (`vicerpf cat packs.rpf/packs/base/data/character_kits_streamed.rpf/<model>.zkit`),
which are the same structures as the game holds them in memory (vicerpf src/pso/resource.rs: regions {type, size,
ptr}, PSIN-style refs inside). Struct types are mapped resource -> zmt by LSCH signature (synthetic 0x100.. names
differ per file, signatures do not). Each asset is deep-copied (states, drawables map, tag maps ...) into packed
blocks of its type; shared sub-objects stay shared. A template (TemplateName +4) that is not in the game's resident
zmt is added too (from the same zkit), recursively.
<id>@<model>: look only in <zkit dir>/<model>.zkit; plain <id>: every .zkit in the dir.
Check every output: rules.py (only the game file's own inline_array FAILs may remain), fixcheck.py 0, --dump.
"""
import os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64, checksum, a16, SIZE

KIT, ROOT = 0xF795E8BA, 0x8DCB4CF5
PSIZE = {17: 1, 16: 1, 18: 2, 19: 2, 20: 4, 21: 4, 74: 4, 75: 4, 33: 4, 22: 8, 23: 8, 79: 8, 7: 8}
REFTY_FORBIDDEN = {4, 10, 12, 66, 68, 71, 73, 82, 86, 88, 90, 94, 102, 103, 115, 117, 118, 119}


def lsch_sigs(p):
    l = p.sec(b'LSCH'); b = p.d[l[1] + 8:l[1] + l[2]]; q = 0; out = {}
    while q + 32 <= len(b) and b[q + 16:q + 24] == b'\xaa' * 8:
        out[u32(b, q)] = u32(b, q + 4); q += 32
    return out


class Res:
    """A PSO resource (.zkit): schemas, regions, root ref."""
    def __init__(s, data, name=''):
        d = s.d = bytes(data); s.name = name
        assert d[0x10:0x14] == b'0DRP', name
        def ptr(o):
            v = u64(d, o)
            assert 0x50000000 <= v < 0x50000000 + len(d), (name, hex(o), hex(v))
            return v - 0x50000000
        s.structs, s.sigs = {}, {}
        sp = ptr(0x28)
        for k in range(u16(d, 0x48)):
            e = sp + 32 * k
            nm, sig, size, cnt = u32(d, e), u32(d, e + 4), u32(d, e + 24), u16(d, e + 30)
            mp = ptr(e + 16) if cnt else 0
            from psin import Member
            s.structs[nm] = (size, [Member(d, mp + 16 * i) for i in range(cnt)])
            s.sigs[nm] = sig
        s.regions = []
        rp = ptr(0x38)
        for k in range(u16(d, 0x4C)):
            e = rp + 16 * k
            t, n = u32(d, e), u32(d, e + 4)
            s.regions.append((t, ptr(e + 8) if n else 0, n))
        s.root_ref = u64(d, 0x20)

    def ref(s, r):
        if (r & 0x00FFFFFFFFFFFFFF) == 0: return None
        return (r & 0xFFFFF) - 1, (r >> 20) & 0xFFFFFFFFF

    def bytes_at(s, ri, off, n):
        t, at, size = s.regions[ri]
        assert off + n <= size, (s.name, ri, off, n, size)
        return s.d[at + off:at + off + n]


def stride(schema, t):
    return schema[t][0] if t in schema else PSIZE[t]


class Writer:
    def __init__(s, game):
        s.g = game
        s.gsch = game.structs
        s.gsig = lsch_sigs(game)
        s.bytype = {}        # dst type -> block index
        s.blocks = []        # [type, bytearray]
        s.memo = {}
        s.stats = {}

    def block(s, t):
        if t not in s.bytype:
            s.bytype[t] = len(s.blocks); s.blocks.append([t, bytearray()])
        return s.bytype[t]

    def map_type(s, res, t):
        if t <= 0xFF: return t
        sig = res.sigs[t]
        hits = [n for n, g in s.gsig.items() if g == sig]
        assert len(hits) == 1, (res.name, hex(t), hex(sig), hits)
        assert res.structs[t][0] == s.gsch[hits[0]][0], ('size', hex(t))
        return hits[0]

    def copy(s, res, r, count):
        """Copy `count` elements at source ref r; returns the new ref."""
        x = res.ref(r)
        if x is None: return 0
        ri, off = x
        stype = res.regions[ri][0]
        dtype = s.map_type(res, stype)
        st = stride(s.gsch, dtype)
        assert off % st == 0, ('off-stride source', res.name, hex(stype), off)
        key = (res.name, ri, off, count)
        if key in s.memo: return s.memo[key]
        bi = s.block(dtype)
        buf = s.blocks[bi][1]
        at = len(buf)
        buf += res.bytes_at(ri, off, st * count)
        newref = Psin.mkref(bi, at)
        s.memo[key] = newref
        s.stats[dtype] = s.stats.get(dtype, 0) + count
        if dtype > 0xFF:
            for k in range(count):
                s.fix(res, dtype, bi, at + k * st)
        elif dtype == 7:
            raise AssertionError('type-7 ref array not expected in kit files')
        return newref

    def fix(s, res, t, bi, base):
        """Walk struct t at blocks[bi] + base (bytes are source bytes): copy what its refs point at, rewrite refs."""
        ms = s.gsch[t][1]
        buf = s.blocks[bi][1]
        for m in ms:
            if m.name == 0x100: continue
            o = base + m.off
            if m.ty == 5:
                s.fix(res, m.extra, bi, o); buf = s.blocks[bi][1]
            elif m.ty in (80, 83, 84):
                el = ms[m.refi]
                if el.ty == 5:
                    es = s.gsch[el.extra][0]
                    for k in range(m.extra & 0xFFFF):
                        s.fix(res, el.extra, bi, o + k * es)
                else:
                    assert el.ty not in REFTY_FORBIDDEN and el.ty not in (7, 92, 113), ('inline array of refs', hex(t))
            elif m.ty == 92:
                n0, n = u32(buf, o), u32(buf, o + 4)
                assert n0 == n, ('92 counts', hex(t), n0, n)
                r = u64(buf, o + 8)
                nr = s.copy(res, r, n) if n else 0
                buf = s.blocks[bi][1]
                struct.pack_into('<Q', buf, o + 8, nr)
            elif m.ty == 113:
                n, cap = u16(buf, o + 0x10), u16(buf, o + 0x12)
                assert n == cap, ('113 counts', hex(t))
                r = u64(buf, o + 8)
                nr = s.copy(res, r, n) if n else 0
                buf = s.blocks[bi][1]
                struct.pack_into('<Q', buf, o + 8, nr)
            elif m.ty == 7:
                r = u64(buf, o)
                nr = s.copy(res, r, 1)
                buf = s.blocks[bi][1]
                struct.pack_into('<Q', buf, o, nr)
            elif m.ty in REFTY_FORBIDDEN:
                assert u64(buf, o) == 0, ('unhandled ref type', m.ty, hex(t))

    def build(s, assets_by_section, out_path):
        """assets_by_section: {section: [(res, src ref of the 0x58 record)]}"""
        root = bytearray(0xC0)
        for sct, lst in sorted(assets_by_section.items()):
            if not lst: continue
            bi = s.block(KIT)
            first, start = None, len(s.blocks[bi][1])
            for res, r in lst:
                nr = s.copy(res, r, 1)
                first = first if first is not None else nr
            n = len(lst)
            # the section's records must be contiguous (kit records hold no refs to other kit records)
            assert len(s.blocks[bi][1]) == start + 0x58 * n, 'section records not contiguous'
            o = sct * 0x30 + 8
            struct.pack_into('<IIQ', root, o, n, n, first)
        # check contiguity of each section's records
        rb = s.block(ROOT)
        s.blocks[rb][1] += root
        g = s.g
        g.blocks = [[t, len(b)] for t, b in s.blocks]
        g.bdata = [b for t, b in s.blocks]
        out = bytearray(g.build())
        # root ref (LRSC +0x18)
        i = out.find(b'LRSC')
        struct.pack_into('<Q', out, i + 0x18, Psin.mkref(rb, 0))
        checksum(out)
        open(out_path, 'wb').write(out)
        return out


def kit_records(res_or_psin, is_res):
    """[(section, id, template, category, ref)] of a kit file."""
    out = []
    if is_res:
        r = res_or_psin
        ri, off = r.ref(r.root_ref)
        root = r.bytes_at(ri, off, 0xC0)
        for sct in (0, 1):
            o = sct * 0x30 + 8
            n, ref = u32(root, o + 4), u64(root, o + 8)
            if not n: continue
            bi, bo = r.ref(ref)
            for k in range(n):
                rec = r.bytes_at(bi, bo + 0x58 * k, 0x58)
                out.append((sct, u32(rec, 0), u32(rec, 4), u32(rec, 0x18), Psin.mkref(bi, bo + 0x58 * k)))
    else:
        p = res_or_psin
        bi, off = p.ref(p.root_ref)
        root = p.bdata[bi][off:off + 0xC0]
        for sct in (0, 1):
            o = sct * 0x30 + 8
            n, ref = u32(root, o + 4), u64(root, o + 8)
            if not n: continue
            b2, bo = p.ref(ref)
            for k in range(n):
                rec = p.bdata[b2][bo + 0x58 * k:bo + 0x58 * (k + 1)]
                out.append((sct, u32(rec, 0), u32(rec, 4), u32(rec, 0x18), Psin.mkref(b2, bo + 0x58 * k)))
    return out


def load_any(path):
    d = open(path, 'rb').read()
    if d[:4] == b'PSIN': return Psin(d), False
    return Res(d, os.path.basename(path)), True


def main(a):
    if a[0] == '--dump':
        x, isr = load_any(a[1])
        for sct, i, tpl, cat, _ in kit_records(x, isr):
            print(f'{sct}\t{i:08X}\t{tpl:08X}\t{cat:08X}')
        return
    game_path, out_path, zdir = a[0], a[1], a[2]
    want = []
    for x in a[3:]:   # --ids=<file>: one <id>[@<model>] per line (first column)
        if x.startswith('--ids='):
            want += [l.split()[0] for l in open(x[6:], encoding='utf-8') if l.strip()]
        else:
            want.append(x)
    game = Psin(open(game_path, 'rb').read())
    resident = {i for _, i, _, _, _ in kit_records(game, False)}
    cache = {}
    def res(model):
        if model not in cache:
            cache[model] = Res(open(os.path.join(zdir, model + '.zkit'), 'rb').read(), model)
            cache[model].recs = {i: (sct, tpl, r) for sct, i, tpl, cat, r in kit_records(cache[model], True)}
        return cache[model]
    models = sorted(f[:-5] for f in os.listdir(zdir) if f.endswith('.zkit'))
    chosen, order = {}, []
    def add(i, model_hint, why):
        if i in chosen or i in resident: return
        cands = [model_hint] if model_hint else models
        for m in cands:
            r = res(m)
            if i in r.recs:
                sct, tpl, ref = r.recs[i]
                chosen[i] = (m, sct, ref, why); order.append(i)
                if tpl and tpl not in resident:
                    add(tpl, m, f'template of {i:08X}')
                return
        raise SystemExit(f'{i:08X}: not found in {cands}')
    for w in want:
        i, _, m = w.partition('@')
        add(int(i, 16), m or None, 'asked')
    w = Writer(game)
    by = {}
    for i in order:
        m, sct, ref, why = chosen[i]
        by.setdefault(sct, []).append((res(m), ref))
    # one KIT block, sections in order: copy section 0's records first, then section 1's (contiguous)
    out = w.build(by, out_path)
    for i in order:
        m, sct, ref, why = chosen[i]
        rr = res(m); sct_, tpl, _ = rr.recs[i]
        print(f'{i:08X}\tsection {sct}\ttemplate {tpl:08X}{" (resident)" if tpl in resident else ""}\tfrom {m}\t{why}')
    print('blocks:', ', '.join(f'{t:08X} x{w.stats.get(t, 0)}' for t, _ in w.blocks))
    print(f'wrote {out_path}: {len(out)} bytes, {len(order)} assets')


if __name__ == '__main__':
    main(sys.argv[1:])
