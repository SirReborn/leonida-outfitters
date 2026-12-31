"""immersive: sell our pieces in the game's own stores (the Immersive version). Reads a recipe folder with one folder per store and
runs over the shop, price, menu text and add list files, and over the scene files of the stores.

    python -I immersive.py build  <recipe dir> <in dir> <out dir>      in / out: shop.zmt, price.zmt, menu.zldbmt, added.txt
    python -I immersive.py needs  <recipe dir>                         JSON: the scenes, map names and map icons the recipe asks for
    python -I immersive.py scenes <recipe dir> <in dir> <out dir>      <scene>.zmt of the game -> with our lists on the racks
    python -I immersive.py racks  <recipe dir> <in dir> <out dir>      as scenes, and stops when a rack would open an empty list (merge.py)
    python -I immersive.py icons  <recipe dir> <discovery.zmt> <out>   the map icon of a store
    python -I immersive.py check  <recipe dir> <in dir> <out dir> <scenes in> <scenes out>   exit 1 = something is wrong

Recipe: every folder <recipe dir>/<name> with a store.json, in order of name. store.json "kind":
  own      the store gets lists of its own. goods.tsv: who item price kind rack tab. racks.tsv: rack text. points.tsv: scene pos native_key key who.
           store.json: key, name, store_type / store_id {J, L}, title {label, text} (optional), map [..] (optional).
           opened_by "plugin" (optional): no scene opens it, the plugin does (the vault boxes, vaultbuy.cpp).
  counter  our pieces on racks of the game's list. plan.tsv: shop_type store item price rack rack_name own_tab.
  tool     a program of its own: not done here (setup.py runs it afterwards).
goods.tsv: price empty = goods of the game, they keep their price. rack / key = 8 hex digits; tab `-` = the list has no tabs.
points.tsv, native_key = new: a rack point the game does not have. pos = the goods, stand = where the player stands (x y z), heading = where the
  player looks (radians). At least 0.4 m from every other rack point.
points.tsv: a rack point of the scene, by its place and its key in the game, the list it opens (key) and for whom (J, L, JL); flags_off (optional) =
  flags of the point to take away (16 = a stand for one item). scene = its name, or the 16 digits of its entry when the name is not known.
map: {scene, name, text_label, text, icon: [from, to]}; all but scene optional.
A piece may hang in several stores, at one price. Its cost "free" is replaced, and it gets the mark g in the add list.
"""
import csv, json, os, re, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from psin import Psin, u16, u32, u64
from catwrite_v2 import WriterV2, ITEM_MAP
import psinedit, storewrite
from psinedit import append, arr, last_block, set_arr
from pricewrite import CASH, Price, COST_FREE, COST_SHOP_DEFAULT, M_BAC, COSTS_AT, T_COST, joaat
from storewrite import Shop, R_TPL, R_DEF, R_INV, T_ENTRY, T_PAIR, ITEM
from scenewrite import Scene, name64

GRID, TAB, LIST, OUTFIT, TOP, T_NODE = 0x89BA4F9A, 0x70734FA0, 0xB9FDE434, 0x5AB69BD4, 0x44C6B5A1, 0x89140876
OUTFIT_RACKS = (0x22461C43, 0x7DAB5308, 0x097A6A40, 0x6FA5B6FD, 0xEF3B35C2)      # the game's outfit stands
NATIVE = {'J': 0x39C5D33F, 'L': 0x9D28EA9C}                 # the game's clothing store lists
WHO = {'JL': 0x070EFCDB, 'J': 0x294A7B74, 'L': 0xB7272037}  # who may open a rack point
WHO64 = {'JL': 0xA08E033DB4A222FC, 'J': 0x194BE051816FA22C, 'L': 0x33893EDD2B7F2EA2}      # the same as the scenes' text list has it
M_WHO, M_RACK, M_TITLE, M_POS, M_FLAGS = 0x7BDC1F84, 0x15906666, 0xB99CBC33, 0x0C18F604, 0x67D26872
M_TYPE, M_STORE = {'J': 0x44583148, 'L': 0x1CDB46DC}, {'J': 0x465ED567, 'L': 0xB11CEADE}
MAX_TAB, MAX_TABS = 190, 7
POINTS, M_ID, M_STAND, M_HEAD = 0x252503D4, 0x1A59185D, 0x01166164, 0x43F5CF44         # the list of rack points, their name, place and direction
FILES = ('shop.zmt', 'price.zmt', 'menu.zldbmt', 'added.txt')


def insert(p, bi, at, data, keep=()):
    """psinedit.insert; the root's own refs to a table stay when the new record is the first of it."""
    rb, ro = p.ref(p.root_ref)
    return psinedit.insert(p, bi, at, data, set(keep) | {(rb, ro + m) for m in (R_TPL, R_DEF, R_INV) if p.ref(u64(p.bdata[rb], ro + m)) == (bi, at)})


storewrite.insert = insert


def stop(*a): sys.exit(' '.join(str(x) for x in a))


def rd(*p):
    with open(os.path.join(*p), 'rb') as f: return f.read()


def wr(b, *p):
    with open(os.path.join(*p), 'wb') as f: f.write(b)


def tsv(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader((l for l in f if not l.startswith('#')), delimiter='\t', quoting=csv.QUOTE_NONE))


