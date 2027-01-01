"""Install.bat / Uninstall.bat of Leonida Outfitters: the double-click way to run setup.py.
    easy.py install | uninstall [--console | --plain | --auto]
It opens a window with pictures (window.py); --console asks in the black window instead, --plain without colors and arrow keys, --auto takes the
answers of the last run (last-choices.json) and stops at any question they do not answer.
Finds the folders, asks, then checks, builds and installs. Everything it does is written to Install.log beside the
.bat files (folders only as <game>, <mods>). It ships no mod loader and does not care which one is there: ViceHook
and the copy that comes with Kerosene are both a file named ViceHook.dll in the mods folder; VISE 0.6.2 and newer has its own beside vodka.exe or
larp.exe, or in a folder `vise` there; in that last case the plugin goes to vise\\plugins (setup.py plugin_dir). How it looks on the screen is in look.py."""
import base64, ctypes, datetime, hashlib, json, os, platform, re, shutil, subprocess, sys, time
from concurrent import futures
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import setup as S
import addons as A, icons, look
from look import say, para

LOADER, PLUGIN = 'ViceHook.dll', 'WardrobeStudio.asi'
SHARED = ('UiKit.dll', 'fonts')                                 # other mods can use them too: see kit_users
SETTINGS = ('WardrobeStudio.ini', 'wardrobe_locations.json', 'WardrobeStudio_notkept.txt', 'WardrobeStudio_body.txt')  # the plugin writes them beside itself
# What a version sets in the plugin's settings file, and puts back when it goes away. Immersive: no free pages (pages = 0), nothing is given for free
# (own_worn may stay on: a piece that is sold has the mark g in the add list and is never given; it also repairs owned pieces that got hidden).
INI = 'WardrobeStudio.ini'
SET = {S.IMMERSIVE: {('Shop', 'pages'): '0', ('AutoAdd', 'enabled'): '0'},
       S.IMMERSIVE_MENU: {('Shop', 'pages'): '1', ('AutoAdd', 'enabled'): '0'}}      # the pages open, and what they show has a price
NEED_GB = 2.5
CARS_WORDS = 'Our vehicles were left out: {}. Everything else is installed.'
STORE_WORDS = 'The store in Decor District was left out: {}. Everything else is installed.'
MERGE_GB = S.merge.MERGE_GB                                       # when another mod's data.rpf is merged
AWAY = '.not-loaded'                                              # a plugin of ours in another version, at uninstall
RANK = ('done', 'delete', 'lost', 'changed', 'back')              # S.fate of one file for several installs: the last one counts
OFF = '.vise-copy'                                                # no .dll at the end: the layer does not load it


class Refused(S.Fail):
    """The player answered no."""


memo = {}                                                         # what the player answered: kept when a run is tried again. picks: {version: {add-on: choice}}
CHOICES = os.path.join(ROOT, 'last-choices.json')                 # the same in a file, for the next run and for --auto
auto = False                                                      # --auto: nobody is asked
stages = []                                                       # the stages of this run, in order
begun = False                                                     # True from the moment files are put in place or taken away
folder_made = False                                               # the player let us make the mods folder
copied = False                                                    # the player let us copy the mods of the old VODKA folder


def picks(edition): return memo.get('picks', {}).get(edition) or A.usual(edition)


def yes(q, known=False, go='Yes'):
    """known: a question that --auto answers with yes."""
    if auto:
        if known: say(f'{q} yes'); return True
        raise S.Fail(f'the question "{q}" came up, and {os.path.basename(CHOICES)} has no answer to it. Run Install.bat without --auto')
    return look.yes(q, go)


def stage(name, title):
    look.page(name, None if name == 'Choose' else title[0].upper() + title[1:])
    if not look.styled: say(f'\n--- Stage {stages.index(name) + 1} of {len(stages)}: {title} ---')


def window(title, ps, ready=False):
    """What the player chose in a Windows window, '' when they closed it. No window could open (always so on Linux): what they type.
    ready: they just pressed a button for it, so it opens at once."""
    if S.wine():
        say(f'{title}: type or paste the full path, then press Enter. A Linux path is fine.')
        return S.typed_path(look.text('Path: '))
    if look.win and not ready and look._asked('wait', title, [('Choose', []), ('Type the path', [])]) == 1: return S.typed_path(look.text('Paste the full path'))
    look.busy('Waiting for your choice in the window that opened. If you do not see it, press Alt+Tab: it may be behind this one')
    f = native(ps)
    return S.typed_path(look.text(f'{title}\nPaste the full path here: ')) if f is None else f


def native(ps):
    """One file window of Windows. None: it could not open."""
    ps = ('Add-Type -AssemblyName System.Windows.Forms; [Console]::OutputEncoding=[Text.Encoding]::UTF8; '
          "$o=New-Object Windows.Forms.Form -Property @{TopMost=$true; ShowInTaskbar=$false; FormBorderStyle='None'; Opacity=0; StartPosition='CenterScreen'}; "
          "$o.Show(); $o.Size=New-Object Drawing.Size(1,1); $o.Activate(); " + ps + "; $o.Dispose()")
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-STA', '-Command', ps], capture_output=True, text=True, encoding='utf-8', errors='replace')
        for l in r.stdout.splitlines():                           # only this line proves that the window was there
            if l.startswith('CHOSEN:'): return l[7:].strip()
    except OSError: pass


def pick(title, ready=False):
    """A folder; when a file was typed, the folder it is in."""
    d = window(title, "$d=New-Object Windows.Forms.FolderBrowserDialog; "
               f"$d.Description='{title}'; $r=$d.ShowDialog($o); if($r -eq 'OK'){{'CHOSEN:'+$d.SelectedPath}}elseif($r){{'CHOSEN:'}}", ready)
    return os.path.dirname(d) if os.path.isfile(d) else d


# (name, the file to choose, where it lies, folders to open: the first there is)
GUIDE = [('VODKA', 'vodka.exe', 'It is in the folder VODKA in AppData, Local.', ('%LOCALAPPDATA%/VODKA',)),
         ('VODKA Continued', 'vodka-continued.exe', 'It is in the folder of VODKA Continued.', ()),
         ('LMB or LarpCity', 'larp.exe', 'It is in the folder of the program, often in a folder named bin.', ('%LOCALAPPDATA%/CNF-Larp-Community/bin', '%LOCALAPPDATA%/CNF-Larp-Community')),
         ('CNF', 'cnf.exe', 'It is in the folder bin of CNF.', ()),
         ('Tequila', 'tequila.exe', 'It is in the folder where you put Tequila.', ()),
         ('Darner', 'darner.exe', 'It is in the folder where you put Darner. The one in its folder native is fine too.', ())]


def guide():
    """(title of the file window, folder it opens in or None) for the program the player names. Only in the window: the console asks for the file at once."""
    usual = 'Choose the program that runs the game'
    if not look.win or S.wine(): return usual, None
    i = look.ask('What do you start the game with?', [(n, []) for n, *_ in GUIDE] + [('Another program', [])])
    if i >= len(GUIDE):
        say('In the window that opens, choose the program (.exe) that runs the game. Not the game itself, and not a program that only downloads or updates it.')
        return usual, None
    name, exe, where, dirs = GUIDE[i]
    say(f'In the window that opens, choose {exe}. {where}')
    dirs = [os.path.dirname(p) for p in S.search_pc().get(exe, [])] + [os.path.normpath(os.path.expandvars(d)) for d in dirs]
    return f'{name}: choose {exe}', next((d for d in dirs if os.path.isdir(d)), None)


def right_ones(f):
    """Programs that run the game near a file that was chosen by mistake: in its folder, that folder's bin and native, and the folder above."""
    d = os.path.dirname(os.path.abspath(f)); out = []
    for x in (d, os.path.join(d, 'bin'), os.path.join(d, 'native'), os.path.dirname(d)):
        for exe in [g[1] for g in GUIDE]:
            p = os.path.join(x, exe)
            if not os.path.isfile(p) or S.same(p, f): continue
            m = S.mods_of_file(p)
            if m and not any(S.same(m, S.mods_of_file(q)) for q in out): out.append(p)
    return out


def pick_program(title, start=None):
    """A mods folder, found from a FILE the player points at; None when there is none (it then says where it looked). The window
    opens in %LOCALAPPDATA%: the launchers live there, and Windows hides that folder, so a folder window would not show it."""
    f = window(title, "$d=New-Object Windows.Forms.OpenFileDialog; "
               f"$d.Title='{title}'; $d.InitialDirectory=" + ("'" + start.replace("'", "''") + "'" if start else '$env:LOCALAPPDATA') + "; $d.RestoreDirectory=$true; "
               "$d.Filter='Programs and ViceHook.dll|*.exe;ViceHook.dll|All files|*.*'; "
               "$r=$d.ShowDialog($o); if($r -eq 'OK'){'CHOSEN:'+$d.FileName}elseif($r){'CHOSEN:'}")
    if S.pengvin(f): raise S.Fail('this is PengVIn, which is a native Linux program and does not load mods made for Windows. Leonida Outfitters is one, '
                                  'so it cannot work there. It needs vodka.exe or larp.exe, started with Proton or Wine. Nothing was changed')
    if os.path.isdir(f) and S.nvidia_path(f): return S.nvidia_mods()
    if os.path.isdir(f) and S.suspect_path(f): return S.suspect_path(f)
    if os.path.isdir(f):                                          # a typed folder: the known program in it, or beside it for mods
        if os.path.basename(f).lower() == 'mods': f = os.path.dirname(f)
        f = next((p for n in S.VODKA_FORK + ('vodka.exe', 'vodka-znver5.exe', 'tequila.exe', 'larp.exe', 'larp-znver5.exe', 'bin/larp.exe', 'bin/larp-znver5.exe', 'cnf.exe', 'bin/cnf.exe')
                  for p in [os.path.join(f, *n.split('/'))] if os.path.isfile(p)), f)
    d, looked = S.mods_look(f)
    if f.lower().endswith('.exe') and d: S.chosen_program = os.path.basename(f)
    if not d and f and os.path.isfile(f):
        near = right_ones(f)
        if os.path.basename(f).lower() == S.EXE.lower(): say(f'  {S.EXE} is the game itself. Choose the program that starts it, for example vodka.exe or darner.exe.')
        if near:
            i = look.ask(f'{os.path.basename(f)} is not the right file. Use this one?', [(os.path.basename(p), [p]) for p in near] + [('None of these', [])])
            if i < len(near):
                S.chosen_program = os.path.basename(near[i])
                return S.mods_of_file(near[i])
    if not d:
        if not f: say('  Nothing was chosen.')
        elif looked:
            say(f'  {os.path.basename(f)} has no mods folder. These folders are not there:')
            for m in looked: say(f'    {m}')
            para('  If that program only opens another one, choose the one that runs the game. If it is the right one, its mods folder',
                 '  is made when you install VISE or ViceHook for it: do that first.')
        elif not os.path.exists(f): say(f'  There is nothing at {f}. Check the spelling: Linux tells upper and lower case apart.' if S.wine() else f'  There is nothing at {f}.')
        else: say('  That is not a program. Choose the .exe you start the game with.')
    return d


def add_loader(d):
    """The mods folder is known but has no loader: open it for the player and wait. False: the player gave up."""
    if S.vise_old(d):
        say(f'\nThis folder has VISE {S.vise_old(d)}:\n  {S.vise_dir(d)}')
        say(f'Leonida Outfitters needs VISE {S.vise_least(d)} or newer. Please install VISE {S.vise_best(d)}.')
        say(f'Get it at {S.vise_page(d)}, run its installer, then come back here.')
        while not has_loader(d):
            if not look.wait('Press Enter when VISE is updated, or type n to stop. ', 'Update VISE, then come back here.', no=True): return False
            if S.vise_old(d): say(f'  It is still VISE {S.vise_old(d)}.')
            elif not has_loader(d): say('  No VISE was found there. Run its installer again.')
        say('  Mod loader found.')
        return True
    if S.victory_hook(d) is False and S.victory_marked(d):
        say(f'\nThis folder has a ViceHook.dll that the VIctory launcher takes out at the next start, because no menu is on in its Mods tab:\n  {d}')
        say(f'Turn Bogdy Menu on in the Mods tab, or install VISE {S.VISE_BEST} ({S.VISE_PAGE}).')
        while not has_loader(d):
            if not look.wait('Press Enter when it is done, or type n to stop. ', 'Turn on Bogdy Menu or install VISE, then come back here.', no=True): return False
            if not has_loader(d): say('  No mod loader yet.')
        say('  Mod loader found.')
        return True
    if S.cnf(d):
        say(f'\nCNF loads no mods by itself. It needs VISE {S.vise_best(d)} or newer, beside cnf.exe:\n  {os.path.dirname(os.path.abspath(d))}')
        para(f'Get VISE at {S.vise_page(d)}, run its installer and choose that folder, then come back here.', f'A {LOADER} in the mods folder does nothing on CNF.')
        while not has_loader(d):
            if not look.wait('Press Enter when VISE is installed, or type n to stop. ', 'Install VISE beside cnf.exe, then come back here.', no=True): return False
            if not has_loader(d): say('  No VISE was found there yet.')
        say('  Mod loader found.')
        return True
    if S.nvidia(d):
        say(f'\nThere is no mod loader in the mods folder of {S.layer_of(d)} yet:\n  {d}')
        para(f'The launcher puts its own {LOADER} there, together with Bogdy Menu. Start the game once with it, close the game, then come back here.',
             f'If the file is still missing after that, add a {LOADER} on the Mods page of the launcher.')
        while not has_loader(d):
            if not look.wait('Press Enter when it is done, or type n to stop. ', 'Start the game once, close it, then come back here.', no=True): return False
            if not has_loader(d): say(f'  {LOADER} is not there yet.')
        say('  Mod loader found.')
        return True
    if S.suspect(d):
        say(f'\nSuspect has no mod loader of its own any more, and there is none in its mods folder yet:\n  {d}')
        para(f'Put a real {LOADER} (from the ViceHook page) into that folder. It works for both engines of Suspect, Classic and Native, and stays when Suspect is updated.',
             *(['VISE works too with the Native engine: install it into the folder native\\native of Suspect, beside suspect-native.exe.'] if S.suspect_native(d) else []),
             'Close the launcher of Suspect first. Do not drop our zip on its Mods page: that leaves the clothes out.')
    else:
        say(f'\nThere is no mod loader in this folder yet:\n  {d}')
        say(f'Leonida Outfitters needs one to load: the file {LOADER}, or VISE {S.VISE_BEST} beside the program that runs the game.')
        say(f'It is not part of this download; get it from your mod loader\'s page. VISE {S.VISE_BEST}: {S.VISE_PAGE}')
    say(f'Do not copy the {LOADER} that is beside the program that runs the game, or in a folder named vise: it belongs to VISE and does not work in the mods folder.')
    if not yes('Open this folder now, so you can put it in?' + ('' if os.path.isdir(d) else ' (The folder is created first.)'), go='Open the folder'): return False
    global folder_made
    folder_made = folder_made or not os.path.isdir(d)
    os.makedirs(d, exist_ok=True)
    try:
        os.startfile(d)
        say(f'The folder is open in a window. Copy {LOADER} into it.')
    except OSError:
        say(f'Copy {LOADER} into that folder.')
    while not has_loader(d):
        if not look.wait('Press Enter when it is in, or type n to stop. ', f'Put {LOADER} in, then come back here.', no=True): return False
        if S.vise_copy(d): say(f'  This {LOADER} belongs to VISE and does not work here. Delete it, then put in the one from the ViceHook page, or install VISE completely.')
        elif not has_loader(d): say(f'  {LOADER} is not there yet. It must be directly in that folder, not in a folder inside it.')
    say('  Mod loader found.')
    return True


