"""The installer's window. No program of its own: the Python of the download shows a page on this PC only (127.0.0.1, a random port, a random key in the
address), and Edge or Chrome opens it as a plain window. Nothing goes online and nothing outside setup\\window and setup\\pictures is handed out.
look.py uses it as its third way to show things, beside the colored console and plain text; easy.py runs on in the main thread and waits for answers.
When no window can be opened, or the player presses C in the black window, Gone is raised and the same question comes in the console."""
import words
import ctypes, http.server, json, os, secrets, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PAGE, PICTURES, PROFILE = os.path.join(HERE, 'window'), os.path.join(HERE, 'pictures'), os.path.join(ROOT, '_window')
KINDS = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.ttf': 'font/ttf', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}
SIZE = (1660, 1000)                                                # what it opens with; a smaller screen gets what fits on it
POLL = 15                                                         # seconds one request for news may wait
# the browsers that can open a page as a window of its own: (name under App Paths, usual place)
BROWSERS = (('msedge.exe', r'Microsoft\Edge\Application\msedge.exe'), ('chrome.exe', r'Google\Chrome\Application\chrome.exe'),
            ('brave.exe', r'BraveSoftware\Brave-Browser\Application\brave.exe'), ('vivaldi.exe', r'Vivaldi\Application\vivaldi.exe'))


class Gone(Exception):
    """There is no window (any more) to ask in: go on in the console."""


class Closed(Exception):
    """The player closed the window or pressed Cancel."""


def browsers():
    out = []
    try: import winreg
    except ImportError: winreg = None
    for name, usual in BROWSERS:
        if winreg:
            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(root, r'Software\Microsoft\Windows\CurrentVersion\App Paths' + '\\' + name) as k: out.append(winreg.QueryValueEx(k, '')[0].strip('"'))
                except OSError: pass
        for v in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
            if os.environ.get(v): out.append(os.path.join(os.environ[v], usual))
    return [p for p in dict.fromkeys(out) if os.path.isfile(p)]


ENV = None                                                        # what the browser gets as its environment; the practice PC gives it the real one
NO_WINDOW, ALREADY = 3, 4                                         # exit codes of the unseen run: no window came up; it already runs


def hand_over(cmd):
    """Starts cmd with --window and a console nobody sees (the tools it starts share it, so none of them shows a black window either).
    'open' as soon as its window is there; else its exit code, or 'c' when the player pressed C."""
    ready = os.path.join(tempfile.gettempdir(), f'leonida-{os.getpid()}-{secrets.token_hex(4)}')
    p = subprocess.Popen([*cmd, '--window'], creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP, env={**os.environ, 'WS_READY': ready})
    try:
        while True:
            if os.path.exists(ready): return 'open'
            if p.poll() is not None: return p.returncode
            if key() == 'c':
                subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, timeout=20); return 'c'
            time.sleep(0.1)
    finally:
        try: os.remove(ready)
        except OSError: pass


