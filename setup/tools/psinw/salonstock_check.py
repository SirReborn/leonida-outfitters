"""Reads the salons back and holds them against the files before them and the recipe.   salonstock_check.py <in> <out> <folder in the recipe> <recipe>   exit 1 = wrong"""
import collections, csv, json, os, struct, subprocess, sys, tempfile
T = os.path.dirname(os.path.abspath(__file__)); RO = os.path.join(sys.argv[3], ''); sys.path.insert(0, T)
from psin import u32, u64
from psinedit import arr
from pricewrite import Price, M_BAC, M_PM, M_BPM, joaat
from storewrite import Shop, R_TPL, R_DEF, R_INV
A, O = sys.argv[1], sys.argv[2]; bad = 0; X = lambda i: f'{i:08X}'
def ok(n, c, x=''):
    global bad; bad += not c; print('ok  ' if c else 'BAD ', n, x)
rd = lambda d, n: open(os.path.join(d, n), 'rb').read()
R = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE))
J, L, N = 0x50D3744E, 0x1546FB62, 0x817A7937; FREE = {0x55FFE2D6: J, 0x67EE52E1: L}; SIG = 0xAE2A46D2; GROUP = 0x2587FED1
ST = {r['name']: {J: int(r['jason_record'], 16), L: int(r['lucia_record'], 16), **({N: int(r['nail_record'], 16)} if r['nail_record'] else {})} for r in R(RO + 'salons.tsv') if r['family'] == 'barber'}
SARA = set(ST["Sara's Unisex"].values())
want = {}; price = {}; tab = {}; TB = {}      # TB: (list, piece) -> its row; make-up is one piece for both characters
for r in R(RO + 'looks.tsv'):
    sh = [x.strip() for x in r['shops'].split(';')]
    if r['sold_in'] != 'salon or studio' or sh[0] not in ST or r['kit'] == '432F5278': continue
    i = int(r['kit'], 16); t = J if r['who'] == 'Jason' else N if r['group'] == 'Nails' else L
    price[i] = int(r['price']); tab[i] = TB[t, i] = r
    for x in sh: want.setdefault(ST[x][t], set()).add(i)
ML = R(RO + 'more-looks.tsv') if os.path.isfile(RO + 'more-looks.tsv') else []; twice, small, many = [], [], collections.Counter()      # look, who, salons, price
for r in ML:
    for w, t in (('Jason', J), ('Lucia', L)):
        if r['who'] not in (w, 'both'): continue
        i = int(r[w.lower()], 16); q = dict(r, who=w, kit=r[w.lower()], list_no='', group='Contacts' if r['kind'] == 'contacts' else 'Make-Up')
        if (t, i) in TB or price.setdefault(i, int(r['price'])) != int(r['price']): twice.append(r['look'])
        TB[t, i] = q; tab.setdefault(i, q)
        for x in r['salons'].split('; '): want.setdefault(ST[x][t], set()).add(i); many[w, x, r['kind'], r['tab']] += 1
if ML:
    ok('more-looks.tsv: no look twice for a character, one price a piece', not twice, twice[:4] or len(ML)); ok('more-looks.tsv: no tab with one or two of its looks', min(many.values()) > 2, [k for k, n in many.items() if n < 3][:4] or f'{len(many)} tabs, smallest {min(many.values())}')
# ---- round 2: what no shop sells. Colours from the recipe of the salon pack, prices by shade family
RC = RO; USD = dict(zip(('Black', 'Brown', 'Blonde', 'Bleached', 'Redhead', 'Grey', 'Streaks & Tips', 'Platinum', 'Dyed Warm', 'Dyed Cool'), (50, 50, 55, 60, 60, 60, 80, 70, 80, 80)))
listed = set(price); s17 = [v for n, v in ST.items() if n != "Sara's Unisex"]; beard = [v for v in s17 if any(tab[i]['group'] == 'Facial Hair' for i in want[v[J]])]
hc, bc = R(RC + 'colours.tsv'), R(RC + 'beard-colours.tsv'); cx = {}
for r in hc:
    if r['from'] == 'new': cx[int(r['kit'], 16)] = USD[r['tab']]