# ---- VODKA moved to a new folder: the mod loader and the player's other mods follow. Nothing is replaced in the new folder, nothing goes from the old one.
COPYING = 'WardrobeStudio-copy-not-finished.txt'                  # in the new mods folder while files are copied: the next run goes on
NOT_MODS = re.compile(r'\.(log|raw|dmp|mdmp|tmp|mp4|mkv|avi)$|\.log\.[^.]*$', re.I)      # logs, crash files, recordings
NOT_MODS_DIRS = {'cache', 'caches', 'log', 'logs', 'crash', 'crashes', 'dumps', 'recordings'}
OURS = ('wardrobestudio', S.ROW_PLUGIN.lower(), S.CNF_PLUGIN.lower(), 'worldoutfits', *[f.lower() for f in SETTINGS])      # beginnings of our own names: the install puts them there
VISE_OWN = re.compile(r'(vise\\)?plugins\\(vise-|locales$)|scripts\\(lib|examples|get-runtimes)|profiles\\', re.I)      # comes with VISE: not named one by one
SEVERAL = ('rpf', 'stream', 'fonts', 'locales')                   # folders that more than one mod puts files into


def carry_plan(old, mods):
    """What to copy from the old mods folder (and VISE beside it) to the new one: {'loader': [(from, to)], 'files': the same of the other mods,
    'names': {name on the screen: number of files}, 'kept': names the new folder has in another version, 'left': what cannot be told apart}."""
    top, new = os.path.dirname(os.path.abspath(old)), os.path.dirname(os.path.abspath(mods)); norm = lambda p: os.path.normcase(os.path.normpath(p))
    try: st = S.read_state(old)
    except S.Fail: st = None
    ours = {norm(at(old, r)): (r, plugin_hashes(st, r)) for r in (st or {}).get('plugin', {})}
    ours.update({norm(S.lab_path('', old, l)): (l, S.hashes(st, l)) for l in (st or {}).get('installed', {}) if l.startswith('<mods>/')})
    unknown = not st and bool(loaded_files(old)); kit = bool(kit_users(old, loaded_files(old)))
    v = S.vise_dir(old); flat = v and S.same(v, top)
    path = lambda base, rel: os.path.join(base, *rel.split('/'))
    differs = lambda a, b: os.path.exists(b) and not (os.path.isfile(b) and S.sha256(a) == S.sha256(b))

    def walk(d):
        for r, ds, fs in os.walk(path(top, d)):
            ds[:] = sorted(x for x in ds if x.lower() not in NOT_MODS_DIRS)
            for f in sorted(fs):
                if not NOT_MODS.search(f) and not f.endswith((S.NEW, OFF)) and AWAY not in f: yield os.path.relpath(os.path.join(r, f), top).replace(os.sep, '/')
    # VISE: its own files belong together, so all of them or none
    core = [f for f in sorted(os.listdir(top)) if flat and os.path.isfile(path(top, f)) and not NOT_MODS.search(f)
            and (f in S.VISE_FILES or re.fullmatch(r'\.?vise[\w.-]*\.(dll|json|ini|txt)', f, re.I))]
    if v and not flat: core = [f for f in walk('vise') if not f.lower().startswith('vise/plugins/')] + ['mods/vise_loader.dll']
    if any(differs(path(top, f), path(new, f)) for f in core if f.lower().endswith(('.dll', 'vise-bundle.json'))): core = []; v = None
    if not v and not S.vise_dir(old) and os.path.isfile(path(top, 'xinput1_4.dll')) and not os.path.exists(path(new, 'xinput1_4.dll')):      # the starter that comes with Kerosene
        with open(path(top, 'xinput1_4.dll'), 'rb') as f: b = f.read().lower()
        if b'vicehook' in b or 'vicehook'.encode('utf-16-le') in b: core = ['xinput1_4.dll']
    if S.loader_of(old) == 'ViceHook' and not os.path.exists(path(new, 'mods/ViceHook.dll')): core.append('mods/ViceHook.dll')
    groups = {}; out = {'loader': [], 'files': [], 'names': {}, 'kept': [], 'left': []}
    for d in ['mods'] + (['vise/plugins'] if v and not flat else ['plugins', 'scripts', 'profiles'] if v else []):
        for rel in walk(d):
            a = path(top, rel); parts = rel[len(d) + 1:].split('/'); name = parts[0].lower(); r, hs = ours.get(norm(a), (None, ()))
            if rel in core or rel.lower() in ('mods/vicehook.dll', 'mods/vise_loader.dll') or (name.startswith(OURS) and d != 'scripts'): continue
            if r and S.sha256(a) in hs:                           # our file. When it took the place of another mod's, that one goes along, from the backup
                b = st['backed_up'].get(r); a = os.path.join(S.backup_dir(old, st), b['file']) if b and b['sha256'] not in hs else None
                if a and not (os.path.isfile(a) and S.sha256(a) == b['sha256']): a = None
                if not a and kit and name in [x.lower() for x in SHARED]: a = path(top, rel)
                if not a: continue
            if unknown and name == 'rpf':
                if 'mods\\rpf' not in out['left']: out['left'].append('mods\\rpf')
                continue
            alone = d in ('scripts', 'profiles') or name in SEVERAL
            groups.setdefault((d, rel if alone else os.path.splitext(name)[0]), []).append((a, path(new, rel), parts[0]))
    there = {os.path.normcase(f): d for d in ('mods', 'plugins', 'vise/plugins') for f in (os.listdir(path(new, d)) if os.path.isdir(path(new, d)) else []) if f.lower().endswith('.asi')}
    for (d, _), fs in groups.items():
        name = f'{d}\\{fs[0][2]}'.replace('/', '\\')
        twice = any(there.get(os.path.normcase(n), d) != d for _, _, n in fs)      # it would load from two folders
        if twice or any(differs(a, b) for a, b, _ in fs):
            if name not in out['kept']: out['kept'].append(name)
            continue
        out['files'] += [(a, b) for a, b, _ in fs if not os.path.exists(b)]; out['names'][name] = out['names'].get(name, 0) + len(fs)
    out['loader'] = [(path(top, f), path(new, f)) for f in sorted(core, key=lambda f: (f.lower().endswith(('.dll', '.json')), f == 'mods/ViceHook.dll')) if not os.path.exists(path(new, f))]
    out['any'] = bool(core)
    return out


def carry(mods):
    """VODKA moved: offers to copy the mod loader and the other mods from its old folder, in one question."""
    global copied
    old = S.older_vodka(mods); mark = os.path.join(mods, COPYING); again = os.path.isfile(mark)
    if not old or not has_loader(old) or (has_loader(mods) and not again): return
    plan = carry_plan(old, mods)
    if not plan['any']: return
    loader = f'VISE {S.vise_version(old)[0]}' if S.loader_of(old) == 'VISE' and S.vise_version(old) else S.loader_of(old)
    say('\nThe last run was stopped while it copied your mods. This one goes on.' if again else f'\nYour mod loader ({loader}) and your other mods are still in the old folder:\n  {os.path.dirname(old)}')
    if S.vise_note(old): say(S.vise_note(old) + '.', 'warn')
    if look.ask('Copy them to the new folder?', [('Yes, copy my mod loader and mods', ['The old folder stays as it is. Nothing in the new one is replaced.']), ('No, I do it myself', [])], at=0):
        S.drop(mark); return
    closed()
    todo = plan['files'] + plan['loader']; size = sum(os.path.getsize(a) for a, _ in todo); up = os.path.dirname(os.path.abspath(mods))
    if shutil.disk_usage(up).free < size + 2e8: raise S.Fail(f'not enough free disk space for your mods: {size / 1e9:.1f} GB needed in {up}')
    can_write(up)
    say('Copying your mods. Do not close this window.')
    with look.no_stop():
        copied = True
        os.makedirs(mods, exist_ok=True)
        with open(mark, 'w') as f: f.write('Install.bat is copying your mods to this folder. If you can read this and it is not running, run Install.bat again.\n')
        def one(x): os.makedirs(os.path.dirname(x[1]), exist_ok=True); S.put(*x)
        with futures.ThreadPoolExecutor(6) as pool: list(pool.map(one, plan['files']))
        for x in plan['loader']: one(x)                           # the loader last: until then nothing starts the mods
        S.drop(mark)
    say(f'Copied: {loader}' + ''.join(f', {n}' if c == 1 else f', {n} ({c} files)' for n, c in plan['names'].items() if not VISE_OWN.match(n)) + f'. {len(todo)} files, {size / 1e6:.0f} MB.')
    if plan['kept']: say('Not copied, because the new folder has its own: ' + ', '.join(plan['kept']) + '.')
    if plan['left']: say('Not copied, because it may be from an older Leonida Outfitters: ' + ', '.join(plan['left']) + '. If another mod needs it, install that mod again.')
    return bool(installed_edition(old))


