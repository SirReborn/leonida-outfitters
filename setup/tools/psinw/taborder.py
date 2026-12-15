"""taborder: colour variants side by side inside every "Wardrobe Studio" tab (2026-12-12). Optional step after
tabwrite (OFF unless run); changes ONLY the order of the item entries inside those tabs.

    python -I taborder.py <shop zmt from tabwrite> <out.zmt> <colour_groups.tsv> [<look_order.tsv>]
    python -I taborder.py check <before.zmt> <after.zmt>

A "Wardrobe Studio" tab = a tab node (kind 0x70734FA0) whose key is joaat("ws_added_<parent grid key hex>"), the key
tabwrite gives it. Order inside such a tab:
  1. pieces of a colour group (colour_groups.tsv from tools/re/scratch-curate/curate2.py: same drawables + tile
     structure + prints, different looks), groups sorted by template id, then group id;
     inside a group: near-grey colours first (light -> dark), then by hue (red, orange, yellow, green, blue, purple; hue + 15 deg so 345..360 counts as red),
     then lightness, then item id. Colour = the 2nd tile-0 tint-mask colour (column tile0_tintmasktint_0_1_2_RGB),
     else stitchtint0_RGB.
  2. pieces in no group, after all groups, in their old relative order.
With look_order.tsv (tools/re/scratch-curate/lookorder.py: id, template, prints, colours; added 2026-12-12 after the
in-game look at batch 3) the order is by DESIGN instead: template id, then print (no print first, then by decoration
preset ids), then the same colour rule, then item id. A piece without a row there goes last, old relative order.
Reason: a colour group asks for the same tile structure, so the same print on a white and on a washed-black tee
(different fabric tiles) was in no group and stayed apart (C12040B0 / D2C9E403; 78D65F76 / B6AC34F0), and exact
copies (64F06928 / B46E81D5) were not side by side.
The entries are permuted IN PLACE (same array, same count, same bytes per entry; 0x2A3854F6 has no ref member), so
no block, ref or map changes; the item -> leaf maps stay valid because every item stays in its tab.
`check` proves it: every node of every menu holds exactly the same multiset of entries (bytes) before and after,
nothing outside the Wardrobe Studio tabs changes order, and it counts the tabs whose order changed.
"""
import colorsys, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import u32
from shopwrite import Shop, MENUS, MENU_SZ, NODE_KIDS, NODE_ITEMS, ENTRY_SZ
from tabwrite import TAB, joaat