for r in bc:
    if r['from'] in ('own', 'bundle'): cx[int(r['item'], 16)] = USD[r['tab']]
sg = {int(r['id'], 16): r for r in R(RC + 'signature.tsv')} if os.path.isfile(RC + 'signature.tsv') else {}
ok('signature colours: each a hair colour of ours, sold in 1 to 3 salons', set(sg) <= set(cx) and all(1 <= len(r['shops'].split('; ')) <= 3 for r in sg.values()), len(sg)); cx.update({i: int(r['price']) for i, r in sg.items()}); price.update(cx)
def full(d):
    s = Shop(rd(d, 'shop.zmt')); b = s.p.bdata; t = collections.OrderedDict()
    for x, o in s.records(R_TPL, 40): t[u32(b[x], o)] = [(q, u32(b[y], z + 4), bytes(b[y][z + 8:z + 0x18]), [bytes(b[e[0]][e[1] + 24 * j:e[1] + 24 * j + 24]) for j in range(n)] if n else []) for y, z, k, q in s.nodes(u32(b[x], o)) for rr, n, _ in [arr(b[y], z + 0x28)] for e in [s.p.ref(rr) if n else None]]
    return t, {u32(b[x], o): s.pairs(x, o + 8) for x, o in s.records(R_DEF, 24)}, collections.OrderedDict((u32(b[x], o), (u32(b[x], o + 4), s.pairs(x, o + 8), s.pairs(x, o + 0x18))) for x, o in s.records(R_INV, 40))
t0, d0, i0 = full(A); t1, d1, i1 = full(O); ids = lambda n: [u32(e, 0) for e in n[3]]
gs = {t: {i for st, v in i0.items() if v[0] == t and st not in FREE for i, _ in v[1]} | {i for i, _ in d0[t]} for t in (J, L, N)}; gsold = set().union(*gs.values())      # what the game sells, per character
hair = {t: {int(r['kit'], 16) for r in hc} - gs[t] for t in (J, L)}; face = {int(r['item'], 16) for r in bc} - gs[J]; nailx = {int(r['kit'], 16) for r in R(RC + 'game-nails.tsv')} - gs[N]
for n, v in ST.items():
    for t in (J, L): n in {x for r in sg.values() for x in r['shops'].split('; ')} and want[v[t]].update(i for i, r in sg.items() if n in r['shops'].split('; '))
for v in s17: want[v[J]] |= hair[J] - set(sg); want[v[L]] |= hair[L] - set(sg); N in v and want[v[N]].update(nailx)
for v in beard: want[v[J]] |= face
browc = R(RC + 'brow-colours.tsv') if os.path.isfile(RC + 'brow-colours.tsv') else []      # Brow Color: both characters, the salons and prices of the facial hair colours
bmore = R(RC + 'brow-colour-salons.tsv') if os.path.isfile(RC + 'brow-colour-salons.tsv') else []; BC = {t: beard + [ST[r['name']] for r in bmore if r['who'] == w] for t, w in ((J, 'Jason'), (L, 'Lucia'))}
for t, w in ((J, 'Jason'), (L, 'Lucia')): [want.setdefault(v[t], set()).update(int(r['item'], 16) for r in browc if r['who'] == w) for v in BC[t]]
price.update({int(r['item'], 16): USD[r['tab']] for r in browc})
OWN = set()      # (piece, list) of own.tsv: free, in every salon that sells the kind
for o in R(RO + 'own.tsv') if os.path.isfile(RO + 'own.tsv') else ():
    i = int(o['item'], 16); t = N if o['kind'] == 'toenails' and o['who'] == 'Lucia' else J if o['who'] == 'Jason' else L; OWN.add((i, t))
    for v in ST.values():
        if t in v and (v in BC[t] if o['kind'] == 'brow color' else any(TB[t, x]['kind'] == o['kind'] for x in want.get(v[t], ()) if (t, x) in TB)): want[v[t]].add(i)
