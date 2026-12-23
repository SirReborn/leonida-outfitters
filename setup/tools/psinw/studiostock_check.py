"""Reads the studios back and holds them against the files before them and the recipe; does not use studiostock.py.
    studiostock_check.py <in> <out> <recipe folder> <build folder of the setup>     exit 1 = wrong"""
import atexit, collections, csv, json, os, re, shutil, subprocess, sys, tempfile
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), ''); R = os.path.join(sys.argv[3], ''); BUILD = os.path.join(sys.argv[4], ''); sys.path.insert(0, T)
from storewrite import Shop, arr, u32, R_TPL, R_DEF, R_INV; from pricewrite import Price
from swatchwrite import Swatches
LATER = '--later' in sys.argv; base, out = [a.rstrip('/\\') + '/' for a in sys.argv[1:] if a[0] != '-'][:2]; bad = 0; J, L = 0x5552F91C, 0x3C360116
def ok(n, c, x=''):
    global bad; bad += not c; print('ok  ' if c else 'BAD ', n, x)
rd = lambda f: list(csv.DictReader(open(f, encoding='utf-8-sig'), delimiter='\t'))
def full(f):
    s = Shop(open(f, 'rb').read()); d = s.p.bdata; tr = {}
    for x, o in s.records(R_TPL, 40):
        rows = []
        for b, q, k, p in s.nodes(u32(d[x], o)):
            r, n, _ = arr(d[b], q + 0x28); raw = b''
            if n: e = s.p.ref(r); raw = bytes(d[e[0]][e[1]:e[1] + 24 * n])
            rows.append((tuple(p), u32(d[b], q + 4), bytes(d[b][q + 8:q + 0x18]), raw))
        tr[u32(d[x], o)] = rows
    return tr, {u32(d[x], o): s.pairs(x, o + 8) for x, o in s.records(R_DEF, 24)}, {u32(d[x], o): (u32(d[x], o + 4), s.pairs(x, o + 8), s.pairs(x, o + 0x18)) for x, o in s.records(R_INV, 40)}
items = lambda raw: [int.from_bytes(raw[k:k + 4], 'little') for k in range(0, len(raw), 24)]
tmp = tempfile.mkdtemp(); atexit.register(shutil.rmtree, tmp, True)
def labels(f):
    q = subprocess.run([sys.executable, '-I', '-X', 'utf8', T + 'textwrite.py', 'dump', f, tmp + '/m.json'], capture_output=True); assert not q.returncode, q.stderr; return json.load(open(tmp + '/m.json', encoding='utf-8'))
# ---- what is wanted: straight from the lists; the stores of a studio from the game's own shop table
ident = {r['name']: (int(r['jason_store'], 16), int(r['lucia_store'], 16)) for r in rd(R + 'studios.tsv')}
fang = ident.pop('Electric Fang', None); ok("ten studios and Electric Fang", len(ident) == 10 and fang, sorted(ident)); ident['Inked Mermaid'] = ident.get('The Inked Mermaid'); ten = [k for k in ident if k != 'Inked Mermaid']
tat = [r for r in rd(R + 'tattoos.tsv') if r['status'] == 'In']; every = {int(r['kit'], 16): r for r in rd(R + 'tattoos.tsv')}; sal = rd(R + 'piercings.tsv')
prc = [r for r in sal if r['place'] == 'Salon' and set(r['shops'].split('; ')) & set(ident)]; want = collections.defaultdict(set); price = {}; sect = {}; name = {}
for r in tat:
    i = int(r['kit'], 16); price[i] = int(r['price']); sect[i] = r['body']; name[i] = r['name']
    for st in (ten if r['studio'] == 'Standard' else [r['studio']]): [want[k].add(i) for k in ident[st]]
for r in prc:
    i = int(r['kit'], 16); assert i not in price; price[i] = int(r['price']); sect[i] = r['kind']; name[i] = r['name']; [want[ident[x][r['who'] == 'Lucia']].add(i) for x in r['shops'].split('; ')]