def colour_key(r, h):
    t = r[h['tile0_tintmasktint_0_1_2_RGB']].split()
    # a 2-colour tile tint (#FFFFFF #A6A6A6 on both a white and a washed-black tee) is not the piece's colour
    rgb = (t[1] if len(t) == 3 else '') or r[h['stitchtint0_RGB']] or (t[1] if len(t) > 1 else '#000000')
    cr, cg, cb = (int(rgb[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hh, ll, ss = colorsys.rgb_to_hls(cr, cg, cb)
    # chroma test added 2026-12-12: HLS saturation of an off-white (#DCD6CF) is 0.157, it sorted as orange
    grey = ss < 0.15 or ll < 0.08 or ll > 0.95 or max(cr, cg, cb) - min(cr, cg, cb) < 0.10
    return (0, -ll, 0) if grey else (1, (hh + 1 / 24) % 1, -ll)   # hue turned 15 deg: deep reds (350+) sort with red


def load_groups(path):
    rows = [l.rstrip('\n').split('\t') for l in open(path, encoding='utf-8')]
    h = {c: i for i, c in enumerate(rows[0])}
    out = {}
    for r in rows[1:]:
        if r[h['installed']] != 'yes': continue
        out[int(r[h['id']], 16)] = ((r[h['template']], r[h['group']]), colour_key(r, h))
    return out


def load_looks(path):
    """look_order.tsv -> id -> ((template, prints), colour key): order by design, not by colour group."""
    rows = [l.rstrip('\n').split('\t') for l in open(path, encoding='utf-8')]
    h = {c: i for i, c in enumerate(rows[0])}
    return {int(r[h['id']], 16): ((r[h['template']], r[h['prints']]), colour_key(r, h)) for r in rows[1:]}


def load_rank(path):
    """ws-setup: look_rank.tsv (id, group, rank: anonymous numbers made once from look_order.tsv) -> the same order."""
    out = {}
    for l in open(path, encoding='utf-8'):
        if l.startswith('#') or l.startswith('id\t') or not l.strip(): continue
        i, g, r = l.split('\t')[:3]
        out[int(i, 16)] = ((int(g),), (int(r),))
    return out


def tabs(s):
    """Every Wardrobe Studio tab node of the wardrobe menus (unique (block, offset)), with its menu ids."""
    B = s.p.bdata
    menus = {u32(B[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MENUS, MENU_SZ)}
    out = {}
    for mid in sorted(s.wardrobe_menus()):
        for g in s.nodes(menus[mid]):
            gk = u32(B[g[0]], g[1])
            for k in s.node_refs(g[0], g[1] + NODE_KIDS):
                if u32(B[k[0]], k[1] + 4) == TAB and u32(B[k[0]], k[1]) == joaat(f'ws_added_{gk:08x}'):
                    out.setdefault(k, []).append(mid)
    return out


def order(s, groups):
    B = s.p.bdata
    changed, report = 0, []
    for n, mids in sorted(tabs(s).items()):
        locs = s.elems(n[0], n[1] + NODE_ITEMS, ENTRY_SZ)
        ents = [s.raw(e, ENTRY_SZ) for e in locs]
        def key(i_e):
            i, e = i_e
            g = groups.get(u32(e, 0))
            return (0, g[0], g[1], u32(e, 0)) if g else (1, ('', ''), (0, 0, 0), i)
        new = [e for _, e in sorted(enumerate(ents), key=key)]
        assert sorted(new) == sorted(ents)
        ng = len({groups[u32(e, 0)][0] for e in ents if u32(e, 0) in groups})
        nin = sum(u32(e, 0) in groups for e in ents)
        if new != ents:
            changed += 1
            for l, e in zip(locs, new): B[l[0]][l[1]:l[1] + ENTRY_SZ] = e
        report.append(f'tab {u32(B[n[0]], n[1]):08X} (menus {" ".join(f"{m:08X}" for m in mids)}): {len(ents)} pieces, '
                      f'{nin} in {ng} groups, {len(ents) - nin} ungrouped' + ('' if new != ents else ', ORDER UNCHANGED'))
    return changed, report


def snapshot(path):
    """menu id -> node key -> list of entry bytes (in order); and the set of Wardrobe Studio tab keys."""
    s = Shop(open(path, 'rb').read()); B = s.p.bdata
    menus = {u32(B[l[0]], l[1]): l for l in s.elems(s.rbi, s.roff + MENUS, MENU_SZ)}
    out = {}
    for mid, ml in menus.items():
        d = out[mid] = {}
        for n in s.nodes(ml):
            d.setdefault(u32(B[n[0]], n[1]), []).append([s.raw(e, ENTRY_SZ) for e in s.elems(n[0], n[1] + NODE_ITEMS, ENTRY_SZ)])
    ws = {(m, u32(B[n[0]], n[1])) for n, ms in tabs(s).items() for m in ms}
    return out, ws


def check(a_path, b_path):
    a, wsa = snapshot(a_path); b, wsb = snapshot(b_path)
    ok, changed, ntabs = wsa == wsb and set(a) == set(b), set(), 0
    for mid in a:
        if set(a[mid]) != set(b[mid]): ok = False; print(f'menu {mid:08X}: node keys differ'); continue
        for k in a[mid]:
            la, lb = a[mid][k], b[mid][k]
            if len(la) != len(lb): ok = False; print(f'menu {mid:08X} node {k:08X}: node count differs'); continue
            for xa, xb in zip(la, lb):
                if sorted(xa) != sorted(xb): ok = False; print(f'menu {mid:08X} node {k:08X}: entry set differs')
                elif xa != xb:
                    if (mid, k) not in wsa: ok = False; print(f'menu {mid:08X} node {k:08X}: order changed OUTSIDE a Wardrobe Studio tab')
                    changed.add((mid, k))
    print(f'{len(wsa)} (menu, Wardrobe Studio tab) pairs; {len(changed)} with a new order; '
          f'{len({k for _, k in changed})} distinct tab keys changed')
    print('TABORDER CHECK OK: every node holds the same entries, only Wardrobe Studio tab order differs' if ok else 'TABORDER CHECK FAILED')
    return ok


def main():
    if len(sys.argv) == 4 and sys.argv[1] == 'check':
        sys.exit(0 if check(sys.argv[2], sys.argv[3]) else 1)
    if len(sys.argv) not in (4, 5): sys.exit(__doc__)
    s = Shop(open(sys.argv[1], 'rb').read())
    if sys.argv[3] == '--rank': groups = load_rank(sys.argv[4])   # ws-setup
    else: groups = load_looks(sys.argv[4]) if len(sys.argv) == 5 else load_groups(sys.argv[3])
    changed, report = order(s, groups)
    out = s.p.build()
    open(sys.argv[2], 'wb').write(out)
    for l in report: print(l)
    print(f'{len(report)} Wardrobe Studio tab nodes, {changed} reordered; wrote {sys.argv[2]} ({len(out)} bytes)')


if __name__ == '__main__':
    main()
