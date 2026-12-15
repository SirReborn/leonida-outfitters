"""outfitnodes.py (outfits-native-1, 2026-12-14): the outfit sections under the game's Outfits category.

    python -I outfitnodes.py <in catalog_shop_sp.zmt> <out.zmt> <nodes.tsv>

nodes.tsv (mkoutfits.py): character, tree (shop type), parent, key, after (00000000 = first child), kind, label, name.
Each line = tools/psinw/storewrite.py --new-grid <tree> <parent> <key> <after> --kind <kind>, all in one run. The one
difference: storewrite refuses a parent that holds entries of its own ("not a branch"); the game's Outfits node
0EBAFD9B is exactly such a node (its 50 outfits + the child "Saved Outfits" C2C6A68B, kind 91B9F983), so a parent
with entries is allowed here. The new node's bytes, its place in the child list and the rest are storewrite's own
(Shop.new_grid is called with that one check lifted). Run on a file without the nodes, the output equals N
storewrite --new-grid calls on a parent without entries (proof in build.sh: the same lines through storewrite one by
one on a branch parent).
"""
import struct, sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))  # ws-setup: relative
import storewrite as SW
from psinedit import arr


class MixedShop(SW.Shop):
    def new_grid(s, stype, parent, key, after, log, kind=0x89BA4F9A):
        # storewrite's check `arr(B[parent] + 0x28)[1]` (entries) -> refuse; lifted by hiding the count for the call
        hit = [n for n in s.nodes(stype) if n[2] == parent]
        if not hit:
            raise SystemExit(f'no node {parent:08X} in {stype:08X}')
        pb, po = hit[0][0], hit[0][1]
        saved = bytes(s.p.bdata[pb][po + 0x28:po + 0x34])
        s.p.bdata[pb][po + 0x28 + 8:po + 0x28 + 12] = b'\0\0\0\0'
        try:
            super().new_grid(stype, parent, key, after, log, kind)
        finally:
            s.p.bdata[pb][po + 0x28:po + 0x34] = saved


def main(a):
    s = MixedShop(open(a[0], 'rb').read())
    log = []
    n = 0
    for ln in open(a[2], encoding='utf-8'):
        f = ln.rstrip('\n').split('\t')
        if f[0] == 'character' or not f[0]: continue
        tree, parent, key, after, kind = (int(x, 16) for x in f[1:6])
        s.new_grid(tree, parent, key, None if after is None else after, log, kind)
        n += 1
    open(a[1], 'wb').write(s.p.build())
    print('\n'.join(log))
    print(f'wrote {a[1]}: {n} nodes')


if __name__ == '__main__':
    main(sys.argv[1:])
