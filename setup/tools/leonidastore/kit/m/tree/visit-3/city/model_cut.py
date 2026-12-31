"""Which triangles go. One table per model: part -> triangle numbers (or 'all'). Numbers from effete/building.json and behind.json, extended by what check_city found."""
from mdl import *
R=lambda *a:[k for x,y in a for k in range(x,y+1)]
B=json.load(open(J('..','effete','building.json')))['parts']; BH=json.load(open(J('..','effete','behind.json')))
def role(*n):
    o={}
    for k in n:
        for g,r in B[k]['triangles'].items(): o.setdefault(int(g),[]).extend(R(*r))
    return o
def merge(*d):
    o={}
    for x in d:
        for g,r in x.items(): o[g]=sorted(set(o.get(g,[]))|set(r))
    return o
WHY1={'main door leaves':role('door_leaves_main_door'),'panes of the main door':role('glass_main_door'),'panes of the 7 windows':role('glass_shop_windows'),'paper and dirt on and behind the panes':role('paper_and_dirt_behind_glass'),
 'letting signs':role('for_rent_papers'),'garage roller door':role('garage_roller_door_west'),'wall behind the roller door':role('wall_behind_garage_roller'),'back door':role('back_door_west_leaf'),'side door':role('east_side_door_leaf'),
 'inner walls':role('inner_walls','inner_corner_room_door'),'EFFETE letters':role('sign_letters_EFFETE')}
WHY1['dirt at the foot of the back door']={38:[2,3]}      # found by check_city: a strip of 0.95 x 0.21 m in the plane of the leaf, it would float in the open door
WHY1['second inner wall, 1 mm before (south) and 4 mm behind (east) ours, seen only while a street opening is in the picture (12-26)']={1:R((725,743),(788,836),(899,902),(1212,1217),(1252,1253),(1260,1273),(1301,1302),(1322,1325))}
FLASH=[20,21,22,23,24,25,26,27,38,39,40,41,42,43,44,45]
CLOTH=('cloth1','cloth2','cloth3')      # the awnings, models of their own (east, south right, south left); part 1 = the red EFFETE letters on their front edges, picture 65a435adcd090d75
WHY1['flashing round the old small skylight (its glass roof goes, four longer ones come)']={45:FLASH}
KILL={'structure1':merge(*WHY1.values()),'structure1_details':{5:R((0,311))}}
c=BH['cut']['triangles']['3.55']; KILL['structure2']={}; KILL['structure2_dtl']={}
for r in c: KILL['structure2' if r['model'].endswith('2') else 'structure2_dtl'][r['part']]=R(*r['triangles_whole'],*r['triangles_only_partly'])
KILL.update({n:{1:R((0,31 if n=='cloth3' else 47))} for n in CLOTH})
