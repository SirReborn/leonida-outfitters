"""Install.bat / Uninstall.bat of Wardrobe Studio: the double-click way to run setup.py.
    easy.py install | uninstall [--plain]
Finds the folders, asks, then checks, builds and installs. Everything it does is written to Install.log beside the
.bat files (folders only as <game>, <mods>). It ships no mod loader and does not care which one is there: ViceHook
and the copy that comes with Kerosene are both a file named ViceHook.dll in the mods folder; VISE 0.6.2 and newer has its own beside vodka.exe or
larp.exe, or in a folder `vise` there; in that last case the plugin goes to vise\\plugins (setup.py plugin_dir). How it looks on the screen is in look.py."""
import base64, datetime, hashlib, os, re, shutil, subprocess, sys, time
from concurrent import futures
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import setup as S
import icons, look
from look import say, para, yes

LOADER, PLUGIN = 'ViceHook.dll', 'WardrobeStudio.asi'
SHARED = ('UiKit.dll', 'fonts')                                 # other mods can use them too: see kit_users
SETTINGS = ('WardrobeStudio.ini', 'wardrobe_locations.json', 'WardrobeStudio_notkept.txt', 'WardrobeStudio_body.txt')  # the plugin writes them beside itself
# What a version sets in the plugin's settings file, and puts back when it goes away. Immersive: no free pages (pages = 0), nothing is given for free
# (own_worn may stay on: a piece that is sold has the mark g in the add list and is never given; it also repairs owned pieces that got hidden).
INI = 'WardrobeStudio.ini'
SET = {S.IMMERSIVE: {('Shop', 'pages'): '0', ('AutoAdd', 'enabled'): '0'},
       S.IMMERSIVE_MENU: {('Shop', 'pages'): '1', ('AutoAdd', 'enabled'): '0'}}      # the pages open, and what they show has a price
NEED_GB = 2.5
MERGE_GB = S.merge.MERGE_GB                                       # when another mod's data.rpf is merged
AWAY = '.not-loaded'                                              # a plugin of ours in another version, at uninstall
RANK = ('done', 'delete', 'lost', 'changed', 'back')              # S.fate of one file for several installs: the last one counts
OFF = '.vise-copy'                                                # no .dll at the end: the layer does not load it


class Refused(S.Fail):
    """The player answered no."""


stages = []                                                       # the stages of this run, in order
begun = False                                                     # True from the moment files are put in place or taken away
folder_made = False                                               # the player let us make the mods folder
copied = False                                                    # the player let us copy the mods of the old VODKA folder


def stage(name, title):
    look.page(name, None if name == 'Choose' else title[0].upper() + title[1:])
    if not look.styled: say(f'\n--- Stage {stages.index(name) + 1} of {len(stages)}: {title} ---')


def window(title, ps):
    """What the player chose in a Windows window, '' when they closed it. No window could open (always so on Linux): what they type."""
    if S.wine():
        say(f'{title}: type or paste the full path, then press Enter. A Linux path is fine.')
        return S.typed_path(input('Path: '))
    ps = ('Add-Type -AssemblyName System.Windows.Forms; [Console]::OutputEncoding=[Text.Encoding]::UTF8; '
          '$o=New-Object Windows.Forms.Form -Property @{TopMost=$true}; ' + ps)
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-STA', '-Command', ps], capture_output=True, text=True, encoding='utf-8', errors='replace')
        for l in r.stdout.splitlines():                           # only this line proves that the window was there
            if l.startswith('CHOSEN:'): return l[7:].strip()
    except OSError:
        pass
    return S.typed_path(input(f'{title}\nPaste the full path here: '))


def pick(title):
    """A folder; when a file was typed, the folder it is in."""
    d = window(title, "$d=New-Object Windows.Forms.FolderBrowserDialog; "
               f"$d.Description='{title}'; $r=$d.ShowDialog($o); if($r -eq 'OK'){{'CHOSEN:'+$d.SelectedPath}}elseif($r){{'CHOSEN:'}}")
    return os.path.dirname(d) if os.path.isfile(d) else d