def mods_folder():
    """Every layer on this PC, also one that has no loader yet (named as such), then "somewhere else"."""
    found = []
    look.busy('Looking for the program you play GTA VI with')
    if not look.win: say(f'Looking for the program you play GTA VI with, such as VODKA, LarpCity or LMB (up to {30 if S.wine() else 15} seconds)...')
    for w, d in S.mods_candidates(search=True):
        d = os.path.abspath(d)
        if (has_loader(d) or S.layer_of(d) or os.path.isfile(at(d, '../' + S.VICTORY_EXE))) and not any(S.same(d, x) for x in found): found.append(d)
    d = None
    # one VODKA in the list, the one the launcher starts; the other folder only for a player who points at it. Both when that is not known
    old = [x for x in found if S.newer_vodka(x)]; found = [x for x in found if x not in old or not any(S.same(S.newer_vodka(x), y) for y in found)]
    moved = any(S.older_vodka(S.newer_vodka(x)) and (installed_edition(x) or loaded_files(x)) and not installed_edition(S.newer_vodka(x)) for x in old)
    two = [os.path.join(x, 'mods') for x in S.two_vodkas() or ()]
    unsure = not S.vodka_in_use() and len(two) == 2 and all(any(S.same(x, y) for y in found) for x in two)
    last = max(two, key=lambda x: S.vodka_last_used(os.path.dirname(x))) if unsure else None
    if moved and len(found) == 1:
        d = found[0]; say(f'VODKA has moved to a new folder, so the mod moves there too:\n  {os.path.dirname(d)}')
    elif len(found) == 1 and look.win and has_loader(found[0]) and not memo.get('back'): d = found[0]      # the last page shows it, with a button to change it
    elif found:
        which = lambda d: '' if not unsure or not any(S.same(d, x) for x in two) else (', the old folder' if S.same(d, two[0]) else ', the new folder') + (' (used last)' if S.same(d, last) else '')
        of = lambda d: (S.layer_of(d) or ('VIctory ' + os.path.basename(os.path.dirname(d)) if os.path.isfile(at(d, '../' + S.VICTORY_EXE)) else 'Another program')) + (', in its new folder' if any(S.older_vodka(d) and S.same(S.newer_vodka(x), d) for x in old) else '') + which(d)
        note = lambda d: '' if has_loader(d) else f'  (VISE {S.vise_old(d)}: needs an update)' if S.vise_old(d) else '  (no mod loader in it yet)'
        i = look.ask('Which one do you play with?' if len(found) > 1 or look.win else 'Found:',
                     [(of(d) + note(d), [d]) for d in found] + [('Somewhere else, or another program', [])],
                     at=next((i for i, d in enumerate(found) if unsure and S.same(d, last)), None))
        d = found[i] if i < len(found) else None
        if d and unsure and S.same(d, two[1]): S.vodka_chosen = os.path.dirname(d)
    else: say('It was not found by itself.')
    while not d:
        title, start = guide()
        if S.wine(): say('Name the Windows program (.exe) that runs the game, for example /home/me/Games/VODKA/vodka.exe.')
        elif not look.win: say('In the window that opens, choose the program (.exe) that runs the game, for example vodka.exe, vodka-continued.exe or larp.exe.')
        say('It is fine to choose ViceHook.dll instead, if you know where it is.')
        d = pick_program(title, start)
        if not d:
            if not yes('Choose again?'): raise S.Fail('no mods folder was chosen')
    if S.newer_vodka(d):
        say(f'\nYour launcher does not start the VODKA in this folder. It starts the one in\n  {os.path.dirname(S.newer_vodka(d))}')
        say('Installed here, the mod is not in the game when you start that one.')
        accept('Install in this folder anyway?')
    same_as_before = carry(d)
    if not has_loader(d) and not add_loader(d):
        if S.vise_old(d): raise S.Fail(f'your VISE is version {S.vise_old(d)}, and Leonida Outfitters needs {S.vise_least(d)} or newer. Install VISE {S.vise_best(d)} ({S.vise_page(d)}), then run this again')
        if S.cnf(d): raise S.Fail(f'CNF has no VISE yet, and it loads no mods without it. Install VISE {S.vise_best(d)} or newer beside cnf.exe ({S.vise_page(d)}), then run this again')
        raise S.Fail(f'there is no mod loader ({LOADER}) in the mods folder, and no VISE {S.VISE_MIN} or newer. Install one of them for the program you play with (of VISE, take {S.VISE_BEST}), then run this again. Do not copy the files of Leonida Outfitters by hand: without this setup the wardrobe page stays empty')
    if (S.tequila_native(os.path.dirname(os.path.abspath(d))) or S.layer_of(d) == 'Darner' or S.suspect(d) and S.suspect_native(d)) and S.loader_of(d) == 'VISE' and S.vise_note(d): raise S.Fail(S.vise_note(d) + ', then run this again')      # an older one never loads there: say it before the build
    v = S.vise_dir(d); to = S.plugin_dir(d)
    say(f'Mod loader: {S.loader_of(d)}')
    if v and S.vise_crash(d): say(S.vise_crash(d), 'warn')
    if S.victory_hook(d) is not None and (v or S.victory_hook(d)):
        say()
        para('The VIctory launcher puts its own ViceHook.dll into this folder while Bogdy Menu is on in its Mods tab, and takes it out',
             'when it is off. Leonida Outfitters goes where it loads with the setting you have now. If you turn Bogdy Menu on or off,',
             'or the launcher gets a new version of VIctory, run Install.bat again.')
    elif v and not S.vise_old(d) and S.loader_of(d) == 'ViceHook' and not same_as_before:      # they were together in the old folder too
        say()
        para('Your mods folder has both VISE and a real ViceHook.dll. They are two mod loaders and they compete:',
             'whichever starts first loads the mods. Leonida Outfitters puts its plugin in mods\\ for ViceHook, and VISE adds',
             'the Leonida Outfitters row. That works when ViceHook really starts (mods\\ViceHook.log is being written). If it does not,',
             'Wardrobe does nothing: remove ViceHook (the file ViceHook.dll in mods and its loader), run Install.bat again,',
             'and it is installed for VISE alone.')
        accept('Go on with the install?')
    if S.nvidia(d):
        say()
        para('Leonida Outfitters was not tested with the NVIDIA edition of VIctory Bogdy yet. The launcher keeps .dll mods switched off until you',
             'switch them on, and two files of this mod are .dll files. The last step here says which ones and where.')
        accept('Install for it anyway?')
    elif S.suspect(d):
        say()
        if v and S.loader_of(d) == 'VISE' and S.suspect_native(d): para('This VISE belongs to the Native engine of Suspect. If you change to the Classic engine, install a mod loader there and run Install.bat again.')
        elif v and S.loader_of(d) == 'VISE': para('VISE belongs to one version of Suspect\'s Classic engine. After an update of Suspect, or if you change to the Native engine, install a mod loader again and run Install.bat again.',
                                             f'A real {LOADER} in the mods folder works for both engines and stays.')
        para('Leonida Outfitters was not tested with Suspect yet' + (', and not with its Native engine' if S.suspect_native(d) else '') + '. It has a mod loader, so it should work.')
        accept('Install for it anyway?')
    elif not S.layer_of(d) or S.layer_of(d).startswith('Tequila'):
        say('\nLeonida Outfitters was not tested with this program. It has a mod loader, so it should work.')
        accept('Install for it anyway?')
    if S.vise_copy(d):
        para(f'The {LOADER} in your mods folder is a copy of VISE\'s own file. With it there, the Leonida Outfitters row in the pause menu',
             f'only resumes the game. Stage {len(stages)} takes it out; VISE keeps its own.')
    if to != os.path.abspath(d): say(f'The plugin itself goes into the plugins folder of VISE:\n  {to}')
    for o in [d] + ([os.path.join(v, 'plugins')] if v else []):
        twice = os.path.join(o, PLUGIN)
        if os.path.normcase(os.path.abspath(o)) == os.path.normcase(to) or not os.path.isfile(twice) or recorded(d, twice): continue
        raise S.Fail(f'{PLUGIN} is also in another folder that is loaded, so it would load twice. Delete this file, then run this again:\n  {twice}')
    up = os.path.dirname(os.path.abspath(d))
    if S.tequila_native(up):      # the native version loads the mods folder of the classic one as well
        o = os.path.join(os.path.dirname(up), 'mods'); twice = os.path.join(o, PLUGIN)
        if os.path.isfile(twice) and not recorded(d, twice):
            how = 'Run Uninstall.bat for that folder' if recorded(o, twice) else 'Delete this file'
            raise S.Fail(f'the native version of Tequila also loads the mods folder of the classic version, and {PLUGIN} is in there, so it would load twice. {how}, then run this again:\n  {twice}')
    other_copies(d)
    return d


def other_copies(d):
    """Stops for a copy of ours in another mods folder that this program or its native version loads: old lists with the new clothing files break the shops, the map and Decor District."""
    here = {os.path.normcase(p) for p in places(d)}
    for o in S.sibling_mods(d):
        found = [p for p in loaded_files(o) if os.path.normcase(os.path.dirname(os.path.abspath(p))) not in here and not recorded(d, p)]
        if not found: continue
        S.log('  another copy of ours: ' + ', '.join(S.log.redact(p) for p in found))
        how = 'Run Uninstall.bat for that folder' if any(recorded(o, p) for p in found) else 'Delete these files'
        raise S.Fail(f'the mod is also in another mods folder of this program. Its normal or its native version can load that copy, and an older copy breaks the shops and the map. {how}, then run this again:\n  ' + '\n  '.join(found))


def at(mods, rel): return os.path.normpath(os.path.join(mods, *rel.split('/')))


def shipped(mods, edition):
    """(source, path from the mods folder with /, target) of every plugin file of the zip that this version has."""
    src = os.path.join(ROOT, 'mods')
    for r, _, fs in os.walk(src):
        for f in fs:
            if f not in S.ONLY.get(edition, ()) and any(f in names for names in S.ONLY.values()): continue
            if f in A.files_off(edition, memo.get('picks', {}).get(edition, {})): continue      # an add-on the player does not want
            a = os.path.join(r, f); rel = S.place(mods, os.path.relpath(a, src).replace(os.sep, '/'))
            yield a, rel, at(mods, rel)


def plugin_hashes(st, rel):
    """Every hash our plugin file at this path can have: the recorded one, and older ones when a run was stopped."""
    return ({st.get('plugin', {}).get(rel)} | set(st.get('plugin_before', {}).get(rel, []))) - {None}


def recorded(mods, path):
    """True when an earlier setup put this file there and it is unchanged: this setup then removes it itself."""
    st = S.read_state(mods) or {}
    return any(os.path.normcase(at(mods, rel)) == os.path.normcase(os.path.abspath(path)) and S.sha256(path) in plugin_hashes(st, rel) for rel in st.get('plugin', {}))


def places(mods):
    """The folders a plugin of this program can be loaded from."""
    return list({os.path.normcase(d): d for d in map(os.path.normpath, map(os.path.abspath, (mods, S.plugin_dir(mods), at(mods, '../vise/plugins'), at(mods, '../plugins'))))}.values())


def loaded_files(mods):
    """Our plugins by name, whatever version: what a mod loader starts or our plugin needs."""
    return [p for d in places(mods) for n in (PLUGIN, S.WORLD_PLUGIN, S.ROW_PLUGIN, S.CNF_PLUGIN, 'WardrobeStudioArchives.dll') for p in [os.path.join(d, n)] if os.path.isfile(p)]


def retired(mods):
    """True for the VODKA folder that AmericasLauncher left behind: it says itself that it starts another one now."""
    new = S.newer_vodka(mods)
    return bool(new) and S.active_release(os.path.dirname(new))


def program(mods, others=()):
    """How a program is called on the screen; with its folder when two would have the same name."""
    name = lambda d: ('the old VODKA folder' if S.older_vodka(S.newer_vodka(d)) else 'the VODKA folder that is not used') if S.newer_vodka(d) else S.layer_of(d) or 'Another program'
    return name(mods) + (f' ({S.layer_root(mods)})' if name(mods) == 'Another program' or any(name(d) == name(mods) and not S.same(d, mods) for d in others) else '')


def choose(what, found, title, good, wrong, pick=None):
    """One folder out of `found` (where, path), or one the player picks. good(path) decides if it can be used."""
    pick = pick or globals()['pick']
    uniq = []
    for w, d in found:
        d = os.path.abspath(d)
        if good(d) and not any(S.same(d, x[1]) for x in uniq): uniq.append((w, d))
    if len(uniq) == 1:
        if look.win: return uniq[0][1]      # the page with the files shows it, and when installing there is a button to change it
        say(f'{what}:\n  {uniq[0][1]}')
        if yes('Is this right?'): return uniq[0][1]
    elif uniq:
        i = look.ask(f'More than one {what.lower()} was found:', [(S.layer_of(d), [d]) if look.win and S.layer_of(d) else (d, []) for _, d in uniq] + [('Another folder', [])])
        if i < len(uniq): return uniq[i][1]
    else:
        say(f'{what}: not found by itself.')
    if not S.wine() and not look.win: say(f'In the window that opens: {title[0].lower() + title[1:]}.')
    while True:
        d = pick(title)
        if not d: raise S.Fail('no folder was chosen')
        d = os.path.abspath(d)
        if good(d): return d
        say(f'  {d}\n  {wrong}')
        if not yes('Choose another folder?'): raise S.Fail('no usable folder was chosen')


def has_loader(d): return S.loader_of(d) is not None


def game_folder(mods, given=None):
    g = S.find_game(mods)
    found = [g] if g else [('', os.path.dirname(p)) for p in S.search_pc()[S.EXE.lower()]]
    return choose('Game folder', ([('', given)] if given else []) + found, 'Choose your GTA VI game folder',
                  lambda d: os.path.isfile(os.path.join(d, S.EXE)), f'This folder has no {S.EXE}.')


_asked = False


def closed():
    global _asked
    if S.wine() and not _asked:                                   # Wine shows only the programs of its own prefix
        accept('On Linux the installer may not see that the game is running. Is the game closed?')
        _asked = True
    while S.game_running():
        if auto: raise S.Fail('the game is running')
        look.wait('The game is running. Close it, then press Enter. ', 'The game is running. Close it first.')


def can_write(*dirs):
    for d in dirs:
        p = os.path.join(d, S.WRITE_TEST)
        try:
            open(p, 'w').close(); os.remove(p)
        except OSError:
            if S.wine(): raise S.Fail(f'the setup may not write to {d}. Make that folder writable for your user, then run this again')
            raise S.Fail(f'Windows does not let the setup write to {d}. Right-click the .bat file and choose '
                         '"Run as administrator"')


def accept(q, known=False, go='Yes'):
    """Every stage says first what it will do; nothing happens without a yes."""
    if not yes(q, known, go): raise Refused('you answered no')


def answered(q, ask):
    """Answers about other mods' files are kept for a second try and for --auto."""
    known = memo.setdefault('answers', {})
    if q not in known or not (auto or S.GENTLE): known[q] = ask()
    return known[q]


def ask_merge(q):
    """Another mod changed a file we change too: does the player want both in one?"""
    say()
    for t in q['text']: say('  ' + t)
    return answered(q['ask'], lambda: yes('  ' + q['ask'] if not look.styled else q['ask'], go='Merge'))


def ask_conflict(q):
    """One part that cannot be merged: whose version does the player want?"""
    say(f'\n  The other mod and Leonida Outfitters both change {q["what"]}. This part cannot be merged:', 'warn')
    say(f'  {q["why"]}.\n')
    big = lambda t: t[0].upper() + t[1:] + '.'
    options = [('The other mod\'s version', [big(q['theirs'])])] + ([('The version of Leonida Outfitters', [big(q['ours'])])] if q['ours'] else [])
    if auto and q['what'] not in memo.get('answers', {}): raise S.Fail(f'the other mod and this one both change {q["what"]}, and {os.path.basename(CHOICES)} does not say which one to use')
    n = answered(q['what'], lambda: look.ask('Which version should the game use?', options + [('Stop the install', ['Nothing is changed.'])]))
    if n == len(options): raise Refused('you stopped the install, so nothing was changed')
    return ('theirs', 'ours')[n]


def kit_version(path):
    """The version text inside a UiKit.dll, "1.1.2" as (1, 1, 2); () when it has none. The time stamp of the file says
    nothing: our builds have a checksum in its place."""
    with open(path, 'rb') as f: m = re.search(rb'\0(\d+)\.(\d+)\.(\d+)\0', f.read())
    return tuple(int(x) for x in m.groups()) if m else ()


def plugin_plan(mods, edition):
    """(source, target, path inside mods, is there already) of the zip's mods files that have to be copied. A UiKit.dll
    of a newer mod of the set stays; fonts only when missing."""
    plan = []
    for a, rel, b in shipped(mods, edition):
        there = os.path.exists(b)
        if there:
            if S.sha256(a) == S.sha256(b): continue
            if rel.startswith('fonts'): continue
            if rel == 'UiKit.dll' and kit_version(b) > kit_version(a): continue
        plan.append((a, b, rel, there))
    return plan


def icon_plan(mods, made):
    """The choice box's icons, made from the player's game (icons.py), in the form of plugin_plan."""
    plan = []
    for n, rel in zip(icons.NAMES, icons.rels(mods)):
        b = at(mods, rel)
        if n in made and not (os.path.isfile(b) and S.sha256(b) == S.sha256(made[n])): plan.append((made[n], b, rel, os.path.exists(b)))
    return plan


def icon_record(mods, made, st):
    """{path inside mods: sha256} of the icons in place: this setup's, or an earlier one's when they could not be made now."""
    out = {}
    for n, rel in zip(icons.NAMES, icons.rels(mods)):
        b = at(mods, rel)
        if not os.path.isfile(b): continue
        h = S.sha256(b)
        if (n in made and h == S.sha256(made[n])) or h in plugin_hashes(st, rel): out[rel] = h
    return out


def kit_users(mods, ours):
    """The plugins of other mods that use UiKit.dll (and the fonts beside it), whatever they are called: a plugin that loads it
    has its name inside. ours: the files that go away now."""
    ours = {os.path.normcase(os.path.abspath(p)) for p in ours}; out = []
    for top in dict.fromkeys(os.path.abspath(d) for d in (mods, S.plugin_dir(mods), at(mods, '../plugins'), at(mods, '../vise/plugins'))):
        for r, ds, fs in os.walk(top):
            if r[len(top):].count(os.sep) >= 2: ds[:] = []
            ds[:] = [d for d in ds if d not in ('rpf', 'WardrobeStudio-setup-backup')]
            for f in fs:
                p = os.path.join(r, f)
                if not f.lower().endswith(('.asi', '.dll')) or f.lower() == 'uikit.dll' or os.path.normcase(p) in ours: continue
                try:
                    with open(p, 'rb') as h: b = h.read().lower()
                except OSError: out.append(p); continue             # cannot be read: rather leave the files
                if b'uikit.dll' in b or 'uikit.dll'.encode('utf-16-le') in b: out.append(p)
    return out


