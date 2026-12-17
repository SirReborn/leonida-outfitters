# pause_rows.py (v2, PROPOSED for the setup; pause-rows-all-1, 2026-12-14; not yet merged)
# pause_rows.py <pause_menu_main.zmt.xml from vicerpf convert> <out.xml> <rows.json> <row,row,...> [--larp-row]
# Adds one pause-menu row per installed mod after "Settings" in GTA VI's pause menu, in the order of rows.json
# (not the order given). Each row is a copy of the game's Help row: picking it sends a script event on the mod's
# own channel with parameter OPEN (the mod's plugin reads its channel once the game unpauses), then follows the
# flow link exit_to_game (closes the menu, as Back does). Always start from the GAME's own layout.
# v2 (handoff\research-out\pause-rows-all.md):
#  - FIRST-4-KIB RULE: LarpCity v1.4-rc.1 reads through and fails on any pause_menu_main whose first 4 KiB equal the
#    game's (crash, pause-menu-layer-clash.md). The screen's own LayoutParams get horizontalAlignment and
#    verticalAlignment swapped, which changes the packed file's first 4 KiB; the caller must still check the PACKED
#    entry (first 4096 bytes != the game's file's first 4096 bytes) and stop if equal.
#  - --larp-row: also the layer's own "LARP settings" row right after Settings (a copy of the game's Settings row with
#    the 5 strings LarpCity's patch swaps). Only when the layer is LarpCity v1.4+ (setup.py decides; see the note).
#  - at most 11 rows in the root list (the list does not scroll; 11 fit the panel): stops above that.
#  - --under-game: the mods' rows go into Pause > Game, after Exit (copies of Game's Exit row, without an icon), and the
#    root list keeps the game's own 7 entries. Homestead adds its own row after Settings only to that unchanged root list
#    (up to Homestead 0.2.0-rc.13: exactly 7 entries, Settings 6th). The LARP settings row stays in the root list.
import copy, json, sys
import xml.etree.ElementTree as ET

args = [a for a in sys.argv[1:] if not a.startswith('--')]
larp = '--larp-row' in sys.argv
under_game = '--under-game' in sys.argv
src, dst, table, wanted = args[0], args[1], args[2], [w for w in args[3].split(',') if w]
ROWS = json.load(open(table, encoding='utf-8'))['rows']
PARAM = "OPEN"
MAX_ROWS = 11
known = [r['row'] for r in ROWS]
for w in wanted:
    if w not in known: raise SystemExit(f"unknown row {w} (rows.json has {', '.join(known)})")

tree = ET.parse(src)
root = tree.getroot()

def by_name(parent, name):
    for el in parent.iter():
        n = el.find("Name")
        if n is not None and n.text == name:
            return el
    raise SystemExit(f"{name} not found")

# first-4-KiB rule: swap the two alignment members of the screen's own LayoutParams (game order: horizontal, vertical)
lp = root.find("UIScreen/LayoutParams")
kids = [c.tag for c in lp]
hi, vi = kids.index("horizontalAlignment"), kids.index("verticalAlignment")
if vi != hi + 1: raise SystemExit(f"screen LayoutParams not in the game's order: {kids} (start from the game's layout)")
v = lp[vi]; lp.remove(v); lp.insert(hi, v)

stack = by_name(root, "STACK_Navigation_Root_Index")
rows = stack.find("Children")
names = [r.find("Name").text for r in rows]
print("rows before:", names)
help_row = next(r for r in rows if r.find("Name").text == "PREFAB_List_Item_Help")
settings_row = next(r for r in rows if r.find("Name").text == "PREFAB_List_Item_Settings")

def make_row(suffix, label, icon, channel):
    row = copy.deepcopy(help_row)
    row.find("Name").text = "PREFAB_List_Item_" + suffix
    sel = next(b for b in row.find("BehaviorSet/Behaviors") if b.findtext("Name") == "selectable")
    ev = sel.find("ScriptEventOp")
    ev.find("EventChannel").text = channel
    hp = ET.SubElement(ev, "HashParameter"); hp.text = PARAM
    sel.find("FlowOp/Link").text = "exit_to_game"
    bs = row.find("BindingSet")          # always enabled: drop the HelpAvailable binding
    if bs is not None:
        row.remove(bs)
    n_icons = 0
    for img in row.iter("Item"):
        t = img.find("Texture")
        if t is not None and t.text == "index_help": t.text = icon; n_icons += 1
        if t is not None and t.text == "index_help_focus": t.text = icon + "_focus"; n_icons += 1
    if n_icons != 2: raise SystemExit(f"expected 2 icon textures in the Help row, found {n_icons}")
    lbl = by_name(row, "TXT_Label")
    txt = lbl.find("Text")
    i = list(lbl).index(txt)
    lbl.remove(txt)
    raw = ET.Element("RawText"); raw.text = label
    lbl.insert(i, raw)
    return row

