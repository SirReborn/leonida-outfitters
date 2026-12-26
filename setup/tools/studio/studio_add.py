"""Leonida Outfitters: puts the four archives of the studio room (studio_build.py) into the two archives the setup has just built.
  studio_add.py <vicerpf> <exe> <game> <data.rpf> <common.rpf> <work folder> <result.json>      its own process; the lines it prints go to the log
  result.json = {'data': n, 'common': n}: what `vicerpf diff` against the game shows more
  data.rpf    + data/leonida_studio_*.rpf
  common.rpf  data/levels/americas/interiors.meta and area.meta: our lines at the END of the list, every other line stays
All or nothing: with any trouble both files stay as they are, and the plugin shows its own room, as before. A file that holds a studio room of
ours already (an install by hand, or our own file that another mod changed) gets the new archives in place of the old ones and no line twice."""
import json, os, shutil, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
from gamefile import name64
WSSIGN = os.path.join(HERE, 'wssign.exe'); LOW = 0x08004000 if os.name == 'nt' else 0      # below normal, no window
ROOMS, AREA = 'data/levels/americas/interiors.meta', 'data/levels/americas/area.meta'
PLACES = (('data/leonida_studio_shell', ROOMS), ('data/leonida_studio_models', ROOMS), ('data/leonida_studio_defs', ROOMS), ('data/leonida_studio_maps', AREA))
ERRORS = (RuntimeError, OSError, ValueError, KeyError, IndexError, struct.error, subprocess.SubprocessError)
h = lambda n: f'{name64(n):016x}'
def run(*a, exe):
    r = subprocess.run([str(x) for x in a], capture_output=True, creationflags=LOW, env={**os.environ, 'GAME_EXE': exe})
    if r.returncode: raise RuntimeError(((r.stderr or r.stdout).decode('utf8', 'replace').strip().splitlines() or ['no message'])[-1][-300:])
    return r.stdout
def built(vicerpf, game, work):
    """the four archives, made out of the player's own game -> [(entry, file)]"""
    out = os.path.join(work, 'out'); r = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(HERE, 'studio_build.py'), '--game', game, '--work', os.path.join(work, 'build'), '--out', out, '--vicerpf', vicerpf], capture_output=True, creationflags=LOW)
    if r.returncode: raise RuntimeError(((r.stdout or r.stderr).decode('utf8', 'replace').strip().splitlines() or [f'exit {r.returncode}'])[-1].removeprefix('STOP: ')[-300:])
    return [(e, os.path.join(out, e.split('/')[1] + '.rpf')) for e, _ in PLACES]
def listed(old, meta):
    """the list with those of our lines that are not in it yet, at its end"""
    add = [e.encode() for e, m in PLACES if m == meta and b'<filename>platform:/' + e.encode() + b'.rpf</filename>' not in old]
    if old.count(b'</fileList>') != 1: raise ValueError(f'the list {meta.split("/")[-1]} has another form')
    nl = b'\r\n' if b'\r\n' in old else b'\n'; i = old.index(b'</fileList>'); a = old.rfind(b'\n', 0, i) + 1
    if old[a:i].strip(): a = i                          # the end of the list stands behind something else in its line
    return old[:a] + b''.join(nl.join((b'    <Item>', b'      <filename>platform:/' + e + b'.rpf</filename>', b'    </Item>', b'')) for e in add) + old[a:]
def inside(vicerpf, exe, files): return len(files) + sum(len(run(vicerpf, 'ls', '--exe', exe, p, exe=exe).splitlines()) for _, p in files)
def into(vicerpf, exe, game, data, common, work, say=print):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); d1, d2, c2, lists = (os.path.join(work, x) for x in ('without.rpf', 'data.rpf', 'common.rpf', 'common'))
    try:
        cat = lambda p: run(vicerpf, 'cat', '--exe', exe, p, exe=exe); own = os.path.join(game, 'common.rpf'); new = {}; more = 0
        for m in (ROOMS, AREA):
            old = cat(f'{common}/{h(m)}'); t = listed(old, m); more += old == cat(f'{own}/{h(m)}')      # a list the store sign changed already is counted there
            if t != old:
                new[m] = t; p = os.path.join(lists, *m.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'wb') as f: f.write(t)
        files = built(vicerpf, game, work); there = {}
        for e, p in files:
            q = os.path.join(work, 'there.bin'); r = subprocess.run([WSSIGN, 'raw', data, '-', h(e), q], capture_output=True, creationflags=LOW, env={**os.environ, 'GAME_EXE': exe})
            if r.returncode == 0:                           # stored with zeros up to a full block
                with open(p, 'rb') as f, open(q, 'rb') as g: x, y = f.read(), g.read()
                there[e] = y[:len(x)] == x and not y[len(x):].strip(b'\0')
        todo = [(e, p) for e, p in files if not there.get(e)]; old = [e for e, same in there.items() if not same]; base = data
        if old: run(vicerpf, 'edit', '--exe', exe, data, *(x for e in old for x in ('--rm', h(e) + '.rpf')), '-o', d1, exe=exe); base = d1
        if todo: run(WSSIGN, 'add', base, d2, *(f'{e}={p}' for e, p in todo), exe=exe)      # checks itself: found the way the game looks, all other entries byte for byte the same
        if new:
            run(vicerpf, 'repack', '--exe', exe, '--out', c2, common, lists, exe=exe)
            for m, t in new.items():
                if cat(f'{c2}/{h(m)}') != t: raise RuntimeError('a list reads back differently')
        n = inside(vicerpf, exe, files)
    except ERRORS as e:
        say(f'  studio room: left out ({e}); the plugin shows its own room, as before'); shutil.rmtree(work, ignore_errors=True); return {'data': 0, 'common': 0}
    if todo: os.replace(d2, data)
    if new: os.replace(c2, common)
    shutil.rmtree(work, ignore_errors=True)
    say('  studio room: ' + ('in it already' if not todo and not new else f'{len(files)} archives' + (' (in place of older ones)' if there else ''))); return {'data': n, 'common': more}
if __name__ == '__main__':
    if len(sys.argv) != 8: sys.exit(__doc__)
    done = into(*sys.argv[1:7])
    with open(sys.argv[7], 'w', encoding='utf-8') as f: json.dump(done, f)
