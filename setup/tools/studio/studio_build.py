"""Leonida Outfitters: makes the four archives of the studio room from the player's own game files. Installs nothing.
  python studio_build.py --game <game folder> --work <folder> --out <folder> [--vicerpf <vicerpf.exe>] [--bright]
The game folder is only read. Python 3.10+, standard library only; needs vicerpf.exe (default ../vicerpf/) and wssign.exe beside
this file. Exit 0 = four archives in the output folder, equal to the tested ones. Exit 1 = one line "STOP: reason" and none of
the four in the output folder."""
import argparse, hashlib, json, os, shutil, struct, subprocess, sys, tempfile, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import room as R, shellmodel
from gamefile import Src, Stop, Toc, name64, need
BUILD, STAMP, EXE = '1.0.2.1', 1794606036, 'game_scarlett_master.exe'
ARCHIVES = ('leonida_studio_shell.rpf', 'leonida_studio_models.rpf', 'leonida_studio_defs.rpf', 'leonida_studio_maps.rpf')
MAP, SOLID, FRAME = 'ds_23_interior_ds23_har_1_gf_milo_', 'int_igm_1_gfa_bespoke', 'sn27_tat_1'
MAPS, INSIDE, PATTERN = 'levels/americas/map/environment/island_01/city/downtown_south/ds_metadata', 'levels/americas/interiors/instanced/int_igm_interiors', 'int_clt_2_gfa_chnge_room.zdr'
sha = lambda b: hashlib.sha256(b).hexdigest()
def data(name):
    with open(os.path.join(HERE, 'data', name), encoding='utf-8') as f: return json.load(f) if name.endswith('.json') else [l.rstrip('\n').split('\t') for l in f if l.strip() and l[0] != '#']

class Build:
    def __init__(s, game, vicerpf, tmp):
        s.game, s.vicerpf, s.tmp = game, vicerpf, tmp; s.wssign = os.path.join(HERE, 'wssign.exe'); s.exe = os.path.join(game, EXE); s.levels = os.path.join(game, 'levels.rpf'); s.files, s.defs = {}, {}
        # hashes, not names: a player's own name list of vicerpf would change what entries are called
        s.env = dict(os.environ, GAME_EXE=s.exe, VICERPF_NAMES=os.path.join(tmp, 'no-name-list.txt'), VICERPF_PLUGINS=os.path.join(tmp, 'no-plugins'))
        for p in (s.exe, s.levels): need(os.path.isfile(p), f'{os.path.basename(p)} is not in the game folder')
        for p in (s.vicerpf, s.wssign): need(os.path.isfile(p), f'{os.path.basename(p)} is missing from the setup')
        with open(s.exe, 'rb') as f: h = f.read(4096)
        at = struct.unpack_from('<I', h, 0x3C)[0] if h[:2] == b'MZ' else 0; need(0 < at < 4000 and h[at:at + 4] == b'PE\0\0' and struct.unpack_from('<I', h, at + 8)[0] == STAMP, f'the studio room is made for game build {BUILD}, this is another one')
        s.stock = {n: (p, int(size), int(virt), h) for n, p, size, virt, h in data('stock.tsv')}
    def run(s, *a, what):
        r = subprocess.run(a, capture_output=True, cwd=s.tmp, env=s.env, creationflags=0x08004000 if os.name == 'nt' else 0)      # below normal, no window
        need(r.returncode == 0, what + ': ' + ((r.stderr or r.stdout).decode('utf-8', 'replace').strip().splitlines() or ['no message'])[-1][:200]); return r.stdout
    def read(s, name):
        """a stock file, decoded; only the very file the room was tested with is taken"""
        if name not in s.files:
            path, size, virt, h = s.stock[name]; d = s.run(s.vicerpf, 'cat', '--exe', s.exe, s.game + '/' + path, what=f'a game file could not be read ({name})')
            need(len(d) == size and sha(d) == h, f'a game file is not the one of build {BUILD}, a mod may have changed levels.rpf ({name})'); s.files[name] = d, virt or size
        return s.files[name]
    def definition(s, name):
        if name not in s.defs: s.defs[name] = Src(s.read(name)[0], name)
        return s.defs[name]
    def archive(s, out, inner, items, fix=None):
        """items: (entry of the pattern archive[:its pattern], bytes, size of the first block). The rows are copies of the pattern's; fix writes our names in"""
        a = []
        for i, (entry, b, virt) in enumerate(items):
            with open(os.path.join(s.tmp, f'{i}.bin'), 'wb') as f: f.write(b)
            a.append(f'{entry}={i}.bin={virt}')
        s.run(s.wssign, 'make', s.levels, inner, out, *a, what=f'{out} could not be written')
        if fix: s.change(out, fix)
    def change(s, out, fix):
        p = os.path.join(s.tmp, out)
        with open(p, 'rb') as f: d = bytearray(f.read())
        fix(Toc(bytes(d)), d)
        with open(p, 'wb') as f: f.write(d)

