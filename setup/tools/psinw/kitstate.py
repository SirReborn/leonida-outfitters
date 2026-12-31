"""kitstate.py: write wear-state lists, body masks and layers on kit assets of an add-on MetaPed kit file.

    python -I kitstate.py <our kit.zmt> <game character_kits_streamed.zmt> <out.zmt> <ops.tsv>
    python -I kitstate.py --check <in.zmt> <out.zmt> <game character_kits_streamed.zmt> <ops.tsv>
    --tag <kit tag> in front: `list` writes this tag instead of the wear-state list

ops.tsv (tab separated, no head line, '#' = comment), one op per line:
    <id> list  <state>,<state>,...          the player wear-state list (kit tag 1C65C1AA) becomes exactly this
    <id> mask  <layer>=<64 hex digits>      every wear state of the asset hides these polygon groups (256 bits) of <layer>
    <id> layer <layer>                      every wear state of the asset gets this KitLayer
    <id> states <model id>                  an asset with no wear states of its own first gets a copy of this asset's (the game's file first, then ours; from ours only together with 'model')
    <id> statetag <tag>=<value>             every wear state of the asset gets this kit tag with this one value
    <id> palette <hash>                     the asset gets this colour palette (kit field 5ECF9331)
    <id> tint <a>,<b>,<c>                   and these three tints, 0 to 255 (C4D75D79, F4FB3DEC, AB5D2A85)
    <id> preset <hash>                      the asset gets this garment preset (kit field E13EBAF8): fabric and dye of a piece whose picture is the black stand-in
    <id> picture <16 hex digits>            every wear state of the asset gets this picture (state field EAD733FC, name64)
    <id> model <drawable>,<normal>,<material>   the asset's wear states get this model, normal map and material (16 hex digits each)
    <id> statemodel <state>=<drawable>      with 'model': this one wear state of the asset's own gets another drawable (16 hex digits); several lines allowed
    <id> statemask <state>:<layer>=<64 hex digits>   as mask, but only while the asset is worn in this one wear state of its own (over what mask gives that state for the same layer); goes with picture
                                            (the asset then has states of its own); several lines allowed
    <id> settag <tag>=<value>               the asset itself gets this kit tag with this one value
    <id> style <name>=<normal>,<material>   a style of our own for the player: one more wear state <name>, a whole copy of the Base the asset has or takes from its template, with this normal map
                                            (0 = as Base) and material (16 hex digits); the player wear-state list becomes exactly <name>. Whoever asks for Base gets what he got before
    <id> shape <name>=<drawable>            one more wear state <name>, a copy of the asset's own finished Base, with what its template gives the Base (layer, asks, masks) written in, with this drawable (16 hex digits); several lines
                                            allowed; put the names on its list yourself. <name> is a name of our own, no wear state of any asset has it
    <id> shapemask <name>:<layer>=<64 hex digits>   goes with shape: what the piece hides of <layer> in that one state, in place of what the Base hides there (all zero = nothing); several lines allowed
    <id> droptag <tag>                      the asset itself loses this kit tag
    <id> also <layer>:<zone>=<layer>:<zone>   every wear state of the asset's own that hides the first polygon group (1 to 256) also hides the second one; at least one state must
    <id> ask <state>=<name>                 while the asset is worn in <state>, it asks <name> of everything else that is worn (state member 83698D93)
    <id> answer <state>:<name>=<own state>  worn in <state> and asked for <name>, the asset is shown in <own state> (state extension 07CB5E8D)
    <id> askalso <state>=<name>             as ask, but what the template asks in <state> is written into the asset first, so nothing gets lost
    <id> reply <state>:<name>=<own state>   as answer, with the template's answers written in first; <name> may be one the game's pieces ask,
                                            <own state> may stand on the template, and - means: no answer, the asset keeps its look
All other names are 8 hex digits.

Formats: record F795E8BA (0x58): states list +8 {n, n, ref}, tag map +0x28 {.., ref +8, count u16 +0x10, cap u16 +0x12}.
  tag entry 00000100 (0x18): key, pad, list {n, n, ref to u32 (4A)}; state 37E52277 (0xB8): layer +0x40, mask map +0x58
  {.., ref +8, count +0x10, cap +0x12}; mask entry 00000102 (0x24): layer, 32 bytes. Maps are sorted by key.
How: an id that is only in the game's file is first copied whole into our section 0 (kitretag.Copier, as kitretag does).
A changed map / list is written as a NEW array in new blocks; only the reference (and count) in the record / state changes,
so no existing reference moves. An asset without wear states of its own cannot take a mask / layer / state tag: refused, unless 'states' gives it some.
The replace group (tag D4A5BD74: which pieces push each other out) is read by the game from the wear state only (0x874720), first the
asset's own state, then the template's: write it with 'statetag', not with --tag.
ask / answer: the game's own "if X is worn, then style Y" (0x2790C00). <name> must be a name of our own, never a wear state's: a piece without
an answer is tried in the state of that name, and many pieces inherit states from the template of another garment. The game takes a template's
asks / answers only when the state has none, so both ops refuse to hide some.
--check decodes both files completely and compares every asset: only the asked fields may differ."""
import struct
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kitretag import Copier, KIT, Psin, REC, lsch, records, root_of, stride, u16, u32, u64