ok('the lists', tat and prc and 0x72F90962 not in price, f'{len(tat)} tattoos, {len(prc)} piercings and grillz')
# ---- shop
for f in ('shop.zmt', 'price.zmt'): ok(f + ': rules, fixcheck', all(subprocess.run([sys.executable, '-I', '-X', 'utf8', T + t, out + f], capture_output=True).returncode == 0 for t in ('rules.py', 'fixcheck.py')))
(t0, d0, i0), (t1, d1, i1) = full(base + 'shop.zmt'), full(out + 'shop.zmt'); mine = {k for v in ident.values() for k in v}; S = lambda a, b: a >= b if LATER else a == b
ok('every other shop type: tree the same', S(set(t1), set(t0)) and all(t1.get(k) == v for k, v in t0.items() if k not in (J, L)), len(t0)); ok('default stock of every type the same', all(d1.get(k) == v for k, v in d0.items()) and S(set(d1), set(d0)))
ok('every store that is not one of the 20 the same (Electric Fang, our own page, salons, clothing)', len(mine) == 20 and S(set(i1), set(i0)) and all(i1.get(k) == v for k, v in i0.items() if k not in mine), len(i0) - 20)
m0, m1 = labels(base + 'menu.zldbmt'), labels(out + 'menu.zldbmt'); GT = {r['key']: r['name'] for r in rd(R + 'sections.tsv')}; txt = lambda k: m1.get('0x%08X' % k) or GT.get('0x%08X' % k)
tiles = set(); where = {}
for w, ty in (('Jason', J), ('Lucia', L)):
    a = {p: x for p, *x in t0[ty]}; b = {p: x for p, *x in t1[ty]}; new = [p for p in b if p not in a]; tiles |= {p[-1] for p in new}
    ok(f"{w}: the tree keeps every node, its order and its goods; only pieces of the piercing list came in", [p for p in b if p in a] == list(a) and all(b[p][:2] == a[p][:2] and b[p][2].startswith(a[p][2]) and all(i in price and i not in every for i in items(b[p][2][len(a[p][2]):])) for p in a))
    ok(f'{w}: new tiles: variant tiles under Piercings with a name and at least two colours', all(b[p][0] == 0x2587FED1 and p[:-1] in a and p[1] == 0x9AB9D8BE and txt(p[-1]) and len(b[p][2]) >= 48 for p in new), len(new))
    ok(f'{w}: entries in the shape of the game (item, D3B360C4, zeros)', all(x[2][k + 4:k + 24] == a_ for x in b.values() for a_ in (bytes.fromhex('c460b3d3') + bytes(16),) for k in range(0, len(x[2]), 24)))
    all_ = [(i, p) for p, x in b.items() for i in items(x[2])]; ok(f'{w}: no piece on two tiles', len(all_) == len({i for i, _ in all_})); where[ty] = dict(all_)
ok('new labels: only the names of the new tiles', all(m1.get(k) == v for k, v in m0.items()) and (LATER or {k for k in m1 if k not in m0} == {'0x%08X' % k for k in tiles}), len(m1) - len(m0))
SECT = {'Head & Neck': {'Head & Neck'}, 'Torso': {'Torso'}, 'Back': {'Back'}, 'Whole Body': {'Whole Body'}, 'Arms': {'Left Arm', 'Right Arm'}, 'Legs': {'Left Leg', 'Right Leg', 'Back Left Leg', 'Back Right Leg'}}; pair = collections.Counter(); wrong = []; miss = []; native = True; order = True; notin = []; ex = []
for st in sorted(mine):
    ty, inc, exc = i1[st]; old = i0[st][1]; got = [x for x in inc if x not in old]; native &= [x for x in inc if x in old] == old and i0[st][2] == exc and i0[st][0] == ty; order &= [i for i, _ in inc] == sorted(i for i, _ in inc); have = [i for i, _ in got]
    if set(have) != want[st] or len(have) != len(set(have)): miss.append((f'{st:08X}', len(want[st] - set(have)), 'missing', len(set(have) - want[st]), 'too many'))
    ex += [i for i in have if i in {q for q, _ in d1[ty]} | {q for q, _ in exc}]
    for i, m in got:
        p = where[ty].get(i)
        if not p or p[-1] != m: notin.append(f'{i:08X}'); continue
        if i not in sect: continue
        n = [txt(k) for k in p[1:]]; k = sect[i]
        if k in SECT:
            if n[0] != 'Tattoos' or n[1] not in SECT[k]:
                if n[1:3] == ['Whole Body', 'Both Arms & Legs'] and k in ('Arms', 'Legs'): pair[i] = 1
                else: wrong.append((f'{i:08X}', k, n[:3]))
        elif not (n[0] == 'Grillz' if k == 'grillz' else n[0] == 'Piercings'): wrong.append((f'{i:08X}', k, n[:3]))
