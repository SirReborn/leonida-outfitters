"""Install.bat / Uninstall.bat of Wardrobe Studio: the double-click way to run setup.py.
    easy.py install | uninstall
Finds the folders, asks, then checks, builds and installs. Everything it does is written to Install.log beside the
.bat files (folders only as <game>, <mods>). It ships no mod loader and does not care which one is there: ViceHook
and the copy that comes with Kerosene are both a file named ViceHook.dll in the mods folder; VISE 0.6.2 and newer has its own beside vodka.exe or
larp.exe, or in a folder `vise` there; in that last case the plugin goes to vise\\plugins (setup.py plugin_dir)."""
import datetime, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import setup as S

LOADER, PLUGIN = 'ViceHook.dll', 'WardrobeStudio.asi'
SET = ('Reborn.asi', 'AnimMenu.asi', 'WorldBuilder.asi')        # they share UiKit.dll and fonts with us
SHARED = ('UiKit.dll', 'fonts')
SETTINGS = ('WardrobeStudio.ini', 'wardrobe_locations.json', 'WardrobeStudio_notkept.txt', 'WardrobeStudio_body.txt')  # the plugin writes them beside itself
NEED_GB = 2.5
OFF = '.vise-copy'                                                # no .dll at the end: the layer does not load it


def say(t=''): print(t, flush=True)


def yes(q):
    while True:
        a = input(q + ' [y/n] ').strip().lower()
        if a in ('y', 'yes'): return True
        if a in ('n', 'no'): return False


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
    if os.path.isdir(f):                                          # a typed folder: the known program in it, or beside it for mods
        if os.path.basename(f).lower() == 'mods': f = os.path.dirname(f)
        f = next((p for n in ('vodka.exe', 'vodka-znver5.exe', 'larp.exe', 'larp-znver5.exe', 'bin/larp.exe', 'bin/larp-znver5.exe')
                  for p in [os.path.join(f, *n.split('/'))] if os.path.isfile(p)), f)
    d, looked = S.mods_look(f)
    if f.lower().endswith('.exe') and d: S.chosen_program = os.path.basename(f)
    if not d:
        if not f: say('  Nothing was chosen.')
        elif looked:
            say(f'  {os.path.basename(f)} has no mods folder. These folders are not there:')
            for m in looked: say(f'    {m}')
            say('  If that program only opens another one, choose the one that runs the game. If it is the right one, its mods folder')
            say('  is made when you install VISE or ViceHook for it: do that first.')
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
            if input('Press Enter when VISE is updated, or type n to stop. ').strip().lower() in ('n', 'no'): return False
            if S.vise_old(d): say(f'  It is still VISE {S.vise_old(d)}.')
            elif not has_loader(d): say('  No VISE was found there. Run its installer again.')
        say('  Mod loader found.')
        return True
    say(f'\nThere is no mod loader in this folder yet:\n  {d}')
    say(f'Wardrobe Studio needs one to load: the file {LOADER}, or VISE {S.VISE_BEST} beside the program that runs the game.')
    say(f'It is not part of this download; get it from your mod loader\'s page. VISE {S.VISE_BEST}: {S.VISE_PAGE}')
    say(f'Do not copy the {LOADER} that is beside the program that runs the game, or in a folder named vise: it belongs to VISE and does not work in the mods folder.')
    if not yes('Open this folder now, so you can put it in?' + ('' if os.path.isdir(d) else ' (The folder is created first.)')): return False
    os.makedirs(d, exist_ok=True)
    try:
        os.startfile(d)
        say(f'The folder is open in a window. Copy {LOADER} into it.')
    except OSError:
        say(f'Copy {LOADER} into that folder.')
    while not has_loader(d):
        if input('Press Enter when it is in, or type n to stop. ').strip().lower() in ('n', 'no'): return False
        if S.vise_copy(d): say(f'  This {LOADER} belongs to VISE and does not work here. Delete it, then put in the one from the ViceHook page, or install VISE completely.')
        elif not has_loader(d): say(f'  {LOADER} is not there yet. It must be directly in that folder, not in a folder inside it.')
    say('  Mod loader found.')
    return True