def plugin_old(mods, st, edition):
    """Plugin files an earlier version put there, still unchanged, that this version no longer has there."""
    out = []; now = {rel for _, rel, _ in shipped(mods, edition)} | (set(icons.rels(mods)) if has_page(edition) else set())
    for rel in st.get('plugin', {}):
        b = at(mods, rel)
        if rel.split('/')[0] in SHARED or rel in now: continue
        if os.path.isfile(b) and S.sha256(b) in plugin_hashes(st, rel): out.append(b)
    return out


def settings_left(mods):
    """(from, to) of the player's settings that an earlier version left in another folder than the one the
    plugin goes into now. The plugin reads them only beside itself. One that is already there is never replaced."""
    to = S.plugin_dir(mods); out = []
    for d in (mods, at(mods, '../vise/plugins'), at(mods, '../plugins')):
        if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(to)): continue
        for f in SETTINGS:
            a, b = os.path.join(d, f), os.path.join(to, f)
            if os.path.isfile(a) and not os.path.exists(b) and b not in [x[1] for x in out]: out.append((a, b))
    return out


def settings_of_old(game, mods):
    """(from, to) of the player's settings in the old VODKA folder that the one in use does not have yet: they are copied. And that folder's state."""
    to = S.plugin_dir(mods)
    for d, o in S.other_installs(game, mods):
        if S.newer_vodka(d): return [(a, b) for f in SETTINGS for a, b in [(os.path.join(S.plugin_dir(d), f), os.path.join(to, f))] if os.path.isfile(a) and not os.path.exists(b)], o
    return [], {}


def plugin_record(mods, edition):
    """{path inside mods: sha256} of the zip's plugin files in place, so that any later version can update or remove them."""
    return {rel: S.sha256(b) for a, rel, b in shipped(mods, edition) if os.path.isfile(b) and S.sha256(a) == S.sha256(b)}


def has_page(edition): return edition in S.WITH_PAGES              # the wardrobe, salon and tattoo pages of the pause menu


def ini_read(path):
    """(text, encoding) of a settings file; every byte comes back when it is written the same way."""
    b = b''
    if os.path.isfile(path):
        with open(path, 'rb') as f: b = f.read()
    for bom, enc in ((b'\xff\xfe', 'utf-16-le'), (b'\xfe\xff', 'utf-16-be')):
        if b.startswith(bom): return b.decode(enc, 'surrogatepass'), enc
    return b.decode('latin-1'), 'latin-1'


def ini_change(text, section, key, value):
    """(new text, the value that was there or None). value None takes the line out, and the section when nothing is left in it."""
    e = '\r\n' if '\r\n' in text or '\n' not in text else '\n'; lines = text.splitlines(True); here = False; head = None
    for i, l in enumerate(lines):
        t = l.strip().lstrip('\ufeff')
        if t.startswith('['):
            if here: break
            here = t.lower() == f'[{section}]'.lower(); head = i if here else head
        elif here and not t.startswith(';') and t.partition('=')[0].strip().lower() == key.lower() and '=' in t:
            old = t.partition('=')[2].strip(); end = l[len(l.rstrip('\r\n')):]
            if value is not None: lines[i] = l[:l.index('=') + 1] + value + end; return ''.join(lines), old
            del lines[i]
            if i == head + 1 and (i == len(lines) or lines[i].strip().startswith('[')): del lines[head]
            return ''.join(lines), old
    if value is None: return text, None
    if head is not None: lines.insert(head + 1, f'{key}={value}{e}'); lines[head] = lines[head].rstrip('\r\n') + e
    else:
        if lines and not lines[-1].endswith(('\n', '\r')): lines[-1] += e
        lines.append(f'[{section}]{e}{key}={value}{e}')
    return ''.join(lines), None


def ini_write(path, text, enc):
    if not text and os.path.isfile(path): os.remove(path); return
    if not text: return
    new = path + '.new'
    with open(new, 'wb') as f: f.write(text.encode(enc, 'surrogatepass'))
    S.patient(path, lambda: os.replace(new, path))


def ini_now(mods):
    """What stands in the plugin's settings on this PC: a function key -> value or None, for addons.py."""
    text = ini_read(os.path.join(S.plugin_dir(mods), INI))[0]
    return lambda k: ini_change(text, *k.split('.', 1), None)[1]


def settings_on(mods, edition, st):
    """(what the state file has to know to undo it, what to give ini_write or None) of the values this version and the add-ons need in the
    plugin's settings. The state is written first, then the settings. What the version needs is set once: what the player changes afterwards
    stays. An add-on is only written when it differs from what stands there: the option pages started with those values."""
    was = st.get('settings') or {}; path = os.path.join(S.plugin_dir(mods), INI)
    new = {k: v for k, v in SET.get(edition, {}).items() if '.'.join(k) not in was.get('keys', {})}
    new.update({k: v for k, v in A.ini_changes(edition, picks(edition), ini_now(mods)).items() if k not in SET.get(edition, {})})
    if not new: return was, None
    text, enc = ini_read(path); start = text; keys = dict(was.get('keys', {})); there = os.path.isfile(path)
    alone = was.get('ours') and there and S.sha256(path) == was['ours']      # nobody but us changed it since
    for k, v in new.items(): name = '.'.join(k); text, old = ini_change(text, *k, v); keys[name] = [keys[name][0] if name in keys else old, v]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = {**was, 'keys': keys, 'edition': edition}
    if not was: out['before'] = base64.b64encode(start.encode(enc, 'surrogatepass')).decode() if there else None
    if not was or alone: out['ours'] = hashlib.sha256(text.encode(enc, 'surrogatepass')).hexdigest()
    return out, (path, text, enc)


def settings_off(mods, st):
    """Puts the player's settings back. A file nobody touched since gets its old bytes; else only our values change back."""
    was = st.get('settings') or {}; path = os.path.join(S.plugin_dir(mods), INI)
    if not was or not os.path.isfile(path): return
    if was.get('ours') == S.sha256(path):
        if was['before'] is None: os.remove(path)
        else:
            with open(path + '.new', 'wb') as f: f.write(base64.b64decode(was['before']))
            os.replace(path + '.new', path)
        return
    text, enc = ini_read(path)
    for k, (old, ours) in was['keys'].items():
        sec, key = k.split('.', 1)
        if ini_change(text, sec, key, ours)[1] == ours: text = ini_change(text, sec, key, old)[0]
    ini_write(path, text, enc)


def world_files(mods, going):
    """What the plugin of the outfits in the world wrote beside itself; not when a copy of it stays that is not ours."""
    out = []
    for d in dict.fromkeys(os.path.normpath(os.path.abspath(d)) for d in (mods, S.plugin_dir(mods), at(mods, '../vise/plugins'), at(mods, '../plugins'))):
        p = os.path.join(d, S.WORLD_PLUGIN)
        if os.path.isfile(p) and os.path.normcase(p) not in {os.path.normcase(os.path.abspath(x)) for x in going}: continue
        out += [os.path.join(d, f) for f in S.WORLD_WRITES if os.path.isfile(os.path.join(d, f))]
    return out


def drop_empty(mods):
    """The folders of our pictures and fonts, when nothing is left in them."""
    for top in places(mods):
        for d in ('WardrobeStudio/logos', 'WardrobeStudio/icons', 'WardrobeStudio', 'fonts'):
            d = os.path.join(top, d)
            if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)


def show(title, paths, tone='title'):
    """The files of one kind, by folder; a folder with many files of ours (pictures) as one line."""
    if not paths: return
    by = {}
    for p in paths: by.setdefault(os.path.dirname(p), []).append(os.path.basename(p))
    memo.setdefault('shown', []).append((title, {d: sorted(by[d]) for d in sorted(by)}, tone))
    if look.files(*memo['shown'][-1]): return
    say(); say(f'  {title}:', tone)
    for d in sorted(by):
        say(f'    {d}', 'dim')
        if len(by[d]) > 30: say(f'      {len(by[d])} files')
        else:
            for f in sorted(by[d]): say(f'      {f}')


# seconds per step on a middling PC (name: seconds; one that is not named counts as 2): only so that the bar moves evenly
TIMES = {'stores': 12, 'inputs': 12, 'merge': 1, 'shop': 11, 'catalog': 11, 'awards': 4, 'prices': 11, 'text': 4, 'kits': 6, 'salon': 10, 'pause': 1, 'pool': 1,
         'checks': 14, 'pack': 26, 'verify': 10, 'manifest': 2}


# the steps of the build in the player's words, for the window; a step that is not here shows its own title
PLAIN = {'inputs': 'Reading your game files', 'merge': 'Looking at your other mods', 'shop': 'Making the menus', 'catalog': 'Adding the clothes', 'awards': 'Adding the pictures', 'prices': 'Setting the prices', 'text': 'Adding the names',
         'kits': 'Adding the outfits', 'salon': 'Adding hair, make-up and tattoos', 'stores': 'Filling the stores', 'pause': 'Adding it to the pause menu', 'pool': 'Making room for more clothes', 'checks': 'Checking the files', 'pack': 'Packing', 'verify': 'Checking them once more', 'manifest': 'Finishing'}


# What the window says while a step runs, one after the other. Each line belongs to what the step does.
SHOP_TALK = {'inputs': ['Taking your measurements', 'Unrolling the fabric', 'Checking the size labels'],
             'merge': ['Looking at what already hangs in your closet', 'Making room next to your other mods'],
             'shop': ['Putting up the signs', 'Labeling the shelves', 'Sorting the new collection'],
             'catalog': ['Cutting the patterns', 'Stitching your clothes', 'Sewing on the buttons'],
             'awards': ['Taking the catalog photos', 'Unlocking the display cases'],
             'prices': ['Writing the price tags', 'Tying on the price tags'],
             'text': ['Embroidering the names', 'Printing the labels'],
             'kits': ['Matching tops and bottoms', 'Dressing the mannequins'],
             'salon': ['Warming up the curling iron', 'Mixing the hair colors', 'Laying out the tattoo designs'],
             'stores': ['Opening the store in Decor District', 'Rolling in the racks', 'Hanging up the hats', 'Lining up the boots', 'Polishing the belt buckles', 'Painting the walls', 'Hanging the lights',
                        'Steaming out the wrinkles', 'Folding the shirts', 'Setting up the Changing Room', 'Locking the watches in the vault', 'Backing the Paragon into the bay', 'Lifting the Sanchez onto the lift',
                        'Turning on the air conditioning', 'Mopping the floor', 'Showing the cashier the ropes', 'Asking the alligator to wait outside'],
             'pause': ['Hanging up the open sign'], 'pool': ['Adding more hangers', 'Making your closet bigger'],
             'checks': ['Looking for loose threads', 'Checking every seam', 'One last fitting'],
             'pack': ['Folding your clothes', 'Wrapping them in tissue paper', 'Taping up the boxes'],
             'verify': ['Counting the boxes', 'Checking the packing list'], 'manifest': ['Printing the shipping label']}
OWN_STORE = ('Opening the store in Decor District', 'Painting the walls', 'Hanging the lights', 'Setting up the Changing Room', 'Locking the watches in the vault', 'Turning on the air conditioning', 'Mopping the floor',
             'Showing the cashier the ropes', 'Asking the alligator to wait outside')      # only with our own store
SHIPPING = ['Shipping your order', 'Handing the parcel to the courier', 'Out for delivery in Leonida', 'Hanging everything in your closet']


def progress(bar, edition):
    """What the build writes, for the window: only the step titles reach it, the rest is in the log."""
    def line(t):
        if not t.startswith('== '): return
        i, title = t[3:].split('. ', 1)
        if not look.styled: say(f'  Step {i} of {len(S.all_steps(edition))}: {title}')
        title = re.sub(r'\s*\([^)]*\)', '', title); ids = [s[0] for s in S.all_steps(edition)]
        talk = SHOP_TALK.get(ids[int(i) - 1], []) if int(i) <= len(ids) else []
        if 'new_store' in S.LEAVE_OUT: talk = [x for x in talk if x not in OWN_STORE]
        if {'new_store', 'store_cars'} & set(S.LEAVE_OUT): talk = [x for x in talk if 'Paragon' not in x and 'Sanchez' not in x]
        if look.win and int(i) <= len(ids): title = PLAIN.get(ids[int(i) - 1], title)
        bar.step(int(i), title[0].upper() + title[1:], talk)
    return line


def installed_edition(d):
    """The version an earlier setup put into this mods folder; None when there is none."""
    try:
        st = S.read_state(d) or {}
    except S.Fail: return None
    return st.get('edition', S.EDITION) if st.get('installed') and not st.get('left') else None


def choose_edition(versions):
    """(the version to install, the installed one the player was told about). Asked only when the download holds more than one."""
    if len(versions) < 2: return versions[0]['id'], None
    stage(stages[0], 'the version')
    ids = [v['id'] for v in versions]
    now = {installed_edition(d) for _, d in S.mods_candidates() if not (retired(d) and installed_edition(S.newer_vodka(d)))} - {None}
    now = now.pop() if len(now) == 1 else None
    i = look.ask('Which version do you want?', [(v['name'] + ('  (installed now)' if v['id'] == now else ''), v['about']) for v in versions],
                 at=ids.index(now) if now in ids else 0, notes=['Run Install.bat again later to switch.'])
    return ids[i], now


def settle_edition(mods, versions, edition, told):
    """The mods folder is known now. When it has another version than the one chosen and the player was not told so, ask."""
    names = {v['id']: v['name'] for v in versions}; now = installed_edition(mods); name = lambda i: names.get(i) or S.edition_name(i)
    if now in (None, edition, told): return edition
    if now not in names:
        say(f'\n{name(now)} is installed in this mods folder. This download only has {" and ".join(names.values())}.')
        accept(f'Replace it with {name(edition)}?')
        return edition
    return [now, edition][look.ask(f'{name(now)} is installed in this mods folder.', [(f'Update {name(now)}', []), (f'Switch to {name(edition)}', [])])]