ok('every piece of the lists in the stock of its studio(s), for its character, nothing else', not miss, miss or f"{sum(len(want[s]) for s in mine)} stock lines"); ok('every stock line points at the tile that holds the piece', not notin, notin[:5]); ok('none in the default stock or on an exclude list', not ex)
ok('right section of the body', not wrong, wrong[:4] or f'{len(pair)} sets for both arms / both legs stand under Whole Body, as in 2.0'); ok("the game's own stock of the 20 stores untouched, lists sorted", native and order)
sold = {i for st, (ty, inc, _) in i1.items() if st not in (0xFC297A77, 0x1C9FAF85) and ty in (J, L) for i, _ in inc} | {i for ty in (J, L) for i, _ in d1[ty]}; ok('nothing Experimental in any studio', not {i for i in sold if i in every and every[i]['status'] != 'In'} and not {int(r['kit'], 16) for r in sal if r['place'] != 'Salon'} & {i for st in mine for i in want[st]} and 0x72F90962 not in sold)
# ---- price
p0, p1 = (Price(open(x + 'price.zmt', 'rb').read()).dump() for x in (base, out)); c = collections.defaultdict(list); [c[l.split('\t')[1]].append(l) for l in p1 if l.startswith('BundleAcquireCosts')]
ok('every piece: one price, in cash, that of the list', all(c[f'{i:08X}'] == [f'BundleAcquireCosts\t{i:08X}\tcost_shop_default q1 t537EE473 [currency_cash*{v}]'] for i, v in price.items()), f'{len(price)} pieces, ${min(price.values()):,} to ${max(price.values()):,}')
ok('nothing in a studio is free', not [i for i in sold if any('cost_free' in x for x in c[f'{i:08X}']) or not c[f'{i:08X}']], len(sold))
df = [(x, y) for x, y in zip(p0, p1) if x != y]; ids = {x.split('\t')[1] for x, _ in df}; mineid = {f'{i:08X}' for i in price}; ok("no other price line changed; ours were free before", len(p0) == len(p1) and (mineid <= ids if LATER else ids == mineid) and all('cost_free' in x and x.split('\t')[:2] == y.split('\t')[:2] for x, y in df), len(df))
mod = [l for l in p1 if '1766D9DD' in l and l.startswith('BundlePriceModifiers')]; ok("the free price of our own page is on none of our pieces, the removal costs $250", not {l.split('\t')[1] for l in mod} & mineid and any('cost_fee' in l and '*250]' in l for l in c['EB9BFDE4']))
# ---- add list
u, q = ([l.split() for l in open(x + 'added.txt')] for x in (base, out)); mk = {y[0].upper() for x, y in zip(u, q) if x != y}; on = {x[0].upper() for x in u if x} & mineid
ok('add list: mark g on ours, nothing else', len(u) == len(q) and all(y == x or y == x + ['g'] for x, y in zip(u, q)) and (mk >= on if LATER else mk == on) and all(y[-1] == 'g' for y in q if y and y[0].upper() in mineid), len(on))
# ---- the 2.0 pack behind it
open(tmp + '/ids', 'w').write('\n'.join(sorted(mineid)) + '\n'); r = subprocess.run([sys.executable, '-I', '-X', 'utf8', T + 'buycheck.py', BUILD + 'awards_final.zmt', tmp + '/ids'], capture_output=True, text=True, encoding='utf-8', errors='replace'); ok('pack: all visible, unlocked, can be bought', r.returncode == 0, r.stdout.strip().replace('\n', ' ')[-90:])
sw = open(BUILD + 'swatches_final.zmt', 'rb').read(); q = Swatches(sw); ok('pack: every piece has a tile picture record', not [i for i in price if i not in q.by_id])
nc = [r['kit'] for r in tat + prc if not r['camera_value']]; print(f'note {len(nc)} pieces have no camera place in the list')
print('RESULT', 'BAD' if bad else 'good', bad); sys.exit(bool(bad))