ok('251 hair colours and 312 facial hair colours get a price', len(cx) == 549 and len(set(cx) & hair[J] & hair[L]) == 244 and len(set(cx) & face) == 305, (len(s17), 'salons,', len(beard), 'with beards; at the price of the game:', [len(x - set(cx)) for x in (hair[J], hair[L], face, nailx)]))
print(len(price), 'looks,', sum(map(len, want.values())), 'places,', len(want), 'stock lists')
# ---- stock
ok('same stores and lists as in the base, in the same order', list(t0) == list(t1) and list(d0) == list(d1) and list(i0) == list(i1) and list(i1) == sorted(i1))
ok('default stock of every list unchanged', d0 == d1)
inc = {st: {i for i, _ in v[1]} for st, v in i1.items()}; was = {st: {i for i, _ in v[1]} for st, v in i0.items()}
ok('every salon sells exactly the looks of the list', all(inc[st] - was[st] == w for st, w in want.items()), [X(st) for st, w in want.items() if inc[st] - was[st] != w])
ok('goods of the game in these salons: the same pairs, nothing hidden', all([p for p in i1[st][1] if p[0] not in w] == i0[st][1] and i1[st][2] == i0[st][2] for st, w in want.items()))
ok('every other store unchanged (clothing, studios, Sara\'s Unisex)', all(i1[s] == v for s, v in i0.items() if s not in want and s not in FREE) and not SARA & set(want))
ok('stock lists sorted, no look twice', all([i for i, _ in i1[s][1]] == sorted({i for i, _ in i1[s][1]}) for s in want))
def leaves(t): return {(i, q[-1]) for q, k, h, e in t for i in map(lambda y: u32(y, 0), e)}
lv = {t: leaves(t1[t]) for t in (J, L, N)}
ok('every stocked look stands in the tab its stock line names', all(set(i1[s][1]) <= lv[i1[s][0]] for s in (*want, *FREE)))
# ---- trees
ok('every other list unchanged', all(t1[t] == v for t, v in t0.items() if t not in (J, L, N)))
MV = {(r['who'], r['list_no']): r['to'] for r in R(RO + 'moves.tsv')}; SP = 0x7A9FF002; OSP = {J: 0x4F42ED50, L: 0x7DFD3E12}
TK = {(J, 'Short'): 0x5E517CCD, (J, 'Medium'): 0x1604311A, (J, 'Long'): 0xD91927A4, (J, 'Afros'): 0x7FFC6334, (J, 'Braids & Locs'): 0x8A405A78, (J, 'Full Beards'): 0x462ECB76, (J, 'Goatees & Chins'): 0x348A6614, (J, 'Moustaches'): 0xC0040E69,
      (L, 'Short'): 0x22F359AA, (L, 'Medium'): 0xE2C6AB85, (L, 'Long'): 0xAE117866, (L, 'Afros'): 0xB31E0730}