def pick_program(title):
    """A mods folder, found from a FILE the player points at; None when there is none (it then says where it looked). The window
    opens in %LOCALAPPDATA%: the launchers live there, and Windows hides that folder, so a folder window would not show it."""
    f = window(title, "$d=New-Object Windows.Forms.OpenFileDialog; "
               f"$d.Title='{title}'; $d.InitialDirectory=$env:LOCALAPPDATA; $d.RestoreDirectory=$true; "
               "$d.Filter='Programs and ViceHook.dll|*.exe;ViceHook.dll|All files|*.*'; "
               "$r=$d.ShowDialog($o); if($r -eq 'OK'){'CHOSEN:'+$d.FileName}elseif($r){'CHOSEN:'}")
    if S.pengvin(f): raise S.Fail('this is PengVIn, which is a native Linux program and does not load mods made for Windows. Wardrobe Studio is one, '
                                  'so it cannot work there. It needs vodka.exe or larp.exe, started with Proton or Wine. Nothing was changed')
    if os.path.isdir(f) and S.nvidia_path(f): return S.nvidia_mods()
    if os.path.isdir(f):                                          # a typed folder: the known program in it, or beside it for mods
        if os.path.basename(f).lower() == 'mods': f = os.path.dirname(f)
        f = next((p for n in S.VODKA_FORK + ('vodka.exe', 'vodka-znver5.exe', 'tequila.exe', 'larp.exe', 'larp-znver5.exe', 'bin/larp.exe', 'bin/larp-znver5.exe')
                  for p in [os.path.join(f, *n.split('/'))] if os.path.isfile(p)), f)
    d, looked = S.mods_look(f)
    if f.lower().endswith('.exe') and d: S.chosen_program = os.path.basename(f)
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
        say(f'Wardrobe Studio needs VISE {S.VISE_MIN} or newer. Please install VISE {S.VISE_BEST}.')
        say(f'Get it at {S.VISE_PAGE}, run its installer, then come back here.')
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
    if S.nvidia(d):
        say(f'\nThere is no mod loader in the mods folder of {S.layer_of(d)} yet:\n  {d}')
        para(f'The launcher puts its own {LOADER} there, together with Bogdy Menu. Start the game once with it, close the game, then come back here.',
             f'If the file is still missing after that, add a {LOADER} on the Mods page of the launcher.')
        while not has_loader(d):
            if not look.wait('Press Enter when it is done, or type n to stop. ', 'Start the game once, close it, then come back here.', no=True): return False
            if not has_loader(d): say(f'  {LOADER} is not there yet.')
        say('  Mod loader found.')
        return True
    say(f'\nThere is no mod loader in this folder yet:\n  {d}')
    say(f'Wardrobe Studio needs one to load: the file {LOADER}, or VISE {S.VISE_BEST} beside the program that runs the game.')
    say(f'It is not part of this download; get it from your mod loader\'s page. VISE {S.VISE_BEST}: {S.VISE_PAGE}')
    say(f'Do not copy the {LOADER} that is beside the program that runs the game, or in a folder named vise: it belongs to VISE and does not work in the mods folder.')
    if not yes('Open this folder now, so you can put it in?' + ('' if os.path.isdir(d) else ' (The folder is created first.)')): return False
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
OURS = ('wardrobestudio', S.ROW_PLUGIN.lower(), 'worldoutfits', *[f.lower() for f in SETTINGS])      # beginnings of our own names: the install puts them there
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
    if plan['left']: say('Not copied, because it may be from an older Wardrobe Studio: ' + ', '.join(plan['left']) + '. If another mod needs it, install that mod again.')
    return bool(installed_edition(old))