def shipped(d):
    """the store folders this download holds, by its SHA256SUMS.txt; None = no such list (our own work folder). A new zip extracted over
    an old folder leaves the old version's stores beside the new ones, and those must not count."""
    top = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(d)))); at = os.path.relpath(os.path.abspath(d), top).replace(os.sep, '/') + '/'
    try: names = [l.partition(' *')[2].strip() for l in open(os.path.join(top, 'SHA256SUMS.txt'), encoding='utf-8')]
    except OSError: return None
    return {n[len(at):].split('/')[0] for n in names if n.startswith(at)} or None


def stores(d):
    out, ours = [], shipped(d)
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n)
        if ours is not None and n not in ours: continue  # left from an older version
        if not os.path.isfile(os.path.join(p, 'store.json')): continue
        q = os.path.join(p, 'new_store'); q = q if os.path.isdir(q) and not os.environ.get('WS_NO_NEW_STORE') else ''      # the shop as it is when our store in Decor District is in
        c = json.loads(rd(q or p, 'store.json').decode('utf-8')); c['dir'], c['folder'] = p, n
        if c['kind'] == 'own':
            new = tsv(os.path.join(q, 'goods.tsv')) if q else []; there = {x['item'] for x in new}      # read once, not for every row
            c['goods'], c['points'] = [r for r in tsv(os.path.join(p, 'goods.tsv')) if r['item'] not in there] + new, tsv(os.path.join(q or p, 'points.tsv'))
            c['texts'] = {r['rack']: r['text'] for r in tsv(os.path.join(q or p, 'racks.tsv'))}
            f = os.path.join(p, 'steal.tsv'); c['steal'] = {(r['who'], int(r['item'], 16)) for r in tsv(f)} if os.path.isfile(f) else set()
        elif c['kind'] == 'counter': c['goods'] = tsv(os.path.join(p, 'plan.tsv'))
        elif c['kind'] != 'tool': stop(n, 'unknown kind', c['kind'])
        out.append(c)
    return out


def sold(all_):
    """{item: (dollars, is a piece)} of everything with a price of ours; one price a piece, in every store"""
    out = {}
    for c in all_:
        for r in c.get('goods', ()):
            if not r['price']: continue
            v = (int(r['price']), r.get('kind', 'piece') != 'outfit'); k = r['item'].upper()
            if v[0] <= 0 or out.setdefault(k, v) != v: stop(c['folder'], k, 'price', v[0], 'but', out.get(k))
    return out


def slug(*n): return joaat('ws_' + '_'.join(re.sub(r'[^a-z0-9]+', '_', x.lower()).strip('_') for x in n))
# Gloves have no camera view of their own: the tab or the rack must give one, or the camera stays where it was. These keys are the game's own "whole figure" keys.
FULL_VIEW = {'Gloves': 0x5F01CF25, 'Work Gloves': 0xE08CC486, 'Gloves & Tool Belts': 0xD65C5BBE, 'Costumes & Oddities': 0x0137D69B}
def tab_key(c, rack, tab): return FULL_VIEW.get(tab) or slug(c['key'], rack.lower(), tab)
def counter_key(grid, tab): return joaat(f'ws_rack_{grid:08x}_' + re.sub(r'[^a-z0-9]+', '_', tab.lower()).strip('_'))


def tree(c, w):
    """{rack: {tab: [items]}} of one character, in the order of the table"""
    t = {}
    for r in c['goods']:
        if r['who'] == w: t.setdefault(r['rack'].upper(), {}).setdefault(r['tab'], []).append(int(r['item'], 16))
    for k, tabs in t.items():
        if len(tabs) > 1 and '-' in tabs or max(map(len, tabs.values())) > MAX_TAB: stop(c['folder'], w, k, 'tabs', {a: len(b) for a, b in tabs.items()})
    return t


def own_texts(c):
    out = {int(k, 16): v for k, v in c['texts'].items()}
    for w in 'JL':
        for k, tabs in tree(c, w).items(): out.update({tab_key(c, k, t): t for t in tabs if t != '-'})
    if c.get('title'): out[joaat(c['title']['label'])] = c['title']['text']
    return out


# ------------------------------------------------------------------------------------------------------------ build
def stolen(c, w, pairs):
    """The store's own list. The game's steal button (shop script func_05BA6C) looks for a top and a bottom in the stock of the game's clothing list and in the
    list of the STORE, never in a list of ours: without these it gives nothing. The page does not change: a piece is in stock when it is in either list."""
    return sorted(x for x in pairs if (w, x[0]) in c['steal'])


