"""How Install.bat and Uninstall.bat look: header, step line, choices with the arrow keys, one progress bar.
Only the console and the Python of the download, nothing else. When colors or keys do not work here (output to a file, Linux / Wine,
an old console) everything is plain text with numbered questions. To force that: "Install.bat --plain", or WS_PLAIN=1.
Nothing of this goes into Install.log. Color never says something alone: marks and words do, for consoles with 16 colors."""
import ctypes, os, re, signal, sys, textwrap, threading, time, unicodedata

NAME = 'LEONIDA OUTFITTERS'                                       # the product name in the header: only here
GAME = 'for GTA VI'
PINK, TEAL, DIM = '38;2;255;110;160', '38;2;90;215;205', '38;2;140;140;150'     # the rest has the console's own text color
TONES = {None: '', 'title': '1', 'dim': DIM, 'good': '1;' + TEAL, 'warn': '1;' + PINK}
PAD = '   '
styled = False
BLOCK, LIGHT, LINE = '\u2588', '\u2591', '\u2500'
_steps, _blank = [], False                                       # _blank: the last line on the screen is empty


class Stop(KeyboardInterrupt):
    """Esc or Ctrl+C at a question."""


# ------------------------------------------------------------------------------------------------ which of the two modes
def _console():
    """True when input and output are a real console that takes color and cursor codes (they are switched on here)."""
    k = ctypes.windll.kernel32
    k.GetStdHandle.restype = ctypes.c_void_p
    m = ctypes.c_uint(); h = [ctypes.c_void_p(k.GetStdHandle(n)) for n in (-10, -11)]
    if not k.GetConsoleMode(h[0], ctypes.byref(m)) or not k.GetConsoleMode(h[1], ctypes.byref(m)): return False
    if not k.SetConsoleMode(h[1], m.value | 1 | 4): return False
    global BLOCK, LIGHT, LINE
    if k.GetConsoleOutputCP() in (932, 936, 949, 950): BLOCK, LIGHT, LINE = '#', '.', '-'      # these glyphs are two cells wide there
    return True


def start(plain=False):
    """Decides the mode once, at the start."""
    global styled
    styled = False
    if plain or os.environ.get('WS_PLAIN', '0') not in ('', '0') or os.environ.get('NO_COLOR'): return
    try: styled = bool(sys.stdin.isatty() and sys.stdout.isatty() and _console())
    except Exception: styled = False                              # no Windows console functions, no output at all: plain


def end():
    global _blank
    _blank = False
    if styled: _out('\x1b[0m\x1b[?25h')


# -------------------------------------------------------------------------------------------------------------- output
def _out(t): sys.stdout.write(t); sys.stdout.flush()


def _size():
    try: c, r = os.get_terminal_size(sys.stdout.fileno())
    except (OSError, ValueError, AttributeError): c, r = 100, 30
    return max(c, 40), max(r, 10)


def _ink(tone, t):
    code = TONES.get(tone, tone)
    return f'\x1b[{code}m{t}\x1b[0m' if code and t else t


def _cells(t): return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in t)


def _wrap(t):
    """Prose is wrapped at the window's width, keeping its indent; a path is left whole, so that it can be copied."""
    w = min(_size()[0], 104) - len(PAD) - 1
    if _cells(t) <= w or ':\\' in t or t.lstrip().startswith('/'): return [t]
    lead = re.match(r'\s*\d\. |\s+\w+: +|\s*', t)[0]
    return textwrap.wrap(t.strip(), w, initial_indent=re.match(r'\s*', t)[0], subsequent_indent=' ' * len(lead),
                         break_long_words=False, break_on_hyphens=False) or ['']


def say(t='', tone=None):
    if not styled: print(t, flush=True); return
    global _blank
    for x in [x for l in str(t).split('\n') for x in _wrap(l)]:
        if x or not _blank: _out((PAD + _ink(tone, x) if x else '') + '\n')         # never two empty lines
        _blank = not x


def para(*lines):
    """Lines that belong together: as they are in plain mode, one paragraph wrapped to the window otherwise."""
    if styled: say(' '.join(lines))
    else:
        for l in lines: say(l)


