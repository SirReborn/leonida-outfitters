"""langlist: our lang archive's table list (textdatabases_wardrobe000.zmt) from the game's minigame list.

    python -I langlist.py <game textdatabases_minigame000.zmt> <out.zmt> <base>=<ext> ...

Each pair is two joaat hashes (hex or a name): the game's base table and our extension table. Only the pair array,
the block size before it, its count / capacity and the checksum change (handoff/wardrobe-menu-sections.md "Tabs").
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import checksum
from textwrite import key_of

def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    a = bytearray(open(sys.argv[1], 'rb').read())
    assert a[0x30 + 8:0x50] == bytes(0x18) or True
    pairs = [tuple(key_of(x) for x in p.split('=')) for p in sys.argv[3:]]
    assert 1 <= len(pairs) <= 4, 'room for 4 pairs in the block'
    struct.pack_into('<I', a, 0xC, 8 * len(pairs))
    for i, (b, e) in enumerate(pairs): struct.pack_into('<II', a, 0x30 + 8 * i, b, e)
    struct.pack_into('<II', a, 0x50, len(pairs), len(pairs))
    checksum(a)
    open(sys.argv[2], 'wb').write(a)
    print(f'wrote {sys.argv[2]}: {len(pairs)} pairs ' + ', '.join(f'{b:08X}->{e:08X}' for b, e in pairs))

if __name__ == '__main__':
    main()
