// The page of the installer's window. It only shows what setup\window.py says and sends the answers back. All texts go in as text, never as HTML.
'use strict';
const KEY = new URLSearchParams(location.search).get('k') || '';
const $ = id => document.getElementById(id), left = $('left'), foot = $('foot'), cap = $('cap');
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
let st = {v: 0}, shownAsk = 0, wiz = null, slide = 0, slideTimer = 0, clock = 0, lost = 0;

const el = (tag, cls, ...kids) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  for (const k of kids.flat()) if (k != null && k !== false) e.append(k);
  return e;
};
const button = (cls, text, f, ...more) => { const b = el('button', cls, text, ...more); b.type = 'button'; b.onclick = f; return b; };
const post = (path, body = {}) => fetch(path + '?k=' + encodeURIComponent(KEY), {method: 'POST', body: JSON.stringify(body)}).then(r => r.json());
const answer = value => { if (!st.ask) return; const id = st.ask.id; for (const b of document.querySelectorAll('button')) b.disabled = true; post('/answer', {id, value}).catch(() => {}); };

// ---- the picture on the right: a photo, or the name in large letters when there is none
// the name plate at the foot of the arch
const PLATES = {'build-1': 'uniforms', 'build-2': 'western', 'build-3': 'beach', 'build-4': 'costumes', 'build-5': 'hair', 'build-6': 'workwear', 'build-7': 'gangs', 'build-8': 'tattoos', 'build-9': 'nails'};
let front = 'a', want = '';
function picture(name, words = '') {
  if (want === name + '|' + words) return;
  want = name + '|' + words;
  const p = $('plate'); p.hidden = !PLATES[name]; if (PLATES[name]) p.src = '/w/art/plate-' + PLATES[name] + '.webp';
  const now = want, next = front === 'a' ? 'b' : 'a', img = $('img-' + next);
  const none = () => { if (now !== want) return; $('noimg').textContent = words; for (const i of ['a', 'b']) $('img-' + i).classList.remove('on'); };
  if (!name) return none();
  img.onload = () => { if (now !== want) return; $('img-' + front).className = ''; img.className = img.naturalHeight > img.naturalWidth ? 'on tall' : 'on'; front = next; $('noimg').textContent = ''; };
  img.onerror = none;
  img.src = '/p/' + name + '.jpg';
}
function caption(title, lines = [], note = '') {
  cap.replaceChildren();
  if (title) cap.append(el('h2', '', title), ...(note ? [el('p', 'note', note)] : []), ...lines.map(l => el('p', '', l)));
}