def new_type(s, c, w, log):
    """one list (ShopTemplate + default stock, inserted in key order) and one store record with the pieces that can be stolen"""
    st, B = joaat(c['store_type'][w]), s.p.bdata
    if any(u32(B[b], o) == st for b, o in s.records(R_TPL, 40) + s.records(R_DEF, 24)): stop(c['folder'], f'list {st:08X} exists already')
    NB, RB, EB, PB = last_block(s.p, T_NODE), last_block(s.p, 7), last_block(s.p, T_ENTRY), last_block(s.p, T_PAIR)
    pairs, nodes = [], []

    def leaf(key, kind, items):
        raw = bytearray(struct.pack('<II48x', key, kind))
        set_arr(s.p, raw, 0x28, EB, append(s.p, EB, b''.join(struct.pack('<II16x', i, ITEM) for i in items)), len(items))
        pairs.extend((i, key) for i in items)
        return append(s.p, NB, bytes(raw))

    def branch(key, kind, kids):
        raw = bytearray(struct.pack('<II48x', key, kind))
        set_arr(s.p, raw, 0x18, RB, append(s.p, RB, b''.join(struct.pack('<Q', s.p.mkref(NB, k)) for k in kids)), len(kids))
        return append(s.p, NB, bytes(raw))

    for rack, tabs in tree(c, w).items():
        k = int(rack, 16)
        if list(tabs) == ['-']:
            nodes.append(leaf(k, OUTFIT if k in OUTFIT_RACKS else GRID, tabs['-'])); continue
        many = len(tabs) > MAX_TABS
        kids = [leaf(tab_key(c, rack, t), GRID if many else TAB, items) for t, items in tabs.items()]
        nodes.append(branch(k, LIST if many else GRID, kids))
    top = branch(TOP, LIST, nodes)
    tpl, d = bytearray(struct.pack('<I36x', st)), bytearray(struct.pack('<I20x', st))
    set_arr(s.p, tpl, 0x08, RB, append(s.p, RB, struct.pack('<Q', s.p.mkref(NB, top))), 1)
    b, o = s.template(NATIVE[w])[:2]
    if any(B[b][o + 0x18:o + 40]): stop("the game's clothing list has more in it than a tree")
    pairs.sort(key=lambda x: x[0])
    set_arr(s.p, d, 0x08, PB, append(s.p, PB, b''.join(struct.pack('<II', *x) for x in pairs)), len(pairs))
    for m, size, rec in ((R_TPL, 40, tpl), (R_DEF, 24, d)):
        recs = s.records(m, size)
        idx = sum(1 for b, o in recs if u32(B[b], o) < st)
        insert(s.p, recs[0][0], recs[0][1] + idx * size, bytes(rec))
        struct.pack_into('<HH', B[s.rb], s.ro + m + 8, len(recs) + 1, len(recs) + 1)
    s.new_store(joaat(c['store_id'][w]), st, log); own = stolen(c, w, pairs)
    if own:
        b, o = next(x for x in s.records(R_INV, 40) if u32(B[x[0]], x[1]) == joaat(c['store_id'][w]))
        set_arr(s.p, B[b], o + 8, PB, append(s.p, PB, b''.join(struct.pack('<II', *x) for x in own)), len(own))
    log.append(f"{c['folder']} {w}: list {st:08X}, {len(nodes)} racks, {len(pairs)} goods")


def tabify(s, stype, grid, name, tabs, text, log):
    """a rack of the game's list becomes a rack with tabs: first tab = its own name with all its goods, then ours"""
    B, first = s.p.bdata, counter_key(grid, name)
    nb, no = next((n[0], n[1]) for n in s.nodes(stype) if n[2] == grid)
    goods, native = bytes(B[nb][no + 0x28:no + 0x38]), arr(B[nb], no + 0x18)[1]
    if native: stop(f'rack {grid:08X} {name} has tabs of the game: name one of them instead')
    if any(n[2] == counter_key(grid, t) for t in [name] + tabs for n in s.nodes(stype)): stop(f'rack {grid:08X} {name}: a tab exists already')
    B[nb][no + 0x28:no + 0x38] = bytes(16)
    s.new_grid(stype, grid, first, None, log, kind=TAB)
    nb, no = next((n[0], n[1]) for n in s.nodes(stype) if n[2] == first)
    B[nb][no + 0x28:no + 0x38] = goods
    text[first] = name
    lists = [(b, o + 8) for b, o in s.records(R_DEF, 24) if u32(B[b], o) == stype]
    lists += [(b, o + m) for b, o in s.records(R_INV, 40) if u32(B[b], o + 4) == stype for m in (8, 0x18)]
    for b, o in lists:
        r, n, _ = arr(B[b], o)
        if not n: continue
        pb, po = s.p.ref(r)
        for i in range(n):
            if u32(B[pb], po + 8 * i + 4) == grid: struct.pack_into('<I', B[pb], po + 8 * i + 4, first)
    for t in tabs:
        s.new_grid(stype, grid, counter_key(grid, t), None, log, kind=TAB); text[counter_key(grid, t)] = t


def counter_racks(rows):
    """{(list, rack): [rack name, [our tabs]]}"""
    want = {}
    for r in rows:
        w = want.setdefault((joaat(r['shop_type']), int(r['rack'], 16)), [r['rack_name'], []])
        if r['own_tab'] not in ['-'] + w[1]: w[1].append(r['own_tab'])
    return want


def counter_leaf(want, r):
    g = int(r['rack'], 16); name, tabs = want[joaat(r['shop_type']), g]
    return g if not tabs else counter_key(g, name if r['own_tab'] == '-' else r['own_tab'])


def counters(s, rows, text, log):
    """all counters together: two of them can share one list of the game"""
    seen, spot = set(), {}
    for r in rows:
        k = (r['shop_type'], r['store'], r['item'])
        if k in seen: stop(r['item'], 'twice in one store')
        seen.add(k)
        if spot.setdefault((r['shop_type'], r['item']), (r['rack'], r['own_tab'])) != (r['rack'], r['own_tab']): stop(r['item'], 'hangs on two racks of one list')
    want = counter_racks(rows)
    for (st, g), (name, tabs) in want.items():
        kids = [n for n in s.nodes(st) if n[2] == g]
        if len(kids) != 1: stop(f'rack {g:08X} {name}: {len(kids)} places in the list')
        if tabs: tabify(s, st, g, name, tabs, text, log)
        elif arr(s.p.bdata[kids[0][0]], kids[0][1] + 0x18)[1]: stop(f'rack {g:08X} {name} has tabs: name one of them instead')
    s.add_many([(joaat(r['shop_type']), int(r['store'], 16), int(r['item'], 16), counter_leaf(want, r)) for r in rows], log)
    for st, store in {(joaat(r['shop_type']), int(r['store'], 16)) for r in rows}:
        n = {}
        for _, m in s.pairs(*s.stock_record(st, store)[:2]): n[m] = n.get(m, 0) + 1
        if max(n.values()) > MAX_TAB: stop(f'store {store:08X}: more than {MAX_TAB} goods in one tab')
    for st, g in want:
        if len([n for n in s.nodes(st) if g in n[3]]) - 1 > MAX_TABS: stop(f'rack {g:08X}: more than {MAX_TABS} tabs')


