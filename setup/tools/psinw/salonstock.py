"""Our salon looks on sale in the game's own salons, for money (Immersive).   salonstock.py <in> <out> <folder in the recipe> <recipe>
The looks keep their place in the lists of the salon page and go into the stock of their salons; the nail counter gets our nails; cost_free becomes a
cash price; the game's own hair colours leave our shade tabs (a real salon would show them twice)."""
import collections, csv, json, os, shutil, struct, subprocess, sys
T = os.path.dirname(os.path.abspath(__file__)); RO = os.path.join(sys.argv[3], '')
sys.path.insert(0, T)
from psin import u32, u64
from psinedit import append, arr, last_block, set_arr
from pricewrite import Price, COST_FREE, COST_SHOP_DEFAULT, M_BAC, COSTS_AT, T_COST, joaat
from storewrite import ITEM, Shop, R_INV, T_ENTRY, T_PAIR

JASON, LUCIA, NAILS = 0x50D3744E, 0x1546FB62, 0x817A7937
FREE_STORE = {JASON: 0x55FFE2D6, LUCIA: 0x67EE52E1}
T_NODE, TAB, GROUP = 0x89140876, 0x70734FA0, 0x2587FED1
SHORT, LONG, TOE = 0x1A00A9D5, 0x5E06E920, 0x7D49E857          # the game's two nail tabs; our Toenails key of the barber tree (has its text)
XLONG = joaat('ws_imm_nails_extra_long'); XLONG_TEXT = 'Extra Long Nails'
NAIL_TOP, NAIL_NONE = 0x02BC56B7, 0x763AE512
SIG_COLOUR = 0xAE2A46D2
NAIL_TAB = {'Manicure > Short Nails': SHORT, 'Extra Long Nails': XLONG, 'Manicure > Toenails': TOE}
NAIL_ROW = {'928': XLONG, '929': XLONG, '932': SHORT, '933': LONG, '934': XLONG, '935': TOE}   # rows whose list tab names no tab or the wrong one (928 coffin nails, 929 claws: not short)
HAIR, HAIR_COLOUR, BEARD_COLOUR, SPECIAL = 0x30EB82C6, 0x692ECC91, 0x3F76EDD7, 0x7A9FF002
OUR_SPECIAL = {JASON: 0x4F42ED50, LUCIA: 0x7DFD3E12}
BROW_COLOUR = 0x0A4178D5
BEARDS, BEARDS_TEXT = 0x462ECB76, 'Beards & Stubble'
TABS = {JASON: {'Short': 0x5E517CCD, 'Medium': 0x1604311A, 'Long': 0xD91927A4, 'Afros': 0x7FFC6334, 'Braids & Locs': 0x8A405A78,
                'Full Beards': BEARDS, 'Goatees & Chins': 0x348A6614, 'Moustaches': 0xC0040E69},
        LUCIA: {'Short': 0x22F359AA, 'Medium': 0xE2C6AB85, 'Long': 0xAE117866, 'Afros': 0xB31E0730}}
# the game: Signature colours 40 to 120, middle about 60; sold ones by family: Black 48, Brown 52, Blonde 55, Bleached 57, Platinum 75, Dyed 105 (middle)
COLOUR_USD = {'Black': 50, 'Brown': 50, 'Blonde': 55, 'Bleached': 60, 'Redhead': 60, 'Grey': 60, 'Streaks & Tips': 80, 'Platinum': 70, 'Dyed Warm': 80, 'Dyed Cool': 80}
COLOUR_TAB = {0x619BFE8A: 'Black', 0x13F7A829: 'Brown', 0x02088526: 'Blonde', 0x71055ED9: 'Platinum', 0x85801E27: 'Bleached', 0x553867B1: 'Redhead', 0xE8608A38: 'Grey',
              0x17CD9E12: 'Dyed Warm', 0x4E5D37F6: 'Dyed Cool', 0x3CBAFD1A: 'Streaks & Tips', 0xADA86A09: 'Black', 0x48FE9ADC: 'Brown', 0xAD2548C9: 'Blonde', 0xDFE47AC0: 'Platinum',
              0x6AECB73E: 'Bleached', 0x79CF9F85: 'Redhead', 0xE5DAB467: 'Grey', 0x7D39E529: 'Dyed Warm', 0x1458D704: 'Dyed Cool', 0xE52974DA: 'Streaks & Tips', 0xE45B09D6: 'Black',
              0x10B5033B: 'Brown', 0xE3911A2C: 'Blonde', 0xF2A183B5: 'Platinum', 0x7A49A272: 'Bleached', 0x203FD07C: 'Redhead', 0x6CF6EA50: 'Grey', 0x480C6825: 'Dyed Warm',
              0xDBA1FAB1: 'Dyed Cool', 0xC10DB51E: 'Streaks & Tips'}