def place(T): return {(u32(e, 0), q[2] if len(q) > 3 else q[-1], q[-1] if k == GROUP else 0): e for q, k, h, E in T for e in E}
for t in (J, L):
    own = {i for q in t0[t] if q[0][-1] == SIG for i in ids(q)}; exp = {}; gone = 0; to_ = {}
    for (i, tb, g), e in place(t0[t]).items():
        if i in own and tb != SIG: gone += 1; continue
        nt = MV.get((TB[t, i]['who'], TB[t, i]['list_no'])) if (t, i) in TB else None; nt = TK[t, nt] if nt else SP if tb == OSP[t] else tb; exp[i, nt, g] = e
    ok(f'{X(t)}: every tile in its tab after moves.tsv, our Special in the game\'s, doubled colours of the game gone, nothing lost', exp == place(t1[t]), (len(exp), gone))
    a, b = {q[-1]: (q, k, h, E) for q, k, h, E in t0[t]}, {q[-1]: (q, k, h, E) for q, k, h, E in t1[t]}; game = {i for i in gsold}
    ok(f'{X(t)}: no node twice, none lost but our Special; groups whole; tabs and sections in the old order', len(b) == len(t1[t]) and set(a) - set(b) == {OSP[t]} and set(b) <= set(a) and all(b[k][1:] == a[k][1:] for k in b if a[k][1] == GROUP) and [q[-1] for q, *_ in t1[t] if len(q) < 4 and b[q[-1]][1] != GROUP] == [q[-1] for q, *_ in t0[t] if len(q) < 4 and a[q[-1]][1] != GROUP and q[-1] != OSP[t]])
    ok(f'{X(t)}: tabs with goods of the game start with them, unchanged', all(b[k][3][:len(a[k][3])] == a[k][3] for k in b if k == SIG or (a[k][1] != GROUP and set(ids(a[k])) & game and not k in {q[-1] for q, *_ in t0[t] if len(q) > 2 and q[1] == 0x692ECC91})))
SH, LO, NO = 0x1A00A9D5, 0x5E06E920, 0x763AE512; XL, TO = joaat('ws_imm_nails_extra_long'), 0x7D49E857; n0 = {q[-1]: (q, k, h, E) for q, k, h, E in t0[N]}; n1 = {q[-1]: (q, k, h, E) for q, k, h, E in t1[N]}
ok('nail counter: tabs Short, Long, Extra Long, Toenails, None', [q[-1] for q, k, h, E in t1[N] if len(q) == 2] == [SH, LO, XL, TO, NO] and len(n1) == len(t1[N]))
ok('nail counter: the tabs of the game start with their own tiles, unchanged', all(n1[k][3][:len(n0[k][3])] == n0[k][3] and n1[k][:3] == n0[k][:3] for k in n0))
where = collections.defaultdict(set); [where[i].add(q[1]) for q, k, h, E in t1[N] if len(q) > 1 for i in (u32(e, 0) for e in E)]
TAB = {'Manicure > Short Nails': SH, 'Extra Long Nails': XL, 'Manicure > Toenails': TO}; ROW = {'928': XL, '929': XL, '932': SH, '933': LO, '934': XL, '935': TO}
nails = {i for i in listed if tab[i]['who'] == 'Lucia' and tab[i]['group'] == 'Nails'}
ok('nail counter: every nail once, in the tab of the list, nothing else of ours', all(where[i] == {ROW.get(tab[i]['list_no']) or TAB[tab[i]['tab']]} for i in nails) and set(where) == nails | nailx | {i for i, t in OWN if t == N} | {i for n in n0.values() for i in ids(n)} and all(len(where[i]) == 1 for i in where), (len(nails), '+', len(nailx), 'of the game'))
NC = {int(l.split('	')[0], 16): [int(i, 16) for i in l.split('	')[2].split() if i != '-'] for l in open(RO + 'nail_counter.tsv', encoding='utf-8') if l[0] != '#'}; ok('nail counter: colour groups as listed in the recipe', all(k == GROUP and [u32(x, 0) for x in E] == [i for i in NC[q[-1]] if i in nails] for q, k, h, E in t1[N] if len(q) == 3), sum(len(q) == 3 for q, *_ in t1[N]))
sec = {t: {i: q for q, k, h, E in t1[t] for i in (u32(e, 0) for e in E)} for t in (J, L)}; top = {'Hair': 0x30EB82C6, 'Facial Hair': 0x509DE9C8, 'Make-Up': 0x114C7BD5, 'Lashes': (0x509DE9C8, 0x114C7BD5), 'Brows': (0x509DE9C8, 0x114C7BD5), 'Body Hair': 0xC11043F6, 'Nails': 0xFD0C5B02, 'Contacts': 0x74826AF3}
ok('barber chair: every look in the section of its kind, none in Experimental', all((lambda v, q: q[1] in (v if isinstance(v, tuple) else (v,)))(top[TB[t, i]['group']], sec[t][i]) for t, i in TB if t != N))
sold = {t: set(i for i, _ in d1[t]) | set().union(*(inc[s] for s in i1 if i1[s][0] == t and s not in FREE)) for t in (J, L, N)}
cnt = {t: collections.Counter(i for i, _ in [(i, 0) for q, k, h, E in t1[t] for i in (u32(e, 0) for e in E)]) for t in sold}
ok('no look that a real salon sells stands in two tabs', all(cnt[t][i] <= 1 for t in sold for i in sold[t]), [X(i) for t in sold for i in sold[t] if cnt[t][i] > 1][:4])
exper = {int(r['kit'], 16) for r in R(RO + 'looks.tsv') if r['place'] in ('Out', 'Salon Experimental') and len(r['kit']) == 8} - set(price)
ok('nothing that is Out or Experimental is sold, 72F90962 nowhere', not exper & set().union(*sold.values()) and 0x72F90962 not in set().union(*sold.values(), *map(set, cnt.values())))
# ---- complete: the free salon page of Wardrobe Studio against the real salons
name = {int(r['kit'], 16): r for r in R(RO + 'looks.tsv') if len(r['kit']) == 8}
for f, who, TT in ((0x55FFE2D6, 'Jason', (J,)), (0x67EE52E1, 'Lucia', (L, N))):
    page = {i for i, _ in i0[f][1]}; rest = page - set().union(*(sold[t] for t in TT))
    only = {int(r['item'], 16) for r in R(RO + 'free_page_only.tsv') if r['who'] == who} if os.path.isfile(RO + 'free_page_only.tsv') else set(); ok(f'free page only, {who}: exactly the listed ones', only <= rest, len(only)); rest -= only
    ok(f'complete, {who}: every look of the free salon page is sold to this character, but the Experimental ones', all(i in name and name[i]['place'] in ('Salon Experimental', 'Salon Repeat') for i in rest), f'{len(page)} = {len(page) - len(rest)} sold + {len(rest)} Experimental: ' + ', '.join(sorted({name[i]['list_no'] + ' ' + name[i]['name'] for i in rest if i in name})))
