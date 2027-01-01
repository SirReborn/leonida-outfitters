"""The add-ons: what a player can pick in the installer (recipe/addons.json). Used by easy.py; it only reads and works out, it writes nothing.
An option does one of three things: `ini` = values in the plugin's settings (no new build), `files` = files of mods\\ that are left away, `leave_out` =
a part of the build that is skipped. A piece of clothing is never taken out of the game files: it would leave the player's save. `own:<kind>` only takes our
own pieces of that kind out of the shops and wardrobes (recipe/shop/own_kinds.tsv).
ini of a tick: {"Section.key": [value when off, value when on]}; of one choice out of several: {"Section.key": value}.
A new add-on is one entry in that file and, if there is one, a picture setup\\pictures\\<id>.jpg (<group>-<id>.jpg for one out of several)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, 'recipe', 'addons.json')
OWN = 'own'                                                       # the player's own values fit none of the options: they stay
_data = None


def data():
    global _data
    if _data is None:
        try:
            with open(FILE, encoding='utf-8') as f: _data = json.load(f)
        except FileNotFoundError: _data = {'pages': [], 'groups': []}      # a download without add-ons: nothing to choose
    return _data


def meant(x, edition): return edition in x.get('for', [edition])


def groups(edition):
    """The groups this version has, each only with the options it has."""
    use = [g for p in data()['pages'] if meant(p, edition) for g in p['groups']]
    out = [{**g, 'options': [o for o in g['options'] if meant(o, edition)]} for i in use for g in data()['groups'] if g['id'] == i]
    return [g for g in out if g['options']]


def pages(edition):
    """[(name in the step line, [groups])]"""
    by = {g['id']: g for g in groups(edition)}
    return [(p['step'], gs) for p in data()['pages'] if meant(p, edition) for gs in [[by[i] for i in p['groups'] if i in by]] if gs]


def presets():
    """What the plugin takes when a key is not in its settings: the values of the options that are on by themselves."""
    out = {}
    for g in data()['groups']:
        for o in g['options']:
            for k, v in o.get('ini', {}).items():
                if g['pick'] == 'any': out[k] = v[1 if o['default'] else 0]
                elif o['id'] == g['default']: out[k] = v
    return out


def usual(edition):
    """{group: option} and {option: True / False} of an install where nobody changed anything."""
    return {k: v for g in groups(edition) for k, v in ([(g['id'], g['default'])] if g['pick'] == 'one' else [(o['id'], o['default']) for o in g['options']])}


def same(a, b):
    try: return int(a) == int(b)
    except (TypeError, ValueError): return str(a) == str(b)


def current(edition, ini, kept):
    """The picks as they are on this PC. ini(key) -> the value in the plugin's settings or None; kept: the picks of the last install (state file)."""
    pre, out = presets(), usual(edition); now = lambda k: pre.get(k) if ini(k) in (None, '') else ini(k)
    for g in groups(edition):
        if g['pick'] == 'one':
            fit = [o['id'] for o in g['options'] if all(same(now(k), v) for k, v in o['ini'].items())]
            out[g['id']] = fit[0] if fit else OWN
        else:
            for o in g['options']:
                if o.get('ini') and not (o.get('leave_out') and isinstance(kept.get(o['id']), bool) and all(ini(k) in (None, '') for k in o['ini'])): out[o['id']] = all(same(now(k), v[1]) for k, v in o['ini'].items())
                elif isinstance(kept.get(o['id']), bool): out[o['id']] = kept[o['id']]
    return out


def clean(edition, picks):
    """Picks from outside (the window, a file) made safe: only options this version has, needs kept, the usual value for the rest."""
    out = usual(edition)
    for g in groups(edition):
        if g['pick'] == 'one':
            if picks.get(g['id']) in [o['id'] for o in g['options']] + [OWN]: out[g['id']] = picks[g['id']]
        else:
            for o in g['options']:
                if isinstance(picks.get(o['id']), bool): out[o['id']] = picks[o['id']]
    for g in groups(edition):
        for o in g['options']:
            if g['pick'] == 'any' and out[o['id']] and not all(out.get(n, True) for n in o.get('needs', [])): out[o['id']] = False
    return out


def ini_changes(edition, picks, ini):
    """{(section, key): value} that has to be written: only what is different from what counts now."""
    pre, out = presets(), {}; now = lambda k: pre.get(k) if ini(k) in (None, '') else ini(k)
    for g in groups(edition):
        for o in g['options']:
            for k, v in o.get('ini', {}).items():
                if g['pick'] == 'one' and picks[g['id']] != o['id']: continue
                want = v if g['pick'] == 'one' else v[1 if picks[o['id']] else 0]
                if not same(now(k), want): out[tuple(k.split('.', 1))] = str(want)
    return out


def _off(edition, picks, what): return [o[what] for g in groups(edition) if g['pick'] == 'any' for o in g['options'] if what in o and not picks.get(o['id'], True)]


def leave_out(edition, picks): return {x for t in _off(edition, picks, 'leave_out') for x in t.split()}      # one option may leave out several parts
def files_off(edition, picks): return {f for fs in _off(edition, picks, 'files') for f in fs}


def told(edition, picks, all_=False):
    """The picks in words, [(group title, text)]; without all_ only what differs from the usual."""
    out, use = [], usual(edition)
    for g in groups(edition):
        if g['pick'] == 'one':
            if all_ or picks[g['id']] != use[g['id']]: out.append((g.get('short', g['title']), next((o['name'] for o in g['options'] if o['id'] == picks[g['id']]), 'Your own settings')))
        else:
            for o in g['options']:
                if all_ or picks[o['id']] != use[o['id']]: out.append((o['name'], 'On' if picks[o['id']] else 'Off'))
    return out