// ---- parts used by several pages
const isPath = t => /[a-z]:\\/i.test(t) || /^\s*\//.test(t);
function text(lines) {
  const box = el('div', 'text'), of = tone => lines.filter(l => l[1] === tone).map(l => l[0].trim());
  for (const [t, tone] of lines) {
    const s = t.trim();
    if (!s || ['point', 'step', 'more'].includes(tone)) continue;
    box.append(el('p', isPath(s) && s.length < 260 && !/[.:] /.test(s.slice(3)) ? 'path' : tone || '', s));
  }
  const point = of('point'), step = of('step'), more = of('more');
  if (point.length) box.append(el('ul', 'points', point.map(s => el('li', '', mark('ok'), s))));
  if (step.length) box.append(el('ol', 'todo', step.map((s, i) => el('li', '', el('i', '', i + 1), el('span', '', s)))));
  if (more.length) box.append(el('details', '', el('summary', '', 'Good to know'), more.map(s => el('p', '', s))));
  return box.childNodes.length ? box : null;
}
// small signs: always a shape, never only a color
const mark = kind => { const i = el('i', 'mark ' + kind, {ok: '✓', no: '✕', info: 'i'}[kind] || '!'); i.setAttribute('aria-hidden', 'true'); return i; };
const view = kind => { document.body.dataset.view = kind; if (kind !== 'wide') sign(''); };
const sign = n => { const s = $('sign'); s.hidden = !n; if (n) s.src = '/w/art/plate-' + n + '.webp'; };      // the engraved sign over the three steps      // wide: the page has the whole window; photo: a picture on the right
function files(list) {
  return list.map(f => {
    const n = Object.values(f.folders).reduce((a, x) => a + x.length, 0);
    const d = el('details', f.tone === 'warn' ? 'warnbox' : '', el('summary', '', `${f.title} (${n})`));
    for (const [dir, names] of Object.entries(f.folders)) d.append(el('p', 'path', el('b', '', dir), names.length > 30 ? `${names.length} files` : names.join(', ')));
    return d;
  });
}
function steps() {
  const box = $('steps');
  box.replaceChildren();
  let names = st.steps, at = st.at, go = null;
  if (wiz && st.ask && st.ask.kind === 'wizard') { names = wizPages().map(x => x.step); at = wiz.at; go = i => { wiz.at = i; drawWizard(true); }; }
  if (at < 0) return;
  names.forEach((n, i) => {
    const num = el('i', '', i < at ? '✓' : i + 1); num.setAttribute('aria-hidden', 'true');
    const li = el('li', i === at ? 'now' : i > at ? 'later' : 'past', num, go && i < at ? button('', n, () => go(i)) : el('span', '', n));
    if (i === at) li.setAttribute('aria-current', 'step');
    box.append(li);
  });
}
const cancel = () => button('quiet', st.stopping ? 'Stopping' : 'Cancel', () => post('/stop'));
const focus = e => { if (e) e.focus({preventScroll: true}); };

// ---- the option pages: what the player sees while picking
function wizPages() {
  const a = st.ask, own = a.pages[wiz.edition];
  return [...(a.versions.length > 1 ? [{step: 'Version', version: true}] : []), ...(own.length ? [{step: 'Add-ons', parts: own}] : []), {step: 'Install', check: true}];
}
const early = name => { const m = /^(.*?)\s*\((early version)\)$/i.exec(name); return m ? [m[1], 'Early version'] : [name, '']; };
function photo(name, words, cls = 'pic') {      // a photo; without one a quiet plate with our hanger, never an empty hole
  const box = el('span', cls), img = el('img');
  img.alt = ''; img.onerror = () => { img.remove(); box.classList.add('none'); };
  img.src = '/p/' + name + '.jpg'; box.append(img); return box;
}
function goTo(step) { const i = wizPages().findIndex(p => p.step === step); if (i >= 0) { wiz.at = i; drawWizard(true); } }
const back = () => wiz.at ? [button('quiet', 'Back', () => { wiz.at--; drawWizard(true); })] : [];
const changed = e => { const u = st.ask.usual[e], p = wiz.picks[e]; return Object.keys(u).filter(k => p[k] !== u[k]); };