COLOUR_TAB.update({0xAA67E59A: 'Black', 0xF409A2EE: 'Brown', 0xA98C0F9F: 'Blonde', 0x5A1F5F23: 'Platinum', 0x3857B0DE: 'Bleached', 0x8216CE0E: 'Redhead', 0x96CB5D2D: 'Grey', 0x44D62DBA: 'Dyed Warm', 0x51D21A18: 'Dyed Cool', 0xB306BA59: 'Streaks & Tips'})      # Brow Color: both characters, the salons and prices of the facial hair colours
NOT_COSMETIC = {'432F5278'}                                        # a clothing record: the salon page cannot buy it


def tsv(p): return list(csv.DictReader(open(p, encoding='utf-8-sig', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE))


def salons():
    "name -> {tree: store id}"
    return {r['name']: {t: int(r[c], 16) for t, c in ((JASON, 'jason_record'), (LUCIA, 'lucia_record'), (NAILS, 'nail_record')) if r[c]}
            for r in tsv(RO + 'salons.tsv') if r['family'] == 'barber'}


def more(S):
    "more-looks.tsv: contacts, and Jason's make-up: the same pieces as Lucia's, which looks.tsv can name once only. who = both, Jason or Lucia"
    p = RO + 'more-looks.tsv'; out = []
    for r in tsv(p) if os.path.isfile(p) else ():
        shops = [x.strip() for x in r['salons'].split(';')]; assert all(x in S for x in shops) and int(r['price']) > 0 and "Sara's Unisex" not in shops, r
        for who in ('Jason', 'Lucia') if r['who'] == 'both' else (r['who'],):
            out.append(({'who': who, 'kit': r[who.lower()], 'group': 'Contacts' if r['kind'] == 'contacts' else 'Make-Up', 'kind': r['kind'], 'price': r['price'], 'list_no': '', 'name': r['look'], 'tab': r['tab']},
                        JASON if who == 'Jason' else LUCIA, shops))
    return out


def brow_more(who):
    "salons beside those with facial hair that sell Brow Color to this character (brow-colour-salons.tsv)"
    p = RO + 'brow-colour-salons.tsv'; return {r['name'] for r in tsv(p) if r['who'] == who} if os.path.isfile(p) else set()


def wanted():
    "the rows to sell here: (row, tree, [salon names])"
    S, out = salons(), []
    for r in tsv(RO + 'looks.tsv'):
        if r['sold_in'] != 'salon or studio': continue
        shops = [x.strip() for x in r['shops'].split(';')]
        inside = [x in S for x in shops]
        if not any(inside): continue
        assert all(inside) and int(r['price']) > 0 and "Sara's Unisex" not in shops, r
        out.append((r, NAILS if r['group'] == 'Nails' and r['who'] == 'Lucia' else JASON if r['who'] == 'Jason' else LUCIA, shops))
    out += more(S); assert len({(r['kit'], t) for r, t, _ in out}) == len(out), 'a look twice for one character'
    return out


def signature():
    "our signature colours: id -> (price, [salon names])"
    p = RO + 'signature.tsv'; return {int(r['id'], 16): (int(r['price']), [x.strip() for x in r['shops'].split(';')]) for r in tsv(p)} if os.path.isfile(p) else {}


def own_looks():
    "what the characters wear by nature: (piece, tree, salon names), free, in every salon that sells this kind to this character"
    S, out = salons(), []
    for o in tsv(RO + 'own.tsv') if os.path.isfile(RO + 'own.tsv') else ():
        at = sorted({x for r, _, shops in wanted() if (r['who'], r['kind']) == (o['who'], o['kind']) or (o['kind'] == 'brow color' and r['group'] == 'Facial Hair') for x in shops} | (brow_more(o['who']) if o['kind'] == 'brow color' else set())); t = NAILS if o['kind'] == 'toenails' and o['who'] == 'Lucia' else JASON if o['who'] == 'Jason' else LUCIA
        assert at, o; out.append((int(o['item'], 16), t, at))
    return out


def moves(): return [(JASON if r['who'] == 'Jason' else LUCIA, r['list_no'], r['to']) for r in tsv(RO + 'moves.tsv')]


def names():
    "the names the looks have in the game"
    L = [l.split('\t') for l in open(os.path.join(sys.argv[4], 'salon', 'items.tsv'), encoding='utf-8').read().split('\n')]
    return {int(r[0], 16): r[5] for r in L if len(r) > 5 and r[0][0] != '#' and r[5][:1] != '@'}


def nail_counter():
    "the nail tabs and groups the counters are built from: node -> (kind, pieces)"
    L = [l.split('\t') for l in open(RO + 'nail_counter.tsv', encoding='utf-8').read().split('\n') if l and l[0] != '#']
    return {int(k, 16): (int(kind, 16), [] if x == '-' else [int(i, 16) for i in x.split()]) for k, kind, x in L}


def nail_tab(r): return NAIL_ROW.get(r['list_no']) or NAIL_TAB[r['tab']]


def main(base, out):
    os.makedirs(out, exist_ok=True); rd = lambda n: open(os.path.join(base, n), 'rb').read()
    W = [w for w in wanted() if w[0]['kit'] not in NOT_COSMETIC]; S = salons(); log = []
    s = Shop(rd('shop.zmt')); p = s.p; B = p.bdata
    nodes = {t: {k: (b, o) for b, o, k, _ in s.nodes(t)} for t in (JASON, LUCIA, NAILS)}
    if XLONG in nodes[NAILS]: sys.exit('the salons are in this base already')
    ents = lambda t, k: s.entries(*nodes[t][k])
    NC = nail_counter(); ents0 = ents; ents = lambda t, k: NC[k][1] if t == LUCIA and k in NC else ents0(t, k)      # the free page files nails by type and color, the counters keep their tabs
    raw = lambda t, k: [struct.pack('<II16x', i, ITEM) for i in NC[k][1]] if t == LUCIA and k in NC else (lambda x, n: [bytes(B[x[0]][x[1] + 24 * j:x[1] + 24 * j + 24]) for j in range(n)] if n else [])(p.ref(arr(B[nodes[t][k][0]], nodes[t][k][1] + 0x28)[0]), arr(B[nodes[t][k][0]], nodes[t][k][1] + 0x28)[1])
    kids = lambda t, k: (lambda x, n: [u64(B[x[0]], x[1] + 8 * j) for j in range(n)] if n else [])(p.ref(arr(B[nodes[t][k][0]], nodes[t][k][1] + 0x18)[0]), arr(B[nodes[t][k][0]], nodes[t][k][1] + 0x18)[1])
    NB, EB, RB, PB = (last_block(p, t) for t in (T_NODE, T_ENTRY, 7, T_PAIR))
    def set_ents(b, o, E): set_arr(p, B[b], o + 0x28, EB, append(p, EB, b''.join(E)) if E else 0, len(E))
    def set_kids(b, o, R): set_arr(p, B[b], o + 0x18, RB, append(p, RB, struct.pack(f'<{len(R)}Q', *R)) if R else 0, len(R))
    def set_stock(t, st, L): b, o, _ = s.stock_record(t, st); set_arr(p, B[b], o, PB, append(p, PB, b''.join(struct.pack('<II', *x) for x in L)), len(L))
    # ---- styles in the wrong tab, and one Special tab
    par = {t: {k: q[-2] for _, _, k, q in s.nodes(t) if len(q) > 1} for t in (JASON, LUCIA)}; moved = {JASON: {}, LUCIA: {}}; ls = collections.defaultdict(set); [ls[t, r['list_no']].add(int(r['kit'], 16)) for r, t, _ in W]
    def move(t, k, to, only=None):
        "node k is a colour group: the whole tile goes; k is a tab: the entries in `only` go"
        if u32(B[nodes[t][k][0]], nodes[t][k][1] + 4) == GROUP:
            me = p.mkref(*nodes[t][k]); a = par[t][k]; K = kids(t, a); assert me in K; set_kids(*nodes[t][a], [x for x in K if x != me]); set_kids(*nodes[t][to], kids(t, to) + [me]); par[t][k] = to
        else:
            E = raw(t, k); go = [e for e in E if only is None or u32(e, 0) in only]; set_ents(*nodes[t][k], [e for e in E if e not in go]); set_ents(*nodes[t][to], raw(t, to) + go); moved[t].update({u32(e, 0): (k, to) for e in go})
    for t, no, to in moves():
        ids = ls[t, no]; assert ids, (no, 'is not sold here'); hold = [k for k in nodes[t] if ids & set(ents(t, k))]
        for k in hold: assert k != TABS[t][to] and par[t][k] != TABS[t][to], (no, 'stands there already'); move(t, k, TABS[t][to], ids)
    for t, own in OUR_SPECIAL.items():
        for r in kids(t, own): move(t, u32(B[p.ref(r)[0]], p.ref(r)[1]), SPECIAL)
        move(t, own, SPECIAL); me = p.mkref(*nodes[t][own]); set_kids(*nodes[t][HAIR], [x for x in kids(t, HAIR) if x != me]); del nodes[t][own]
        b, o, _ = s.stock_record(t, FREE_STORE[t]); set_stock(t, FREE_STORE[t], [(i, moved[t][i][1]) if i in moved[t] and moved[t][i][0] == k else (i, k) for i, k in s.pairs(b, o)])
    log.append(f'{len(moves())} styles to another tab')
    # where each look stands in the 2.0 trees
    at = {}
    for t in (JASON, LUCIA):
        for k in nodes[t]:
            if t in FREE_STORE and k != SIG_COLOUR:
                for i in ents(t, k): at.setdefault((t, i), k)
    at.update({(LUCIA, i): k for k, (_, L) in NC.items() for i in L})
    # ---- the game's own colours out of our shade tabs
    for t in (JASON, LUCIA):
        own, gone = set(ents(t, SIG_COLOUR)), set()
        for k in nodes[t]:
            if k == SIG_COLOUR: continue
            E = raw(t, k); keep = [e for e in E if u32(e, 0) not in own]
            if len(keep) != len(E): gone |= {(u32(e, 0), k) for e in E} - {(u32(e, 0), k) for e in keep}; set_ents(*nodes[t][k], keep)
        b, o, _ = s.stock_record(t, FREE_STORE[t]); L = s.pairs(b, o)
        set_stock(t, FREE_STORE[t], [(i, SIG_COLOUR) if (i, k) in gone else (i, k) for i, k in L]); log.append(f'{t:08X}: {len(gone)} doubled colours of the game out of our tabs')
    # ---- what no shop sells: colours, and nails of the game
    q = Price(rd('price.zmt')); bi = q.map(M_BAC)[0]; NM = names(); X17 = sorted(n for n in S if n != "Sara's Unisex"); BS = sorted({x for r, t, shops in W if r['group'] == 'Facial Hair' for x in shops}); extra = []; SG = signature(); assert all(x in X17 for _, L in SG.values() for x in L), 'signature.tsv names another shop'
    cash = lambda i: [u for c in q.costs_of(bi, q.find(M_BAC, i)[1]) if c[2] == COST_SHOP_DEFAULT for _, u in c[5]]
    real = {t: {i for b, o in s.records(R_INV, 40) if u32(B[b], o) not in FREE_STORE.values() and u32(B[b], o + 4) == t for i, _ in s.pairs(b, o + 8)} | {i for i, _ in s.pairs(*s.stock_record(t, 'default')[:2])} for t in (JASON, LUCIA, NAILS)}      # sold by the game, per character
    for t in (JASON, LUCIA):
        for k in nodes[t]:
            if k in COLOUR_TAB:
                for i in set(ents(t, k)) - real[t]: extra.append((i, t, k, SG[i][1] if i in SG else X17 if par[t][k] == HAIR_COLOUR else sorted({*BS, *brow_more('Jason' if t == JASON else 'Lucia')}) if par[t][k] == BROW_COLOUR else BS, None if cash(i) else SG[i][0] if i in SG else COLOUR_USD[COLOUR_TAB[k]]))
        extra += [(i, t, SIG_COLOUR, SG[i][1] if i in SG else X17, SG[i][0] if i in SG else None) for i, k in s.pairs(*s.stock_record(t, FREE_STORE[t])[:2]) if k == SIG_COLOUR and i not in real[t]]
    OWN = own_looks(); mynails = {i for i, t, _ in OWN if t == NAILS}
    NODE = {0x58D3C6EF: SHORT, 0x63B06865: LONG, 0x7D49E857: TOE}; have = {i: k for k in nodes[NAILS] for i in ents(NAILS, k)}; ownnails = {int(r['kit'], 16) for r, t, _ in W if t == NAILS}
    loose = [(NODE[k], e) for k in NODE for e in raw(LUCIA, k) if u32(e, 0) not in real[NAILS] | ownnails | mynails]; extra += [(u32(e, 0), NAILS, have.get(u32(e, 0), k), [n for n in X17 if NAILS in S[n]], None) for k, e in loose]
    # ---- nail counter
    fresh, tabs = {}, collections.OrderedDict((k, ([], [])) for k in (SHORT, LONG, XLONG, TOE))   # tab -> group nodes, single entries
    tabs[TOE][1].extend(e for e in raw(LUCIA, TOE) if u32(e, 0) in mynails); fresh.update({i: TOE for i in mynails})      # first in the tab
    group = collections.OrderedDict()
    for r, t, _ in W:
        if t == NAILS: i = int(r['kit'], 16); group.setdefault((nail_tab(r), at[LUCIA, i]), set()).add(i)
    for (tab, k), ids in group.items():
        E = [e for e in raw(LUCIA, k) if u32(e, 0) in ids]; assert len(E) == len(ids)
        if NC[k][0] == GROUP:
            assert k not in nodes[NAILS] and ids <= set(ents(LUCIA, k))
            n = append(p, NB, struct.pack('<II48x', k, GROUP)); set_ents(NB, n, E); tabs[tab][0].append(p.mkref(NB, n)); leaf = k
        else: tabs[tab][1].extend(E); leaf = tab
        fresh.update({i: leaf for i in ids})
    for k, e in loose:
        if u32(e, 0) not in have: tabs[k][1].append(e)
    for tab in (XLONG, TOE): nodes[NAILS][tab] = (NB, append(p, NB, struct.pack('<II48x', tab, TAB)))
    for tab, (g, e) in tabs.items():
        if e: set_ents(*nodes[NAILS][tab], raw(NAILS, tab) + e)
        if g: set_kids(*nodes[NAILS][tab], kids(NAILS, tab) + g)
    set_kids(*nodes[NAILS][NAIL_TOP], [p.mkref(*nodes[NAILS][k]) for k in (SHORT, LONG, XLONG, TOE, NAIL_NONE)])
    # ---- stock
    add = collections.defaultdict(list); plan = []
    for r, t, shops in W:
        i = int(r['kit'], 16); leaf = fresh[i] if t == NAILS else at[t, i]
        for x in shops: add[t, S[x][t]].append((i, leaf)); plan.append((x, r['who'], f'{t:08X}', f'{S[x][t]:08X}', r['kit'], f'{leaf:08X}', r['price'], NM.get(i, r['name'])))
    for i, t, shops in OWN:
        for x in shops: leaf = fresh[i] if t == NAILS else at[t, i]; add[t, S[x][t]].append((i, leaf)); plan.append((x, 'Jason' if t == JASON else 'Lucia', f'{t:08X}', f'{S[x][t]:08X}', f'{i:08X}', f'{leaf:08X}', '0', NM.get(i, '')))
    for i, t, leaf, shops, usd in extra:
        for x in shops: add[t, S[x][t]].append((i, leaf)); plan.append((x, 'Jason' if t == JASON else 'Lucia', f'{t:08X}', f'{S[x][t]:08X}', f'{i:08X}', f'{leaf:08X}', str(usd or cash(i)[0]), NM.get(i, '')))
    for (t, st), L in add.items():
        b, o, _ = s.stock_record(t, st); old = s.pairs(b, o); have = {i for i, _ in old}
        if have & {i for i, _ in L}: sys.exit(f'store {st:08X} sells some of them already')
        set_stock(t, st, sorted(old + L, key=lambda x: x[0]))
    open(os.path.join(out, 'shop.zmt'), 'wb').write(p.build())
    # ---- prices
    usds = {}
    for r, _, _ in W: assert usds.setdefault(int(r['kit'], 16), int(r['price'])) == int(r['price']), (r['kit'], 'two prices')      # one piece for both characters: one price
    listed = len(usds)
    for i, _, _, _, u in extra:
        if u: assert usds.setdefault(i, u) == u, f'{i:08X}: two prices'
    for k, u in usds.items():
        _, hit = q.find(M_BAC, k)
        if hit is None or [(c[2], c[5]) for c in q.costs_of(bi, hit)] != [(COST_FREE, [])]: sys.exit(f'{k:08X}: its cost is not just cost_free')
        cb = last_block(q.p, T_COST); set_arr(q.p, q.p.bdata[bi], hit + COSTS_AT, cb, append(q.p, cb, q.new_cost(COST_SHOP_DEFAULT, u)), 1)
    open(os.path.join(out, 'price.zmt'), 'wb').write(q.p.build())
    # ---- text, add list, plan
    j = os.path.join(out, 'salon_text.json'); json.dump({f'0x{XLONG:08X}': XLONG_TEXT, f'0x{BEARDS:08X}': BEARDS_TEXT}, open(j, 'w'))
    subprocess.run([sys.executable, '-I', '-X', 'utf8', T + '/textwrite.py', 'add', os.path.join(base, 'menu.zldbmt'), os.path.join(out, 'menu.zldbmt'), j], check=True, stdout=subprocess.DEVNULL)
    shutil.copyfile(os.path.join(base, 'added.txt'), os.path.join(out, 'added.txt'))      # salon looks are style records, never in the clothing list
    with open(os.path.join(out, 'salon_plan.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('salon\twho\ttree\tstore\titem\tleaf\tprice\tname\n'); f.writelines('\t'.join(x) + '\n' for x in plan)
    log.append(f'{len(W)} looks of the list, {len({i for i, *_ in extra})} others ({len(usds) - listed} got a price), {len(plan)} places in {len(add)} stock lists, {len(fresh)} at the nail counters'); print(out, '|', ' | '.join(log))


if __name__ == '__main__': main(*sys.argv[1:3])
