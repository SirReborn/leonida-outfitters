"""Can everything we hand out be bought? Every item of the add list and of the record files must have uf_visible,
uf_unlocked and uf_purchasable (= 1, no condition) in the rank 1 award: without purchasable the store says "Currently sold
out", and an outfit whose pieces had purchasable alone could not be bought either.

usage: python buycheck.py <catalog_awards_sp.zmt> <WardrobeStudio_added.txt> [--locked=<ids.txt>] [records.json ...]
--locked: game items left to the game's own unlock rules; counted, not an error."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psin import Psin, u16, u32, u64
from awardwrite import AWARD, LIST_OFF, PAIR_SZ, PAIR_T, STD
from catwrite import load_records


def main():
    p = Psin(open(sys.argv[1], 'rb').read())
    lock = [a[9:] for a in sys.argv[3:] if a.startswith('--locked=')]
    locked = {int(l[:8], 16) for f in lock for l in open(f, encoding='utf-8') if not l.startswith('#')}
    ids = {int(l[:8], 16) for l in open(sys.argv[2], encoding='utf-8') if re.match(r'[0-9A-Fa-f]{8}\b', l)}
    ids |= {r['id'] for _, r in load_records([a for a in sys.argv[3:] if not a.startswith('--locked=')])}
    ok = set()
    for bi, (t, _) in enumerate(p.blocks):
        if t != PAIR_T: continue
        b = p.bdata[bi]
        for o in range(0, len(b), PAIR_SZ):
            if u32(b, o) != AWARD: continue
            _, rb, ro = p.at(u64(b, o + LIST_OFF)); rb = p.bdata[rb]
            for q in range(ro, ro + u16(b, o + LIST_OFF + 8) * 24, 24):
                n = u16(rb, q + 16)
                if not n: continue
                _, fb, fo = p.at(u64(rb, q + 8)); fb = p.bdata[fb]
                have = {(u32(fb, x), fb[x + 4], u32(fb, x + 8)) for x in range(fo, fo + n * 12, 12)}
                if have >= set(STD):
                    ok.add(u32(rb, q))
    dead = sorted(ids - ok - locked)
    print(f'{len(ids)} items, {len(dead)} cannot be bought, {len(ids & locked - ok)} left to the game ' + ' '.join(f'{x:08X}' for x in dead[:10]))
    print('BUY OK' if ids and not dead else 'BUY FAILED')
    sys.exit(0 if ids and not dead else 1)


if __name__ == '__main__': main()
