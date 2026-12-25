"""secondline.py: the second text of an item (label type 00DCA6E6), for salon and tattoo pieces with styles.

    python -I secondline.py write <in catalog_sp.zmt> <out.zmt> <salon_second.json>
    python -I secondline.py check <catalog_sp.zmt> <salon_second.json>

salon_second.json = {"0xID": "label name"} (made by salonwrite.py lists out of recipe/salon/second_lines.tsv).
The shop pages show two lines when the item has this text (script shared, func_9BBCBD): hair = this text big, the look's
(73186832) small; tattoos and nails = the look's text big, this one small. The game's own pieces with styles all have it;
ours are copies of pieces without. An item that has one already is refused; nothing else of the item is touched."""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite import Writer, PROP_MAP
from psin import u16, u32, u64
from textwrite import key_of
KIND = 0x00DCA6E6


def open_(path):
    w = Writer(open(path, 'rb').read()); p = w.p; st = p.structs[w.map_info(PROP_MAP)[3]]
    vm = next(m for m in st[1] if m.name == 0x063FA3F2); loc = next(m for m in p.structs[vm.extra][1] if m.name == 0xC9B8217D)
    el = p.structs[vm.extra][1][loc.refi]; assert loc.ty == 82 and el.ty == 5
    return w, w.pairs(PROP_MAP), vm.off + loc.off, p.structs[el.extra][0]


def texts(w, raw, at, size):
    "[(kind, first label, block, offset, element)]"
    p = w.p; x = p.ref(u64(raw, at)); out = []
    for j in range(u16(raw, at + 8) if x else 0):
        e = bytes(p.bdata[x[0]][x[1] + j * size:x[1] + (j + 1) * size]); a = p.ref(u64(e, 8))
        out.append((u32(e, 0), u32(p.bdata[a[0]], a[1]) if a and u16(e, 16) else 0, a, e))
    return out


def write(src, dst, lines):
    w, props, at, size = open_(src); p = w.p; L = {int(k, 16): key_of(v) for k, v in json.load(open(lines, encoding='utf-8')).items()}
    for i, label in L.items():
        if i not in props: raise SystemExit(f'{i:08X}: no record in this catalog')
        raw = bytearray(props[i]); T = texts(w, raw, at, size)
        if {t[0] for t in T} != {0x73186832, 0x1E32A1BB}: raise SystemExit(f'{i:08X}: other texts than expected: {[f"{t[0]:08X}" for t in T]}')
        e = bytearray(T[0][3]); b, _ = T[0][2]
        struct.pack_into('<I', e, 0, KIND); struct.pack_into('<Q', e, 8, p.mkref(b, w.append(b, struct.pack('<I', label)), u64(e, 8)))
        struct.pack_into('<HH', e, 16, 1, 1)
        r = u64(raw, at); bi = p.ref(r)[0]
        struct.pack_into('<QHH', raw, at, p.mkref(bi, w.append(bi, bytes(e) + b''.join(t[3] for t in T)), r), len(T) + 1, len(T) + 1)      # first, as in the game's own
        props[i] = bytes(raw)
    w.put_pairs(PROP_MAP, props)
    for k in range(len(p.blocks)): p.blocks[k][1] = len(p.bdata[k])
    open(dst, 'wb').write(p.build()); print(f'{len(L)} second lines written')


def check(path, lines):
    w, props, at, size = open_(path); L = {int(k, 16): key_of(v) for k, v in json.load(open(lines, encoding='utf-8')).items()}
    bad = [f'{i:08X}' for i, label in L.items() if i not in props or [(t[0], t[1]) for t in texts(w, props[i], at, size)][:1] != [(KIND, label)]]
    if bad: raise SystemExit(f'{len(bad)} pieces without their second line, first {bad[0]}: SECOND LINES BAD')
    print(f'{len(L)} second lines are as in the recipe: SECOND LINES OK')


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] not in ('write', 'check'): sys.exit(__doc__)
    {'write': write, 'check': check}[sys.argv[1]](*sys.argv[2:])
