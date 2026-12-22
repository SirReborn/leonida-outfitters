"""Install.bat / Uninstall.bat of Wardrobe Studio: the double-click way to run setup.py.
    easy.py install | uninstall [--plain]
Finds the folders, asks, then checks, builds and installs. Everything it does is written to Install.log beside the
.bat files (folders only as <game>, <mods>). It ships no mod loader and does not care which one is there: ViceHook
and the copy that comes with Kerosene are both a file named ViceHook.dll in the mods folder; VISE 0.6.2 and newer has its own beside vodka.exe or
larp.exe, or in a folder `vise` there; in that last case the plugin goes to vise\\plugins (setup.py plugin_dir). How it looks on the screen is in look.py."""
import base64, datetime, os, re, shutil, subprocess, sys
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
SET = {S.IMMERSIVE: {('Shop', 'pages'): '0', ('AutoAdd', 'enabled'): '0'}}
NEED_GB = 2.5
OFF = '.vise-copy'                                                # no .dll at the end: the layer does not load it


class Refused(S.Fail):
    """The player answered no."""


stages = []                                                       # the stages of this run, in order
begun = False                                                     # True from the moment files are put in place or taken away
folder_made = False                                               # the player let us make the mods folder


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


def mods_folder():
    """Every layer on this PC, also one that has no loader yet (named as such), then "somewhere else"."""
    found = []
    say(f'Looking for the program you play GTA VI with, such as VODKA, LarpCity or LMB (up to {30 if S.wine() else 15} seconds)...')
    for w, d in S.mods_candidates(search=True):
        d = os.path.abspath(d)
        if (has_loader(d) or S.layer_of(d)) and not any(S.same(d, x) for x in found): found.append(d)
    d = None
    if found:
        of = lambda d: S.layer_of(d) or 'Another program'
        note = lambda d: '' if has_loader(d) else f'  (VISE {S.vise_old(d)}: needs an update)' if S.vise_old(d) else '  (no mod loader in it yet)'
        i = look.ask('Which one do you play with?' if len(found) > 1 else 'Found:',
                     [(of(d) + note(d), [d]) for d in found] + [('Somewhere else, or another program', [])])
        d = found[i] if i < len(found) else None
    else: say('It was not found by itself.')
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
        say()
        para('Your mods folder has both VISE and a real ViceHook.dll. They are two mod loaders and they compete:',
             'whichever starts first loads the mods. Wardrobe Studio puts its plugin in mods\\ for ViceHook, and VISE adds',
             'the Wardrobe Studio row. That works when ViceHook really starts (mods\\ViceHook.log is being written). If it does not,',
             'Wardrobe does nothing: remove ViceHook (the file ViceHook.dll in mods and its loader), run Install.bat again,',
             'and it is installed for VISE alone.')
        accept('Go on with the install?')
    if not S.layer_of(d):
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
    return d


def at(mods, rel): return os.path.normpath(os.path.join(mods, *rel.split('/')))


def shipped(mods, edition):
    """(source, path from the mods folder with /, target) of every plugin file of the zip that this version has."""
    src = os.path.join(ROOT, 'mods')
    for r, _, fs in os.walk(src):
        for f in fs:
            if any(f in names and e != edition for e, names in S.ONLY.items()): continue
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
        p = os.path.join(d, 'WardrobeStudio-write-test.tmp')
        try:
            open(p, 'w').close(); os.remove(p)
        except OSError:
            if S.wine(): raise S.Fail(f'the setup may not write to {d}. Make that folder writable for your user, then run this again')
            raise S.Fail(f'Windows does not let the setup write to {d}. Right-click the .bat file and choose '
                         '"Run as administrator"')


def accept(q):
    """Every stage says first what it will do; nothing happens without a yes."""
    if not yes(q): raise Refused('you answered no')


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
        if (n in made and h == S.sha256(made[n])) or st.get('plugin', {}).get(rel) == h: out[rel] = h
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
    for rel, h in st.get('plugin', {}).items():
        b = at(mods, rel)
        if rel.split('/')[0] in SHARED or rel in now: continue
        if os.path.isfile(b) and S.sha256(b) == h: out.append(b)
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


