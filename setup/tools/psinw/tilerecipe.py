"""tilerecipe: the game's own recipe for a clothing tile, worked out from a piece's own data in the player's game files.

A wardrobe tile of a garment is no picture: it is a base colour, up to 4 tinted fabric textures and the garment's print
(record 0x36ECFC5F in shop_swatches, see swatchwrite.py). This module finds those values for any piece:
    kit record (F795E8BA)  -> GarmentPreset (member E13EBAF8) and the prints (PropertyTags 12F85293, tag D9F1087B)
    pedgarmentpresets_v2   -> surface preset (map FD540657): fabric of material channel 0 (4A1EBC36[0]) + its own values
                              fabric preset (map 42FA4D39): base F574261B[0], textures D2B598E5[i], tints 587B7F6D[i],
                              strengths 568FD269[i]; a value of the surface preset wins over the fabric's
    decoration_presets     -> first layer with a texture: texture +0x08, three inks +0x44 / +0x48 / +0x4C (bytes H S V A;
                              A = 255: the ink is used, 0: it is not). No ink used = a print in true colour.
Version 2 (2026-12-22, all-tiles-1): learns from the game's own tiles in the same file, step by step (STEPS).
Not known: flag bits 0x02 0x08 0x10 0x20; the commonest value of the game's own tiles is written.
"""
import colorsys
import struct

from psin import Psin, u16, u32, u64

KIT, KROOT, REC = 0xF795E8BA, 0x8DCB4CF5, 0x58
M_ID, M_GP, M_TAGS, T_PRINT = 0x65121749, 0xE13EBAF8, 0x12F85293, 0xD9F1087B
M_TPL, M_CAT, M_PAL, M_TINT = 0x080EEC39, 0xB53667BE, 0x5ECF9331, (0xC4D75D79, 0xF4FB3DEC, 0xAB5D2A85)
MAP_SURFACE, MAP_FABRIC = 0xFD540657, 0x42FA4D39
M_FABRICS, M_PROFILES = 0x4A1EBC36, 0xCFC17384
P_TEX, P_TINT, P_STRENGTH, P_BASE = 0xD2B598E5, 0x587B7F6D, 0x568FD269, 0xF574261B
P_PATTERN, P_PTINT = 0xF4F6BFCC, 0xDC2F61DA             # an all-over pattern (Hawaiian, plaid, camo) and the tints of its mask
SECTIONS = {0xFC24D9C5: '<I', 0x0F208402: '<Q', 0x1652FCE8: '<f'}      # colours, textures, floats
F_FABRIC, F_PRINT, F_TRUE = 0x12, 0x40, 0x80
F_PATTERN, F_MASK = 0x08, 0x02                          # first fabric texture = a pattern in true colour / a mask with up to three tints


def members(p, t):
    """{name: (offset, type, element type of an array)}"""
    out, prev = {}, None
    for m in p.structs[t][1]:
        if m.name == 0x100:
            prev = m; continue
        out[m.name] = (m.off, m.ty, prev.extra if prev is not None else None); prev = None
    return out


class Kits:
    """Kit records of one or more kit files; the first file that has an id wins."""
    def __init__(s, paths):
        s.at = {}
        for path in paths:
            p = Psin(open(path, 'rb').read())
            rb, ro = p.ref(p.root_ref)
            assert p.blocks[rb][0] == KROOT and p.structs[KIT][0] == REC, f'{path}: not a kit file'
            ms = members(p, KIT)
            off = tuple(ms[k][0] for k in (M_ID, M_GP, M_TAGS)); s.more = tuple(ms[k][0] for k in (M_TPL, M_CAT, M_PAL) + M_TINT)
            for sct in (0, 1):
                n, ref = u32(p.bdata[rb], ro + sct * 0x30 + 12), p.ref(u64(p.bdata[rb], ro + sct * 0x30 + 16))
                if not n: continue
                assert p.blocks[ref[0]][0] == KIT
                for k in range(n):
                    o = ref[1] + REC * k
                    s.at.setdefault(u32(p.bdata[ref[0]], o + off[0]), (p, ref[0], o, off))

    def get(s, i):
        """(garment preset, [print presets]) or None"""
        x = s.at.get(i)
        if x is None: return None
        p, b, o, (_, gp, tags) = x
        d = p.bdata[b]; prints = []
        n, r = u16(d, o + tags + 0x10), p.ref(u64(d, o + tags + 8))
        for k in range(n if r else 0):
            q = r[1] + 0x18 * k; t = p.bdata[r[0]]
            if u32(t, q) != T_PRINT: continue
            c, v = u32(t, q + 8), p.ref(u64(t, q + 16))
            prints += [u32(p.bdata[v[0]], v[1] + 4 * j) for j in range(c if v else 0)]
        return u32(d, o + gp), prints


    def look(s, i):
        """(base model, category, palette, (tint, tint, tint)) or None"""
        x = s.at.get(i)
        if x is None: return None
        p, b, o, _ = x; d = p.bdata[b]; m = s.more
        return u32(d, o + m[0]), u32(d, o + m[1]), u32(d, o + m[2]), tuple(d[o + m[k]] for k in (3, 4, 5))


