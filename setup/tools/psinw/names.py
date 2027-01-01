"""names: the NAMES TABLE of the added pieces -> label + text files for labelset.py / textwrite.py.

    python -I names.py [--menu-labels=<labels.json>]... <catalog_shop_sp xml> <names.tsv> <out labels.json> <out text.json> <records.json>...

With own sub-categories: give the XML of sectionwrite's output (BEFORE tabwrite, else every piece sits in a tab
called "Default" / "Wardrobe Studio") and its labels file as --menu-labels, so the section names resolve.

names.tsv (tab separated, kept in tools/psinw/names/, edit by hand): id, section, default_name, name, description.
- A piece nobody named shows its DEFAULT NAME = the wardrobe section it is filed in ("Bottoms / Shorts / Cargo" ->
  "Cargo Shorts", "Footwear / Boots" -> "Boots"; user rule 2026-12-12) and the description "Added item <ID>" (the
  id stays visible in game so a piece can be looked up here and renamed / moved).
- Type a name (and, if wanted, a description) in the `name` / `description` columns: a filled cell always wins and
  is kept when the table is regenerated. Leave a cell empty for the default. `section` and `default_name` are
  rewritten on every run. Rows of pieces not in the given records are kept untouched. A piece in no wardrobe
  section gets no labels (the wardrobe never lists it).
Section = where the piece's template sits in menu_wardrobe (shopwrite files a copy next to its template); names of
the sections = the game's own menu text (as wardrobepath.py).
Outputs: labels.json for labelset.py (every piece: ws_item_<id>_name / ws_item_<id>_variant) and text.json for
textwrite.py (those labels' text, one language). Rebuild the catalog and the lang archives from them.
"""
import csv, glob, json, os, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TEXT = os.environ['WS_GAME_TEXT']   # ws-setup: the game's text tables as JSON, converted from the player's game
WARDROBE = '8B4AFEEF'
# sections whose own name already says what the piece is (no parent section added)
ALONE = {'Aviators', 'Headsets', 'Beanies', 'Boonie Hats', 'Bucket Hats', 'Cowboy Hats', 'Fedoras', 'Headbands',
         'Headscarves', 'Military Headwear', 'Sun Hats', 'Visors', 'Earrings', 'Neckwear', 'Personal Necklaces',
         'Rings', 'Wristwear', 'Bandana', 'Gaiters', 'Respirators', 'Jeans', 'Chinos', 'Leggings', 'Gilets', 'High Tops', 'Low Tops', 'Slip-Ons'}
COLS = ['id', 'section', 'default_name', 'name', 'description']

def be(l): return bytes.fromhex(l.strip())[::-1].hex().upper()

def sections(xml, extra=()):
    """item id (hex, upper) -> section path (list of names) in menu_wardrobe; the first leaf found wins."""
    text = {}
    for f in glob.glob(os.path.join(glob.escape(TEXT), '**', '*.json'), recursive=True):
        if 'shop_menu' in f or 'global' in f:
            for k, v in json.load(open(f, encoding='utf-8')).items():
                text.setdefault(k[2:].upper(), v)
    for f in extra:   # our own menu labels (sectionwrite / tabwrite output)
        for k, v in json.load(open(f, encoding='utf-8')).items(): text[k[2:].upper()] = v
    where = {}
    def name(el):
        lab = el.find('_0xA302AB2E'); key = be(el.find('kEY').text)
        l = be(lab.text) if lab is not None and lab.text else None
        return text.get(l) or text.get(key) or f'[{key}]'
    def walk(el, path, inw):
        for ch in el:
            if ch.tag == 'Item' and ch.get('type') == '_0x89140876':
                w = inw or be(ch.find('kEY').text) == WARDROBE
                p = path + [name(ch)] if inw else path
                if w:
                    for lst in ch:
                        if lst.tag == '_0x4DF9D633':
                            for c in lst:
                                if c.get('type') == '_0x2A3854F6': where.setdefault(be(c.find('kEY').text), p)
                walk(ch, p, w)
            else:
                walk(ch, path, inw)
    walk(ET.parse(xml).getroot(), [], False)
    return where

def default_name(path):
    if not path: return 'Clothing'
    leaf = path[-1]
    if len(path) < 3 or leaf in ALONE: return leaf
    parent = path[-2]
    if leaf.split()[-1].lower() == parent.split()[-1].lower(): return leaf   # "Swim Shorts" under Shorts
    return f'{leaf} {parent}'

def main():
    extra = [a[len('--menu-labels='):] for a in sys.argv if a.startswith('--menu-labels=')]
    sys.argv = [a for a in sys.argv if not a.startswith('--menu-labels=')]
    if len(sys.argv) < 6: sys.exit(__doc__)
    xml, table, out_labels, out_text = sys.argv[1:5]
    where = sections(xml, extra)
    rows = {}
    if os.path.exists(table):
        for r in csv.DictReader(open(table, encoding='utf-8', newline=''), delimiter='\t'):
            rows[r['id'].upper()] = {c: (r.get(c) or '') for c in COLS}
    labels, text, n_hand, n_nosec, seen_nosec = {}, {}, 0, 0, set()
    for f in sys.argv[5:]:
        for rec in json.load(open(f, encoding='utf-8'))['items']:
            i = f"{int(rec['id'], 16):08X}"; l = f"{int(rec['like'], 16):08X}"
            if i in labels or i in seen_nosec: continue
            path = where.get(i) or where.get(l) or []
            n_nosec += not path
            row = rows.setdefault(i, {c: '' for c in COLS})
            row.update(id=i, section=' / '.join(path), default_name=default_name(path))
            if not path: seen_nosec.add(i); continue   # not listed by the wardrobe: keeps its template's labels
            n_hand += bool(row['name'].strip())
            key = f'ws_item_{i.lower()}'
            labels[f'0x{i}'] = {'name': key + '_name', 'variant': key + '_variant'}
            text[key + '_name'] = row['name'].strip() or row['default_name']
            text[key + '_variant'] = row['description'].strip() or f'Added item {i}'
    with open(table, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n'); w.writeheader()
        for i in sorted(rows, key=lambda i: (rows[i]['section'], i)): w.writerow(rows[i])
    json.dump({'items': labels}, open(out_labels, 'w', encoding='utf-8'), indent=1)
    json.dump(text, open(out_text, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'{len(labels)} pieces: {n_hand} named by hand, {len(labels) - n_hand} with the section name, '
          f'{n_nosec} without a wardrobe section; table {table} ({len(rows)} rows)')

if __name__ == '__main__':
    main()
