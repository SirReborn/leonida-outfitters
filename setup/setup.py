"""Leonida Outfitters Setup (version 12.0, unreleased): builds the Leonida Outfitters content pack from YOUR game files.
Pack content: round 21 (16,815 added pieces and 2,387 outfits in the game's own wardrobe pages, reviewed names and
sections, camera tags, pools CClothingItem 40,000 / unlock flags 65,000), and the salon and tattoo pages (4,497 hairstyles, colours,
make-up, nails, piercings, grillz and tattoos with tabs, tiles and camera places; recipe/salon, step "salon").

Nothing of the game is shipped with Leonida Outfitters. This script reads the files it needs out of your own game,
adds Leonida Outfitters's pieces, sections, names and prices to them (the folder `recipe` holds only those additions:
item ids, template ids, our own names and prices, our own tile pictures), checks the result the same way our own builds are checked, and
writes the finished pack. Run it once, and again after a Leonida Outfitters update or a game update.

    python setup.py check     --game <game folder>
    python setup.py build     --game <game folder> --out <output folder> [--mods <mods folder>] [--work <folder>]
                              [--keep-work] [--skip step,...] [--only step,...] [--pause-rows Row,...]
                              [--layer-row auto|on|off] [--changed-game stop|merge]
                              [--on-conflict stop|theirs|ours] [--choose <name>=theirs|ours|stop,...]
    python setup.py steps     (lists the build steps)
    python setup.py find      (shows the mods and game folders it would use; changes nothing)

--mods / --game may be left out: the setup looks for them (the folder it sits in if ViceHook.dll is there, a
running larp.exe / vodka.exe, VODKA's registry key and launcher config, %LOCALAPPDATA%\\larp\\mods; the game folder from
LarpCity's game-dir.txt or VODKA's paths.gameDir), shows what it found and asks (--yes: no question).
    python setup.py install   --game <game folder> --mods <mods folder> --from <output folder> [--force]
    python setup.py uninstall --game <game folder> --mods <mods folder>

check      the game is the supported build (every input read and hashed); nothing is written.
build      makes the pack in <output folder>: pack/wardrobe000/... (goes into <game>/pack/wardrobe000) and
           mods/... (goes into the mods folder: rpf/data.rpf, rpf/common.rpf, WardrobeStudio_added.txt). Then
           verifies it (setup.log, manifest.json in the output folder). The build is a list of steps (`steps`);
           with a kept work folder a step can be skipped or run alone. --mods: one pause-menu row per mod found
           there (Leonida Outfitters, Animations, World Builder; recipe/pause/rows.json). After adding or removing
           a mod: build --keep-work ... --only merge,pause,pack,verify,manifest, then install again.
           --layer-row: LarpCity's own "LARP settings" pause row (LarpCity v1.4+ patches the game's pause flow for
           it). auto (default): made when <mods>\\..\\bin\\larp.exe holds the layer's pause-row code; on / off force it.
           The pause list holds at most 11 rows (it does not scroll): Map, Game, Store, Help, Photo Studio, Settings,
           [LARP settings], Leonida Outfitters, Animations, World Builder.
           Other mods (merge.py): a data.rpf / common.rpf / script.rpf of another mod in the mods folder is merged with ours. One that
           was changed in the game folder itself is merged with --changed-game merge (default: stop and say so). What
           cannot be merged stops the build (--on-conflict stop); --choose decides it by name: pause, gameconfig,
           swatches, dlclist, scenes, data, common, script.
install    copies a built output into the game and the mods folder, after a backup of every file it replaces.
           The game must be closed. Files of another mod that the build merged are backed up and replaced. Refuses when
           another mod has other files of the same name (--force: back them up and replace them anyway).
uninstall  puts back exactly what install found (from its backup) and removes what it added.

Needs Python 3.10+ (standard library only) and tools/vicerpf/vicerpf.exe (MIT). All paths are relative to this
folder; the log names the game, mods, output and work folders only as <game>, <mods>, <out>, <work>.
"""
import argparse, concurrent.futures, datetime, hashlib, json, os, re, shutil, stat, struct, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)      # python -I and the Python of the download leave it out
sys.dont_write_bytecode = True
import merge

TOOLS = os.path.join(HERE, 'tools', 'psinw')
VICERPF = os.path.join(HERE, 'tools', 'vicerpf', 'vicerpf.exe')
RECIPE = os.path.join(HERE, 'recipe')
# The sign of our store on Ocean Beach (Immersive version): '' = off, 'A' = one line, 'C' = two large lines; the marks on the
# glass and the letters behind the desk have a switch of their own. Made out of the player's own models; what is unknown is
# left out and the store stays. The other three branches of the shop keep their old letters.
LEAVE_OUT = set()                      # add-ons the player does not want: 'backpacks', 'sign' (recipe/addons.json; easy.py fills it)
GENTLE = False                         # the second try after a tool ran out of memory or crashed: one thing at a time
STORE_SIGN, STORE_GLASS, STORE_DESK = os.environ.get('WS_STORE_SIGN', 'A'), *(os.environ.get(x, '1') == '1' for x in ('WS_STORE_GLASS', 'WS_STORE_DESK'))
SIGN_TOOLS = os.path.join(HERE, 'tools', 'storesign')
SUPPORTED = os.path.join(HERE, 'supported.json')
EDITION = 'wardrobe-studio'            # the version of the mod that an install without a named one is
IMMERSIVE = 'immersive'
IMMERSIVE_MENU = 'immersive-menu'      # Immersive, and our pages in the pause menu at the store prices
WITH_STORES = (IMMERSIVE, IMMERSIVE_MENU); WITH_PAGES = (EDITION, IMMERSIVE_MENU)
EDITIONS = {EDITION, *WITH_STORES}     # the versions the steps below can build; recipe/versions.json says which ones this download holds
# The files in mods\\ of the download that only one version installs (the others are for all of them): outfits found in the world
WORLD_PLUGIN, WORLD_PLACES = 'WorldOutfits.asi', 'WorldOutfits_places.txt'
ONLY = {i: (WORLD_PLUGIN, WORLD_PLACES) for i in WITH_STORES}
WORLD_WRITES = ('WorldOutfits.log', 'WorldOutfits.state')      # the plugin writes them beside itself
EXE = 'game_scarlett_master.exe'
# Every entry is asked for by its hash. A player who uses vicerpf too can have a name list (and plugins) of their own in
# %LOCALAPPDATA%\vicerpf; with it the entries show under their names and none is found. So: never read theirs.
os.environ['VICERPF_NAMES'] = os.path.join(HERE, 'no-name-list.txt')
os.environ['VICERPF_PLUGINS'] = os.path.join(HERE, 'no-plugins')
SETUP_VERSION = 'ws-setup 12.0 (unreleased)'
LANGS = ['american', 'brazilian', 'chinesesimp', 'chinesetrad', 'french', 'german', 'italian', 'japanese', 'korean',
         'mexican', 'polish', 'russian', 'spanish']

# Every game input: where it is read from (game-relative archive path + entry, by name64 hash: no name list needed).
# kind: cat = one entry decoded; extract = a nested archive as a standalone file; file = a whole game file;
#       convert = an entry converted to XML / JSON by vicerpf.
S000 = 'pack/story000/story000.rpf'
INPUTS = [
    # name               kind       archive                                  entry (name64 path inside it)
    ('catalog_rpf',      'extract', S000,                                    'f2ff6f6f5c5564c9'),  # data/itemdatabase/catalog_sp.rpf
    ('shop_rpf',         'extract', S000,                                    '382bc5c70ead9405'),  # catalog_shop_sp.rpf
    ('price_rpf',        'extract', S000,                                    'ed36eebb771017a2'),  # catalog_price_sp.rpf
    ('awards_rpf',       'extract', S000,                                    'eebba2e726efdce9'),  # catalog_awards_sp.rpf
    ('unlocks_zmt',      'cat',     S000,                                    '4eb207b7227d3a40.zmt'),  # catalog_unlocks_sp.zmt
    ('text_story_global','convert', S000,                                    '4c1f373f979f756c.rpf/6f8b837490cf9fb5.zldbmt'),  # american_story000 / global_story000
    ('text_story_menu',  'convert', S000,                                    '4c1f373f979f756c.rpf/a695f57233a3c41b.zldbmt'),  # american_story000 / idb_shop_menu_story000
    ('text_final_global','convert', 'data.rpf',                              '8410e9bb60b98d7e.rpf/0691181643bace08.zldbmt'),  # american_final / global
    ('text_final_menu',  'convert', 'data.rpf',                              '8410e9bb60b98d7e.rpf/5d9e90b6d1695111.zldbmt'),  # american_final / idb_shop_menu
    ('swatches_zmt',     'cat',     'data.rpf',                              '6ab81b1b19b674e2.zmt'),  # data/dynamic_art/shop_swatches.zmt
    ('gameconfig_zmt',   'cat',     'data.rpf',                              '2a226ee66a346dc0.zmt'),  # data/gameconfig.zmt
    ('pause_xml',        'convert', 'data.rpf',                              '7586dd004de05e68.rpf/5e9d2ab23d800c3a.zmt'),  # ui_content / pause_menu_main
    ('kits_zmt',         'cat',     'packs.rpf',                             'f06b207fe115dd02.zmt'),  # packs/base/data/character_kits_streamed.zmt
    ('kits_rpf',         'extract', 'packs.rpf',                             'f06b207fe115dd02'),  # character_kits_streamed.rpf (the .zkit files)
    ('minigame_lang_rpf','extract', 'pack/shared_minigame000/shared_minigame000.rpf', '01ef8ac24f7008a2'),  # american_minigame000.rpf
    ('asset_list_zmt',   'cat',     'packs.rpf',                             '51f33ce3ed551426.zmt'),  # a list of the game's body pictures: only its form is used
    ('data_rpf',         'file',    'data.rpf',                              None),
    ('common_rpf',       'file',    'common.rpf',                            None),
]
# read for the Immersive version only: the store scenes and the places on the map
INPUTS_IMMERSIVE = [
    ('script_rpf',       'file',    'script.rpf',                            None),
    ('blips_rpf',        'extract', S000,                                    'adb7eb2135e25386'),  # levels/americas/worldblips.rpf
]
# the areas of our own store (recipe/zones): only the form of three small game files is read, the numbers are ours. Off without the file "on"
ZONES_ON = os.path.exists(os.path.join(RECIPE, 'zones', 'on'))
if ZONES_ON:
    INPUTS += [('zones_shapes', 'cat', 'levels.rpf', 'eb2d6d2681ac8a78.rpf/08d33b1d03a31500.zmt'), ('zones_layers', 'cat', S000, '762780dad8952e49.rpf/1f7b1660e3f3afbb.zmt'),
               ('zones_manifest', 'cat', S000, '762780dad8952e49.rpf/00276b8278fbf69d.zmt'), ('zones_base', 'extract', S000, 'adb7eb2135e25386')]
SCENES = merge.SCENES                # in script.rpf: levels/americas/script/parseddata_final.rpf, one entry per store
E_PLACES, E_PLACES2 = '7770a5c1e0538492.zmt', 'd280e9825fb12112.zmt'     # in worldblips.rpf: discovery.zmt, and one we leave out
# entries inside the extracted archives
E_CAT, E_SHOP, E_PRICE, E_AWARDS = '9db3b26141d4e80c.zmt', '09ff881e99295558.zmt', 'a2c9cfc80e5f57ee.zmt', '98e43f814d342b84.zmt'
E_MG_LIST, E_MG_TEMPLATE = 'a90581f07a79dca2.zmt', '8b258a3721bc8e23.zldbmt'   # textdatabases_minigame000, global_minigame000
E_NAMES, E_MENU, E_LIST, E_COSMETIC = 'b72d25328a77c746.zldbmt', 'e0cfd837c2d011ec.zldbmt', '19c2dc1d0956511c.zmt', 'd2562f2b4cc450a2.zldbmt'  # our four lang entries
E_GLOBAL = '016d2c87be034465.zldbmt'       # a fifth in the Immersive version: names of stores on the map (global_wardrobe000)
# what a piece's own tile is made from: data/pedgarmentpresets_v2.zmt and data/decoration_presets.zmt in the game's data.rpf
TILE_DATA = [('garment_presets.zmt', '4cea80659ef19fb7.zmt'), ('print_presets.zmt', '1b7970fced1dfae8.zmt')]
WS_TEXTURE = '13B81404B91CB06B'   # name64 of ws_tile_default (our picture in pack ttdb_ui.ttpf)


class Fail(Exception):
    advice = ''      # what the player can do about it; easy.py shows it below the message
    guess = False    # the advice is a general one: build() puts a better one in its place when it knows more


class Conflict(Fail):
    """Files that are there already and are not ours (.files: their labels); nothing was changed."""
    files = ()


def editions():
    """The versions of the mod in this download, in order: {'id', 'name', 'about': [lines], 'needs': [paths in recipe]}. One counts only
    when the steps can build it and all its recipe files are there; easy.py asks which one only when there are two or more."""
    p = os.path.join(RECIPE, 'versions.json')
    if not os.path.isfile(p): return [{'id': EDITION, 'name': edition_name(EDITION), 'about': []}]
    with open(p, encoding='utf-8') as f: all_ = json.load(f)['versions']
    mods = os.path.join(os.path.dirname(HERE), 'mods')      # not there in the source folder: then only the recipe counts
    return [v for v in all_ if v['id'] in EDITIONS and all(os.path.exists(os.path.join(RECIPE, *n.split('/'))) for n in v.get('needs', []))
            and (not os.path.isdir(mods) or all(os.path.isfile(os.path.join(mods, f)) for f in ONLY.get(v['id'], ())))]


def edition_name(i): return 'Immersive + Pause Menu' if i == IMMERSIVE_MENU else i.replace('-', ' ').title()


class Log:
    def __init__(s):
        s.lines, s.subst, s.f = [], [], None
        s.echo = lambda t: print(t, flush=True)      # easy.py shows only its own progress lines

    def redact(s, t):
        t = str(t)
        low = t.lower() if t.isascii() else None     # some tools write 12 MB: a plain search first, the slow one only if it finds something
        for a, b in s.subst:
            for v in {a, a.replace('\\', '/'), a.replace('/', '\\')}:
                if low is not None and v.isascii() and v.lower() not in low: continue
                t = re.sub(re.escape(v), b.replace('\\', '\\\\'), t, flags=re.I)
        return t

    def __call__(s, *a):
        t = s.redact(' '.join(str(x) for x in a))
        s.echo(t)
        s.lines.append(t)
        if s.f: s.f.write(t + '\n'); s.f.flush()

    def open(s, path, append=False):
        s.f = open(path, 'a' if append else 'w', encoding='utf-8', newline='\n')
        for l in s.lines: s.f.write(l + '\n')


log = Log()


def setup_subst(**dirs):
    pairs = [(os.path.abspath(v), f'<{k}>') for k, v in dirs.items() if v]
    pairs += [(HERE, '<setup>')]
    for env, tag in (('USERPROFILE', '<user>'), ('LOCALAPPDATA', '<localappdata>'), ('TEMP', '<temp>')):
        if os.environ.get(env): pairs.append((os.environ[env], tag))
    log.subst = sorted(pairs, key=lambda p: -len(p[0]))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def pe_timestamp(path):
    with open(path, 'rb') as f: d = f.read(0x400)
    o = struct.unpack_from('<I', d, 0x3C)[0]
    assert d[o:o + 4] == b'PE\0\0'
    return struct.unpack_from('<I', d, o + 8)[0]


def tool_name(args):
    return os.path.basename(next((a for a in args[1:] if str(a).endswith('.py')), args[0]) if args[0] == sys.executable else args[0])


def crash_code(code):
    """'0xC0000005' and its kind if Windows ended the program because it crashed; '' if it ended by itself."""
    code &= 0xFFFFFFFF
    return f'0x{code:08X}' if 0xC0000000 <= code < 0xD0000000 and code != 0xC000013A else ''     # ...13A: Ctrl+C


def damaged_files():
    """The installer's own files that differ from SHA256SUMS.txt of the download (nothing to compare with: none)."""
    root = os.path.dirname(HERE); bad = []
    try: lines = open(os.path.join(root, 'SHA256SUMS.txt'), encoding='utf-8').read().splitlines()
    except OSError: return bad
    for l in lines:
        want, _, name = l.partition(' *')
        if not name.startswith('setup/'): continue
        try: same = sha256(os.path.join(root, name)) == want.lower()
        except OSError: same = False
        if not same: bad.append(name)
    return bad


CRASHED = []        # our tools that Windows ended in this run


def odd_error(r):
    """The last line of a Python error that is no message of ours ('' = none): a tool of ours fell over instead of saying what is wrong."""
    t = (r.stderr or '').strip().splitlines()
    return t[-1] if any(l.startswith('Traceback (most recent call last)') for l in t) else ''


def odd_fail(tool, r):
    """The Fail for such an error (GitHub issue 40). A damaged file of the download or a PC that is not stable shows up like this
    too, not only as a crash: compare our files first, and give the advice for a crash when a tool crashed before in this run."""
    err = odd_error(r); bad = damaged_files()
    log('\n'.join('    ' + l for l in r.stderr.strip().splitlines()[-14:]))
    if bad or (CRASHED and not err.startswith('AssertionError')): return crash_fail(tool, CRASHED[-1] if CRASHED else err, bad)
    e = Fail(f'{tool} failed ({r.returncode}): {log.redact(err)}')
    e.advice = ('Your game was not changed. Extract the zip again into a new folder and run Install.bat there.\n'
                'If it stops again, report it on the GitHub page and add Install.log: it says where it went wrong.')
    e.guess = True
    return e


# words of our tools, and the numbers of Windows, whose own texts are translated: 8 / 14 memory, 1455 page file
NO_MEMORY = re.compile(r'out of memory|\bMemoryError\b|memory allocation of \d+ bytes failed|\(os error (?:8|14|1455)\)|\[WinError (?:8|14|1455)\]', re.I)


def memory_fail(tool, r):
    """The Fail for a tool that got no more memory from Windows, else None. Only its last lines count: that is where it says why it stopped."""
    said = [l for x in (r.stderr, r.stdout) if isinstance(x, str) for l in x.strip().splitlines()[-3:]]
    if not any(NO_MEMORY.search(l) for l in said): return None
    e = Fail(f'{tool} stopped because the PC ran out of memory'); e.gentle = True
    e.advice = ('Your game was not changed. The installer needs about 3 GB of free memory.\n'
                'Close other programs, above all the browser, and run Install.bat again.\n'
                'If it stops again, restart the PC first. If you turned off the page file of Windows or made it smaller, let Windows manage it again.')
    return e


def crash_fail(tool, code, bad=None):
    """Our tools are the same on every PC, so a crash comes from the download or the PC: say which, and what helps."""
    if bad is None: bad = damaged_files()
    if bad:
        for b in bad: log(f'  damaged or missing: {b}')
        e = Fail(f'{len(bad)} of the installer\'s own files are damaged or missing, for example {bad[0]}')
        e.advice = ('Your game was not changed. Extract the zip again into a new folder and run Install.bat there.\n'
                    'If it stops again, download the zip again. Your antivirus may also have blocked the file: look in its history.')
        return e
    e = Fail(f'{tool}, a program of this installer, crashed ({code})'); e.gentle = True
    e.advice = ('Your game was not changed. The installer\'s files are complete, so the cause is most likely on this PC.\n'
                'Try these, one at a time:\n'
                '  1. Restart the PC, close other programs and run Install.bat again.\n'
                '  2. Look in the history of your antivirus. It may have blocked a file in this folder.\n'
                '  3. If your processor or memory is overclocked (XMP and EXPO count too), try once at normal speed.')
    if not os.path.isfile(os.path.join(os.path.dirname(HERE), 'SHA256SUMS.txt')):
        e.advice = e.advice.replace(' The installer\'s files are complete, so the cause is most likely on this PC.', '')
    return e


def missing_fail(lost):
    """The Fail for files of the installer that are not there (an unzip that was not complete, or an antivirus)."""
    for p in lost: log(f'  missing: {p}')
    e = Fail(f'{lost[0]}, a file of the installer, is missing' if len(lost) == 1 else f'{len(lost)} files of the installer are missing, for example {lost[0]}')
    e.advice = ('Your game was not changed. Extract the whole zip again into a new folder with a short name and run Install.bat there.\n'
                f'If {"the file goes" if len(lost) == 1 else "files go"} missing again, your antivirus may have removed {"it" if len(lost) == 1 else "them"}: look in its history.')
    return e


def missing_tools(args):
    """Our own programs in a command line (the one that is started, its script, and those it is given to use) that are not there."""
    top = os.path.join(HERE, 'tools') + os.sep; out = []
    for a in args:
        if not str(a).lower().endswith(('.py', '.exe')): continue
        p = os.path.abspath(a)
        if (p.startswith(top) or a == args[0]) and not os.path.isfile(p): out.append(os.path.relpath(p, os.path.dirname(HERE)).replace(os.sep, '/') if p.startswith(HERE + os.sep) else os.path.basename(p))
    return out


def missing_files():
    """All files of the setup folder that SHA256SUMS.txt of the download names and that are not there. Only a look at the names, so it takes no time."""
    root = os.path.dirname(HERE)
    try:
        with open(os.path.join(root, 'SHA256SUMS.txt'), encoding='utf-8') as f: names = [l.partition(' *')[2] for l in f.read().splitlines()]
    except OSError: return []
    return [n for n in names if n.startswith('setup/') and not os.path.isfile(os.path.join(root, *n.split('/')))]


def start(args, again=True, **kw):
    """subprocess.run for our tools. One that crashes is run once more (again=False: not, its input may be half written).
    That hides nothing: the steps checks and verify go over every finished file."""
    for last_try in ((False, True) if again else (True,)):
        lost = missing_tools(args)      # before every start: an antivirus can take a file away in the middle of the install
        if lost: raise missing_fail(lost)
        r = subprocess.run(args, **kw)
        code = crash_code(r.returncode)
        if not code: return r
        CRASHED.append(code)
        log(f'  {tool_name(args)} crashed ({code})' + ('' if last_try else ', it is run once more'))
        f = kw.get('stdout')
        if hasattr(f, 'truncate'): f.seek(0); f.truncate()
    raise memory_fail(tool_name(args), r) or crash_fail(tool_name(args), code)