def mods_folder():
    """Every layer on this PC, also one that has no loader yet (named as such), then "somewhere else"."""
    found = []
    say(f'Looking for the program you play GTA VI with, such as VODKA, LarpCity or LMB (up to {30 if S.wine() else 15} seconds)...')
    for w, d in S.mods_candidates(search=True):
        d = os.path.abspath(d)
        if (has_loader(d) or S.layer_of(d)) and not any(S.same(d, x) for x in found): found.append(d)
    if found: say('Which one do you play with?' if len(found) > 1 else 'Found:')
    else: say('It was not found by itself.')
    for i, d in enumerate(found, 1):
        say(f'  {i}. {S.layer_of(d) or "Another program"}{"" if has_loader(d) else f"  (VISE {S.vise_old(d)}: needs an update)" if S.vise_old(d) else "  (no mod loader in it yet)"}\n     {d}')
    n = len(found) + 1
    d = None
    if found:
        say(f'  {n}. Somewhere else, or another program')
        while True:
            a = input('Type the number: ').strip()
            if a.isdigit() and 1 <= int(a) <= n: break
        if int(a) < n: d = found[int(a) - 1]
    while not d:
        if S.wine(): say('Name the Windows program (.exe) that runs the game, for example /home/me/Games/VODKA/vodka.exe.')
        else: say('In the window that opens, choose the program (.exe) that runs the game, for example vodka.exe or larp.exe.')
        say('It is fine to choose ViceHook.dll instead, if you know where it is.')
        d = pick_program('Choose the program that runs the game')
        if not d:
            if not yes('Choose again?'): raise S.Fail('no mods folder was chosen')
    if not has_loader(d) and not add_loader(d):
        if S.vise_old(d): raise S.Fail(f'your VISE is version {S.vise_old(d)}, and Wardrobe Studio needs {S.VISE_MIN} or newer. Install VISE {S.VISE_BEST} ({S.VISE_PAGE}), then run this again')
        raise S.Fail(f'there is no mod loader ({LOADER}) in the mods folder, and no VISE {S.VISE_MIN} or newer. Install one of them for the program you play with (of VISE, take {S.VISE_BEST}), then run this again. Do not copy the files of Wardrobe Studio by hand: without this setup the wardrobe page stays empty')
    v = S.vise_dir(d); to = S.plugin_dir(d)
    say(f'Mod loader: {S.loader_of(d)}')
    if v and not S.vise_old(d) and S.loader_of(d) == 'ViceHook':
        say('\nYour mods folder has both VISE and a real ViceHook.dll. They are two mod loaders and they compete:')
        say('whichever starts first loads the mods. Wardrobe Studio puts its plugin in mods\\ for ViceHook, and VISE adds')
        say('the Wardrobe row. That works when ViceHook really starts (mods\\ViceHook.log is being written). If it does not,')
        say('Wardrobe does nothing: remove ViceHook (the file ViceHook.dll in mods and its loader), run Install.bat again,')
        say('and it is installed for VISE alone.')
        accept('Go on with the install?')
    if not S.layer_of(d):
        say('\nWardrobe Studio was not tested with this program. It has a mod loader, so it should work.')
        accept('Install for it anyway?')
    if S.vise_copy(d):
        say(f'The {LOADER} in your mods folder is a copy of VISE\'s own file. With it there, the Wardrobe row in the pause menu')
        say('only resumes the game. Stage 3 takes it out; VISE keeps its own.')
    if to != os.path.abspath(d): say(f'The plugin itself goes into the plugins folder of VISE:\n  {to}')
    for o in [d] + ([os.path.join(v, 'plugins')] if v else []):
        twice = os.path.join(o, PLUGIN)
        if os.path.normcase(os.path.abspath(o)) == os.path.normcase(to) or not os.path.isfile(twice) or recorded(d, twice): continue
        raise S.Fail(f'{PLUGIN} is also in another folder that is loaded, so it would load twice. Delete this file, then run this again:\n  {twice}')
    return d


def at(mods, rel): return os.path.normpath(os.path.join(mods, *rel.split('/')))


def shipped(mods):
    """(source, path from the mods folder with /, target) of every plugin file of the zip."""
    src = os.path.join(ROOT, 'mods')
    for r, _, fs in os.walk(src):
        for f in fs:
            a = os.path.join(r, f); rel = S.place(mods, os.path.relpath(a, src).replace(os.sep, '/'))
            yield a, rel, at(mods, rel)