def done(t):
    look.page(done=True)
    if look.win:
        say(t)
        for x in memo.pop('shown', []): look.files(*x)
    elif look.styled: say('Done.', 'good'); say(t)
    else: say(f'\nDONE. {t}')


def clear(folder):
    """Deletes our temporary folder. A file can still be held for a moment (a program that just ended, a virus scanner): tried for some seconds."""
    for _ in range(20):
        shutil.rmtree(folder, ignore_errors=True)
        if not os.path.exists(folder): return
        time.sleep(0.5)


# ------------------------------------------------------------------------------------------------ is a new build needed at all?
_sums = {}


def sha(path):
    """S.sha256, worked out again only when the file changed."""
    st = os.stat(path); k = (os.path.normcase(path), st.st_size, st.st_mtime_ns)
    if k not in _sums: _sums[k] = S.sha256(path)
    return _sums[k]


def build_key(game, mods, edition, leave):
    """What a build is made from, as one checksum: this setup, the version, the parts that are left out, the game's archives, and every file of
    another mod or of the launcher the build could look at. Rather one file too many: then it is built again, that is all."""
    h = hashlib.sha256(); add = lambda *x: h.update((repr(x) + '\n').encode('utf-8', 'surrogatepass')); add(S.SETUP_VERSION, edition, sorted(leave))
    for r, ds, fs in os.walk(HERE):
        ds[:] = sorted(d for d in ds if d not in ('__pycache__', 'python', 'window', 'pictures') or r != HERE and d != '__pycache__')
        for f in sorted(fs):
            if f not in ('look.py', 'window.py', 'words.py', 'easy.py', 'addons.py', 'addons.json'): add(os.path.relpath(os.path.join(r, f), HERE), sha(os.path.join(r, f)))

    def note(top, keep, deep=True):
        for r, ds, fs in os.walk(top):
            ds[:] = sorted(d for d in ds if deep and d.lower() not in NOT_MODS_DIRS and d not in ('wardrobe000', S.BACKUPS, '_built', '_window'))
            for f in sorted(fs):
                p = os.path.join(r, f)
                if f.lower().endswith(keep) and os.path.normcase(p) not in ours:
                    try: s = os.stat(p)
                    except OSError: continue
                    add(os.path.relpath(p, top), s.st_size, s.st_mtime_ns)
    st = S.read_state(mods) or {}
    ours = {os.path.normcase(os.path.normpath(p)) for p in [S.lab_path(game, mods, l) for l in st.get('installed', {})] + [at(mods, r) for r in st.get('plugin', {})] + [b for _, _, b in shipped(mods, edition)] + loaded_files(mods)}
    note(game, ('.rpf', '.exe', '.xml'), False); note(os.path.join(game, 'pack'), ('.rpf', '.xml', '.zmt'))
    root, mine = S.layer_root(mods), ('.asi', '.dll', '.exe', '.rpf', '.xml', '.zmt', '.meta', 'vise-bundle.json', 'build.txt')
    note(root, mine, False)
    for d in dict.fromkeys(os.path.normcase(os.path.abspath(d)) for d in (mods, *places(mods), os.path.join(root, 'bin'))):
        if os.path.isdir(d): note(d, mine)
    return h.hexdigest()


def build_there(game, mods, edition, key=None):
    """True when the files in place are what a build would make now: then only the settings and the plugin's own files have to change."""
    try:
        st = S.read_state(mods) or {}
        if not st.get('build_key') or st.get('unfinished') or st.get('left') or st.get('edition') != edition or not S.same(st.get('game', ''), game): return False
        for lab, want in st['installed'].items():
            p = S.lab_path(game, mods, lab)
            if not os.path.isfile(p) or sha(p) != want: return False
        return st['build_key'] == (key or build_key(game, mods, edition, A.leave_out(edition, picks(edition))))
    except (S.Fail, OSError, KeyError, ValueError): return False


# --------------------------------------------------------------------------------------- everything that could stop it, looked at beforehand
def free_memory():
    """GB of memory that programs can still get, None when Windows does not say."""
    class Mem(ctypes.Structure): _fields_ = [('len', ctypes.c_uint32), ('load', ctypes.c_uint32)] + [(x, ctypes.c_uint64) for x in ('total', 'free', 'tp', 'fp', 'tv', 'fv', 'x')]
    try:
        m = Mem(); m.len = ctypes.sizeof(m)
        return min(m.free, m.fp) / 1e9 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
    except (AttributeError, OSError): return None


_whole = None


def damaged():
    """The files of the download that are missing or not as they were packed. Looked at once, and again as long as some are bad."""
    global _whole
    if _whole == []: return []
    bad = []
    try:
        with open(os.path.join(ROOT, 'SHA256SUMS.txt'), encoding='utf-8') as f: lines = f.read().splitlines()
    except OSError: lines = []
    for l in lines:
        want, _, name = l.partition(' *')
        try: same = sha(os.path.join(ROOT, *name.split('/'))) == want.lower()
        except OSError: same = False
        if not same: bad.append(name)
    _whole = bad
    return bad


def checks(game, mods, edition, dry=False):
    """[{'state': ok | info | warn | stop, 'text', 'help'}]. stop: the install would not work now."""
    out = []; ok = lambda t: out.append({'state': 'ok', 'text': t, 'help': ''}); bad = lambda s, t, h='': out.append({'state': s, 'text': t, 'help': h})
    big = lambda t: t[:1].upper() + t[1:]
    d = damaged()
    if d: bad('stop', f'{len(d)} {"file" if len(d) == 1 else "files"} of this download {"is" if len(d) == 1 else "are"} damaged or missing, for example {d[0]}.',
              'Unzip the download again into a new folder and run Install.bat there. If it happens again, look in the history of your antivirus.')
    else: ok('The download is complete.')
    runs = S.game_running()
    if runs and dry: bad('info', 'The game is running. That is fine for a test run, it only takes longer.')
    elif runs: bad('stop', 'The game is running.', 'Close the game and its launcher.')
    else: ok('The game is closed.')
    if has_loader(mods): ok(f'The mod loader is there. The mod goes into {mods}')
    else: bad('stop', 'There is no mod loader for this program any more.', f'Install VISE {S.vise_best(mods)} ({S.vise_page(mods)})' + (' again.' if S.cnf(mods) else ' or ViceHook again.'))
    try:
        fits = S.pe_timestamp(os.path.join(game, S.EXE)) == S.supported()['pe_timestamp']
        if fits: ok('Your version of the game fits.')
        else: bad('stop', f'Your game is another version than {S.supported()["build"]}, the one this mod was made for.', 'If your game was updated, wait for an update of the mod. If it is older, update it first.')
    except (OSError, ValueError, KeyError) as e: bad('stop', f'The game file {S.EXE} cannot be read.', S.log.redact(str(e)))
    lies = S.game_of(mods)
    if lies and not S.same(lies, game): bad('warn', f'Your program lies in another game folder than the one chosen here: {lies}', f'Part of the mod would go into {game}, where your program may not read it. If that is not the game you play, choose the other folder.')
    there = build_there(game, mods, edition)
    free = shutil.disk_usage(ROOT).free / 1e9
    if there or free >= NEED_GB: ok('There is enough space.')
    else: bad('stop', f'This drive has {free:.1f} GB free, and {NEED_GB} GB are needed for a while.', 'Make some space, or move the folder of the installer to another drive.')
    if not dry:
        try: can_write(*[x for x in dict.fromkeys((mods, os.path.join(game, 'pack'), S.plugin_dir(mods))) if os.path.isdir(x)]); ok('The folders can be written to.')
        except S.Fail as e: bad('stop', 'Windows does not let the installer write to one of the folders.', big(str(e)) + '.')
    m = free_memory()
    if m is not None and m < 3 and not there: bad('warn', f'Only {m:.1f} GB of memory is free.', 'Closing the browser and other programs makes it faster. It also works like this, one thing at a time.')
    elif m is not None: ok('There is enough memory.')
    try: st = S.read_state(mods) or {}
    except S.Fail as e: st = {}; bad('stop', big(str(e)) + '.', e.advice)
    was = installed_edition(mods)
    if st.get('unfinished'): bad('info', 'The last run was stopped halfway. This one finishes it.')
    if was not in (None, edition): bad('info', f'This switches from {S.edition_name(was)} to {S.edition_name(edition)}.')
    if S.native_mods_off(mods): bad('warn', 'Native mods is switched off in VODKA, so the added clothes would not show.', 'Turn it on in the VODKA launcher, on the Mods page, before you play.')
    return out


def report(_=None):
    """Report.txt beside Install.bat: what helps us to help. It names no user folder. The window shows the text that comes back."""
    out = [f'{S.SETUP_VERSION}   {datetime.datetime.now():%Y-%m-%d %H:%M}', f'Windows {platform.version()}   {os.cpu_count()} processor threads   {free_memory() or 0:.1f} GB memory free',
           f'chosen: {memo.get("edition")}   ' + ', '.join(f'{k}={v}' for k, v in sorted(picks(memo.get('edition') or S.EDITION).items()))]
    game, mods = memo.get('game'), memo.get('mods')
    if game and mods:
        out += ['', 'CHECKS'] + [f'  {c["state"]:4} {c["text"]} {c["help"]}' for c in checks(game, mods, memo.get('edition') or S.EDITION, True)]
        out += ['', 'PLUGINS AND ARCHIVES'] + [f'  {tag(mods, os.path.join(r, f))}  {os.path.getsize(os.path.join(r, f))}' for d in places(mods) for r, ds, fs in os.walk(d) if S.BACKUPS not in r for f in sorted(fs) if f.lower().endswith(('.asi', '.dll', '.rpf'))]
        try: st = S.read_state(mods) or {}; out += ['', 'STATE  ' + ', '.join(f'{k}={st.get(k)}' for k in ('setup', 'edition', 'time', 'unfinished')) + f', files={len(st.get("installed", {}))}']
        except S.Fail as e: out += ['', f'STATE  {e}']
    try:
        with open(os.path.join(ROOT, 'Install.log'), encoding='utf-8', errors='replace') as f: out += ['', 'INSTALL.LOG'] + f.read().splitlines()[-500:]
    except OSError: pass
    text = S.log.redact('\n'.join(out))
    for v in ('USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        if os.environ.get(v): text = re.sub(re.escape(os.environ[v]), '<user>', text, flags=re.I)
    p = os.path.join(ROOT, 'Report.txt')
    with open(p, 'w', encoding='utf-8') as f: f.write(text + '\n')
    if not os.environ.get('WS_WINDOW_FILE'):
        try: subprocess.Popen(['explorer', '/select,', p])
        except OSError: pass
    return {'text': 'Saved as Report.txt, beside Install.bat. Send us that file.'}


# --------------------------------------------------------------------------------------------------------------------- what to install, and where
def choices_read():
    try:
        with open(CHOICES, encoding='utf-8') as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}


def choices_write():
    """Only for the next run on this PC; nothing depends on it."""
    try:
        with open(CHOICES, 'w', encoding='utf-8') as f: json.dump({k: memo[k] for k in ('edition', 'mods', 'game', 'picks', 'answers') if k in memo}, f, indent=1)
    except OSError as e: S.log(f'  the choices could not be kept: {e.strerror}')


def start_picks(mods, versions):
    """The add-ons as they are on this PC, for every version; and those that are new since the last install."""
    try: st = S.read_state(mods) or {}
    except S.Fail: st = {}
    kept = st.get('addons') or {}; now = ini_now(mods); out = {v['id']: A.current(v['id'], now, kept) for v in versions}
    fresh = sorted({k for v in versions for k in A.usual(v['id'])} - set(st['addons_known'])) if st.get('addons_known') else []
    return out, fresh


def log_choices(edition):
    S.log('  add-ons: ' + (', '.join(f'{k}={v}' for k, v in sorted(picks(edition).items())) or 'none in this download'))


def plan_window(versions):
    """(mods folder, game folder, version) from the window. The add-ons go into memo."""
    if not memo.get('started'):
        there = [(S.edition_name(e), d) for d in dict.fromkeys(os.path.abspath(d) for _, d in S.mods_candidates()) for e in [installed_edition(d)] if e and not retired(d)]
        look.page(None, '')
        say('New clothes, hair and tattoos for Jason and Lucia.' if not there else 'Installed now: ' + ', '.join(dict.fromkeys(n for n, _ in there)) + '.', None if not there else 'title')
        for t in () if there else ('Your game is not changed until you press Install', 'Works offline', 'You can remove it at any time'): say(t, 'point')
        todo = [('Change or update' if there else 'Start', 'start', '')] + ([('Install again', 'same', 'Uses the choices you have now.')] if there else []) + [('Try it without installing', 'dry', 'Checks that the mod works on your PC. Your game is not changed.')] + ([('Uninstall', 'uninstall', 'Removes the mod and puts your original files back.')] if there else [])
        a = todo[look.cover([(n, l) for n, _, l in todo])][1] if look.win else 'start'
        if a == 'uninstall': raise Uninstall
        memo.update(started=True, dry=a == 'dry', same=a == 'same')
        if not look.win: return None
    if not memo.get('mods'):
        look.steps(); look.page(None, 'Your game')
        memo['mods'] = mods_folder(); memo.pop('picks', None)
    mods = memo['mods']
    if not memo.get('game'): memo['game'] = game_folder(mods)
    if memo.get('go'): return mods, memo['game'], memo['edition']                       # tried again: everything was answered
    ids = [v['id'] for v in versions]; was = installed_edition(mods)
    if not memo.get('picks'):
        memo['picks'], memo['fresh'] = start_picks(mods, versions)
        if memo.get('edition') not in ids or not memo.get('chosen'): memo['edition'] = was if was in ids else ids[0]
    start = 'check' if memo.pop('same', False) or memo.pop('back', False) else 'first'

    def live(d):
        e = d.get('edition') if d.get('edition') in ids else ids[0]; memo['picks'][e] = A.clean(e, d.get('picks') or {})
        cs = checks(memo['game'], mods, e, memo['dry']); there = build_there(memo['game'], mods, e) and not memo['dry']
        return {'checks': cs, 'picks': A.told(e, memo['picks'][e]), 'button': 'Start the test' if memo['dry'] else 'Save changes' if there else 'Install',
                'quick': there, 'takes': 'Takes a few seconds.' if there else 'Our store is made on your PC, so this takes 7 to 20 minutes.' if memo['picks'][e].get('newstore') else 'Takes one to three minutes, longer on a slow PC.'}
    while True:
        words = lambda g: {**{k: g[k] for k in ('id', 'title', 'pick')}, 'options': [{k: o[k] for k in ('id', 'name', 'line', 'more', 'with', 'without', 'note', 'needs', 'tag') if k in o} for o in g['options']]}
        a = look.wizard({'versions': [{**{k: v[k] for k in ('id', 'name', 'about')}, **A.data().get('versions', {}).get(v['id'], {})} for v in versions], 'usual': {i: A.usual(i) for i in ids}, 'dry': memo['dry'], 'edition': memo['edition'], 'installed': was, 'picks': memo['picks'], 'fresh': memo.get('fresh', []),
                         'pages': {i: [{'step': n, 'groups': [words(g) for g in gs]} for n, gs in A.pages(i)] for i in ids}, 'start': start, 'show': bool(memo.get('show')),
                         'where': [{'id': 'mods', 'name': 'Program', 'value': S.layer_of(mods) or S.chosen_program or 'Another program', 'path': S.layer_root(mods)},
                                   {'id': 'game', 'name': 'Game', 'value': os.path.basename(memo['game']) or memo['game'], 'path': memo['game']}]}, {'check': live})
        if a is None: return None                                                       # no window any more: the console asks
        if not isinstance(a, dict): continue
        if a.get('edition') in ids: memo['edition'] = a['edition']; memo['chosen'] = True
        for e, p in (a.get('picks') or {}).items():
            if e in ids and isinstance(p, dict): memo['picks'][e] = A.clean(e, p)
        memo['show'] = bool(a.get('show')); start = 'check'
        if a.get('do') == 'mods':
            old = {k: memo.pop(k) for k in ('mods', 'game') if k in memo}; memo['back'] = True
            try: return plan_window(versions)
            finally:
                if 'mods' not in memo: memo.update(old)                                 # it could not be used: the old one stays
                memo.pop('back', None)
        if a.get('do') == 'game':
            d = pick('Choose your GTA VI game folder', ready=True)
            if d and os.path.isfile(os.path.join(d, S.EXE)): memo['game'] = os.path.abspath(d)
            elif d: look._asked('wait', f'This folder has no {S.EXE}.', [('Go back', [])])
            continue
        if a.get('do') == 'go': return mods, memo['game'], memo['edition']