def sharp():
    """The taskbar shows the small page icon blown up; this gives our window the icon file with all its sizes. Only looks: any failure is left alone."""
    try:
        u = ctypes.WinDLL('user32'); P, I = ctypes.c_void_p, ctypes.c_int; u.LoadImageW.restype = P; u.LoadImageW.argtypes = [P, ctypes.c_wchar_p, ctypes.c_uint, I, I, ctypes.c_uint]
        u.FindWindowW.restype = P; u.FindWindowW.argtypes = [ctypes.c_wchar_p] * 2; u.SendMessageTimeoutW.argtypes = [P, ctypes.c_uint, P, P, ctypes.c_uint, ctypes.c_uint, P]
        big, small = (u.LoadImageW(None, os.path.join(PAGE, 'icon.ico'), 1, n, n, 0x10) for n in (u.GetSystemMetrics(11) * 3 // 4, u.GetSystemMetrics(49)))      # the taskbar draws 24 px where a normal icon is 32
        for wait in (0.3, 0.7, 1, 2, 4):                          # the browser sets its own once the page has loaded
            time.sleep(wait); h = u.FindWindowW('Chrome_WidgetWin_1', 'Leonida Outfitters')
            if h and big and small:
                for which, icon in ((1, big), (0, small)): u.SendMessageTimeoutW(h, 0x80, which, icon, 2, 500, None)
    except Exception: pass


SERVER = 'https://fluxer.gg/KaE30ODQ'      # our server on Fluxer


class Window:
    def __init__(s, log=lambda t: None):
        s.log = log; s.key = secrets.token_urlsafe(18); s.lock = threading.Condition(); s.one = threading.Lock(); s.v = 1; s.proc = None; s.live = {}; s.answer = None; s.n = 0
        s.seen = s.bye = 0.0; s.polls = s.byes = 0; s.stopping = False; s.open_ = s.no = False
        s.st = {'steps': [], 'at': -1, 'title': '', 'lines': [], 'files': [], 'ask': None, 'bar': None, 'talk': [], 'busy': '', 'can_stop': True, 'stopping': False}
        win = s

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'; timeout = 60
            def log_message(h, *a): pass

            def out(h, code, body=b'', kind='application/json; charset=utf-8'):
                if code != 200 and h.headers.get('Sec-Fetch-Dest') == 'document': body, kind = b'<!doctype html><title>Leonida Outfitters</title><p>This page is closed. Please run Install.bat again.', KINDS['.html']      # never raw data in front of a player
                if not isinstance(body, bytes): body = json.dumps(body).encode()
                h.send_response(code); h.send_header('Content-Type', kind); h.send_header('Content-Length', str(len(body))); h.send_header('Cache-Control', 'no-store')
                h.send_header('X-Content-Type-Options', 'nosniff'); h.send_header('Referrer-Policy', 'no-referrer')
                h.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
                h.end_headers(); h.wfile.write(body)

            def mine(h, path, q):
                """Only the page we opened: this PC's address, and our key for everything that is not a plain file of the page."""
                if h.headers.get('Host') != f'127.0.0.1:{win.port}': return False
                return path.startswith(('/w/', '/p/')) or secrets.compare_digest((q.get('k', [''])[0] or h.headers.get('X-Key') or '').encode(), win.key.encode())

            def do_GET(h):
                u = urllib.parse.urlsplit(h.path); q = urllib.parse.parse_qs(u.query)
                if not h.mine(u.path, q): return h.out(403, {})
                if u.path == '/': return h.file(PAGE, 'index.html')
                if u.path.startswith('/w/'): return h.file(PAGE, u.path[3:])
                if u.path.startswith('/p/'): return h.file(PICTURES, u.path[3:])
                if u.path == '/state':
                    try: have = int(q.get('v', ['0'])[0])
                    except ValueError: have = 0
                    return h.out(200, win.news(have))
                h.out(404, {})

            def file(h, top, rel):
                p = os.path.normpath(os.path.join(top, *urllib.parse.unquote(rel).split('/'))); kind = KINDS.get(os.path.splitext(p)[1].lower())
                if not kind or not p.startswith(top + os.sep) or not os.path.isfile(p): return h.out(404, {})
                with open(p, 'rb') as f: h.out(200, f.read(), kind)

            def do_POST(h):
                u = urllib.parse.urlsplit(h.path); q = urllib.parse.parse_qs(u.query)
                try: body = h.rfile.read(min(int(h.headers.get('Content-Length') or 0), 1 << 20))
                except (ValueError, OSError): body = b''
                if not h.mine('', q): return h.out(403, {})
                try: d = json.loads(body or b'{}')
                except ValueError: d = {}
                if not isinstance(d, dict): d = {}
                if u.path == '/bye':
                    with win.lock: win.bye = time.monotonic(); win.byes += 1; win.lock.notify_all()      # the request that still waits ends now
                    return h.out(200, {})
                if u.path == '/answer': return h.out(200, {'ok': win.take(d)})
                if u.path == '/stop': win.stop(); return h.out(200, {})
                if u.path == '/live/server':                       # only ever this one address
                    try: os.startfile(SERVER); return h.out(200, {'text': 'Our server opens in your browser.'})
                    except (OSError, AttributeError): return h.out(200, {'error': f'Open this address in your browser: {SERVER}'})
                if u.path.startswith('/live/'):
                    f = win.live.get(u.path[6:])
                    if not f: return h.out(200, {})                # the page asks once more while the work already goes on
                    try:
                        with win.one: r = f(d)                    # one at a time: two checks would write and delete the same test file
                        return h.out(200, r)
                    except Exception as e: win.log(f'  window: {u.path[6:]}: {type(e).__name__}: {e}'); return h.out(200, {'error': 'That did not work. More is in Install.log.'})
                h.out(404, {})

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(v, *a): pass                         # the window went away in the middle of an answer
        s.server = Server(('127.0.0.1', 0), H); s.port = s.server.server_address[1]
        s.url = f'http://127.0.0.1:{s.port}/?k={s.key}'
        threading.Thread(target=s.server.serve_forever, kwargs={'poll_interval': 0.2}, daemon=True).start()

    # ------------------------------------------------------------------------------------------------ between the page and the installer
    def news(s, have):
        """What the page shows; waits until something is new."""
        end = time.monotonic() + POLL
        with s.lock:
            s.polls += 1; s.seen = time.monotonic(); s.bye = 0.0; byes = s.byes
            try:
                while s.v <= have and s.byes == byes and time.monotonic() < end: s.lock.wait(end - time.monotonic())
                bar = s.st['bar']
                return {'v': s.v, **s.st, 'bar': {**bar, 'sec': time.monotonic() - bar['t0'] if not bar['held'] else bar['held']} if bar else None}
            finally: s.polls -= 1; s.seen = time.monotonic()

    def set(s, **k):
        with s.lock: s.st.update(k); s.v += 1; s.lock.notify_all()

    def take(s, d):
        with s.lock:
            if not s.st['ask'] or d.get('id') != s.st['ask']['id'] or s.answer: return False
            s.answer = (d.get('value'),); s.lock.notify_all(); return True

    def stop(s):
        with s.lock:
            if s.st['can_stop']: s.stopping = True; s.st['stopping'] = True; s.v += 1; s.lock.notify_all()

    def gone(s):
        """True when nobody looks at the page any more. A reload also says goodbye, but asks again at once."""
        now = time.monotonic()
        if not s.seen: return False
        if s.proc and s.proc.poll() is not None and not s.polls: return now - s.seen > 1.5
        return bool(s.bye) and now - s.bye > 3 and not s.polls or not s.polls and now - s.seen > 90

    def check(s):
        """Called while the installer works: raises when the player wants to stop and that is still possible."""
        if s.st['can_stop'] and (s.stopping or s.gone()): raise Closed

    def open(s, wait=45):
        """Shows the window; False when none came up."""
        r = s.show(wait); f = os.environ.pop('WS_READY', None)
        if r and f: open(f, 'w').close()                          # the black window that started us may close now
        return r

    def show(s, wait):
        lost = [f for f in ('index.html', 'style.css', 'app.js') if not os.path.isfile(os.path.join(PAGE, f))]
        if lost: s.log(f'  window: files of the page are missing ({", ".join(lost)}): the console'); return False
        if os.environ.get('WS_WINDOW_FILE'):                      # tests: they look at the page themselves
            with open(os.environ['WS_WINDOW_FILE'] + '.new', 'w') as f: f.write(s.url)
            os.replace(os.environ['WS_WINDOW_FILE'] + '.new', os.environ['WS_WINDOW_FILE']); s.open_ = s.came(60); return s.open_
        try: a = (ctypes.c_long * 4)(); ctypes.windll.user32.SystemParametersInfoW(0x30, 0, a, 0); w, h = a[2] - a[0], a[3] - a[1]; assert w > 0 and h > 0      # the screen without the taskbar
        except Exception: a, w, h = (0, 0), 1920, 1032
        sw, sh = min(SIZE[0], int(w * .94)), min(SIZE[1], int(h * .96))
        for exe in browsers():
            shutil.rmtree(PROFILE, ignore_errors=True)            # a folder of its own every time: an Edge that is just closing would swallow the new window
            try:
                s.proc = subprocess.Popen([exe, f'--app={s.url}', f'--user-data-dir={os.path.join(PROFILE, secrets.token_hex(4))}', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync',
                                           '--disable-background-mode', '--disable-component-update', '--disable-features=Translate,msEdgeSidebarV2,msUndersideButton', '--no-proxy-server',
                                           f'--window-size={sw},{sh}', f'--window-position={a[0] + (w - sw) // 2},{a[1] + (h - sh) // 2}'],
                                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)
            except OSError as e: s.log(f'  window: {os.path.basename(exe)}: {e}'); continue
            if s.came(wait):
                s.log(f'  window: {os.path.basename(exe)}'); s.open_ = True; threading.Thread(target=sharp, daemon=True).start()
                if s.proc.poll() is not None: s.proc = None       # the page itself says when it is closed
                return True
            s.log(f'  window: {os.path.basename(exe)} did not show the page'); s.kill()
            if s.no: return False
        s.proc = None
        try: os.startfile(s.url)
        except (OSError, AttributeError) as e: s.log(f'  window: no browser: {e}'); return False
        s.open_ = s.came(wait); s.log(f'  window: {"in the browser" if s.open_ else "the browser did not show the page"}')
        return s.open_

    def came(s, wait):
        end = time.monotonic() + wait
        while time.monotonic() < end:
            if s.seen: return True
            if key() == 'c': s.log('  window: C pressed'); s.no = True; return False
            if s.proc and s.proc.poll() is not None:              # it ended without showing anything: the next one. While it still starts (a slow PC) we wait
                end = min(end, time.monotonic() + 8)              # Edge started as administrator hands over to a second Edge and ends
                if s.proc.returncode: time.sleep(1); return bool(s.seen)
            time.sleep(0.1)
        return bool(s.seen)

    def kill(s):
        p, s.proc = s.proc, None
        if not p: return
        try:
            if p.poll() is None: subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, timeout=20, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError): pass

    def end(s):
        """The window goes away, and what the browser wrote for it."""
        if s.open_: s.set(ask=None, busy='', over=True); time.sleep(0.3)      # the page closes itself; ours is ended then
        s.kill(); s.server.shutdown(); s.server.server_close()
        for _ in range(20):
            shutil.rmtree(PROFILE, ignore_errors=True)
            if not os.path.exists(PROFILE): break
            time.sleep(0.25)

    # --------------------------------------------------------------------------------------------------------------- what look.py calls
    def say(s, t, tone=None):
        with s.lock:
            for t, tone in words.say(str(t), tone):
                for l in t.split('\n'): s.st['lines'].append([l, tone])
            s.v += 1; s.lock.notify_all()

    def files(s, title, by, tone): s.set(files=s.st['files'] + [{'title': words.files(title), 'folders': by, 'tone': tone}])

    def page(s, at, title): s.set(at=at, title=words.title(title or ''), lines=[], files=[], bar=None, talk=[], busy='')

    def ask(s, **q):
        """One question; the answer as the page sent it. Closed: the player gave up. Gone: go on in the console."""
        if q.get('options'): q['title'], q['options'] = words.ask(q.get('title', ''), q['options'])
        with s.lock:
            s.n += 1; s.answer = None; s.st['ask'] = {'id': s.n, **q}; s.v += 1; s.lock.notify_all()
        if s.st['bar']: s.st['bar']['held'] = time.monotonic() - s.st['bar']['t0']
        try:
            while True:
                with s.lock:
                    if s.answer is None: s.lock.wait(0.2)
                    if s.answer: return s.answer[0]
                if s.stopping or s.gone(): raise Closed
                if key() == 'c': raise Gone
        finally:
            with s.lock: s.st.update(ask=None, lines=[], files=[]); s.answer = None; s.v += 1; s.lock.notify_all()
            if s.st['bar']: s.st['bar']['t0'] = time.monotonic() - s.st['bar']['held']; s.st['bar']['held'] = 0


def key():
    """A key pressed in the black window behind the page, '' for none."""
    try:
        import msvcrt
        if sys.stdin and sys.stdin.isatty() and msvcrt.kbhit(): return msvcrt.getwch().lower()
    except (ImportError, OSError, ValueError): pass
    return ''
