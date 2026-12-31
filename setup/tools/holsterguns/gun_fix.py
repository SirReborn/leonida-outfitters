"""Leonida Outfitters: three pistols of the game have a wrong holster point (the bone Wpn_Holster in the weapon model), so they stick out of every holster. The point is set right in the player's own files.
  make(cat, out, say) -> [(path in data.rpf, file)]: the changed models, written into the folder `out`; cat(path in data.rpf) -> decoded bytes or None
guns.json holds paths, file hashes, byte places and numbers only, nothing of the game. A pistol of which one file is another than the known one (another game version, another mod) stays as it is, the others are made.
The bone is in the file three times, all three must agree: turn (x y z w) and place, the matrix of the bone, and its inverse."""
import hashlib, json, os, struct
HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = '98531060a2a91c59.rpf'      # models/weapons.rpf
BONE = struct.pack('<I', 0xDA68403A)      # Wpn_Holster


class Unknown(Exception): pass


def guns():
    with open(os.path.join(HERE, 'guns.json'), encoding='utf-8') as f: return json.load(f)['guns']


def patch(b, at, place):
    """b with the holster point at `place` (forward, left, up in metres), no turn. at: where turn, matrix and inverse begin."""
    turn, matrix, inverse = at; b = bytearray(b); x, y, z = place
    if b[turn + 28:turn + 32] != BONE or b[matrix + 60:matrix + 64] != BONE: raise Unknown('the holster point is not where it should be')
    struct.pack_into('<7f', b, turn, 0, 0, 0, 1, x, y, z)                                   # the name of the bone behind it stays
    struct.pack_into('<15f', b, matrix, 1, 0, 0, 0, 0, 1, 0, 4, 0, 0, 1, -3, x, y, z)       # the fourth numbers of an unturned bone are 0, 4, -3 and the name
    struct.pack_into('<16f', b, inverse, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, -z, 0)
    return bytes(b)


def right(b, at, place):
    try: return patch(b, at, place) == b
    except (Unknown, struct.error): return False


def make(cat, out, say=print):
    done = []
    for g in guns():
        try:
            new = []
            for n, f in g['files'].items():
                b = cat(f"{FOLDER}/{f['entry']}")
                if b is None: raise Unknown(f'{n} is not there')
                if hashlib.sha256(b).hexdigest() != f['sha256']:
                    if right(b, f['at'], g['place']): continue      # our own, from an install before
                    if any(right(b, f['at'], p) for p in g.get('before', ())): new.append((f['entry'], patch(b, f['at'], g['place']))); continue      # ours too, at a place we have changed since
                    raise Unknown(f'{n} is another file than the one this was made for')
                new.append((f['entry'], patch(b, f['at'], g['place'])))
        except Unknown as e: say(f"  pistols in holsters: {g['name']} stays as it is ({e})"); continue
        for n, b in new:
            p = os.path.join(out, FOLDER, n); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f: f.write(b)
            done.append((f'{FOLDER}/{n}', p))
    if done: say(f'  pistols in holsters: {len(done)} models set right')
    return done