function drawWizard(moved) {
  const pages = wizPages(); wiz.at = Math.min(wiz.at, pages.length - 1);
  const p = pages[wiz.at], last = document.activeElement && document.activeElement.dataset.id;
  const old = left.querySelector('.scroll'), top = old && !moved ? old.scrollTop : 0;      // before the classes go: without them nothing scrolls
  steps(); foot.replaceChildren(); view('wide'); left.className = '';
  sign(p.check ? 'install' : p.version ? 'pick-your-version' : 'add-ons');
  if (p.check) return drawCheck(moved);
  foot.append(cancel(), el('span', 'gap'), ...back(), button('main', 'Next', () => { wiz.at++; drawWizard(true); }));      // before the page: an empty footer has no height, and the list would lose its place
  if (p.version) drawVersion(); else drawAddons(p.parts, top);
  const inputs = [...left.querySelectorAll('.row input')], at = !moved && inputs.find(i => i.dataset.id === last) || inputs.find(i => i.checked && i.type === 'radio') || inputs[0];
  focus(at);
}
function pick(o) {      // the round or square box of an option, with what a click does
  const i = el('input'); i.type = o.radio ? 'radio' : 'checkbox'; i.name = o.group; i.checked = o.on; i.disabled = !!o.off; i.dataset.id = o.id; i.onchange = () => o.pick(i.checked); return i;
}
function drawVersion() {
  const a = st.ask;
  left.className = 'versionpage'; left.replaceChildren(el('div', 'head', el('h1', '', 'How do you want to get your clothes?'), el('p', 'sub', 'Pick one. You can switch later. All of them have the new nails and watches.')),
    el('div', 'cards', a.versions.map(v => {
      const [name, tag] = early(v.name), here = v.id === a.installed;
      return el('label', 'row card', photo('version-' + v.id),
        el('span', 'cardhead', pick({radio: true, group: 'version', id: v.id, on: v.id === wiz.edition, pick: () => { wiz.edition = v.id; drawWizard(); }}), el('b', '', name)),
        el('span', 'line', v.line || v.about[0]),
        v.facts ? el('span', 'factlist', v.facts.map(([k, x]) => el('span', '', el('small', '', k), el('strong', '', x)))) : null,
        here || tag ? el('span', 'tag', here ? 'Installed now' : tag) : null);
    })));
}
function drawAddons(parts, top) {
  const a = st.ask, picks = wiz.picks[wiz.edition], show = el('aside', 'preview');
  let shown = null;
  const see = (r, o, one) => {      // the picture and the words beside the list belong to the option that is looked at
    if (shown === r) return;
    if (shown) shown.classList.remove('at'); shown = r; r.classList.add('at');
    show.replaceChildren(photo(o.picture, o.name), el('div', 'words', el('h2', '', o.name),
      ...(o.with ? [el('p', 'with', mark('ok'), el('span', '', el('b', '', 'On'), o.with)), el('p', 'without', mark('no'), el('span', '', el('b', '', 'Off'), o.without))] : [el('p', '', o.line), ...(o.more || []).map(l => el('p', '', l))]),
      o.note ? el('p', 'note', o.note) : null));
  };
  const section = p => {
    const s = el('section', '', el('h2', 'part', p.step));
    for (const g of p.groups) {
      const one = g.pick === 'one', opts = g.options.map(o => ({...o, picture: one ? g.id + '-' + o.id : o.id}));
      if (one && a.picks[wiz.edition][g.id] === 'own') opts.push({id: 'own', name: 'Your own settings', line: 'You changed this yourself in WardrobeStudio.ini.', more: ['Keep this and nothing changes.'], picture: 'own'});
      const rows = opts.map(o => {
        const need = (o.needs || []).filter(n => !picks[n]).map(n => g.options.find(x => x.id === n).name), off = need.length ? `Turn on "${need[0]}" first.` : '';
        const set = on => { if (one) picks[g.id] = o.id; else { picks[o.id] = on; if (!on) for (const x of g.options) if ((x.needs || []).includes(o.id)) picks[x.id] = false; } drawWizard(); };
        const box = pick({radio: one, group: g.id, id: o.id, on: one ? picks[g.id] === o.id : picks[o.id], off, pick: set}), fresh = o.tag || a.fresh.includes(o.id) ? el('span', 'tag', o.tag || 'New') : null;
        const r = el('label', 'row tile' + (off ? ' off' : ''), photo(o.picture), el('span', 'tilehead', box, el('span', '', el('b', '', o.name), off ? el('small', '', off) : null)), fresh);
        const look = () => see(r, o, one); r.onmouseenter = look; box.onfocus = look; r.look = look; return r;
      });
      s.append(el('div', 'group', one ? el('h3', '', g.title) : null, el('div', one ? 'tiles' : 'tiles many', rows)));
    }
    return s;
  };
  const secs = parts.map(section), n = changed(wiz.edition).length, scroll = el('div', 'scroll', secs);
  const links = parts.length > 1 ? el('nav', 'jump', parts.map((p, i) => button('', p.step, () => { scroll.scrollTo({top: secs[i].offsetTop - 4, behavior: calm ? 'auto' : 'smooth'}); }))) : null;
  left.classList.add('pickpage');
  left.replaceChildren(el('div', 'head', el('h1', '', 'Choose your add-ons'), el('p', 'sub', a.installed === wiz.edition ? 'These are your choices from last time. ' : 'The usual ones are already on. ', 'Change what you like, or just press Next.'), links), scroll, show);
  scroll.scrollTop = top;
  const mind = () => { if (!links) return; const end = scroll.scrollTop + scroll.clientHeight > scroll.scrollHeight - 4; let at = 0; secs.forEach((s, i) => { if (s.offsetTop <= scroll.scrollTop + 60) at = i; }); if (end && scroll.scrollTop) at = secs.length - 1; [...links.children].forEach((b, i) => b.classList.toggle('now', i === at)); left.classList.toggle('more', !end); };
  scroll.onscroll = mind; mind();
  if (n) links ? links.append(el('span', 'gap'), reset(n)) : left.querySelector('.head').append(reset(n));
  const first = scroll.querySelector('.row input:checked'); if (first) first.closest('.row').look();
}
const reset = n => button('link', 'Reset to default', () => { wiz.picks[wiz.edition] = {...st.ask.usual[wiz.edition]}; drawWizard(); });