def plugin_record(mods, edition):
    """{path inside mods: sha256} of the zip's plugin files in place, so that any later version can update or remove them."""
    return {rel: S.sha256(b) for a, rel, b in shipped(mods, edition) if os.path.isfile(b) and S.sha256(a) == S.sha256(b)}


def has_page(edition): return edition != S.IMMERSIVE               # the free wardrobe, salon and tattoo pages of the pause menu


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
    os.replace(new, path)


def settings_on(mods, edition, st):
    """Sets what this version needs in the plugin's settings and gives what the state file has to know to undo it. A value is set
    once: what the player changes afterwards stays."""
    was = st.get('settings') or {}; want = SET.get(edition, {}); path = os.path.join(S.plugin_dir(mods), INI)
    new = [k for k in want if '.'.join(k) not in was.get('keys', {})]
    if not new: return was
    text, enc = ini_read(path); start = text; keys = dict(was.get('keys', {})); there = os.path.isfile(path)
    for k in new: text, old = ini_change(text, *k, want[k]); keys['.'.join(k)] = [old, want[k]]
    os.makedirs(os.path.dirname(path), exist_ok=True); ini_write(path, text, enc)
    out = {'keys': keys}
    if not was: out['before'] = base64.b64encode(start.encode(enc, 'surrogatepass')).decode() if there else None; out['ours'] = S.sha256(path)
    return out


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
    for top in {mods, S.plugin_dir(mods), at(mods, '../vise/plugins')}:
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
TIMES = {'stores': 12, 'inputs': 12, 'shop': 11, 'catalog': 11, 'awards': 4, 'prices': 11, 'text': 4, 'kits': 6, 'salon': 10, 'pause': 1, 'pool': 1,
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
        with open(os.path.join(d, S.STATE)) as f: return S.json.load(f).get('edition', S.EDITION)
    except (OSError, ValueError, AttributeError): return None


def choose_edition(versions):
    """(the version to install, the installed one the player was told about). Asked only when the download holds more than one."""
    if len(versions) < 2: return versions[0]['id'], None
    stage(stages[0], 'the version')
    ids = [v['id'] for v in versions]
    now = {installed_edition(d) for _, d in S.mods_candidates()} - {None}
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
    if not has_page(edition):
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
    say('  Takes:   one to three minutes (longer on a slow PC) and up to 2.5 GB of space. The folder is deleted again at the end.')
    accept('Build now?')
    shutil.rmtree(built, ignore_errors=True)
    free = shutil.disk_usage(ROOT).free / 1e9
    if free < NEED_GB: raise S.Fail(f'not enough free disk space here: {free:.1f} GB free, {NEED_GB} GB needed')
    try:
        os.makedirs(built)
        all_ = S.all_steps(edition)
        if look.styled: look.page('Build', 'Building from your own game files'); say('Ctrl+C stops it. Your game and mods folders are not touched yet.\n', 'dim')
        with look.Bar([TIMES.get(x[0], 2) for x in all_] + [1]) as bar:
            S.log.echo = progress(bar, edition)
            S.build(game, built, os.path.join(built, '_work'), False, mods, edition=edition)
            bar.step(len(all_) + 1, 'Menu icons')
            made = {} if not has_page(edition) else icons.make(game, os.path.join(built, '_work'), os.path.join(built, '_icons'))
        S.log.echo = lambda t: None

        stage('Install', 'put the files in place')
        state_p = os.path.join(mods, S.STATE)
        st = S.json.load(open(state_p)) if os.path.exists(state_p) else {}
        ours = st.get('installed', {})
        plan = S.targets(game, mods, built); plug = plugin_plan(mods, edition) + icon_plan(mods, made); old_plug = plugin_old(mods, st, edition); left = settings_left(mods)
        there = [(t, lab) for _, t, lab in plan if os.path.exists(t)]
        labs = {lab for _, _, lab in plan}
        gone = [os.path.normpath(S.lab_path(game, mods, l)) for l in ours if l not in labs]
        foreign = [t for t, lab in there if lab not in ours or S.sha256(t) != ours[lab]]
        was = installed_edition(mods)
        if was not in (None, edition): say(f'  Switches from {S.edition_name(was)} to {S.edition_name(edition)}.')
        show('New files', [t for _, t, _ in plan if not os.path.exists(t)] + [b for _, b, _, old in plug if not old])
        show('Files of an earlier Wardrobe Studio, updated', [t for t, _ in there if t not in foreign] + [b for _, b, _, old in plug if old])
        show('Files of an earlier Wardrobe Studio that this version no longer has, removed (or the file they replaced put back)', gone + old_plug)
        show(f'Your settings, moved to {S.plugin_dir(mods)}', [a for a, _ in left])
        extra = S.vise_copy(mods)
        show(f'Extra copy of VISE\'s file, renamed to {LOADER}{OFF} so that it does not load', [extra] if extra else [])
        if SET.get(edition) and not st.get('settings'): show('Settings of the plugin: nothing is given for free (put back when you switch or uninstall)', [os.path.join(S.plugin_dir(mods), INI)])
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
            S.install(game, mods, built, bool(foreign))
            if extra: os.replace(extra, extra + OFF); S.log(f'{LOADER} in mods was a copy of VISE\'s file: renamed to {LOADER}{OFF}')
            for a, b, _, _ in plug:
                os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copyfile(a, b)
            for b in old_plug: os.remove(b)
            for a, b in left: shutil.move(a, b)
            if old_plug: drop_empty(mods)
            new = S.json.load(open(state_p)); new['plugin'] = {**plugin_record(mods, edition), **(icon_record(mods, made, st) if has_page(edition) else {})}
            if was not in (None, edition): settings_off(mods, st); st.pop('settings', None)
            new['settings'] = settings_on(mods, edition, st); st = new
            if not st['settings']: del st['settings']
            with open(state_p, 'w') as f: S.json.dump(st, f, indent=1)
        S.log(f'plugin files copied: {len(plug)}, old ones removed: {len(old_plug)}, settings files moved along: {len(left)}')
    finally:
        S.log.echo = say
        shutil.rmtree(built, ignore_errors=True)
    done(f'{S.edition_name(edition)} is installed for {S.layer_of(mods) or S.chosen_program or "the program of this mods folder"}:\n  {S.layer_root(mods)}')
    if has_page(edition):
        para(f'Start the game with that one and open {S.wardrobe_row}. If you also play with another one, run Install.bat again and',
             'choose it there: the wardrobe works only where it was installed.')
    else:
        para('Start the game with that one and visit a clothing store: our pieces hang beside the store\'s own. Outfits can be found around Leonida;',
             'the file outfit-places.md in this folder says where. This is an early version and will be updated.')
        say('If you also play with another program, run Install.bat again and choose it there.')
    say('Keep this folder: Uninstall.bat in it removes everything again.')
    for n in S.pause_notes: say(f'\nNote: {n}', 'warn')
    if S.native_mods_off(mods):
        if look.styled: say('\nIMPORTANT', 'warn')
        para(('' if look.styled else '\nIMPORTANT: ') + 'Native mods is switched off in VODKA, so ' + ('the wardrobe page would be empty' if has_page(edition) else 'the stores would not have our pieces') + '. Open the VODKA launcher, go to',
             'the Mods page and turn Native mods on before you start the game.')


def uninstall():
    global begun
    look.steps('Prepare', 'Folders', 'Remove'); look.page('Prepare', 'Uninstall')
    say('Removes Leonida Outfitters and puts back every file it replaced. It shows the list of files before it does anything.\n')
    para('IMPORTANT: first take the added pieces off your character in the game, and save. If you play',
         'and save without Wardrobe Studio, the added pieces leave that save. The game\'s own clothes stay.',
         'Install it again and you can take the pieces again for free. In the Immersive version you have to buy or find them again.')
    accept('Have you done that?')
    closed()
    look.page('Folders', 'Your folders')
    state = lambda d: os.path.join(d, S.STATE)
    mods = choose('Mods folder', S.mods_candidates(search=True), 'Choose the program that runs the game', lambda d: os.path.isfile(state(d)),
                  'Wardrobe Studio was not installed here by this setup.', pick_program)
    st = S.json.load(open(state(mods))); game = st.get('game')
    if not game or not os.path.isfile(os.path.join(game, S.EXE)): game = game_folder(mods)
    S.setup_subst(game=game, mods=mods)
    S.log(f'{S.SETUP_VERSION}: easy uninstall')
    # plugin files: only those that are still exactly ours; the settings stay
    tops = {mods, S.plugin_dir(mods), at(mods, '../vise/plugins')}
    mine = []
    for a, rel, b in shipped(mods, st.get('edition', S.EDITION)):
        if os.path.isfile(b) and S.sha256(a) == S.sha256(b): mine.append(b)
    for rel, h in st.get('plugin', {}).items():       # installed by another version than this zip
        b = at(mods, rel)
        if os.path.isfile(b) and S.sha256(b) == h and b not in mine: mine.append(b)
    path = lambda lab: os.path.normpath(S.lab_path(game, mods, lab))
    mine += world_files(mods, mine)
    others = kit_users(mods, mine + [path(l) for l in st['installed']])
    if others:                                        # shared files of other mods stay
        for s in SHARED: mine = [b for b in mine if not (b + os.sep).startswith(at(mods, s) + os.sep)]
    look.page('Remove', 'Remove these files')
    show('Put back from the backup', [path(l) for l in st['installed'] if l in st['backed_up']])
    show('Deleted (Wardrobe Studio added them)', [path(l) for l in st['installed'] if l not in st['backed_up']] + mine)
    say('\n  Kept: your settings (WardrobeStudio.ini and the other files the plugin wrote)'
        + (', and UiKit.dll and fonts, which ' + ', '.join(sorted({os.path.basename(p) for p in others})) + ' uses too.' if others else '.'))
    accept('Do this now?')
    closed()
    can_write(mods, os.path.join(game, 'pack'))
    S.log.echo = lambda t: None
    say('\nRemoving. Do not close this window.')
    with look.no_stop():
        begun = True
        settings_off(mods, st)
        S.uninstall(game, mods)
        for b in mine: os.remove(b)
        drop_empty(mods)
    S.log.echo = say
    left = os.path.exists(state(mods))
    done('Leonida Outfitters is removed and the files it replaced are back.' if not left else
         'But some files were changed by something else after the install and were left alone. They are named in Install.log.')
    for d in tops:
        if os.path.isfile(os.path.join(d, PLUGIN)): say(f'{PLUGIN} is from another version and was left in {d}: delete it by hand.')


def not_done(kind, word, tone, why, advice=''):
    """The end of a run that stopped: why, and what that means for the player's files."""
    if look.styled:
        look.closing(word, tone)
        if why: say(why[0].upper() + why[1:])
    else: say('\n' + ('STOPPED' if word != 'Error' else 'STOPPED by an error') + (f': {why}' if why else '.'))
    if advice: say(advice)
    if begun: say('Some files may already be ' + ('in place. Run Install.bat again to finish.' if kind == 'install' else 'removed or put back. Run Uninstall.bat again to finish.'), 'warn')
    elif not re.search('(nothing|not) (was )?changed', why + advice, re.I):
        say(f'Nothing was {"installed" if kind == "install" else "removed"} or changed.' + (' Only the mods folder you asked for was made.' if folder_made else ''))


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