def steps(*names): _steps[:] = names


def page(step=None, title=None, done=False):
    """A new screen: header, the step line with `step` marked, a title. Styled mode only. (What was there stays in the scroll-back.)"""
    global _blank
    if not styled: return
    at = _steps.index(step) if step else len(_steps) if done else -1
    bits = [_ink('good', f'[{i + 1} {n}]') if i == at else _ink(TEAL if i < at else DIM, f'{i + 1} {n}') for i, n in enumerate(_steps)]
    _out('\x1b[0m\x1b[2J\x1b[H\n' + PAD + _ink('warn', NAME) + _ink('dim', '   ' + GAME) + '\n'
         + PAD + _ink('dim', f'  {LINE}  ').join(bits) + '\n' + PAD + _ink('dim', LINE * min(62, _size()[0] - len(PAD) - 1)) + '\n\n')
    _blank = True
    if title: say(title, 'title'); say()


def closing(word, tone):
    """The end of a run that did not finish: a line and one word, below what is on the screen."""
    _out('\x1b[0m\n' + PAD + _ink('dim', LINE * min(62, _size()[0] - len(PAD) - 1)) + '\n'); say(word, tone)


# ----------------------------------------------------------------------------------------------------------------- keys
def read_key():
    """'up', 'down', 'enter', 'esc', 'stop' (Ctrl+C) or the character. The tests put their own in its place."""
    import msvcrt
    k = msvcrt.getwch()
    if k in '\x00\xe0': return {'H': 'up', 'P': 'down'}.get(msvcrt.getwch(), '')
    return {'\r': 'enter', '\n': 'enter', '\x1b': 'esc', '\x03': 'stop'}.get(k, k.lower())


def forget_keys():
    """A key pressed before the question was there is no answer to it."""
    import msvcrt
    while msvcrt.kbhit(): msvcrt.getwch()


def _key():
    k = read_key()
    if k in ('esc', 'stop'): raise Stop
    return k