def make(b, bright, say):
    room, shell = data('room.json'), data('shell.json'); models = {m: (d, int(f, 16)) for m, d, f in data('models.tsv')}; key = lambda n: f'{name64(n):016x}'
    say('reading the game files'); [b.read(n) for n in b.stock if bright or n != room['bright']['from']]
    say('the shell'); old, virt = b.read(PATTERN); name = b.stock[PATTERN][0].split('/'); entry = name[2][:-4]
    new = shellmodel.build(shell, b.read(shell['frame'] + '.zdr'), {p['material']: b.read(p['material'] + '.zdr') for p in shell['parts']}, virt)
    b.archive('two.rpf', name[1][:-4], [(entry, old, virt), (f'{key(shell["name"])}:{entry}', new, virt)])      # the pattern can only leave in a step of its own
    b.run(b.vicerpf, 'edit', '--exe', b.exe, '--rm', entry + '.zdr', '-o', ARCHIVES[0], 'two.rpf', what='the shell could not be written'); b.change(ARCHIVES[0], shellmodel.own_row(new))
    say('the solid walls'); zbn, zmt = R.collision(room, b.read(SOLID + '.zbn')[0]), R.inside_mesh(room, b.read(SOLID + '.zmt')[0])
    b.archive(ARCHIVES[1], key(INSIDE), [(key(SOLID) + '@6', zbn, len(zbn)), (key(SOLID) + '@11', zmt, len(zmt))], R.solid_rows(room, zbn))
    say('the furniture'); d = R.definition(room, shell, models, b.definition, FRAME, bright); b.archive(ARCHIVES[2], key(INSIDE + '_metadata'), [(key('int_igm_1') + '@74', d, len(d))], R.definition_row(room))
    say('the place on the map'); m, virt = b.read(MAP + '.zmap'); m = R.map_file(room, m, virt); b.archive(ARCHIVES[3], key(MAPS), [(key(MAP) + '@73', m, virt)], R.map_row(room, m, virt))
    say('checking'); want = {(n, v): (int(size), h) for n, v, size, h in data('expected.tsv')}
    for n in ARCHIVES:
        with open(os.path.join(b.tmp, n), 'rb') as f: x = f.read()
        v = 'bright' if bright and n == ARCHIVES[2] else '-'; need((len(x), sha(x)) == want[n, v], f'{n} did not come out as tested')

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ('game', 'work', 'out'): p.add_argument('--' + a, required=True)
    p.add_argument('--vicerpf', default=os.path.join(HERE, '..', 'vicerpf', 'vicerpf.exe')); p.add_argument('--bright', action='store_true', help='the brighter variant of the ceiling lamps'); a = p.parse_args()
    sys.stdout.reconfigure(encoding='utf-8', errors='replace'); t = time.time(); game, work, out = (os.path.abspath(x) for x in (a.game, a.work, a.out)); tmp = None; done = False; made = []
    def say(x): print(f'{time.time() - t:5.1f} s  {x}', flush=True)
    try:
        real = lambda x: os.path.normcase(os.path.realpath(x)); inside = lambda x: (real(x) + os.sep).startswith(real(game) + os.sep); need(not inside(work) and not inside(out), 'the work and output folders must not lie in the game folder')
        for d in (work, out): os.makedirs(d, exist_ok=True)
        for n in ARCHIVES:                               # an older set goes first: what is there at the end is whole
            if os.path.exists(os.path.join(out, n)): os.remove(os.path.join(out, n))
        tmp = tempfile.mkdtemp(prefix='studio-', dir=work); make(Build(game, os.path.abspath(a.vicerpf), tmp), a.bright, say)
        for n in ARCHIVES: made.append(os.path.join(out, n + '.part')); shutil.copyfile(os.path.join(tmp, n), made[-1])
        for n in ARCHIVES: os.replace(os.path.join(out, n + '.part'), os.path.join(out, n)); made.append(os.path.join(out, n))
        done = True; say(f'done: {len(ARCHIVES)} archives in the output folder'); return 0
    except Stop as e: print('STOP: ' + str(e)); return 1
    except KeyboardInterrupt: print('STOP: cancelled'); return 1
    except Exception as e:
        try:
            with open(os.path.join(work, 'studio-build-error.txt'), 'w', encoding='utf-8') as f: traceback.print_exc(file=f)
        except OSError: pass
        print(f'STOP: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else "no message"} (details: studio-build-error.txt in the work folder)'); return 1
    finally:
        if not done:
            for f in made:
                try: os.remove(f)
                except OSError: pass
        if tmp: shutil.rmtree(tmp, ignore_errors=True)
if __name__ == '__main__': sys.exit(main())
