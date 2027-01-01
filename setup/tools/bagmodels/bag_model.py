"""Leonida Outfitters: lets the bags of the game sit on the body. Changes the player's own copy of a model (.zdd, decoded: the
virtual block, then the physical one). Standard library only; holds only our numbers, nothing of the game. Length of the file and
place of every block stay the same. A file with another hash than ours was made for is refused (Unknown); the caller then
leaves the bags as they are.

What it does to a point, by its height h and its depth d behind the body's middle (metres):
  bag       (behind the back; only the models that hung on the hips) stiff on Spine5, where the game hangs its backpack prop
  shoulder  (strap over the shoulder) moves like the skin under it: the weights of the nearest points of the player's bare body, and
            is lifted, thickness kept, until its underside is LIFT above that skin
  back      (strap on the shoulder blades, only where asked for) the same: the blades slide under a strap that hangs on the spine
  garment   (shoulder holster) hangs on bones only some tops bring along; each is swapped for the skin's bones at the place where it sits
  rest      keeps its bones; in those models the share of hip, thigh and lowest spine goes to Spine3
  between them smooth changes, so nothing tears.
  chest     (woman, models marked `chest`) over the breast it takes a share of the breast bones, as the game's own far level and its vests
            have it: a bigger chest (body sliders of other mods) then pushes the piece out instead of coming through
Skin bones a model does not list take the places that became free in its list; what finds no place goes to the parent bone.
Layout of the file: vicerpf docs/FORMAT.md "Models" (MIT)."""
import hashlib, math, struct

SYS, GFX = 0x50000000, 0x60000000
class Unknown(Exception): pass

def joaat(s):
    h = 0
    for c in s.lower().encode(): h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; return (h + (h << 15)) & 0xFFFFFFFF

BACK = [joaat(x) for x in ('SKEL_Spine5', 'BM_Spine5')]         # the first one the model lists
MIDDLE = [joaat(x) for x in ('SKEL_Spine3', 'BM_Spine3')]
LOW = {joaat(x) for x in ('SKEL_Pelvis', 'SKEL_L_Thigh', 'SKEL_R_Thigh', 'SKEL_Spine0', 'BM_pelvis', 'BM_pelvisRear', 'BM_L_Thigh', 'BM_R_Thigh',
                          'MH_L_Butt', 'MH_R_Butt', 'MH_L_HipSide', 'MH_R_HipSide', 'BM_Stomach_low', 'BM_Spine0')}
UP = {}      # bone -> where its share goes when the list has no place for it
for a, b in [(f'{p}{s}{q}', r.replace('#', s)) for s in 'LR' for p, q, r in (
        ('BM_', '_Trapezius', 'BM_#_Clavicle'), ('BM_', '_Scapula', 'BM_#_Clavicle'), ('SKEL_', '_Scapula', 'BM_#_Clavicle'), ('BM_', '_DeltoidMid', 'BM_#_Clavicle'),
        ('BM_', '_DeltoidFront', 'BM_#_Clavicle'), ('BM_', '_DeltoidRear', 'BM_#_Clavicle'), ('BM_', '_Deltoid', 'BM_#_Clavicle'), ('BM_', '_Trap', 'BM_#_Clavicle'),
        ('MH_', '_TrapeziusLo', 'BM_#_Clavicle'), ('MH_', '_Collarbone', 'BM_#_Clavicle'), ('SKEL_', '_Collarbone', 'BM_#_Clavicle'), ('BM_', '_Pectoralis', 'BM_#_Clavicle'),
        ('BM_', '_PectoralisLo', 'BM_#_Clavicle'), ('MH_', '_Pec', 'BM_#_Clavicle'), ('MH_', '_PecUpper', 'BM_#_Clavicle'), ('MH_', '_ArmPit', 'BM_#_Clavicle'),
        ('RB_', '_Shoulder01', 'SKEL_#_UpperArm'), ('RB_', '_Shoulder02', 'SKEL_#_UpperArm'), ('RB_', '_Shoulder03', 'SKEL_#_UpperArm'), ('SKEL_', '_UpperArm', 'BM_#_Clavicle'),
        ('BM_', '_NeckBack1', 'BM_Neck1'), ('BM_', '_Clavicle', 'SKEL_#_Clavicle'), ('SKEL_', '_Clavicle', 'BM_#_Clavicle'))] + [
        ('BM_Neck1', 'SKEL_Neck1'), ('SKEL_Neck1', 'BM_Neck0'), ('BM_Neck0', 'SKEL_Neck0'), ('SKEL_Neck0', 'BM_Spine5'), ('BM_RearSpine5', 'BM_Spine5'),
        ('SKEL_Spine6', 'BM_Spine5'), ('MH_TrapRearUpper', 'BM_Spine5'), ('MH_RibUpper', 'BM_Spine5'), ('BM_Spine5', 'SKEL_Spine5'), ('SKEL_Spine5', 'BM_Spine5'),
        ('BM_RearSpine4', 'BM_Spine4'), ('BM_Spine4', 'SKEL_Spine4'), ('SKEL_Spine0', 'SKEL_Spine1'), ('SKEL_Spine1', 'SKEL_Spine2'), ('SKEL_Spine2', 'SKEL_Spine3')]: UP[joaat(a)] = joaat(b)