def mods_folder():
    """Every layer on this PC, also one that has no loader yet (named as such), then "somewhere else"."""
    found = []
    say(f'Looking for the program you play GTA VI with, such as VODKA, LarpCity or LMB (up to {30 if S.wine() else 15} seconds)...')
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
    elif found:
        which = lambda d: '' if not unsure or not any(S.same(d, x) for x in two) else (', the old folder' if S.same(d, two[0]) else ', the new folder') + (' (used last)' if S.same(d, last) else '')
        of = lambda d: (S.layer_of(d) or ('VIctory ' + os.path.basename(os.path.dirname(d)) if os.path.isfile(at(d, '../' + S.VICTORY_EXE)) else 'Another program')) + (', in its new folder' if any(S.older_vodka(d) and S.same(S.newer_vodka(x), d) for x in old) else '') + which(d)
        note = lambda d: '' if has_loader(d) else f'  (VISE {S.vise_old(d)}: needs an update)' if S.vise_old(d) else '  (no mod loader in it yet)'
        i = look.ask('Which one do you play with?' if len(found) > 1 else 'Found:',
                     [(of(d) + note(d), [d]) for d in found] + [('Somewhere else, or another program', [])],
                     at=next((i for i, d in enumerate(found) if unsure and S.same(d, last)), None))
        d = found[i] if i < len(found) else None
        if d and unsure and S.same(d, two[1]): S.vodka_chosen = os.path.dirname(d)
    else: say('It was not found by itself.')
    while not d:
        if S.wine(): say('Name the Windows program (.exe) that runs the game, for example /home/me/Games/VODKA/vodka.exe.')
        else: say('In the window that opens, choose the program (.exe) that runs the game, for example vodka.exe, vodka-continued.exe or larp.exe.')
        say('It is fine to choose ViceHook.dll instead, if you know where it is.')
        d = pick_program('Choose the program that runs the game')
        if not d:
            if not yes('Choose again?'): raise S.Fail('no mods folder was chosen')
    if S.newer_vodka(d):
        say(f'\nYour launcher does not start the VODKA in this folder. It starts the one in\n  {os.path.dirname(S.newer_vodka(d))}')
        say('Installed here, the mod is not in the game when you start that one.')
        accept('Install in this folder anyway?')
    same_as_before = carry(d)
    if not has_loader(d) and not add_loader(d):
        if S.vise_old(d): raise S.Fail(f'your VISE is version {S.vise_old(d)}, and Wardrobe Studio needs {S.VISE_MIN} or newer. Install VISE {S.VISE_BEST} ({S.VISE_PAGE}), then run this again')
        raise S.Fail(f'there is no mod loader ({LOADER}) in the mods folder, and no VISE {S.VISE_MIN} or newer. Install one of them for the program you play with (of VISE, take {S.VISE_BEST}), then run this again. Do not copy the files of Wardrobe Studio by hand: without this setup the wardrobe page stays empty')
    if S.tequila_native(os.path.dirname(os.path.abspath(d))) and S.loader_of(d) == 'VISE' and S.vise_note(d): raise S.Fail(S.vise_note(d) + ', then run this again')      # an older one never loads there: say it before the build
    v = S.vise_dir(d); to = S.plugin_dir(d)
    say(f'Mod loader: {S.loader_of(d)}')
    if S.victory_hook(d) is not None and (v or S.victory_hook(d)):
        say()
        para('The VIctory launcher puts its own ViceHook.dll into this folder while Bogdy Menu is on in its Mods tab, and takes it out',
             'when it is off. Wardrobe Studio goes where it loads with the setting you have now. If you turn Bogdy Menu on or off,',
             'or the launcher gets a new version of VIctory, run Install.bat again.')
    elif v and not S.vise_old(d) and S.loader_of(d) == 'ViceHook' and not same_as_before:      # they were together in the old folder too
        say()
        para('Your mods folder has both VISE and a real ViceHook.dll. They are two mod loaders and they compete:',
             'whichever starts first loads the mods. Wardrobe Studio puts its plugin in mods\\ for ViceHook, and VISE adds',
             'the Wardrobe Studio row. That works when ViceHook really starts (mods\\ViceHook.log is being written). If it does not,',
             'Wardrobe does nothing: remove ViceHook (the file ViceHook.dll in mods and its loader), run Install.bat again,',
             'and it is installed for VISE alone.')
        accept('Go on with the install?')
    if S.nvidia(d):
        say()
        para('Wardrobe Studio was not tested with the NVIDIA edition of VIctory Bogdy yet. The launcher keeps .dll mods switched off until you',
             'switch them on, and two files of this mod are .dll files. The last step here says which ones and where.')
        accept('Install for it anyway?')
    elif not S.layer_of(d) or S.layer_of(d).startswith('Tequila'):
        say('\nWardrobe Studio was not tested with this program. It has a mod loader, so it should work.')
        accept('Install for it anyway?')
    if S.vise_copy(d):
        para(f'The {LOADER} in your mods folder is a copy of VISE\'s own file. With it there, the Wardrobe Studio row in the pause menu',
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
    return d


def at(mods, rel): return os.path.normpath(os.path.join(mods, *rel.split('/')))


def shipped(mods, edition):
    """(source, path from the mods folder with /, target) of every plugin file of the zip that this version has."""
    src = os.path.join(ROOT, 'mods')
    for r, _, fs in os.walk(src):
        for f in fs:
            if f not in S.ONLY.get(edition, ()) and any(f in names for names in S.ONLY.values()): continue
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
    return [p for d in places(mods) for n in (PLUGIN, S.WORLD_PLUGIN, S.ROW_PLUGIN, 'WardrobeStudioArchives.dll') for p in [os.path.join(d, n)] if os.path.isfile(p)]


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
        say(f'{what}:\n  {uniq[0][1]}')
        if yes('Is this right?'): return uniq[0][1]
    elif uniq:
        i = look.ask(f'More than one {what.lower()} was found:', [(d, []) for _, d in uniq] + [('Another folder', [])])
        if i < len(uniq): return uniq[i][1]
    else:
        say(f'{what}: not found by itself.')
    if not S.wine(): say(f'In the window that opens: {title[0].lower() + title[1:]}.')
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


def accept(q):
    """Every stage says first what it will do; nothing happens without a yes."""
    if not yes(q): raise Refused('you answered no')


def ask_merge(q):
    """Another mod changed a file we change too: does the player want both in one?"""
    say()
    for t in q['text']: say('  ' + t)
    return yes('  ' + q['ask'] if not look.styled else q['ask'])


def ask_conflict(q):
    """One part that cannot be merged: whose version does the player want?"""
    say(f'\n  The other mod and Leonida Outfitters both change {q["what"]}. This part cannot be merged:', 'warn')
    say(f'  {q["why"]}.\n')
    big = lambda t: t[0].upper() + t[1:] + '.'
    options = [('The other mod\'s version', [big(q['theirs'])])] + ([('The version of Leonida Outfitters', [big(q['ours'])])] if q['ours'] else [])
    n = look.ask('Which version should the game use?', options + [('Stop the install', ['Nothing is changed.'])])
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


def settings_on(mods, edition, st):
    """(what the state file has to know to undo it, what to give ini_write or None) of the values this version needs in the plugin's
    settings. The state is written first, then the settings. A value is set once: what the player changes afterwards stays."""
    was = st.get('settings') or {}; want = SET.get(edition, {}); path = os.path.join(S.plugin_dir(mods), INI)
    new = [k for k in want if '.'.join(k) not in was.get('keys', {})]
    if not new: return was, None
    text, enc = ini_read(path); start = text; keys = dict(was.get('keys', {})); there = os.path.isfile(path)
    for k in new: text, old = ini_change(text, *k, want[k]); keys['.'.join(k)] = [old, want[k]]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = {'keys': keys, 'edition': edition}
    if not was: out['before'] = base64.b64encode(start.encode(enc, 'surrogatepass')).decode() if there else None; out['ours'] = hashlib.sha256(text.encode(enc, 'surrogatepass')).hexdigest()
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
    say(); say(f'  {title}:', tone)
    by = {}
    for p in paths: by.setdefault(os.path.dirname(p), []).append(os.path.basename(p))
    for d in sorted(by):
        say(f'    {d}', 'dim')
        if len(by[d]) > 30: say(f'      {len(by[d])} files')
        else:
            for f in sorted(by[d]): say(f'      {f}')


# seconds per step on a middling PC (name: seconds; one that is not named counts as 2): only so that the bar moves evenly
TIMES = {'stores': 12, 'inputs': 12, 'merge': 1, 'shop': 11, 'catalog': 11, 'awards': 4, 'prices': 11, 'text': 4, 'kits': 6, 'salon': 10, 'pause': 1, 'pool': 1,
         'checks': 14, 'pack': 26, 'verify': 10, 'manifest': 2}


def progress(bar, edition):
    """What the build writes, for the window: only the step titles reach it, the rest is in the log."""
    def line(t):
        if not t.startswith('== '): return
        i, title = t[3:].split('. ', 1)
        if not look.styled: say(f'  Step {i} of {len(S.all_steps(edition))}: {title}')
        title = re.sub(r'\s*\([^)]*\)', '', title); bar.step(int(i), title[0].upper() + title[1:])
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
    if look.styled: say('Done.', 'good'); say(t)
    else: say(f'\nDONE. {t}')


def clear(folder):
    """Deletes our temporary folder. A file can still be held for a moment (a program that just ended, a virus scanner): tried for some seconds."""
    for _ in range(20):
        shutil.rmtree(folder, ignore_errors=True)
        if not os.path.exists(folder): return
        time.sleep(0.5)


def install():
    global begun
    versions = S.editions()
    stages[:] = (['Choose'] if len(versions) > 1 else []) + ['Folders', 'Build', 'Install']
    look.steps(*stages); look.page()
    say(f'Installs Leonida Outfitters in {len(stages)} stages. Each stage tells you what it will do and waits for your yes.')
    for i, t in enumerate((['Choose the version you want.                     Changes nothing.'] if len(versions) > 1 else []) + [
            'Find your mods folder and your game folder.      Changes nothing.',
            'Build the new files from your copy of the game.  Writes only inside this folder.',
            'Put the files in place.                          Shows the list of files first.'], 1): say(f'  {i}. {t}')
    say('It does not go online, and Uninstall.bat undoes it. The code is readable: setup\\easy.py and setup\\setup.py.\n')
    accept('Start?')
    closed()

    edition, told = choose_edition(versions)
    stage('Folders', 'your folders')
    mods = mods_folder()
    edition = settle_edition(mods, versions, edition, told)
    if edition in S.WITH_STORES:
        for o in {os.path.normcase(os.path.normpath(os.path.abspath(d))): d for d in (mods, at(mods, '../plugins'), at(mods, '../vise/plugins'))}.values():
            twice = os.path.join(o, S.WORLD_PLUGIN)
            if not S.same(o, S.plugin_dir(mods)) and os.path.isfile(twice) and not recorded(mods, twice):
                raise S.Fail(f'{S.WORLD_PLUGIN} is also in another folder that is loaded, so it would load twice. Delete this file, then run this again:\n  {twice}')
    game = game_folder(mods)
    built = os.path.join(ROOT, '_built')
    S.setup_subst(game=game, mods=mods, out=built, work=os.path.join(built, '_work'))
    S.log(f'{S.SETUP_VERSION}: easy install' + (f' of {edition}' if len(versions) > 1 else ''))

    stage('Build', 'build the files')
    if look.styled: say(f'  Mods:    {mods}\n  Game:    {game}')
    say('  Reads:   your game files (it does not change them) and checks that your game version is supported.')
    say(f'  Writes:  a temporary folder, {built}')
    say(f'  Takes:   one to three minutes (longer on a slow PC) and up to {NEED_GB} GB of space. The folder is deleted again at the end.')
    say(f'  Merges:  if another mod changed the same game files, you are asked first. This takes up to {MERGE_GB} GB of space.')
    accept('Build now?')
    clear(built)
    free = shutil.disk_usage(ROOT).free / 1e9
    if free < NEED_GB: raise S.Fail(f'not enough free disk space here: {free:.1f} GB free, {NEED_GB} GB needed')
    try:
        os.makedirs(built)
        all_ = S.all_steps(edition)
        if look.styled: look.page('Build', 'Building from your own game files'); say('Ctrl+C stops it. Your game and mods folders are not touched yet.\n', 'dim')
        with look.Bar([TIMES.get(x[0], 2) for x in all_] + [1]) as bar:
            S.log.echo = progress(bar, edition)
            S.merge.ASK, S.merge.ASK_YES = (lambda q: bar.ask(lambda: ask_conflict(q))), (lambda q: bar.ask(lambda: ask_merge(q)))
            S.build(game, built, os.path.join(built, '_work'), False, mods, edition=edition)
            bar.step(len(all_) + 1, 'Menu icons')
            made = {} if not has_page(edition) else icons.make(game, os.path.join(built, '_work'), os.path.join(built, '_icons'))
        S.log.echo = lambda t: None

        stage('Install', 'put the files in place')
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
        show('Files of an earlier Wardrobe Studio, updated', [t for t, _ in there if t not in foreign + merged] + [b for _, b, _, old in plug if old])
        show('Files of an earlier Wardrobe Studio that this version no longer has, removed (or the file they replaced put back)', gone + old_plug)
        show(f'Your settings, moved to {S.plugin_dir(mods)}', [a for a, _ in left])
        show('Your settings, copied from the other VODKA folder', [a for a, _ in carried])
        extra = S.vise_copy(mods)
        show(f'Extra copy of VISE\'s file, renamed to {LOADER}{OFF} so that it does not load', [extra] if extra else [])
        if SET.get(edition) and not st.get('settings'): show('Settings of the plugin: nothing is given for free (put back when you switch or uninstall)', [os.path.join(S.plugin_dir(mods), INI)])
        show('Files of ANOTHER MOD, backed up and then replaced by one with its changes and ours', merged)
        for n, a in S.merge.CHOSEN.items():
            say(f'    You chose the version of {"the other mod" if a == "theirs" else "Leonida Outfitters"} for {S.merge.TITLES[n]}.')
        show('Files of ANOTHER MOD or an install by hand, backed up and then replaced', foreign, 'warn')
        if foreign: say('    Until you run Uninstall.bat, whatever put those files there may not work.')
        say(f'\n  Also written: {S.STATE} (what was installed) and the backups, both in your mods folder.')
        accept('Put these files in place?')
        closed()
        os.makedirs(mods, exist_ok=True)        # VISE runs without a mods folder; the pack's own files need one
        to = S.plugin_dir(mods)
        row = S.vise_rows_dir(mods)
        row_dir = at(mods, row) if row else None
        # On a fresh VISE folder the plugins folder is not there yet: our install makes it, so the write check for it
        # runs in its nearest folder that does exist (the parent), not in the folder about to be made.
        can_write(mods, os.path.join(game, 'pack'), to if os.path.isdir(to) else os.path.dirname(to),
                  *([row_dir if os.path.isdir(row_dir) else os.path.dirname(row_dir)] if row_dir else []))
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
            S.write_state(mods, st)
            if ini: ini_write(*ini)
            for k in ('unfinished', 'plugin_before'): st.pop(k, None)
            S.write_state(mods, st)
        S.log(f'plugin files copied: {len(plug)}, old ones removed: {len(old_plug)}, settings files moved along: {len(left)}')
    finally:
        S.log.echo = say
        clear(built)
    done(f'{S.edition_name(edition)} is installed for {S.layer_of(mods) or S.chosen_program or "the program of this mods folder"}:\n  {S.layer_root(mods)}')
    if has_page(edition):
        para(f'Start the game with that one{" and open " + S.wardrobe_row if S.wardrobe_row else ""}. If you also play with another one, run Install.bat again and',
             'choose it there: the wardrobe works only where it was installed.')
        if edition in S.WITH_STORES:
            para('Everything on those pages costs in-game money. The same pieces hang in the stores, and outfits can be found around Leonida;',
                 'the file outfit-places.md in this folder says where. This is an early version and will be updated.')
    else:
        para('Start the game with that one and visit a clothing store: our pieces hang beside the store\'s own. Outfits can be found around Leonida;',
             'the file outfit-places.md in this folder says where. This is an early version and will be updated.')
        say('If you also play with another program, run Install.bat again and choose it there.')
    say('Keep this folder: Uninstall.bat in it removes everything again.')
    for d, o in S.other_installs(game, mods):
        if retired(d): para('\nThe mod is also still in the old VODKA folder. AmericasLauncher does not start that one any more. Uninstall.bat removes it there too.')
        elif any(o['installed'].get(l, h) != h for l, h in st['installed'].items() if l.startswith('<game>/')):
            say(f'\nNote: it is also installed for {program(d, [mods])}, which uses the same clothing files in your game folder. Those are new now: '
                'run Install.bat again and choose that program, with the same version.', 'warn')
    for n in S.pause_notes + S.merge.notes(man): say(f'\nNote: {n}', 'warn')
    if S.native_mods_off(mods):
        if look.styled: say('\nIMPORTANT', 'warn')
        para(('' if look.styled else '\nIMPORTANT: ') + 'Native mods is switched off in VODKA, so ' + ('the wardrobe page would be empty' if has_page(edition) else 'the stores would not have our pieces') + '. Open the VODKA launcher, go to',
             'the Mods page and turn Native mods on before you start the game.')
    if S.nvidia(mods): switch_on(mods, edition)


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
    return sure + [path(mods, ADDED)], [p for n in ('common.rpf', 'data.rpf', 'script.rpf') for p in [path(mods, 'rpf', n)] if os.path.isfile(p)]


NO_LIST = ('Run Install.bat of the version you had, with the same choices, and then Uninstall.bat: the install writes a new list, and the uninstall works from it. '
           'If archives in mods\\rpf are still there after that and no other mod of yours uses them, move them out of that folder yourself.')
KEPT = f'\nThe files your other mods had before the install are in {S.BACKUPS} in your mods folder, without their names. Keep that folder.'


def uninstall():
    global begun
    look.steps('Prepare', 'Folders', 'Remove'); look.page('Prepare', 'Uninstall')
    say('Removes Leonida Outfitters and puts back every file it replaced. It shows the list of files before it does anything.\n')
    para('IMPORTANT: first take the added pieces off your character in the game, and save. If you play',
         'and save without Wardrobe Studio, the added pieces leave that save. The game\'s own clothes stay.',
         'Install it again and you can take the pieces again for free. In both Immersive versions you have to buy or find them again.')
    accept('Have you done that?')
    closed()
    look.page('Folders', 'Your folders')
    here = lambda d: os.path.isfile(os.path.join(d, S.STATE)) or bool(loaded_files(d)) or os.path.isfile(os.path.join(d, ADDED))
    found = [(w, d) for w, d in S.mods_candidates(search=True) if not (retired(d) and here(S.newer_vodka(d)))]      # the old VODKA folder goes with the new one
    mods = choose('Mods folder', found, 'Choose the program that runs the game', here,
                  'Wardrobe Studio was not installed here by this setup.', pick_program)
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
        j['rename'] = yes(f'Rename it to ...{AWAY}, so that it does not load? The file stays in its folder.')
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
    show('Deleted (Wardrobe Studio added them)', of('delete') + [p for j in jobs for p in j['mine']])
    show('Deleted, but the file from before cannot be put back: its backup is missing or damaged', of('lost'), 'warn')
    show('Renamed, so that they do not load', [p for j in jobs if j['rename'] for p in j['strange']])
    show('Stay in the game folder for the other program', kept)
    show('Stay as they are: something else changed them after the install', of('changed'), 'warn')
    if of('changed'): para('    They can still ask for clothing files that are gone after this. Install the mod they belong to again.',
                           '    If you do not know it, move these files out of their folder before you play.')
    say('\n  Kept: your settings (WardrobeStudio.ini and the other files the plugin wrote)'
        + (', and UiKit.dll and fonts, which ' + ', '.join(sorted(keep_kit)) + ' uses too.' if keep_kit else '.'))
    stale = {d for d, o in others for j in jobs for p, l in j['labs'].items() if l in shared and l in o['installed'] and os.path.isfile(p) and S.sha256(p) not in S.hashes(o, l)}
    accept('Do this now?')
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


def main():
    kind = sys.argv[1]
    look.start(plain='--plain' in sys.argv[2:] or S.wine())
    if not look.styled: say('Leonida Outfitters\n==================')
    S.setup_subst()
    S.log.open(os.path.join(ROOT, 'Install.log'), append=True)
    S.log.echo = lambda t: None
    S.log(f'---- {datetime.datetime.now():%Y-%m-%d %H:%M}')
    S.log.echo = say
    try:
        {'install': install, 'uninstall': uninstall}[kind]()
        return 0
    except S.Fail as e:
        S.log.echo = lambda t: None
        S.log(f'STOPPED: {e}')
        not_done(kind, 'Stopped.' if isinstance(e, Refused) else 'Failed.', 'title' if isinstance(e, Refused) else 'warn', f'{e}.', e.advice)
    except (KeyboardInterrupt, EOFError):
        S.log.echo = lambda t: None
        S.log('STOPPED: window closed or Ctrl+C')
        not_done(kind, 'Stopped.', 'title', '')
    except Exception as e:
        import traceback
        S.log.echo = lambda t: None
        S.log(traceback.format_exc())
        not_done(kind, 'Error', 'warn', f'{type(e).__name__}: {e}')
    finally: look.end()
    say('More detail is in Install.log, in this folder. It does not name your user folder, so you can post it.')
    return 1


if __name__ == '__main__':
    sys.exit(main())