T_LIST, STATE, TAGE, MASKE, HASH = 0x1C65C1AA, 0x37E52277, 0x100, 0x102, 0x4A
EXTE, PAIR, ANSWERS, T_ANS = 0x101, 0x103, 0x2BD0EE02, 0x7CB5E8D     # state extension map +0x28: entry {key, 0, ref}; its object of asked name -> own state, map at +8
PAL, TINT, PRE, PIC, STAGS = 0x1C, 0x20, 0x24, 0x10, 0xA0     # record: palette u32, three u8 tints, garment preset u32; wear state: picture u64, its tag map


def ops_of(path):
    out = {}
    for l in open(path, encoding='utf-8'):
        l = l.rstrip('\n')
        if not l or l[0] == '#': continue
        i, kind, v = l.split('\t')[:3]
        d = out.setdefault(int(i, 16), {'list': None, 'mask': {}, 'layer': None, 'states': None, 'statetag': {}, 'palette': None, 'tint': None, 'preset': None, 'picture': None})
        if kind == 'list':
            assert d['list'] is None, i; d['list'] = [int(x, 16) for x in v.split(',')]
            assert d['list'] and len(set(d['list'])) == len(d['list']), i
        elif kind == 'mask':
            k, b = v.split('='); b = bytes.fromhex(b); assert len(b) == 32 and any(b) and int(k, 16) not in d['mask'], i
            d['mask'][int(k, 16)] = b
        elif kind == 'also': f = [x.split(':') for x in v.split('=')]; f = tuple((int(a, 16), int(z)) for a, z in f); assert len(f) == 2 and all(1 <= z <= 256 for _, z in f) and f not in d.setdefault('also', []), i; d['also'].append(f)
        elif kind == 'layer': d['layer'] = int(v, 16)
        elif kind == 'states': d['states'] = int(v, 16)
        elif kind == 'model': assert 'model' not in d, i; d['model'] = tuple(int(x, 16) for x in v.split(',')); assert len(d['model']) == 3 and all(len(x) == 16 for x in v.split(',')), i
        elif kind == 'statemodel':
            k, x = v.split('='); assert len(k) == 8 and len(x) == 16 and int(x, 16) and int(k, 16) not in d.get('statemodel', {}), i; d.setdefault('statemodel', {})[int(k, 16)] = int(x, 16)
        elif kind == 'statemask':
            (k, y), x = v.split('=')[0].split(':'), bytes.fromhex(v.split('=')[1]); k, y = int(k, 16), int(y, 16); assert len(x) == 32 and any(x) and y not in d.setdefault('statemask', {}).get(k, {}), i; d['statemask'].setdefault(k, {})[y] = x
        elif kind == 'settag':
            k, x = (int(y, 16) for y in v.split('=')); assert x and k != T_LIST and k not in d.get('settag', {}), i; d.setdefault('settag', {})[k] = x
        elif kind == 'droptag': d.setdefault('droptag', []).append(int(v, 16))
        elif kind == 'style':
            k, x = v.split('='); assert 'style' not in d and len(k) == 8 and [len(y) for y in x.split(',')] == [16, 16], i; d['style'] = (int(k, 16), *(int(y, 16) for y in x.split(','))); assert d['style'][0] and d['style'][2], i
        elif kind == 'shape':
            k, x = v.split('='); assert len(k) == 8 and len(x) == 16 and int(x, 16) and int(k, 16) not in d.get('shape', {}), i; d.setdefault('shape', {})[int(k, 16)] = int(x, 16)
        elif kind == 'shapemask':
            (k, y), x = v.split('=')[0].split(':'), bytes.fromhex(v.split('=')[1]); k, y = int(k, 16), int(y, 16); assert len(x) == 32 and k in d.get('shape', {}) and y not in d.setdefault('shapemask', {}).get(k, {}), i; d['shapemask'].setdefault(k, {})[y] = x
        elif kind == 'statetag':
            k, x = (int(y, 16) for y in v.split('=')); assert x and k not in d['statetag'], i; d['statetag'][k] = x
        elif kind == 'ask':
            k, x = (int(y, 16) for y in v.split('=')); assert x and x not in d.setdefault('ask', {}).get(k, []), i; d['ask'].setdefault(k, []).append(x)
        elif kind == 'askalso':
            k, x = (int(y, 16) for y in v.split('=')); assert x and x not in d.setdefault('ask', {}).get(k, []), i; d['ask'].setdefault(k, []).append(x); d.setdefault('full_ask', set()).add(k)
        elif kind == 'reply':
            (k, x), y = v.split('=')[0].split(':'), v.split('=')[1]; k, x, y = int(k, 16), int(x, 16), 0 if y == '-' else int(y, 16)
            assert x and x not in d.setdefault('answer', {}).get(k, {}), i; d['answer'].setdefault(k, {})[x] = y; d.setdefault('full_answer', set()).add(k); d.setdefault('replies', set()).add((k, x))
        elif kind == 'answer':
            (k, x), y = v.split('=')[0].split(':'), int(v.split('=')[1], 16); k, x = int(k, 16), int(x, 16)
            assert x and y and x not in d.setdefault('answer', {}).get(k, {}), i; d['answer'].setdefault(k, {})[x] = y
        elif kind == 'palette': assert d['palette'] is None, i; d['palette'] = int(v, 16)
        elif kind == 'preset': assert d['preset'] is None, i; d['preset'] = int(v, 16)
        elif kind == 'picture': assert d['picture'] is None and len(v) == 16, i; d['picture'] = int(v, 16)
        elif kind == 'tint':
            assert d['tint'] is None, i; d['tint'] = bytes(int(x) for x in v.split(',')); assert len(d['tint']) == 3, i
        else: raise SystemExit('unknown op ' + kind)
    return out