def shown(st):
    t = i1[st][0]; h = inc[st] | {i for i, _ in d1[t]}; c = collections.defaultdict(collections.Counter)
    for q, k, hh, E in t1[t]:
        e = sum(u32(x, 0) in h for x in E)
        if e: c[q[1] if len(q) > 1 else 0][(q[2] if len(q) > 2 and k != GROUP or len(q) > 3 else q[-1] if k != GROUP else q[-2])] += 1 if k == GROUP else e
    return c
mx = [(max(v.values()), len(v), X(st)) for st in want for v in shown(st).values()]
ok('size: at most 65 tiles in a tab and 12 tabs in a section, as on the free page', max(m for m, _, _ in mx) <= 65 and max(n for _, n, _ in mx) <= 12, (max(mx)[0], 'tiles', max(n for _, n, _ in mx), 'tabs'))
# ---- the characters' own looks
def lead(t, i): return next(ids((q, k, h, E)) for q, k, h, E in t1[t] if i in ids((q, k, h, E)))
ok('own looks: single tiles in front of their tab, sold to their character only', all(set(lead(t, i)[:lead(t, i).index(i)]) <= {x for x, _ in OWN} for i, t in OWN) and all({s for s in want if i in inc[s]} == {s for s in want if i in want[s]} for i, _ in OWN), len(OWN))
# ---- prices
def costs(q): bi = q.map(M_BAC)[0]; return {k: tuple((c[2], c[3], c[4], tuple(c[5])) for c in q.costs_of(b, o)) for k, b, o in q.pairs(M_BAC)}
q0, q1 = Price(rd(A, 'price.zmt')), Price(rd(O, 'price.zmt')); c0, c1 = costs(q0), costs(q1)
ok('every look costs its price in cash, cost_free is gone', all(c1.get(i) == ((0xC96FEC6B, 1, 0x537EE473, ((0x7C407083, u),)),) for i, u in price.items()), len(price))
ok('own looks: cost_free and nothing else', all([(c[0], c[3]) for c in c1[i]] == [(0x3B79583B, ())] for i, _ in OWN))
ok('no cost_free left on any look of ours, beside the cash or alone', not [i for i in price if any(c[0] == 0x3B79583B for c in c1[i])])
ok('every other price unchanged', set(c0) == set(c1) and all(c1[k] == v for k, v in c0.items() if k not in price), len(c0) - len(price))
def mods(q):
    b = q.p.bdata; ar = lambda x, o: (lambda r, n, _: struct.unpack_from(f'<{n}I', b[q.p.ref(r)[0]], q.p.ref(r)[1]) if n else ())(*arr(b[x], o)); return {k: (bytes(b[x][o:o + 16]), ar(x, o + 0x10), ar(x, o + 0x20), ar(x, o + 0x30)) for k, x, o in q.pairs(M_PM)}, {k: ar(x, o + 0x10) for k, x, o in q.pairs(M_BPM)}