def recorded(mods, path):
    """True when an earlier setup put this file there and it is unchanged: this setup then removes it itself."""
    p = os.path.join(mods, S.STATE)
    if not os.path.isfile(p): return False
    with open(p) as f: st = S.json.load(f)
    return any(os.path.normcase(at(mods, rel)) == os.path.normcase(os.path.abspath(path)) and S.sha256(path) == h for rel, h in st.get('plugin', {}).items())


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
        say(f'More than one {what.lower()} was found:')
        for i, (w, d) in enumerate(uniq, 1): say(f'  {i}. {d}')
        say(f'  {len(uniq) + 1}. Another folder')
        while True:
            a = input('Type the number: ').strip()
            if a.isdigit() and 1 <= int(a) <= len(uniq) + 1: break
        if int(a) <= len(uniq): return uniq[int(a) - 1][1]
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
        input('The game is running. Close it, then press Enter. ')


def can_write(*dirs):
    for d in dirs:
        p = os.path.join(d, 'WardrobeStudio-write-test.tmp')
        try:
            open(p, 'w').close(); os.remove(p)
        except OSError:
            if S.wine(): raise S.Fail(f'the setup may not write to {d}. Make that folder writable for your user, then run this again')
            raise S.Fail(f'Windows does not let the setup write to {d}. Right-click the .bat file and choose '
                         '"Run as administrator"')


def accept(q):
    """Every stage says first what it will do; nothing happens without a yes."""
    if not yes(q): raise S.Fail('you answered no, so nothing more was changed')


def kit_version(path):
    """The version text inside a UiKit.dll, "1.1.2" as (1, 1, 2); () when it has none. The time stamp of the file says
    nothing: our builds have a checksum in its place."""
    with open(path, 'rb') as f: m = re.search(rb'\0(\d+)\.(\d+)\.(\d+)\0', f.read())
    return tuple(int(x) for x in m.groups()) if m else ()


def plugin_plan(mods):
    """(source, target, path inside mods, is there already) of the zip's mods files that have to be copied. A UiKit.dll
    of a newer mod of the set stays; fonts only when missing."""
    plan = []
    for a, rel, b in shipped(mods):
        there = os.path.exists(b)
        if there:
            if S.sha256(a) == S.sha256(b): continue
            if rel.startswith('fonts'): continue
            if rel == 'UiKit.dll' and kit_version(b) > kit_version(a): continue
        plan.append((a, b, rel, there))
    return plan


def plugin_old(mods, st):
    """Plugin files an earlier version put there, still unchanged, that this version no longer has there."""
    out = []; now = {rel for _, rel, _ in shipped(mods)}
    for rel, h in st.get('plugin', {}).items():
        b = at(mods, rel)
        if rel.split('/')[0] in SHARED or rel in now: continue
        if os.path.isfile(b) and S.sha256(b) == h: out.append(b)
    return out


def settings_left(mods):
    """(from, to) of the player's settings and studio spots that an earlier version left in another folder than the one the
    plugin goes into now. The plugin reads them only beside itself. One that is already there is never replaced."""
    to = S.plugin_dir(mods); out = []
    for d in (mods, at(mods, '../vise/plugins'), at(mods, '../plugins')):
        if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(to)): continue
        for f in SETTINGS:
            a, b = os.path.join(d, f), os.path.join(to, f)
            if os.path.isfile(a) and not os.path.exists(b) and b not in [x[1] for x in out]: out.append((a, b))
    return out


def plugin_record(mods):
    """{path inside mods: sha256} of the zip's plugin files in place, so that any later version can update or remove them."""
    return {rel: S.sha256(b) for a, rel, b in shipped(mods) if os.path.isfile(b) and S.sha256(a) == S.sha256(b)}


def drop_empty(mods):
    """The folders of our pictures and fonts, when nothing is left in them."""
    for top in {mods, S.plugin_dir(mods), at(mods, '../vise/plugins')}:
        for d in ('WardrobeStudio/logos', 'WardrobeStudio', 'fonts'):
            d = os.path.join(top, d)
            if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)


def show(title, paths):
    """The files of one kind, by folder; a folder with many files of ours (pictures) as one line."""
    if not paths: return
    say(f'\n  {title}:')
    by = {}
    for p in paths: by.setdefault(os.path.dirname(p), []).append(os.path.basename(p))
    for d in sorted(by):
        say(f'    {d}')
        if len(by[d]) > 30: say(f'      {len(by[d])} files')
        else:
            for f in sorted(by[d]): say(f'      {f}')