ARM = {}     # a strap never follows the arm or a breast that swings by itself: bone of the skin -> bone taken for it
for s in 'LR':
    for a in ('BM_#_UpperArm', 'MH_#_HumerusHead', 'RB_#_Shoulder01', 'RB_#_Shoulder02', 'RB_#_Shoulder03', 'SKEL_#_UpperArm'): ARM[joaat(a.replace('#', s))] = joaat(f'BM_{s}_Clavicle')
    for a in ('Full', 'Mid'): ARM[joaat(f'SEC_{s}_{a}_Breast')] = joaat(f'BM_{s}_Pectoralis')
TWIN = [(joaat(a), joaat(b)) for a, b in (('BM_Spine5', 'SKEL_Spine5'), ('BM_RearSpine5', 'SKEL_Spine5'), ('SKEL_L_Clavicle', 'BM_L_Clavicle'), ('SKEL_R_Clavicle', 'BM_R_Clavicle'))]

BREAST = {joaat(x.replace('#', s)): (joaat(f'SEC_{s}_Full_Breast'), joaat(f'SEC_{s}_Mid_Breast'))[x == 'SEC_#_Mid_Breast'] for s in 'LR'
          for x in ('BM_#_Breast', 'SEC_#_Full_Breast', 'SEC_#_Mid_Breast', 'BM_#_Bot_Breast', 'BM_#_Top_Breast')}      # bone of the skin -> the one taken for it
BREAST_ROOT = [joaat(f'BM_{s}_Breast') for s in 'LR']      # stays behind when only the bones after it grow
BLUR, STEP, GAIN = .035, .01, 2.      # how far the share spreads over the skin, grid it is worked out on, and how much of it is taken (never more than all)
CHEST = {h: 2 for h in BREAST.values()} | {joaat(x.replace('#', s)): 2 for s in 'LR' for x in ('BM_#_Trapezius', 'BM_#_Clavicle')} | {joaat(f'{p}_Spine{k}'): 1 if k == 2 else 2 for k in (2, 3, 4, 5) for p in ('SKEL', 'BM')}
#       the places a chest piece needs most; the higher ones go last when the list is full

KEEP = {joaat(x.replace('#', s)) for s in 'LR' for x in ('BM_#_Trapezius', 'BM_#_Clavicle', 'SKEL_#_UpperArm')}      # go last when the list is full; the arm: the game lets the strap give way to it

class Body: pass
MAN, WOMAN = Body(), Body()
# height up to which the first pair counts, height from which the second does; (d where the bag begins to count, d where it is all bag)
MAN.cut, WOMAN.cut = (.45, .50, (.05, .09), (.10, .15)), (.35, .40, (.015, .05), (.05, .10))
MAN.shoulder, WOMAN.shoulder = (.41, .48), (.31, .38)      # strap: height where the skin begins to count, where it counts alone
MAN.chest, WOMAN.chest = (.29, .34), (.19, .24)            # the two-strap packs: height from which a strap that is in the skin is lifted (weights stay)
MAN.box, WOMAN.box = (.26, .14), (.16, .14)                # skin that is looked at: above this height, not deeper than this
BLADE = (.17, .24), (.0, .03), (.016, .034), (.14, .165)   # strap on the back: height, depth, distance from the skin, distance from the middle
LIFT, SPREAD = .009, (.015, .045)      # wanted height over the skin; a lift is felt in full up to the first distance, no more from the second