m0, m1 = mods(q0), mods(q1); ok('price modifiers unchanged; the free ones name no real salon', m0 == m1 and all(not set(v[1]) & (set(i1) - {0x55FFE2D6, 0x67EE52E1, 0xFC297A77, 0x1C9FAF85}) for k, v in m1[0].items() if k in (joaat('ws_salon_free'), joaat('ws_tattoo_free')))and joaat('ws_tattoo_free') in m1[0] and joaat('ws_salon_free') in m1[0])
ok('no price modifier on a look of ours', not [i for i in price if m1[1].get(i)])
# ---- texts, add list, file rules, unlocks
with tempfile.TemporaryDirectory() as tmp:
    def dump(d): subprocess.run([sys.executable, '-I', '-X', 'utf8', T + '/textwrite.py', 'dump', os.path.join(d, 'menu.zldbmt'), tmp + '/m'], check=True, capture_output=True); return json.load(open(tmp + '/m', encoding='utf-8'))
    a, b = dump(A), dump(O); ok('texts: old ones the same, one new (Extra Long Nails), one changed (Beards & Stubble)', {k: v for k, v in b.items() if a.get(k) != v} == {f'0x{XL:08X}': 'Extra Long Nails', '0x462ECB76': 'Beards & Stubble'} and set(a) <= set(b))
    ok('every colour group and new tab of the nail counter has a name', all(b.get('0x' + X(q[-1])) for q, *_ in t1[N] if q[-1] not in n0))
NM = {int(l[0], 16): l[5] for l in (x.split('\t') for x in open(os.path.join(sys.argv[4], 'salon', 'items.tsv'), encoding='utf-8').read().split('\n')) if len(l) > 5 and l[0][0] != '#'}
gr = [[NM[i] for i in ids(n)] for t in (J, L, N) for n in t1[t] if n[1] == GROUP and set(ids(n)) <= set(NM)]
ok('names: the looks behind one tile all have different names', all(len(set(g)) == len(g) for g in gr), (len(gr), 'tiles'))
ok('add list unchanged, no salon look in it', rd(A, 'added.txt') == rd(O, 'added.txt') and not {l.split()[0].upper() for l in rd(O, 'added.txt').decode().split('\n') if l.split()} & set(map(X, price)))
for n in ('shop.zmt', 'price.zmt'): ok('rules, fixcheck ' + n, all(subprocess.run([sys.executable, '-I', '-X', 'utf8', f'{T}/{c}', os.path.join(O, n)], capture_output=True).returncode == 0 for c in ('rules.py', 'fixcheck.py')))
print('ALL GOOD' if not bad else f'{bad} BAD'); sys.exit(bool(bad))