def merge(text, more, what):
    for k, v in more.items():
        if text.setdefault(k, v) != v: stop(f'{what}: text {k:08X} is "{text[k]}" and "{v}"')


def build(d, src, out):
    all_ = stores(d); price = sold(all_); text, log = {}, []
    os.makedirs(out, exist_ok=True)
    s = Shop(rd(src, 'shop.zmt'))
    for c in all_:
        if c['kind'] == 'own':
            for w in 'JL': new_type(s, c, w, log)
            merge(text, own_texts(c), c['folder'])
    rows = [r for c in all_ if c['kind'] == 'counter' for r in c['goods']]
    if rows: t = {}; counters(s, rows, t, log); merge(text, t, 'counters')
    wr(s.p.build(), out, 'shop.zmt')
    q = Price(rd(src, 'price.zmt')); bi = q.map(M_BAC)[0]; at = q.find
    for k, (usd, _) in price.items():
        hit = at(M_BAC, int(k, 16))[1]
        if hit is None or [(x[2], x[5]) for x in q.costs_of(bi, hit)] not in ([(COST_FREE, [])], [(COST_SHOP_DEFAULT, [(CASH, 25)])]): stop(k, 'has another cost than free')  # $25 = the placeholder of the game's own pieces no shop sells
        cb = last_block(q.p, T_COST)
        set_arr(q.p, q.p.bdata[bi], hit + COSTS_AT, cb, append(q.p, cb, q.new_cost(COST_SHOP_DEFAULT, usd)), 1)
    wr(q.p.build(), out, 'price.zmt')
    tj = os.path.join(out, 'text.json')
    wr(json.dumps({f'0x{k:08X}': v for k, v in text.items()}, indent=1).encode(), tj)
    if text: subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'textwrite.py'), 'add', os.path.join(src, 'menu.zldbmt'), os.path.join(out, 'menu.zldbmt'), tj], check=True, stdout=subprocess.DEVNULL)
    else: wr(rd(src, 'menu.zldbmt'), out, 'menu.zldbmt')
    want, marked, ls = {k for k, v in price.items() if v[1]}, set(), rd(src, 'added.txt').decode('ascii').split('\n')
    for i, l in enumerate(ls):
        f = l.split()
        if not f or f[0].upper() not in want: continue
        if f[3:] == ['g']: marked.add(f[0].upper()); continue  # one of the game's own pieces: marked by an earlier step
        if len(f) != 3: stop(f[0], 'has a mark in the add list already')
        ls[i] = l.rstrip('\r') + ' g' + ('\r' if l.endswith('\r') else ''); marked.add(f[0].upper())
    if marked != want: stop(len(want - marked), 'pieces are not in the add list:', *sorted(want - marked)[:5])
    wr('\n'.join(ls).encode('ascii'), out, 'added.txt')
    print('\n'.join(log)); print(f'{sum(c["kind"] == "own" for c in all_)} stores with lists of their own, {sum(c["kind"] == "counter" for c in all_)} counters: {len(price)} prices, {len(text)} texts')


# ------------------------------------------------------------------------------------------------- scenes and the map
def needs(d):
    all_ = stores(d); scenes = {}
    for c in all_:
        for r in c.get('points', ()):
            if scenes.setdefault(r['scene'], c['folder']) != c['folder']: stop(r['scene'], 'is in two stores')
    names, icons = {}, []
    for c in all_:
        for m in c.get('map', ()):
            if m.get('name'): names[f"0x{joaat(m['scene']):08X}"] = m['name']
            if m.get('text'): names[m['text_label']] = m['text']
            if m.get('icon'): icons.append([m['scene'], *m['icon']])
    for q in new_places(d):      # places the game does not have: our own name label, and their row in the file
        names[f"0x{joaat(q['place']):08X}"] = q['name']; icons.append(['+' + q['place'], q['like'], q['icon']])
    return {'scenes': {n: n if re.fullmatch('[0-9a-f]{16}', n) else f'{name64(n):016x}' for n in scenes}, 'map_text': names, 'icons': icons, 'tools': [[c['folder'], c['script'], c.get('args', []), c.get('check', [])] for c in all_ if c['kind'] == 'tool']}