def ramp(x, a, b): x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def share(cut, h, d):
    a, b, low, top = cut; t = min(max((h - a) / (b - a), 0), 1); return ramp(d, *(low[k] + (top[k] - low[k]) * t for k in (0, 1)))
def whole(w, total):
    """shares -> whole numbers with that sum (largest remainders)"""
    q = [int(x * total) for x in w]
    for i in sorted(range(len(w)), key=lambda i: q[i] - w[i] * total)[:total - sum(q)]: q[i] += 1
    return q

class Part:
    """one level of a model: its points, weights and list of bones"""
    def __init__(s, d, virt):
        u32 = lambda o: struct.unpack_from('<I', d, o)[0]; s.d = d
        s.pairs = [(s.slot[a], s.slot[b]) for a, b in ((20, 16), (21, 17)) if a in s.slot]
        if any(j[1:] != (4, 0x1E) or w[1:] != (4, 0x1C) for j, w in s.pairs): raise Unknown('the form of the weights')
        if s.slot[0][1:] != (8, 0x10): raise Unknown('the form of the points')
        s.lo, s.scale = struct.unpack_from('<3f', d, s.vd + 0x60), struct.unpack_from('<3f', d, s.vd + 0x70)
        s.order = {0: (2, 1, 0), 1: (2, 0, 1), 2: (0, 1, 2)}[u32(s.vd + 0x6C)]; o = s.slot[0][0]; s.pos = []
        for (w,) in struct.iter_unpack('<Q', d[o:o + 8 * s.n]):
            p = [0.] * 3
            for k, x in enumerate((w >> 8 & 0xFFFFFF, (w >> 32 & 0xFFFF) << 8 | w & 255, w >> 48)): p[s.order[k]] = x * s.scale[k] + s.lo[k]
            s.pos.append(tuple(p))
        s.weights, s.sums = [], []
        for i in range(s.n):
            w = {}
            for a, b in s.pairs:
                for k in range(4):
                    x = d[b[0] + 4 * i + k]
                    if x: h = s.bones[d[a[0] + 4 * i + k]]; w[h] = w.get(h, 0) + x
            t = sum(w.values()); s.sums.append(t); s.weights.append({h: x / t for h, x in w.items()})
    def normal(s, i):
        w = struct.unpack_from('<I', s.d, s.slot[4][0] + 4 * i)[0]; m, k = (1023, 10) if w >> 31 else (255, 8)
        x, y = (w & m) / m * 2 - 1, (w >> k & m) / m * 2 - 1; z = 1 - abs(x) - abs(y); f = max(-z, 0); x -= math.copysign(f, x); y -= math.copysign(f, y)
        t = math.sqrt(x * x + y * y + z * z) or 1; return x / t, y / t, z / t
    def put_weights(s, d, new, keep={h: 1 for h in KEEP}):
        """new: one {bone: share} a point. Fits the bones into the list as long as it is, writes list, numbers and weights"""
        size = len(s.bones); places = 4 * len(s.pairs); new = [dict(w) for w in new]
        used = {h for w in new for h in w}      # two bones of one place count as one, that leaves room for the trapezius
        for a, b in TWIN:
            if len(used) > size and a in used and b in (s.bones if b == BACK[0] else used):
                for w in new:
                    if a in w: w[b] = w.get(b, 0) + w.pop(a)
        while True:
            use = {}
            for w in new:
                for h, x in w.items(): use[h] = use.get(h, 0) + x
            if len(use) <= size: break
            low = min(use, key=lambda h: (keep.get(h, 0), use[h], h)); to = UP.get(low); seen = {low}
            while to is not None and to not in use and to not in seen: seen.add(to); to = UP.get(to)
            for w in new:
                x = w.pop(low, 0)
                if not x: continue
                if to in use and to != low: w[to] = w.get(to, 0) + x
                elif w: t = sum(w.values()); w.update({h: y * (t + x) / t for h, y in w.items()})
                else: raise Unknown('a point without a bone')
        lst = sorted(list(use) + [h for h in s.bones if h not in use][:size - len(use)])
        if len(lst) != size or len(set(lst)) != size: raise Unknown('the list of bones')
        num = {h: i for i, h in enumerate(lst)}; struct.pack_into('<%dI' % size, d, s.list, *lst)
        for i, w in enumerate(new):
            top = sorted(w.items(), key=lambda x: (-x[1], x[0]))[:places]; t = sum(x for _, x in top)
            q = [(num[h], x) for (h, _), x in zip(top, whole([x / t for _, x in top], s.sums[i])) if x]; q += [(0, 0)] * (places - len(q))
            for k, (a, b) in enumerate(s.pairs):
                d[a[0] + 4 * i:a[0] + 4 * i + 4] = bytes(x for x, _ in q[4 * k:4 * k + 4]); d[b[0] + 4 * i:b[0] + 4 * i + 4] = bytes(x for _, x in q[4 * k:4 * k + 4])
    def put_places(s, d, new, virt):
        """the moved points, the boxes and balls round them; everything else stays"""
        bits = (24, 24, 16); f3 = lambda o: struct.unpack_from('<3f', s.d, o)
        # the step of the grid stays; the grid grows only where a point left it, so the others keep their place (1 step = under 0.02 mm)
        lo, sc = list(s.lo), list(s.scale)
        for k in range(3):
            q = [p[s.order[k]] for p in new]; a, b = min(min(q), lo[k]), max(max(q), lo[k] + sc[k] * ((1 << bits[k]) - 1))
            if a < lo[k] or b > lo[k] + sc[k] * ((1 << bits[k]) - 1): lo[k] = a - 1e-5; sc[k] = (b - a + 2e-5) / ((1 << bits[k]) - 1)
        struct.pack_into('<3f', d, s.vd + 0x60, *lo); struct.pack_into('<3f', d, s.vd + 0x70, *sc); lo, sc = struct.unpack_from('<3f', d, s.vd + 0x60), struct.unpack_from('<3f', d, s.vd + 0x70)
        for i, p in enumerate(new):
            a, b, c = (min(max(round((p[s.order[k]] - lo[k]) / sc[k]), 0), (1 << bits[k]) - 1) for k in range(3))
            struct.pack_into('<Q', d, s.slot[0][0] + 8 * i, a << 8 | b & 255 | b >> 8 << 32 | c << 48)
        grow = [(min(p[k] for p in new) - min(p[k] for p in s.pos), max(p[k] for p in new) - max(p[k] for p in s.pos)) for k in range(3)]
        for o, one in ((s.box, 0), (s.dr + 0x30, 1)):      # a model's box, the whole drawable's: {low, high}; they only ever grow
            for k in range(3):
                a, b = struct.unpack_from('<f', d, o + 4 * k)[0], struct.unpack_from('<f', d, o + 16 + 4 * k)[0]
                struct.pack_into('<f', d, o + 4 * k, a + min(grow[k][0], 0)); struct.pack_into('<f', d, o + 16 + 4 * k, b + max(grow[k][1], 0))
        # clusters of triangles: a ball each
        md = s.md; nc, nt, nr = struct.unpack_from('<H', d, md)[0], *struct.unpack_from('<2I', d, md + 4); h = md + 12; t = h + 16 * nc; r = t + 4 * nt
        wide = 12 + 16 * nc + 4 * nt + 2 * nr > s.mdlen; ref = lambda i: struct.unpack_from('<I', d, r + 4 * i)[0] if wide else struct.unpack_from('<H', d, r + 2 * i)[0]
        first = []; last = up = 0
        for c in range(nc): v = struct.unpack_from('<H', d, h + 16 * c + 4)[0]; up += 65536 * (v < last); last = v; first.append(up + v)
        first.append(nr)
        for c in range(nc):
            i = [ref(k) for k in range(first[c], first[c + 1])]
            if all(new[k] == s.pos[k] for k in i): continue
            q = [new[k] for k in i]; mid = [math.floor((min(p[k] for p in q) + max(p[k] for p in q)) * 8) for k in range(3)]
            rad = max(math.dist(p, [(m + .5) / 16 for m in mid]) for p in q) * 1.002 + 1e-4; hf = struct.unpack('<H', struct.pack('<e', rad))[0]; hf += struct.unpack('<e', struct.pack('<H', hf))[0] < rad
            x, y, z = (m + 2048 for m in mid); struct.pack_into('<H', d, h + 16 * c + 2, hf); struct.pack_into('<IH', d, h + 16 * c + 8, x | y << 12, z)