def run(args, out=None, cwd=None, ok=(0,), env=(), again=True):
    """Run a tool; its output goes to the step log file `out` (redacted). Fails on a non-zero exit."""
    go = lambda: start(args, again, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8', **dict(env)))
    r = go()
    # a tool of the step checks may end with 1 (ok), but not because it fell over: that is no verdict. AssertionError = a check of ours: the same again
    fell = lambda: r.returncode and odd_error(r) and not odd_error(r).startswith('AssertionError')
    if again and fell():
        log(f'  {tool_name(args)} stopped with an error ({log.redact(odd_error(r))}), it is run once more'); r = go()
    text = r.stdout + (('\n' + r.stderr) if r.stderr.strip() else '')
    if out:
        with open(out, 'a', encoding='utf-8', newline='\n') as f: f.write(log.redact(text))
    if r.returncode not in ok or fell():
        e = memory_fail(tool_name(args), r)
        if e: log('\n'.join('    ' + l for l in text.strip().splitlines()[-3:])); raise e
        if odd_error(r): raise odd_fail(tool_name(args), r)
        raise Fail(f'{tool_name(args)} failed ({r.returncode}): '
                   + log.redact(text.strip().splitlines()[-1] if text.strip() else ''))
    return text


def py(tool, *args, out=None, ok=(0,), env=(), again=True):
    # -X utf8: with -I Python ignores PYTHONIOENCODING, and a folder name in other letters would stop the script
    return run([sys.executable, '-I', '-X', 'utf8', os.path.join(TOOLS, tool)] + [str(a) for a in args], out=out, ok=ok, env=env, again=again)


def draft(tool, *args, **kw):
    """py() for a file that only our own next tool reads: its checksum (a slow loop over every byte) is left open. The
    last tool of each chain runs with py() and writes the real one, and step_checks works every one of them out again:
    a finished file made with draft() by mistake fails there."""
    return py(tool, *args, env={'WS_DRAFT': '1'}, **kw)


def vicerpf(exe, *args, out=None):
    return run([VICERPF] + [str(a) for a in args[:1]] + ['--exe', exe] + [str(a) for a in args[1:]], out=out)


# ------------------------------------------------------------------------------------------------------------ inputs
def find_one(folder, suffix):
    hits = [os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.lower().endswith(suffix)]
    if len(hits) != 1: raise Fail(f'expected one {suffix} under {folder}, found {len(hits)}')
    return hits[0]


def supported():
    with open(SUPPORTED) as f: return json.load(f)


def other_version(exe):
    """The Fail for another version of the game, None for ours. Asked first: our tools read the archives with this exe."""
    ts, sup = pe_timestamp(exe), supported()
    log(f'game exe: PE timestamp {ts} (supported: {sup["pe_timestamp"]}, build {sup["build"]})')
    if ts == sup['pe_timestamp']: return None
    e = Fail(f'NOT SUPPORTED: your game is another version than {sup["build"]}, the one this Leonida Outfitters was made for')
    e.advice = 'Nothing was changed. If your game was updated, wait for a Leonida Outfitters update. If your game is older, update it first.'
    return e


def extract_inputs(game, wg, edition=EDITION, any_version=False):
    """Read every input out of the game into <work>/game; returns name -> path."""
    exe = os.path.join(game, EXE)
    if not os.path.isfile(exe): raise Fail(f'{EXE} not found in the game folder')
    old = None if any_version else other_version(exe)
    if old: raise old
    os.makedirs(wg, exist_ok=True)
    got = {'exe': exe}

    def read_one(name, kind, arch, src, entry):
        if kind == 'file':
            got[name] = src
        elif kind == 'cat':
            p = os.path.join(wg, name + os.path.splitext(entry)[1])
            with open(p, 'wb') as f:
                r = start([VICERPF, 'cat', '--exe', exe, f'{src}/{entry}'], stdout=f, stderr=subprocess.PIPE)
            if r.returncode or os.path.getsize(p) == 0: raise Fail(f'could not read {arch}/{entry}')
            got[name] = p
        elif kind == 'extract':
            d = os.path.join(wg, name)
            shutil.rmtree(d, ignore_errors=True)
            vicerpf(exe, 'extract', '-o', d, '-p', f'*{entry}*', src)
            got[name] = find_one(d, entry + '.rpf')
            if name == 'kits_rpf':   # the .zkit files inside it
                z = os.path.join(wg, 'zkits')
                shutil.rmtree(z, ignore_errors=True)
                vicerpf(exe, 'extract', '-o', z, got[name])
                got['zkits_dir'] = os.path.dirname(find_one(z, '710955afaa454943.zkit'))
        elif kind == 'convert':
            d = os.path.join(wg, name)
            shutil.rmtree(d, ignore_errors=True)
            vicerpf(exe, 'convert', '-o', d, f'{src}/{entry}')
            got[name] = find_one(d, '.json' if entry.endswith('.zldbmt') else '.xml')

    for name, kind, arch, entry in INPUTS + (INPUTS_IMMERSIVE if edition in WITH_STORES else []):
        src = os.path.join(game, arch)
        if not os.path.isfile(src): raise Fail(f'game file missing: {arch}')
        try:
            read_one(name, kind, arch, src, entry)
        except Fail as e:
            if e.advice: raise
            log(f'  {arch}: {e}')
            if shutil.disk_usage(wg).free < 2e8: raise Fail('there is no free disk space left for the temporary files')
            if name in OPTIONAL: continue
            raise merge.damaged(arch)
    # entries of the extracted archives
    def cat(name, arch_key, entry):
        p = os.path.join(wg, name)
        with open(p, 'wb') as f:
            r = start([VICERPF, 'cat', '--exe', exe, f'{got[arch_key]}/{entry}'], stdout=f, stderr=subprocess.PIPE)
        if r.returncode or os.path.getsize(p) == 0: raise Fail(f'could not read {entry}')
        got[name.split('.')[0]] = p
    cat('catalog_zmt.zmt', 'catalog_rpf', E_CAT)
    cat('shop_zmt.zmt', 'shop_rpf', E_SHOP)
    cat('price_zmt.zmt', 'price_rpf', E_PRICE)
    cat('awards_zmt.zmt', 'awards_rpf', E_AWARDS)
    cat('minigame_list.zmt', 'minigame_lang_rpf', E_MG_LIST)
    cat('minigame_template.zldbmt', 'minigame_lang_rpf', E_MG_TEMPLATE)
    if 'blips_rpf' in got:
        try: cat('blips_zmt.zmt', 'blips_rpf', E_PLACES)
        except Fail as e:
            if e.advice: raise
            log(f'  places on the map: {e}'); del got['blips_rpf']
    return got


HASHED = ['exe', 'catalog_rpf', 'shop_rpf', 'price_rpf', 'awards_rpf', 'unlocks_zmt', 'text_story_global', 'text_story_menu',
          'text_final_global', 'text_final_menu', 'swatches_zmt', 'gameconfig_zmt', 'pause_xml', 'kits_zmt', 'kits_rpf',
          'minigame_lang_rpf', 'data_rpf', 'common_rpf']
HASHED_IMMERSIVE = ['script_rpf', 'blips_rpf']
OPTIONAL = ('blips_rpf',)        # only for the icon of a store on the map: changed or unreadable never stops an install (map_icons)


def write_supported(got, path):
    """Maintainer: record this machine's inputs as the supported build."""
    head = start([VICERPF, 'cat', '--exe', got['exe'], f'{got["data_rpf"]}/{merge.PAUSE}'], capture_output=True).stdout[:4096]
    hashes = {k: sha256(got[k]) for k in HASHED + HASHED_IMMERSIVE}
    with open(path, 'w') as f:
        json.dump({'build': '1.0.2.1', 'pe_timestamp': pe_timestamp(got['exe']), 'pause_head': hashlib.sha256(head).hexdigest(), 'sha256': hashes}, f, indent=1)
    log(f'wrote {os.path.basename(path)} ({len(hashes)} hashes)')


def other_files(bad):
    """The game files behind the differences that nothing here can merge."""
    where = {'exe': EXE, **{n: a for n, _, a, _ in INPUTS + INPUTS_IMMERSIVE}}
    return list(dict.fromkeys(where[k].replace('/', '\\') for k in bad if k not in merge.MERGEABLE and k not in OPTIONAL))


def check_inputs(got):
    """Hash every input and compare with supported.json: (the inputs that differ, all hashes). Differences that merge.py can
    build on (data.rpf, common.rpf) are left to the step merge, one in OPTIONAL to map_icons(). With any other one the player
    is asked: we only read these files and build on what is in them, so going on cannot damage the game."""
    names = HASHED + [k for k in HASHED_IMMERSIVE if k in got]
    hashes = {k: sha256(got[k]) for k in names}
    sup = supported()
    bad = [k for k in names if hashes[k] != sup['sha256'].get(k)]
    for k in names:
        log(f'  {k:18} {"ok" if k not in bad else "DIFFERENT"}  {hashes[k][:16]}')
    if not bad: log(f'game supported: all {len(names)} inputs match')
    hard = [k for k in bad if k not in merge.MERGEABLE and k not in OPTIONAL]
    if hard:
        files = other_files(bad); many = len(files) > 1
        it, isnt = ('them', 'are not the originals') if many else ('it', 'is not the original')
        q = {'names': ['changed'], 'text': [
            f'{merge.names_and(files)} in your game folder {isnt}. A mod changed {it}, or {"they are" if many else "it is"} damaged.',
            f'You can install anyway. Leonida Outfitters only reads {it} and does not write to {it}. If something is wrong in the game afterwards, run Uninstall.bat.'],
            'ask': 'Install anyway?'}
        if not (merge.ASK_YES and merge.ASK_YES(q)):
            e = Fail(f'{merge.names_and(files)} in your game folder {isnt}')
            e.advice = (f'Nothing was changed. Run Install.bat again and answer yes to install anyway, or put the original {"files" if many else "file"} back first. '
                        'If your game was just updated, wait for an update of Leonida Outfitters.')
            raise e
        log(f'  installed anyway, by the player\'s choice: {", ".join(hard)}')
    if bad: log(f'game version supported, but changed by something else: {", ".join(bad)}')
    return bad, hashes


# ------------------------------------------------------------------------------------------------------------- build
def resolve_game_text(src, dst, text_jsons):
    """A recipe text file may say "@game" for a label the game itself already has (the text is then read from YOUR
    game, never shipped)."""
    j = json.load(open(src, encoding='utf-8'))
    game = {}
    for p in text_jsons:
        for k, v in json.load(open(p, encoding='utf-8')).items(): game.setdefault(k.lower(), v)
    for k, v in list(j.items()):
        if v == '@game':
            if k.lower() not in game: raise Fail(f'{k}: the game has no such label')
            j[k] = game[k.lower()]
    json.dump(j, open(dst, 'w', encoding='utf-8'), ensure_ascii=False)


# The build is a list of STEPS. Each step reads the files earlier steps left in <work> and writes its own; a step
# can be skipped (--skip) when its files are already in a kept work folder (--keep-work), or run alone (--only),
# e.g. after a mod was added or removed: --only merge,pause,pack,verify,manifest (the pause rows, ~2 min).
STORE_FILES = {'shop_final.zmt': 'shop_stores.zmt', 'price_final.zmt': 'price_stores.zmt', 'menu_final.zldbmt': 'menu_stores.zldbmt',
               'added_final.txt': 'added_stores.txt', 'list_final.zmt': 'list_stores.zmt'}


def own_off(): return sorted(x[4:] for x in LEAVE_OUT if x.startswith('own:'))      # kinds of our own pieces the player does not want (recipe/shop/own_kinds.tsv)


class Ctx:
    def __init__(c, game, out, work, mods, pause_rows, layer_row='auto'):
        c.game, c.out, c.work, c.mods, c.pause_rows_arg, c.layer_row_arg = game, out, work, mods, pause_rows, layer_row
        c.wg, c.wb = os.path.join(work, 'game'), os.path.join(work, 'build')
        os.makedirs(c.wb, exist_ok=True)
        c.g, c.bad, c.hashes = None, [], {}
        c.edition = EDITION

    @property
    def stores(c): return c.edition in WITH_STORES
    @property
    def pages(c): return c.edition in WITH_PAGES        # the pause menu row and its pages

    def F(c, n):
        """The finished file that goes into the pack: in the Immersive version four of them come out of step_stores."""
        n = STORE_FILES.get(n, n) if c.stores else n
        return c.B('left_' + n if own_off() and n.startswith(('shop_', 'added_')) else n)

    def R(c, *p): return os.path.join(RECIPE, *p)
    def B(c, n): return os.path.join(c.wb, n)
    def L(c, n): return os.path.join(c.wb, n + '.log')

    @property
    def RS(c): return [c.R('records', f'{n}.json') for n in ('test_a_b5', 'test_c_b5', 'test_d_b5', 'b1_same_model_b5', 'all_same_model_b5')]
    @property
    def R3(c): return c.RS + [c.R('records', 'new3.json')]
    @property
    def FOX(c): return c.R('records', 'fox_records.json')
    @property
    def FOXAW(c): return c.R('records', 'fox_award_records.json')
    @property
    def ROBES(c): return c.R('records', 'robes_records.json')
    @property
    def R4(c): return c.R('records', 'r4_records.json')          # round 4: 16,815 reviewed pieces + colour variants
    @property
    def OUTF(c): return c.R('records', 'outfit_records.json')    # the 2,387 outfit keys (award / unlock / tile ids)


def step_inputs(c):
    c.g = extract_inputs(c.game, c.wg, c.edition)
    c.bad, c.hashes = check_inputs(c.g)
    # the game's text tables, named so names.py / sectionwrite.py read them in the order they were made with
    text = os.path.join(c.work, 'text'); shutil.rmtree(text, ignore_errors=True); os.makedirs(text)
    for i, k in enumerate(['text_final_global', 'text_final_menu', 'text_story_global', 'text_story_menu']):
        shutil.copy(c.g[k], os.path.join(text, f'{i + 1}_{["global", "idb_shop_menu", "global_story000", "idb_shop_menu_story000"][i]}.json'))
    json.dump(c.g, open(os.path.join(c.work, 'inputs.json'), 'w'), indent=1)
    start_store(c)      # first: with it the shop at Ocean Beach gets no marks of ours
    start_ours(c)


OUR_PAGES = ('C5EC48EB', '424C6125')   # our page: Jason, Lucia
PAGE_MARKS = 'WardrobeStudio_page.txt'
OUTFIT_KEYS = 'WardrobeStudio_outfits.txt'


def game_page(c):
    """{id: j | l} of the game's own clothes our page lists as well (Wardrobe Studio, Immersive + Pause Menu; the plain Immersive has no page).
    shop/game_page_off.txt switches single ones off, or with the word reward all that no store sells"""
    if not c.pages: return {}
    rows = [l.split() for l in open(c.R('shop', 'game_page.tsv'), encoding='utf-8') if l.strip() and l[0] != '#']
    off = {w for l in open(c.R('shop', 'game_page_off.txt'), encoding='utf-8') if l[0] != '#' for w in l.split()}
    return {r[0]: r[1] for r in rows if r[0] not in off and r[2] not in off}


def game_page_marks(c, on):
    """mods/WardrobeStudio_page.txt: pieces of the game that the plugin opens (Wardrobe Studio) or shows with the padlock (Immersive + Pause Menu),
    only while our page is open. None of them is on the add list: nothing is given, and the game's own stores stay as they are"""
    with open(c.B('game_page_marks.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.writelines(l for l in open(c.R('shop', 'game_page_locked.tsv' if c.stores else 'game_page_open.tsv'), encoding='utf-8') if l[0] != '#' and l.split()[0] in on)


def page_items(c, name):
    """the pieces of our own pages; with stores AND pages without the looks that only a store sells"""
    if not c.pages: return c.R('shop', name)
    who = {'items_m.txt': 'j', 'items_f.txt': 'l'}[name]; more = [f'{i} -\n' for i, w in game_page(c).items() if w == who]
    if not c.stores:
        with open(c.B(name), 'w', encoding='utf-8', newline='\n') as f: f.write(open(c.R('shop', name), encoding='utf-8').read().rstrip('\n') + '\n'); f.writelines(more)
        return c.B(name)
    off = {l.strip() for l in open(c.R('shop', 'not_on_page.txt'), encoding='utf-8') if l[0] != '#'}; out = c.B(name)
    with open(out, 'w', encoding='utf-8', newline='\n') as f: f.writelines(l for l in open(c.R('shop', name), encoding='utf-8') if l.split()[:1] and l.split()[0] not in off); f.writelines(more)
    return out


def step_shop(c):
    B, R, L = c.B, c.R, c.L
    draft('shopwrite.py', '--wardrobe', c.g['shop_zmt'], B('shop.zmt'), *c.R3, out=L('shop'))
    py('sectionwrite.py', B('shop.zmt'), B('shop_sections.zmt'), B('labels_sections.json'), R('shop', 'sections_ids.tsv'), *c.R3, out=L('shop'))
    draft('tabwrite.py', B('shop_sections.zmt'), B('shop_tabs.zmt'), B('labels_tabs.json'), *c.R3, out=L('shop'))
    draft('taborder.py', B('shop_tabs.zmt'), B('shop_order.zmt'), '--rank', R('shop', 'look_rank.tsv'), out=L('shop'))
    draft('storewrite.py', B('shop_order.zmt'), B('shop_b5.zmt'), R('shop', 'b3_stock.tsv'), out=L('shop'))
    # round 3 stocked the Fox Fursuit outfit in the Outfits root here; the pack files it in Outfits / Costumes /
    # Costumes (outfit stock below), so s1 = shop_b5 (storewrite with no rows gives its input unchanged)
    shutil.copyfile(B('shop_b5.zmt'), B('s1.zmt'))
    grids =[('584369CB', '022D877B', '5F01CF25', 'DBE270F9', '--kind', 'B9FDE434'), ('584369CB', '5F01CF25', '9B5092F4'),
             ('584369CB', 'A9077E07', 'C41828DC', '879817EF'), ('584369CB', 'BCBE8C8A', '2C992193'),
             ('584369CB', '50F178C2', 'F9F8751A'), ('D1F7F979', 'F037FB2C', '21F5B9E1', 'A507D6B8')]
    for i, a in enumerate(grids):
        draft('storewrite.py', '--new-grid', B(f's{i + 1}.zmt'), B(f's{i + 2}.zmt'), *a, out=L('shop'))
    draft('storewrite.py', B('s7.zmt'), B('s8.zmt'), R('shop', 'r3_stock_sections.tsv'), out=L('shop'))
    # round 4: new grids / lists, the pieces into their leaves, tabs for grids without tabs
    draft('storewrite.py', '--new-grids', B('s8.zmt'), B('r4_grids.zmt'), R('shop', 'r4_newgrids.tsv'), out=L('shop'))
    draft('storewrite.py', '--batch', B('r4_grids.zmt'), B('r4_stock.zmt'), R('shop', 'r4_stock.tsv'), out=L('shop'))
    t = draft('tabwrite.py', B('r4_stock.zmt'), B('r4_tabs.zmt'), B('labels_tabs_r4.json'), R('shop', 'r4_tabify.json'), out=L('shop'))
    if 'LEFT ALONE' in t: raise Fail('tabwrite left a grid alone (round 4 tabs)')
    # round 8: older pieces into their reviewed sections, three hoodies out of the menu, seven pieces out of Jason's tree
    draft('relocate.py', B('r4_tabs.zmt'), B('r8_tabs.zmt'), R('shop', 'r8_moves.tsv'), out=L('shop'))
    # outfits: section nodes per character under the game's Outfits category, every outfit (+ the Fox Fursuit)
    # into its grid, then our two pages (C5EC48EB / 424C6125: every piece and outfit, tabs flattened)
    draft('outfitnodes.py', B('r8_tabs.zmt'), B('o_nodes.zmt'), R('shop', 'outfit_nodes.tsv'), out=L('shop'))
    draft('storewrite.py', '--batch', B('o_nodes.zmt'), B('o_stock.zmt'), R('shop', 'outfit_stock.tsv'), out=L('shop'))
    draft('storewrite.py', '--new-type', B('o_stock.zmt'), B('o_m.zmt'), 'st_wardrobe_studio', '584369CB', page_items(c, 'items_m.txt'), '--flatten-tabs', '--keep-tabs=89C06F8A', out=L('shop'))
    draft('storewrite.py', '--new-type', B('o_m.zmt'), B('o_f.zmt'), 'st_wardrobe_studio_female', 'D1F7F979', page_items(c, 'items_f.txt'), '--flatten-tabs', '--keep-tabs=89C06F8A', out=L('shop'))
    # round 10: the game's own pieces stand last in each grid, so the tile numbers of ours stay
    draft('pageorder.py', B('o_f.zmt'), B('o_order.zmt'), R('shop', 'game_tiles.txt'), *OUR_PAGES, out=L('shop'))
    # the game's other clothes stand behind those, so no tile of before moves
    on = game_page(c)
    if on:
        with open(B('game_page_ids.txt'), 'w', encoding='utf-8', newline='\n') as f: f.writelines(i + '\n' for i in on)
        draft('pageorder.py', B('o_order.zmt'), B('o_order2.zmt'), B('game_page_ids.txt'), *OUR_PAGES, out=L('shop'))
        game_page_marks(c, on); log(f'  the game\'s own clothes on our page: {len(on)} more')
    # round 11: the lists over 200 pieces of our own page (the pause menu's Wardrobe) become smaller lists
    log('  lists: ' + last(draft('splitwrite.py', *split_args(c), out=L('shop'))).split('; wrote')[0])
    # tabs inside the long lists of our own page
    log('  tabs: ' + last(draft('pagetabs.py', B('o_split.zmt'), B('o_ptabs.zmt'), B('labels_pagetabs.json'), out=L('shop'))).split('; wrote')[0])
    # Saved Outfits on our own pages: the game's node and its ten places, as the first tab (the plugin does the rest)
    for i, (tree, src) in enumerate((('C5EC48EB', 'o_ptabs.zmt'), ('424C6125', 'o_saved1.zmt'))):
        draft('storewrite.py', '--new-grid', B(src), B(f'o_saved{i + 1}.zmt'), tree, '8B4AFEEF', 'C2C6A68B', '00000000', '--kind', 'BAEE5C24', out=L('shop'))
    if '22 leaf entries, 22 stock pairs' not in draft('storewrite.py', '--batch', B('o_saved2.zmt'), B('shop_clothes.zmt'), R('shop', 'saved_stock.tsv'), out=L('shop')): raise Fail('Saved Outfits: not all places are filed')


def split_args(c):
    return (c.B('o_order2.zmt'), c.B('o_split.zmt'), c.B('labels_split.json'), '--game-page') if game_page(c) else (c.B('o_order.zmt'), c.B('o_split.zmt'), c.B('labels_split.json'))


def draft_tagged(c, tags, *a):
    """catwrite_v3 with a table of camera tags; every line must have been set"""
    p = c.R('catalog', tags); t = draft('catwrite_v3.py', '--tags', p, *a, out=c.L('catalog'))
    want = sum(1 for l in open(p, encoding='utf-8') if l.strip() and not l.startswith('#'))
    got = sum(1 for l in t.splitlines() if re.match(r'[0-9A-F]{8}: tags .* -> ', l))
    log(f'  camera tags: {got} of {want} set')
    if got != want or 'tags NOT set' in t: raise Fail(f'camera tags: {got} of {want} set')


def step_catalog(c):
    B, R, L, g = c.B, c.R, c.L, c.g
    draft_tagged(c, 'camera_tags_r3.tsv', g['catalog_zmt'], B('catalog_raw.zmt'), *c.R3)      # one choker: seen at the neck, not at the hand
    xd = os.path.join(c.wb, 'shop_sections_xml'); shutil.rmtree(xd, ignore_errors=True)
    if os.path.exists(B('shop_sections_only.rpf')): os.remove(B('shop_sections_only.rpf'))
    vicerpf(g['exe'], 'replace', '--out', B('shop_sections_only.rpf'), f'{g["shop_rpf"]}/{E_SHOP}', B('shop_sections.zmt'), out=L('catalog'))
    vicerpf(g['exe'], 'convert', '-o', xd, f'{B("shop_sections_only.rpf")}/{E_SHOP}', out=L('catalog'))
    shutil.copy(R('text', 'names.tsv'), B('names.tsv'))   # names.py rewrites the table it is given
    py('names.py', f'--menu-labels={B("labels_sections.json")}', find_one(xd, '.xml'), B('names.tsv'), B('labels_items.json'),
       B('text_items.json'), *c.R3, out=L('catalog'), again=False)
    draft('labelset.py', '--skip-missing', B('catalog_raw.zmt'), B('catalog_named.zmt'), B('labels_items.json'), out=L('catalog'))
    draft('catwrite_v2.py', B('catalog_named.zmt'), B('catalog_fox_raw.zmt'), c.FOX, out=L('catalog'))
    draft('labelset.py', B('catalog_fox_raw.zmt'), B('catalog_fox.zmt'), R('catalog', 'fox_labels.json'), out=L('catalog'))
    draft('catwrite_v2.py', B('catalog_fox.zmt'), B('catalog_r3_raw.zmt'), c.ROBES, out=L('catalog'))
    draft('labelset.py', B('catalog_r3_raw.zmt'), B('catalog_r3.zmt'), R('catalog', 'robes_labels.json'), out=L('catalog'))
    # round 4 pieces (+ round 5: 424 camera tags; catwrite_v3 without --tags = catwrite_v2 byte for byte)
    draft_tagged(c, 'camera_tags.tsv', B('catalog_r3.zmt'), B('catalog_r4_raw.zmt'), c.R4)
    draft('labelset.py', B('catalog_r4_raw.zmt'), B('catalog_r4.zmt'), R('catalog', 'r4_labels.json'), out=L('catalog'))
    # round 8: seven women's pieces carried Jason's character tag; they get Lucia's
    draft('retagchar.py', B('catalog_r4.zmt'), B('catalog_r8.zmt'), R('catalog', 'r8_chartag.tsv'), out=L('catalog'))
    # round 10: names for five game pieces that have none (or a wrong one) and now have a tile
    draft('itemprops.py', B('catalog_r8.zmt'), B('catalog_r10.zmt'), R('catalog', 'game_labels.json'), out=L('catalog'))
    # ties: an item class of their own, or the wardrobe takes the shirt off while one is tried on
    draft('ownclass.py', 'write', R('catalog', 'own_class.tsv'), B('catalog_r10.zmt'), B('catalog_own.zmt'), out=L('catalog'))
    log('  ties: ' + last(draft('ownclass.py', 'check', R('catalog', 'own_class.tsv'), B('catalog_r10.zmt'), B('catalog_own.zmt'), out=L('catalog')), 2))
    draft('labelset.py', B('catalog_own.zmt'), B('catalog_labels2.zmt'), R('catalog', 'game_labels.json'), out=L('catalog'))
    # the item behind the row Current Outfit of our Saved Outfits tab
    draft('catwrite_v2.py', B('catalog_labels2.zmt'), B('catalog_clothes.zmt'), R('records', 'saved_row.json'), out=L('catalog'))


def step_awards(c):
    B, L, g = c.B, c.L, c.g
    # only our own records: the game's story and reward clothes keep the game's own unlock rules
    draft('awardwrite.py', g['awards_zmt'], B('awards_clothes.zmt'), *c.R3, c.FOXAW, c.ROBES, c.R4, c.OUTF, c.R('records', 'saved_row.json'), out=L('awards'))
    draft('unlockwrite.py', g['unlocks_zmt'], B('unlocks_b5.zmt'), *c.R3, out=L('unlocks'))
    draft('unlockwrite.py', B('unlocks_b5.zmt'), B('unlocks_fox.zmt'), c.FOXAW, out=L('unlocks'))
    draft('unlockwrite.py', B('unlocks_fox.zmt'), B('unlocks_r3.zmt'), c.ROBES, out=L('unlocks'))
    draft('unlockwrite.py', B('unlocks_r3.zmt'), B('unlocks_r4.zmt'), c.R4, out=L('unlocks'))
    draft('unlockwrite.py', B('unlocks_r4.zmt'), B('unlocks_clothes.zmt'), c.OUTF, c.R('records', 'saved_row.json'), out=L('unlocks'))
    if merge.state(c, 'swatches') == 'theirs': merge.take(c, 'swatches', B('swatches_clothes.zmt')); return
    # tiles: every added piece and outfit gets the "WS" swatch (same order of calls as the installed pack's builds)
    draft('swatchwrite.py', '--texture', WS_TEXTURE, merge.tile_source(c), B('swatches_r3.zmt'), *c.R3, c.FOX, c.ROBES, out=L('tiles'))
    draft('swatchwrite.py', '--texture', WS_TEXTURE, B('swatches_r3.zmt'), B('swatches_r4.zmt'), c.R4, out=L('tiles'))
    draft('swatchwrite.py', '--texture', WS_TEXTURE, B('swatches_r4.zmt'), B('swatches_o.zmt'), c.OUTF, out=L('tiles'))
    draft('swatchwrite.py', '--texture', WS_TEXTURE, B('swatches_o.zmt'), B('swatches_clothes.zmt'), c.R('records', 'game_tiles.json'), out=L('tiles'))   # round 10: four game pieces without a picture


def step_prices(c):
    B, R, L = c.B, c.R, c.L
    prev = c.g['price_zmt']
    for i, t in enumerate(['test6_prices', 'b3_prices', 'ownshop2_free_prices']):
        nxt = B(f'price_{i + 1}_{t}.zmt')
        draft('pricewrite.py', prev, nxt, R('price', t + '.tsv'), out=L('price'))
        prev = nxt
    draft('outfitwrite.py', prev, B('price_outfit.zmt'), R('price', 'fox_outfit.tsv'), out=L('price'))
    draft('pricewrite.py', B('price_outfit.zmt'), B('price_fox.zmt'), R('price', 'fox_price.tsv'), out=L('price'))
    draft('pricewrite.py', B('price_fox.zmt'), B('price_fox2.zmt'), R('price', 'fox_piece_prices.tsv'), out=L('price'))
    draft('pricewrite.py', B('price_fox2.zmt'), B('price_r3.zmt'), R('price', 'robes_prices.tsv'), out=L('price'))
    draft('pricewrite.py', B('price_r3.zmt'), B('price_r4.zmt'), R('price', 'r4_prices.tsv'), out=L('price'))      # round 4: every piece free
    draft('outfitwrite_batch.py', B('price_r4.zmt'), B('price_outfits.zmt'), R('price', 'outfits.tsv'), out=L('price'))  # 2,387 outfit bundles
    draft('pricewrite.py', B('price_outfits.zmt'), B('price_o1.zmt'), R('price', 'outfit_prices.tsv'), out=L('price'))  # every outfit free
    free = c.pages and not c.stores       # Wardrobe Studio: the game's own clothes cost nothing on our page
    if free:
        draft('pricewrite.py', B('price_o1.zmt'), B('price_g11.zmt'), R('price', 'g11_prices.tsv'), out=L('price'))
        draft('pricewrite.py', B('price_g11.zmt'), B('price_page.zmt'), R('price', 'game_page_prices.tsv'), out=L('price'))
        draft('salonwrite.py', 'price', R('page_free'), B('price_page.zmt'), B('price_clothes.zmt'), out=L('price'))
    else: draft('pricewrite.py', B('price_o1.zmt'), B('price_clothes.zmt'), R('price', 'g11_prices.tsv'), out=L('price'))   # round 11: 30 game pieces without a price


TABLES = ('idb_clothing=idb_clothing_wardrobe000', 'idb_shop_menu=idb_shop_menu_wardrobe000', 'idb_cosmetic=idb_cosmetic_wardrobe000')


def step_text(c):
    B, R, L, g = c.B, c.R, c.L, c.g
    menu = json.load(open(B('labels_sections.json'), encoding='utf-8')); menu.update(json.load(open(B('labels_tabs.json'), encoding='utf-8')))
    json.dump(menu, open(B('menu_labels.json'), 'w', encoding='utf-8'), indent=1)
    resolve_game_text(R('text', 'menu_text.json'), B('menu_text.json'), [g['text_story_menu'], g['text_final_menu']])
    py('textwrite.py', 'new', g['minigame_template'], B('names_b5.zldbmt'), B('text_items.json'), out=L('text'))
    py('textwrite.py', 'add', B('names_b5.zldbmt'), B('names_fox.zldbmt'), R('text', 'fox_text.json'), out=L('text'))
    py('textwrite.py', 'add', B('names_fox.zldbmt'), B('names_r3.zldbmt'), R('text', 'robes_text.json'), out=L('text'))
    py('textwrite.py', 'add', B('names_r3.zldbmt'), B('names_r4.zldbmt'), R('text', 'r4_text.json'), R('text', 'r8_text.json'), out=L('text'))
    py('textwrite.py', 'add', B('names_r4.zldbmt'), B('names_final.zldbmt'), R('text', 'outfit_names.json'), out=L('text'))
    py('textwrite.py', 'new', g['minigame_template'], B('menu_b5.zldbmt'), B('menu_labels.json'), out=L('text'))
    py('textwrite.py', 'add', B('menu_b5.zldbmt'), B('menu_t2.zldbmt'), B('menu_text.json'), out=L('text'))
    py('textwrite.py', 'add', B('menu_t2.zldbmt'), B('menu_r3.zldbmt'), R('text', 'r3_menu_text.json'), out=L('text'))
    # round 4 section names ("@game" = the game's own label text, read from YOUR game) + the tab names tabwrite gave
    resolve_game_text(R('text', 'r4_menu_text.json'), B('r4_menu_text.json'), [g['text_story_menu'], g['text_final_menu']])
    m4 = json.load(open(B('r4_menu_text.json'), encoding='utf-8')); m4.update(json.load(open(B('labels_tabs_r4.json'), encoding='utf-8')))
    json.dump(m4, open(B('r4_menu_all.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    py('textwrite.py', 'add', B('menu_r3.zldbmt'), B('menu_r4.zldbmt'), B('r4_menu_all.json'), out=L('text'))
    py('textwrite.py', 'add', B('menu_r4.zldbmt'), B('menu_clothes.zldbmt'), R('text', 'outfit_menu.json'), B('labels_split.json'), B('labels_pagetabs.json'), out=L('text'))
    py('langlist.py', g['minigame_list'], B('list_final.zmt'), *TABLES, out=L('text'))   # the third table: names of the salon and tattoo pieces


def step_kits(c):
    B, R, L, g = c.B, c.R, c.L, c.g
    draft('kitwrite.py', g['kits_zmt'], B('kits_review.zmt'), g['zkits_dir'], f'--ids={R("kits", "kit_ids_review.txt")}', out=L('kits'))
    draft('kitbundlewrite.py', B('kits_review.zmt'), g['kits_zmt'], B('kits_fox.zmt'), R('kits', 'fox_kitbundle.tsv'), out=L('kits'))
    draft('kitretag.py', B('kits_fox.zmt'), g['kits_zmt'], B('kits_r3.zmt'), '21E21155=bras', out=L('kits'))
    draft('kitretag.py', B('kits_r3.zmt'), g['kits_zmt'], B('kits_r4.zmt'), *r4_retags(c), out=L('kits'))   # mannequin heads: copies under ids of our own
    draft('kitstate.py', B('kits_r4.zmt'), g['kits_zmt'], B('kits_r9.zmt'), R('kits', 'r9_kitstate.tsv'), out=L('kits'))   # round 9: wear states
    draft('kitbundle_append.py', B('kits_r9.zmt'), g['kits_zmt'], B('kits_clothes.zmt'), R('kits', 'outfit_twins.tsv'), out=L('kits'))  # outfit kit twins


def together(*jobs):
    """Runs jobs that do not need each other side by side; the first one that fails stops the build."""
    if GENTLE:
        for j in jobs: j()
        return
    with concurrent.futures.ThreadPoolExecutor(max(2, min(len(jobs), os.cpu_count() or 2))) as ex:
        for f in [ex.submit(j) for j in jobs]: f.result()


def own_watches(c):
    """The pictures of our own two watches ('Gator', 'Apex'), painted from the player's own game files -> build/watches.ttpf; step_pack puts them into our store.
    When the game's pictures are others than the known ones the build goes on: those two watches then show nothing on the wrist."""
    made, tool = c.B('watches.ttpf'), os.path.join('..', 'watchpaint', 'watch_pictures.py')
    if os.path.exists(made): os.remove(made)
    try: log('  ' + last(py(tool, 'make', c.game, c.g['exe'], VICERPF, os.path.join(c.work, 'watchpaint'), made, out=c.L('watchpaint'))))
    except Fail as e: log(f'  our own two watches: left out, they show nothing on the wrist ({e})'); os.path.exists(made) and os.remove(made)


def step_salon(c):
    """Salon and tattoo page (2.0): hairstyles, facial hair, hair colours, make-up, nails, piercings, grillz and tattoos. The recipe folder `salon`
    holds the final state (ids, names, places, camera places); records, kits and drawings come out of the player's game. Takes the
    clothes tables the steps before left (x_clothes) and writes the finished ones (x_final) and two kit files."""
    B, L, g = c.B, c.L, c.g; S = c.R('salon'); sw = 'salonwrite.py'; o = {n: L('salon_' + n) for n in ('shop', 'catalog', 'awards', 'unlocks', 'price', 'tiles', 'text', 'kits_s', 'kits_t', 'kits_b')}
    log('  ' + last(py(sw, 'lists', S, c.wb, out=L('salon'))))
    J = B('salon_records.json')
    def catalog():
        draft(sw, 'catalog', S, B('catalog_clothes.zmt'), B('catalog_salon.zmt'), out=o['catalog'])
        draft('salonslots.py', 'write', '--hair', c.R('salon', 'slots.tsv'), B('catalog_salon.zmt'), B('catalog_slots.zmt'), out=o['catalog'])      # brows, lashes, make-up kinds, body / armpit / leg hair: a class and slot of their own
        py('salonslots.py', 'check', '--hair', c.R('salon', 'slots.tsv'), B('catalog_salon.zmt'), B('catalog_slots.zmt'), out=o['catalog'])
        draft('labelset.py', B('catalog_slots.zmt'), B('catalog_labels.zmt'), B('salon_labels.json'), out=o['catalog'])
        draft('secondline.py', 'write', B('catalog_labels.zmt'), B('catalog_second.zmt'), B('salon_second.json'), out=o['catalog'])      # name and style on two lines
        py('oneline.py', 'write', B('catalog_second.zmt'), B('catalog_final.zmt'), c.R('salon', 'one_line.tsv'), out=o['catalog'])      # piercings and grillz: the name once
        py('oneline.py', 'check', B('catalog_final.zmt'), c.R('salon', 'one_line.tsv'), out=o['catalog'])
        py('secondline.py', 'check', B('catalog_final.zmt'), B('salon_second.json'), out=o['catalog'])
    def shop(): log('  ' + last(py(sw, 'shop', S, B('shop_clothes.zmt'), B('shop_final.zmt'), out=o['shop'])))
    def awards(): py('awardwrite.py', B('awards_clothes.zmt'), B('awards_final.zmt'), J, out=o['awards'])
    def unlocks(): py('unlockwrite.py', B('unlocks_clothes.zmt'), B('unlocks_final.zmt'), J, out=o['unlocks'])
    def price():
        draft('pricewrite.py', B('price_clothes.zmt'), B('price_salon.zmt'), B('salon_prices.tsv'), out=o['price'])
        py(sw, 'price', S, B('price_salon.zmt'), B('price_final.zmt'), out=o['price'])
    def tiles():
        if merge.state(c, 'swatches') == 'theirs': merge.take(c, 'swatches', B('swatches_final.zmt')); return
        own = c.R('tiles', 'own_tiles.tsv')      # there: these pieces get a tile made from their own data (first line "all": every piece that can)
        on = os.path.isfile(own); mid = B('swatches_ws.zmt' if on else 'swatches_final.zmt')
        log('  ' + last((draft if on else py)(sw, 'swatches', S, B('swatches_clothes.zmt'), mid, WS_TEXTURE, out=o['tiles'])))
        if not on: merge.keep_tiles(c, B('swatches_final.zmt')); return
        src = []
        for name, entry in TILE_DATA:
            src.append(B(name))
            with open(src[-1], 'wb') as f: r = start([VICERPF, 'cat', '--exe', g['exe'], f"{g['data_rpf']}/{entry}"], stdout=f, stderr=subprocess.PIPE)
            if r.returncode or os.path.getsize(src[-1]) == 0: raise Fail(f'could not read data.rpf/{entry}')
        with open(own, encoding='utf-8') as f: ids = 'all' if f.read().strip() == 'all' else own
        cuts = c.R('tiles', 'cuts.tsv'); made = B('cuts.ttpf')      # there: emblems and tattoos cut out of the player's own game files for our tiles
        if os.path.exists(made): os.remove(made)
        if os.path.isfile(cuts):
            try: log('  ' + last(py('cutprint.py', cuts, c.game, g['exe'], VICERPF, os.path.join(c.work, 'cuts'), made, out=o['tiles'])))
            except Fail as e: log(f'  the emblem pictures could not be made, those pieces get a plain tile ({e})'); os.path.exists(made) and os.remove(made)
        more = ['--cuts=' + ('made' if os.path.exists(made) else 'none'), '--data=' + os.path.dirname(own), '--game=' + g['swatches_zmt'], '--price=' + B('price_clothes.zmt')]      # recipe/tiles/steps.txt = which steps are on
        log('  ' + last(py('swatchwrite.py', 'recipe', mid, B('swatches_final.zmt'), WS_TEXTURE, ids, *src, *more, B('kits_clothes.zmt'), g['kits_zmt'], out=o['tiles'])))
        merge.keep_tiles(c, B('swatches_final.zmt'))
    def text():
        py('textwrite.py', 'new', g['minigame_template'], B('cosmetic_final.zldbmt'), B('salon_text.json'), out=o['text'])
        py('textwrite.py', 'add', B('menu_clothes.zldbmt'), B('menu_final.zldbmt'), B('salon_menu.json'), out=o['text'])
    def kits_salon():
        draft('kitwrite.py', g['kits_zmt'], B('kits_salon1.zmt'), g['zkits_dir'], '--ids=' + B('kits_salon.txt'), out=o['kits_s'])
        draft('kitbundlewrite.py', B('kits_salon1.zmt'), g['kits_zmt'], B('kits_salon_b.zmt'), c.R('salon', 'beard_bundles.tsv'), out=o['kits_s'])
        with open(c.R('salon', 'kit_copies.tsv'), encoding='utf-8') as f: copies = ['{}:{}={}'.format(*l.split()) for l in f if l.strip() and l[0] != '#']      # eye colors: copies under ids of our own
        draft('kitretag.py', B('kits_salon_b.zmt'), g['kits_zmt'], B('kits_salon_c.zmt'), *copies, out=o['kits_s'])
        py('kitretag.py', '--check', B('kits_salon_b.zmt'), B('kits_salon_c.zmt'), g['kits_zmt'], *copies, out=o['kits_s'])
        draft('kitstate.py', B('kits_salon_c.zmt'), g['kits_zmt'], B('kits_salon2.zmt'), c.R('salon', 'kit_tags.tsv'), out=o['kits_s'])
        py('kitstate.py', '--check', B('kits_salon_c.zmt'), B('kits_salon2.zmt'), g['kits_zmt'], c.R('salon', 'kit_tags.tsv'), out=o['kits_s'])
        camera('kits_salon2.zmt', 'kits_salon_final.zmt', 'salon', 'kits_s')
    def kits_tattoos():
        draft('kitwrite.py', g['kits_zmt'], B('kits_tattoos1.zmt'), g['zkits_dir'], '--ids=' + B('kits_tattoos.txt'), out=o['kits_t'])
        camera('kits_tattoos1.zmt', 'kits_tattoos_final.zmt', 'tattoos', 'kits_t')
    def paints():      # freckles: a small file of paints of our own, made of layers of the game's own paints; the game adds it to its list
        with open(B('paints_game.zmt'), 'wb') as f: r = start([VICERPF, 'cat', '--exe', g['exe'], f"{g['data_rpf']}/{TILE_DATA[1][1]}"], stdout=f, stderr=subprocess.PIPE)
        if r.returncode or os.path.getsize(B('paints_game.zmt')) == 0: raise Fail('could not read the paints in data.rpf')
        py('paints.py', 'write', B('paints_game.zmt'), c.R('salon', 'paints.tsv'), B('paints_final.zmt'), out=L('salon_paints'))
    def camera(a, b, what, l): py('kitstate.py', '--tag', CAMERA_TAG, B(a), g['kits_zmt'], B(b), B(f'salon_cameras_{what}.tsv'), out=o[l])
    def badge(job, what, name, *more):      # recipe/badge there: the pink corner on our tiles, and the game's own badge tags off our pieces
        job(); f = c.R('badge', what)
        if not os.path.isfile(f) or (name == 'swatches' and merge.state(c, 'swatches') == 'theirs'): return
        mid = B(name + '_plain.zmt'); os.replace(B(name + '_final.zmt'), mid)
        log('  ' + last(py('badge.py', *more[:1], mid, B(name + '_final.zmt'), *more[1:], out=o['tiles' if name == 'swatches' else 'catalog'])))
    def tiles_too(): badge(tiles, 'which.txt', 'swatches', 'tiles', g['swatches_zmt'], g['catalog_zmt'], c.R('badge')); merge.keep_tiles(c, B('swatches_final.zmt'))
    catalog_too = lambda: badge(catalog, 'untag.txt', 'catalog', 'untag', g['catalog_zmt'])
    with open(B('salon_cameras_big.tsv'), 'a', encoding='utf-8') as f, open(c.R('kits', 'hat_prints.tsv'), encoding='utf-8') as g2: f.write(g2.read())      # prints of the helmets that are hats: after the tiles, which read the game's own print
    together(catalog_too, price, shop, awards, kits_salon, kits_tattoos, lambda: camera('kits_clothes.zmt', 'kits_final.zmt', 'big', 'kits_b'), tiles_too, unlocks, text, paints, lambda: own_watches(c))


def blips_file(c):
    """build/blips2.rpf: the game's worldblips.rpf with our icons in it."""
    B, L, g, exe = c.B, c.L, c.g, c.g['exe']
    for n in ('blips1.rpf', 'blips2.rpf'):
        if os.path.exists(B(n)): os.remove(B(n))
    vicerpf(exe, 'replace', '--out', B('blips1.rpf'), f"{g['blips_rpf']}/{E_PLACES}", B('places_stores.zmt'), out=L('pack'))
    vicerpf(exe, 'edit', B('blips1.rpf'), '--rm', E_PLACES2, '-o', B('blips2.rpf'), out=L('pack'))


def map_icons(c):
    """The icons of our stores on the map, put into the player's own list of places. When another mod changed that list and ours
    cannot be added, the map stays as it is and everything else is installed. False: no icons."""
    if 'blips_rpf' in c.g:
        try:
            log('  ' + last(py('immersive.py', 'icons', c.R('immersive'), c.g['blips_zmt'], c.B('places_stores.zmt'), out=c.L('stores'))))
            if 'blips_rpf' in c.bad:
                log('  the places on the map were changed by another mod: built on that version')
                blips_file(c); vicerpf(c.g['exe'], 'verify', '--data', '--deep', c.B('blips2.rpf'), out=c.L('stores'))
            return True
        except Fail as e:
            if 'blips_rpf' not in c.bad: raise
            log(f'  {e}')
    log('  the icon of our store on the map is left out: another mod changed the places on the map, or they cannot be read')
    return False


def store_needs(c): return json.load(open(c.B('stores_needs.json'), encoding='utf-8'))


def store_tool(c, n, src, out, args):
    """One program of the recipe (salons, tattoo studios): {in} and {out} hold shop.zmt, price.zmt, menu.zldbmt, added.txt."""
    folder, script = n[:2]
    if args[0].endswith('.py'): script, args = args[0], args[1:]          # the check is a program of its own
    sub = {'in': src, 'out': out, 'dir': c.R('immersive', folder), 'recipe': RECIPE, 'build': c.wb, 'game': c.wg}
    return py(script, *(a.format(**sub) for a in args), out=c.L('stores'))


def step_stores(c):
    """Immersive: our pieces for sale in the game's own stores. recipe/immersive holds one folder per store (which piece on which rack, for
    how much); lists, prices, names and add list are written into the tables the steps before made, the scenes of the stores and the
    places on the map come out of the player's game."""
    store_ready(c)      # before the places on the map: ours is there only with the store
    B, L, g, R = c.B, c.L, c.g, c.R('immersive'); im = 'immersive.py'; W = B('stores'); D = lambda i: os.path.join(W, str(i))
    shutil.rmtree(W, ignore_errors=True)
    for d in (D(0), os.path.join(W, 'scenes_in')): os.makedirs(d)
    make_addlist(c)
    names = ('shop.zmt', 'price.zmt', 'menu.zldbmt', 'added.txt'); fin = ('shop_final.zmt', 'price_final.zmt', 'menu_final.zldbmt', 'added_final.txt')
    for f, n in zip(fin, names): shutil.copyfile(B(f), os.path.join(D(0), n))
    need = json.loads(last(py(im, 'needs', R)))
    source = merge.scene_source(c)      # another mod's stores, where it changed them too
    if source == '': need['scenes'] = {}; log('  stores: the racks stay the other mod\'s, by your choice')
    with open(B('stores_needs.json'), 'w', encoding='utf-8') as f: json.dump(need, f, indent=1)
    log('  ' + last(py(im, 'build', R, D(0), D(1), out=L('stores'))))
    at = 1
    for t in need['tools']:
        os.makedirs(D(at + 1)); log(f'  {t[0]}: ' + last(store_tool(c, t, D(at), D(at + 1), t[2]))); at += 1
    for f, n in zip(fin, names):
        if not os.path.isfile(os.path.join(D(at), n)): raise Fail(f'the stores: {n} was not written')
        shutil.copyfile(os.path.join(D(at), n), B(STORE_FILES[f]))
    if c.pages:      # our pages sell everything: what no store has gets a price too
        log('  ' + last(py('menuprice.py', 'build', *menu_price_args(c), out=L('stores'))))
        for f, n in (('price_final.zmt', 'price.zmt'), ('added_final.txt', 'added.txt')): shutil.copyfile(os.path.join(W, 'menu', n), B(STORE_FILES[f]))
    for name, entry in need['scenes'].items():
        if source: shutil.copyfile(os.path.join(source, name + '.zmt'), os.path.join(W, 'scenes_in', name + '.zmt')); continue
        with open(os.path.join(W, 'scenes_in', name + '.zmt'), 'wb') as f:
            r = start([VICERPF, 'cat', '--exe', g['exe'], f"{g['script_rpf']}/{SCENES}/{entry}.zmt"], stdout=f, stderr=subprocess.PIPE)
        if r.returncode: raise Fail(f'could not read the store {name}')
    if need['scenes']: log('  ' + last(py(im, 'scenes', R, os.path.join(W, 'scenes_in'), os.path.join(W, 'scenes_out'), out=L('stores'))))
    if need['icons'] and not map_icons(c):
        need['icons'] = []
        with open(B('stores_needs.json'), 'w', encoding='utf-8') as f: json.dump(need, f, indent=1)
    tables = TABLES
    if need['map_text']:
        with open(B('map_text.json'), 'w', encoding='utf-8') as f: json.dump(need['map_text'], f, ensure_ascii=False)
        py('textwrite.py', 'new', g['minigame_template'], B('global_stores.zldbmt'), B('map_text.json'), out=L('stores'))
        tables += ('global=global_wardrobe000',)
    py('langlist.py', g['minigame_list'], B('list_stores.zmt'), *tables, out=L('stores'))


def menu_price_args(c):
    w = c.B('stores'); d = os.path.join(w, str(1 + len(store_needs(c)['tools'])))
    return d, c.g['price_zmt'], c.B('catalog_final.zmt'), c.R('price', 'outfits.tsv'), os.path.join(w, 'menu')


def pack_list(path, item, group):
    """setup2.xml / content.xml with one more line for the places on the map."""
    s = open(path, 'rb').read().decode('ascii'); e = '\r\n' if '\r\n' in s else '\n'; m = re.findall(group, s, re.S)
    if len(m) != 1 or 'worldblips' in s: raise Fail(f'{os.path.basename(path)} is not as expected')
    i = s.index(m[0]) + len(m[0])
    with open(path, 'wb') as f: f.write((s[:i] + ''.join(l + e for l in item) + s[i:]).encode('ascii'))


CAMERA_TAG = 'DE05465F'     # the kit tag that says from where the salon and tattoo page look at a piece


def r4_retags(c):
    return [l.strip() for l in open(c.R('kits', 'r4_retags.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')]


PAUSE_ROWS = os.path.join(RECIPE, 'pause', 'rows.json')
DEFAULT_ROWS = ['Wardrobe']   # no mods folder named


def pause_rows_for(c):
    """One pause-menu row per installed mod: --pause-rows names them; otherwise each row whose plugin is in the mods
    folder (the Wardrobe row always); with neither, ours alone."""
    rows = json.load(open(PAUSE_ROWS, encoding='utf-8'))['rows']
    if not c.pages: rows = [r for r in rows if not r.get('always')]     # no wardrobe row: the pieces are bought in the stores
    if c.pause_rows_arg is not None:
        return [w for w in c.pause_rows_arg.split(',') if w]
    if c.mods:
        return [r['row'] for r in rows if r.get('always') or any(os.path.isfile(os.path.join(d, r['plugin'])) for d in {c.mods, plugin_dir(c.mods)})]
    return DEFAULT_ROWS if c.pages else []


def layer_row_for(c):
    """LarpCity's "LARP settings" row: decided by FEATURE, not by version number: the layer's
    larp.exe (<mods>\\..\\bin\\larp.exe) holds both its row key and its pause patch. Off for VODKA / older LarpCity,
    where the row would have nothing behind it."""
    if c.layer_row_arg in ('on', 'off'): return c.layer_row_arg == 'on', f'--layer-row {c.layer_row_arg}'
    if not c.mods: return False, 'auto: no mods folder named'
    root = layer_root(c.mods); exe = os.path.join(root, 'bin', 'larp.exe')
    if not os.path.isfile(exe): return False, 'auto: no LarpCity larp.exe beside the mods folder'
    data = open(exe, 'rb').read()
    has = b'LARP_PAUSE_SETTINGS' in data and b'larp_hle::settings::pause' in data
    bt = os.path.join(root, 'BUILD.txt')
    ver = open(bt, encoding='utf-8', errors='replace').readline().strip() if os.path.isfile(bt) else 'no BUILD.txt'
    return has, f'auto: larp.exe {"has" if has else "lacks"} the LARP settings row ({ver})'


def vise_row_for(c, rows, larp):
    """True when VISE makes our row itself (ROW_PLUGIN in its plugins folder). VISE only adds rows to the game's own list
    of 7, so then no row of any kind may be in the layout: with another mod's row in it, ours stays there too."""
    if c.pause_rows_arg is not None or c.layer_row_arg != 'auto': return False, 'rows named by hand'
    if not c.mods: return False, 'no mods folder named'
    if larp: return False, 'the LARP settings row needs the layout file'
    others = [w for w in rows if w != 'Wardrobe']
    if others: return False, 'rows of other mods are in the layout file: ' + ', '.join(others)
    if not vise_rows_dir(c.mods): return False, 'no VISE that can add rows (0.6.0 or newer)'
    return True, 'VISE adds it when the game starts'


# Homestead (git.gtahub.st/seven/homestead) adds its own "Homestead" row after Settings while the game reads the pause
# menu. Up to 0.2.0-rc.13 it does so only when the root list is the game's own: exactly 7 entries with Settings 6th
# (homestead.dll, directory layout check). A row of ours in the root list makes that list longer, and Homestead then
# leaves its row out. So with Homestead our rows go into Pause > Game instead (pause_rows.py --under-game).
HOMESTEAD_START = 'HomesteadStart.dll'


def homestead_start(mods):
    """The HomesteadStart.dll that starts Homestead with this layer, or None. Homestead's setup puts it in `mods` inside the
    launcher folder; with LMB that is not the bin\\mods folder our plugin uses, so look in both."""
    if not mods: return None
    up = os.path.dirname(os.path.abspath(mods)); root = layer_root(mods)
    look = [mods, plugin_dir(mods), os.path.join(root, 'mods'), os.path.join(root, 'bin', 'mods')]
    if os.path.isfile(os.path.join(up, 'larp.exe')): look.append(os.path.join(os.path.dirname(up), 'mods'))   # bin\mods
    for d in dict.fromkeys(os.path.abspath(p) for p in look):
        p = os.path.join(d, HOMESTEAD_START)
        if os.path.isfile(p): return p
    return None


pause_notes = []                    # what the last step_pause has to tell the player (easy.py shows it at the end)
wardrobe_row = 'Pause menu > Leonida Outfitters'   # where the last step_pause put the Wardrobe row


def pause_wanted(c):
    """What the pause menu needs on this PC: (rows and layout, why (not) LARP settings, why (not) VISE). own: nothing, the
    pieces are bought in the stores and no other mod wants a row."""
    rows = pause_rows_for(c)
    larp, why = layer_row_for(c)
    own = not c.pages and not rows and not larp
    by_vise, why_v = (False, 'none in this version') if not c.pages else vise_row_for(c, rows, larp)
    return {'rows': rows, 'larp_row': larp, 'vise': by_vise, 'own': own, 'homestead': bool(homestead_start(c.mods))}, why, why_v


def step_merge(c):
    merge.plan(c, pause_wanted(c)[0])


def step_pause(c):
    global wardrobe_row
    pause_notes.clear()
    wardrobe_row = '' if not c.pages else 'Pause menu > Leonida Outfitters'
    want, why, why_v = pause_wanted(c)
    rows, larp, hs = want['rows'], want['larp_row'], want['homestead']
    state, how = merge.pause_state(c, want)      # ours, or beside another mod's menu: merged, theirs, kept (nothing of ours in it)
    by_vise, under = how['vise'], how['under_game']
    layout = {'rows': rows, 'larp_row': larp, 'homestead': hs, 'under_game': under}
    if hs: log(f'  Homestead found: {homestead_start(c.mods)}')
    if state == 'theirs':
        if c.pages:
            wardrobe_row = ''
            pause_notes.append('The pause menu is the other mod\'s, as you chose, so it has no Leonida Outfitters row. The added pieces are in the wardrobes of the game.')
        layout = {'rows': [], 'larp_row': False, 'homestead': hs, 'under_game': False}
    elif how['own'] and state == 'kept':
        log('  pause menu: stays as it is')
        layout = {'rows': [], 'larp_row': False, 'vise': False, 'own': True}
    elif by_vise:      # the layout stays as it is; step_pack puts ROW_PLUGIN in instead
        log(f'  Wardrobe row: from VISE ({why_v})')
        if vise_note(c.mods): pause_notes.append(vise_note(c.mods))
        layout = {'rows': [], 'larp_row': False, 'vise': True, 'homestead': hs}
    else:
        if want['vise']: why_v = 'another mod changed the list of rows, and VISE adds rows to the game\'s own list only'
        log(f'  Wardrobe row: in the layout file ({why_v})')
        log('  pause-menu rows: ' + ', '.join(rows) + f' (in {"Pause > Game" if under else "the pause menu"}); LARP settings row: {"yes" if larp else "no"} ({why})')
        if under and c.pages:
            wardrobe_row = 'Pause menu > Game > Leonida Outfitters'
            if hs:
                pause_notes.append('Homestead is installed too, so the Leonida Outfitters row is under Pause menu > Game, below Exit. That '
                                   'keeps the pause menu as Homestead needs it for its own row below Settings.')
                if larp:
                    pause_notes.append('LarpCity\'s own LARP settings row is in the pause menu as well, and with it Homestead '
                                       'adds no row: pause and press H to open Homestead.')
            else: pause_notes.append('With the rows of your other mod the pause menu is full, so the Leonida Outfitters row is under Pause menu > Game, below Exit.')
        if state == 'ours':
            py('pause_rows.py', c.g['pause_xml'], c.B('pause_menu_main.xml'), PAUSE_ROWS, ','.join(rows), *(['--larp-row'] if larp else []),
               *(['--under-game'] if hs else []), out=c.L('datarpf'))
        else: log('  our rows were added to the other mod\'s pause menu (step merge)')
    for n in pause_notes: log('  ' + n)
    with open(c.B('pause_rows.json'), 'w') as f: json.dump(rows if state != 'theirs' else [], f)
    with open(c.B('pause_layout.json'), 'w') as f: json.dump(layout, f)


def step_pool(c):
    """CClothingItem pool 0x4FB9004E (every inventory's pieces) and the UNLOCK FLAG pool 0xF83AF4A4 (one entry per
    unlock-index id: pieces AND outfits; past it the store hides the tile)."""
    if merge.take(c, 'gameconfig', c.B('gameconfig_final.zmt')): return
    sets = [l.strip() for l in open(c.R('pool', 'pools.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')]
    py('poolwrite.py', c.g['gameconfig_zmt'], c.B('gameconfig_final.zmt'), *[a for s in sets for a in ('--set', s)], out=c.L('datarpf'))


def step_checks(c):
    make_addlist(c)   # the add list is counted by the limits check
    verify_built(c.wb, c.g, c)


BLIPS = 'levels/americas/worldblipswardrobe000.rpf'
KIT_FILES = (('kits_final.zmt', 'character_kits_wardrobe000.zmt'), ('kits_salon_final.zmt', 'character_kits_wardrobe000_salon.zmt'), ('kits_tattoos_final.zmt', 'character_kits_tattoos.zmt'))


ZONES = 'levels/americas/gameshapes/americasleonidastore.rpf'
ZONE_FILES = (('americasleonidastore/layermanifest', 'layermanifest.zmt'), ('americasleonidastore/default', 'default.zmt'), ('americasleonidastore/default/stream_player_leonida_store', 'block.zmt'))


def zones_file(c, P):
    """The areas of our store: a small archive of our own, its registration and its two lines in the lists of the pack."""
    B, L, g, exe = c.B, c.L, c.g, c.g['exe']; d = B('zones'); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); z = lambda i: os.path.join(d, f'{i}.rpf')
    r = run([sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'tools', 'zones', 'zones_build.py'), g['zones_shapes'], g['zones_layers'], g['zones_manifest'], c.R('zones', 'zones.json'), d], out=L('pack'))
    ls = start([VICERPF, 'ls', '--exe', exe, g['zones_base']], capture_output=True, text=True, encoding='utf-8').stdout.split()      # the smallest archive of the game: emptied
    vicerpf(exe, 'edit', g['zones_base'], *[x for e in ls for x in ('--rm', e.split('/')[-1])], '-o', z(0), out=L('pack'))
    for i, (entry, f) in enumerate(ZONE_FILES): vicerpf(exe, 'add', '-o', z(i + 1), z(i), entry + '.zmt', os.path.join(d, f), out=L('pack'))
    for x in ('levels/americas/gameshapes', 'changesets'): os.makedirs(os.path.join(P, x), exist_ok=True)
    shutil.copy(z(len(ZONE_FILES)), os.path.join(P, *ZONES.split('/')))
    shutil.copy(c.R('zones', 'ccs_wardrobe000_gameshapes.meta'), os.path.join(P, 'changesets'))
    pack_list(os.path.join(P, 'setup2.xml'), ['        <Item>wardrobe000_gameshapes</Item>'],
              r'<NameHash>GROUP_DEFAULT</NameHash>\s*<ContentChangeSets>\r?\n(?:\s*<Item>[^<]*</Item>\r?\n)*')
    pack_list(os.path.join(P, 'content.xml'), ['    <Item>', '      <loadPath>$(root)/changesets/ccs_wardrobe000_gameshapes.meta</loadPath>', '      <changesetIncludeFlags>kDefault</changesetIncludeFlags>', '    </Item>'],
              r'<includedChangesets>\r?\n(?:(?!</includedChangesets>).)*?</Item>\r?\n(?=\s*</includedChangesets>)')
    log('  the areas of our store: in')


def step_pack(c):
    B, R, L, g, out, work = c.B, c.R, c.L, c.g, c.out, c.work
    if own_off():      # in no shop and no wardrobe; the pieces themselves stay in the files, so the save is not touched
        for f, how in (('shop_final.zmt', []), ('added_final.txt', ['--list'])):
            log('  ' + last(py('shopout.py', *how, B(STORE_FILES[f] if c.stores else f), c.F(f), R('shop', 'own_kinds.tsv'), ','.join(own_off()), out=L('shop'))))
    exe = g['exe']
    P = os.path.join(out, 'pack', 'wardrobe000'); M = os.path.join(out, 'mods')
    for d in ('data/itemdatabase', 'data/lang', 'data/metaped', 'data/ttdb/ui', 'data/ttdb/peds', 'changesets'):
        os.makedirs(os.path.join(P, d), exist_ok=True)
    os.makedirs(os.path.join(M, 'rpf'), exist_ok=True)
    I = os.path.join(P, 'data', 'itemdatabase')
    for arch, ent, f, name in (('catalog_rpf', E_CAT, 'catalog_final.zmt', 'catalog_sp.rpf'), ('shop_rpf', E_SHOP, 'shop_final.zmt', 'catalog_shop_sp.rpf'),
                               ('price_rpf', E_PRICE, 'price_final.zmt', 'catalog_price_sp.rpf'), ('awards_rpf', E_AWARDS, 'awards_final.zmt', 'catalog_awards_sp.rpf')):
        tgt = os.path.join(I, name)
        if os.path.exists(tgt): os.remove(tgt)
        vicerpf(exe, 'replace', '--out', tgt, f'{g[arch]}/{ent}', c.F(f), out=L('pack'))
    shutil.copy(B('unlocks_final.zmt'), os.path.join(I, 'catalog_unlocks_sp.zmt'))
    for f, name in (*KIT_FILES, ('paints_final.zmt', 'decoration_presets_wardrobe000.zmt')): shutil.copy(B(f), os.path.join(P, 'data', 'metaped', name))
    # lang: the game's american_minigame000 archive with 3 tables removed and 4 renamed, then our 4 entries
    for n in ('l0.rpf', 'l1.rpf', 'l2.rpf', 'l3.rpf', 'l4.rpf', 'lang.rpf'):
        if os.path.exists(B(n)): os.remove(B(n))
    need = store_needs(c) if c.stores else {'scenes': {}, 'map_text': {}, 'icons': []}
    vicerpf(exe, 'edit', *(['--mv', 'ag_tssau.zldbmt=global_wardrobe000.zldbmt'] if need['map_text'] else ['--rm', 'ag_tssau.zldbmt']), '--rm', 'global_minigame000.zldbmt', '--rm', 'tl_intro_bink_1440.zldbmt',
            '--mv', 'ag_hau.zldbmt=idb_clothing_wardrobe000.zldbmt', '--mv', 'ag_pagau.zldbmt=idb_shop_menu_wardrobe000.zldbmt',
            '--mv', 'ag_surau.zldbmt=idb_cosmetic_wardrobe000.zldbmt', '--mv', 'textdatabases_minigame000.zmt=textdatabases_wardrobe000.zmt', '-o', B('l0.rpf'), g['minigame_lang_rpf'], out=L('pack'))
    vicerpf(exe, 'replace', '--out', B('l1.rpf'), f'{B("l0.rpf")}/{E_NAMES}', B('names_final.zldbmt'), out=L('pack'))
    vicerpf(exe, 'replace', '--out', B('l2.rpf'), f'{B("l1.rpf")}/{E_MENU}', c.F('menu_final.zldbmt'), out=L('pack'))
    vicerpf(exe, 'replace', '--out', B('l3.rpf'), f'{B("l2.rpf")}/{E_LIST}', c.F('list_final.zmt'), out=L('pack'))
    vicerpf(exe, 'replace', '--out', B('lang.rpf'), f'{B("l3.rpf")}/{E_COSMETIC}', B('cosmetic_final.zldbmt'), out=L('pack'))
    if need['map_text']:
        os.replace(B('lang.rpf'), B('l4.rpf')); vicerpf(exe, 'replace', '--out', B('lang.rpf'), f'{B("l4.rpf")}/{E_GLOBAL}', B('global_stores.zldbmt'), out=L('pack'))
    for l in LANGS: shutil.copy(B('lang.rpf'), os.path.join(P, 'data', 'lang', f'{l}_wardrobe000.rpf'))
    # registration and our picture store (ours, from the recipe)
    for rel in ('setup2.xml', 'content.xml', 'changesets/ccs_wardrobe000_catalog.meta', 'changesets/ccs_wardrobe000_language.meta',
                'changesets/ccs_wardrobe000_metaped.meta', 'changesets/ccs_wardrobe000_ttdb.meta', 'data/ttdb/ui/ttdb_ui.ttpf', 'data/ttdb/peds/ttdb_peds.ttpf'):      # peds: our own contact lens pictures
        shutil.copy(R('pack', *rel.split('/')), os.path.join(P, *rel.split('/')))
    # the painted pictures of our own two watches go into the same store, and into the same list
    pictures = R('salon', 'pictures.tsv'); peds = os.path.join(P, 'data', 'ttdb', 'peds', 'ttdb_peds.ttpf')
    if os.path.exists(B('watches.ttpf')):
        py(os.path.join('..', 'watchpaint', 'watch_pictures.py'), 'join', R('pack', 'data', 'ttdb', 'peds', 'ttdb_peds.ttpf'), B('watches.ttpf'), peds, out=L('pack'))
        with open(pictures, encoding='utf-8') as f, open(R('kits', 'watch_pictures.tsv'), encoding='utf-8') as f2: t = f.read().rstrip('\n') + '\n' + f2.read()
        pictures = B('pictures_all.tsv')
        with open(pictures, 'w', encoding='utf-8', newline='\n') as f: f.write(t)
    # a picture of ours that stands in no METAPED_ASSETS list makes the game leave out the whole eye
    r = start([sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'tools', 'piclist', 'picture_list.py'), g['asset_list_zmt'], peds, pictures, os.path.join(P, 'data', 'metaped', 'ws_picture_list.zmt')], capture_output=True, text=True, errors='replace')
    if r.returncode: raise Fail('the list of our own pictures: ' + (r.stderr or r.stdout).strip()[-400:])
    if os.path.exists(B('cuts.ttpf')) and merge.state(c, 'swatches') != 'theirs':      # the emblem pictures of this build go into the same store
        py('cutprint.py', 'join', R('pack', 'data', 'ttdb', 'ui', 'ttdb_ui.ttpf'), B('cuts.ttpf'), os.path.join(P, 'data', 'ttdb', 'ui', 'ttdb_ui.ttpf'), out=L('pack'))
    if ZONES_ON and c.store: zones_file(c, P)      # before the places on the map: pack_list wants the lists without them
    if need['icons']:      # another icon on the map: worldblips.rpf with one entry changed, under a name of ours
        for d in ('levels/americas', 'changesets'): os.makedirs(os.path.join(P, d), exist_ok=True)
        blips_file(c)
        shutil.copy(B('blips2.rpf'), os.path.join(P, *BLIPS.split('/')))
        shutil.copy(R('immersive', 'pack', 'changesets', 'ccs_wardrobe000_worldblips.meta'), os.path.join(P, 'changesets'))
        pack_list(os.path.join(P, 'setup2.xml'), ['        <Item>wardrobe000_worldblips</Item>'],
                  r'<NameHash>GROUP_DEFAULT</NameHash>\s*<ContentChangeSets>\r?\n(?:\s*<Item>[^<]*</Item>\r?\n)*')
        pack_list(os.path.join(P, 'content.xml'), ['    <Item>', '      <loadPath>$(root)/changesets/ccs_wardrobe000_worldblips.meta</loadPath>', '      <changesetIncludeFlags>kDefault</changesetIncludeFlags>', '    </Item>'],
                  r'<includedChangesets>\r?\n(?:(?!</includedChangesets>).)*?</Item>\r?\n(?=\s*</includedChangesets>)')
    # mods\rpf: an archive another mod has its own version of is made from that one (merge.py)
    pl = merge.load(c); merge.check_current(c, pl); other = merge.foreign(pl)
    pistols = holster_guns(c, os.path.join(merge.base_dir(c, pl['data.rpf']) if 'data.rpf' in other else c.game, 'data.rpf'))
    for a in other: merge.pack(c, pl, a, os.path.join(M, 'rpf', a))
    # mods\rpf\data.rpf: the game's data.rpf + pause rows + pool size + tiles (one rebuild)
    dm = os.path.join(work, 'datamod'); shutil.rmtree(dm, ignore_errors=True)
    layout = json.load(open(B('pause_layout.json'))); by_vise = layout.get('vise')
    tgt = os.path.join(M, ROW_PLUGIN)
    if os.path.exists(tgt): os.remove(tgt)
    if by_vise: shutil.copy(R('pause', ROW_PLUGIN), tgt)
    tgt = os.path.join(M, CNF_PLUGIN)
    if os.path.exists(tgt): os.remove(tgt)
    if cnf(c.mods): shutil.copy(R('cnf', CNF_PLUGIN), tgt)      # always, also without a row: it is what loads the archive DLL
    for rel, src in (*([] if by_vise or layout.get('own') else [('data.rpf/' + merge.PAUSE + '.xml', B('pause_menu_main.xml'))]),
                     ('data.rpf/' + merge.CONFIG, B('gameconfig_final.zmt')), ('data.rpf/' + merge.TILES, B('swatches_final.zmt'))) if 'data.rpf' not in other else ():
        os.makedirs(os.path.dirname(os.path.join(dm, rel)), exist_ok=True); shutil.copy(src, os.path.join(dm, rel))
    for rel, src in pistols if 'data.rpf' not in other else ():
        os.makedirs(os.path.dirname(os.path.join(dm, 'data.rpf', rel)), exist_ok=True); shutil.copyfile(src, os.path.join(dm, 'data.rpf', rel))
    for name, entry in need['scenes'].items() if 'script.rpf' not in other else ():      # mods\rpf\script.rpf: the game's script.rpf with the racks of our stores
        q = os.path.join(dm, 'script.rpf', SCENES, entry + '.zmt'); os.makedirs(os.path.dirname(q), exist_ok=True)
        shutil.copy(os.path.join(B('stores'), 'scenes_out', name + '.zmt'), q)
    dout = os.path.join(work, 'datarpf'); shutil.rmtree(dout, ignore_errors=True)
    if os.path.isdir(dm): vicerpf(exe, 'mod', 'pack', '-o', dout, c.game, dm, out=L('pack'))
    if 'data.rpf' not in other: shutil.move(os.path.join(dout, 'data.rpf'), os.path.join(M, 'rpf', 'data.rpf'))
    if 'script.rpf' not in other:
        tgt = os.path.join(M, 'rpf', 'script.rpf')
        if os.path.exists(tgt): os.remove(tgt)
        if need['scenes']: shutil.move(os.path.join(dout, 'script.rpf'), tgt)
    # neither of the two is another mod's: store sign, backpacks, street bags and studio room in one pass, as without the merger
    if 'data.rpf' not in other and 'common.rpf' not in other and one_pass(c, M):
        models_whole(c, M)
        top_kits(c, M, P)
        make_addlist(c)
        lists_out(c, M)
        return
    ours_done(c)
    # the old way, one part after the other: with another mod's files, or when one_pass could not do it
    # what goes into data.rpf and common.rpf together: the marks of our store, the backpacks, the street bags, the studio room. Left out when the player kept one of the two as the other mod has it.
    data, common = (os.path.join(M, 'rpf', a) for a in ('data.rpf', 'common.rpf')); theirs = 'common.rpf' in other
    both = os.path.exists(data) and (os.path.exists(common) or not theirs)
    if both: commons = store_sign(c, data, common if theirs else None)
    else:
        commons = None if theirs else R('common'); log('  store sign, backpacks and studio room: left out, they need data.rpf and common.rpf')
        for n in ('store_sign.json', 'bag_models.json', 'npc_bags.json', 'studio_room.json', 'watch_models.json', 'top_models.json'):
            with open(B(n), 'w', encoding='utf-8') as f: json.dump({'data': 0, 'common': 0}, f)
    # mods\rpf\common.rpf: the game's common.rpf + our pack list entry data/levels/americas/dlclist.xml (+ area.meta and interiors.meta with the store's marks)
    if not theirs:
        if os.path.exists(common): os.remove(common)
        vicerpf(exe, 'repack', '--out', common, g['common_rpf'], commons, out=L('pack'))
    elif commons:           # the merged one is there already: only the two lists go in
        t = os.path.join(work, 'common_marks.rpf')
        if os.path.exists(t): os.remove(t)
        vicerpf(exe, 'repack', '--out', t, common, commons, out=L('pack')); os.replace(t, common)
    if both:
        bag_models(c, M)
        npc_bags(c, M)
        models_whole(c, M)
        watch_models(c, M)
        top_models(c, M)
        studio_room(c, M)
    top_kits(c, M, P)
    make_addlist(c)
    lists_out(c, M)


def holster_guns(c, data):
    """Three pistols of the game sit wrong in every holster; their holster point is set right in the models of `data`, the data.rpf that is built on.
    -> [(path in data.rpf, file)], also in build/holster_guns.json for the checks. Any trouble here leaves the pistols as they are."""
    done = []; d = os.path.join(HERE, 'tools', 'holsterguns'); w = c.B('holsterguns'); shutil.rmtree(w, ignore_errors=True)
    if os.path.isdir(d):
        try:
            if d not in sys.path: sys.path.insert(0, d)
            import gun_fix
            done = gun_fix.make(lambda p: merge.cat(c.g['exe'], f'{data}/{p}'), w, log)
        except (OSError, ValueError, KeyError) as e: done = []; log(f'  pistols in holsters: left out ({e})')
    with open(c.B('holster_guns.json'), 'w', encoding='utf-8') as f: json.dump(done, f)
    return done


def start_ours(c):
    """Starts tools/onepass/ours.py: makes the archives with our store's marks, the backpacks, the bags of the street and the studio room, below normal
    priority, while the other steps run. one_pass() waits for it. Needs only files of the game."""
    w = os.path.join(c.work, 'ours'); shutil.rmtree(w, ignore_errors=True); os.makedirs(w); tool = lambda n: os.path.join(HERE, 'tools', n)
    spec = {'vicerpf': VICERPF, 'exe': c.g['exe'], 'game': c.game, 'common': c.g['common_rpf'], 'commons': c.R('common'), 'work': w, 'workers': 1 if GENTLE else min(3, max(1, (os.cpu_count() or 1) // 4)),
            'sign': {'tools': SIGN_TOOLS, 'sign': STORE_SIGN, 'glass': STORE_GLASS, 'desk': STORE_DESK} if c.stores and STORE_SIGN and 'sign' not in LEAVE_OUT and os.path.isdir(SIGN_TOOLS) and not with_store(c) else None,
            **{k: tool(n) if k not in LEAVE_OUT and os.path.isdir(tool(n)) else None for k, n in (('backpacks', 'bagmodels'), ('street', 'npcbags'), ('studio', 'studio'), ('watches', 'watchmodels'), ('tops', 'topmodels'))}}
    c.ours, c.no_sign = None, with_store(c) and bool(STORE_SIGN) and 'sign' not in LEAVE_OUT
    try:
        with open(os.path.join(w, 'spec.json'), 'w', encoding='utf-8') as f: json.dump(spec, f)
        with open(os.path.join(w, 'ours.log'), 'w', encoding='utf-8') as f:
            c.ours = subprocess.Popen([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(HERE, 'tools', 'onepass', 'ours.py'), 'all', os.path.join(w, 'spec.json')], stdin=subprocess.DEVNULL, stdout=f, stderr=f,
                                      creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0) | getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if GENTLE: c.ours.wait(900)
    except (OSError, subprocess.TimeoutExpired) as e: log(f'  our archives: {e}')


def ours_done(c):
    """The program of start_ours() is not needed: wait for its end, so that nothing writes into the work folder any more."""
    p = getattr(c, 'ours', None)
    if p is None or p.poll() is not None: return
    try: p.wait(600)
    except subprocess.TimeoutExpired: p.kill()


def ours_stop(c):
    """The build ends early (an error, or the player said no): the program of start_ours() and what it started end too, or they go on writing
    into a folder that is being deleted, and the next install finds it there again."""
    p = getattr(c, 'ours', None)
    if p is None or p.poll() is not None: return
    try:
        if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError): pass
    try:
        if p.poll() is None: p.kill()
        p.wait(30)
    except (OSError, subprocess.SubprocessError): pass


def one_pass(c, M):
    """Puts all archives of start_ours() into the data.rpf just built and their lists into common.rpf, each file written once.
    -> False when anything went wrong: data.rpf is then as it was, and step_pack goes the old way."""
    if not hasattr(c, 'ours'): start_ours(c)      # the step inputs was skipped
    w = os.path.join(c.work, 'ours'); data, common = (os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf')); new = os.path.join(w, 'data.rpf'); exe = c.g['exe']
    try:
        if c.no_sign and not with_store(c): log('  the store was left out, so the shop at Ocean Beach gets our marks'); ours_stop(c); start_ours(c)
        if c.ours is None or c.ours.wait(600): raise RuntimeError('ours.py ended with an error')
        with open(os.path.join(w, 'result.json'), encoding='utf-8') as f: r = json.load(f)
        ws = [p for p in (os.path.join(HERE, 'tools', d, 'wssign.exe') for d in ('npcbags', 'storesign', 'bagmodels')) if os.path.exists(p)][0]      # the one of npcbags knows list files
        def add():      # checks itself: ours are found the way the game looks, all other entries byte for byte the same
            if r['archives']: run([ws, 'add', data, new, *(f'{e}={p}' for e, p in r['archives'])], out=c.L('pack'), env={'GAME_EXE': exe})
        def lists():
            if os.path.exists(common): os.remove(common)
            vicerpf(exe, 'repack', '--out', common, c.g['common_rpf'], r['common'], out=c.L('pack'))
            for n in r['lists']:
                x = start([VICERPF, 'cat', '--exe', exe, f'{common}/{n}'], capture_output=True)
                with open(os.path.join(r['common'], *n.split('/')), 'rb') as f:
                    if x.returncode or x.stdout != f.read(): raise RuntimeError('a list reads back differently')
        together(add, lists)
        if r['archives']: os.replace(new, data)
    except (Fail, OSError, RuntimeError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as e:
        if c.ours is not None and c.ours.poll() is None: c.ours.kill()
        if os.path.exists(new): os.remove(new)
        log(f'  our archives in one pass: no ({e}), one after the other instead'); return False
    for l in r['log']: log(l)
    none = {'data': 0, 'common': 0}
    for n, f in (('sign', 'store_sign.json'), ('backpacks', 'bag_models.json'), *((n, f) for n, f in (('street', 'npc_bags.json'), ('studio', 'studio_room.json'), ('watches', 'watch_models.json'), ('tops', 'top_models.json')) if n in r['counts'])):
        with open(c.B(f), 'w', encoding='utf-8') as g: json.dump(r['counts'].get(n, none), g)
    if r['archives']: log(f'  {len(r["archives"])} files of ours put into data.rpf in one pass')
    return True


def store_sign(c, data, merged=None):
    """Puts the small archives with our store's marks (sign, glass, letters behind the desk) into `data` (the data.rpf just built);
    returns the folder of changed files for common.rpf. build/store_sign.json says how many entries and lists that makes. Any
    trouble here leaves the marks out, never the store."""
    done = {'data': 0, 'common': 0}; commons = None if merged else c.R('common')      # merged: the common.rpf made with another mod's
    if c.stores and STORE_SIGN and 'sign' not in LEAVE_OUT and os.path.isdir(SIGN_TOOLS) and not with_store(c):
        if SIGN_TOOLS not in sys.path: sys.path.insert(0, SIGN_TOOLS)
        import sign_build as B
        exe, w = c.g['exe'], os.path.join(c.work, 'storesign'); new = os.path.join(w, 'data.rpf')
        shutil.rmtree(w, ignore_errors=True); os.makedirs(w)
        try:
            ours = B.archives(VICERPF, exe, os.path.join(c.game, 'levels.rpf'), w, STORE_SIGN, STORE_GLASS, STORE_DESK, log)
            ours, lists = B.fit(lambda e: B.run(VICERPF, 'cat', '--exe', exe, f"{merged or c.g['common_rpf']}/{e}"), ours, log)
            if lists:
                log('  store sign: ' + B.add(exe, data, new, ours))
                both = os.path.join(w, 'common'); shutil.copytree(commons, both) if commons else os.makedirs(both)
                for path, d in lists.items():
                    p = os.path.join(both, *path); os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, 'wb') as f: f.write(d)
                n = len(ours) + sum(len(B.run(VICERPF, 'ls', '--exe', exe, p).splitlines()) for _, p in ours)
                os.replace(new, data); commons, done = both, {'data': n, 'common': len(lists)}
            else: log('  store sign: left out, the store stays as it is')
        except (RuntimeError, OSError, ValueError) as e: log(f'  store sign: left out ({e}), the store stays as it is')
    with open(c.B('store_sign.json'), 'w', encoding='utf-8') as f: json.dump(done, f)
    return commons


def bag_models(c, M):
    """Three backpacks of the game hang on the hips; made again from the player's own models they follow the upper back. Any trouble
    here leaves them as the game has them. build/bag_models.json says how many entries that adds."""
    done = {'data': 0, 'common': 0}; d = os.path.join(HERE, 'tools', 'bagmodels')
    if os.path.isdir(d) and 'backpacks' not in LEAVE_OUT:
        if d not in sys.path: sys.path.insert(0, d)
        import bag_build
        done = bag_build.into(VICERPF, c.g['exe'], c.game, *(os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf')), os.path.join(c.work, 'bagmodels'), log)
    with open(c.B('bag_models.json'), 'w', encoding='utf-8') as f: json.dump(done, f)


LEFT_OUT, FEW = [], 3      # pieces of ours this build left out (easy.py names them at the end); more than so many = stop


def models_whole(c, M):
    """Every bag, hat and boot model of ours must be in the data.rpf just made. A few pieces whose own file of the game is another one than we know (a game
    update) are left out and named, here and at the end of the install. Anything else missing, or many: stop, before anything is installed."""
    LEFT_OUT.clear(); d = os.path.join(HERE, 'tools', 'npcbags')
    if not os.path.isfile(os.path.join(d, 'models_whole.py')): return
    if d not in sys.path: sys.path.insert(0, d)
    import models_whole as W
    n, gone, theirs, ours = W.look(VICERPF, c.g['exe'], c.game, os.path.join(M, 'rpf', 'data.rpf'))
    if not gone: log(f'  our models: all {n} are in data.rpf'); return
    if theirs: log(f'  our models: the game file they are made from is not the one we know: {"; ".join(theirs)}')
    if ours: log(f'  our models: NOT MADE: {"; ".join(ours)}')
    if not ours and len(theirs) <= FEW:
        LEFT_OUT[:] = theirs; log(f'  our models: {n - gone} of {n} are in data.rpf, {len(theirs)} left out: {"; ".join(theirs)}. Everything else is made'); return
    if ours: e = Fail(f'{gone} of the {n} model files for our hats, boots and bags could not be made. Nothing was changed'); e.advice = 'The reason is in the lines above. Please send us the file setup.log.'
    else: e = Fail(f'{len(theirs)} of our hats, boots and bags cannot be made from your game files. Nothing was changed'); e.advice = 'Your game was probably updated. Please look for a newer version of this mod.'
    raise e


def npc_bags(c, M):
    """Bags the people in the street carry (world objects), made into clothing out of the player's own game. A bag whose file is another than
    the known one is left out: its piece then shows nothing on the body. build/npc_bags.json says how many entries that adds."""
    done = {'data': 0, 'common': 0}; d = os.path.join(HERE, 'tools', 'npcbags')
    if os.path.isdir(d):
        import subprocess
        r = subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(d, 'prop_build.py'), VICERPF, c.g['exe'], c.game, *(os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf')), os.path.join(c.work, 'npcbags'), c.B('npc_bags.json')],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        for l in (r.stdout + r.stderr).splitlines(): log(l)
        if r.returncode == 0: return
    with open(c.B('npc_bags.json'), 'w', encoding='utf-8') as f: json.dump(done, f)


def watch_models(c, M):
    """Watches only one of the two had, made in the other one's size out of the player's own game. A watch whose file is another than the known one
    is left out: its pieces then show nothing on the wrist. build/watch_models.json says how many entries that adds."""
    done = {'data': 0, 'common': 0}; d = os.path.join(HERE, 'tools', 'watchmodels')
    if os.path.isdir(d):
        r = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(d, 'watch_build.py'), VICERPF, c.g['exe'], c.game, *(os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf')), os.path.join(c.work, 'watchmodels'), c.B('watch_models.json')],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        for l in (r.stdout + r.stderr).splitlines(): log(l)
        if r.returncode == 0: return
    with open(c.B('watch_models.json'), 'w', encoding='utf-8') as f: json.dump(done, f)


def top_models(c, M):
    """The Crew T-Shirt under body armor: two shapes of our own whose open back ends under the plate, made out of the player's own game. Any trouble leaves
    them out, and top_kits() then leaves the colours as they are. build/top_models.json says how many entries that adds."""
    done = {'data': 0, 'common': 0}
    if os.path.isdir(TOPS_DIR):
        r = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(TOPS_DIR, 'top_build.py'), VICERPF, c.g['exe'], c.game, *(os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf')), os.path.join(c.work, 'topmodels'), c.B('top_models.json')],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        for l in (r.stdout + r.stderr).splitlines(): log(l)
        if r.returncode == 0: return
    with open(c.B('top_models.json'), 'w', encoding='utf-8') as f: json.dump(done, f)


TOPS_DIR = os.path.join(HERE, 'tools', 'topmodels')
def tops_there(c, M):
    """'' when the two archives just built hold the shapes of top_models(), else what is missing"""
    r = start([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(TOPS_DIR, 'top_build.py'), '--there', VICERPF, c.g['exe'], *(os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf'))], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return '' if r.returncode == 0 and last(r.stdout) == 'THERE' else last(r.stdout) or last(r.stderr) or f'ended with {r.returncode}'


def top_kits(c, M, P):
    """The last thing done to the kit file: the colours of the Crew T-Shirt name the shapes of top_models(). Only when those shapes are read back from the
    archives just built: a colour that names a shape the game does not have shows nothing. build/top_models.json: "kits" = the colours do name them."""
    f = c.B('top_models.json'); n = {'data': 0, 'common': 0}
    if os.path.exists(f):
        with open(f, encoding='utf-8') as h: n = json.load(h)
    n['kits'] = False
    if n['data']:
        a, b, lib, out = c.B(KIT_FILES[0][0]), c.B('kits_tops.zmt'), '--lib=' + TOOLS, c.L('kits'); tool = os.path.join('..', 'topmodels', 'twin_kits.py')
        why = tops_there(c, M)
        if not why:
            try:
                py(tool, a, c.g['kits_zmt'], b, lib, out=out); said = last(py(tool, '--check', a, b, c.g['kits_zmt'], lib, out=out))
                if 'inline_array: 2' not in last(py('rules.py', b, out=out, ok=(0, 1)), 3) or not last(py('fixcheck.py', b, out=out, ok=(0, 1))).strip().endswith(': 0'): raise Fail('the new kit file breaks a rule')      # as for kits_final in verify_built
                d = c.B('kits_fit.zmt'); fit = os.path.join('..', 'topmodels', 'fit_kits.py')      # then the wigs: they hide the own hair
                try:
                    py(fit, b, c.g['kits_zmt'], d, lib, out=out); told = last(py(fit, '--check', b, d, c.g['kits_zmt'], lib, out=out))
                    if 'inline_array: 2' not in last(py('rules.py', d, out=out, ok=(0, 1)), 3) or not last(py('fixcheck.py', d, out=out, ok=(0, 1))).strip().endswith(': 0'): raise Fail('the new kit file breaks a rule')
                    os.replace(d, b); log('  wigs hide the own hair: ' + told)
                except (Fail, OSError) as e: log(f'  wigs: left as they were ({e})')
                put(b, os.path.join(P, 'data', 'metaped', KIT_FILES[0][1])); n['kits'] = True; log('  shirts under armor, colours: ' + said)
            except (Fail, OSError) as e: why = e
        if why: log(f'  shirts under armor: the colours stay as they were ({why})')
    else: log('  shirts under armor: no shapes of ours, the colours stay as they were')
    with open(f, 'w', encoding='utf-8') as h: json.dump(n, h)


def studio_room(c, M):
    """The studio of the shop page as a real room: four archives made out of the player's own game, and their lines at the end of two lists of
    the game. Any trouble leaves it out: the plugin then shows its own room, as before. build/studio_room.json says how many entries it adds."""
    done = {'data': 0, 'common': 0}; d = os.path.join(HERE, 'tools', 'studio')
    if os.path.isdir(d):
        try:
            r = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(d, 'studio_add.py'), VICERPF, c.g['exe'], c.game, *(os.path.join(M, 'rpf', f) for f in ('data.rpf', 'common.rpf')), os.path.join(c.work, 'studio'), c.B('studio_room.json')],
                               capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            for l in r.stdout.splitlines(): log(l)
            if r.returncode == 0: return
            log(f'  studio room: left out ({last(r.stderr).strip()[-300:] or r.returncode}); the plugin shows its own room, as before')
        except OSError as e: log(f'  studio room: left out ({e}); the plugin shows its own room, as before')
    with open(c.B('studio_room.json'), 'w', encoding='utf-8') as f: json.dump(done, f)


# ---- the store in Decor District (add-on new_store) --------------------------------------------------------------------
STORE_DIR = os.path.join(HERE, 'tools', 'leonidastore'); STORE_OFF = []; STORE_GB = 3.0      # why it was left out, for the last page; free space while it is made
def store_note(why, words):
    """The store stays out, everything else goes on. The words are for the player."""
    log(f'  the store in Decor District: left out ({why})'); STORE_OFF[:] = [words]; return False


def with_store(c):
    """The store is in, or still being made. Our clothes are sold there then, and the shop at Ocean Beach looks as in the game."""
    return bool(getattr(c, 'store', False) or getattr(c, 'store_job', None))


def start_store(c):
    """Starts tools/leonidastore/store_build.py beside the other steps, below normal priority: it takes minutes and needs only files of the game."""
    c.store, c.store_job = False, None; STORE_OFF.clear(); os.environ['WS_NO_NEW_STORE'] = '1'
    if not c.stores or 'new_store' in LEAVE_OUT or not os.path.isdir(STORE_DIR): return
    w = os.path.join(c.work, 's'); shutil.rmtree(w, ignore_errors=True); os.makedirs(w)
    free = shutil.disk_usage(c.work).free / 1e9
    if free < STORE_GB: return store_note(f'{free:.1f} GB free, {STORE_GB} needed', f'there was not enough disk space for it ({STORE_GB:.0f} GB)')
    long = len(os.path.abspath(w)) - 120
    if long > 0: return store_note(f'the path of the unpacked mod folder is {long} characters too long', f'the path of the folder you unpacked this mod into is {long} characters too long. Move that whole folder to a short place, for example C:\\Leonida, and run Install.bat there again')
    try:
        with open(os.path.join(w, 'store.log'), 'w', encoding='utf-8') as f:
            c.store_job = subprocess.Popen([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(STORE_DIR, 'store_build.py'), VICERPF, os.path.join(HERE, 'tools', 'studio', 'wssign.exe'), c.game, os.path.join(w, 'w'), os.path.join(w, 'o')],
                                           stdin=subprocess.DEVNULL, stdout=f, stderr=f, env={**os.environ, **({'STORE_GENTLE': '1'} if GENTLE else {})}, creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0) | getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if GENTLE: c.store_job.wait(3600)
    except (OSError, subprocess.TimeoutExpired) as e: store_stop(c); store_note(e, 'it could not be made')


def store_stop(c):
    """The program of start_store() and what it started end, so that nothing writes into the work folder any more."""
    p = getattr(c, 'store_job', None); c.store_job = None
    if p is None or p.poll() is not None: return
    try:
        if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if p.poll() is None: p.kill()
        p.wait(30)
    except (OSError, subprocess.SubprocessError): pass


def store_ready(c):
    """Waits for the store. True: its files lie in <work>/s/o and nothing of another mod stands in its corner of the city. Asked once, before the step that puts it on the map."""
    if not hasattr(c, 'store_job'): start_store(c)      # the step inputs was skipped
    p = c.store_job
    if p is None: return c.store
    w = os.path.join(c.work, 's'); t = os.path.join(w, 'store.log')
    if p.poll() is None: log('  the store in Decor District is still being made, this can take some minutes')
    try: rc = p.wait(3600)
    except subprocess.TimeoutExpired: store_stop(c); return store_note('no end after an hour', 'making it took too long')
    c.store_job = None
    with open(t, encoding='utf-8', errors='replace') as f: said = f.read()
    for l in said.splitlines()[-40:] if rc else [last(said)]: log('    ' + l)
    if rc:
        full = 'space' in said.lower() or 'errno 28' in said.lower() or shutil.disk_usage(c.work).free < 2e8
        return store_note(last(said), 'there was not enough disk space for it' if full else 'it could not be made from your game')
    pl = merge.load(c); other = merge.foreign(pl)
    r = start([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(STORE_DIR, 'store_add.py'), 'look', VICERPF, c.g['exe'], c.game, c.mods or '-', os.path.join(merge.base_dir(c, pl['data.rpf']), 'data.rpf') if 'data.rpf' in other else '-'],
              capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode == 3:
        for l in r.stdout.splitlines(): log('  changes the same corner of the city: ' + l)
        f = last(r.stdout); n = os.path.basename(os.path.dirname(f)) if 'pack' in f.replace('\\', '/').lower().split('/') else os.path.basename(f)
        return store_note('another mod is there', f'another mod changes the same building ({n})')
    if r.returncode: return store_note(last(r.stderr) or r.returncode, 'your other mods could not be looked at')
    c.store = True; os.environ.pop('WS_NO_NEW_STORE', None); return True


def store_add(c):
    """The store into the finished files of step pack. False: every file is as it was."""
    P, M = os.path.join(c.out, 'pack', 'wardrobe000'), os.path.join(c.out, 'mods', 'rpf'); pair = [os.path.join(M, f) for f in ('data.rpf', 'common.rpf')]
    if not all(map(os.path.exists, pair)): return store_note('it needs data.rpf and common.rpf', 'you kept a file of another mod that it needs')
    r = start([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(STORE_DIR, 'store_add.py'), 'add', VICERPF, c.g['exe'], c.game, *pair, P, os.path.join(c.work, 's', 'o'), os.path.join(c.work, 's', 'a'), c.B('new_store.json')],
              capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode: return store_note(last(r.stdout) or last(r.stderr) or r.returncode, 'it does not fit your game files')
    log(last(r.stdout)); return True


# ---- our two vehicles at the store (add-on store_cars) ----------------------------------------------------------------
CARS_DIR = os.path.join(HERE, 'tools', 'leonidacars'); CARS_OFF = []; CARS_GB = 2.5      # why they were left out, for the last page; free space while they go in
CARS_FILES = ('catalog_final.zmt', 'price_final.zmt', 'awards_final.zmt', 'unlocks_final.zmt', 'names_final.zldbmt')


def cars_run(c, what, *a):
    r = start([sys.executable, '-I', '-X', 'utf8', '-B', os.path.join(CARS_DIR, 'cars.py'), what, VICERPF, c.g['exe'], c.game, os.path.join(HERE, 'tools', 'psinw'), *a], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode == 0: log(last(r.stdout)); return True
    why = last(r.stdout) if r.stdout.strip() else last(r.stderr) if r.stderr.strip() else f'exit {r.returncode}'
    log(f'  our vehicles: left out ({why})'); CARS_OFF[:] = ['they do not fit your game files']; return False


def cars_undo(c):
    """The finished catalogs and names as they were before our two vehicles went in. Only files that still are the ones cars_make() put there."""
    d = os.path.join(c.work, 'v0')
    if os.path.exists(os.path.join(d, 'put.json')):
        with open(os.path.join(d, 'put.json'), encoding='utf-8') as f: put = json.load(f)
        for n, sha in put.items():
            if os.path.exists(c.B(n)) and sha256(c.B(n)) == sha: shutil.copyfile(os.path.join(d, n), c.B(n))
    shutil.rmtree(d, ignore_errors=True)


def cars_make(c):
    """Builds the vehicles beside the finished files, then puts their two items into the catalogs and names."""
    CARS_OFF.clear(); cars_undo(c)
    if 'store_cars' in LEAVE_OUT or not os.path.isdir(CARS_DIR): return False
    free = shutil.disk_usage(c.work).free / 1e9
    if free < CARS_GB: log(f'  our vehicles: left out ({free:.1f} GB free, {CARS_GB} needed)'); CARS_OFF[:] = [f'there was not enough disk space for them ({CARS_GB} GB)']; return False
    names = [os.path.relpath(c.F(n), c.wb) for n in CARS_FILES]; w, d = os.path.join(c.work, 'v'), os.path.join(c.work, 'v0')
    if not cars_run(c, 'make', c.wb, w, *names): shutil.rmtree(w, ignore_errors=True); return False
    os.makedirs(d, exist_ok=True)
    for n in names: shutil.copyfile(c.B(n), os.path.join(d, n))
    with open(os.path.join(d, 'put.json'), 'w', encoding='utf-8') as f: json.dump({n: sha256(os.path.join(w, 'cat', n)) for n in names}, f)
    for n in names: shutil.copyfile(os.path.join(w, 'cat', n), c.B(n))
    return True


def step_pack_all(c):
    """Step pack, then the store. When it cannot go in, stores and pack are made once more without it: no place on the map for a store that is not there."""
    none = lambda: json.dump({'data': 0, 'common': 0}, open(c.B('new_store.json'), 'w'))
    no_cars = lambda: json.dump({'data': 0, 'common': 0}, open(c.B('store_cars.json'), 'w'))
    none(); no_cars(); on = store_ready(c); cars = on and cars_make(c); step_pack(c); there = on and store_add(c)
    if there and cars and not cars_run(c, 'add', *(os.path.join(c.out, 'mods', 'rpf', f) for f in ('data.rpf', 'common.rpf')), os.path.join(c.out, 'pack', 'wardrobe000'), os.path.join(c.work, 'v'), c.B('store_cars.json')):
        no_cars(); cars_undo(c); step_pack(c); there = store_add(c)      # once more without them
    if on and not there:
        cars_undo(c); no_cars()
        c.store = False; os.environ['WS_NO_NEW_STORE'] = '1'; none(); step_stores(c)
        P = os.path.join(c.out, 'pack', 'wardrobe000')      # the areas of the store, written by the first round
        for f in (ZONES, 'changesets/ccs_wardrobe000_gameshapes.meta'):
            if os.path.exists(os.path.join(P, f)): os.remove(os.path.join(P, f))
        d = os.path.dirname(os.path.join(P, ZONES))
        if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)
        step_pack(c)


def lists_out(c, M):
    """the plugin's lists beside our archives: the add list and, with our pages, what of the game's own clothes is open or locked there"""
    shutil.copyfile(c.F('added_final.txt'), os.path.join(M, 'WardrobeStudio_added.txt'))
    with open(c.R('price', 'outfits.tsv'), encoding='utf-8') as f: keys = sorted({l.split('\t')[0].strip().upper() for l in f if l.strip() and not l.startswith('#')})
    with open(os.path.join(M, OUTFIT_KEYS), 'w', encoding='ascii', newline='\n') as f: f.write('\n'.join(keys) + '\n')      # the plugin shows outfits that a save hides (GitHub 69)
    if game_page(c): shutil.copyfile(c.B('game_page_marks.txt'), os.path.join(M, PAGE_MARKS))


def make_addlist(c):
    """mods\\WardrobeStudio_added.txt ("<id> <template> <j|l>" per line; a game piece has a tab and "g"
    behind it: shown, never given): the pieces the plugin can give. Round 3's
    pieces, the 4 robes, round 4's pieces, then the game pieces that are
    outfit members (so an outfit is complete once the list is given)."""
    B, R, L = c.B, c.R, c.L
    who = f"--who={R('records', 'who.tsv')}"
    py('addlist.py', B('added_all.txt'), who, *c.R3, out=L('pack'))
    py('addlist.py', B('added_r4.txt'), who, c.ROBES, c.R4, out=L('pack'))
    game = {l.strip() for l in open(R('records', 'game_items.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')}
    n = 0
    with open(B('added_clothes.txt'), 'w', encoding='utf-8', newline='') as f:
        for p in (B('added_all.txt'), B('added_r4.txt'), R('records', 'added_extra.txt')):
            for l in open(p, encoding='utf-8', newline='').read().splitlines(True):
                if l.split() and l.split()[0] in game: l = l.rstrip('\r\n') + '\tg' + l[len(l.rstrip('\r\n')):]; n += 1
                f.write(l)
    log(f'  add list: {n} of {len(game)} game pieces marked g')
    if n != len(game): raise Fail('add list: game pieces missing')
    log('  ' + last(py('salonwrite.py', 'addlist', c.R('salon'), B('added_clothes.txt'), B('added_final.txt'), out=L('pack'))))


def step_verify(c):
    verify_packed(c.out, c.wb, c.g, c)


def step_manifest(c):
    man = {'setup': SETUP_VERSION, 'edition': c.edition, 'files': {}}
    if os.path.exists(c.B('pause_rows.json')): man['pause_rows'] = json.load(open(c.B('pause_rows.json')))
    if os.path.exists(c.B('pause_layout.json')): man['larp_row'] = json.load(open(c.B('pause_layout.json')))['larp_row']
    man['merge'], man['looked_at_mods'] = merge.summary(merge.load(c)), bool(c.mods)
    for r_, _, fs in os.walk(c.out):
        for f in fs:
            p = os.path.join(r_, f); rel = os.path.relpath(p, c.out).replace('\\', '/')
            if rel in ('setup.log', 'manifest.json') or rel.startswith('_work/'): continue
            man['files'][rel] = {'size': os.path.getsize(p), 'sha256': sha256(p)}
    json.dump(man, open(os.path.join(c.out, 'manifest.json'), 'w'), indent=1, sort_keys=True)
    log(f'  {len(man["files"])} files in <out>')


# ---- FURTHER STEPS (slot) ------------------------------------------------------------------------------------------
# A further tool (e.g. "pictures": World Builder's object thumbnails drawn from the player's own model files) adds
# itself WITHOUT editing this file: one JSON file in `steps\` beside setup.py, e.g. steps\pictures.json:
#   {"name": "pictures", "title": "World Builder object pictures",
#    "run": ["{python}", "{setup}/tools/pictures/pictures.py", "--game", "{game}", "--exe", "{exe}",
#            "--out", "{out}/mods/WorldBuilder/pictures", "--work", "{work}/pictures"]}
# It runs after "verify" and before "manifest" (so its files are in manifest.json and are installed / uninstalled
# like the rest: put them under {out}/mods/... or {out}/pack/wardrobe000/...). It can be skipped / run alone by
# name like the built-in steps. Its exit code must be 0; its output goes to <work>/build/<name>.log (redacted).
STEPS_DIR = os.path.join(HERE, 'steps')


def further_steps():
    out = []
    if os.path.isdir(STEPS_DIR):
        for f in sorted(os.listdir(STEPS_DIR)):
            if not f.lower().endswith('.json'): continue
            d = json.load(open(os.path.join(STEPS_DIR, f), encoding='utf-8'))
            out.append((d['name'], d.get('title', d['name']), (lambda c, d=d: run_further(c, d)), None))
    return out


def run_further(c, d):
    sub = {'python': sys.executable, 'setup': HERE, 'game': c.game, 'out': c.out, 'work': c.work, 'mods': c.mods or '',
           'exe': c.g['exe'], 'vicerpf': VICERPF}
    run([a.format(**sub) for a in d['run']], out=c.L(d['name']))


# name, title, function, files it leaves in <work>/build (checked when the step is skipped)
STEPS = [
    ('inputs',  'read the game files',                                step_inputs,  None),
    ('merge',   "other mods' changes to the archives we change too",  step_merge,   [merge.PLAN]),
    ('shop',    'wardrobe menus (catalog_shop_sp)',                   step_shop,    ['shop_clothes.zmt', 'o_order.zmt', 'o_split.zmt', 'o_ptabs.zmt', 'labels_split.json', 'labels_pagetabs.json', 'labels_sections.json', 'labels_tabs.json', 'labels_tabs_r4.json', 'shop_sections.zmt']),
    ('catalog', 'items (catalog_sp), names, camera tags',             step_catalog, ['catalog_clothes.zmt', 'text_items.json']),
    ('awards',  'awards, unlocks, tiles',                             step_awards,  ['awards_clothes.zmt', 'unlocks_clothes.zmt', 'swatches_clothes.zmt']),
    ('prices',  'prices and outfit bundles (catalog_price_sp)',       step_prices,  ['price_clothes.zmt']),
    ('text',    'text tables (our names and menu labels)',            step_text,    ['names_final.zldbmt', 'menu_clothes.zldbmt', 'list_final.zmt']),
    ('kits',    'kits (character_kits_wardrobe000), outfit twins',    step_kits,    ['kits_clothes.zmt', 'kits_fox.zmt', 'kits_r3.zmt', 'kits_r4.zmt', 'kits_r9.zmt']),
    ('salon',   'salon and tattoos: styles, colours, tabs, kits, cameras', step_salon, ['paints_final.zmt', 'shop_final.zmt', 'catalog_final.zmt', 'awards_final.zmt', 'unlocks_final.zmt', 'swatches_final.zmt', 'price_final.zmt', 'menu_final.zldbmt', 'cosmetic_final.zldbmt', 'kits_final.zmt', 'kits_salon2.zmt', 'kits_salon_final.zmt', 'kits_tattoos1.zmt', 'kits_tattoos_final.zmt']),
    ('stores',  'stores: racks, prices, names, places on the map',    step_stores,  [*STORE_FILES.values(), 'stores_needs.json']),   # Immersive only
    ('pause',   'pause-menu rows (one per installed mod)',            step_pause,   ['pause_layout.json']),
    ('pool',    'pool sizes (clothing items, unlock flags)',          step_pool,    ['gameconfig_final.zmt']),
    ('checks',  'checks (each written file, limits, runtime pools)',  step_checks,  []),
    ('pack',    'pack',                                               step_pack_all, []),
    ('verify',  'read back + verify the packed files',                step_verify,  []),
    # <- further steps from steps\*.json run here
    ('manifest', 'manifest',                                          step_manifest, []),
]


def all_steps(edition=EDITION):
    return [s for s in STEPS[:-1] if s[0] != 'stores' or edition in WITH_STORES] + further_steps() + STEPS[-1:]


def build(game, out, work, keep, mods=None, pause_rows=None, skip=(), only=None, layer_row='auto', edition=EDITION):
    t0 = datetime.datetime.now()
    lost = missing_files()      # before anything is made: some parts would otherwise be left out without a word
    if lost: raise missing_fail(lost)
    if edition not in [v['id'] for v in editions()]: raise Fail(f'this download does not hold the version "{edition}"')
    c = Ctx(game, out, work, mods, pause_rows, layer_row)
    c.edition = edition                    # for the steps; step_manifest hands it on to install()
    steps = all_steps(edition)
    names = [s[0] for s in steps]
    for n in list(skip) + list(only or []):
        if n not in names: raise Fail(f'no step "{n}" (steps: {", ".join(names)})')
    try:
        for i, (name, title, fn, leaves) in enumerate(steps):
            if (only is not None and name not in only) or name in skip:
                if name == 'inputs':   # the input list of the kept work folder; still checked against supported.json
                    p = os.path.join(work, 'inputs.json')
                    if not os.path.exists(p): raise Fail('step inputs skipped but the work folder has no inputs.json (use --keep-work on the first run)')
                    c.g = json.load(open(p))
                    c.bad, c.hashes = check_inputs(c.g)
                missing = [f for f in (leaves or []) if not os.path.exists(c.B(f))]
                if missing: raise Fail(f'step {name} skipped but its files are not in the work folder: {", ".join(missing)}')
                log(f'-- {i + 1}. {title}: skipped (files of an earlier run)')
                continue
            log(f'== {i + 1}. {title}')
            if c.g is None and name != 'inputs': raise Fail('internal: inputs not read')
            os.environ['WS_GAME_TEXT'] = os.path.join(work, 'text')
            ts = datetime.datetime.now()
            try: fn(c)
            except Fail as e:
                if (not e.advice or e.guess) and other_files(c.bad):
                    e.advice = (f'Your game was not changed. The likely cause is {merge.names_and(other_files(c.bad))}, which is not the original. '
                                'Put the original back, then run Install.bat again.')
                raise
            log(f'   ({name}: {(datetime.datetime.now() - ts).total_seconds():.0f} s)')
    finally: ours_stop(c); store_stop(c)      # nothing to do when all went well
    log(f'BUILD DONE: <out> ({(datetime.datetime.now() - t0).seconds // 60} min)')
    if not keep: shutil.rmtree(work, ignore_errors=True)


def last(text, n=1):
    ls = [l for l in text.strip().splitlines() if l.strip()]
    return ls[-n] if ls else ''


def side_by_side(jobs):
    """Read-only checks at the same time. A job gives (lines for the log, names of what is wrong); the log keeps the order of the list."""
    with concurrent.futures.ThreadPoolExecutor(max(2, min(6, os.cpu_count() or 2))) as ex:
        bad = []
        for f in [ex.submit(j) for j in jobs]:
            lines, wrong = f.result(); bad += wrong
            for l in lines: log('  ' + l)
    return bad


def verify_built(wb, g, c):
    B = lambda n: os.path.join(wb, n)
    R = c.R
    jobs = []
    # what the player left to the other mod is not ours to check
    own_pools, own_tiles = merge.state(c, 'gameconfig') != 'theirs', merge.state(c, 'swatches') != 'theirs'
    if not own_pools: log('  limits: the size limits are the other mod\'s, not checked')
    if not own_tiles: log('  tiles: the other mod\'s, not checked')
    def tool(name, *a): return py(name, *a, out=B(f'checks_{len(jobs)}_{name[:-3]}_{hashlib.md5(repr(a).encode()).hexdigest()[:6]}.log'), ok=(0, 1))
    def job(fn, *a): jobs.append(lambda: fn(*a))
    def table(f):
        r = last(tool('rules.py', B(f + '.zmt'))).strip(); x = last(tool('fixcheck.py', B(f + '.zmt'))).strip()
        return [f'{f}: {r} / {x}'], [] if r.endswith('ALL RULES OK') and x.endswith(': 0') else [f]
    def kitfile(f):
        rk = last(tool('rules.py', B(f + '.zmt')), 3).strip(); x = last(tool('fixcheck.py', B(f + '.zmt'))).strip()
        return [f'{f}: {rk} (the game kit file\'s own known 2) / {x}'], [] if 'inline_array: 2' in rk and x.endswith(': 0') else [f]
    def line(label, wrong, ok, name, *a):      # one tool whose last line says it all
        t = last(tool(name, *a)).strip()
        return [f'{label}: {t}'], [] if ok(t) else [wrong]
    def twins():
        t = tool('kitbundlewrite.py', '--same', B('kits_r9.zmt'), B('kits_clothes.zmt'))
        return ['outfit twins (kitbundlewrite --same): ' + ' / '.join(t.strip().splitlines()[-2:])], [] if last(t).strip() == 'LSCH identical' else ['kit twins']
    def buy():
        t = tool('buycheck.py', B('awards_final.zmt'), B('added_final.txt'), '--locked=' + R('records', 'game_locked.txt'), *c.R3, c.ROBES, c.R4, c.OUTF, B('salon_records.json'))
        return ['can be bought: ' + ' / '.join(t.strip().splitlines()[-2:])], [] if last(t).strip() == 'BUY OK' else ['items that cannot be bought']
    def cat():
        t = tool('check.py', g['catalog_zmt'], B('catalog_final.zmt'))
        return ['catalog vs game: ' + last(t).strip()[-300:]], [] if last(t).strip() == 'ALL OK' else ['catalog check']
    def salon():
        t = tool('salonwrite.py', 'check', R('salon'), *(B(f + '_final.zmt') if f != 'swatches' or own_tiles else '-' for f in ('catalog', 'shop', 'price', 'swatches', 'kits_salon', 'kits_tattoos', 'kits')))
        return ['salon and tattoos: ' + ' / '.join(t.strip().splitlines()[-2:])], [] if last(t) == 'SALON OK' else ['salon and tattoos']
    def places():      # each salon kind: class, slot, paths, cost, unlocks, store
        t = tool('salonplaces.py', R('salon'), *(B(f + '_final.zmt') for f in ('catalog', 'shop', 'price', 'awards', 'unlocks')))
        return ['salon kinds, every place: ' + last(t)], [] if last(t) == 'PLACES OK' else ['a salon kind that cannot be bought or kept']
    def limits():
        # every u16 count of the files under 65,535, and the RUNTIME unlock flag pool of the gameconfig that ships
        # must be LARGER than the unlock index (pieces AND outfits use one entry each; past the pool the store hides tiles)
        lim = B('limits'); shutil.rmtree(lim, ignore_errors=True); os.makedirs(lim)
        for src, dst in (('shop_final.zmt', 'shop.zmt'), ('price_final.zmt', 'price.zmt'), ('catalog_final.zmt', 'catalog.zmt'),
                         ('awards_final.zmt', 'awards.zmt'), ('unlocks_final.zmt', 'unlocks.zmt'), ('kits_final.zmt', 'kit.zmt'),
                         ('names_final.zldbmt', 'names.zldbmt'), ('menu_final.zldbmt', 'menu.zldbmt'), ('added_final.txt', 'added.txt'),
                         *([('gameconfig_final.zmt', 'gameconfig.zmt')] if own_pools else [])):
            shutil.copyfile(B(STORE_FILES.get(src, src) if c.stores else src), os.path.join(lim, dst))      # not c.F: left_* is written later, by step_pack (GitHub 72)
        t = tool('limits.py', lim, 'setup build'); shutil.rmtree(lim, ignore_errors=True)
        return ['limits: ' + l for l in t.splitlines() if l.startswith(('OVER', *(['POOL'] if own_pools else []), 'all u16', 'unlock index'))], [] if (last(t).endswith(': OK') or not own_pools) and 'all u16 counts under 65,535' in t else ['limits / unlock pool']
    good = lambda t: t == 'CHECK OK'
    # the slow ones first, so that they do not end alone
    for f in ('catalog_final', 'shop_final', 'price_final', 'awards_final', 'unlocks_final') + (('shop_stores', 'price_stores') if c.stores else ()): job(table, f)
    for f in ('kits_final', 'kits_salon_final', 'kits_tattoos_final'): job(kitfile, f)
    job(cat); job(limits); job(salon); job(places)
    job(line, 'paints of our own', 'paints', lambda t: t.startswith('OK'), 'paints.py', 'check', B('paints_game.zmt'), R('salon', 'paints.tsv'), B('paints_final.zmt'))
    for a, b, what in (('kits_fox.zmt', 'kits_r3.zmt', ['21E21155=bras']), ('kits_r3.zmt', 'kits_r4.zmt', r4_retags(c))):
        job(line, f'kitretag {what[0]}' + (f' + {len(what) - 1} more' if len(what) > 1 else ''), 'kit retag', good, 'kitretag.py', '--check', B(a), B(b), g['kits_zmt'], *what)
    job(line, 'kitstate', 'kit states', good, 'kitstate.py', '--check', B('kits_r4.zmt'), B('kits_r9.zmt'), g['kits_zmt'], R('kits', 'r9_kitstate.tsv'))
    # salon and tattoos: only the camera places changed in the kits; every piece of the recipe is in every table
    for a, b, what in (('kits_clothes', 'kits_final', 'big'), ('kits_salon2', 'kits_salon_final', 'salon'), ('kits_tattoos1', 'kits_tattoos_final', 'tattoos')):
        job(line, f'camera places ({what})', 'camera places', good, 'kitstate.py', '--tag', CAMERA_TAG, '--check', B(a + '.zmt'), B(b + '.zmt'), g['kits_zmt'], B(f'salon_cameras_{what}.tsv'))
    job(twins); job(buy)
    # round 10: every piece an outfit wears has a tile on our page (or stands on the list of exceptions with its reason)
    job(line, 'outfit pieces', 'outfit pieces without a tile', lambda t: t.startswith('TILES OK'), 'tilecheck.py', B('shop_final.zmt'), B('price_final.zmt'), R('shop', 'no_tile_ok.tsv'), *OUR_PAGES)
    job(line, 'page order', 'page order', lambda t: 'OK' in t, 'pageorder.py', '--check', B('o_f.zmt'), B('o_order.zmt'), R('shop', 'game_tiles.txt'), *OUR_PAGES)
    if game_page(c): job(line, 'page order (the game\'s)', 'page order', lambda t: 'OK' in t, 'pageorder.py', '--check', B('o_order.zmt'), B('o_order2.zmt'), B('game_page_ids.txt'), *OUR_PAGES)
    job(line, 'lists', 'split lists', lambda t: t.endswith('CHECK OK'), 'splitwrite.py', '--check', *split_args(c))
    job(line, 'tabs', 'page tabs', lambda t: t.endswith('CHECK OK'), 'pagetabs.py', '--check', B('o_split.zmt'), B('o_ptabs.zmt'), B('labels_pagetabs.json'))
    if c.stores:
        W = lambda *n: os.path.join(B('stores'), *n)
        def stores():
            t = tool('immersive.py', 'check', R('immersive'), W('0'), W('1'), *((W('scenes_in'), W('scenes_out')) if store_needs(c)['scenes'] else ('-', '-')), B('catalog_final.zmt')); x = [l.strip() for l in t.splitlines() if l.startswith('BAD')]
            return ['stores: ' + ' / '.join(t.strip().splitlines()[-2:])] + x, [] if last(t) == 'STORES OK' else ['stores']
        job(stores)
        for i, t in enumerate(store_needs(c)['tools'], 1):
            if not t[3]: raise Fail(f'{t[0]}: no check in its store.json')
            job(lambda i=i, t=t: ([f'{t[0]}: ' + last(store_tool(c, t, W(str(i)), W(str(i + 1)), t[3]))], []))     # fails by its exit code
        if c.pages: job(line, 'menu prices', 'menu prices', lambda t: t == 'MENU PRICES OK', 'menuprice.py', 'check', *menu_price_args(c))
        job(line, 'menu_stores', 'menu_stores', lambda t: t.startswith('1 of 1'), 'textwrite.py', 'selftest', B('menu_stores.zldbmt'))
    for name, f in (('storewrite.py', 'shop_final'), ('pricewrite.py', 'price_final')) + ((('storewrite.py', 'shop_stores'), ('pricewrite.py', 'price_stores')) if c.stores else ()):
        job(line, f, f + ' round trip', lambda t: t.endswith('True'), name, '--roundtrip', B(f + '.zmt'))
    for f in ('names_final.zldbmt', 'menu_final.zldbmt', 'cosmetic_final.zldbmt'): job(line, f, f, lambda t: t.startswith('1 of 1'), 'textwrite.py', 'selftest', B(f))
    if own_tiles: job(line, 'tiles', 'tiles', lambda t: 'every map rule holds, rebuild is byte-identical' in t, 'swatchwrite.py', 'check', B('swatches_final.zmt'))
    bad = side_by_side(jobs)
    if bad: raise Fail('checks failed: ' + ', '.join(bad))
    log('  all checks passed')


def verify_packed(out, wb, g, c):
    exe = g['exe']
    pl = merge.load(c); other = merge.foreign(pl)      # archives built on another mod's: merge.verify
    P = os.path.join(out, 'pack', 'wardrobe000'); M = os.path.join(out, 'mods')
    B = c.F; need = store_needs(c) if c.stores else {'scenes': {}, 'map_text': {}, 'icons': []}
    I = os.path.join(P, 'data', 'itemdatabase')
    lang = os.path.join(P, 'data', 'lang', 'american_wardrobe000.rpf')
    pairs = [(f'{I}/catalog_sp.rpf/{E_CAT}', 'catalog_final.zmt'), (f'{I}/catalog_shop_sp.rpf/{E_SHOP}', 'shop_final.zmt'),
             (f'{I}/catalog_price_sp.rpf/{E_PRICE}', 'price_final.zmt'), (f'{I}/catalog_awards_sp.rpf/{E_AWARDS}', 'awards_final.zmt'),
             (f'{lang}/{E_NAMES}', 'names_final.zldbmt'), (f'{lang}/{E_MENU}', 'menu_final.zldbmt'), (f'{lang}/{E_LIST}', 'list_final.zmt'), (f'{lang}/{E_COSMETIC}', 'cosmetic_final.zldbmt'),
             (f'{M}/rpf/data.rpf/6ab81b1b19b674e2.zmt', 'swatches_final.zmt'), (f'{M}/rpf/data.rpf/2a226ee66a346dc0.zmt', 'gameconfig_final.zmt')]
    pairs += [(f'{M}/rpf/script.rpf/{SCENES}/{e}.zmt', os.path.join('stores', 'scenes_out', n + '.zmt')) for n, e in need['scenes'].items()]
    if need['map_text']: pairs.append((f'{lang}/{E_GLOBAL}', 'global_stores.zldbmt'))
    if need['icons']: pairs.append((f'{P}/{BLIPS}/{E_PLACES}', 'places_stores.zmt'))
    if ZONES_ON and c.store: pairs += [(f'{P}/{ZONES}/22bb53519328b1e4.zmt', os.path.join('zones', 'layermanifest.zmt')), (f'{P}/{ZONES}/8acaed0760c93632.zmt', os.path.join('zones', 'default.zmt')), (f'{P}/{ZONES}/83bf8ec9c36c0ff3.zmt', os.path.join('zones', 'block.zmt'))]
    pairs = [p for p in pairs if not any(f'{M}/rpf/{a}/' in p[0] for a in other)]
    def back(entry, built):
        r = start([VICERPF, 'cat', '--exe', exe, entry], capture_output=True)
        same = r.returncode == 0 and r.stdout == open(B(built), 'rb').read()
        return [f'read back {built}: {"= built" if same else "DIFFERENT"}'], [] if same else [built]
    def deep(a):
        r = start([VICERPF, 'verify', '--exe', exe, '--data', '--deep', a], capture_output=True, text=True, encoding='utf-8', errors='replace'); t = last(r.stdout)
        return [f'verify {os.path.basename(a)}: {t}'], [] if r.returncode == 0 and ' 0 problems' in t else [os.path.basename(a)]
    archives = [f'{I}/catalog_shop_sp.rpf', f'{I}/catalog_price_sp.rpf', f'{I}/catalog_sp.rpf', f'{I}/catalog_awards_sp.rpf', lang,
                *[f'{M}/rpf/{a}' for a in ('data.rpf', 'common.rpf', *(['script.rpf'] if need['scenes'] else [])) if a not in other]] + ([f'{P}/{BLIPS}'] if need['icons'] else []) + ([f'{P}/{ZONES}'] if ZONES_ON and c.store else [])
    # every archive we rebuilt differs from the game's only in the entries we meant
    bad = side_by_side([lambda a=a: deep(a) for a in reversed(archives)] + [lambda p=p: back(*p) for p in pairs])
    layout = json.load(open(c.B('pause_layout.json'))); by_vise = bool(layout.get('vise') or layout.get('own'))      # then the pause menu is the game's own
    sign = json.load(open(c.B('store_sign.json'))) if os.path.exists(c.B('store_sign.json')) else {'data': 0, 'common': 0}      # our marks: archives and what is in them in data.rpf, area.meta and interiors.meta in common.rpf
    bags = json.load(open(c.B('bag_models.json'))) if os.path.exists(c.B('bag_models.json')) else {'data': 0, 'common': 0}
    for f in ('npc_bags.json', 'studio_room.json', 'watch_models.json', 'top_models.json', 'new_store.json', 'store_cars.json'):
        if os.path.exists(c.B(f)): n = json.load(open(c.B(f))); bags = {k: bags[k] + n[k] for k in ('data', 'common')}
    for game_rel, ours, want in (('data.rpf', f'{M}/rpf/data.rpf', ((2 if by_vise else 3) + sign['data']) + bags['data']), ('common.rpf', f'{M}/rpf/common.rpf', 1 + sign['common'] + bags['common']),
                                 *([('script.rpf', f'{M}/rpf/script.rpf', len(need['scenes']))] if need['scenes'] else [])):
        if game_rel in other: continue
        r = start([VICERPF, 'diff', '--exe', exe, os.path.join(os.path.dirname(exe), game_rel), ours], capture_output=True, text=True, encoding='utf-8', errors='replace')
        t = [l for l in r.stdout.splitlines() if l.strip()]
        guns = merge.holster_guns(c) if game_rel == 'data.rpf' else []      # the diff does not see every one of them: checked by their contents below
        n = sum(1 for l in t if l[:1] in '~+-' and '.rpf (' not in l and not (guns and any(f'/{x}/' in l for x in ('98531060a2a91c59.rpf', 'models/weapons.rpf'))))
        log(f'  {game_rel} vs game: ' + '; '.join(t[-1:]) + f' ({n} entries of ours)')
        bad += [] if n == want else [game_rel + ' diff']
        if guns:
            nest = guns[0][0].split('/')[0]; a, b = (merge.digest(exe, x, os.path.join(c.work, 'digest'), nest) for x in (os.path.join(os.path.dirname(exe), game_rel), ours))
            ok = merge.changed(a, b) == sorted(e.split('/')[1] for e, _ in guns) and all(merge.cat(exe, f'{ours}/{e}') == merge.read(f) for e, f in guns)
            log(f'  pistols in holsters: {len(guns)} models read back, the other {len(a) - len(guns)} weapon files as in the game: {"yes" if ok else "NO"}'); bad += [] if ok else ['pistols in holsters']
    # the kit file is the one that passed the checks; its colours name our shirt shapes only when the finished archives hold them
    tops = json.load(open(c.B('top_models.json'))) if os.path.exists(c.B('top_models.json')) else {}; named = bool(tops.get('kits')); why = tops_there(c, M) if named else ''
    same = merge.read(os.path.join(P, 'data', 'metaped', KIT_FILES[0][1])) == merge.read(c.B('kits_tops.zmt' if named else KIT_FILES[0][0]))
    log(f'  kit file {"= built" if same else "DIFFERENT"}, shirts under armor: ' + (('shapes and colours are in' if not why else 'NO SHAPES: ' + why) if named else 'left as in the game'))
    bad += ([] if same else ['kit file']) + ([why] if why else [])
    # pause menu: the packed pause_menu_main.zmt must differ from the game's in its first 4096 bytes (LarpCity v1.4
    # takes a file whose first 4 KiB equal the game's for its own and crashes at the first Esc)
    if 'data.rpf' not in other:
        ent = 'data.rpf/7586dd004de05e68.rpf/5e9d2ab23d800c3a.zmt'
        a = start([VICERPF, 'cat', '--exe', exe, os.path.join(os.path.dirname(exe), ent)], capture_output=True).stdout
        b = start([VICERPF, 'cat', '--exe', exe, f'{M}/rpf/{ent}'], capture_output=True).stdout
        if by_vise:
            ok4 = len(a) > 4096 and a == b
            log(f'  pause menu is the game\'s own{" (VISE adds the row)" if c.pages else ""}: {"yes" if ok4 else "NO"}')
        else:
            ok4 = len(a) > 4096 and len(b) > 4096 and a[:4096] != b[:4096]
            log(f'  pause menu first 4 KiB differ from the game\'s: {"yes" if ok4 else "NO"}')
        bad += [] if ok4 else ['pause menu']
    more = {'data.rpf': sign['data'] + bags['data'], 'common.rpf': sign['common'] + bags['common']}      # the marks of our store, the backpacks, the street bags and the studio room
    for a in other: bad += merge.verify(c, pl, a, f'{M}/rpf/{a}', more.get(a, 0))
    if bad: raise Fail('packed files failed: ' + ', '.join(bad))
    log('  packed files read back and verify')


# ----------------------------------------------------------------------------------------------- install / uninstall
STATE = 'WardrobeStudio-setup-state.json'
BACKUPS = 'WardrobeStudio-setup-backup'
WRITE_TEST = 'WardrobeStudio-write-test.tmp'      # easy.py can_write
NEW = '.ws-new'            # end of the name of a file on its way in: only this setup makes such names


def patient(path, do):
    """do(), with a few more tries when the file is held for a moment (antivirus programs look at every new file)."""
    for pause in (0.2, 0.5, 1, None):
        try: return do()
        except PermissionError:
            if pause is None:
                e = Fail(f'{os.path.basename(path)} is in use or locked (folder: {os.path.dirname(path)})')
                e.advice = 'Close the game, its launcher and any other program that may use this file. An antivirus program can hold it too.'
                raise e
            if os.path.isfile(path) and not os.access(path, os.W_OK): os.chmod(path, stat.S_IWRITE)
            time.sleep(pause)


def copy(a, b):
    shutil.copyfile(a, b); shutil.copystat(a, b)


def put(a, b):
    """Copies a to b under another name first, so that b is never half a file when the run is stopped."""
    if os.path.islink(b): b = os.path.realpath(b)
    n = b + NEW
    try:
        patient(n, lambda: copy(a, n))
        if sha256(n) != sha256(a): raise Fail(f'{os.path.basename(b)}: the copy differs')
        patient(b, lambda: os.replace(n, b))
    except BaseException:
        try: os.remove(n)
        except OSError: pass
        raise


def drop(p):
    if os.path.isfile(p): patient(p, lambda: os.remove(p))


def write_state(mods, st):
    p = os.path.join(mods, STATE)
    def go():
        with open(p + NEW, 'w') as f: json.dump(st, f, indent=1); f.flush(); os.fsync(f.fileno())
        os.replace(p + NEW, p)
    patient(p, go)


def read_state(mods):
    """What an install wrote down in this mods folder, None without one. Besides the plain list it can say `unfinished` (the run was
    stopped), `before` / `plugin_before` (hashes our files had before that run) and `left` (uninstalled; only files changed by others are named)."""
    p = os.path.join(mods, STATE)
    if not os.path.isfile(p): return None
    try:
        with open(p) as f: st = json.load(f)
        if isinstance(st['installed'], dict): return st
    except (OSError, ValueError, KeyError, TypeError): pass
    e = Fail(f'{STATE} in your mods folder cannot be read')
    e.advice = 'It is the list of what was installed. Delete that one file and run Install.bat: it writes a new one. After that Uninstall.bat works too.'
    raise e


def hashes(st, lab):
    """Every hash our file at this label can have: the installed one, and older ones when a run was stopped."""
    return ({(st or {}).get('installed', {}).get(lab)} | set((st or {}).get('before', {}).get(lab, []))) - {None}


def backup_dir(mods, st):
    """The backups of an install; found again when the mods folder was moved."""
    here = os.path.join(mods, BACKUPS, os.path.basename(st['backup']))
    return here if os.path.isdir(here) or not os.path.isdir(st['backup']) else st['backup']


def other_installs(game, mods):
    """[(mods folder, state)] of the other programs with an install on the same game folder. Their files in <game> are the same files."""
    out = []
    for _, d in mods_candidates(search=_seen is not None):      # the search of the PC is used when it was made, never started here
        d = os.path.abspath(d)
        if same(d, mods) or any(same(d, x) for x, _ in out): continue
        try: st = read_state(d)
        except Fail: continue
        if st and st['installed'] and not st.get('left') and st.get('game') and same(st['game'], game): out.append((d, st))
    return out


def known_hashes(st, others, lab):
    out = hashes(st, lab)
    if lab.startswith('<game>/'):
        for _, o in others: out |= hashes(o, lab)
    return out


def ours_now(game, mods, plan, st):
    """{label: hash} of our files: what the state says, and for each planned file that is there and needs no backup its hash now: ours by
    this or another install on the same game, the same as the new one, in our own pack without a list, or the original that is in the backup already."""
    st = st or {'installed': {}}; others = other_installs(game, mods); out = dict(st['installed'])
    pack = '<game>/pack/wardrobe000/'
    listed = any(l.startswith(pack) for x in [st] + [o for _, o in others] for l in x['installed'])
    try:
        with open(lab_path(game, mods, pack + 'setup2.xml'), 'rb') as f: b = f.read()
    except OSError: b = b''
    # our own pack whose list is gone (the program's folder was deleted, or a setup before 2.1 was stopped): no other mod's files
    alone = not listed and b'<deviceName>wardrobe000<' in b and b'>wardrobe000_catalog<' in b and b'>wardrobe000_metaped<' in b
    for s, t, lab in plan:
        if not os.path.isfile(t): continue
        h = sha256(t)
        b = st.get('backed_up', {}).get(lab); kept = b and h == b['sha256'] and os.path.isfile(os.path.join(backup_dir(mods, st), b['file']))
        if (alone and lab.startswith(pack)) or h in known_hashes(st, others, lab) or kept or h == sha256(s): out[lab] = h
    return out


def sweep(game, mods, st):
    """Takes away what a stopped run left on its way in."""
    ps = [lab_path(game, mods, l) for l in st['installed']] + [lab_path(game, mods, '<mods>/' + r) for r in st.get('plugin', {})] + [os.path.join(mods, STATE)]
    for p in ps: drop(p + NEW)
    for d in {os.path.join(game, 'pack'), *map(os.path.dirname, ps)}: drop(os.path.join(d, WRITE_TEST))


def targets(game, mods, src):
    """(source file, target file, label) for every file of a built output."""
    out = []
    for r_, _, fs in os.walk(os.path.join(src, 'pack', 'wardrobe000')):
        for f in fs:
            p = os.path.join(r_, f); rel = os.path.relpath(p, os.path.join(src, 'pack', 'wardrobe000'))
            out.append((p, os.path.join(game, 'pack', 'wardrobe000', rel), '<game>/pack/wardrobe000/' + rel.replace('\\', '/')))
    for r_, _, fs in os.walk(os.path.join(src, 'mods')):
        for f in fs:
            p = os.path.join(r_, f); rel = place(mods, os.path.relpath(p, os.path.join(src, 'mods')).replace('\\', '/'))
            out.append((p, lab_path(game, mods, '<mods>/' + rel), '<mods>/' + rel))
    return out


# the game runs under one of these layers; their launchers are included (they may be installing / starting the game), and so are
# the builds for one processor, such as vodka-znver5.exe and larp-znver5.exe
RUNNERS = re.compile(r'(?:larp|vodka|victory|darner|tequila|cnf)[\w.-]*\.exe|(?:victory[ _-]?)?suspect(?:[ _-](?:classic|native|launcher)[\w.() -]*)?\.exe|bogdy(?:-desktop|-cli|-engine)?\.exe|' + re.escape(EXE), re.I)
chosen_program = None       # file name of the program the player pointed at (easy.py): also counts as the game running


def game_running():
    try:
        t = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, errors='replace').stdout
    except OSError:
        return False
    names = {l.split('","')[0].strip('"') for l in t.splitlines() if l.startswith('"')}
    return sorted(n for n in names if RUNNERS.fullmatch(n) or (chosen_program and n.lower() == chosen_program.lower()))


# ------------------------------------------------------------------------------------- find the mods and game folders
# Never assumes where a layer sits on this PC.
def running_paths(names):
    """Full paths of running processes with these exe names (PowerShell Get-Process; empty if not available)."""
    stems = ','.join(os.path.splitext(n)[0] for n in names)
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                            f'Get-Process -Name {stems} -ErrorAction SilentlyContinue | ForEach-Object {{ $_.Path }}'],
                           capture_output=True, text=True, timeout=30)
        return [l.strip() for l in r.stdout.splitlines() if l.strip()]
    except (OSError, subprocess.SubprocessError):
        return []


def vodka_config(part='paths'):
    """One part of VODKA's launcher-config.json (%APPDATA%\\app.skuza.vodka, or beside the launcher; on Linux ~/.config/vodka,
    with Linux paths in it)."""
    linux = wine()
    places = [os.path.join(h, '.config', n, 'launcher-config.json') for h in linux_homes() for n in ('vodka', 'app.skuza.vodka')] if linux else []
    if os.environ.get('APPDATA'): places.append(os.path.join(os.environ['APPDATA'], 'app.skuza.vodka', 'launcher-config.json'))
    for d in vodka_dirs(): places.append(os.path.join(d, 'launcher-config.json'))
    for p in places:
        try:
            with open(p, encoding='utf-8-sig') as f: d = json.load(f).get(part, {})
            if not isinstance(d, dict): return {}
            return {k: typed_path(v) if linux and isinstance(v, str) else v for k, v in d.items()} if part == 'paths' else d
        except (OSError, ValueError, AttributeError):
            continue
    return {}


def native_mods_off(mods):
    """True when VODKA's launcher has Native mods switched off: VODKA then loads nothing from the mods folder, VISE still
    starts our plugin, and the wardrobe page stays empty."""
    return (layer_of(mods) or '').startswith('VODKA') and vodka_config('launch').get('disableNativeMods') is True


def vodka_dirs():
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\VODKA') as k:
            out.append(winreg.QueryValueEx(k, 'InstallDir')[0])
    except (OSError, ImportError):
        pass
    return out


def americas_config():
    """AmericasLauncher's config.json (it builds VODKA from source under its own folder); {} when it is not there."""
    try:
        return json.load(open(os.path.join(os.environ.get('LOCALAPPDATA', ''), 'AmericasLauncher', 'config.json'), encoding='utf-8-sig'))
    except (OSError, ValueError):
        return {}


def americas_vodkas():
    """(the folder of the VODKA that AmericasLauncher built itself, [the folders where it unpacks a finished one now])."""
    la = os.environ.get('LOCALAPPDATA'); a = americas_config()
    root = a.get('VodkaRoot') or (os.path.join(la, 'AmericasLauncher', 'sources', 'vodka') if la else None)
    return root and os.path.join(root, 'target', 'release'), [d for d in (a.get('VodkaInstallDir'), la and os.path.join(la, 'VODKA')) if d]


# VODKA Continued, a fork: its programs have a new name, the mods folder beside them and the settings file are the ones of VODKA
VODKA_FORK = ('vodka-continued.exe', 'vodka-continued-znver5.exe')
VODKA_EXES = ('vodka.exe', 'vodka-znver5.exe') + VODKA_FORK


def has_vodka(d, names=VODKA_EXES):
    return any(os.path.isfile(os.path.join(d, n)) for n in names)


def fork_in_use():
    """The folder of VODKA Continued when VODKA's settings file, which both share, says that it is the one started; else None."""
    p = vodka_config().get('larpExe')
    return os.path.dirname(p) if isinstance(p, str) and os.path.basename(p).lower() in VODKA_FORK and os.path.isfile(p) else None


def vodka_exe_time(d):
    """When the vodka.exe in this folder was made; None without one."""
    t = [os.path.getmtime(p) for n in VODKA_EXES for p in [os.path.join(d, n)] if os.path.isfile(p)]
    return max(t) if t else None


def active_release(d):
    """True when AmericasLauncher unpacked its VODKA here and starts it (its note beside vodka.exe says active=1)."""
    try:
        with open(os.path.join(d, '.al-release.txt'), encoding='utf-8-sig', errors='replace') as f: return any(l.replace(' ', '').strip().lower() == 'active=1' for l in f)
    except OSError: return False


vodka_chosen = None        # easy.py: the folder of the VODKA the player named, when nothing on the PC tells which one is used


def two_vodkas():
    """(folder of the VODKA that AmericasLauncher built, folder of the finished one) when both have a vodka.exe, else None."""
    own, new = americas_vodkas()
    return next(((own, d) for d in new if own and not same(d, own) and vodka_exe_time(own) is not None and vodka_exe_time(d) is not None), None)


def vodka_in_use():
    """Of two VODKAs the one the launcher starts. Its note beside the finished one tells: active=1 is that one, anything else is the built one.
    None: not known (no note, an older launcher or VODKA's own setup), or there are not two."""
    two = two_vodkas()
    if not two: return None
    if active_release(two[1]): return two[1]
    return two[0] if os.path.isfile(os.path.join(two[1], '.al-release.txt')) else vodka_chosen


def vodka_last_used(d):
    """When something last happened in this VODKA folder: it was put there, or a mod loader wrote its log."""
    t = [os.path.getctime(os.path.join(d, n)) for n in VODKA_EXES if os.path.isfile(os.path.join(d, n))]
    for x in (d, os.path.join(d, 'mods')):
        try: t += [e.stat().st_mtime for e in os.scandir(x) if e.name.lower().endswith('.log')]
        except OSError: pass
    return max(t, default=0)


def newer_vodka(mods):
    """The mods folder of the VODKA in use when `mods` belongs to the other one of the two, else None (also when it is not known)."""
    up = os.path.dirname(os.path.abspath(mods)); use = vodka_in_use()
    return os.path.join(use, 'mods') if use and not same(up, use) and any(same(up, d) for d in two_vodkas()) else None


def older_vodka(mods):
    """The other way round: the mods folder of the old VODKA when `mods` belongs to the one that is used now, else None."""
    own = americas_vodkas()[0]; old = own and os.path.join(own, 'mods')
    new = old and newer_vodka(old)
    return old if new and same(new, mods) else None


def mods_in_bin(d):
    """True when this folder holds larp.exe AND the mods folder it uses (the LMB layout: bin\\larp.exe, bin\\mods).
    LarpCity itself has its mods folder beside bin; that one wins unless bin\\mods holds a loader."""
    m = os.path.join(d, 'mods')
    if not (os.path.isfile(os.path.join(d, 'larp.exe')) and os.path.isdir(m)): return False
    return any(os.path.isfile(os.path.join(m, n)) for n in ('vise_loader.dll', 'ViceHook.dll')) or not os.path.isdir(os.path.join(os.path.dirname(d), 'mods'))


def larp_mods(d):
    """The mods folder of the larp.exe in folder d."""
    return os.path.join(d if mods_in_bin(d) else os.path.dirname(d), 'mods')


def layer_root(mods):
    """The layer's top folder: the one above mods, or above bin when mods is inside bin."""
    up = os.path.dirname(os.path.abspath(mods))
    return os.path.dirname(up) if mods_in_bin(up) else up


# Tequila, a fork of VODKA: tequila.exe, and since its 0.7.0 a native version, a second tequila.exe in the folder `native` beside the first, made on the
# player's PC. VISE serves the program it sits beside, so VISE in `native` does nothing for the classic version, and the other way round.
TEQUILA = 'tequila.exe'
# CNF 2 (cnf.exe, 2027-01-01): a new program, not LarpCity. It loads no mods itself, so VISE beside it (in bin) is the only loader, and a file of ours
# (CNF_PLUGIN) has VISE load the archive DLL early. Each build of CNF is a folder of its own; the game's path is the same for all of them.
CNF, CNF_VISE, CNF_PLUGIN = 'cnf.exe', '1.2.6', '0-WardrobeStudioCnf.asi'


def cnf(mods):
    """True for the mods folder beside cnf.exe."""
    return os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(mods)), CNF))


def cnf_game():
    """The game folder CNF's configure.cmd wrote down, or None. cmd writes it in the code page of the console."""
    try:
        with open(os.path.join(os.environ.get('LOCALAPPDATA') or '', 'cnf', 'game.txt'), 'rb') as f: b = f.read().strip()
    except OSError: return None
    for code in ('utf-8-sig', 'oem', 'mbcs'):
        try: p = b.decode(code).strip().strip('"')
        except (UnicodeDecodeError, LookupError): continue
        if p and os.path.isfile(p): return os.path.dirname(os.path.abspath(p))
    return None


def vise_best(mods):
    """The VISE to name for this program."""
    return CNF_VISE if cnf(mods) else VISE_BEST


def vise_least(mods): return CNF_VISE if cnf(mods) else VISE_MIN


def vise_page(mods): return VISE_PAGE.rsplit('/', 1)[0] + '/v' + vise_best(mods)




def tequila_config(part='paths'):
    """One part of the launcher-config.json of Tequila's launcher; {} when it is not there or cannot be read."""
    try:
        with open(os.path.join(os.environ['APPDATA'], 'app.tequila.launcher', 'launcher-config.json'), encoding='utf-8-sig') as f: d = json.load(f).get(part, {})
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


def tequila_native(d):
    """True when d is the folder of Tequila's native version: `native`, with Tequila's own program above it."""
    d = os.path.abspath(d)
    return os.path.basename(d).lower() == 'native' and os.path.isfile(os.path.join(os.path.dirname(d), TEQUILA))


# Darner: darner.exe makes the program that runs the game in its folder `native` (darner.exe too). Mods lie beside the first one; VISE lies in `native`, or beside the first one.
DARNER = 'darner.exe'


def darner_root(d):
    """The folder of the darner.exe the player starts, for that folder or the `native` in it; None when it is not Darner."""
    d = os.path.abspath(d); up = os.path.dirname(d)
    if os.path.basename(d).lower() == 'native' and os.path.isfile(os.path.join(up, DARNER)): return up
    return d if os.path.isfile(os.path.join(d, DARNER)) else None


def darner_mods(d):
    """The mods folders of the Darner that folder d is part of: beside darner.exe (it may still be missing), and its own one in AppData; [] when it is not one."""
    d = darner_root(d); la = os.environ.get('LOCALAPPDATA')
    if not d: return []
    inner = os.path.join(d, 'native', 'mods'); out = [os.path.join(d, 'mods')] + ([os.path.join(la, 'darner', 'mods')] if la else [])
    has = lambda m: os.path.isfile(os.path.join(m, STATE))
    return [inner] + out if has(inner) and not any(has(m) for m in out) else out


def tequila_mods(d):
    """The mods folders of the Tequila that folder d is part of, the one the player starts first; [] when it is not one. The native version
    counts once it is there; its mods folder may still be missing."""
    d = os.path.abspath(d); d = os.path.dirname(d) if tequila_native(d) else d
    if not os.path.isfile(os.path.join(d, TEQUILA)): return []
    out = [os.path.join(d, 'mods')]
    if has_exe(os.path.join(d, 'native')): out.append(os.path.join(d, 'native', 'mods'))
    exe = tequila_config().get('larpExe')
    if isinstance(exe, str) and exe and same(os.path.dirname(exe), d) and tequila_config('launch').get('engine') == 'native': out.reverse()
    return out


def sibling_mods(mods):
    """The other mods folders this runner, or its native version, can load mods from as well: `mods` beside the program, in `bin` and in `native`, and
    the runner's own folder in AppData. The clothing files in the game folder are shared, so an older copy of ours in one of these breaks the game."""
    mods = os.path.abspath(mods); up = os.path.dirname(mods); root = up
    if nvidia(mods) or suspect(mods): return []
    if os.path.basename(root).lower() == 'native' and has_exe(root): root = os.path.dirname(root)
    if os.path.basename(root).lower() == 'bin' and has_exe(root): root = os.path.dirname(root)
    homes = [d for b in (root, os.path.join(root, 'bin')) for d in (b, os.path.join(b, 'native'))]; programs = set()
    for d in homes:
        try: programs |= {n.lower() for n in os.listdir(d) if n.lower().endswith('.exe')}
        except OSError: pass
    if not programs: return []
    out = [os.path.join(d, 'mods') for d in homes]; la = os.environ.get('LOCALAPPDATA')
    if la: out += [os.path.join(la, k, 'mods') for k in ('larp', 'darner') if any(re.fullmatch(k + r'(-znver5|-native)?\.exe', n) for n in programs)]
    if DARNER in programs: out.append(os.path.join(os.path.dirname(root), 'mods'))
    return [d for d in dict.fromkeys(out) if os.path.isdir(d) and not same(d, mods)]


def coroq(mods):
    """True when this is the mods folder of Coroq (%LOCALAPPDATA%/Coroq/mods, from a player's log, GitHub 60; not tried by us)."""
    m = os.path.abspath(mods); return os.path.basename(m).lower() == 'mods' and os.path.basename(os.path.dirname(m)).lower() == 'coroq'


def layer_of(mods):
    """The layer a mods folder belongs to, also when the folder is empty or not made yet; None when it is not one."""
    if nvidia(mods): return 'VIctory Bogdy (NVIDIA edition)'
    if suspect(mods): return 'Suspect'
    if cnf(mods): return 'CNF'
    up = os.path.dirname(os.path.abspath(mods))
    if has_vodka(up, VODKA_FORK): return 'VODKA Continued'
    if has_vodka(up): return 'VODKA'
    if os.path.isfile(os.path.join(layer_root(mods), 'larp-launcher.exe')) and (mods_in_bin(up) or os.path.isfile(os.path.join(up, 'bin', 'larp.exe'))): return 'LMB (LARP More Better)'
    if mods_in_bin(up): return 'LarpCity (mods folder inside bin)'
    if os.path.isfile(os.path.join(up, 'bin', 'larp.exe')) and not mods_in_bin(os.path.join(up, 'bin')): return 'LarpCity'
    if os.path.basename(os.path.abspath(mods)).lower() == 'mods' and tequila_mods(up): return 'Tequila, the native version' if tequila_native(up) else 'Tequila'
    if os.path.basename(os.path.abspath(mods)).lower() == 'mods' and darner_root(up): return 'Darner'
    own = vodka_config().get('modsDir')
    if own and os.path.normcase(os.path.abspath(own)) == os.path.normcase(os.path.abspath(mods)): return 'VODKA (the mods folder set in its launcher)'
    return None


VISE_FILES = ('xinput1_4.dll', 'vise_core.dll', 'ViceHook.dll')


def vise_bridge(path):
    """True when this ViceHook.dll is VISE's own copy (it ships beside the layer's exe). Says nothing about the
    version: 0.5.2 has the same export, see vise_old."""
    try:
        with open(path, 'rb') as f: data = f.read()
    except OSError:
        return False
    if b'vise_compat_vicehook_init' not in data: return False
    names = pe_exports(data)        # the real ViceHook names it too since 0.37.0, but does not export it (GitHub 68)
    return names is None or b'vise_compat_vicehook_init' in names


def pe_exports(data):
    """The names a 64-bit .dll exports, as a set of bytes; None when the file cannot be read as one."""
    try:
        pe = struct.unpack_from('<I', data, 0x3C)[0]
        if data[:2] != b'MZ' or data[pe:pe + 4] != b'PE\0\0' or struct.unpack_from('<H', data, pe + 24)[0] != 0x20B: return None
        count, size = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        parts = [struct.unpack_from('<IIII', data, pe + 24 + size + 40 * i + 8) for i in range(count)]

        def at(rva):
            for vsize, va, rsize, raw in parts:
                if va <= rva < va + max(vsize, rsize): return rva - va + raw
            raise ValueError(rva)
        table = struct.unpack_from('<I', data, pe + 24 + 112)[0]
        if not table: return set()
        table = at(table); n = struct.unpack_from('<I', data, table + 24)[0]
        if n > 65536: return None
        if not n: return set()
        names = at(struct.unpack_from('<I', data, table + 32)[0]); out = set()
        for i in range(n):
            p = at(struct.unpack_from('<I', data, names + 4 * i)[0]); out.add(data[p:data.index(0, p)])
        return out
    except (struct.error, ValueError, IndexError):
        return None


def vise_dir(mods):
    """The folder VISE sits in, None without one. Beside the layer's exe: the layer then loads our plugin from `mods`
    without a ViceHook.dll there. Or its own folder `vise` beside the exe, started by mods\\vise_loader.dll: see plugin_dir."""
    mods = os.path.abspath(mods); up = os.path.dirname(mods); own = vodka_config().get('modsDir')
    if suspect(mods):       # one mods folder, away from the programs
        for d in suspect_native_dirs(mods) if suspect_native(mods) else [suspect_version(mods)]:
            if d and all(os.path.isfile(os.path.join(d, n)) for n in VISE_FILES) and vise_bridge(os.path.join(d, 'ViceHook.dll')): return d
        return None
    v = os.path.join(up, 'vise')
    if os.path.isfile(os.path.join(mods, 'vise_loader.dll')) and vise_bridge(os.path.join(v, 'ViceHook.dll')): return v
    dirs = [up, os.path.join(up, 'bin')]
    if darner_root(up) == up: dirs.insert(0, os.path.join(up, 'native'))      # the one in `native` is loaded, the one beside darner.exe only without it
    if own and os.path.normcase(os.path.abspath(own)) == os.path.normcase(mods): dirs += vodka_dirs()
    for d in dirs:
        # the VIctory launcher may put its ViceHook.dll over VISE's beside the program: VISE runs all the same and adds its rows
        if all(os.path.isfile(os.path.join(d, n)) for n in VISE_FILES) and has_exe(d) and (vise_bridge(os.path.join(d, 'ViceHook.dll'))
                or os.path.isfile(os.path.join(d, 'ViceHook.dll.victory-copied')) and victory_hook(mods)): return d
    return None


def has_exe(d):
    """True when a program is in this folder: VISE is loaded by the program it sits beside, whatever its name."""
    try: return any(n.lower().endswith('.exe') for n in os.listdir(d))
    except OSError: return False


VISE_MIN = '0.6.2'        # as the mod loader: 0.6.0 does not always draw menus
VISE_ROWS_MIN = '0.6.0'   # for our pause-menu row only, also when ViceHook is the loader
VISE_BEST = '1.0.0'       # the one to use. 0.9.10, 0.9.1 and 0.8.0 work as well
VISE_TESTED = '1.2.5'     # the newest one seen in the game (its issue 685: now and then a hook of its own is refused, so 1.0.0 stays the one we name)
VISE_BAD = ('0.9.0',)     # with these a click on our row may do nothing
VISE_CRASH = ('1.2.6',)   # players' games freeze or crash with it (2027-01-01); CNF needs it all the same
VISE_PAGE = 'github.com/letilav0/VISE/releases/tag/v' + VISE_BEST


def vise_version(mods):
    """(version text, its three numbers) of this layer's VISE. None when there is no VISE, or its vise-bundle.json is missing or
    names no version."""
    d = vise_dir(mods)
    try:
        with open(os.path.join(d or '', 'vise-bundle.json'), encoding='utf-8-sig') as f: v = json.load(f)['version']
        n = re.match(r'v?(\d+)\.(\d+)(?:\.(\d+))?', v)
        return (v, [int(x or 0) for x in n.groups()]) if d and n else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def vise_old(mods, least=None):
    """The version text of this layer's VISE when it is older than least (VISE_MIN if not given), else None. Also None when the version is
    not known: an install without its vise-bundle.json is not held back."""
    v = vise_version(mods)
    return v[0] if v and v[1] < [int(x) for x in (least or vise_least(mods)).split('.')] else None


def vise_crash(mods):
    """A word about a VISE that players' games freeze or crash with. It stops nothing. None on CNF, which needs that version."""
    v = vise_version(mods)
    if not v or cnf(mods) or '.'.join(map(str, v[1])) not in VISE_CRASH: return None
    return (f'Your VISE is version {v[0]}. With it some players\' games freeze or crash. If yours does, use VISE {VISE_TESTED}: '
            f'{VISE_PAGE.rsplit("/", 1)[0]}/v{VISE_TESTED}')


def vise_note(mods):
    """What to tell the player about this layer's VISE: one of VISE_BAD, or newer than VISE_TESTED. None when there is nothing to say."""
    v = vise_version(mods)
    num = lambda t: [int(x) for x in t.split('.')]
    if v and cnf(mods): return None      # vise_old has asked for CNF_VISE or newer already
    if v and tequila_native(os.path.dirname(os.path.abspath(mods))):       # VISE 1.0.0 is the first that works there: never send the player back
        return None if v[1] >= [1, 0, 0] else f'Your VISE is version {v[0]}. The native version of Tequila needs VISE 1.0.0 or newer. Get it at {VISE_PAGE.rsplit("/", 1)[0]}/v1.0.0'
    if v and darner_root(os.path.dirname(os.path.abspath(mods))):
        return None if v[1] >= [1, 0, 0] else f'Your VISE is version {v[0]}. Darner needs VISE 1.0.0 or newer. Get it at {VISE_PAGE.rsplit("/", 1)[0]}/v1.0.0'
    if v and suspect(mods) and suspect_native(mods):
        return None if v[1] >= [1, 0, 0] else f'Your VISE is version {v[0]}. The Native engine of Suspect needs VISE 1.0.0 or newer. Get it at {VISE_PAGE.rsplit("/", 1)[0]}/v1.0.0'
    if v and v[1] in [num(b) for b in VISE_BAD]:
        return (f'Your VISE is version {v[0]}. Please update it to VISE {VISE_BEST}: with yours, a click on the Leonida Outfitters row in the pause menu '
                f'may do nothing. Get it at {VISE_PAGE}')
    if v and v[1] > num(VISE_TESTED) and not vise_crash(mods):
        return (f'Your VISE is version {v[0]}. Leonida Outfitters is tested up to VISE {VISE_TESTED}. If a click on the Leonida Outfitters row in the pause menu '
                f'does nothing, use VISE {VISE_BEST}. Get it at {VISE_PAGE}')
    return None


def plugin_dir(mods):
    """Where the plugin and its own files go. When VISE 0.6.2 or newer is installed AND there is no real ViceHook.dll in
    mods, VISE is the loader: VISE's plugins folder, flat (beside vodka.exe/larp.exe) as well as a folder named vise.
    VISE loads plain ViceHook-style ASI files from it through its own ViceHook bridge. With a real ViceHook.dll in mods
    (both installed / ViceHook only) the files stay in mods as before: the real ViceHook loads them there, VISE adds only
    its row; VISE 0.8.0 refuses a ViceHook-importing plain ASI in plugins while an external ViceHook is loaded. An old
    VISE (below 0.6.2) is ignored the same way."""
    mods = os.path.abspath(mods); v = vise_dir(mods)
    if v and not vise_old(mods) and loader_of(mods) != 'ViceHook': return os.path.join(v, 'plugins')
    return mods

# our pause-menu row on VISE: a small VISE plugin for VISE's own plugins folder (the digit makes it the first row)
ROW_PLUGIN = '0-WardrobeStudioRow.asi'


def vise_rows_dir(mods):
    """VISE's plugins folder, as a path from the mods folder with /, when VISE is there and can make a pause-menu row for a
    plugin; else None. A real ViceHook.dll in mods beside it changes nothing: whichever of the two loads our plugin, the row's
    file signals it through a named event, and a row in the layout file would push out the rows of other VISE mods.
    Decided by the version in vise-bundle.json (VISE_ROWS_MIN or newer, any later version too); only without that file by the
    message of plugin hooks in its vise_core.dll, which came after the start crash of plugin rows was mended. Never by the
    row's own log message: VISE 0.7.1 dropped it, the rows stayed."""
    v = vise_dir(mods)
    if not v or vise_old(mods, VISE_ROWS_MIN): return None
    # A fresh VISE folder (vise beside the exe, started by mods\vise_loader.dll) has no plugins folder until our files
    # go in: the installer makes it (plugin_dir is vise\plugins there). So its absence says nothing about what VISE can
    # do. Asking for it made a first install on such a layout choose the layout-file row and only the next run, when the
    # folder had been made by the first, go over to VISE's row.
    if os.path.exists(os.path.join(v, 'plugins')) and not os.path.isdir(os.path.join(v, 'plugins')): return None
    try:
        try:
            with open(os.path.join(v, 'vise-bundle.json'), encoding='utf-8-sig') as f: known = bool(json.load(f).get('version'))
        except (OSError, ValueError, AttributeError):
            known = False
        if not known:       # no version to go by: the message of plugin hooks (in VISE 0.6.0 up to 0.9.0)
            with open(os.path.join(v, 'vise_core.dll'), 'rb') as f: d = f.read()
            if b'hook at image+0x%llx' not in d: return None
        return os.path.relpath(os.path.join(v, 'plugins'), os.path.abspath(mods)).replace('\\', '/')
    except (OSError, ValueError):       # ValueError: on another drive than the mods folder
        return None


def place(mods, rel):
    """The path from the mods folder, with /, of a file this mod ships as mods/<rel>: ../vise/plugins/<rel> for the plugin's own
    files when plugin_dir is not the mods folder. UiKit.dll, fonts, the archive DLL and rpf are always in mods."""
    if rel == ROW_PLUGIN:
        d = vise_rows_dir(mods)
        if not d: raise Fail('these files were built for VISE 0.6.0 or newer, which is not there for this mods folder: build them again for it')
        return d + '/' + rel
    if rel == CNF_PLUGIN: return os.path.relpath(plugin_dir(mods), os.path.abspath(mods)).replace('\\', '/') + '/' + rel
    if not rel.startswith(('WardrobeStudio', *ONLY[IMMERSIVE])) or rel == 'WardrobeStudioArchives.dll': return rel
    d = os.path.relpath(plugin_dir(mods), os.path.abspath(mods)).replace('\\', '/')
    return rel if d == '.' else d + '/' + rel


# The VIctory launcher (victory-amd.exe). At every start it copies the menu chosen in its Mods tab into the mods folder of the version, with a
# real ViceHook.dll, and takes both out again when no menu is chosen. So what is in mods now says nothing about the next start: its record does.
# From its source, launcher/src-tauri/src/menus.rs and lib.rs (github.com/aclaudet25/victory-bogdy).
VICTORY_EXE = 'victory-amd.exe'
VICTORY_MARKS = {'bogdy': '.victory-launcher-bogdy-menu.txt', 'kerosene': '.victory-launcher-kerosene.txt'}      # in mods: the launcher copied this menu


def victory_json(*rel):
    """One of the launcher's own files in %LOCALAPPDATA%\\VIctoryBogdy; {} when it is not there or cannot be read."""
    try:
        with open(os.path.join(os.environ['LOCALAPPDATA'], 'VIctoryBogdy', *rel), encoding='utf-8-sig') as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, KeyError):
        return {}


def victory_versions():
    """The folders of the versions the launcher has: the one chosen in it first, then the newest."""
    if not os.environ.get('LOCALAPPDATA'): return []
    cfg = victory_json('launcher', 'config.json'); own = cfg.get('install_dir'); out = []
    roots = ([own.strip()] if isinstance(own, str) and os.path.isabs(own.strip()) else []) + [os.path.join(os.environ['LOCALAPPDATA'], 'VIctoryBogdy', 'launcher', 'versions')]
    for r in roots:
        try: names = os.listdir(r)
        except OSError: continue
        out += [os.path.join(r, n) for n in names if os.path.isfile(os.path.join(r, n, VICTORY_EXE)) and n not in map(os.path.basename, out)]
    num = lambda d: [int(x) for x in re.findall(r'\d+', os.path.basename(d))]
    return sorted(sorted(out, key=num, reverse=True), key=lambda d: os.path.basename(d) != cfg.get('selected'))


# The NVIDIA edition of the VIctory launcher (since its 2.7.0). Its programs are in VIctoryBogdy-NVIDIA\versions\<folder>, with config.json beside
# `versions`; ALL versions use the one mods folder %LOCALAPPDATA%\Bogdy\mods. ViceHook loads an .asi from there as anywhere else, but a .dll is
# loaded only after the player switched it on in the launcher. Where the launcher keeps those switches is not known, so nothing here reads them.
# From its source, launcher/src-tauri/src/nvidia.rs. Not tried on a real one.
NVIDIA_EXES = ('bogdy.exe', 'bogdy-desktop.exe', 'bogdy-cli.exe', 'bogdy-engine.exe')


def nvidia_root():
    la = os.environ.get('LOCALAPPDATA')
    return os.path.join(la, 'VIctoryBogdy-NVIDIA') if la else None


def nvidia_mods():
    """The mods folder of the NVIDIA edition, also when it is not there."""
    la = os.environ.get('LOCALAPPDATA')
    return os.path.join(la, 'Bogdy', 'mods') if la else None


def nvidia(mods):
    """True when this is the mods folder of the NVIDIA edition."""
    return bool(nvidia_mods()) and same(mods, nvidia_mods())


def nvidia_config():
    try:
        with open(os.path.join(nvidia_root() or '', 'config.json'), encoding='utf-8-sig') as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def nvidia_there():
    """True when the launcher has a version of the NVIDIA edition, or its mods folder holds a mod loader or files of ours."""
    if not nvidia_root(): return False
    top = os.path.join(nvidia_root(), 'versions')
    try: names = os.listdir(top)
    except OSError: names = []
    if any(os.path.isfile(os.path.join(top, n, 'Bogdy.exe')) or os.path.isfile(os.path.join(top, n, 'native', 'bogdy-engine.exe')) for n in names): return True
    try: return any(n.lower() == 'vicehook.dll' or n.startswith('WardrobeStudio') for n in os.listdir(nvidia_mods()))
    except OSError: return False


def nvidia_path(path):
    """True for a file or folder the player points at that belongs to the NVIDIA edition: anything of its program folder, one of its programs
    elsewhere, or the folder its mods folder is in."""
    if not path or not nvidia_root() or not os.path.exists(path): return False
    p = os.path.abspath(path); d = p if os.path.isdir(p) else os.path.dirname(p)
    if nvidia(d) or same(d, os.path.dirname(nvidia_mods())): return True
    if (d.lower() + os.sep).startswith(os.path.abspath(nvidia_root()).lower() + os.sep): return True
    return p != d and os.path.basename(p).lower() in NVIDIA_EXES and not os.path.isfile(os.path.join(d, VICTORY_EXE)) and not os.path.isdir(os.path.join(d, 'mods'))


# Suspect (github.com/DKSus17/Suspect; up to its 2.4.0 "VIctory Suspect"). Its launcher keeps everything in one data folder: %LOCALAPPDATA%\Suspect, before 3.0.0
# %LOCALAPPDATA%\VIctorySuspect, or the folder the player chose (the note home.txt, or a variable). In it: launcher\config.json, versions\<tag> with the Classic engine,
# `native` with the second one, and ONE folder `mods` that both engines load. Since 3.0.0 it brings no mod loader. A real ViceHook.dll in `mods` works for both engines and
# stays when they are updated; VISE sits beside the Classic program of one version, or in native\native (Suspect 3.2.0). Learned from its source, v3.0.1 and v3.2.2. Not tried on a real one.
SUSPECT_NAMES = ('Suspect', 'VIctorySuspect')
SUSPECT_CLASSIC = ('suspect-classic.exe', 'suspect-classic-znver5.exe', 'victory-suspect.exe', 'victory-suspect-znver5.exe')
SUSPECT_NATIVE = ('suspect-native.exe', 'suspect-native-maker.exe', 'victory-suspect-native.exe')


def suspect_like(d):
    """True when this folder is a data folder of Suspect: an engine is in it, or its launcher kept its settings there."""
    return os.path.isfile(os.path.join(d, 'launcher', 'config.json')) or any(os.path.isdir(os.path.join(d, n)) for n in ('versions', 'native')) or bool(suspect_engine_in(d))


def suspect_engine_in(d): return next((n for n in SUSPECT_CLASSIC if os.path.isfile(os.path.join(d, n))), None)


def suspect_home():
    """The data folder Suspect uses now, None when there is none. A chosen folder that is not there (its drive is off) is None too: Suspect itself looks nowhere else then."""
    for k in ('SUSPECT_HOME', 'VICTORY_SUSPECT_HOME'):
        v = os.environ.get(k)
        if v: return os.path.abspath(v) if os.path.isabs(v) and os.path.isdir(v) else None
    la = os.environ.get('LOCALAPPDATA')
    if not la: return None
    new, old = (os.path.join(la, n) for n in SUSPECT_NAMES)
    try:
        with open(os.path.join(new, 'home.txt'), encoding='utf-8-sig') as f: own = f.read().strip()
    except FileNotFoundError: own = None
    except (OSError, ValueError): return None
    if own is not None: return os.path.abspath(own) if os.path.isabs(own) and os.path.isdir(own) else None
    played = lambda d: any(os.path.isdir(os.path.join(d, n)) for n in ('versions', 'data', 'native'))
    if played(old) and not (played(new) and os.path.isfile(os.path.join(new, 'launcher', 'home.lock'))): return old      # not renamed yet, or the new one is not its own
    return next((d for d in (new, old) if os.path.isdir(d) and suspect_like(d)), None)


def suspect_mods():
    """The one mods folder of Suspect, also when it is not made yet; None without Suspect."""
    d = suspect_home()
    return os.path.join(d, 'mods') if d else None


suspect_named = None        # the mods folder of a Suspect outside the usual places, once the player pointed at its program


def suspect(mods):
    """True when this is the mods folder of Suspect."""
    return any(m and same(mods, m) for m in (suspect_mods(), suspect_named))


def suspect_config(mods=None):
    """The launcher's settings (game_dir, selected, engine); {} when they are not there or cannot be read."""
    d = os.path.dirname(os.path.abspath(mods)) if mods else suspect_home()
    try:
        with open(os.path.join(d or '', 'launcher', 'config.json'), encoding='utf-8-sig') as f: c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError): return {}


def suspect_native(mods):
    """True when the player starts the Native engine there: chosen in the launcher, or the only one there is."""
    d = os.path.dirname(os.path.abspath(mods)); return suspect_config(mods).get('engine') == 'native' or os.path.isdir(os.path.join(d, 'native')) and not suspect_version(mods)


def suspect_native_dirs(mods):
    """Where VISE can sit for the Native engine, the one that counts first: beside the program that runs the game (native\\native), then beside its starter
    (native), from where Suspect 3.2.0 and newer load it when there is none beside the first. An update of the engine leaves both alone."""
    d = os.path.join(os.path.dirname(os.path.abspath(mods)), 'native'); return [x for x in (os.path.join(d, 'native'), d) if any(os.path.isfile(os.path.join(x, n)) for n in SUSPECT_NATIVE)]


def suspect_version(mods):
    """The folder of the Classic version the launcher starts: the chosen one, else the newest; None when there is none."""
    top = os.path.join(os.path.dirname(os.path.abspath(mods)), 'versions')
    try: names = [n for n in os.listdir(top) if suspect_engine_in(os.path.join(top, n))]
    except OSError: return None
    own = suspect_config(mods).get('selected')
    if own in names: return os.path.join(top, own)
    return os.path.join(top, max(names, key=lambda n: ([int(x) for x in re.findall(r'\d+', n)], n))) if names else None


def suspect_path(path):
    """The mods folder for a file or folder the player points at that belongs to Suspect, else None: its launcher, a program of either engine, or its data folder."""
    global suspect_named
    if not path or not os.path.exists(path): return None
    p = os.path.abspath(path); d = p if os.path.isdir(p) else os.path.dirname(p); name = '' if d == p else os.path.basename(p).lower(); home = suspect_home()
    if name == 'vicehook.dll': return None                         # that file says itself where it is
    ours = name in SUSPECT_CLASSIC + SUSPECT_NATIVE or 'suspect' in name and 'launcher' in name and name.endswith('.exe')
    if home and (same(d, home) or same(d, os.path.join(home, 'mods')) or (d.lower() + os.sep).startswith(os.path.join(os.path.abspath(home), '').lower())) and (ours or d == p): return os.path.join(home, 'mods')
    if not ours: return None
    up = d
    for _ in range(4):                                             # versions\<tag>\, native\ and native\native\ are below the data folder
        up = os.path.dirname(up)
        if (os.path.isdir(os.path.join(up, 'versions')) or os.path.isdir(os.path.join(up, 'native'))) and (os.path.isdir(os.path.join(up, 'mods')) or os.path.isdir(os.path.join(up, 'launcher'))):
            suspect_named = os.path.join(up, 'mods'); return suspect_named
    return os.path.join(home, 'mods') if home else None


def victory_marked(mods): return any(os.path.isfile(os.path.join(mods, m)) for m in VICTORY_MARKS.values())


def victory_hook(mods):
    """True: the launcher puts a real ViceHook.dll into this mods folder at the next start. False: it does not, and takes its own out. None: not
    a folder of this launcher, or not known. A copy started without the launcher, or a relative of it, is known by the mark only."""
    if nvidia(mods): return None        # one folder for all versions, and no record of the menu that we know of: go by what is in it
    if any(same(d, os.path.dirname(os.path.abspath(mods))) for d in victory_versions()):
        pick = victory_json('mods', 'menus.json').get('choice', 'off')
        return pick in VICTORY_MARKS and os.path.isfile(os.path.join(os.environ['LOCALAPPDATA'], 'VIctoryBogdy', 'mods', f'menu-{pick}', 'ViceHook.dll'))
    return True if victory_marked(mods) else None


def vise_copy(mods):
    """The ViceHook.dll in the mods folder when it is a copy of VISE's own file, else None. It is no loader there: with VISE
    running it loads a second time, and the Leonida Outfitters row of the pause menu then only resumes the game."""
    p = os.path.join(mods, 'ViceHook.dll')
    return p if vise_bridge(p) else None


def loader_of(mods):
    """'ViceHook', 'VISE' or None: what will load the plugin from this mods folder. A VISE older than VISE_MIN does not count."""
    if cnf(mods): return 'VISE' if vise_dir(mods) and not vise_old(mods) else None      # nothing loads a ViceHook.dll from its mods folder
    hook = victory_hook(mods)
    if hook: return 'ViceHook'
    if os.path.isfile(os.path.join(mods, 'ViceHook.dll')) and not vise_copy(mods) and not (hook is False and victory_marked(mods)): return 'ViceHook'
    return 'VISE' if vise_dir(mods) and not vise_old(mods) else None


def mods_of_file(path):
    """The mods folder that goes with a file the player points at: the program the game is started with, or ViceHook.dll. None
    when there is none."""
    return mods_look(path)[0]


def mods_look(path):
    """(mods folder or None, the folders that were looked at). Any program is taken: the known ones beside it count first (a
    launcher or a processor build sits beside vodka.exe, or above bin\\larp.exe); for an unknown one, the mods folder beside it,
    above its bin, or in its bin; of these the one with a mod loader, else the first there is."""
    if not path or not os.path.isfile(path): return None, []
    d, name = os.path.split(os.path.abspath(path)); name = name.lower(); up = os.path.dirname(d)
    beside = [os.path.join(d, 'mods'), os.path.join(up, 'mods')]
    if name == 'vicehook.dll':
        if not vise_bridge(path): return d, [d]
        own = suspect_engine_in(d) or next((n for n in SUSPECT_NATIVE if os.path.isfile(os.path.join(d, n))), None)
        if own: return mods_look(os.path.join(d, own))
        if darner_root(d): return darner_mods(d)[0], darner_mods(d)[:1]
        for m in beside:                            # VISE's copy is beside the exe, or in a folder vise there
            if layer_of(m) or vise_dir(m) in (d,): return m, beside
        return None, beside
    if not name.endswith('.exe'): return None, []
    if nvidia_path(path): return nvidia_mods(), [nvidia_mods()]
    if suspect_path(path): return suspect_path(path), [suspect_path(path)]
    if has_vodka(d) or os.path.isfile(os.path.join(d, CNF)): return beside[0], beside[:1]
    if tequila_native(d): return beside[0], beside[:1]
    if darner_root(d):
        look = darner_mods(d)
        return next((m for m in look if loader_of(m)), look[0]), look
    if tequila_mods(d):                             # the version with a mod loader; with one in both, or in none, the one the launcher starts
        look = tequila_mods(d)
        return next((m for m in look if loader_of(m)), look[0]), look
    for b in (d, os.path.join(d, 'bin')):
        if os.path.isfile(os.path.join(b, 'larp.exe')): return larp_mods(b), [larp_mods(b)]
    look = beside[:1] + (beside[1:] if os.path.basename(d).lower() == 'bin' else []) + [os.path.join(d, 'bin', 'mods')]
    there = [m for m in look if os.path.isdir(m)]
    return next((m for m in there if loader_of(m) or vise_old(m)), there[0] if there else None), look


def wine():
    """True on Linux (Wine or Proton). PowerShell is an empty stand-in there: it does nothing and reports success."""
    import ctypes
    try: return hasattr(ctypes.WinDLL('ntdll'), 'wine_get_version')
    except (OSError, AttributeError): return False


def pengvin(path):
    """True for PengVIn (its program, source folder or data folder): a native Linux runner that loads only mods built for it (.so)."""
    d = path if os.path.isdir(path) else os.path.dirname(path)
    return bool(path) and not path.lower().endswith('.exe') and (os.path.isdir(os.path.join(d, 'apps', 'pengvin')) or any(
        os.path.basename(p).lower() in ('pengvin', 'pengvin-linux') and os.path.exists(p) for p in (path, d)))


def typed_path(t):
    """A path as the player typed, pasted or dragged it in; a Linux one (/home/me/Games) as Wine names it (Z:\\home\\me\\Games)."""
    t = t.strip()
    if len(t) > 1 and t[0] == t[-1] and t[0] in '"\'': t = t[1:-1]
    elif t.startswith('/'): t = re.sub(r'\\(.)', r'\1', t)      # a terminal puts \ before a space
    if t.lower().startswith('file://'):
        import urllib.parse
        t = urllib.parse.unquote(t[7:])
    if t.startswith('~/') and linux_homes(): t = linux_homes()[0] + t[1:]
    if t.startswith('/'): t = 'Z:' + t
    return os.path.normpath(t) if t else ''


def linux_homes():
    """The Linux home folders, the player's own first. Wine shows the whole Linux disk as Z:."""
    import glob
    own = re.sub(r'^\\\?\?\\(unix(?=\\))?', lambda m: 'Z:' if m[1] else '', os.environ.get('WINEHOMEDIR', ''))
    out = []
    for d in [own] + sorted(glob.glob('Z:\\home\\*') + glob.glob('Z:\\var\\home\\*')):
        if d and os.path.isdir(d) and not any(same(d, x) for x in out): out.append(d)
    return out


def linux_roots(homes=None, disk='Z:\\'):
    """(folder, how deep) to search on Linux: the Windows disks of Steam, Lutris, Bottles, Heroic, PortProton and plain Wine (many
    are in folders that start with a dot, which the search skips), then the home folders and other drives."""
    import glob
    look = lambda base, *pats: [p for q in pats for p in sorted(glob.glob(os.path.join(glob.escape(base), *q.split('/'))))]
    disks, near = [], []
    for h in linux_homes() if homes is None else homes:
        steam = [f'{s}/steamapps/compatdata/*/pfx/drive_c' for s in ('.local/share/Steam', '.steam/steam', '.var/app/com.valvesoftware.Steam/.local/share/Steam')]
        disks += look(h, '.wine/drive_c', '.local/share/vodka/*/drive_c', '.local/share/vodka/*/pfx/drive_c', 'Games/*/drive_c', 'Games/umu/*/drive_c', 'Games/Heroic/Prefixes/*/drive_c', 'Games/Heroic/Prefixes/default/*/drive_c',
                      '.local/share/bottles/bottles/*/drive_c', '.var/app/com.usebottles.bottles/data/bottles/bottles/*/drive_c',
                      'PortProton/data/prefixes/*/drive_c', '.local/share/PortProton/data/prefixes/*/drive_c', *steam)
        near += [(h, 4), (os.path.join(h, '.local', 'share'), 2)]
    near += [(d, 4) for d in look(disk, 'run/media/*/*', 'media/*/*', 'mnt/*')]
    # the disks come before the homes: a folder is read once, and from the home a disk in Games would not be read deep enough
    return [(d, 2) for c in disks for d in look(c, 'users/*/AppData/Local', 'Program Files', 'Program Files (x86)')] + [(c, 3) for c in disks] + near


def same(a, b):
    """The same folder; on Linux one folder can have two names (C:\\... and Z:\\home\\...\\drive_c\\...)."""
    if os.path.abspath(a).lower() == os.path.abspath(b).lower(): return True
    try: return wine() and os.path.samefile(a, b)
    except OSError: return False


_seen = None
SKIP_DIRS = {'dosdevices', 'windows', 'program files', 'program files (x86)', 'programdata', 'node_modules', 'system volume information', 'appdata'}


def search_pc(seconds=None):
    """{exe name: [full paths]} of a layer or the game unzipped in a usual place (no launcher, nothing registered):
    Desktop, Downloads, Documents, Games, Program Files and every fixed drive, a few folders deep, for at most `seconds`
    (15, on Linux 30). Reads folder names only."""
    global _seen
    if _seen is not None: return _seen
    import ctypes, time
    want = {'vodka.exe', VODKA_FORK[0], 'larp.exe', TEQUILA, DARNER, CNF, EXE.lower()}
    _seen = {w: [] for w in want}
    linux = wine()
    end, home, done = time.time() + (seconds or (30 if linux else 15)), os.path.expanduser('~'), set()
    roots = linux_roots() if linux else []
    roots += [(os.path.join(home, n), 4) for n in ('Desktop', 'Downloads', 'Documents', 'Games')]
    if os.environ.get('OneDrive'): roots += [(os.path.join(os.environ['OneDrive'], n), 4) for n in ('Desktop', 'Documents')]
    roots += [(os.environ[k], 3) for k in ('LOCALAPPDATA', 'ProgramFiles', 'ProgramFiles(x86)') if os.environ.get(k)]
    roots += [(f'{c}:\\', 4) for c in 'CDEFGHIJKLMNOPQRSTUVWXY' + ('' if linux else 'Z') if ctypes.windll.kernel32.GetDriveTypeW(f'{c}:\\') == 3]
    for root, depth in roots:
        level = [root]
        for _ in range(depth + 1):
            below = []
            for d in level:
                if time.time() > end: return _seen
                if d.lower() in done: continue
                done.add(d.lower())
                try:
                    with os.scandir(d) as it:
                        for e in it:
                            n = e.name.lower()
                            if n in want and not e.is_dir():      # a folder can have that name too (darner.exe.zip unzipped): look inside it
                                if e.path not in _seen[n]: _seen[n].append(e.path)
                            elif n not in SKIP_DIRS and n[:1] not in '.$' and not e.is_junction() and e.is_dir(follow_symlinks=False): below.append(e.path)
                except OSError:
                    continue
            level = below
    return _seen


def mods_candidates(search=False):
    """(where found, mods folder) in the order of the research note. search: also look through the usual places."""
    c = []
    for d in (HERE, os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))):       # the setup was unzipped into the mods folder (or a folder in it)
        c.append(('setup folder', d))
    running = running_paths(['larp.exe', 'larp-znver5.exe', 'vodka.exe', 'vodka-znver5.exe', 'vodka-launcher.exe', *VODKA_FORK, 'vodka-continued-launcher.exe', TEQUILA, 'tequila-launcher.exe', CNF])      # one question for all: each takes seconds
    of_tequila = lambda p: os.path.basename(p).lower().startswith('tequila')
    for p in running:
        if of_tequila(p): continue
        d = os.path.dirname(p)
        if os.path.basename(p).lower().startswith('larp'):
            c.append(('running larp.exe', larp_mods(d)))
        elif os.path.basename(p).lower() == CNF:
            c.append(('running cnf.exe', os.path.join(d, 'mods')))
        else:
            c.append(('running vodka.exe', os.path.join(d, 'mods')))
    for p in [p for p in running if of_tequila(p)] + [tequila_config().get('larpExe')]:
        if p and isinstance(p, str): c += [('Tequila', m) for m in tequila_mods(os.path.dirname(p))]
    if fork_in_use(): c.append(('VODKA launcher-config paths.larpExe', os.path.join(fork_in_use(), 'mods')))
    for d in vodka_dirs(): c.append(('VODKA InstallDir (registry)', os.path.join(d, 'mods')))
    cfg = vodka_config()
    if cfg.get('modsDir'): c.append(('VODKA launcher-config paths.modsDir', cfg['modsDir']))
    own = americas_vodkas()[0]
    if own and (americas_config() or os.path.isdir(own)): c.append(('VODKA of AmericasLauncher', os.path.join(own, 'mods')))
    if americas_config():
        if americas_config().get('VodkaInstallDir'): c.append(('AmericasLauncher VodkaInstallDir', os.path.join(americas_config()['VodkaInstallDir'], 'mods')))
        for k in ('CnfFolder', 'CnfCommunityFolder', 'CnfAmdFolder'):
            if americas_config().get(k): c.append((f'AmericasLauncher {k}', os.path.join(americas_config()[k], 'mods')))
    for d in victory_versions(): c.append(('VIctory launcher', os.path.join(d, 'mods')))
    if nvidia_there(): c.append(('VIctory launcher, NVIDIA edition', nvidia_mods()))
    if os.environ.get('LARP_MODS_DIR'): c.append(('LARP_MODS_DIR', os.environ['LARP_MODS_DIR']))
    la = os.environ.get('LOCALAPPDATA')
    if la:
        c.append(('VODKA default', os.path.join(la, 'VODKA', 'mods')))
        for layer in ('CNF-Larp-Community', 'larp', 'victory', 'darner'): c.append((f'{layer} default', os.path.join(la, layer, 'mods')))
    if suspect_mods(): c.append(('Suspect', suspect_mods()))      # after the others: who has both keeps the one he has first
    if search:
        for n in (VODKA_FORK[0], 'vodka.exe', 'larp.exe'):
            for p in search_pc().get(n, []):
                m = mods_of_file(p)
                if m: c.append((f'found {n}', m))
        for p in search_pc().get(DARNER, []): c.append(('found ' + DARNER, mods_of_file(p)))
        made = lambda p: os.stat(p).st_ctime if os.path.exists(p) else 0      # the newest folder first: the dates in CNF's archive are all the same
        for p in sorted(search_pc().get(CNF, []), key=made, reverse=True): c.append(('found ' + CNF, os.path.join(os.path.dirname(p), 'mods')))
        for p in search_pc()[TEQUILA]: c += [('found ' + TEQUILA, m) for m in tequila_mods(os.path.dirname(p))]
    # a layer named above by the mods folder beside bin, while that one has it inside bin
    c = [(w, d) for w, d in c if d]      # a program found on the PC whose mods folder can't be told (a darner.exe in a folder of its own)
    c = [(w, larp_mods(b) if mods_in_bin(b) else d) for w, d in c for b in [os.path.join(os.path.dirname(os.path.abspath(d)), 'bin')]]
    return sorted(c, key=lambda x: newer_vodka(x[1]) is not None)      # an old VODKA of AmericasLauncher last


def find_mods():
    """The mods folder: the first candidate with ViceHook.dll, else the first one VISE loads from; else None (ask)."""
    seen = []; vise = None
    for where, d in mods_candidates():
        d = os.path.abspath(d)
        if where != 'running vodka.exe' and fork_in_use() and layer_of(d) == 'VODKA' and not same(os.path.dirname(d), fork_in_use()): continue      # the original VODKA, left beside the fork that is played
        if d in seen or newer_vodka(d): continue       # never the old VODKA by itself: the launcher does not start it any more
        seen.append(d)
        by = loader_of(d)
        if by == 'ViceHook': return where, d
        if by == 'VISE' and not vise: vise = (where, d)
    return vise


def game_above(d):
    """The game folder that folder d is, or lies in; None when it lies in none."""
    d = os.path.abspath(d)
    while not os.path.isfile(os.path.join(d, EXE)):
        up = os.path.dirname(d)
        if up == d: return None
        d = up
    return d


def game_of(mods):
    """The game folder a program belongs to because it lies in it; None when it lies elsewhere. For Darner's mods folder in AppData: that of the one darner.exe on this PC."""
    up = os.path.dirname(os.path.abspath(mods)); g = game_above(up)
    if g or os.path.basename(up).lower() != 'darner' or darner_root(up): return g
    all_ = {os.path.normcase(x): x for x in (game_above(os.path.dirname(p)) for p in search_pc().get(DARNER, [])) if x}
    return next(iter(all_.values())) if len(all_) == 1 else None


def find_game(mods):
    """The game folder: LarpCity's game-dir.txt beside the mods folder, or VODKA's paths.gameDir; else None (ask)."""
    tries = []
    if mods:
        for p in {os.path.join(d, 'game-dir.txt'): 0 for d in (os.path.dirname(mods), layer_root(mods))}:
            if os.path.isfile(p): tries.append(('LarpCity game-dir.txt', open(p, encoding='utf-8-sig').read().strip().strip('"')))
    lies = game_of(mods) if mods and not (layer_of(mods) or '').startswith('VODKA') else None
    if lies: tries.append(('the folder the program lies in', lies))
    gd = vodka_config().get('gameDir')
    if gd: tries.append(('VODKA launcher-config paths.gameDir', gd))
    if americas_config().get('GameFolder'): tries.append(('AmericasLauncher GameFolder', americas_config()['GameFolder']))
    teq = tequila_config().get('gameDir')
    if teq and isinstance(teq, str): tries.insert(0 if mods and tequila_mods(os.path.dirname(os.path.abspath(mods))) else len(tries), ('Tequila launcher-config paths.gameDir', teq))
    own = victory_json('launcher', 'config.json').get('game_dir')
    if own and isinstance(own, str):
        ours = mods and any(same(d, os.path.dirname(os.path.abspath(mods))) for d in victory_versions()); tries.insert(0 if ours else len(tries), ('VIctory launcher game_dir', own))
    own = nvidia_config().get('game_dir')
    if own and isinstance(own, str): tries.insert(0 if mods and nvidia(mods) else len(tries), ('VIctory launcher game_dir, NVIDIA edition', own))
    mine = bool(mods) and suspect(mods); own = suspect_config(mods if mine else None).get('game_dir')
    if own and isinstance(own, str): tries.insert(0 if mine else len(tries), ('Suspect launcher game_dir', own))
    if cnf_game(): tries.insert(0 if mods and cnf(mods) else len(tries), ('CNF game.txt', cnf_game()))
    for where, d in tries:
        if os.path.isfile(os.path.join(d, EXE)): return where, os.path.abspath(d)
    return None


def confirm(what, where, path, yes):
    print(f'{what}: {path}\n  (found from: {where})')    # console only: the log names it <{what}>
    if yes: return
    if input('Use this folder? [y/n] ').strip().lower() not in ('y', 'yes'):
        raise SystemExit(f'Stopped. Name the folder yourself: --{what} "<folder>"')


def install(game, mods, src, force, check_running=True, plugin=None):
    """plugin: what the state file has to know about the files easy.py copies after this; easy.py then marks the install as finished.
    The state is written before the first file is touched, so that a stopped run can be finished or undone."""
    if check_running and game_running(): raise Fail(f'the game is running ({", ".join(game_running())}): close it first')
    man = json.load(open(os.path.join(src, 'manifest.json')))
    for rel, m in man['files'].items():
        if sha256(os.path.join(src, *rel.split('/'))) != m['sha256']: raise Fail(f'{rel}: the built file changed since the build')
    read_state(mods)            # stops here when it cannot be read
    known = merge.check_install(game, mods, man, force)      # another mod's files that this build was made from
    state_p = os.path.join(mods, STATE)
    state = json.load(open(state_p)) if os.path.exists(state_p) else None
    plan = targets(game, mods, src)
    ours = ours_now(game, mods, plan, state)
    others = other_installs(game, mods)
    bdir = backup_dir(mods, state) if state else os.path.join(mods, BACKUPS, datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    conflicts = []
    for s, t, lab in plan:
        if lab in known: log(f'  another mod\'s, merged with ours: {lab}')
        elif os.path.exists(t) and lab not in ours:
            conflicts.append(lab)
        elif os.path.exists(t) and sha256(t) != ours[lab]:
            conflicts.append(lab + ' (changed since our install)')
    if conflicts and not force:
        for c in conflicts: log('  in use: ' + c)
        e = Conflict(f'{len(conflicts)} file(s) are already there and are not ours (another mod, or an older manual '
                     'install). Nothing was changed. Run again with --force to back them up and replace them; '
                     'uninstall puts them back.')
        e.files = conflicts
        raise e
    had = state['installed'] if state else {}
    backed = dict(state['backed_up']) if state else {}
    dirs = list(state.get('created_dirs', [])) if state else []
    dirs += [d for _, o in others for d in o.get('created_dirs', []) if d.startswith('<game>/') and d not in dirs]
    created = list(state['created']) if state else []
    for lab in merge.forget(man):      # the other mod is gone: its file must not come back with our uninstall
        if backed.pop(lab, None): log(f'  no longer used: the backup of the other mod\'s {lab}')
        if not os.path.exists(lab_path(game, mods, lab)) and lab not in created: created.append(lab)
    for s, t, lab in plan:
        if not os.path.exists(t) and lab not in ours and lab not in created: created.append(lab)

    def record(installed, edition, **more):
        write_state(mods, {'setup': SETUP_VERSION, 'edition': edition, 'game': game, 'backup': bdir, 'installed': installed, 'backed_up': backed, 'created': created,
             'created_dirs': dirs,
             'plugin': state.get('plugin', {}) if state else {},      # written by easy.py
             'merge': man.get('merge', {}),
             **({'settings': {'edition': state.get('edition', EDITION), **state['settings']}} if state and state.get('settings') else {}),      # and this: what it set in the plugin's settings
             'time': datetime.datetime.now().isoformat(timespec='seconds'), **more})

    edition = man.get('edition', EDITION)
    if state: sweep(game, mods, state)
    record(had, state.get('edition', EDITION) if had else edition, unfinished='install', **{k: state[k] for k in ('before', 'plugin_before') if state and k in state})
    os.makedirs(bdir, exist_ok=True)
    for lab in list(backed):
        if backed[lab]['sha256'] in known_hashes(state, others, lab):
            del backed[lab]; log(f'  the backup of {lab} was a file of ours: not used')      # setups before 2.1 could take one for another mod's
    for s, t, lab in plan:
        # not ours, or put there by something else after our install: that file is what uninstall has to bring back
        if os.path.exists(t) and (lab not in ours or sha256(t) != ours[lab]):
            n = len(backed)
            while os.path.exists(os.path.join(bdir, str(n))): n += 1
            b = os.path.join(bdir, str(n))
            copy(t, b); backed[lab] = {'file': os.path.basename(b), 'sha256': sha256(b)}
            if sha256(t) != backed[lab]['sha256']: raise Fail(f'{lab}: the backup differs from the file')
            if lab in created: created.remove(lab)
            log(f'  backed up {lab}')
    # anything of a previous install that this build no longer has: put back / remove
    new_labs = {lab for _, _, lab in plan}
    installed = {lab: sha256(s) for s, _, lab in plan}
    for _, t, _ in plan:
        d, made = os.path.dirname(t), []
        while not os.path.isdir(d):
            made.append(lab_of(game, mods, d)); d = os.path.dirname(d)
        dirs += [x for x in reversed(made) if x not in dirs]
    before = {lab: known_hashes(state, others, lab) - {installed.get(lab), backed.get(lab, {}).get('sha256')} for lab in {*had, *installed}}
    before = {lab: sorted(h) for lab, h in before.items() if h}
    more = {'unfinished': 'install', **plugin} if plugin else {}
    record({**had, **installed}, edition, **{'unfinished': 'install', 'before': before, **more})
    for s, t, lab in plan:
        os.makedirs(os.path.dirname(t), exist_ok=True)
        if not os.path.exists(t) or sha256(t) != installed[lab]: put(s, t)
    shared = {lab for _, o in others for lab in o['installed'] if lab.startswith('<game>/')}
    for lab in sorted(set(ours) - new_labs, key=going_order):
        if lab in shared: continue
        restore_one(game, mods, lab, bdir, backed, created, known_hashes(state, others, lab))
        backed.pop(lab, None)
        if lab in created: created.remove(lab)
        backed.pop(lab, None)          # not ours any more: a later install backs up what is there then
    remove_empty_dirs(game, mods, dirs)
    dirs = [d for d in dirs if os.path.isdir(lab_path(game, mods, d))]
    record(installed, edition, **more)
    log(f'INSTALLED {len(installed)} files ({len(backed)} backed up, {len(created)} new). Undo: setup.py uninstall')


def lab_of(game, mods, path):
    """<game>/... or <mods>/... label of a path inside the game or mods folder."""
    for root, tag in ((mods, '<mods>'), (game, '<game>')):
        try: r = os.path.relpath(path, root)
        except ValueError: continue      # on another drive than this root
        if not r.startswith('..'): return tag + '/' + r.replace('\\', '/')
    r = os.path.relpath(path, mods).replace('\\', '/') if os.path.splitdrive(path)[0].lower() == os.path.splitdrive(mods)[0].lower() else ''
    v = vise_dir(mods)      # the VISE plugins folder our place() names: ../plugins, ../bin/plugins or ../vise/plugins
    vp = os.path.relpath(os.path.join(v, 'plugins'), mods).replace('\\', '/') if v else None
    if vp and (r + '/').startswith(vp + '/'): return '<mods>/' + r      # place()
    if (r + '/').startswith('../vise/plugins/'): return '<mods>/' + r      # place()
    raise Fail('outside the game and mods folders: ' + log.redact(path))


def remove_empty_dirs(game, mods, dirs):
    """Remove the folders install made (only those), deepest first, when they are empty."""
    for d in sorted(dirs, key=lambda x: -x.count('/')):
        p = lab_path(game, mods, d)
        if os.path.isdir(p) and not os.listdir(p): os.rmdir(p)


def lab_path(game, mods, lab):
    if lab.startswith('<game>/'): return os.path.join(game, *lab[len('<game>/'):].split('/'))
    return os.path.normpath(os.path.join(mods, *lab[len('<mods>/'):].split('/')))


def fate(game, mods, lab, bdir, backed, mine):
    """What uninstall does with one file: 'delete' it, put the one from before 'back', 'lost' (delete it, but the backup is missing or
    damaged), nothing because it is 'done' already, or leave it because it was 'changed' by something else. mine: the hashes of our file."""
    t = lab_path(game, mods, lab); now = sha256(t) if os.path.isfile(t) else None; b = backed.get(lab)
    if b and b['sha256'] in mine: b = None           # setups before 2.1 could take our own file for another mod's
    if b and now == b['sha256']: return 'done'
    if now and mine and now not in mine: return 'changed'
    if not b: return 'delete' if now else 'done'
    p = os.path.join(bdir, b['file'])
    return 'back' if os.path.isfile(p) and sha256(p) == b['sha256'] else 'lost'


def restore_one(game, mods, lab, bdir, backed, created, mine):
    """False when the file is left because it is not ours any more."""
    t = lab_path(game, mods, lab); what = fate(game, mods, lab, bdir, backed, mine)
    if what == 'back': put(os.path.join(bdir, backed[lab]['file']), t)
    elif what in ('delete', 'lost'): drop(t)
    log({'back': '  restored ', 'delete': '  removed ', 'lost': '  removed (the backup of the file from before is missing or damaged) ',
         'done': '  nothing left to do for ', 'changed': '  LEFT AS IT IS (changed after our install): '}[what] + lab)
    return what != 'changed'


def going_order(lab):
    """Plugins go first, then the archives in mods that name the pack, then the pack: a run that stops halfway leaves nothing that asks for files that are gone."""
    return not lab.lower().endswith(('.asi', '.dll')), lab.startswith('<game>/'), lab


def hand_over(game, mods, st, others):
    """The files in <game> stay for the other installs: they get to know their hashes, and the backups that belong to them."""
    bdir = backup_dir(mods, st)
    for d, o in others:
        was = json.dumps(o); to = backup_dir(d, o)
        o.setdefault('created_dirs', ['<game>/pack/wardrobe000', '<mods>/rpf'])
        o['created_dirs'] += [x for x in st.get('created_dirs', []) if x.startswith('<game>/') and x not in o['created_dirs']]
        for lab in [l for l in o['installed'] if l.startswith('<game>/')]:
            t = lab_path(game, mods, lab); now = sha256(t) if os.path.isfile(t) else None; mine = known_hashes(st, others, lab)
            if now in mine: o['installed'][lab] = now
            if o['backed_up'].get(lab, {}).get('sha256') in mine: del o['backed_up'][lab]
            b = st['backed_up'].get(lab)
            if not b or b['sha256'] in mine or lab in o['backed_up'] or not os.path.isfile(os.path.join(bdir, b['file'])): continue
            os.makedirs(to, exist_ok=True); n = 0
            while os.path.exists(os.path.join(to, str(n))): n += 1
            copy(os.path.join(bdir, b['file']), os.path.join(to, str(n))); o['backed_up'][lab] = {'file': str(n), 'sha256': b['sha256']}
        if json.dumps(o) != was: write_state(d, o)


def adopt(game, mods, old):
    """The old VODKA folder is not started any more: what its install did in <game>, with the backups, goes over to this mods folder. After
    that the old one answers only for its own mods folder, and it can be deleted without losing a file of the game or of another mod.
    The new state is written first; stopped between the two, the next run does it again."""
    o = read_state(old); mine = lambda l: l.startswith('<game>/'); labs = [l for l in o['installed'] if mine(l)]
    if not labs or len(labs) == len(o['installed']): return
    others = other_installs(game, mods); st = read_state(mods)
    st = {**{k: v for k, v in (st or {'setup': SETUP_VERSION, 'edition': o.get('edition', EDITION), 'game': game, 'installed': {}, 'backed_up': {}, 'created': [], 'plugin': {},
                                      'backup': os.path.join(mods, BACKUPS, os.path.basename(o['backup']))}).items() if k != 'left'}, 'unfinished': 'install'}
    bdir, was = backup_dir(mods, st), backup_dir(old, o); os.makedirs(bdir, exist_ok=True); before = dict(st.get('before', {}))
    known = {l: known_hashes(st, others, l) for l in labs}
    for l in labs:
        if st['backed_up'].get(l, {}).get('sha256') in known[l]: del st['backed_up'][l]      # setups before 2.1 took our own file for another mod's
        b = o['backed_up'].get(l); p = os.path.join(was, b['file']) if b else None
        if b and l not in st['backed_up'] and b['sha256'] not in known[l] and os.path.isfile(p) and sha256(p) == b['sha256']:
            n = 0
            while os.path.exists(os.path.join(bdir, str(n))): n += 1
            put(p, os.path.join(bdir, str(n))); st['backed_up'][l] = {'file': str(n), 'sha256': b['sha256']}
        if l not in st['backed_up'] and l in o.get('created', []) and l not in st['created']: st['created'].append(l)
        st['installed'].setdefault(l, o['installed'][l]); before[l] = sorted(known[l] - {st['installed'][l]})
    st['before'] = {l: h for l, h in before.items() if h}
    dirs = lambda x: x.get('created_dirs') or ['<game>/pack/wardrobe000', '<mods>/rpf']
    st['created_dirs'] = list(dict.fromkeys(st.get('created_dirs', []) + [d for d in dirs(o) if mine(d)]))
    write_state(mods, st)
    rest = lambda x: {k: v for k, v in x.items() if not mine(k)}
    write_state(old, {**o, 'installed': rest(o['installed']), 'backed_up': rest(o['backed_up']), 'before': rest(o.get('before', {})), 'moved': True,
                      'created': [l for l in o.get('created', []) if not mine(l)], 'created_dirs': [d for d in dirs(o) if not mine(d)] or ['<mods>/rpf']})
    log(f'  taken over from the old VODKA folder: {len(labs)} files in the game folder, {len(st["backed_up"])} backups')


def uninstall(game, mods, check_running=True):
    """Returns what the player has to know afterwards."""
    if check_running and game_running(): raise Fail(f'the game is running ({", ".join(game_running())}): close it first')
    state_p = os.path.join(mods, STATE)
    if not os.path.exists(state_p): raise Fail('no Leonida Outfitters setup install found in this mods folder')
    st = read_state(mods)
    for rel, h in st.get('plugin', {}).items():
        p = lab_path(game, mods, '<mods>/' + rel)
        if rel.lower().endswith('.asi') and os.path.isfile(p) and sha256(p) in {h, *st.get('plugin_before', {}).get(rel, [])}:
            raise Fail(f'{os.path.basename(p)} is still there and would load without its clothing files. Run Uninstall.bat: it removes both')
    others = other_installs(game, mods); bdir = backup_dir(mods, st)
    shared = {lab for _, o in others for lab in o['installed'] if lab.startswith('<game>/')}
    write_state(mods, {**st, 'unfinished': 'uninstall'})
    sweep(game, mods, st)
    hand_over(game, mods, st, others)
    left = {}
    for lab in sorted(st['installed'], key=going_order):
        if lab in shared: log(f'  kept for the other install on this game: {lab}')
        elif not restore_one(game, mods, lab, bdir, st['backed_up'], st['created'], known_hashes(st, others, lab)): left[lab] = st['installed'][lab]
    # the folders install made (state files of setup 1.0 have no list: its two roots)
    remove_empty_dirs(game, mods, st.get('created_dirs') or ['<game>/pack/wardrobe000', '<mods>/rpf'])
    if not left:
        damaged = [b for b in st['backed_up'].values() for p in [os.path.join(bdir, b['file'])] if os.path.isfile(p) and sha256(p) != b['sha256']]
        b = os.path.dirname(bdir)
        if not damaged and same(b, os.path.join(mods, BACKUPS)): shutil.rmtree(bdir, ignore_errors=True)
        if os.path.isdir(b) and not os.listdir(b): os.rmdir(b)
        drop(state_p)      # last: until here the next run can go on
        log('UNINSTALLED: every file is as it was before the install' + (', but the clothing files in the game folder stay for the other install' if shared else ''))
    else:
        write_state(mods, {**{k: v for k, v in st.items() if k not in ('unfinished', 'before', 'plugin_before', 'settings')}, 'left': True, 'plugin': {},
                           'installed': left, 'backed_up': {l: b for l, b in st['backed_up'].items() if l in left}})
        log('UNINSTALLED with files left as they were (see above); the backup is kept')
    notes = [f'{lab.split("/")[-1]} of your other mod had parts of Leonida Outfitters in it before our install, and it still has them.'
             for lab, m in st.get('merge', {}).items() if m['had_ours'] and lab in st['backed_up']]
    for n in notes: log('  ' + n)
    return notes


# -------------------------------------------------------------------------------------------------------------- main
merge.S = sys.modules[__name__]      # this module, whether it runs or easy.py imported it


def main():
    ap = argparse.ArgumentParser(description='Leonida Outfitters Setup', formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('command', choices=['check', 'build', 'install', 'uninstall', 'steps', 'find', 'write-supported'])
    ap.add_argument('--game'); ap.add_argument('--out'); ap.add_argument('--work'); ap.add_argument('--mods')
    ap.add_argument('--from', dest='src'); ap.add_argument('--keep-work', action='store_true'); ap.add_argument('--force', action='store_true')
    ap.add_argument('--skip', default='', help='steps to skip (their files must be in the kept work folder)')
    ap.add_argument('--only', default=None, help='run only these steps (the others\' files must be in the kept work folder)')
    ap.add_argument('--pause-rows', default=None, help='pause-menu rows to make (default: one per mod found in --mods)')
    ap.add_argument('--layer-row', default='auto', choices=['auto', 'on', 'off'], help="LarpCity's LARP settings pause row (auto: when the layer has it)")
    ap.add_argument('--edition', default=EDITION, help='which version of the mod to build (recipe/versions.json)')
    ap.add_argument('--changed-game', default='stop', choices=['stop', 'merge'],
                    help='data.rpf, common.rpf or script.rpf in the game folder itself was changed by another mod: stop, or merge ours with it')
    ap.add_argument('--on-conflict', default='stop', choices=merge.CHOICES, help="what another mod changed too and cannot be merged: stop, keep theirs, or use ours")
    ap.add_argument('--choose', default='', help='the same for single parts, e.g. pause=theirs,swatches=ours')
    ap.add_argument('--yes', action='store_true', help='use the folders found without asking')
    ap.add_argument('--no-running-check', action='store_true', help=argparse.SUPPRESS)   # tests on temp folders only
    a = ap.parse_args()
    if a.command == 'steps':
        for i, s in enumerate(all_steps(a.edition)): print(f'{i + 1:2}. {s[0]:9} {s[1]}')
        return
    if a.command == 'find':
        m = find_mods(); gm = find_game(m and m[1])
        print('mods folder:', f'{m[1]}  (from: {m[0]})' if m else 'NOT FOUND: name it with --mods')
        print('game folder:', f'{gm[1]}  (from: {gm[0]})' if gm else 'NOT FOUND: name it with --game')
        print('running now:', ', '.join(game_running()) or 'none')
        return
    if not a.mods and a.command in ('install', 'uninstall', 'build'):
        m = find_mods()
        if m: confirm('mods', m[0], m[1], a.yes); a.mods = m[1]
        elif a.command != 'build': ap.error('no mods folder found (one with ViceHook.dll, or one of a layer with VISE 0.6.2 or newer): name it with --mods')
    if not a.game:
        gm = find_game(a.mods and os.path.abspath(a.mods))
        if not gm: ap.error('no game folder found: name it with --game')
        confirm('game', gm[0], gm[1], a.yes); a.game = gm[1]
    game = os.path.abspath(a.game)
    work = os.path.abspath(a.work) if a.work else (os.path.join(os.path.abspath(a.out), '_work') if a.out else tempfile.mkdtemp(prefix='ws-setup-'))
    setup_subst(game=game, mods=a.mods and os.path.abspath(a.mods), out=a.out and os.path.abspath(a.out), work=work,
                src=a.src and os.path.abspath(a.src))
    log(f'{SETUP_VERSION}: {a.command} ({datetime.datetime.now():%Y-%m-%d %H:%M})')
    try:
        if a.command == 'check':
            try:
                bad, _ = check_inputs(extract_inputs(game, os.path.join(work, 'game'), a.edition))
            except Fail as e:
                log(f'{e}. {e.advice}'); sys.exit(2)
            finally:
                shutil.rmtree(work, ignore_errors=True)
            if bad: log('Leonida Outfitters can be merged with these changes: build with --changed-game merge')
            return
        if a.command == 'write-supported':   # maintainer: record this machine's inputs as the supported build
            write_supported(extract_inputs(game, os.path.join(work, 'game'), IMMERSIVE, any_version=True), SUPPORTED); return
        if a.command == 'build':
            if not a.out: ap.error('--out is required')
            out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
            log.open(os.path.join(out, 'setup.log'), append=bool(a.skip or a.only is not None))
            sp = lambda v: [x for x in v.split(',') if x]
            def ask_yes(q):
                if 'changed' not in q['names'] or a.changed_game == 'merge': return True
                log('  ' + ' '.join(q['text'])); log('  To merge ours with it, build again with --changed-game merge'); return False
            merge.ASK, merge.ASK_YES = merge.ask_options(a.choose, a.on_conflict), ask_yes
            build(game, out, work, a.keep_work, a.mods and os.path.abspath(a.mods), a.pause_rows, sp(a.skip),
                  sp(a.only) if a.only is not None else None, a.layer_row, a.edition)
        elif a.command == 'install':
            if not (a.mods and a.src): ap.error('--mods and --from are required')
            install(game, os.path.abspath(a.mods), os.path.abspath(a.src), a.force, not a.no_running_check)
        elif a.command == 'uninstall':
            if not a.mods: ap.error('--mods is required')
            uninstall(game, os.path.abspath(a.mods), not a.no_running_check)
    except Fail as e:
        log(f'STOPPED: {e}' + (f'\n{e.advice}' if e.advice else ''))
        sys.exit(1)


if __name__ == '__main__':
    main()
