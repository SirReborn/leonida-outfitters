"""langlist: our lang archive's table list (textdatabases_wardrobe000.zmt) from the game's minigame list.

    python -I langlist.py <game textdatabases_minigame000.zmt> <out.zmt> <base>=<ext> ...

Each pair is two joaat hashes (hex or a name): the game's base table and our extension table. Any number of pairs: the file
is laid out again around them (written in place there is only room for two).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin
from textwrite import key_of

def make(data, pairs):
    p = Psin(data)
    assert len(p.blocks) == 2 and p.at(p.root_ref)[1] == 1 and len(p.bdata[1]) == 0x30, 'an unknown table list'
    p.bdata[0] = bytearray(b''.join(struct.pack('<II', *x) for x in pairs)); struct.pack_into('<II', p.bdata[1], 0x10, len(pairs), len(pairs))
    return p.build()

def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    pairs = [tuple(key_of(x) for x in p.split('=')) for p in sys.argv[3:]]
    out = make(open(sys.argv[1], 'rb').read(), pairs); q = Psin(out)
    assert bytes(q.bdata[0]) == b''.join(struct.pack('<II', *x) for x in pairs) and struct.unpack_from('<II', q.bdata[1], 0x10) == (len(pairs),) * 2, 'the list does not read back'
    open(sys.argv[2], 'wb').write(out)
    print(f'wrote {sys.argv[2]}: {len(pairs)} pairs ' + ', '.join(f'{b:08X}->{e:08X}' for b, e in pairs))

if __name__ == '__main__':
    main()