def parts(d, virt):
    u16, u32 = (lambda o: struct.unpack_from('<H', d, o)[0]), (lambda o: struct.unpack_from('<I', d, o)[0])
    def at(o):
        q = struct.unpack_from('<Q', d, o)[0]; return q - SYS if SYS <= q < GFX else q - GFX + virt if q >= GFX else None
    for i in range(u16(0x38)):
        dr = at(at(0x30) + 8 * i)
        for lod in range(4):
            l = at(dr + 0x50 + 8 * lod)
            for mi in range(u16(l + 8) if l else 0):
                m = at(at(l) + 8 * mi)
                if d[m + 0x31] & 0x34 != 4: raise Unknown('no list of bones')
                if u16(m + 0x36) != 1: raise Unknown('a model of several parts')
                g = at(at(m + 8)); vb = at(g + 8); f = at(vb + 0x40); ml = at(at(g + 0x40)); s = Part.__new__(Part)
                s.dr, s.box, s.list, s.vd, s.n, s.md, s.mdlen = dr, at(m + 0x18), at(m + 0x28), at(vb + 0x18), u32(f + 0x138) >> 10, at(ml + 0x18), u32(ml + 8) * (u16(ml + 0xC) & 0xFFF)
                s.bones = [u32(s.list + 4 * k) for k in range(u16(m + 0x14))]; s.slot = {k: (s.vd + u32(f + 4 * k), d[f + 0xD0 + k], d[f + 0x104 + k]) for k in range(52) if d[f + 0xD0 + k]}
                s.__init__(d, virt); yield s