def states(p, b, o):
    """[(block, offset)] of the record's wear states"""
    n, r = u32(p.bdata[b], o + 12), p.ref(u64(p.bdata[b], o + 16))
    if not n: return []
    assert p.blocks[r[0]][0] == STATE
    return [(r[0], r[1] + 0xB8 * k) for k in range(n)]


class New:
    def __init__(s, p): s.p, s.b = p, {}

    def put(s, t, data):
        if t not in s.b:
            s.b[t] = len(s.p.blocks); s.p.blocks.append([t, 0]); s.p.bdata.append(bytearray())
        bi = s.b[t]; at = len(s.p.bdata[bi]); s.p.bdata[bi] += data; s.p.blocks[bi][1] = len(s.p.bdata[bi])
        return Psin.mkref(bi, at)


def entries(p, buf, o, t, size):
    """raw entries of the map at buf+o"""
    n = u16(buf, o + 0x10); assert n == u16(buf, o + 0x12)
    if not n: return []
    b, at = p.ref(u64(buf, o + 8)); assert p.blocks[b][0] == t and stride(p, t) == size
    return [bytes(p.bdata[b][at + size * k:at + size * (k + 1)]) for k in range(n)]


def set_map(p, buf, o, ref, n):
    struct.pack_into('<Q', buf, o + 8, ref); struct.pack_into('<HH', buf, o + 0x10, n, n)


def asked(p, buf, o):
    """the names a wear state asks of the other pieces"""
    n = u32(buf, o + 0x4C); assert n == u32(buf, o + 0x48)
    if not n: return []
    b, at = p.ref(u64(buf, o + 0x50)); assert p.blocks[b][0] == HASH
    return list(struct.unpack_from(f'<{n}I', p.bdata[b], at))


def answers(p, buf, o):
    """(object bytes, {asked name: own state}) of a wear state, or (None, {})"""
    for e in entries(p, buf, o + 0x28, EXTE, 0x10):
        if u32(e, 0) == T_ANS:
            b, at = p.ref(u64(e, 8)); assert p.blocks[b][0] == ANSWERS and stride(p, ANSWERS) == 0x20
            return bytes(p.bdata[b][at:at + 0x20]), dict(struct.unpack('<II', x) for x in entries(p, p.bdata[b], at + 8, PAIR, 8))
    return None, {}


def hidden(p, R, g, G, tpl, state, what):
    """what the templates give this wear state when it has nothing of its own"""
    while tpl:
        q, (_, b, o) = (p, R[tpl]) if tpl in R else (g, G[tpl])
        for sb, so in states(q, b, o):
            if u32(q.bdata[sb], so) == state:
                w = asked(q, q.bdata[sb], so) if what == 'ask' else answers(q, q.bdata[sb], so)[1]
                if w: return w
                break
        tpl = u32(q.bdata[b], o + 4)
    return None


def from_templates(p, R, g, G, ops):
    for i, op in ops.items():
        if op.get('full_ask') or op.get('full_answer'):
            q, (_, b, o) = (p, R[i]) if i in R else (g, G[i]); tpl = u32(q.bdata[b], o + 4)
            op['tpl_ask'] = {k: hidden(p, R, g, G, tpl, k, 'ask') or [] for k in op.get('full_ask', ())}
            op['tpl_answer'] = {k: hidden(p, R, g, G, tpl, k, 'answer') or {} for k in op.get('full_answer', ())}


def style_rows(p, R, g, G, ops):
    """op style: the new wear state as bytes. Every field an own Base leaves empty is taken from the next template, as the game does"""
    for i, op in ops.items():
        if not op.get('style'): continue
        assert op['list'] is None and op['states'] is None and not op.get('model') and op['picture'] is None and not op.get('ask') and not op.get('answer'), f'{i:08X}: style goes with none of these'
        name, normal, material = op['style']; row = None; k = i
        while k:
            q, (_, b, o) = (p, R[k]) if k in R else (g, G[k])
            for sb, so in states(q, b, o):
                S = q.bdata[sb]; assert u32(S, so) != name, f'{k:08X}: has a style {name:08X} already'
                if u32(S, so) != 0x44E21C90: continue
                one = bytes(S[so:so + 0xB8]); assert not any(u64(one, x) for x in range(0, 0xB8, 8) if x not in (0, 8, 0x10, 0x18, 0x20, 0x28, 0x40, 0x58, 0x70, 0x88, 0xA0)) and not any(u32(one, x) for x in (4, 0x44)), f'{k:08X}: its Base holds lists, not built for that'
                if row is None: row = bytearray(one)
                assert all(row[x:x + 8] == one[x:x + 8] for x in (0x28, 0x58, 0x70, 0x88, 0xA0)), f'{i:08X}: Base and the Base of its template differ in form'
                for x, n in ((8, 8), (0x10, 8), (0x18, 8), (0x20, 8), (0x40, 4)):
                    if not any(row[x:x + n]): row[x:x + n] = one[x:x + n]
            k = u32(q.bdata[b], o + 4)
        assert row and u64(row, 8) and u64(row, 0x10), f'{i:08X}: no Base with a model and a picture'
        struct.pack_into('<I', row, 0, name); struct.pack_into('<Q', row, 0x20, material)
        if normal: struct.pack_into('<Q', row, 0x18, normal)
        op['style_row'] = bytes(row); op['list'] = [name]