def rack_points(sc):
    """rack points of a scene: [(place, {member: number of the attribute})]"""
    A, V, b, out = sc.attrs(), sc.vecs(), sc.p.bdata[sc.arr[4][2]], []
    for i in range(len(b) // 16):
        first, n = struct.unpack_from('<HB', b, 16 * i + 12)
        m = {A[k][1]: k for k in range(first, first + n)} if n else {}
        if M_WHO in m and M_RACK in m: out.append((V[A[m[M_POS]][3]], m))
    return out


def add_hash(sc, h):
    """the place of a text in the scene's list, added when it is not there"""
    st = sc.strings()
    if h in st: return st.index(h)
    sc.p.bdata[sc.sb] += struct.pack('<Q', h); n = len(st) + 1; struct.pack_into('<II', sc.rb, 48, n, n)
    return n - 1


def add_points(sc, name, rows):
    """new rack points: a copy of a plain point of the scene (no flags, for both) with our place, list and buyer"""
    f = lambda m, x, tl: (m, joaat('%f' % struct.unpack('<f', struct.pack('<f', x))[0]), 2, struct.unpack('<I', struct.pack('<f', x))[0], tl)
    def v(m, t, tl):
        b = struct.pack('<fff', *(float(x) for x in t.split())); return (m, joaat('%f,%f,%f' % struct.unpack('<fff', b)), 1, b, tl)
    def lists(x):
        return ([x] if x[0] == POINTS else []) + [y for k in x[2] for y in lists(k)]
    root = sc.tree(); L = lists(root)
    if len(L) != 1: stop(name, len(L), 'lists of points')
    pts = L[0][2]; at = lambda p, m: next((a for a in p[1] if a[0] == m), None); place = lambda p: struct.unpack('<fff', at(p, M_POS)[3])
    model = next((p for p in pts if at(p, M_FLAGS) and at(p, M_FLAGS)[3] == 0 and len(p[2]) == 1 and at(p, M_WHO)[1] == WHO['JL'] and at(p, M_RACK)[3] != DEAD_BIN), None)
    # a room with no plain point (the gym's one counter has flag 4): copy a point that is no stand for one item, and keep its flags
    model = model or next((p for p in pts if at(p, M_FLAGS) and not at(p, M_FLAGS)[3] & 16 and len(p[2]) == 1 and at(p, M_RACK)[3] != DEAD_BIN), None)
    if model is None: stop(name, 'no plain point to copy')
    fl = at(model, M_FLAGS)[3]
    for i, r in enumerate(rows):
        xyz = [float(x) for x in r['pos'].split()]
        if min(sum((a - b) ** 2 for a, b in zip(place(p), xyz)) ** .5 for p in pts) < 0.4: stop(name, r['pos'], 'too close to another rack point')
        k = int(r['key'], 16); ident = f'ws_{name}_{i + 1:02d}'
        new = {M_FLAGS: lambda t: (M_FLAGS, joaat(str(fl)), 3, fl, t), M_WHO: lambda t: (M_WHO, WHO[r['who']], 5, WHO64[r['who']], t),
               M_RACK: lambda t: (M_RACK, joaat(str(k - ((k >> 31) << 32))), 3, k, t), M_ID: lambda t: (M_ID, joaat(ident), 5, name64(ident), t), M_POS: lambda t: v(M_POS, r['pos'], t),
               M_STAND: lambda t: v(M_STAND, r['stand'], t), M_HEAD: lambda t: f(M_HEAD, float(r['heading']), t)}
        copy = lambda x: [x[0], [new[a[0]](a[4]) if a[0] in new else a for a in x[1]], [copy(q) for q in x[2]]]
        q = copy(model); have = {a[0] for x in [q] + q[2] for a in x[1]}
        if not set(new) <= have: stop(name, 'the point to copy lacks a member')
        pts.append(q)
    sc.set_tree(root)


def edit_scene(c, name, raw):
    sc = Scene(raw); A, P = sc.attrs(), rack_points(sc)

    def one(member, text):
        h = [a for a in sc.attrs() if a[1] == member]
        if len(h) != 1 or h[0][4] != 5: stop(name, f'{member:08X}: {len(h)} times')
        sc.set_attr(h[0][0], joaat(text), sc.add_string(text))
    if c.get('title'): one(M_TITLE, c['title']['label'])
    for w in 'JL': one(M_TYPE[w], c['store_type'][w]); one(M_STORE[w], c['store_id'][w])
    done = set()
    for r in c['points']:
        if r['scene'] != name or r['native_key'] == 'new': continue
        at, was = [float(v) for v in r['pos'].split()], int(r['native_key'], 16)
        h = [m for p, m in P if A[m[M_RACK]][3] == was and max(abs(u - v) for u, v in zip(p, at)) < 0.011]
        if len(h) != 1 or h[0][M_RACK] in done: stop(name, r['pos'], f'{len(h)} racks there')
        done.add(h[0][M_RACK])
        k = int(r['key'], 16); k -= (k >> 31) << 32
        sc.set_attr(h[0][M_RACK], joaat(str(k)), k & 0xFFFFFFFF)
        if A[h[0][M_WHO]][2] != WHO[r['who']]: sc.set_attr(h[0][M_WHO], WHO[r['who']], add_hash(sc, WHO64[r['who']]))
        if r.get('flags_off'):
            f, off = A[h[0][M_FLAGS]][3], int(r['flags_off'])
            if f & off != off: stop(name, r['pos'], 'does not have flag', off)
            sc.set_attr(h[0][M_FLAGS], joaat(str(f & ~off)), f & ~off)
    extra = [r for r in c['points'] if r['scene'] == name and r['native_key'] == 'new']
    if extra: add_points(sc, name, extra)
    if sc.verify(): stop(name, 'a value does not fit its check number')
    return sc.p.build()


def racks(d, src, out):
    """The scenes of another mod with our lists on the racks; the same rules as in check."""
    scenes(d, src, out)
    for c in stores(d):
        if c['kind'] != 'own': continue
        open_ = set(); has = {w: {int(k, 16) for k in tree(c, w)} for w in 'JL'}
        for name in dict.fromkeys(r['scene'] for r in c['points']):
            sc = Scene(rd(out, name + '.zmt')); A = sc.attrs()
            for p, m in rack_points(sc):
                k, who = A[m[M_RACK]][3], next((x for x, v in WHO.items() if v == A[m[M_WHO]][2]), '')
                if k == DEAD_BIN and any(k not in has[w] for w in who): continue
                if any(k not in has[w] for w in who): stop(name, f'{k:08X}', 'a rack without a list of ours')
                open_ |= {(w, k) for w in who}
        if not all((w, k) in open_ for w in 'JL' for k in has[w]): stop(c['folder'], 'a list that no rack opens')
    print('RACKS OK')


def scenes(d, src, out):
    os.makedirs(out, exist_ok=True); n = 0
    for c in stores(d):
        for name in dict.fromkeys(r['scene'] for r in c.get('points', ())):
            wr(edit_scene(c, name, rd(src, name + '.zmt')), out, name + '.zmt'); n += 1
    print(n, 'scenes')


T_PLACE = 0xA1D21AAB        # 64 B a place of the map: name at +0, icon type at +8


def places(p):
    bi = [i for i, (t, _) in enumerate(p.blocks) if t == T_PLACE]
    if len(bi) != 1: stop('an unknown map file')
    return p.bdata[bi[0]]


def new_places(d):
    """recipe/immersive/new_places.json: places on the map the game does not have. Nothing when the file is missing or switched off."""
    f = os.path.join(d, 'new_places.json')
    return [q for q in json.loads(rd(f).decode('utf-8')) if q['on']] if os.path.isfile(f) and not os.environ.get('WS_NO_NEW_STORE') else []


T_GROUP, T_SPOT, T_ATTR, T_WORDS, T_NUMBERS = 0x26002175, 0xE1D1E45B, 0x60088455, 0x108, 0x109


def add_place(p, q):
    """One more place in the group of the place it is like. Everything goes to the end of its block, no row of the game moves:
    the group's rows are written once more with ours as the last, and the group points there."""
    one = lambda t: next(iter(x)) if len(x := [i for i, (u, _) in enumerate(p.blocks) if u == t]) == 1 else stop('an unknown map file')
    bi = one(T_PLACE); b = p.bdata[bi]; key, like, icon = joaat(q['place']), joaat(q['like']), joaat(q['icon']); rows = range(0, len(b), 0x40)
    if any(u32(b, o) == key for o in rows): stop('the map has the place', q['place'], 'already')
    at = [o for o in rows if u32(b, o) == like]
    if len(at) != 1: stop('the map does not have', q['like'])
    if not any(u32(b, o + 8) == icon for o in rows): stop('the map has no icon', q['icon'])
    g = p.bdata[one(T_GROUP)]; mine = []
    for o in range(0, len(g), 0x70):
        n, r = u32(g, o + 0x48), p.ref(u64(g, o + 0x50))
        if n and r and r[0] == bi and r[1] <= at[0] < r[1] + 0x40 * n: mine.append((o, n, r[1]))
    if len(mine) != 1: stop('the group of', q['like'], 'was not found')
    def table(t, d_):      # 32 rows {name, value}: row = name & 31, the next free one when it is taken
        s = [0] * 64
        for k, v in d_.items():
            i = k & 31
            while s[2 * i]: i = (i + 1) & 31
            s[2 * i:2 * i + 2] = k, v
        return p.mkref(one(t), append(p, one(t), struct.pack('<64I', *s)))
    words = {0x6B353DE2: key, **{int(k, 16): int(v, 16) for k, v in q['texts'].items()}}; numbers = {int(k, 16): v for k, v in q['numbers'].items()}
    attr = append(p, one(T_ATTR), struct.pack('<IIQIIQ', 32, len(words), table(T_WORDS, words), 32, len(numbers), table(T_NUMBERS, numbers)))
    x, y, z = q['pos']; spot = append(p, one(T_SPOT), struct.pack('<4f4I', x, y, z, x, 0, 0, 0, 0))
    o, n, first = mine[0]
    row = struct.pack('<4I4IQIIQQ', key, 0, icon, key, 0, 0, 0, 0, p.mkref(one(T_ATTR), attr), 1, 1, p.mkref(one(T_SPOT), spot), 0)
    new = append(p, bi, bytes(b[first:first + 0x40 * n]) + row)
    struct.pack_into('<IIQ', g, o + 0x48, n + 1, n + 1, p.mkref(bi, new))


def icons(d, src, out):
    p = Psin(rd(src)); b = places(p); at = range(0, len(b), 0x40)
    for name, old, new in needs(d)['icons']:
        if name[0] == '+': continue
        o = [o for o in at if u32(b, o) == joaat(name)]
        if len(o) != 1 or u32(b, o[0] + 8) != joaat(old): stop(name, 'is not on the map as', old)
        if not any(u32(b, k + 8) == joaat(new) for k in at): stop('the map has no icon', new)
        struct.pack_into('<I', b, o[0] + 8, joaat(new))
    for q in new_places(d): add_place(p, q)      # last: it copies the rows, with the icons above in them
    wr(bytes(p.build()), out); print(len(needs(d)['icons']), 'map icons')


# ------------------------------------------------------------------------------------------------------------ check
def whole(s):
    """everything a shop file sells: lists {type: [(path, kind, goods)]}, their stock, the stores"""
    B = s.p.bdata
    return ({u32(B[b], o): [(p, u32(B[b2], o2 + 4), tuple(s.entries(b2, o2))) for b2, o2, _, p in s.nodes(u32(B[b], o))] for b, o in s.records(R_TPL, 40)},
            {u32(B[b], o): s.pairs(b, o + 8) for b, o in s.records(R_DEF, 24)},
            {u32(B[b], o): (u32(B[b], o + 4), s.pairs(b, o + 8), s.pairs(b, o + 0x18)) for b, o in s.records(R_INV, 40)})


def dump_text(p):
    t = subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'textwrite.py'), 'dump', p], capture_output=True, check=True).stdout
    return {int(k, 16) if k.lower().startswith('0x') else joaat(k): v for k, v in json.loads(t.decode('utf-8')).items()}


