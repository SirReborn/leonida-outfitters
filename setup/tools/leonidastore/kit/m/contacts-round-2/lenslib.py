"""lenslib.py (contacts-round-2): what all parts share: the list (tsv), ids made from names, a colour row as 0x14 numbers of the eye look table.
New against lens-fix-rows: route "part" = a row for the plugin that is no lens of its own (used by a mixed pair), "pic:<key>" in a mixed pair, one more column "set" (two tile colors)."""
import os, re, sys, struct, colorsys
H = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/') + '/'
def joaat(s):
    h = 0
    for c in s.encode(): h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; return (h + (h << 15)) & 0xFFFFFFFF
X = lambda v: '%08X' % v
WHO = ('lucia', 'jason')
kit = lambda key, w: X(joaat(f'ws_kit_contacts_{key}_{w}'))       # as edit_setup.py of the salon test names its own
look = lambda key: X(joaat('ws_eyelook_' + key))                  # name of our row in the game's eye look table
picture = lambda key: 'ws_lens_' + key                            # name64 of it = the picture in our store
PARTS = []                                                        # rows without a lens, filled by read()
def allrows(L): return [d for d in L if d['route'] == 'row'] + PARTS
def read(path):
    """[{no, key, name, route, tab, tile, v}]; route game: v = look or lookA+lookB; row: v = mid inner pupil dark light; picture: v = draw:<number in contacts-1>; mix: v = <a>+<b>, each a look id, row:<key of a row in this list>, own, or pic:<key of a picture in this list> (that eye has no look and shows the kit's picture; not together with own); tile of a mix: RRGGBB (the other half is their own iris) or RRGGBB+RRGGBB for a and b"""
    out = []; hx6 = re.compile('[0-9A-Fa-f]{6}$')
    for l in open(path, encoding='utf-8'):
        l = l.rstrip('\r\n')
        if not l.strip() or l[0] == '#': continue
        r = l.split('\t'); assert len(r) == 7, l
        d = dict(zip(('no', 'key', 'name', 'route', 'tab', 'tile', 'v'), r)); assert re.fullmatch('[a-z0-9_]+', d['key']) and all(map(hx6.match, d['tile'].split('+'))) and d['route'] in ('game', 'row', 'picture', 'mix', 'part'), l
        if d['route'] in ('row', 'part'):
            a = d['v'].split(); assert len(a) == 5 and all(hx6.match(x) for x in a[:3]) and all(0 <= float(x) <= 1 for x in a[3:]), l
        out.append(d)
    for k in ('key', 'name'): x = [d[k] for d in out if d['route'] != 'part']; assert len(set(x)) == len(x), 'twice in the list: ' + k
    r = [d['key'] for d in out if d['route'] in ('row', 'part')]; rows = set(r); assert len(rows) == len(r), 'a row twice'; pics = {d['key'] for d in out if d['route'] == 'picture'}
    for d in out:
        d['looks'] = looks(d, rows); d['pic'] = next((x[4:] for x in d['v'].split('+') if x.startswith('pic:')), d['key'] if d['route'] == 'picture' else None); assert not d['pic'] or d['pic'] in pics and 'own' not in d['v'].split('+'), l
    PARTS[:] = [d for d in out if d['route'] == 'part']; return [d for d in out if d['route'] != 'part']
def looks(d, rows):
    "(first eye tag 60A7EC66, second eye tag C5984846): look id, or None = no tag, the picture shows"
    def one(t):
        if t == 'own' or t.startswith('pic:'): return None
        if t.startswith('row:'): assert t[4:] in rows, f'{d["key"]}: no row {t}'; return look(t[4:])
        assert re.fullmatch('[0-9A-F]{8}', t), d['v']; return t
    if d['route'] == 'picture': return None, None
    if d['route'] in ('row', 'part'): return (look(d['key']),) * 2
    a = d['v'].split('+'); a = a * 2 if len(a) == 1 else a; assert len(a) == 2; return tuple(one(t) for t in a)
def hsv(h6):
    "RRGGBB -> the table's colour: lowest byte hue, second saturation, third value, highest FF (0xAD3090)"
    h, s, v = colorsys.rgb_to_hsv(*(int(h6[i:i + 2], 16) / 255 for i in (0, 2, 4))); b = lambda q: int(q * 255 + .5)
    return 0xFF000000 | b(v) << 16 | b(s) << 8 | b(h)
IRIS = {'lucia': '624e36', 'jason': '829593'}                    # their own iris: hers measured on her eye picture 8099eba2b7539442, his drawn from the look A1C395D3
HALVES = '5146030E'                                              # a tile of the game with its mask for two upright halves and nothing else
tint = lambda h6: 'FF' + (h6[4:6] + h6[2:4] + h6[0:2]).upper()   # a tile's color is FF BB GG RR (12-25: written as RR GG BB the red ones came out blue)
def tile(d, w):
    "tile column of items.tsv; a lens for one eye: left half their own iris, right half the lens (which eye it is is NOT meant)"
    if '+' in d['tile']: a, b = d['tile'].split('+'); return f'like {HALVES} {tint(b)} {tint(a)}'      # right half = the first tag, as in the one-eye tiles
    if d['route'] == 'mix' and 'own' in d['v'].split('+'): return f'like {HALVES} {tint(IRIS[w])} {tint(d["tile"])}'
    return 'rgb ' + tint(d['tile'])
def rowvals(d): a = d['v'].split(); return [hsv(x) for x in a[:3]] + [float(x) for x in a[3:]]