class Presets:
    def __init__(s, path):
        p = s.p = Psin(open(path, 'rb').read())
        rb, ro = p.ref(p.root_ref)
        s.maps, prev = {}, None
        for m in p.structs[p.blocks[rb][0]][1]:
            if m.name == 0x100: prev = m; continue
            if m.name in (MAP_SURFACE, MAP_FABRIC):
                groups, count, ref = u32(p.bdata[rb], ro + m.off), u32(p.bdata[rb], ro + m.off + 4), p.ref(u64(p.bdata[rb], ro + m.off + 8))
                v = prev.extra
                ssz = next(sz for n, (sz, ms) in p.structs.items() if n < 0x200 and any(x.ty == 5 and x.extra == v for x in ms)
                           and any(x.name == 0x6098A50E for x in ms))
                d, keys = p.bdata[ref[0]], {}
                for g in range(groups):
                    go = ref[1] + g * (16 + 16 * ssz)
                    for k in range(16):
                        if d[go + k] < 128: keys[u32(d, go + 16 + k * ssz)] = (ref[0], go + 16 + k * ssz + 8)
                assert len(keys) == count, f'{m.name:08X}: {len(keys)} entries read, {count} expected'
                s.maps[m.name] = (keys, members(p, v))
            prev = None
        assert len(s.maps) == 2

    def has(s, key): return key in s.maps[MAP_SURFACE][0]

    def params(s, mp, key):
        """{(name, index, index 2): value} of the values a tile needs, or None"""
        keys, ms = s.maps[mp]
        if key not in keys: return None
        b, o = keys[key]; d = s.p.bdata[b]; out = {}
        for sec, fmt in SECTIONS.items():
            n, r = u32(d, o + ms[sec][0]), s.p.ref(u64(d, o + ms[sec][0] + 8))
            if not n or r is None: continue
            e = s.p.bdata[r[0]]; el = members(s.p, ms[sec][2]); sz = s.p.structs[ms[sec][2]][0]
            a, v, i1, i2 = (el[x][0] for x in (0xACEC22BE, 0xF4E53011, 0x3DBCF2F4, 0xAADEB53E))
            for k in range(n):
                q = r[1] + sz * k; nm = u32(e, q + a)
                if nm in (P_TEX, P_TINT, P_STRENGTH, P_BASE, P_PATTERN, P_PTINT): out[nm, e[q + i1], e[q + i2]] = struct.unpack_from(fmt, e, q + v)[0]
        return out

    def material(s, key, channel=0):
        """{(name, index): value} of one material channel of a surface preset, or None"""
        own = s.params(MAP_SURFACE, key)
        if own is None: return None
        keys, ms = s.maps[MAP_SURFACE]; b, o = keys[key]
        fabric = s.params(MAP_FABRIC, u32(s.p.bdata[b], o + ms[M_FABRICS][0] + 4 * channel)) or {}
        out = {(n, i): v for (n, i, _), v in fabric.items()}
        out.update({(n, i): v for (n, i, c), v in own.items() if c == channel})
        return out


    def lens(s, key):
        """(fabric, light profile) of material channel 3, on glasses the lens"""
        keys, ms = s.maps[MAP_SURFACE]; b, o = keys[key]
        return tuple(u32(s.p.bdata[b], o + ms[m][0] + 12) for m in (M_FABRICS, M_PROFILES))


