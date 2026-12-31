"""Leonida Outfitters: the two lists that make new clothing models known (METAPED_ASSETS, PSIN root 1EDEE47E). A clothing model that
stands in no such list is never drawn. The game reads every listed file and joins them. Pattern (the file's own description of its
structures) = two of the game's lists in the player's packs.rpf; every row is ours.
  models(pattern, rows)  rows = [(name, tags)]                    name, name+lo, name+hi
  maps(pattern, rows)    rows = [(normal map u64, material u64, {role: texture u64})]
A row stands in the group numbered by the bits above the lowest seven of its key; the control byte is those seven bits."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h64 import name64
from psin import Psin
ROOT, GROUP, FIRST = 0x1EDEE47E, 0x101, 1
def table(rows, size):
    """rows = {key: value bytes} -> (groups, block)"""
    n = 1
    while n * 14 < len(rows) or any(sum((k >> 7) % n == g for k in rows) > 13 for g in range(n)): n *= 2
    out = b''
    for g in range(n):
        ks = sorted(k for k in rows if (k >> 7) % n == g); c = bytes(k & 127 for k in ks); out += c + b'\x80' * (16 - len(c)); b = b''.join(struct.pack('<Q', k) + rows[k] for k in ks); out += b + bytes(16 * size - len(b))
    return n, out
def finish(p, blocks, maps):
    """blocks = [(type, data)], the root behind them; maps = {number of the map: (groups, rows, place in block 1)}"""
    root = bytearray(80)
    for m, (n, c, at) in maps.items(): struct.pack_into('<IIQ', root, 16 * m, n, c, Psin.mkref(0, at))
    blocks = blocks + [(ROOT, bytes(root))]; p.blocks = [[t, len(b)] for t, b in blocks]; p.bdata = [bytearray(b) for _, b in blocks]
    struct.pack_into('<Q', p.d, p.sec(b'LRSC')[1] + 0x18, Psin.mkref(len(blocks) - 1, 0)); return p.build()
def shape(p, want):
    if any(t not in p.structs or p.structs[t][0] != n for t, n in want.items()): raise ValueError('the pattern list has another form')
def models(pattern, rows, last=0x17):
    p = Psin(pattern); shape(p, {ROOT: 80, 0x100: 64, GROUP: 1040, 0x102: 24}); tags = b''; words = b''; out = {}
    for name, lists in rows:
        at = len(tags)
        for k in sorted(lists, key=lambda x: int(x, 16)): v = [int(x, 16) for x in lists[k]]; tags += struct.pack('<IIIIQ', int(k, 16), 0, len(v), len(v), Psin.mkref(2, len(words))); words += struct.pack('<%dI' % len(v), *v)
        out[name64(name)] = struct.pack('<QQHHIQQQII', FIRST, Psin.mkref(1, at), len(lists), len(lists), 0, name64(name), name64(name + '+lo'), name64(name + '+hi'), 0, last)
    n, b = table(out, 64); return finish(p, [(GROUP, b), (0x102, tags), (0x4A, words)], {0: (n, len(out), 0)})
def maps(pattern, rows):
    p = Psin(pattern); shape(p, {ROOT: 80, 0x100: 96, GROUP: 1552, 0x103: 16}); roles = b''; N = {}; M = {}
    row = lambda key, ref=0, c=0: struct.pack('<QQQQQQQQQQQ'[:12], 1, 0, 0, key, 1, 0, 0, 1, ref, c << 16 | c, 0)
    for normal, material, r in rows:
        N[normal] = row(normal); M[material] = row(material, Psin.mkref(1, len(roles)), len(r)); roles += b''.join(struct.pack('<IIQ', k, 0, r[k]) for k in sorted(r))
    a, x = table(N, 96); b, y = table(M, 96); return finish(p, [(GROUP, x + y), (0x103, roles)], {2: (a, len(N), 0), 3: (b, len(M), len(x))})