class Skin:
    """the bare body round the shoulders: places, normals, weights"""
    def __init__(s, src, virt, body):
        g = next(parts(src, virt)); z, deep = body.box; s.grid, s.c = {}, .02; s.v = []
        for i, p in enumerate(g.pos):
            if p[2] > z and p[1] < deep and abs(p[0]) < .24:
                s.grid.setdefault(s.cell(p), []).append(len(s.v)); s.v.append((p, g.normal(i), g.weights[i]))
        if len(s.v) < 200: raise Unknown('the bare body')
    def cell(s, p): return tuple(math.floor(x / s.c) for x in p)
    def near(s, p, n=8):
        """the n nearest skin points -> [(distance², index)]"""
        c = s.cell(p); out = []; r = 0
        while r < 9:
            for x in range(-r, r + 1):
                for y in range(-r, r + 1):
                    for z in range(-r, r + 1):
                        if max(abs(x), abs(y), abs(z)) == r:
                            for i in s.grid.get((c[0] + x, c[1] + y, c[2] + z), ()): out.append((sum((a - b) ** 2 for a, b in zip(p, s.v[i][0])), i))
            r += 1
            if len(out) >= n:
                out.sort()
                if out[n - 1][0] <= (r * s.c - s.c) ** 2: break
        out.sort(); return out[:n]
    def under(s, p):
        """-> (height over the skin, its normal, its weights), smooth over the nearest points"""
        q = s.near(p)
        if not q: return 1., (0, 0, 1), {}
        k = [1 / (e + 2.5e-5) for e, _ in q]; t = sum(k); h = 0; n = [0.] * 3; w = {}
        for (e, i), a in zip(q, k):
            v, m, b = s.v[i]; a /= t; h += a * sum((p[j] - v[j]) * m[j] for j in range(3))
            for j in range(3): n[j] += a * m[j]
            for x, y in b.items(): x = ARM.get(x, x); w[x] = w.get(x, 0) + a * y
        l = math.sqrt(sum(x * x for x in n)) or 1; return h, tuple(x / l for x in n), w
    def breast(s, p):
        """-> {breast bone: share} at a place: the shares of the skin round it, spread a little, so that a stiff piece moves as one"""
        c = [x / STEP for x in p]; f = [math.floor(x) for x in c]; o = {}
        for k in range(8):
            q = tuple(f[j] + (k >> j & 1) for j in range(3)); a = 1.
            for j in range(3): a *= (c[j] - f[j]) if k >> j & 1 else 1 - (c[j] - f[j])
            if a <= 0: continue
            for h, x in s.node(q).items(): o[h] = o.get(h, 0) + a * x
        return o
    def node(s, q):
        if not hasattr(s, 'nodes'): s.nodes, s.front = {}, [(p, {}) for p, n, w in s.v if p[1] < .02 and abs(p[0]) < .2]; s.fill()
        if q not in s.nodes:
            p = [x * STEP for x in q]; e = [(p[0] - v[0]) ** 2 + (p[1] - v[1]) ** 2 + (p[2] - v[2]) ** 2 for v, _ in s.front]; m = min(e); o = {}; t = 0
            for x, (_, b) in zip(e, s.front):
                x = (x - m) / (2 * BLUR * BLUR)
                if x > 12: continue
                a = math.exp(-x); t += a
                for h, y in b.items(): o[h] = o.get(h, 0) + a * y
            g = min(GAIN, t / max(sum(o.values()), 1e-9)) / t; s.nodes[q] = {h: x * g for h, x in o.items()}
        return s.nodes[q]
    def fill(s):
        at = {p: w for p, _, w in s.v}
        for p, b in s.front:
            for h, x in at[p].items():
                if h in BREAST: b[BREAST[h]] = b.get(BREAST[h], 0) + x