def hsv(x):
    r, g, b = (round(q * 255) for q in colorsys.hsv_to_rgb((x & 255) / 255, (x >> 8 & 255) / 255, (x >> 16 & 255) / 255))
    return 0xFF000000 | b << 16 | g << 8 | r


class Prints:
    def __init__(s, path):
        p = s.p = Psin(open(path, 'rb').read())
        rb, ro = p.ref(p.root_ref); s.at = {}
        n, r = u32(p.bdata[rb], ro + 8), p.ref(u64(p.bdata[rb], ro + 16))
        for i in range(n):
            o = r[1] + i * 0xE0
            s.at[u32(p.bdata[r[0]], o + 4)] = (r[0], o)

    def layers(s, names, wear=False):
        """[(texture, (ink, ink, ink), share of the garment's sheet it covers)]; wear overlays (dirt, cracks: flags 0x10, 0x04) left out"""
        out = []
        for nm in names:
            if nm not in s.at: continue
            b, o = s.at[nm]; d = s.p.bdata[b]; n, r = u32(d, o + 0xA0), s.p.ref(u64(d, o + 0xA8))
            for j in range(n if r else 0):
                l, q = s.p.bdata[r[0]], r[1] + 0x140 * j
                if not u64(l, q + 8) or (not wear and u32(l, q + 0xD0) & 0x14): continue
                a, b_, c, e = (struct.unpack_from('<f', l, q + 4 * k)[0] for k in (56, 57, 60, 61)); det = abs(a * e - b_ * c)
                out.append((u64(l, q + 8), tuple(hsv(x) if x >> 24 else 0 for x in (u32(l, q + k) for k in (0x44, 0x48, 0x4C))), 1 / det if det > 1e-6 else 0))
        return out

    def layer(s, names, first=False):
        """(texture, inks) of the print to show, or None: the first layer that is a print of its own, not the whole sheet (first: the first of all)"""
        l = s.layers(names, wear=first)
        if not l: return None
        return (l[0] if first else next((x for x in l if x[2] < .9), l[0]))[:2]