def progress(t):
    """Only the step titles of the build reach the window; the rest is in the log."""
    if t.startswith('== '):
        i, title = t[3:].split('. ', 1)
        say(f'  Step {i} of {len(S.all_steps())}: {title}')


def install():
    say('Installs Wardrobe Studio in 3 stages. Each stage tells you what it will do and waits for your yes.')
    say('  1. Find your mods folder and your game folder.      Changes nothing.')
    say('  2. Build the new files from your copy of the game.  Writes only inside this folder.')
    say('  3. Put the files in place.                          Shows the list of files first.')
    say('It does not go online, and Uninstall.bat undoes it. The code is readable: setup\\easy.py and setup\\setup.py.\n')
    accept('Start?')
    closed()

    say('\n--- Stage 1 of 3: your folders ---')
    mods = mods_folder()
    game = game_folder(mods)
    built = os.path.join(ROOT, '_built')
    S.setup_subst(game=game, mods=mods, out=built, work=os.path.join(built, '_work'))
    S.log(f'{S.SETUP_VERSION}: easy install')

    say('\n--- Stage 2 of 3: build the files ---')
    say('  Reads:   your game files (it does not change them) and checks that your game version is supported.')
    say(f'  Writes:  a temporary folder, {built}')
    say('  Takes:   about a minute (longer on a slow PC) and up to 2.5 GB of space. The folder is deleted again at the end.')
    accept('Build now?')
    shutil.rmtree(built, ignore_errors=True)
    free = shutil.disk_usage(ROOT).free / 1e9
    if free < NEED_GB: raise S.Fail(f'not enough free disk space here: {free:.1f} GB free, {NEED_GB} GB needed')
    S.log.echo = progress
    try:
        os.makedirs(built)
        S.build(game, built, os.path.join(built, '_work'), False, mods)
        S.log.echo = lambda t: None

        say('\n--- Stage 3 of 3: put the files in place ---')
        state_p = os.path.join(mods, S.STATE)
        st = S.json.load(open(state_p)) if os.path.exists(state_p) else {}
        ours = st.get('installed', {})
        plan = S.targets(game, mods, built); plug = plugin_plan(mods); old_plug = plugin_old(mods, st); left = settings_left(mods)
        there = [(t, lab) for _, t, lab in plan if os.path.exists(t)]
        labs = {lab for _, _, lab in plan}
        gone = [os.path.normpath(S.lab_path(game, mods, l)) for l in ours if l not in labs]
        foreign = [t for t, lab in there if lab not in ours or S.sha256(t) != ours[lab]]
        show('New files', [t for _, t, _ in plan if not os.path.exists(t)] + [b for _, b, _, old in plug if not old])
        show('Files of an earlier Wardrobe Studio, updated', [t for t, _ in there if t not in foreign] + [b for _, b, _, old in plug if old])
        show('Files of an earlier Wardrobe Studio that this version no longer has, removed (or the file they replaced put back)', gone + old_plug)
        show(f'Your settings and studio spots, moved to {S.plugin_dir(mods)}', [a for a, _ in left])
        extra = S.vise_copy(mods)
        show(f'Extra copy of VISE\'s file, renamed to {LOADER}{OFF} so that it does not load', [extra] if extra else [])
        show('Files of ANOTHER MOD or an install by hand, backed up and then replaced', foreign)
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
        S.install(game, mods, built, bool(foreign))
        if extra: os.replace(extra, extra + OFF); S.log(f'{LOADER} in mods was a copy of VISE\'s file: renamed to {LOADER}{OFF}')
        for a, b, _, _ in plug:
            os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copyfile(a, b)
        for b in old_plug: os.remove(b)
        for a, b in left: shutil.move(a, b)
        if old_plug: drop_empty(mods)
        st = S.json.load(open(state_p)); st['plugin'] = plugin_record(mods)
        with open(state_p, 'w') as f: S.json.dump(st, f, indent=1)
        S.log(f'plugin files copied: {len(plug)}, old ones removed: {len(old_plug)}, settings files moved along: {len(left)}')
    finally:
        S.log.echo = say
        shutil.rmtree(built, ignore_errors=True)
    say(f'\nDONE. Wardrobe Studio is installed for {S.layer_of(mods) or S.chosen_program or "the program of this mods folder"}:\n  {S.layer_root(mods)}')
    say(f'Start the game with that one and open {S.wardrobe_row}. If you also play with another one, run Install.bat again and')
    say('choose it there: the wardrobe works only where it was installed.')
    say('Keep this folder: Uninstall.bat in it removes Wardrobe Studio again.')
    for n in S.pause_notes: say(f'\nNote: {n}')
    if S.native_mods_off(mods):
        say('\nIMPORTANT: Native mods is switched off in VODKA, so the wardrobe page would be empty. Open the VODKA launcher, go to')
        say('the Mods page and turn Native mods on before you start the game.')