let checkRun = 0;
function drawCheck(moved) {
  const a = st.ask, v = a.versions.find(x => x.id === wiz.edition), me = ++checkRun, [name] = early(v.name), pages = wizPages();
  const item = (label, value, small, act, title) => el('div', 'item', el('dt', '', label), el('dd', '', value, small ? (s => { s.title = title || small; return s; })(el('small', '', small)) : null), act ? button('link', 'Change', act) : null);
  const addons = el('span', '', 'The usual ones'), h = el('h1', '', 'Checking your PC');
  const facts = el('dl', 'items', item('Version', el('b', '', name), v.line, pages.some(p => p.version) ? () => goTo('Version') : null),
    pages.some(p => p.parts) ? item('Add-ons', addons, '', () => goTo('Add-ons')) : null,
    a.where.map(w => item(w.id === 'mods' ? 'Launcher' : w.name, el('b', '', w.value), w.path, () => answer({do: w.id, ...wiz}))));
  const list = el('ul', 'checks', el('li', 'wait', el('i', 'mark'), el('span', '', 'Looking at your PC')));
  const box = el('input'); box.type = 'checkbox'; box.checked = wiz.show; box.onchange = () => { wiz.show = box.checked; };
  const go = button('main', a.dry ? 'Start the test' : 'Install', () => answer({do: 'go', ...wiz})), say = el('p', 'say'), next = el('ol', 'todo');
  go.disabled = true;
  left.classList.add('checkpage');
  left.replaceChildren(el('div', 'head', h, el('p', 'sub', a.dry ? 'This only checks that the mod works. Your game is not changed.' : 'Your game has not been changed yet.')),
    el('section', 'choices-made', el('h2', 'part', 'Your choices'), facts),
    el('section', 'pc', el('h2', 'part', 'Your PC'), list, el('h2', 'part', 'What happens next'), next, el('label', 'tick', box, 'Show me the files before they are added')));
  foot.append(cancel(), el('span', 'gap'), say, ...back(), go);
  const look = () => post('/live/check', {edition: wiz.edition, picks: wiz.picks[wiz.edition]}).then(r => {
    if (me !== checkRun || !st.ask || !list.isConnected || !r.checks && !r.error) return;
    if (r.error) { say.textContent = r.error; return; }
    const show = r.checks.filter(c => c.state !== 'ok'), fine = r.checks.filter(c => c.state === 'ok'), stop = show.filter(c => c.state === 'stop').length;
    const open = list.querySelector('details[open]');
    list.replaceChildren(...show.map(c => el('li', c.state, mark(c.state), el('span', '', c.text, c.help ? el('small', '', c.help) : null))),
      ...(fine.length ? [el('li', 'ok', mark('ok'), (d => { d.open = !!open; return d; })(el('details', '', el('summary', '', show.length ? `Everything else is ready (${fine.length} checks).` : 'Everything is ready.'), fine.map(c => el('small', '', c.text)))))] : []));
    h.textContent = stop ? (stop === 1 ? 'One thing to fix first' : `${stop} things to fix first`) : a.dry ? 'Ready to test' : 'Ready to install';
    next.replaceChildren(...(a.dry ? ['We make the new clothes from your own game files.', 'We show you what would be added.', 'You decide if you want to install it.'] : r.quick ? ['We save your new choices.', 'Restart the game to see them.'] : ['We make the new clothes from your own game files.', 'We add them to your game and back up what they replace.', 'You start the game and get dressed.']).map((s, i) => el('li', '', el('i', '', i + 1), el('span', '', s))));
    if (go.disabled && !stop && moved) setTimeout(() => focus(go));
    go.disabled = !!stop; go.textContent = r.button; say.textContent = stop ? 'Fix it, and this page continues by itself.' : r.takes;
    const few = r.picks.slice(0, 5);
    addons.replaceChildren(...(few.length ? [...few.map(([k, x]) => el('span', 'chip', x === 'On' || x === 'Off' ? k + ': ' + x.toLowerCase() : k + ': ' + x)), ...(r.picks.length > 5 ? [el('span', 'chip', `and ${r.picks.length - 5} more`)] : [])] : [el('b', '', 'The usual ones')]));
    setTimeout(look, stop ? 2500 : 8000);
  }).catch(() => setTimeout(look, 3000));
  look();
}