def ask_addons(mods, edition, versions):
    """The add-ons in the console: all at once, or one after the other."""
    memo['picks'], fresh = start_picks(mods, versions)
    gs = A.groups(edition)
    if not gs: return
    stage('Add-ons', 'your add-ons')
    p = memo['picks'][edition]; now = installed_edition(mods) == edition; told = A.told(edition, p)
    if look.ask('Which add-ons do you want?', [('As they are now' if now else 'The usual ones', [f'{k}: {v}' for k, v in told] or ['All of them are explained when you choose them yourself.']),
                                               ('Choose them myself', [f'New: {", ".join(o["name"] for g in gs for o in g["options"] if o["id"] in fresh)}'] if fresh else [])], at=0) == 0: return
    for g in gs:
        if g['pick'] == 'one':
            ids = [o['id'] for o in g['options']] + ([A.OWN] if p[g['id']] == A.OWN else [])
            p[g['id']] = ids[look.ask(g['title'], [(o['name'], [o['line']]) for o in g['options']] + ([('As you set it yourself', [])] if len(ids) > len(g['options']) else []), at=ids.index(p[g['id']]))]
            continue
        n = len(g['options'])
        while n is not None:
            n = look.ask(g['title'], [(f'[{"x" if p[o["id"]] else " "}] {o["name"]}', [o['line']]) for o in g['options']] + [('Done', [])], at=n, hint='Up / Down, then Enter to switch one on or off. "Done" goes on.')
            if n == len(g['options']): break
            o = g['options'][n]; p[o['id']] = not p[o['id']]
            miss = [x['name'] for x in g['options'] if x['id'] in o.get('needs', []) and not p[x['id']]]
            if p[o['id']] and miss: p[o['id']] = False; say(f'  That one needs "{miss[0]}".')
            memo['picks'][edition] = p = A.clean(edition, p)


def plan_console(versions):
    """The same from the console."""
    names = (['Choose'] if len(versions) > 1 else []) + ['Folders'] + (['Add-ons'] if any(A.groups(v['id']) for v in versions) else []) + ['Build', 'Install']
    stages[:] = names; look.steps(*stages); look.page()
    say(f'Installs Leonida Outfitters in {len(stages)} stages. Each stage tells you what it will do and waits for your yes.')
    for i, n in enumerate(names, 1): say(f'  {i}. ' + {'Choose': 'Choose the version you want.                     Changes nothing.', 'Folders': 'Find your mods folder and your game folder.      Changes nothing.',
        'Add-ons': 'Choose your add-ons.                             Changes nothing.', 'Build': 'Build the new files from your copy of the game.  Writes only inside this folder.',
        'Install': 'Put the files in place.                          Shows the list of files first.'}[n])
    say('It does not go online, and Uninstall.bat undoes it. The code is readable: setup\\easy.py and setup\\setup.py.\n')
    accept('Start?', known=True)
    closed()
    if auto:
        d = choices_read(); e = d.get('edition')
        if e not in [v['id'] for v in versions] or not os.path.isdir(d.get('mods') or '') or not os.path.isfile(os.path.join(d.get('game') or '', S.EXE)):
            raise S.Fail(f'{os.path.basename(CHOICES)} is missing, or its folders are not there any more. Run Install.bat once without --auto')
        if not has_loader(d['mods']): raise S.Fail('there is no mod loader in the mods folder')
        memo.update(answers=d.get('answers') or {}, mods=d['mods'], game=d['game'], edition=e, picks={e: A.clean(e, (d.get('picks') or {}).get(e) or {})})
        return d['mods'], d['game'], e
    edition, told = choose_edition(versions)
    stage('Folders', 'your folders')
    mods = mods_folder()
    edition = settle_edition(mods, versions, edition, told)
    game = game_folder(mods)
    ask_addons(mods, edition, versions)
    memo.update(mods=mods, game=game, edition=edition)
    return mods, game, edition


def install():
    global begun
    versions = S.editions(); where = None
    if look.win: where = plan_window(versions)
    windowed = where is not None and bool(look.win)
    mods, game, edition = where or plan_console(versions)
    if edition in S.WITH_STORES:
        for o in {os.path.normcase(os.path.normpath(os.path.abspath(d))): d for d in (mods, at(mods, '../plugins'), at(mods, '../vise/plugins'))}.values():
            twice = os.path.join(o, S.WORLD_PLUGIN)
            if not S.same(o, S.plugin_dir(mods)) and os.path.isfile(twice) and not recorded(mods, twice):
                raise S.Fail(f'{S.WORLD_PLUGIN} is also in another folder that is loaded, so it would load twice. Delete this file, then run this again:\n  {twice}')
    memo['go'] = windowed; dry = windowed and memo.get('dry')
    choices_write()
    built = os.path.join(ROOT, '_built')
    S.setup_subst(game=game, mods=mods, out=built, work=os.path.join(built, '_work'))
    S.log(f'{S.SETUP_VERSION}: easy install' + (f' of {edition}' if len(versions) > 1 else '') + (' (window)' if windowed else '') + (', test run' if dry else '') + (', second try, one thing at a time' if S.GENTLE else ''))
    log_choices(edition)
    if windowed:
        stages[:] = [*(['Version'] if len(versions) > 1 else []), *[n for n, _ in A.pages(edition)], 'Check', 'Build', 'Install']
        look.steps(*(['Version'] if len(versions) > 1 else []), *(['Add-ons'] if A.pages(edition) else []), 'Install')
    S.LEAVE_OUT = A.leave_out(edition, picks(edition))
    if not dry and build_there(game, mods, edition): return change(game, mods, edition, versions)

    if windowed:
        look.page('Build', 'Building your clothes files')
        say('They are made from your own copy of the game. Your game and mods folders are not touched yet.')
        say('If another mod changed the same files, you are asked here.' if not S.GENTLE else 'Second try, one thing at a time. That takes longer and needs less memory.')
    else:
        stage('Build', 'build the files')
        if look.styled: say(f'  Mods:    {mods}\n  Game:    {game}')
        say('  Reads:   your game files (it does not change them) and checks that your game version is supported.')
        say(f'  Writes:  a temporary folder, {built}')
        say(f'  Takes:   {"7 to 20 minutes, because our store is made on your PC," if picks(edition).get("newstore") else "one to three minutes (longer on a slow PC)"} and up to {NEED_GB + S.STORE_GB if picks(edition).get("newstore") else NEED_GB} GB of space. The folder is deleted again at the end.')
        say(f'  Merges:  if another mod changed the same game files, you are asked first. This takes up to {MERGE_GB} GB of space.')
        accept('Build now?', known=True)
    clear(built)
    free = shutil.disk_usage(ROOT).free / 1e9
    if free < NEED_GB: raise S.Fail(f'not enough free disk space here: {free:.1f} GB free, {NEED_GB} GB needed')
    try:
        os.makedirs(built)
        all_ = S.all_steps(edition)
        if look.styled and not look.win: look.page('Build', 'Building from your own game files'); say('Ctrl+C stops it. Your game and mods folders are not touched yet.\n', 'dim')
        with look.Bar([TIMES.get(x[0], 2) for x in all_] + [1]) as bar:
            S.log.echo = progress(bar, edition)
            S.merge.ASK, S.merge.ASK_YES = (lambda q: bar.ask(lambda: look.aside('Two mods change the same part', lambda: ask_conflict(q)))), (lambda q: bar.ask(lambda: look.aside('Another mod changes the same file', lambda: ask_merge(q))))
            S.build(game, built, os.path.join(built, '_work'), False, mods, edition=edition)
            bar.step(len(all_) + 1, 'Menu icons')
            made = {} if not has_page(edition) else icons.make(game, os.path.join(built, '_work'), os.path.join(built, '_icons'))
        S.log.echo = lambda t: None

        if windowed: look.page('Put in place', 'These files are put in place')
        else: stage('Install', 'put the files in place')
        st = S.read_state(mods) or {}
        plan = S.targets(game, mods, built); ours = S.ours_now(game, mods, plan, st); plug = plugin_plan(mods, edition) + icon_plan(mods, made); old_plug = plugin_old(mods, st, edition); left = settings_left(mods)
        old_vodka = next((d for d, _ in S.other_installs(game, mods) if retired(d)), None)      # its files in the game folder become ours here
        if old_vodka: ours = {**{l: h for l, h in S.read_state(old_vodka)['installed'].items() if l.startswith('<game>/')}, **ours}
        carried, old_state = settings_of_old(game, mods); carried = [x for x in carried if x[1] not in [b for _, b in left]]
        there = [(t, lab) for _, t, lab in plan if os.path.exists(t)]
        labs = {lab for _, _, lab in plan}
        gone = [os.path.normpath(S.lab_path(game, mods, l)) for l in ours if l not in labs]
        with open(os.path.join(built, 'manifest.json')) as f: man = S.json.load(f)
        known = S.merge.check_install(game, mods, man, False)
        merged = [t for t, lab in there if lab in known]
        foreign = [t for t, lab in there if t not in merged and (lab not in ours or S.sha256(t) != ours[lab])]
        was = installed_edition(mods)
        if st.get('unfinished'): say('  The last run was stopped halfway. This one finishes it.')
        if was not in (None, edition): say(f'  Switches from {S.edition_name(was)} to {S.edition_name(edition)}.')
        show('New files', [t for _, t, _ in plan if not os.path.exists(t)] + [b for _, b, _, old in plug if not old])
        show('Files of an earlier Leonida Outfitters, updated', [t for t, _ in there if t not in foreign + merged] + [b for _, b, _, old in plug if old])
        show('Files of an earlier Leonida Outfitters that this version no longer has, removed (or the file they replaced put back)', gone + old_plug)
        show(f'Your settings, moved to {S.plugin_dir(mods)}', [a for a, _ in left])
        show('Your settings, copied from the other VODKA folder', [a for a, _ in carried])
        extra = S.vise_copy(mods)
        show(f'Extra copy of VISE\'s file, renamed to {LOADER}{OFF} so that it does not load', [extra] if extra else [])
        if SET.get(edition) and not st.get('settings'): show('Settings of the plugin: nothing is given for free (put back when you switch or uninstall)', [os.path.join(S.plugin_dir(mods), INI)])
        elif A.ini_changes(edition, picks(edition), ini_now(mods)): show('Settings of the plugin, for your add-ons', [os.path.join(S.plugin_dir(mods), INI)])
        show('Files of ANOTHER MOD, backed up and then replaced by one with its changes and ours', merged)
        for n, a in S.merge.CHOSEN.items():
            say(f'    You chose the version of {"the other mod" if a == "theirs" else "Leonida Outfitters"} for {S.merge.TITLES[n]}.')
        show('Files of ANOTHER MOD or an install by hand, backed up and then replaced', foreign, 'warn')
        if foreign: say('    Until you run Uninstall.bat, whatever put those files there may not work.')
        if not dry: say(f'\n  Also written: {S.STATE} (what was installed) and the backups, both in your mods folder.')
        if dry:
            memo['dry'] = False; say('Everything worked, and your game and mods folders were not touched. These files would be put in place:', 'title')
            if look.ask('The test run is done', [('Put them in place now', []), ('Stop here, it was only a test', [])], at=1) == 1:
                done('The test run is done and nothing was put in place. The files it made are deleted again.'); memo['result'] = 'Test finished'; S.log('TEST RUN DONE: nothing put in place'); return
        elif not windowed or memo.get('show') or foreign: accept('Put these files in place?', known=not foreign, go='Put in place')      # another mod's files: never without a word
        closed()
        os.makedirs(mods, exist_ok=True)        # VISE runs without a mods folder; the pack's own files need one
        to = S.plugin_dir(mods)
        row = S.vise_rows_dir(mods)
        row_dir = at(mods, row) if row else None
        # On a fresh VISE folder the plugins folder is not there yet: our install makes it, so the write check for it
        # runs in its nearest folder that does exist (the parent), not in the folder about to be made.
        can_write(mods, os.path.join(game, 'pack'), to if os.path.isdir(to) else os.path.dirname(to),
                  *([row_dir if os.path.isdir(row_dir) else os.path.dirname(row_dir)] if row_dir else []))
        if windowed: look.page('Put in place', 'Putting the files in place'); look.talk(SHIPPING)
        say('\nPutting the files in place. Do not close this window.')
        with look.no_stop():
            begun = True
            old = st.get('plugin', {}); now = {**old, **plugin_record(mods, edition), **{rel: S.sha256(a) for a, _, rel, _ in plug}}
            before = {rel: sorted(plugin_hashes(st, rel) - {now[rel]}) for rel in old}
            if old_vodka: S.adopt(game, mods, old_vodka)
            S.install(game, mods, built, bool(foreign), plugin={'plugin': now, 'plugin_before': {r: h for r, h in before.items() if h}})
            if extra: S.patient(extra, lambda: os.replace(extra, extra + OFF)); S.log(f'{LOADER} in mods was a copy of VISE\'s file: renamed to {LOADER}{OFF}')
            for a, b, _, _ in plug:
                os.makedirs(os.path.dirname(b), exist_ok=True); S.put(a, b)
            for b in old_plug: S.drop(b); S.log(f'  plugin file of the earlier version removed: {tag(mods, b)}')
            for a, b in left: shutil.move(a, b)
            for a, b in carried: os.makedirs(os.path.dirname(b), exist_ok=True); S.put(a, b)
            if any(os.path.basename(b) == INI for _, b in carried): settings_off(mods, old_state)      # without what a version had set there
            if old_plug: drop_empty(mods)
            new = S.read_state(mods); new['plugin'] = {**plugin_record(mods, edition), **(icon_record(mods, made, st) if has_page(edition) else {})}
            if st.get('settings') and (st['settings'].get('edition', was) != edition or st.get('unfinished')): settings_off(mods, st); del st['settings']
            new['settings'], ini = settings_on(mods, edition, st); st = new
            if not st['settings']: del st['settings']
            remember(st, edition, None)
            S.write_state(mods, st)
            if ini: ini_write(*ini)
            for k in ('unfinished', 'plugin_before'): st.pop(k, None)
            S.write_state(mods, st)
            begun = False
        st['build_key'] = build_key(game, mods, edition, S.LEAVE_OUT); S.write_state(mods, st)      # after the install: the files that are ours now do not count
        S.log(f'plugin files copied: {len(plug)}, old ones removed: {len(old_plug)}, settings files moved along: {len(left)}')
    finally:
        S.log.echo = say
        look.busy('Cleaning up')
        clear(built)
    finished(game, mods, edition, st, man)