def uninstall():
    say('Removes Wardrobe Studio and puts back every file it replaced. It shows the list of files before it does anything.\n')
    say('IMPORTANT: first take the added pieces off your character in the game, and save. If you play')
    say('and save without Wardrobe Studio, the added pieces leave that save. The game\'s own clothes stay.')
    say('Install it again and you can take the pieces again for free.')
    accept('Have you done that?')
    closed()
    state = lambda d: os.path.join(d, S.STATE)
    mods = choose('Mods folder', S.mods_candidates(search=True), 'Choose the program that runs the game', lambda d: os.path.isfile(state(d)),
                  'Wardrobe Studio was not installed here by this setup.', pick_program)
    st = S.json.load(open(state(mods))); game = st.get('game')
    if not game or not os.path.isfile(os.path.join(game, S.EXE)): game = game_folder(mods)
    S.setup_subst(game=game, mods=mods)
    S.log(f'{S.SETUP_VERSION}: easy uninstall')
    # plugin files: only those that are still exactly ours; settings and studio spots stay
    tops = {mods, S.plugin_dir(mods), at(mods, '../vise/plugins')}
    others = [m for m in SET if any(os.path.isfile(os.path.join(d, m)) for d in tops)]
    mine = []
    for a, rel, b in shipped(mods):
        if rel.split('/')[0] in SHARED and others: continue
        if os.path.isfile(b) and S.sha256(a) == S.sha256(b): mine.append(b)
    for rel, h in st.get('plugin', {}).items():       # installed by another version than this zip
        b = at(mods, rel)
        if rel.split('/')[0] in SHARED and others: continue
        if os.path.isfile(b) and S.sha256(b) == h and b not in mine: mine.append(b)
    path = lambda lab: os.path.normpath(S.lab_path(game, mods, lab))
    show('Put back from the backup', [path(l) for l in st['installed'] if l in st['backed_up']])
    show('Deleted (Wardrobe Studio added them)', [path(l) for l in st['installed'] if l not in st['backed_up']] + mine)
    say('\n  Kept: your settings and studio spots (WardrobeStudio.ini, wardrobe_*.json)'
        + (', and UiKit.dll and fonts, which your other mods of the set use.' if others else '.'))
    accept('Do this now?')
    closed()
    can_write(mods, os.path.join(game, 'pack'))
    S.log.echo = lambda t: None
    S.uninstall(game, mods)
    S.log.echo = say
    for b in mine: os.remove(b)
    drop_empty(mods)
    for d in tops:
        if os.path.isfile(os.path.join(d, PLUGIN)): say(f'{PLUGIN} is from another version and was left in {d}: delete it by hand.')
    if os.path.exists(state(mods)):
        say('\nDONE, but some files were changed by something else after the install and were left alone. They are named in Install.log.')
    else: say('\nDONE. Wardrobe Studio is removed and the files it replaced are back.')


def main():
    say('Wardrobe Studio\n===============')
    S.setup_subst()
    S.log.open(os.path.join(ROOT, 'Install.log'), append=True)
    S.log.echo = lambda t: None
    S.log(f'---- {datetime.datetime.now():%Y-%m-%d %H:%M}')
    S.log.echo = say
    try:
        {'install': install, 'uninstall': uninstall}[sys.argv[1]]()
        return 0
    except S.Fail as e:
        S.log.echo = lambda t: None
        S.log(f'STOPPED: {e}')
        say(f'\nSTOPPED: {e}.' + (f'\n{e.advice}\n' if e.advice else ''))
    except (KeyboardInterrupt, EOFError):
        S.log.echo = lambda t: None
        S.log('STOPPED: window closed or Ctrl+C')
        say('\nSTOPPED.')
    except Exception as e:
        import traceback
        S.log.echo = lambda t: None
        S.log(traceback.format_exc())
        say(f'\nSTOPPED by an error: {type(e).__name__}: {e}')
    say('More detail is in Install.log, in this folder. It does not name your user folder, so you can post it.')
    return 1


if __name__ == '__main__':
    sys.exit(main())