def climbs(p, R, g, G, i, state):
    """does the asset or one of its templates have this wear state"""
    while i:
        q, (_, b, o) = (p, R[i]) if i in R else (g, G[i])
        if any(u32(q.bdata[sb], so) == state for sb, so in states(q, b, o)): return True
        i = u32(q.bdata[b], o + 4)
    return False


def state_tags(p, S, so):
    """the tag map of a wear state as {tag: values}"""
    o = {}
    for e in entries(p, S, so + STAGS, TAGE, 0x18):
        n = u32(e, 8); b, at = p.ref(u64(e, 16)); assert p.blocks[b][0] == HASH; o[u32(e, 0)] = list(struct.unpack_from(f'<{n}I', p.bdata[b], at))
    return o


def also(masks, pairs):
    """op also: {layer: 32 bytes} of one wear state -> the same with the second group hidden wherever the first is"""
    m = dict(masks)
    for (a, x), (b, y) in pairs:
        if a in m and m[a][(x - 1) // 8] >> (x - 1) % 8 & 1: v = bytearray(m.get(b, bytes(32))); v[(y - 1) // 8] |= 1 << (y - 1) % 8; m[b] = bytes(v)
    return m


def shape_fill(p, R, g, G, ops):
    """op shape: a template's Base gives layer, asks and masks to an own Base that leaves them empty, but to no state of another name: they are written into the shape"""
    for i, op in ops.items():
        if not op.get('shape'): continue
        q, (_, b, o) = (p, R[i]) if i in R else (g, G[i]); tpl = u32(q.bdata[b], o + 4); fill = {'layer': 0, 'ask': [], 'mask': [], 'tag': {}, 'own': {}}
        for sb, so in states(q, b, o): fill['own'] = state_tags(q, q.bdata[sb], so) if u32(q.bdata[sb], so) == 0x44E21C90 else fill.get('own', {})
        fill['own'].update({k: [x] for k, x in op['statetag'].items()})
        while tpl:
            q, (_, b, o) = (p, R[tpl]) if tpl in R else (g, G[tpl])
            for sb, so in states(q, b, o):
                S = q.bdata[sb]
                if u32(S, so) != 0x44E21C90: continue
                assert not any(u16(S, so + x + 0x10) for x in (0x28, 0x70, 0x88)), f'{tpl:08X}: its Base holds more than layer, asks, masks and tags, not built for that'
                fill['tag'] = {**state_tags(q, S, so), **fill['tag']}
                fill['layer'] = fill['layer'] or u32(S, so + 0x40); fill['ask'] = fill['ask'] or asked(q, S, so); fill['mask'] = fill['mask'] or [bytes(e) for e in entries(q, S, so + 0x58, MASKE, 0x24)]
            tpl = u32(q.bdata[b], o + 4)
        op['shape_fill'] = fill


def shapes(st, op):
    """op shape: the new rows, copies of the own Base (its references are shared, as copies of a game asset share theirs)"""
    base = [x for x in st if u32(x, 0) == 0x44E21C90]; assert len(base) == 1, 'shape: no Base of its own'
    return [bytearray(struct.pack('<I', k) + bytes(base[0][4:8]) + struct.pack('<Q', m) + bytes(base[0][16:])) for k, m in op['shape'].items()]


def state_names(p, R): return {u32(p.bdata[sb], so) for _, b, o in R.values() for sb, so in states(p, b, o)}


def build(ours_path, game_path, out_path, ops):
    p, g = (Psin(open(x, 'rb').read()) for x in (ours_path, game_path))
    assert lsch(p) == lsch(g), 'schemas differ'
    R, G = records(p), records(g); rb, ro = root_of(p); cp, new = Copier(p, g), New(p); copied = 0
    from_templates(p, R, g, G, ops)
    style_rows(p, R, g, G, ops)
    shape_fill(p, R, g, G, ops)
    names = {x for op in ops.values() for v in op.get('ask', {}).values() for x in v} | {x for op in ops.values() for k, v in op.get('answer', {}).items() for x in v if (k, x) not in op.get('replies', ())}
    own = {x for op in ops.values() for x in op.get('shape', {})}
    if own: taken = own & (names | state_names(p, R) | state_names(g, G)); assert not taken, f'shape names are taken: {sorted(map(hex, taken))}'
    if names:
        real = names & (state_names(p, R) | state_names(g, G)); assert not real, f'names of real wear states asked: {sorted(map(hex, real))}'
    for i, op in ops.items():
        if i not in R:
            assert i in G, f'{i:08X}: in neither file'
            _, gb, go = G[i]; n0 = u32(p.bdata[rb], ro + 12); sb, so = p.ref(u64(p.bdata[rb], ro + 16))
            assert so + REC * n0 == len(p.bdata[sb]), 'section 0 does not end its block'
            at = len(p.bdata[sb]); p.bdata[sb] += g.bdata[gb][go:go + REC]; p.blocks[sb][1] = len(p.bdata[sb])
            cp.fix(KIT, sb, at); struct.pack_into('<II', p.bdata[rb], ro + 8, n0 + 1, n0 + 1); R[i] = (0, sb, at); copied += 1
        _, b, o = R[i]; B = p.bdata[b]
        if op['states'] is not None:
            assert not states(p, b, o), f'{i:08X}: has wear states of its own'
            if op['states'] in G:
                _, gb, go = G[op['states']]; n, ref = u32(g.bdata[gb], go + 12), u64(g.bdata[gb], go + 16); assert n
                struct.pack_into('<IIQ', B, o + 8, n, n, Copier(p, g).copy(ref, n))   # own Copier: the copy is shared with nothing
            else:                                                                     # an asset of our own file: 'model' below gives this one its own rows
                assert op.get('model') and op['states'] in R, f'{i:08X}: states of {op['states']:08X}, which is not in the game file, need a model of its own'
                _, gb, go = R[op['states']]; n, ref = u32(p.bdata[gb], go + 12), u64(p.bdata[gb], go + 16); assert n; struct.pack_into('<IIQ', B, o + 8, n, n, ref)
        if op.get('settag') or op.get('droptag'):
            have = entries(p, B, o + 0x28, TAGE, 0x18); assert all(any(u32(e, 0) == k for e in have) for k in op.get('droptag', [])), f'{i:08X}: has no such tag to drop'
            es = [e for e in have if u32(e, 0) not in op.get('settag', {}) and u32(e, 0) not in op.get('droptag', [])]
            es = sorted(es + [struct.pack('<IIIIQ', k, 0, 1, 1, new.put(HASH, struct.pack('<I', x))) for k, x in op.get('settag', {}).items()], key=lambda e: u32(e, 0))
            set_map(p, B, o + 0x28, new.put(TAGE, b''.join(es)), len(es))
        if op.get('model'):                                                               # copies of one game asset share their states: this one gets its own
            st = states(p, b, o); assert st, f'{i:08X}: no wear state of its own'
            r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in st)); struct.pack_into('<Q', B, o + 16, r)
            for sb, so in states(p, b, o):
                struct.pack_into('<Q', p.bdata[sb], so + 8, op['model'][0]); struct.pack_into('<QQ', p.bdata[sb], so + 0x18, *op['model'][1:])
        if op.get('statemodel'):
            assert op.get('model'), f'{i:08X}: statemodel goes with model'; mine = {u32(p.bdata[sb], so): (sb, so) for sb, so in states(p, b, o)}; assert set(op['statemodel']) <= set(mine), f'{i:08X}: no such wear state of its own'
            for x, m in op['statemodel'].items(): struct.pack_into('<Q', p.bdata[mine[x][0]], mine[x][1] + 8, m)
        if op.get('style'):
            st = states(p, b, o); r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in st) + op['style_row']); struct.pack_into('<IIQ', B, o + 8, len(st) + 1, len(st) + 1, r)
        if op['list']:
            es = [e for e in entries(p, B, o + 0x28, TAGE, 0x18) if u32(e, 0) != T_LIST]
            n = len(op['list']); r = new.put(HASH, struct.pack(f'<{n}I', *op['list']))
            es = sorted(es + [struct.pack('<IIIIQ', T_LIST, 0, n, n, r)], key=lambda e: u32(e, 0))
            set_map(p, B, o + 0x28, new.put(TAGE, b''.join(es)), len(es))
        if op['palette'] is not None: struct.pack_into('<I', B, o + PAL, op['palette'])
        if op['tint'] is not None: B[o + TINT:o + TINT + 3] = op['tint']
        if op['preset'] is not None: struct.pack_into('<I', B, o + PRE, op['preset'])
        if op['mask'] or op['layer'] is not None or op['statetag'] or op['picture'] is not None:
            st = states(p, b, o); assert st, f'{i:08X}: no wear state of its own'
            if op['picture'] is not None:                                             # two copies of one game asset share their states: this one gets its own
                r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in st)); struct.pack_into('<Q', B, o + 16, r); st = states(p, b, o)
            assert not op.get('statemask') or op['picture'] is not None and set(op['statemask']) <= {u32(p.bdata[x], y) for x, y in st}, f'{i:08X}: statemask goes with picture and with a wear state of its own'
            for sb, so in st:
                S = p.bdata[sb]
                if op['layer'] is not None: struct.pack_into('<I', S, so + 0x40, op['layer'])
                if op['picture'] is not None: struct.pack_into('<Q', S, so + PIC, op['picture'])
                hide = {**op['mask'], **op.get('statemask', {}).get(u32(S, so), {})}
                if hide:
                    es = [e for e in entries(p, S, so + 0x58, MASKE, 0x24) if u32(e, 0) not in hide]
                    es = sorted(es + [struct.pack('<I', k) + v for k, v in hide.items()], key=lambda e: u32(e, 0))
                    set_map(p, S, so + 0x58, new.put(MASKE, b''.join(es)), len(es))
                if op['statetag']:
                    es = [e for e in entries(p, S, so + STAGS, TAGE, 0x18) if u32(e, 0) not in op['statetag']]
                    es = sorted(es + [struct.pack('<IIIIQ', k, 0, 1, 1, new.put(HASH, struct.pack('<I', v))) for k, v in op['statetag'].items()], key=lambda e: u32(e, 0))
                    set_map(p, S, so + STAGS, new.put(TAGE, b''.join(es)), len(es))
        if op.get('ask') or op.get('answer'):                                              # its own states first: copies of one game asset share theirs
            st = states(p, b, o); have = {u32(p.bdata[x], y) for x, y in st}; tpl = u32(B, o + 4)
            lack = (set(op.get('ask', {})) | {k for k, v in op.get('answer', {}).items()} | {y for k, v in op.get('answer', {}).items() for x, y in v.items() if (k, x) not in op.get('replies', ())}) - have
            up = {y for k, v in op.get('answer', {}).items() for x, y in v.items() if (k, x) in op.get('replies', ()) and y} - have
            assert all(climbs(p, R, g, G, tpl, y) for y in up), f'{i:08X}: a reply names a wear state neither it nor a template has'
            assert not lack, f'{i:08X}: no wear state of its own named {sorted(map(hex, lack))}'
            r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in st)); struct.pack_into('<Q', B, o + 16, r)
            for sb, so in states(p, b, o):
                S = p.bdata[sb]; k = u32(S, so)
                if k in op.get('ask', {}):
                    was = asked(p, S, so); add = op['ask'][k]
                    if not was and k in op.get('full_ask', ()): was = op['tpl_ask'][k]
                    assert not set(was) & set(add), f'{i:08X}: asks that already'
                    assert was or k in op.get('full_ask', ()) or not hidden(p, R, g, G, tpl, k, 'ask'), f'{i:08X}: would hide what its template asks'
                    n = len(was + add); struct.pack_into('<IIQ', S, so + 0x48, n, n, new.put(HASH, struct.pack(f'<{n}I', *was, *add)))
                if k in op.get('answer', {}):
                    obj, was = answers(p, S, so); add = op['answer'][k]
                    if not was and k in op.get('full_answer', ()): was = dict(op['tpl_answer'][k])
                    was = {a: c for a, c in was.items() if (k, a) not in op.get('replies', ())}; assert not set(was) & set(add), f'{i:08X}: answers that already'
                    assert was or k in op.get('full_answer', ()) or not hidden(p, R, g, G, tpl, k, 'answer'), f'{i:08X}: would hide what its template answers'
                    m = sorted({**was, **add}.items()); obj = bytearray(obj or b'\0' * 8 + b'\1' + b'\0' * 23)     # +8: 1 = the map is sorted
                    set_map(p, obj, 8, new.put(PAIR, b''.join(struct.pack('<II', *x) for x in m)), len(m))
                    es = [e for e in entries(p, S, so + 0x28, EXTE, 0x10) if u32(e, 0) != T_ANS]
                    es = sorted(es + [struct.pack('<IIQ', T_ANS, 0, new.put(ANSWERS, bytes(obj)))], key=lambda e: u32(e, 0))
                    set_map(p, S, so + 0x28, new.put(EXTE, b''.join(es)), len(es))
        if op.get('shape'):                                                                # last: the Base is finished now
            assert op['list'] and set(op['shape']) <= set(op['list']), f'{i:08X}: a shape that is not on the list'
            st = [bytes(p.bdata[x][y:y + 0xB8]) for x, y in states(p, b, o)]; add = shapes(st, op); f = op['shape_fill']; n = len(st) + len(add)
            for x in add:
                if not u32(x, 0x40): struct.pack_into('<I', x, 0x40, f['layer'])
                if not u32(x, 0x48) and f['ask']: struct.pack_into('<IIQ', x, 0x48, len(f['ask']), len(f['ask']), new.put(HASH, struct.pack(f'<{len(f["ask"])}I', *f['ask'])))
                if not u16(x, 0x68) and f['mask']: set_map(p, x, 0x58, new.put(MASKE, b''.join(f['mask'])), len(f['mask']))
                hide = op.get('shapemask', {}).get(u32(x, 0), {})
                if hide: es = sorted([e for e in entries(p, x, 0x58, MASKE, 0x24) if u32(e, 0) not in hide] + [struct.pack('<I', k) + v for k, v in hide.items()], key=lambda e: u32(e, 0)); set_map(p, x, 0x58, new.put(MASKE, b''.join(es)), len(es))
                if f['tag']: es = [struct.pack('<IIIIQ', k, 0, len(v), len(v), new.put(HASH, struct.pack(f'<{len(v)}I', *v))) for k, v in sorted({**f['tag'], **f['own']}.items())]; set_map(p, x, STAGS, new.put(TAGE, b''.join(es)), len(es))
            struct.pack_into('<IIQ', B, o + 8, n, n, new.put(STATE, b''.join(st + add)))
        if op.get('also'):                                                                 # after everything else: it follows the masks as they are now
            r = new.put(STATE, b''.join(bytes(p.bdata[x][y:y + 0xB8]) for x, y in states(p, b, o))); struct.pack_into('<Q', B, o + 16, r); hit = 0
            for sb, so in states(p, b, o):
                S = p.bdata[sb]; was = {u32(e, 0): bytes(e[4:]) for e in entries(p, S, so + 0x58, MASKE, 0x24)}; now = also(was, op['also'])
                if now != was: hit += 1; set_map(p, S, so + 0x58, new.put(MASKE, b''.join(struct.pack('<I', k) + now[k] for k in sorted(now))), len(now))
            assert hit, f'{i:08X}: also: no wear state of its own hides that group'
    open(out_path, 'wb').write(p.build())
    print(f'{len(ops)} assets changed ({copied} copied from the game file first); lists {sum(1 for o in ops.values() if o["list"])}, '
          f'masks {sum(1 for o in ops.values() if o["mask"])}, layers {sum(1 for o in ops.values() if o["layer"] is not None)}, '
          f'state tags {sum(1 for o in ops.values() if o["statetag"])}, colours {sum(1 for o in ops.values() if o["palette"] is not None or o["tint"])}, presets {sum(1 for o in ops.values() if o["preset"] is not None)}, pictures {sum(1 for o in ops.values() if o["picture"] is not None)}, asks {sum(1 for o in ops.values() if o.get("ask"))}, answers {sum(1 for o in ops.values() if o.get("answer"))}; new blocks '
          + ', '.join(f'{t:X} ({p.blocks[b][1]} B)' for t, b in {**cp.new, **new.b}.items()))