// ---- every other page
function draw() {
  const a = st.ask;
  steps();
  if (!a) { shownAsk = 0; checkRun++; }
  if (a && a.kind === 'wizard') {
    if (shownAsk === a.id) return;
    shownAsk = a.id; wiz = {edition: a.edition, picks: structuredClone(a.picks), at: 0, show: a.show}; wiz.at = a.start === 'check' ? wizPages().length - 1 : 0;
    return drawWizard(true);
  }
  if (a && shownAsk === a.id) return;
  foot.replaceChildren(); clearInterval(slideTimer); slideTimer = 0; view('photo');
  if (a) shownAsk = a.id;
  if (a && a.kind === 'cover') {
    // things we made, one after the other
    let n = 1; picture('start-1'); caption(''); if (!calm) slideTimer = setInterval(() => picture('start-' + (n++ % 4 + 1)), 6500);
    left.className = 'cover';
    const first = button('main', a.options[0].name, () => answer(0));
    left.replaceChildren(el('h1', '', el('span', '', 'Leonida'), el('em', '', 'Outfitters'), gator()), text(st.lines) || '',
      el('div', 'go', first), el('div', 'others', a.options.slice(1).map((o, i) => button('other', el('b', '', o.name), () => answer(i + 1), ...o.lines.map(l => el('small', '', l))))));
    return focus(first);
  }
  left.className = ''; left.scrollTop = 0;
  if (a && a.kind === 'end') {
    picture(a.good ? 'done' : 'trouble', ''); caption('');
    left.replaceChildren(el('div', 'result ' + (a.good ? 'ok' : 'stop'), mark(a.good ? 'ok' : 'stop'), el('h1', '', a.title)), text(st.lines) || '', ...files(st.files));
    const said = el('p', 'say');
    const server = () => post('/live/server').then(r => { said.textContent = r.error || r.text; });
    if (a.good && a.title !== 'Removed') left.append(el('div', 'server', el('div', '', el('b', '', 'Need help, or want to show your outfit?'), el('small', '', 'Get support and talk with us on our server. Free, on Fluxer.')), button('quiet', 'Join our server', server)));
    if (a.report) left.append(el('div', 'links', button('link', 'Save a report', () => post('/live/report').then(r => { said.textContent = r.error || r.text; }))));
    if (!a.good) left.append(el('div', 'server', el('div', '', el('b', '', 'Stuck?'), el('small', '', 'Get support on our server.' + (a.report ? ' Save a report first and send it along.' : '') + ' Free, on Fluxer.')), button('quiet', 'Get support', server)));
    const bs = a.options.map((o, i) => button(i === a.options.length - 1 ? 'main' : 'quiet', o.name, () => answer(i)));
    foot.append(el('span', 'gap'), said, ...bs);
    return focus(bs[bs.length - 1]);
  }
  if (a) {      // any question of the installer
    picture(a.picture || 'where', ''); caption('');
    const yes = a.kind === 'yes' || a.kind === 'wait', head = a.title && a.title.length < 110 && !(a.kind === 'yes' && st.title);
    left.replaceChildren(el('h1', '', head ? a.title : st.title || 'One question'), text(st.lines) || '', ...files(st.files), head ? '' : text([[a.title, 'title']]) || '');
    let first = null;
    if (a.kind === 'text') {
      const i = el('input', 'choice'); i.placeholder = 'C:\\...'; i.style.font = 'inherit'; i.onkeydown = e => { if (e.key === 'Enter') answer(i.value); };
      left.append(el('div', 'choices', i)); foot.append(cancel(), el('span', 'gap'), button('main', 'OK', () => answer(i.value))); return i.focus();
    }
    if (yes) {
      const bs = a.options.map((o, i) => button(i ? 'quiet' : 'main', o.name, () => answer(i))); first = bs[0];
      foot.append(cancel(), el('span', 'gap'), ...bs.slice().reverse());
    } else {
      const bs = a.options.map((o, i) => button('choice', el('b', '', o.name), () => answer(i), ...o.lines.map(l => el('small', '', l)))); first = bs[a.at || 0];
      left.append(el('div', 'choices', ...bs), ...(a.notes || []).map(n => el('p', 'text dim', n))); foot.append(cancel());
    }
    return focus(first);
  }
  // no question: the installer is at work
  const b = st.bar;
  if (b) {
    const line = el('span'), sec = el('span'), fill = el('i');
    left.replaceChildren(el('h1', '', st.title || 'Building'), el('div', 'bar', fill), el('p', 'barline', line, sec), work(0), text(st.lines) || '', meanwhile());
    fill.append(gator()); fill.style.width = b.part * 100 + '%'; line.textContent = b.title;
    clearInterval(clock); talk(line, b.talk, b.title, sec); caption('');
    const show = () => picture('build-' + (slide % 9 + 1));
    show(); if (!calm) slideTimer = setInterval(() => { slide++; show(); }, 9000);
  } else {
    const busy = el('p', 'busy', st.busy || 'Working'); clearInterval(clock);
    left.replaceChildren(el('h1', '', st.title || 'One moment'), text(st.lines) || '', st.at >= 0 && !st.can_stop ? work(1) : '', busy, ...files(st.files));
    if ((st.talk || []).length && !st.busy) { talk(busy, st.talk, 'Working'); left.append(meanwhile()); }
    if (!want) picture('where'); caption('');
  }
  if (st.can_stop) { const c = cancel(); c.disabled = st.stopping; foot.append(c); }
}
// lines that belong to the step, one after the other; the plain name of the step stays beside them. calm: only the first one
let said = {key: '', n: 0};
function talk(line, lines, plain, beside) {
  const L = (lines || []).length ? lines : [plain], key = L.join('|');
  if (said.key !== key) said = {key, n: 0};
  const show = () => { line.textContent = L[said.n % L.length]; };
  if (beside) beside.textContent = L[0] === plain ? '' : plain;
  clearInterval(clock); show(); if (!calm && L.length > 1) clock = setInterval(() => { said.n++; show(); }, 6000);
}
const gator = () => { const g = el('img', 'gator'); g.src = '/w/art/gator.webp'; g.alt = ''; return g; };      // walks along the bar
// our server, on the pages that take long. The answer goes under the text, the install goes on
const meanwhile = () => {
  const note = el('small', '', 'Come say hi on our server while your order is made. Free, on Fluxer.');
  return el('div', 'server', el('div', '', el('b', '', 'Got a minute?'), note), button('quiet', 'Join our server', () => post('/live/server').then(r => { note.textContent = r.error || r.text; })));
};
const work = at => el('ol', 'todo work', ['Make the clothes', 'Add them to your game'].map((s, i) => el('li', i < at ? 'past' : i === at ? 'now' : 'later', el('i', '', i < at ? '✓' : i + 1), el('span', '', s))));
function progress(old) {      // only the bar moved: no new page
  const b = st.bar, o = old.bar;
  if (!b || !o || st.ask || old.ask || old.title !== st.title || old.lines.length !== st.lines.length || old.stopping !== st.stopping || !left.querySelector('.bar i')) return false;
  left.querySelector('.bar i').style.width = b.part * 100 + '%'; 
  if (b.title !== o.title) talk(left.querySelector('.barline span'), b.talk, b.title, left.querySelector('.barline span:last-child'));
  return true;
}