def make_game_row(exit_row, suffix, label, channel):
    row = copy.deepcopy(exit_row)
    row.find("Name").text = "PREFAB_List_Item_" + suffix
    sel = next(b for b in row.find("BehaviorSet/Behaviors") if b.findtext("Name") == "selectable")
    ev = sel.find("ScriptEventOp")
    ev.find("EventChannel").text = channel
    hp = ET.SubElement(ev, "HashParameter"); hp.text = PARAM
    sel.find("FlowOp/Link").text = "exit_to_game"
    bs = row.find("BindingSet")          # always shown: drop the ExitGameVisible binding
    if bs is not None:
        row.remove(bs)
    lbl = by_name(row, "TXT_Label")
    txt = lbl.find("Text")
    i = list(lbl).index(txt)
    lbl.remove(txt)
    raw = ET.Element("RawText"); raw.text = label
    lbl.insert(i, raw)
    return row

# LarpCity v1.4-rc.1's row (its patch 0x70A5A0 copies the Settings row and swaps these 5 strings)
LARP_SWAPS = {'to_settings': 'to_larp_settings', 'PREFAB_List_Item_Settings': 'PREFAB_List_Item_LarpSettings',
              'index_settings': 'index_game', 'index_settings_focus': 'index_game_focus',
              'PM_INDX_SET': 'LARP_PAUSE_SETTINGS'}
def make_larp_row():
    row = copy.deepcopy(settings_row); n = {}
    for el in row.iter():
        if el.text in LARP_SWAPS: n[el.text] = n.get(el.text, 0) + 1; el.text = LARP_SWAPS[el.text]
    if n != {k: 1 for k in LARP_SWAPS}: raise SystemExit(f"Settings row is not the one LarpCity patches: {n}")
    return row

at = names.index("PREFAB_List_Item_Settings") + 1
if larp:
    if "PREFAB_List_Item_LarpSettings" in names: raise SystemExit("already has the LARP row: start from the game's own layout")
    rows.insert(at, make_larp_row()); at += 1
if under_game:
    game_list = by_name(root, "STACK_Navigation_SaveGame_Index").find("Children")
    game_names = [r.findtext("Name") for r in game_list]
    if "PREFAB_List_Item_Exit" not in game_names: raise SystemExit(f"Game's list has no Exit row: {game_names}")
    exit_row = game_list[game_names.index("PREFAB_List_Item_Exit")]
    g_at = game_names.index("PREFAB_List_Item_Exit") + 1
for r in ROWS:
    if r['row'] not in wanted: continue
    if "PREFAB_List_Item_" + r['row'] in names:
        raise SystemExit(f"already has the {r['row']} row: start from the game's own layout")
    if under_game:
        if "PREFAB_List_Item_" + r['row'] in game_names:
            raise SystemExit(f"Game's list already has the {r['row']} row: start from the game's own layout")
        game_list.insert(g_at, make_game_row(exit_row, r['row'], r['label'], r['channel']))
        g_at += 1
        continue
    rows.insert(at, make_row(r['row'], r['label'], r['icon'], r['channel']))
    at += 1
if under_game: print("Game rows after:", [r.findtext("Name") for r in game_list])
after = [r.find("Name").text for r in rows]
n_list = sum(1 for n in after if n.startswith("PREFAB_List_Item_"))
if n_list > MAX_ROWS: raise SystemExit(f"{n_list} rows: the pause list shows at most {MAX_ROWS} (it does not scroll)")
print("rows after:", after)
ET.indent(tree, space="  ")
with open(dst, "wb") as f:
    f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n')
    tree.write(f, encoding="utf-8", xml_declaration=False)