def remember(st, edition, key):
    """The add-ons, and what the build was made from, in the state file: the next run starts with them and knows if it has to build at all."""
    if A.groups(edition): st.update(addons=picks(edition), addons_known=sorted(set(st.get('addons_known', [])) | {k for e in S.EDITIONS for k in A.usual(e)}))
    st['build_key'] = key


def change(game, mods, edition, versions):
    """The clothes files can stay: only the plugin's own files and its settings follow the add-ons. Takes a second."""
    global begun
    st = S.read_state(mods); plug = plugin_plan(mods, edition); old = plugin_old(mods, st, edition)
    icon = {rel for rel in st.get('plugin', {}) if rel in icons.rels(mods)}
    new, ini = settings_on(mods, edition, st)
    if look.win: look.page('Put in place', 'Changing your add-ons')
    else: stage('Install', 'change your add-ons'); say('  The clothes files can stay as they are.')
    show('New files', [b for _, b, _, was in plug if not was]); show('Files that are updated', [b for _, b, _, was in plug if was]); show('Files that go away', old)
    show('Settings of the plugin, for your add-ons', [ini[0]] if ini else [])
    if not look.win or memo.get('show'): accept('Change this now?', known=True, go='Change')
    closed()
    to = S.plugin_dir(mods); can_write(mods, to if os.path.isdir(to) else os.path.dirname(to))
    with look.no_stop():
        begun = True
        now = {**st.get('plugin', {}), **{rel: S.sha256(a) for a, _, rel, _ in plug}}
        S.write_state(mods, {**st, 'plugin': now, 'plugin_before': {r: h for r, h in ((r, sorted(plugin_hashes(st, r) - {now[r]})) for r in st.get('plugin', {})) if h}, 'unfinished': 'install'})
        for a, b, _, _ in plug: os.makedirs(os.path.dirname(b), exist_ok=True); S.put(a, b)
        for b in old: S.drop(b)
        if old: drop_empty(mods)
        st['plugin'] = {**plugin_record(mods, edition), **{r: h for r, h in st.get('plugin', {}).items() if r in icon and os.path.isfile(at(mods, r))}}
        if new: st['settings'] = new
        remember(st, edition, st['build_key'])
        S.write_state(mods, {**st, 'unfinished': 'install'})
        if ini: ini_write(*ini)
        S.write_state(mods, st)
        begun = False
    S.log(f'ADD-ONS CHANGED: {len(plug)} files copied, {len(old)} removed, settings {"written" if ini else "as they were"}; the clothes files stayed')
    done(f'Your add-ons are changed for {S.layer_of(mods) or S.chosen_program or "the program of this mods folder"}. Start the game again to see them.')
    if S.nvidia(mods): switch_on(mods, edition)      # an update can come this way too
    if S.coroq(mods): coroq_on(mods, edition)
    memo['result'] = 'Saved'


def told_after(mods, edition):
    """The end page of the window: what to do now as numbered steps, the rest folded away."""
    prog = S.layer_of(mods) or S.chosen_program or 'the program of this mods folder'
    look.page(done=True); say(f'{S.edition_name(edition)} is ready to play.')
    say(f'Start the game with {prog}.', 'step')
    if not has_page(edition): say('Go to a clothing store. The new clothes hang between the others.', 'step')
    elif S.wardrobe_row: say('Pause the game and choose ' + S.wardrobe_row.split('> ')[-1] + '.', 'step')
    say(f'The mod is installed for {prog} only. If you also start the game with something else, run Install.bat again and choose that.', 'more')
    if S.LEFT_OUT: say(f'Left out: {"; ".join(S.LEFT_OUT)}. Your game has another file there than this version knows, probably after a game update. You cannot see {"it" if len(S.LEFT_OUT) == 1 else "them"} on your character.', 'warn')
    if S.STORE_OFF: say(STORE_WORDS.format(S.STORE_OFF[0]), 'warn')
    elif S.CARS_OFF: say(CARS_WORDS.format(S.CARS_OFF[0]), 'warn')
    if edition in S.WITH_STORES:
        if has_page(edition): say('The same clothes are in the stores and in the pause menu. Both cost in-game money.', 'more')
        if picks(edition).get('world', True): say('Outfits are hidden around the map. If you get stuck, open outfit-places.md in this folder.', 'more')
    say('Keep this folder. To change your add-ons, run Install.bat again. To remove the mod, run Uninstall.bat.', 'more')
    for x in memo.pop('shown', []): look.files(*x)


def finished_console(mods, edition):
    done(f'{S.edition_name(edition)} is installed for {S.layer_of(mods) or S.chosen_program or "the program of this mods folder"}:\n  {S.layer_root(mods)}')
    if S.LEFT_OUT: say(f'Left out: {"; ".join(S.LEFT_OUT)}. Your game has another file there than this version knows, probably after a game update. You cannot see {"it" if len(S.LEFT_OUT) == 1 else "them"} on your character.')
    if has_page(edition):
        para(f'Start the game with that one{" and open " + S.wardrobe_row if S.wardrobe_row else ""}. If you also play with another one, run Install.bat again and',
             'choose it there: the wardrobe works only where it was installed.')
    else: para('Start the game with that one and visit a clothing store: our pieces hang beside the store\'s own.', 'If you also play with another program, run Install.bat again and choose it there.')
    if S.STORE_OFF: say(STORE_WORDS.format(S.STORE_OFF[0]))
    elif S.CARS_OFF: say(CARS_WORDS.format(S.CARS_OFF[0]))
    if edition in S.WITH_STORES:
        world = picks(edition).get('world', True)
        more = [*(['Everything on those pages costs in-game money, and the same pieces hang in the stores.'] if has_page(edition) else []),
                *(['Outfits can be found around Leonida; the file outfit-places.md in this folder says where.'] if world else [])]
        if more: para(*more)
    say('Keep this folder: Uninstall.bat in it removes everything again, and Install.bat changes your add-ons.')
    say('Need help, or want to show your outfit? Join our server: https://fluxer.gg/KaE30ODQ')


def finished(game, mods, edition, st, man):
    choices_write()
    if look.win: told_after(mods, edition)
    else: finished_console(mods, edition)
    for d, o in S.other_installs(game, mods):
        if retired(d): para('\nThe mod is also still in the old VODKA folder. AmericasLauncher does not start that one any more. Uninstall.bat removes it there too.')
        elif any(o['installed'].get(l, h) != h for l, h in st['installed'].items() if l.startswith('<game>/')):
            say(f'\nNote: it is also installed for {program(d, [mods])}, which uses the same clothing files in your game folder. Those are new now: '
                'run Install.bat again and choose that program, with the same version.', 'warn')
    for n in S.pause_notes + S.merge.notes(man) + [x for x in [S.vise_crash(mods)] if x]: say(f'\nNote: {n}', 'warn')
    if S.native_mods_off(mods):
        if look.styled: say('\nIMPORTANT', 'warn')
        para(('' if look.styled else '\nIMPORTANT: ') + 'Native mods is switched off in VODKA, so ' + ('the wardrobe page would be empty' if has_page(edition) else 'the stores would not have our pieces') + '. Open the VODKA launcher, go to',
             'the Mods page and turn Native mods on before you start the game.')
    memo['result'] = 'Installed'
    if S.nvidia(mods): switch_on(mods, edition)
    if S.coroq(mods): coroq_on(mods, edition)


def coroq_on(mods, edition):
    """The last words of an install for Coroq: a player had to add our .dll files in its mod manager and switch them on (GitHub 60)."""
    names = sorted({os.path.basename(b) for _, _, b in shipped(mods, edition) if b.lower().endswith('.dll')}, key=str.lower)
    say('\nIMPORTANT: ONE MORE STEP', 'warn')
    para('Coroq loads .dll mods only when they are switched on in its mod manager. This setup cannot see if they are on.',
         'Before you start the game, open the mod manager of Coroq, add these files if they are not in the list, and switch them on:')
    for n in names: say(f'  {n}', 'warn')
    para('If one of them is off, the clothes are not in the game.')


def switch_on(mods, edition):
    """The last words of an install for the NVIDIA edition of VIctory Bogdy: it loads a .dll only after the player switched it on. The setup cannot
    see the switches, so it says this every time, and it never starts the launcher's own program for it."""
    names = sorted({os.path.basename(b) for _, _, b in shipped(mods, edition) if b.lower().endswith('.dll')}, key=str.lower)
    say('\nIMPORTANT: ONE MORE STEP', 'warn')
    para('VIctory Bogdy (NVIDIA edition) keeps .dll mods switched off until you switch them on. This setup cannot see if they are on.',
         'Before you start the game, open the VIctory launcher, go to the Mods page and switch on:')
    for n in names: say(f'  {n}', 'warn')
    para(f'{LOADER} has to be on as well. If one of them is off, the mod does not work in the game.',
         'Look at the switches again after every update of the mod or of the launcher.')
    S.log.echo = lambda t: None
    S.log('NVIDIA edition: the player was told to switch on ' + ', '.join(names) + ' in the launcher (not checked)')
    S.log.echo = say


def tag(mods, p): return '<mods>/' + os.path.relpath(p, mods).replace(os.sep, '/')


def removal(mods, st, game, all_):
    """What goes from one mods folder. st: its state, None when only plugin files are there. all_: every install on this game, [(mods folder, state)]."""
    rec = st or {}; mine = []
    # plugin files: only those that are still exactly ours; the settings stay
    for a, rel, b in shipped(mods, rec.get('edition', S.EDITION) if st else S.IMMERSIVE):
        if os.path.isfile(b) and S.sha256(a) == S.sha256(b): mine.append(b)
    for rel in rec.get('plugin', {}):                 # installed by another version than this zip
        b = at(mods, rel)
        if os.path.isfile(b) and S.sha256(b) in plugin_hashes(rec, rel) and b not in mine: mine.append(b)
        if S.nvidia(mods) and os.path.isfile(b + '.off') and S.sha256(b + '.off') in plugin_hashes(rec, rel): mine.append(b + '.off')      # switched off in the launcher
    path = lambda lab: os.path.normpath(S.lab_path(game, mods, lab))
    labs = rec.get('installed', {}); there = {os.path.normcase(p) for p in mine + [path(l) for l in labs]}
    strange = [p for p in loaded_files(mods) if os.path.normcase(p) not in there]
    known = [(d, o) for d, o in all_ if o]
    fates = {path(l): S.fate(game, mods, l, S.backup_dir(mods, rec), rec['backed_up'], S.known_hashes(rec, known, l)) for l in labs}
    return dict(mods=mods, st=st, mine=mine, strange=strange, fates=fates, labs={path(l): l for l in labs}, rename=False)


ADDED = 'WardrobeStudio_added.txt'                                  # setup.py step_pack: always beside our archives


def unlisted(game, mods, others=()):
    """Files of an install whose list is gone (another program folder, deleted by hand). (ours for certain, archives that can also hold another
    mod's changes). They are only named, never deleted: without the list nothing says what was there before."""
    path = lambda *x: os.path.join(*x); pack = path(game, 'pack', 'wardrobe000'); sure = []
    try:
        with open(path(pack, 'setup2.xml'), 'rb') as f: b = f.read()
    except OSError: b = b''
    if all(x in b for x in (b'<deviceName>wardrobe000<', b'>wardrobe000_catalog<', b'>wardrobe000_metaped<')) \
            and not any(l.startswith('<game>/pack/wardrobe000/') for _, o in others for l in o['installed']): sure.append(pack)
    if not os.path.isfile(path(mods, ADDED)): return sure, []
    return sure + [path(mods, x) for x in (ADDED, S.PAGE_MARKS, S.OUTFIT_KEYS) if os.path.isfile(path(mods, x))], [p for n in ('common.rpf', 'data.rpf', 'script.rpf') for p in [path(mods, 'rpf', n)] if os.path.isfile(p)]


NO_LIST = ('Run Install.bat of the version you had, with the same choices, and then Uninstall.bat: the install writes a new list, and the uninstall works from it. '
           'If archives in mods\\rpf are still there after that and no other mod of yours uses them, move them out of that folder yourself.')
KEPT = f'\nThe files your other mods had before the install are in {S.BACKUPS} in your mods folder, without their names. Keep that folder.'