// ---- keys: up and down go through the options, Enter is Next, Esc is Back
addEventListener('keydown', e => {
  const items = [...left.querySelectorAll('.row input:not(:disabled), .choice')], at = items.indexOf(document.activeElement);
  const side = document.activeElement.closest && document.activeElement.closest('.cards, .tiles');
  if ((['ArrowDown', 'ArrowUp'].includes(e.key) || side && ['ArrowRight', 'ArrowLeft'].includes(e.key)) && items.length) { e.preventDefault(); items[(at + (['ArrowDown', 'ArrowRight'].includes(e.key) ? 1 : -1) + items.length) % items.length].focus(); }
  else if (e.key === 'Enter' && document.activeElement.matches('.row input, .tick input')) { e.preventDefault(); const m = foot.querySelector('.main'); if (m) m.click(); }
  else if (e.key === 'Escape') { const b = [...foot.querySelectorAll('button')].find(x => x.textContent === 'Back'); if (b) b.click(); }
});
addEventListener('contextmenu', e => { if (!getSelection().toString()) e.preventDefault(); });
addEventListener('pagehide', () => navigator.sendBeacon('/bye?k=' + encodeURIComponent(KEY)));

async function follow() {
  for (;;) {
    try {
      const r = await fetch(`/state?v=${st.v}&k=${encodeURIComponent(KEY)}`); if (!r.ok) throw 0;
      const s = await r.json(); lost = 0;
      if (s.v !== st.v) { const old = st; st = s; if (!progress(old)) draw(); }
      if (s.over) { st.over = true; close(); return ended(); }
    } catch (e) { if (st.over || ++lost > 6) return ended(); await new Promise(f => setTimeout(f, 400)); }
  }
}
function ended() { document.body.append(el('div', 'lost', el('p', 'big', 'The installer has ended.'), el('p', '', 'You can close this window.'))); }
follow();

// the headline font once more when it did not come (seen once: the headlines stood in another, much wider font)
for (const wait of [1500, 5000, 15000]) setTimeout(() => { if ([...document.fonts].some(f => f.family === 'Rokkitt' && f.status === 'loaded')) return;
  new FontFace('Rokkitt', 'url(/w/fonts/Rokkitt.ttf?' + wait + ')', {weight: '100 900'}).load().then(f => document.fonts.add(f), () => {}); }, wait);
