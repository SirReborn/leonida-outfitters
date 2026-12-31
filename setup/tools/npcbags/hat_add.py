"""Leonida Outfitters: hats modelled by us, made into clothing files on the player's PC. hats.json holds our own points, triangles and names (hats\\<file>.z)
and, for each file, which hat of the game lends the structure part (skeleton, shader, header tables) and which of its words become ours. No bytes of the game are shipped.
row = an entry of metapeds_b.rpf with the same size of the structure part: its archive row is the pattern of ours.
A shell with another hash leaves that hat out. Standard library only. Called by prop_build.make(): the hats go into the same archive and the same model list as the bags of the street."""
import base64, hashlib, json, os, struct, zlib
from h64 import name64
HERE = os.path.dirname(os.path.abspath(__file__))
def build(cat, f):
    src = cat(f['archive']); v = f['virtual']
    if hashlib.sha256(src).hexdigest() != f['sha256']: raise ValueError('its shell is another file')
    s = bytearray(src[:v]); w = zlib.decompress(base64.b64decode(f['words']))
    for i in range(0, len(w), 8): o, x = struct.unpack_from('<II', w, i); struct.pack_into('<I', s, o, x)
    with open(os.path.join(HERE, 'hats', f['points']), 'rb') as h: d = bytes(s) + zlib.decompress(h.read())
    if hashlib.sha256(d).hexdigest() != f['made']: raise ValueError('it came out differently')
    return d
def into(cat, work, args, models, say):
    with open(os.path.join(HERE, 'hats.json'), encoding='utf-8') as h: J = json.load(h)
    n = 0
    for name, r in J['hats'].items():
        try: files = {s: build(cat, f) for s, f in r['files'].items()}
        except (RuntimeError, ValueError, OSError, zlib.error) as e: say(f'  hat {name}: left out ({e})'); continue
        for s, d in files.items():
            h = '%016x' % name64(name + s); p = os.path.join(work, h + '.zdd')
            with open(p, 'wb') as g: g.write(d)
            args.append(f"{h}:{r['files'][s]['row']}={p}={r['files'][s]['virtual']}")
        models.append((name, J['tags'][r['who']])); n += 1
    say(f'  hats of ours: {n} made')
