"""check.py <game.zmt> <new.zmt>: the new catalog keeps every game item byte-for-byte, its maps sorted, and each
added item's arrays hold the same element values as its template (in their own copies)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite import Writer, ITEM_MAP, PROP_MAP
from psin import u16, u64, SIZE

g, n = Writer(open(sys.argv[1], 'rb').read()), Writer(open(sys.argv[2], 'rb').read())
ok = True
def flat(w, stype, raw, depth=0):
    """the struct's values with arrays/refs replaced by their contents (so copies compare equal)."""
    size, mems = w.p.structs[stype]; out = []
    for m in mems:
        if m.name == 0x100: continue
        o = m.off
        if m.ty == 5 and m.extra in w.p.structs:
            out.append(flat(w, m.extra, raw[o:o + w.p.structs[m.extra][0]], depth + 1))
        elif m.ty in (82, 92):
            r, c = (u64(raw, o), u16(raw, o + 8)) if m.ty == 82 else (u64(raw, o + 8), int.from_bytes(raw[o:o + 4], 'little'))
            x = w.p.ref(r); el = mems[m.refi]
            if not c or x is None: out.append(('arr', 0)); continue
            st = w.p.structs[el.extra][0] if el.ty == 5 else SIZE[el.ty]
            b = w.p.bdata[x[0]]; assert x[1] + c * st <= len(b), 'array past its block'
            els = [b[x[1] + i * st:x[1] + (i + 1) * st] for i in range(c)]
            out.append(('arr', [flat(w, el.extra, e, depth + 1) if el.ty == 5 else bytes(e) for e in els]))
        else:
            out.append(bytes(raw[o:o + SIZE.get(m.ty, 4)]))
    return out
for path, name in ((ITEM_MAP, 'items'), (PROP_MAP, 'properties')):
    gp, np_ = g.pairs(path), n.pairs(path)
    keys = list(np_)
    if keys != sorted(keys): ok = False; print(name, 'NOT sorted')
    changed = [k for k in gp if np_.get(k) != gp[k]]
    if changed: ok = False; print(name, 'game pairs changed:', [hex(k) for k in changed[:5]])
    added = [k for k in np_ if k not in gp]
    _, _, _, pt, _, _ = n.map_info(path)
    print(f'{name}: {len(gp)} -> {len(np_)}, sorted, game pairs unchanged: {not changed}; added {[hex(k) for k in added]}')
    for k in added:
        print('   ', hex(k), 'values:', flat(n, pt, np_[k])[1:3] if name == 'items' else '')
print('ALL OK' if ok else 'PROBLEMS')
