"""itemprops.py: catalog items that have no text of their own get a copy of another item's properties (labelset.py then names them).

    python -I itemprops.py <in catalog_sp.zmt> <out.zmt> <labels.json>

labels.json = {"items": {"0xID": {"name": label, "variant": label, "props_like": "0xOTHER"}}}; only entries with props_like are used.
The item record itself (class, tags, price key) is not touched."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catwrite import Writer, ITEM_MAP, PROP_MAP
w = Writer(open(sys.argv[1], 'rb').read()); items, props = w.pairs(ITEM_MAP), w.pairs(PROP_MAP); pt = w.map_info(PROP_MAP)[3]
want = {int(k, 16): int(v['props_like'], 16) for k, v in json.load(open(sys.argv[3], encoding='utf-8'))['items'].items() if 'props_like' in v}
for i, like in want.items():
    assert i in items and i not in props and like in props, f'{i:08X} like {like:08X}'
    props[i] = w.new_pair(pt, props[like], i, {}); print(f'{i:08X}: properties copied from {like:08X}')
w.put_pairs(PROP_MAP, props)
d = w.p.build(); open(sys.argv[2], 'wb').write(d); print(f'{len(want)} items; wrote {sys.argv[2]} ({len(d)} bytes)')