FULL_KEYS = {0x9B5092F4, 0xC369BE9F, 0xD3AAD586, 0xD65C5BBE, 0xE08CC486, 0x0137D69B, 0x4A548E3F, 0x5F01CF25, 0x7CFF5C43}      # keys the shop page shows the whole figure for
GLOVES, OWN_VIEW = 0x9989398B, {0x8850E18F, 0x2360C723}      # the kind of piece without a view; camera tags that give a piece one


def no_view(cat, lists):
    """the gloves of these lists that neither their tab nor their rack gives a view. lists: {type: [(path, kind, goods)]}"""
    w = WriterV2(cat); p = w.p; m = next(m for m in p.structs[w.map_info(ITEM_MAP)[3]][1] if m.name == 0x063FA3F2); f = {x.name: x for x in p.structs[m.extra][1] if x.name != 0x100}
    tags, kind, need = f[0xF964BFB7], f[0x7A5C560D], set()
    for k, raw in w.pairs(ITEM_MAP).items():
        v = raw[m.off:]
        if u32(v, kind.off) != GLOVES: continue
        r, n = (u64(v, tags.off), u16(v, tags.off + 8)) if tags.ty == 82 else (u64(v, tags.off + 8), u32(v, tags.off)); x = p.ref(r) if n else None
        if not (x and OWN_VIEW & {u32(p.bdata[x[0]], x[1] + 8 * i) for i in range(n)}): need.add(k)
    if not need: stop('no gloves in the item table')
    # a tab looks at its own key, then at its rack; a list or grid of its own only at its own key
    return [(f'{t:08X}', f'{path[-1]:08X}', f'{i:08X}') for t, nodes in lists.items() for path, k, goods in nodes for i in goods
            if i in need and not FULL_KEYS & set(path[-2:] if k == TAB else path[-1:])]