STEPS = ('prints', 'patterns', 'same', 'shoes', 'lens', 'worn', 'palette', 'texture', 'outfits', 'tintflag')
SHOES, GLASSES = 0xD7C6BADD, (0xD49A5421, 0xAA762282)
HALF, THIRDS = 0x809DD704E3B79A8A, 0x556D13B5E3F033D9      # the game's masks for two and three upright stripes
SHINE = 0xD8F6B9251786ECAF                                  # brushed metal: on 75 of the game's jewellery tiles
TRUE_COLOUR = 0xFCEF23E3                                    # palette of a piece that is not tinted
rgb = lambda x: (x & 255, x >> 8 & 255, x >> 16 & 255)
bgr = lambda c: 0xFF000000 | round(c[2]) << 16 | round(c[1]) << 8 | round(c[0])
apart = lambda a, b: max(abs(x - y) for x, y in zip(rgb(a), rgb(b)))
def middle(l): l = sorted(l); return (l[(len(l) - 1) // 2] + l[len(l) // 2]) / 2
def median(cs): return bgr([middle(v) for v in zip(*(rgb(c) for c in cs))])


class Recipe:
    """steps: which of STEPS are on (none = the rule of the 22-tile trial). tiles {id: (colour, layer or None)}: the GAME's own tiles, to
    learn from. colours {id: colour}: average of the own texture. rows {(palette, tint): colour}. absent: textures in no store."""
    def __init__(s, presets, prints, kits, tiles=None, colours=None, rows=None, absent=(), masks=(), steps=STEPS):
        s.presets, s.prints, s.kits = Presets(presets), Prints(prints), Kits(kits) if isinstance(kits, list) else kits
        s.steps, s.game, s.colours, s.rows, s.absent = set(steps), tiles or {}, colours or {}, rows or {}, set(absent)
        s.by_preset, s.by_print, s.by_model, s.by_lens, s.by_tints, s.memo, s.by_pattern, s.masks = {}, {}, {}, {}, {}, {}, {}, set(masks)
        for i, (col, lay) in s.game.items():
            k, l = s.kits.get(i), s.kits.look(i)
            if k is None: continue
            if not s.presets.has(k[0]):
                t = s.tints(i)
                if t: s.by_tints.setdefault(t, []).append(i)
                continue
            if lay is None: continue
            s.by_preset.setdefault(k[0], []).append(i)
            t = s.pattern(s.presets.material(k[0]))
            if t and u64(lay, 0) == t: s.by_pattern.setdefault(t, []).append((i, not u32(lay, 68) & F_PATTERN))
            p = s.prints.layer(k[1])
            if p: s.by_print.setdefault(p[0], []).append(i)
            if l[1] == SHOES: s.by_model.setdefault(l[0] or i, []).append(i)
            if l[1] in GLASSES and s.second(i) is not None: s.by_lens.setdefault(s.presets.lens(k[0]), []).append(i)

    def pattern(s, m): return m.get((P_PATTERN, 255), 0)

    def is_mask(s, i, t, m):
        """is the pattern a mask (tinted) or a picture in true colour: as in the game's tiles with it; else the list of masks; else by its tints"""
        if 'tintflag' in s.steps: return m.get((P_PTINT, 0), 0) >> 24 == 255      # the first tint is switched on: right on 284 of the game's 285 pattern tiles
        o = [q for x, q in s.by_pattern.get(t, ()) if x != i]
        if o: return 2 * sum(o) > len(o)
        return t in s.masks if s.masks else (P_PTINT, 0) in m and (P_PTINT, 1) in m

    def second(s, i):
        """right half of a game tile with two colours, as shown, or None"""
        col, lay = s.game[i]
        for j in range(4):
            if u64(lay, 8 * j) == HALF:
                a = lay[43 + 4 * j] / 255
                return bgr([x * a + y * (1 - a) for x, y in zip(rgb(u32(lay, 40 + 4 * j)), rgb(col))]) if a > .05 else None

    def tints(s, i):
        """(palette, tints) of a piece without a garment preset"""
        l = s.kits.look(i); t = s.kits.look(l[0]) if l and not l[2] else None
        if l is None: return None
        if l[2]: return l[2], l[3]
        return (t[2], t[3] if l[3] == (255, 255, 255) else l[3]) if t and t[2] else None

    def sources(s, key):
        """{(channel, name, index): colour} every base and tint colour of a garment preset"""
        if key not in s.memo:
            s.memo[key] = {(c, n, j): v | 0xFF000000 for c in range(8) for (n, j), v in s.presets.material(key, c).items() if n in (P_BASE, P_TINT)}
        return s.memo[key]

    def channel(s, i, key, model):
        """the colour the game takes for shoes of the same model, when at least 2 and half of them agree; else the base of channel 0"""
        o = [x for x in s.by_model.get(model, ()) if x != i]; n = {}
        for x in o:
            for q, v in s.sources(s.kits.get(x)[0]).items():
                if apart(v, s.game[x][0]) <= 6: n[q] = n.get(q, 0) + 1
        mine = s.sources(key); q = max((q for q in n if q in mine), key=lambda q: (n[q], q == (0, P_BASE, 0)), default=None)
        return q if q and n[q] >= 2 and 2 * n[q] >= len(o) else (0, P_BASE, 0)

    def print_of(s, i, names):
        """(texture, inks, sister or None)"""
        p = s.prints.layer(names, first='prints' not in s.steps)
        if p is None or 'prints' not in s.steps: return p and p + (None,)
        o = [x for x in s.by_print.get(p[0], ()) if x != i]
        if not o: return p + (None,)
        n = {}
        for x in o: n.setdefault(u64(s.game[x][1], 32), []).append(x)
        t = max(n, key=lambda t: len(n[t])); x = n[t][0]
        if t == 0: return None if len(n[t]) > 1 else p + (None,)
        if t == p[0]: return p + (x,)
        ink = tuple(u32(s.game[x][1], 56 + 4 * k) for k in range(3))          # the game made a picture of its own for this print's tile
        return t, tuple((m or g) if g else 0 for m, g in zip(p[1], ink)), x

    def tile(s, i, deep=0):
        """(colour, 88-byte layer record or None) or, when the piece's data does not give a tile, the reason as text; s.how = the way it was found"""
        s.how = 'rule'
        k = s.kits.get(i)
        if k is None: return 'no kit record'
        l = s.kits.look(i)
        if not s.presets.has(k[0]): return s.bare(i, k, l, deep)
        m = s.presets.material(k[0]); colour = None; scales = (1.0, 1.0, 1.0); flags = None
        if 'same' in s.steps:
            o = [x for x in s.by_preset.get(k[0], ()) if x != i]
            if o:
                x = min(o, key=lambda x: s.kits.look(x)[1] != l[1]); colour, g = s.game[x]; s.how = 'same preset as a game piece'
                tex, tint, flags = [u64(g, 8 * j) for j in range(4)], [u32(g, 40 + 4 * j) for j in range(4)], u32(g, 68) & 0x3F
        if colour is None:
            q = s.channel(i, k[0], l[0] or i) if 'shoes' in s.steps and l[1] == SHOES else (0, P_BASE, 0)
            if q != (0, P_BASE, 0): m = s.presets.material(k[0], q[0]); s.how = 'shoes: channel of the sisters'
            if (q[1], q[2]) not in m: return 'no base colour'
            colour = 0xFF000000 | m[q[1], q[2]] & 0xFFFFFF
            tex = [m.get((P_TEX, j), 0) for j in range(4)]
            tint = [(m.get((P_TINT, j), 0) & 0xFFFFFF) | round(max(0.0, min(1.0, m.get((P_STRENGTH, j), 1.0))) * 255) << 24 if tex[j] else 0
                    for j in range(4)]
            t = s.pattern(m) if 'patterns' in s.steps else 0
            if t and t not in s.absent:
                mask = s.is_mask(i, t, m); tex, flags = [t, 0, 0, 0], F_MASK if mask else F_PATTERN
                tint = [0xFF000000 | m[P_PTINT, j] & 0xFFFFFF if mask and (P_PTINT, j) in m and ('tintflag' not in s.steps or m[P_PTINT, j] >> 24) else 0 for j in range(3)] + [0]
                s.how = 'pattern as a mask' if mask else 'pattern in true colour'
            if 'lens' in s.steps and l[1] in GLASSES:
                o = [s.second(x) for x in s.by_lens.get(s.presets.lens(k[0]), ()) if x != i]
                if o:
                    j = next((j for j in range(4) if not tex[j] and not tint[j]), 3); tex[j], tint[j] = HALF, median(o); s.how = 'glasses: lens of a game piece'
        for j in range(4):
            if tex[j] in s.absent: tex[j] = tint[j] = 0
        pr = s.print_of(i, k[1])
        if pr and pr[0] in s.absent: pr = None
        return s.record(colour, tex, tint, pr, flags)

    def coloured(s, i, form, c):
        """a tile in given colours, in the game's own forms: one; shine = plain metal; half = left, right; face = outer, middle, outer (its watches); three"""
        assert len(c) == {'one': 1, 'shine': 1, 'half': 2, 'face': 2, 'three': 3}[form], (i, form, c)
        k = s.kits.get(i); pr = s.print_of(i, k[1]) if k and form == 'one' else None
        tex = {'one': 0, 'shine': SHINE, 'half': HALF}.get(form, THIRDS)          # THIRDS: tint 0 = the middle, tint 1 = the right stripe
        tint = [0x73000000] if form == 'shine' else list(c[1:])
        s.how = 'colours of its own: ' + form
        return s.record(c[0], [tex, 0, 0, 0], tint + [0] * (4 - len(tint)), None if pr and pr[0] in s.absent else pr, 0)

    def pictured(s, i, colour, tex, inks, kind):
        """a picture of the game's own files on a ground; tattoo = with the flags and scales of the game's tattoo tiles"""
        assert tex not in s.absent and kind in ('print', 'tattoo') and len(inks) <= 3, (i, tex, kind)
        c, l = s.record(colour, [0] * 4, [0] * 4, (tex, tuple(inks) + (0,) * (3 - len(inks)), None)); s.how = 'picture of its own: ' + kind
        if kind == 'tattoo': l = l[:68] + struct.pack('<II3f', struct.unpack_from('<I', l, 68)[0] | 0x900, 0, 1.0, 0.9, 1.1)
        return c, l

    def record(s, colour, tex, tint, pr, flags=None):
        inks = pr[1] if pr else (0, 0, 0)
        if not any(tex) and not pr: return colour, None
        if flags is None: flags = F_FABRIC if any(t and t not in (HALF, THIRDS) for t in tex) else 0
        flags = flags | (F_PRINT if pr else 0) | (F_TRUE if pr and not any(inks) else 0)
        scales = struct.unpack_from('<3f', s.game[pr[2]][1], 76) if pr and pr[2] is not None else (1.0, 1.0, 1.0)
        return colour, struct.pack('<5Q4I3III3f', *tex, pr[0] if pr else 0, *tint, *inks, flags, 0, *scales)

    def bare(s, i, k, l, deep):
        """a piece without a garment preset: a copy worn another way, or coloured by palette and tints, or by its own texture"""
        t = s.kits.get(l[0])
        if 'worn' in s.steps and not k[0] and t and s.presets.has(t[0]) and not deep:
            r = s.game.get(l[0]) or s.tile(l[0], 1); s.how = 'worn another way: tile of the piece itself'
            return r
        c = None; p = s.tints(i)
        if 'palette' in s.steps and p and p[0] != TRUE_COLOUR:
            o = [x for x in s.by_tints.get(p, ()) if x != i]
            if o: c = median([s.game[x][0] for x in o]); s.how = 'palette: same tints as a game piece'
            elif len(set(p[1])) == 1 and (p[0], p[1][0]) in s.rows: c = s.rows[p[0], p[1][0]]; s.how = 'palette: known row'
        if c is None and 'texture' in s.steps and p and i in s.colours: c = s.colours[i]; s.how = 'own texture in true colour' if p[0] == TRUE_COLOUR else 'colour given for its palette and tints'
        if c is None: return 'no garment preset'
        pr = s.print_of(i, k[1])
        return s.record(c, [0] * 4, [0] * 4, None if pr and pr[0] in s.absent else pr)

    ORDER = {0xB82D0DBA: 0, 0x1D4C528A: 3, 0x917311A8: 3, 0xA0E3AB7F: 3, 0x4E347DC1: 4, 0xD49A5421: 7, 0xAA762282: 7, 0x9925C067: 6}   # jacket, tops (1), bottoms, tights
    NOT_SHOWN = (SHOES, 0x777EC6EF, 0x7B420F92)               # shoes, boots, socks

    def outfit(s, items, tile_of):
        """upright stripes like the game's outfit tiles: one colour a garment (jacket, top, bottom), at most three; None = no colour known"""
        g = []
        for x in items:
            l, t = s.kits.look(x), tile_of(x)
            if l and t: g.append((s.ORDER.get(l[1], 1 if l[1] in s.TOPS else 5), len(g), l[1] in s.NOT_SHOWN, t[0]))
        q = sorted(x for x in g if not x[2] and x[0] < 5) or sorted(x for x in g if not x[2]) or sorted(g)
        c = [x[3] | 0xFF000000 for x in q[:3]]
        if not c: return None
        if len(c) == 1: return c[0], None
        # the right half of HALF is white (all channels), THIRDS has red and green: with two colours both tints are the second one, so either reading is right
        return c[0], struct.pack('<5Q4I3III3f', HALF if len(c) == 2 else THIRDS, 0, 0, 0, 0, c[1], c[-1], 0, 0, 0, 0, 0, 0, 0, 1.0, 1.0, 1.0)
    TOPS = (0xB7174333, 0x3F50F104, 0x1B3E549C, 0x70D4BE6A, 0x690FFEE0, 0xA997270C, 0x96B79275, 0xE067789F, 0xAC82AD6B)


def show(colour, lay):
    """a tile as text"""
    c = lambda x: '#%02X%02X%02X' % (x & 255, x >> 8 & 255, x >> 16 & 255)
    if lay is None: return f'base {c(colour)}, nothing else'
    t = [f'{u64(lay, 8 * i):016x} {c(u32(lay, 40 + 4 * i))} {round((lay[43 + 4 * i]) / 2.55)}%' for i in range(4) if u64(lay, 8 * i)]
    ink = [c(u32(lay, 56 + 4 * i)) for i in range(3) if u32(lay, 56 + 4 * i)]
    return (f'base {c(colour)}; fabric {", ".join(t) or "none"}; print ' + (f'{u64(lay, 32):016x} ' + ('inks ' + ' '.join(ink) if ink else 'true colour')
            if u64(lay, 32) else 'none') + f'; flags {u32(lay, 68):#x}; scales {" ".join("%g" % x for x in struct.unpack_from("<3f", lay, 76))}')