def decode(p, t, b, o):
    """any object as plain data: references replaced by what they reach"""
    raw = bytearray(p.bdata[b][o:o + stride(p, t)]); kids = {}
    def walk(t2, base):
        for m in p.structs[t2][1]:
            if m.name == 0x100: continue
            q = base + m.off
            if m.ty == 5: walk(m.extra, q)
            elif m.ty in (80, 83, 84):
                el = p.structs[t2][1][m.refi]
                if el.ty == 5:
                    for k in range(m.extra & 0xFFFF): walk(el.extra, q + k * p.structs[el.extra][0])
            elif m.ty in (7, 92, 113):
                at, n = (q, 1) if m.ty == 7 else (q + 8, u32(raw, q + 4) if m.ty == 92 else u16(raw, q + 0x10))
                r = p.ref(u64(raw, at)); raw[at:at + 8] = b'\0' * 8
                if r is None: assert m.ty == 7 or n == 0; continue
                tt = p.blocks[r[0]][0]; st = stride(p, tt)
                assert r[1] % st == 0 and r[1] + st * n <= len(p.bdata[r[0]]), ('bad ref', hex(t2), hex(q))
                kids[q] = (tt, [decode(p, tt, r[0], r[1] + st * k) for k in range(n)]) if tt > 0xFF else (tt, bytes(p.bdata[r[0]][r[1]:r[1] + st * n]))
    walk(t, 0)
    return bytes(raw), kids