def ask(title, options, at=None, notes=(), letters='', hint=None):
    """One of `options` [(name, [lines])]: its number from 0. at: the one that is marked at the start; None = none, so that Enter
    alone answers nothing. letters: a key for each option, beside the numbers. Esc and Ctrl+C raise Stop."""
    if not styled:
        if title: say(title)
        for i, (n, ls) in enumerate(options, 1):
            say(f'  {i}. {n}')
            for l in ls: say(f'     {l}')
        for l in notes: say(l)
        while True:
            a = input('Type the number: ' if at is None else f'Type the number, or press Enter for {at + 1}: ').strip()
            if not a and at is not None: return at
            if a.isdecimal() and 1 <= int(a) <= len(options): return int(a) - 1
    hint = hint or f'Up / Down or 1 to {len(options)} to move, Enter to choose, Esc to stop.'

    def draw():
        out = []
        if title: out += [_ink('title', l) for l in _wrap(title)] + ['']
        for i, (n, ls) in enumerate(options):
            on = i == at
            out.append(_ink('good' if on else None, ('> ' if on else '  ') + (n if letters else f'{i + 1}  {n}')))
            out += [_ink(None if on else 'dim', '     ' + x) for l in ls for x in _wrap(l)]
            if ls: out.append('')
        if out[-1]: out.append('')
        return out + [_ink('dim', x) for l in [hint, *notes] for x in _wrap(l)]

    def rows(ls, cols): return sum(max(1, -(-_cells(re.sub(r'\x1b\[[\d;?]*[A-Za-z]', '', PAD + l)) // cols)) for l in ls)
    forget_keys(); seen = None
    try:
        _out('\x1b[?25l')
        while True:
            size = _size(); ls = draw(); n = rows(ls, size[0])
            if n >= size[1] - 1:                                  # too long to be drawn over: once, and a typed number
                if seen: _out('\n')
                _out('\x1b[?25h' + ''.join(PAD + l + '\n' for l in ls[:-1 - len(notes)]))
                while True:
                    a = input(PAD + 'Type the number, then press Enter: ').strip().lower()
                    if a.isdecimal() and 1 <= int(a) <= len(options): return int(a) - 1
                    if a and a in letters: return letters.index(a)
            if seen and seen[0] == size: _out(f'\x1b[{seen[1]}A\r\x1b[J')          # window size changed: draw a new one below
            _out(''.join(PAD + l + '\n' for l in ls)); seen = size, n
            k = _key()
            if k == 'enter' and at is not None:
                _out(f'\x1b[{n}A\r\x1b[J' if _size() == size else '')
                say((f'{title}  ' if title else '') + options[at][0], 'dim')
                return at
            if k == 'up': at = len(options) - 1 if at is None else (at - 1) % len(options)
            elif k == 'down': at = 0 if at is None else (at + 1) % len(options)
            elif k and k in letters: at = letters.index(k)
            elif k.isdecimal() and 1 <= int(k) <= len(options): at = int(k) - 1
    finally: _out('\x1b[?25h')


def yes(q):
    if not styled:
        while True:
            a = input(q + ' [y/n] ').strip().lower()
            if a in ('y', 'yes'): return True
            if a in ('n', 'no'): return False
    say()
    return ask(q, [('Yes', []), ('No', [])], letters='yn', hint='Y or N (or Up / Down), then Enter. Esc to stop.') == 0


def wait(plain, text, no=False):
    """Waits for Enter. no: the player can also give up (n, Esc): False. Without it Esc stops."""
    if not styled: return input(plain).strip().lower() not in (('n', 'no') if no else ())
    say(); say(text, 'title'); say('Enter to go on, Esc to stop.', 'dim'); forget_keys()
    while True:
        k = read_key()
        if k == 'enter': return True
        if k == 'stop' or (k == 'esc' and not no): raise Stop
        if no and k in ('esc', 'n'): return False


class no_stop:
    """While files are put in place Ctrl+C does nothing: half an install would be worse."""
    def __enter__(s): s.old = signal.signal(signal.SIGINT, lambda *a: None)
    def __exit__(s, *a): signal.signal(signal.SIGINT, s.old)


# --------------------------------------------------------------------------------------------------------- progress bar
class Bar:
    """One bar for all steps. weights: about how long each takes, so that it moves evenly; the clock shows that it is alive."""
    CELLS = 24

    def __init__(s, weights): s.w = weights; s.i = 0; s.t = ''; s.t0 = time.time(); s.lock = threading.Lock(); s.off = threading.Event(); s.th = None; s.held = False

    def __enter__(s):
        if styled:
            _out('\x1b[?25l'); s.th = threading.Thread(target=s._tick, daemon=True); s.th.start()
        return s

    def step(s, i, title):
        """Step i (from 1) starts."""
        with s.lock: s.i, s.t = i, title
        s.draw()

    def _tick(s):
        while not s.off.wait(1):
            if not s.held: s.draw()

    def ask(s, question):
        """A question in the middle of the build: the bar stands still below it, and the time to answer does not count."""
        t = time.time(); s.held = True
        with s.lock: pass                                         # a line that is being drawn is finished first
        if styled: _out('\n\n\x1b[?25h')
        try: return question()
        finally:
            if styled: _out('\n\x1b[?25l')
            s.t0 += time.time() - t; s.held = False; s.draw()

    def draw(s, full=False):
        if not styled: return
        with s.lock:
            n = s.CELLS if full else int(s.CELLS * sum(s.w[:max(s.i - 1, 0)]) / sum(s.w)); sec = int(time.time() - s.t0)
            tail = f'  {s.i:>2}/{len(s.w)}  {sec // 60}:{sec % 60:02}  '
            room = _size()[0] - len(PAD) - s.CELLS - len(tail) - 1
            _out('\r' + PAD + _ink(TEAL, BLOCK * n) + _ink(DIM, LIGHT * (s.CELLS - n)) + tail + s.t[:max(room, 0)] + '\x1b[K')

    def __exit__(s, kind, *a):
        s.off.set()
        if s.th: s.th.join()
        if kind is None: s.draw(True)
        if styled: _out('\n'); _out('\x1b[?25h')