def uninstall():
    global begun
    look.steps('Prepare', 'Folders', 'Remove'); look.page('Prepare', 'Uninstall')
    say('Removes Leonida Outfitters and puts back every file it replaced. It shows the list of files before it does anything.\n')
    para('IMPORTANT: first take the added pieces off your character in the game, and save. If you play',
         'and save without Leonida Outfitters, the added pieces leave that save. The game\'s own clothes stay.',
         'Install it again and you can take the pieces again for free. In both Immersive versions you have to buy or find them again.')
    accept('Have you done that?', go='Yes, go on')
    closed()
    look.page('Folders', 'Your folders')
    here = lambda d: os.path.isfile(os.path.join(d, S.STATE)) or bool(loaded_files(d)) or os.path.isfile(os.path.join(d, ADDED))
    found = [(w, d) for w, d in S.mods_candidates(search=True) if not (retired(d) and here(S.newer_vodka(d)))]      # the old VODKA folder goes with the new one
    mods = choose('Mods folder', found, 'Choose the program that runs the game', here,
                  'Leonida Outfitters was not installed here by this setup.', pick_program)
    st = S.read_state(mods); game = (st or {}).get('game')
    if not game or not os.path.isfile(os.path.join(game, S.EXE)): game = game_folder(mods)
    others = S.other_installs(game, mods); go = [(mods, st)]; names = ''
    old = [x for x in others if retired(x[0]) or x[1].get('moved')]      # moved: it has no clothing files of its own any more
    if old:
        say('\nIt is also in the old VODKA folder. It is removed there too:')
        for d, _ in old: say(f'  {d}')
        go += old; others = [x for x in others if x not in old]
    if others:
        names = ' and '.join(program(d, [mods] + [x for x, _ in others]) for d, _ in others); this = program(mods, [d for d, _ in others])
        both = 'both' if len(others) == 1 else 'all of them'
        if look.ask(f'It is also installed for {names}, with the same game folder.',
                    [(f'Remove it from {both}', []), (f'Remove it only from {this}', ['The clothing files in the game folder stay: the other one needs them.'])]) == 0:
            go += others; others = []
    S.setup_subst(game=game, mods=mods, **{f'mods{i}': d for i, (d, _) in enumerate(go[1:] + others, 2)})
    S.log(f'{S.SETUP_VERSION}: easy uninstall' + (f' from {len(go)} programs' if len(go) > 1 else ''))
    jobs = [removal(d, o, game, go + others) for d, o in go]
    look.page('Remove', 'Remove these files')
    sure, maybe = unlisted(game, mods, go[1:] + others) if st is None else ([], [])
    no_list = NO_LIST + (KEPT if os.path.isdir(os.path.join(mods, S.BACKUPS)) else '')
    if sure or maybe:
        show('Clothing files of an install whose list is gone. They stay, and the game can still load them', sure, 'warn')
        show('These can be ours, or hold changes of another mod too. They stay', maybe, 'warn')
        S.log('  no list of the install; left in place: ' + ', '.join(S.log.redact(p) for p in sure + maybe))
        if not jobs[0]['mine'] and not jobs[0]['strange'] and len(jobs) == 1:
            e = S.Fail('the list of what was installed is gone, so the clothing files cannot be taken out safely'); e.advice = no_list; raise e
    for j in jobs:
        if not j['strange']: continue
        show('NOT the plugin this setup put there (another version, or changed)', j['strange'], 'warn')
        para('    It would still load, without its clothing files. If you then play and save, the added pieces leave that save.')
        j['rename'] = yes(f'Rename it to ...{AWAY}, so that it does not load? The file stays in its folder.', go='Rename')
    keep_kit = set()
    for j in jobs:
        j['mine'] += world_files(j['mods'], j['mine'])
        users = kit_users(j['mods'], j['mine'] + list(j['fates']) + (j['strange'] if j['rename'] else []))
        if users:                                     # shared files of other mods stay
            keep_kit |= {os.path.basename(p) for p in users}
            for s in SHARED: j['mine'] = [b for b in j['mine'] if not (b + os.sep).startswith(at(j['mods'], s) + os.sep)]
        j['mine'].sort(key=lambda p: {'.asi': 0, '.dll': 1}.get(os.path.splitext(p)[1].lower(), 2))      # what loads goes first
    shared = {l for _, o in others for l in o['installed'] if l.startswith('<game>/')}
    fates = {}; kept = []
    for j in jobs:
        for p, f in j['fates'].items():
            if j['labs'][p] in shared: kept.append(p)
            elif RANK.index(f) >= RANK.index(fates.get(p, 'done')): fates[p] = f
    of = lambda *f: [p for p in fates if fates[p] in f]
    show('Put back from the backup', of('back'))
    show('Deleted (Leonida Outfitters added them)', of('delete') + [p for j in jobs for p in j['mine']])
    show('Deleted, but the file from before cannot be put back: its backup is missing or damaged', of('lost'), 'warn')
    show('Renamed, so that they do not load', [p for j in jobs if j['rename'] for p in j['strange']])
    show('Stay in the game folder for the other program', kept)
    show('Stay as they are: something else changed them after the install', of('changed'), 'warn')
    if of('changed'): para('    They can still ask for clothing files that are gone after this. Install the mod they belong to again.',
                           '    If you do not know it, move these files out of their folder before you play.')
    say('\n  Kept: your settings (WardrobeStudio.ini and the other files the plugin wrote)'
        + (', and UiKit.dll and fonts, which ' + ', '.join(sorted(keep_kit)) + ' uses too.' if keep_kit else '.'))
    stale = {d for d, o in others for j in jobs for p, l in j['labs'].items() if l in shared and l in o['installed'] and os.path.isfile(p) and S.sha256(p) not in S.hashes(o, l)}
    accept('Do this now?', go='Remove')
    closed()
    can_write(*dict.fromkeys(d for j in jobs for d in [j['mods']] + [os.path.dirname(p) for p in j['mine'] + j['strange'] + [p for p in j['fates'] if p in fates]] if os.path.isdir(d)))
    S.log.echo = lambda t: None
    say('\nRemoving. Do not close this window.')
    with look.no_stop():
        begun = True; notes = []
        # the plugins first: while one is there it loads, and it must not load without its clothing files. The state files go last.
        for j in jobs:
            if j['st']: S.write_state(j['mods'], {**j['st'], 'unfinished': 'uninstall'}); S.sweep(game, j['mods'], j['st'])
            for b in j['mine']: S.drop(b); S.log(f'  plugin file removed: {tag(j["mods"], b)}')
            for b in j['strange']:
                if not j['rename']: S.log(f'  NOT OURS, LEFT, IT STILL LOADS: {tag(j["mods"], b)}'); continue
                to = b + AWAY; n = 2
                while os.path.exists(to): to = f'{b}{AWAY}{n}'; n += 1
                S.patient(b, lambda: os.rename(b, to)); S.log(f'  not ours, renamed so that it does not load: {tag(j["mods"], b)} is now {os.path.basename(to)}')
        for j in jobs:
            mods = j['mods']; S.log(f'  from the mods folder {mods}:')
            settings_off(mods, j['st'] or {}); drop_empty(mods)
            if not j['st']: continue
            notes += S.uninstall(game, mods)
    S.log.echo = say
    left = any(os.path.exists(os.path.join(j['mods'], S.STATE)) for j in jobs)
    memo['result'] = 'Removed'
    done('The plugin is removed. The clothing files named above are still there: the list of what was installed is gone.' if sure or maybe else
         'Leonida Outfitters is removed and the files it replaced are back.' if not left else
         'But some files were changed by something else after the install and were left alone. They are named in Install.log.')
    if sure or maybe: say('\n' + no_list, 'warn')
    for n in notes: say(f'\nNote: {n}', 'warn')
    stays = [b for j in jobs if not j['rename'] for b in j['strange']]
    for b in stays: say(f'\n{os.path.basename(b)} is from another version and still loads. Delete it before you play:\n  {b}', 'warn')
    if others: say(f'\nIt is still installed for {names}. Run Uninstall.bat again to remove it there too.')
    for d in sorted(stale): say(f'\nNote: the clothing files in the game folder are from another version than the plugin of {program(d)}. Run Install.bat again and choose that program.', 'warn')
    S.log.echo = lambda t: None
    S.log(f'DONE: removed from {len(jobs)} program(s), {len(others)} other install(s) stay; plugin files removed: {sum(len(j["mine"]) for j in jobs)}, renamed: '
          f'{sum(len(j["strange"]) for j in jobs if j["rename"])}, still loading: {len(stays)}; changed files left alone: {len(of("changed"))}')
    S.log.echo = say


def not_done(kind, word, tone, why, advice=''):
    """The end of a run that stopped: why, and what that means for the player's files."""
    if look.styled:
        look.closing(word, tone)
        if why: say(why[0].upper() + why[1:])
    else: say('\n' + ('STOPPED' if word != 'Error' else 'STOPPED by an error') + (f': {why}' if why else '.'))
    if advice: say(advice)
    if begun: say('Some files may already be ' + ('in place. Run Install.bat again to finish, before you play.' if kind == 'install' else 'removed or put back. Run Uninstall.bat again to finish, before you play.'), 'warn')
    elif not re.search('(nothing|not) (was )?changed', why + advice, re.I):
        say(f'Nothing was {"installed" if kind == "install" else "removed"} or changed.' + (' Your mods were copied to the new VODKA folder.' if copied else ' Only the mods folder you asked for was made.' if folder_made else ''))


class Uninstall(Exception):
    """Chosen on the first page of the window."""


def run(kind):
    """One run: (exit code, could it work when it is tried again)."""
    try:
        {'install': install, 'uninstall': uninstall}[kind]()
        return 0, False
    except S.Fail as e:
        S.log.echo = lambda t: None
        S.log(f'STOPPED: {e}')
        if getattr(e, 'gentle', False) and not S.GENTLE and not begun and kind == 'install' and not damaged():
            S.GENTLE = True; memo['go'] = bool(look.win); S.log('  once more by itself, one thing at a time')
            if look.win: return run(kind)                         # everything is answered: the player only sees that it starts again
        not_done(kind, 'Stopped.' if isinstance(e, Refused) else 'Failed.', 'title' if isinstance(e, Refused) else 'warn', f'{e}.', e.advice)
        return 1, not isinstance(e, Refused)
    except (KeyboardInterrupt, EOFError):
        S.log.echo = lambda t: None
        S.log('STOPPED: window closed or Ctrl+C')
        not_done(kind, 'Stopped.', 'title', '')
        return 1, False
    except Uninstall: raise
    except Exception as e:
        import traceback
        S.log.echo = lambda t: None
        S.log(traceback.format_exc())
        not_done(kind, 'Error', 'warn', f'{type(e).__name__}: {S.log.redact(str(e))}')
    return 1, True


_lock = None


def alone():
    """False when the installer already runs from this folder: two at once would delete each other's build. Windows frees the lock by itself after a crash."""
    global _lock
    try: import msvcrt; _lock = open(os.path.join(ROOT, '_running'), 'w')
    except (ImportError, OSError): return True                    # nothing can be written here: that is said later
    end = time.monotonic() + 8                                    # closed and started again at once: the first run still tidies up
    while True:
        try: msvcrt.locking(_lock.fileno(), msvcrt.LK_NBLCK, 1); return True
        except OSError:
            if time.monotonic() > end: _lock.close(); _lock = None; return False
            time.sleep(0.3)


def free():
    global _lock
    if _lock:
        _lock.close(); _lock = None
        try: os.remove(os.path.join(ROOT, '_running'))
        except OSError: pass


def main():
    global begun, auto
    kind, args = sys.argv[1], sys.argv[2:]; auto = '--auto' in args; begun = False; memo.clear(); S.GENTLE = False; memo['shown'] = []
    look.start(plain='--plain' in args or auto or S.wine())
    unseen = '--window' in args; windowed = '--console' not in args and '--plain' not in args and not auto and not S.wine() and (unseen or look.may_window())
    if windowed and not unseen and not os.environ.get('WS_WINDOW_FILE'):
        r = look.hand_over([sys.executable, '-I', '-B', os.path.abspath(sys.argv[0]), *sys.argv[1:]])
        if r == 'open': return 10
        windowed = False; no_window = r                           # everything can be done here too
    else: no_window = None
    if no_window == look.window.ALREADY or not alone():
        if unseen: return look.window.ALREADY
        say('The installer is already open from this folder. Go on in its window, or close it first. If there is no window, restart the PC.'); return 1
    S.setup_subst()
    S.log.echo = lambda t: None
    try: S.log.open(os.path.join(ROOT, 'Install.log'), append=True)
    except OSError as e: say(f'Install.log cannot be written ({e.strerror}). If this folder is inside the zip or read-only, extract the zip to a normal folder.')
    S.log(f'---- {datetime.datetime.now():%Y-%m-%d %H:%M}')
    if no_window is not None: S.log(f'  window: none ({no_window}), so it goes on in the black window')
    if windowed and not look.start_window(S.log) and unseen: free(); return look.window.NO_WINDOW
    if not look.styled: say('Leonida Outfitters\n==================')
    try:
        while True:
            S.log.echo = say
            try: rc, again = run(kind)
            except Uninstall: kind = 'uninstall'; continue
            window_ = bool(look.win)
            if rc: say('More detail is in Install.log, in this folder. It does not name your user folder, so you can post it.')
            if window_:
                title = (memo.get('result') if not rc else 'Not finished' if begun else 'Stopped') or 'Done'
                if look.over(title, ['Close'] if not rc else ['Close', 'Try again'], not rc, report if rc else None) != 1: return 10
            elif not again or not look.styled or look.ask('Try again?', [('Yes, from here', ['Your answers so far are kept.'] if memo.get('mods') and look.win else []), ('No', [])], at=1) == 1: return rc
            S.log(f'---- {datetime.datetime.now():%H:%M}, tried again')
    except look.Stop: return 1
    finally: look.end(); free()


if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as e:
        if '--window' not in sys.argv: raise
        import ctypes, traceback; S.log(traceback.format_exc())      # nobody sees this run: say it in a small window of Windows
        ctypes.windll.user32.MessageBoxW(None, f'The installer stopped by an error:\n{type(e).__name__}: {S.log.redact(str(e))}\n\nStart Install.bat again. More is in Install.log, beside it.', 'Leonida Outfitters', 0x10 | 0x10000)
        sys.exit(1)
