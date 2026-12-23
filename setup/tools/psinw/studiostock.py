"""Our tattoos, piercings and grillz on sale in the game's own tattoo studios (Immersive).   studiostock.py <in> <out> <recipe folder: tattoos.tsv, piercings.tsv>
A tattoo keeps the tile it has in the lists of the page; a studio gets one stock line per tattoo on its own list, never the stock all studios share.
Standard = all ten studios. A tattoo is sold to both characters, a piercing or grillz to the one it is made for. cost_free becomes a cash price."""
import csv, json, os, struct, subprocess, sys, collections
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), ''); R = os.path.join(sys.argv[3], ''); sys.path.insert(0, T)
from storewrite import Shop, arr, append, last_block, set_arr, u32, u64, joaat
from pricewrite import Price, COST_FREE, COST_SHOP_DEFAULT, M_BAC, COSTS_AT, T_COST
JASON, LUCIA, GROUP, NOSE, GRILLZ = 0x5552F91C, 0x3C360116, 0x2587FED1, 0x9CA4DAC5, 0x0AC93C74
SETS = {JASON: 0x5690B948, LUCIA: 0x50B053D5}; TREE = {'Jason': JASON, 'Lucia': LUCIA}
STORE = {'Dominion Ink': (0x028BF220, 0xBE8BC243), 'Black Spot': (0x2431B20B, 0x08435CAA), 'Hyper Ink': (0x3F69907C, 0x20332F9A), 'Twa Ponya': (0x8E36096E, 0xBF304384),
         "Layin' Ink": (0xC57E9CA8, 0xE5CC3AC5), 'Cross My Heart': (0xF2C5528B, 0x97B9F4A0), 'Inkomplete': (0xA095AE2D, 0xD17A6818), 'The Inked Mermaid': (0x1BA20ABA, 0x3ADC9E6A),
         'Blood Sugar': (0xBBC4648A, 0x6E292177), 'Freedom': (0x7E65D03C, 0x7BE22078)}
STORE['Inked Mermaid'] = STORE['The Inked Mermaid']; TEN = [k for k in STORE if k != 'Inked Mermaid']; NEVER = {'72F90962'}
rd = lambda f: list(csv.DictReader(open(f, encoding='utf-8-sig'), delimiter='\t'))


def lists():
    t = [r for r in rd(R + 'tattoos.tsv') if r['status'] == 'In' and r['kit'] not in NEVER]
    p = [r for r in rd(R + 'piercings.tsv') if r['place'] == 'Salon' and r['sold_in'] == 'salon or studio' and any(x in STORE for x in r['shops'].split('; '))]
    for r in p:
        if not all(x in STORE for x in r['shops'].split('; ')): sys.exit(f"{r['kit']}: sold in a studio and elsewhere ({r['shops']}): one of the two builders must take it whole")
    ids = [r['kit'] for r in t + p]
    if len(ids) != len(set(ids)): sys.exit('a piece is twice in the lists')
    for r in t + p:
        if not r['price'].isdigit() or int(r['price']) < 1: sys.exit(f"{r['kit']}: no price")
    return t, p


def add_tile(s, stype, parent, key):
    """a new tile (node 2587FED1, all other fields 0, as every variant tile) at the end of a section; the section may hold single pieces too, as the game's own do"""
    B = s.p.bdata; N = s.nodes(stype)
    if any(n[2] == key for n in N): return
    b, o = next(n[:2] for n in N if n[2] == parent); r, n, _ = arr(B[b], o + 0x18); old = b''
    if n: kb, ko = s.p.ref(r); old = bytes(B[kb][ko:ko + 8 * n])
    nb, rb = last_block(s.p, 0x89140876), last_block(s.p, 7); no = append(s.p, nb, struct.pack('<II48x', key, GROUP))
    set_arr(s.p, B[b], o + 0x18, rb, append(s.p, rb, old + struct.pack('<Q', s.p.mkref(nb, no))), n + 1)