def expect(d, op, model=None):
    """the decoded source record with the op applied"""
    raw, kids = bytearray(d[0]), dict(d[1])
    def put_map(raw, kids, o, t, es):
        es.sort(key=lambda e: u32(e[0], 0)); kids[o] = (t, es); struct.pack_into('<HH', raw, o + 0x10, len(es), len(es))
    if op.get('settag') or op.get('droptag'):
        put_map(raw, kids, 0x28, TAGE, [x for x in kids.get(0x28, (0, []))[1] if u32(x[0], 0) not in op.get('settag', {}) and u32(x[0], 0) not in op.get('droptag', [])]
                + [(struct.pack('<IIIIQ', k, 0, 1, 1, 0), {8: (HASH, struct.pack('<I', v))}) for k, v in op.get('settag', {}).items()])
    if op.get('style'):
        st = kids[8][1] if 8 in kids else []; struct.pack_into('<II', raw, 8, len(st) + 1, len(st) + 1); kids[8] = (STATE, [*st, (op['style_row'], {})])
    if op['list']:
        n = len(op['list']); e = (struct.pack('<IIIIQ', T_LIST, 0, n, n, 0), {8: (HASH, struct.pack(f'<{n}I', *op['list']))})
        put_map(raw, kids, 0x28, TAGE, [x for x in kids.get(0x28, (0, []))[1] if u32(x[0], 0) != T_LIST] + [e])
    if model:
        assert 8 not in kids or not kids[8][1]; raw[8:16] = model[0][8:16]; kids[8] = model[1][8]
    if op.get('model'):
        m = op['model']; kids[8] = (kids[8][0], [(bytes(sr[:8]) + struct.pack('<Q', m[0]) + bytes(sr[16:24]) + struct.pack('<QQ', *m[1:]) + bytes(sr[40:]), sk) for sr, sk in kids[8][1]])
    if op.get('statemodel'): kids[8] = (kids[8][0], [(bytes(sr[:8]) + struct.pack('<Q', op['statemodel'].get(u32(sr, 0), u64(sr, 8))) + bytes(sr[16:]), sk) for sr, sk in kids[8][1]])
    if op['palette'] is not None: struct.pack_into('<I', raw, PAL, op['palette'])
    if op['tint'] is not None: raw[TINT:TINT + 3] = op['tint']
    if op['preset'] is not None: struct.pack_into('<I', raw, PRE, op['preset'])
    if op['mask'] or op['layer'] is not None or op['statetag'] or op['picture'] is not None:
        out = []
        for sr, sk in kids[8][1]:
            sr, sk = bytearray(sr), dict(sk)
            if op['layer'] is not None: struct.pack_into('<I', sr, 0x40, op['layer'])
            if op['picture'] is not None: struct.pack_into('<Q', sr, PIC, op['picture'])
            hide = {**op['mask'], **op.get('statemask', {}).get(u32(sr, 0), {})}
            if hide:
                put_map(sr, sk, 0x58, MASKE, [x for x in sk.get(0x58, (0, []))[1] if u32(x[0], 0) not in hide] + [(struct.pack('<I', k) + v, {}) for k, v in hide.items()])
            if op['statetag']:
                put_map(sr, sk, STAGS, TAGE, [x for x in sk.get(STAGS, (0, []))[1] if u32(x[0], 0) not in op['statetag']]
                        + [(struct.pack('<IIIIQ', k, 0, 1, 1, 0), {8: (HASH, struct.pack('<I', v))}) for k, v in op['statetag'].items()])
            out.append((bytes(sr), sk))
        kids[8] = (kids[8][0], out)
    if op.get('ask') or op.get('answer'):
        out = []; seen = set()
        for sr, sk in kids[8][1]:
            sr, sk, k = bytearray(sr), dict(sk), u32(sr, 0); seen.add(k)
            if k in op.get('ask', {}):
                l = (sk.get(0x48, (0, b''))[1] or b''.join(struct.pack('<I', x) for x in op.get('tpl_ask', {}).get(k, []))) + b''.join(struct.pack('<I', x) for x in op['ask'][k])
                sk[0x48] = (HASH, l); struct.pack_into('<II', sr, 0x48, len(l) // 4, len(l) // 4)
            if k in op.get('answer', {}):
                es = list(sk.get(0x28, (0, []))[1]); old = [e for e in es if u32(e[0], 0) == T_ANS]
                obj, ok = old[0][1][8][1][0] if old else (b'\0' * 8 + b'\1' + b'\0' * 23, {})
                obj, ok = bytearray(obj), dict(ok); put_map(obj, ok, 8, PAIR, [e for e in ok.get(8, (0, []))[1] or [(struct.pack('<II', *x), {}) for x in op.get('tpl_answer', {}).get(k, {}).items()] if (k, u32(e[0], 0)) not in op.get('replies', ())] + [(struct.pack('<II', *x), {}) for x in op['answer'][k].items()])
                put_map(sr, sk, 0x28, EXTE, [e for e in es if u32(e[0], 0) != T_ANS] + [(struct.pack('<IIQ', T_ANS, 0, 0), {8: (ANSWERS, [(bytes(obj), ok)])})])
            out.append((bytes(sr), sk))
        if not set(op.get('ask', {})) | set(op.get('answer', {})) <= seen: raise SystemExit('ask / answer on a wear state the asset does not have')
        kids[8] = (kids[8][0], out)
    if op.get('shape'):
        st = kids[8][1]; sk = next(y for x, y in st if u32(x, 0) == 0x44E21C90); add = []; f = op['shape_fill']
        for x in shapes([x for x, _ in st], op):
            y = dict(sk); n = len(f['ask'])
            if not u32(x, 0x40): struct.pack_into('<I', x, 0x40, f['layer'])
            if not u32(x, 0x48) and n: y[0x48] = (HASH, struct.pack(f'<{n}I', *f['ask'])); struct.pack_into('<II', x, 0x48, n, n)
            if not u16(x, 0x68) and f['mask']: put_map(x, y, 0x58, MASKE, [(e, {}) for e in f['mask']])
            hide = op.get('shapemask', {}).get(u32(x, 0), {})
            if hide: put_map(x, y, 0x58, MASKE, [e for e in y.get(0x58, (0, []))[1] if u32(e[0], 0) not in hide] + [(struct.pack('<I', k) + v, {}) for k, v in hide.items()])
            if f['tag']: put_map(x, y, STAGS, TAGE, [(struct.pack('<IIIIQ', k, 0, len(v), len(v), 0), {8: (HASH, struct.pack(f'<{len(v)}I', *v))}) for k, v in {**f['tag'], **f['own']}.items()])
            add.append((bytes(x), y))
        n = len(st) + len(add); struct.pack_into('<II', raw, 8, n, n); kids[8] = (kids[8][0], [*st, *add])
    if op.get('also'):
        out = []
        for sr, sk in kids[8][1]:
            sr, sk = bytearray(sr), dict(sk); was = {u32(e[0], 0): bytes(e[0][4:]) for e in sk.get(0x58, (0, []))[1]}; now = also(was, op['also'])
            if now != was: put_map(sr, sk, 0x58, MASKE, [(struct.pack('<I', k) + v, {}) for k, v in now.items()])
            out.append((bytes(sr), sk))
        kids[8] = (kids[8][0], out)
    return bytes(raw), kids


def check(in_path, out_path, game_path, ops):
    a, b, g = (Psin(open(x, 'rb').read()) for x in (in_path, out_path, game_path)); errs = []
    A, Bx, G = records(a), records(b), records(g)
    if lsch(a) != lsch(b): errs.append('LSCH differs')
    from_templates(a, A, g, G, ops)
    style_rows(a, A, g, G, ops)
    shape_fill(a, A, g, G, ops)
    if set(Bx) != set(A) | set(ops): errs.append('asset set differs')
    if list(Bx)[:len(A)] != list(A): errs.append('asset order differs')
    for i in Bx:
        src = decode(a, KIT, *A[i][1:]) if i in A else decode(g, KIT, *G[i][1:])
        if i in ops: src = expect(src, ops[i], None if ops[i]['states'] is None else decode(g, KIT, *G[ops[i]['states']][1:]) if ops[i]['states'] in G else decode(a, KIT, *A[ops[i]['states']][1:]))
        if decode(b, KIT, *Bx[i][1:]) != src: errs.append(f'{i:08X} is not source + op')
    (ab, ao), (bb, bo) = root_of(a), root_of(b)
    d = [o for o in range(0xC0) if a.bdata[ab][ao + o] != b.bdata[bb][bo + o]]
    if not set(d) <= set(range(8, 16)): errs.append(f'root bytes changed: {d}')
    for e in errs[:20]: print('ERR', e)
    print(f'{len(A)} -> {len(Bx)} assets, every one decoded and compared, {len(ops)} changed as asked')
    print('CHECK OK' if not errs else f'CHECK FAILED: {len(errs)}')
    return not errs


if __name__ == '__main__':
    v = sys.argv[1:]
    if v[:1] == ['--tag']: T_LIST = int(v[1], 16); v = v[2:]      # another list of the asset than the wear states, e.g. its camera places
    if len(v) == 5 and v[0] == '--check': sys.exit(0 if check(v[1], v[2], v[3], ops_of(v[4])) else 1)
    if len(v) != 4: sys.exit(__doc__)
    build(v[0], v[1], v[2], ops_of(v[3]))