def rebuild(src, virt, body, stiff, skin, sha=None, chest=False, blades=False, garment=None):
    """-> the new file. body MAN / WOMAN; stiff: the bag goes on Spine5 and nothing on the hips; skin: Skin of the bare body;
    chest: levels without breast bones of their own get them; blades: the back straps move like the skin under them, all the way down (the same levels);
    garment: {garment bone: {bone of the skin: share}}, then nothing else is changed"""
    if sha and hashlib.sha256(src).hexdigest() != sha: raise Unknown('not the model this was made for')
    d = bytearray(src)
    for g in parts(src, virt):
        if garment is not None:
            if not any(h in garment for h in g.bones): continue      # the far levels hang on the body already
            new = []
            for w in g.weights:
                o = {}
                for h, x in w.items():
                    for k, y in garment.get(h, {h: 1}).items(): o[k] = o.get(k, 0) + x * y
                new.append(o)
            g.put_weights(d, new); continue
        over = chest and not any(h in BREAST and h != BREAST_ROOT[0] and h != BREAST_ROOT[1] for h in g.bones)
        if stiff:
            try: back, middle = (next(b for b in want if b in g.bones) for want in (BACK, MIDDLE))
            except StopIteration: raise Unknown('a spine bone is not in the list')
        new, place, need, on = [], list(g.pos), [], {}
        for i, p in enumerate(g.pos):
            r = share(body.cut, p[2], p[1]); w = g.weights[i]
            if stiff:
                o = {}
                for h, x in w.items(): h = middle if h in LOW else h; o[h] = o.get(h, 0) + x * (1 - r)
                if r: o[back] = o.get(back, 0) + r
                w = o
            s = ramp(p[2], *body.shoulder) * (1 - r)
            l = max(s, ramp(p[2], *body.chest) * (1 - r) * (1 - ramp(abs(p[0]), .14, .165))) if stiff else s      # not at the side: the arm swings there
            e = 0
            if blades and over and p[1] > BLADE[1][0] and p[2] > BLADE[0][0]:
                h, n, b = skin.under(p); e = ramp(p[2], *BLADE[0]) * ramp(p[1], *BLADE[1]) * (1 - ramp(h, *BLADE[2])) * (1 - ramp(abs(p[0]), *BLADE[3]))
                s, l = max(s, e), max(l, e)
            if l > 0:
                h, n, b = skin.under(p); foot = tuple(p[k] - h * n[k] for k in range(3)); on[i] = (l, n, foot)
                if h < LIFT: need.append((LIFT - h, foot))
            if s > 0:
                o = {k: x * (1 - s) for k, x in w.items()}
                for k, x in b.items(): o[k] = o.get(k, 0) + s * x
                w = o
            if over and p[1] < .05 and p[2] > .02:
                b = skin.breast(p); t = sum(b.values()); o = {k: x * (1 - t) for k, x in w.items()}
                for k, x in b.items(): o[k] = o.get(k, 0) + x
                w = o
            new.append(w)
        for i, (s, n, foot) in on.items():
            up = s * max((x * (1 - ramp(math.dist(foot, f), *SPREAD)) for x, f in need), default=0)
            if up > 1e-5: place[i] = tuple(g.pos[i][k] + up * n[k] for k in range(3))
        g.put_weights(d, new, *([CHEST] if over else []))
        if place != g.pos: g.put_places(d, place, virt)
    return bytes(d)