def main(base, out):
    os.makedirs(out, exist_ok=True); j = lambda d, f: os.path.join(d, f)
    if os.path.realpath(base) == os.path.realpath(out): sys.exit('out must be another folder than base')
    tat, prc = lists(); s = Shop(open(j(base, 'shop.zmt'), 'rb').read()); B = s.p.bdata; lines, labels, log = [], {}, []
    at = {t: {i: k for b, o, k, _ in s.nodes(t) for i in s.entries(b, o)} for t in (JASON, LUCIA)}
    kind = {t: {k: u32(B[b], o + 4) for b, o, k, _ in s.nodes(t)} for t in at}
    for r in tat:
        i = int(r['kit'], 16)
        for sex, t in enumerate((JASON, LUCIA)):
            if i not in at[t]: sys.exit(f"{r['kit']} {r['name']}: no tile in the tree {t:08X}: the base is not the finished 2.0 pack")
            lines += [(t, STORE[x][sex], i, at[t][i]) for x in (TEN if r['studio'] == 'Standard' else [r['studio']])]
    group = collections.defaultdict(list); [group[r['who'], r['list_no']].append(r) for r in prc]
    for (who, no), g in group.items():
        t = TREE[who]; miss = [r for r in g if int(r['kit'], 16) not in at[t]]
        if miss:
            has = {at[t][int(r['kit'], 16)] for r in g if r not in miss}; tile = next((k for k in has if kind[t][k] == GROUP), None)
            tab = GRILLZ if g[0]['kind'] == 'grillz' else NOSE if 'nostril' in g[0]['name'].lower() else SETS[t]
            if tile is None:
                tile = tab
                if len(miss) > 1: tile = joaat(f'ws_studio_tile_{who.lower()}_{no}'); add_tile(s, t, tab, tile); labels[f'0x{tile:08X}'] = g[0]['name']
            for r in miss: at[t][int(r['kit'], 16)] = tile; log.append(f"{r['kit']} {who} {r['name']}: new on tile {tile:08X}")
        lines += [(t, STORE[x][who == 'Lucia'], int(r['kit'], 16), at[t][int(r['kit'], 16)]) for r in g for x in r['shops'].split('; ')]
    if len(lines) != len(set(lines)): sys.exit('a piece twice in one studio')
    s.add_many(lines, log); open(j(out, 'shop.zmt'), 'wb').write(s.p.build())
    # the free cost is replaced, not joined: pricewrite.py puts a cash cost BESIDE cost_free, and the piece would stay free
    q = Price(open(j(base, 'price.zmt'), 'rb').read()); bi = q.map(M_BAC)[0]
    for r in tat + prc:
        hit = q.find(M_BAC, int(r['kit'], 16))[1]
        if hit is None or [(x[2], x[5]) for x in q.costs_of(bi, hit)] != [(COST_FREE, [])]: sys.exit(f"{r['kit']} {r['name']}: not free in the base (another builder sells it, or the studios are in already)")
        cb = last_block(q.p, T_COST); set_arr(q.p, q.p.bdata[bi], hit + COSTS_AT, cb, append(q.p, cb, q.new_cost(COST_SHOP_DEFAULT, int(r['price']))), 1)
    open(j(out, 'price.zmt'), 'wb').write(q.p.build())
    json.dump(labels, open(j(out, 'text.json'), 'w', encoding='utf-8'), indent=1)
    q = subprocess.run([sys.executable, '-I', '-X', 'utf8', T + 'textwrite.py', 'add', j(base, 'menu.zldbmt'), j(out, 'menu.zldbmt'), j(out, 'text.json')], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if q.returncode: sys.exit('textwrite.py failed: ' + (q.stdout + q.stderr)[-800:])
    # sold pieces are not handed out for free: mark g (only pieces that stand on the add list; tattoos never do)
    own = {r['kit'] for r in tat + prc}; ls = open(j(base, 'added.txt'), 'rb').read().decode('ascii').split('\n'); n = 0
    for k, l in enumerate(ls):
        f = l.split()
        if f and f[0].upper() in own and f[-1] != 'g': ls[k] = l.rstrip('\r') + ' g' + ('\r' if l.endswith('\r') else ''); n += 1
    open(j(out, 'added.txt'), 'wb').write('\n'.join(ls).encode('ascii'))
    log.append(f'{len(tat)} tattoos, {len(prc)} piercings / grillz, {len(lines)} stock lines in {len({l[1] for l in lines})} studio stores, {len(labels)} new tiles, {n} marks g')
    open(j(out, 'studios.log'), 'w', encoding='utf-8').write('\n'.join(log) + '\n'); print(log[-1])


if __name__ == '__main__': main(*sys.argv[1:3])
