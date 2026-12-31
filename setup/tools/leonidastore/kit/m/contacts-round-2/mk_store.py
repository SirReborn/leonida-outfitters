"""mk_store.py <list.tsv> <out.ttpf>: draws the pictures of the list (draw.py) and puts them all into ONE store of ours. Reads the game folder, writes only here.
The block format (BC7 sRGB, 512 x 512, small levels, 4 KiB tiles) is written by vicerpf: our picture takes the place of one of the 6 pictures of that kind in a COPY of the game's small ped store;
then only OUR pictures are taken out of the copy, under names of our own. Nothing of the game's stays in the result (checked)."""
import os, sys, shutil, struct, subprocess, hashlib
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lenslib as Z, draw
sys.path.insert(0, Z.H + '../release-2.3-2/setup/tools/psinw'); import ttpfbig; from scenewrite import name64
V, G = '@V@', '@G@'; SMALL = 'pack/core_restofworld/data/ttdb/peds/ttdb_peds.ttpf'
D0, D1, HIGH, D3 = 0x507FC1FF, 0x220031B, 1154 << 21, 0x15000F5      # the descriptor of the game's own eye picture 8099eba2b7539442 (Lucia's), read 12-25
def read(p, want=None):
    "ttpfbig.read for a ped store: there a descriptor has high bits in its third and fourth number. {name: (d0, d1, d2 high, d3, chunks)}"
    f, vs, w, ver, ex, D, N, X_ = ttpfbig.head(p); vp = [(x >> 30) & 0x3fffff for x in w]; starts = sorted({d[2] & 0x1fffff for d in D}) + [vp[-1]]; out = {}
    for d, h in zip(D, N):
        if want and h not in want: continue
        a = d[2] & 0x1fffff; b = starts[starts.index(a) + 1]; C = []
        for i in range(1, len(w) - 1):
            if a <= vp[i] < b: o = (w[i] & 0xffffff) << 8; e = (w[i + 1] & 0xffffff) << 8; f.seek(o); C.append(((w[i] >> 26) & 15, vp[i + 1] - vp[i], f.read(e - o)[:e - o - (w[i] >> 52)]))
        out[h] = (d[0], d[1], d[2] & ~0x1fffff, d[3], C)
    f.close(); return out
def write(path, T):
    ttpfbig.write(path, [(h, t[0], t[1], t[4]) for h, t in T.items()]); b = bytearray(open(path, 'rb').read()); at = (struct.unpack_from('<Q', b, 0x10)[0] & 0xffffff) << 8
    for i, h in enumerate(sorted(T)): o = at + 16 + 16 * i; d2, d3 = struct.unpack_from('<2I', b, o + 8); assert d2 >> 21 == 0 and d3 == 0; struct.pack_into('<2I', b, o + 8, d2 | T[h][2], T[h][3])
    open(path, 'wb').write(b); assert read(path) == {h: t for h, t in T.items()}, 'reads back otherwise'
def main(lst, out):
    P = [d for d in Z.read(lst) if d['route'] == 'picture']; W = Z.H + 'work_store/'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); draw.main(W + 'png', lst)
    small = read(f'{G}/{SMALL}'); slots = sorted(h for h, t in small.items() if t[0] == D0 and t[1] | 8 == D1 and (t[2], t[3]) == (HIGH, D3)); print(len(slots), 'places of the eye pictures\' kind in the small store'); T = {}
    for k in range(0, len(P), len(slots)):
        rel = 'pack/t/ttdb_peds.ttpf'; part = P[k:k + len(slots)]; [shutil.rmtree(W + x, ignore_errors=True) for x in ('game', 'src', 'packed')]
        os.makedirs(W + 'game/pack/t'); os.makedirs(W + 'src/' + rel); shutil.copyfile(f'{G}/{SMALL}', f'{W}game/{rel}')
        for d, s in zip(part, slots): shutil.copy(f'{W}png/{Z.picture(d["key"])}.png', f'{W}src/{rel}/{s:016x}.png')
        r = subprocess.run([V, 'mod', 'pack', '--exe', G + '/game_scarlett_master.exe', '-o', W + 'packed', W + 'game', W + 'src'], capture_output=True, text=True, errors='replace', creationflags=0x4000)
        if r.returncode: sys.exit('vicerpf: ' + (r.stdout + r.stderr)[-600:])
        got = read(f'{W}packed/{rel}', set(slots))
        for d, s in zip(part, slots): assert got[s][4] != small[s][4]; T[name64(Z.picture(d['key']))] = (D0, D1, HIGH, D3, got[s][4])
    theirs = {hashlib.sha256(c[2]).digest() for t in small.values() for c in t[4]}; assert not any(hashlib.sha256(c[2]).digest() in theirs for t in T.values() for c in t[4]), 'a piece of the game is in our store'
    write(out, T)
    # read back with vicerpf, a reader of its own: the same picture as drawn?
    shutil.rmtree(W + 'back', ignore_errors=True); r = subprocess.run([V, 'convert', '--exe', G + '/game_scarlett_master.exe', out, '-o', W + 'back'], capture_output=True, text=True, errors='replace'); assert not r.returncode, r.stdout + r.stderr
    back = {f[:16].lower(): os.path.join(a, f) for a, _, F in os.walk(W + 'back') for f in F if f.endswith('.png')}; assert len(back) == len(P), (len(back), r.stdout[-300:])
    for d in P:
        h = '%016x' % name64(Z.picture(d['key'])); f = back.get(h) or back[bytes.fromhex(h)[::-1].hex()]; a, b = (np.asarray(Image.open(x).convert('RGBA')).astype(int) for x in (f'{W}png/{Z.picture(d["key"])}.png', f)); e = np.abs(a - b); t = T[int(h, 16)]
        print(f'  {d["key"]}: {h}, difference to the drawing mean {e.mean():.2f}, 99.9 % under {np.percentile(e, 99.9):.0f} of 255, {sum(len(c[2]) for c in t[4])} bytes stored, {len(t[4])} chunks'); assert e.mean() < 3
    [shutil.rmtree(W + x, ignore_errors=True) for x in ('game', 'src', 'packed')]; print(out, len(T), 'pictures,', os.path.getsize(out), 'bytes, sha256', hashlib.sha256(open(out, 'rb').read()).hexdigest()[:12])
if __name__ == '__main__': main(*sys.argv[1:])