DEAD_BIN = 0x2C6A4699   # "Masks": a bin that has no goods in the game either


def check(d, src, out, sc_in, sc_out, cat=None):
    """Reads the written files back and holds them against the recipe and the files they were made from."""
    bad = []
    def ok(what, cond, x=''):
        if not cond: bad.append(what)
        print('ok  ' if cond else 'BAD ', what, x)
    all_ = stores(d); price = sold(all_)
    own = [c for c in all_ if c['kind'] == 'own']; rows = [r for c in all_ if c['kind'] == 'counter' for r in c['goods']]
    t0, d0, i0 = whole(Shop(rd(src, 'shop.zmt'))); t1, d1, i1 = whole(Shop(rd(out, 'shop.zmt')))
    want = counter_racks(rows); text = {}
    for c in own:
        merge(text, own_texts(c), c['folder'])
        for w in 'JL':
            st, tr = joaat(c['store_type'][w]), tree(c, w); exp, pairs = {}, []
            for rack, tabs in tr.items():
                k = int(rack, 16)
                for t, items in tabs.items():
                    exp[(TOP, k) if t == '-' else (TOP, k, tab_key(c, rack, t))] = tuple(items); pairs += [(i, k if t == '-' else tab_key(c, rack, t)) for i in items]
            got = {tuple(p): e for p, _, e in t1.get(st, []) if e}
            ok(f"{c['folder']} {w}: every piece in its list, nothing else", got == exp and len({i for i, _ in pairs}) == len(pairs), len(pairs))
            ok(f"{c['folder']} {w}: stock = the lists", sorted(d1.get(st, [])) == sorted(pairs) and [i for i, _ in d1.get(st, [])] == sorted(i for i, _ in pairs))
            ok(f"{c['folder']} {w}: store", i1.get(joaat(c['store_id'][w])) == (st, stolen(c, w, pairs), []))
    mine, ids = {joaat(c['store_type'][w]) for c in own for w in 'JL'}, {joaat(c['store_id'][w]) for c in own for w in 'JL'}
    ctypes, cstores = {k[0] for k in want}, {int(r['store'], 16) for r in rows}
    if cat:
        blind = no_view(rd(cat), {k: t1.get(k, []) for k in mine | ctypes}); on_sale = {int(r['item'], 16) for r in rows}; blind = [x for x in blind if int(x[0], 16) in mine or int(x[2], 16) in on_sale]
        ok('every glove on sale is seen by the camera', not blind, blind[:6] and (len(blind), blind[:6]))
    ok('no other list or store came or went', set(t1) == set(t0) | mine and set(d1) == set(d0) | mine and set(i1) == set(i0) | ids and not (set(t0) & mine or set(i0) & ids))
    ok('every list there was is unchanged', all(t1[k] == v for k, v in t0.items() if k not in ctypes) and all(d1[k] == v for k, v in d0.items() if k not in ctypes), len(t0))
    ok('every store there was is unchanged', all(i1[k] == v for k, v in i0.items() if v[0] not in ctypes), len(i0))
    if rows:
        t = {counter_key(g, x): x for (_, g), (name, tabs) in want.items() if tabs for x in [name] + tabs}; merge(text, t, 'counters')
        first = {(st, g): counter_key(g, name) for (st, g), (name, tabs) in want.items() if tabs}
        for st in ctypes:
            exp = {}
            for p, _, e in t0[st]:
                p = tuple(p) + ((first[st, p[-1]],) if (st, p[-1]) in first else ())
                if e or (st, p[-1]) in want: exp[p] = list(e)
            for r in {(r['item'], r['rack'], r['own_tab']): r for r in rows if joaat(r['shop_type']) == st}.values():
                g, leaf = int(r['rack'], 16), counter_leaf(want, r)
                p = next(tuple(q) for q, _, _ in t0[st] if q[-1] == g) + (() if leaf == g else (leaf,))
                if int(r['item'], 16) not in exp.setdefault(p, []): exp[p].append(int(r['item'], 16))
            ok(f'counter list {st:08X}: the goods of the game stay, ours are added', {tuple(p): sorted(e) for p, _, e in t1[st] if e} == {p: sorted(e) for p, e in exp.items() if e})
            mv = lambda ps: [(i, first.get((st, g), g)) for i, g in ps]
            ok(f'counter list {st:08X}: its own stock', sorted(d1[st]) == sorted(mv(d0[st])))
            for k, v in i0.items():
                if v[0] != st: continue
                add = [(int(r['item'], 16), counter_leaf(want, r)) for r in rows if int(r['store'], 16) == k and joaat(r['shop_type']) == st]
                if sorted(i1[k][1]) != sorted(set(mv(v[1])) | set(add)) or sorted(i1[k][2]) != sorted(mv(v[2])): ok(f'counter store {k:08X}: stock', False)
        ok('counter stores: every one is there', cstores <= set(i0), len(cstores))
    lines = lambda f: {tuple(l.split('\t')[:2]): l for l in Price(rd(f, 'price.zmt')).dump()}
    p0, p1 = lines(src), lines(out); k_ = lambda i: f'{int(i, 16):08X}'
    tail = lambda l: l.split('\t')[2:]
    name = next(k[0] for k in p0 if k[0].startswith('BundleAcquireCosts'))
    exp = {k_(i): [f'cost_shop_default q1 t537EE473 [currency_cash*{usd}]'] for i, (usd, _) in price.items()}
    ok('every piece has its price and no free cost', all(tail(p1.get((name, i), '')) == v for i, v in exp.items()), len(exp))
    ok('no other price changed', set(p0) == set(p1) and all(p1[k] == v for k, v in p0.items() if not (k[0] == name and k[1] in exp)))
    m0, m1 = dump_text(os.path.join(src, 'menu.zldbmt')), dump_text(os.path.join(out, 'menu.zldbmt'))
    ok('texts: ours are there, the others the same', m1 == {**m0, **text} and not any(m0.get(k, v) != v for k, v in text.items()), len(text))
    a0, a1 = rd(src, 'added.txt').decode('ascii').splitlines(), rd(out, 'added.txt').decode('ascii').splitlines(); g = {k for k, v in price.items() if v[1]}
    ok('add list: every sold piece has the mark g, the rest is the same', a1 == [l + ' g' if l.split() and l.split()[0].upper() in g and l.split()[3:] != ['g'] else l for l in a0] and g <= {l.split()[0].upper() for l in a0 if l.split()}, len(g))
    ok('every text of the recipe is in the table', all(k in m1 for k in text))
    n = 0
    for c in own if sc_in != '-' else ():          # -: the stores are another mod's, by the player's choice (merge.py)
        open_ = set()
        for name in dict.fromkeys(r['scene'] for r in c['points']):
            raw = rd(sc_out, name + '.zmt'); sc = Scene(raw); A = sc.attrs(); n += 1
            for w in 'JL':
                ok(f'{name}: opens our lists ({w})', [a[2] for a in A if a[1] == M_TYPE[w]] == [joaat(c['store_type'][w])] and [a[2] for a in A if a[1] == M_STORE[w]] == [joaat(c['store_id'][w])])
            has = {w: {int(k, 16) for k in tree(c, w)} for w in 'JL'}; empty = []; dead = 0
            for p, m in rack_points(sc):
                k, who = A[m[M_RACK]][3], next((x for x, v in WHO.items() if v == A[m[M_WHO]][2]), '')
                if k == DEAD_BIN and any(k not in has[w] for w in who): dead += 1; continue        # an empty bin of the game itself: it stays as it is
                empty += [(round(p[0], 1), round(p[1], 1), f'{k:08X}', w) for w in who if k not in has[w]]; open_ |= {(w, k) for w in who}
            ok(f'{name}: no rack is empty for the one who may open it', not empty, empty or (f'({dead} bin the game itself keeps empty)' if dead else ''))
            ok(f'{name}: = the scene of the game with the changes of the recipe', raw == edit_scene(c, name, rd(sc_in, name + '.zmt')))
        if c.get('opened_by') != 'plugin': ok(f"{c['folder']}: every list can be opened somewhere", all((w, int(k, 16)) in open_ for w in 'JL' for k in tree(c, w)))
    print(f'{len(own)} stores, {n} scenes, {len(price)} prices'); print('STORES OK' if not bad else f'{len(bad)} BAD')
    return 1 if bad else 0


if __name__ == '__main__':
    a = sys.argv[1:]; n = {'build': (build, 3), 'scenes': (scenes, 3), 'racks': (racks, 3), 'icons': (icons, 3), 'check': (check, 5)}
    if len(a) == 2 and a[0] == 'needs': print(json.dumps(needs(a[1])))
    elif a and a[0] in n and len(a) - 1 in (n[a[0]][1], n[a[0]][1] + (a[0] == 'check')): sys.exit(n[a[0]][0](*a[1:]) or 0)
    else: sys.exit(__doc__)
