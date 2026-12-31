# ================= HALL =================
BL('HALL','everyday tables',('folding',),(5.0,6.0,6.1,10.7),0,(5.55,6.1),(12.15,4.50),skip='light',zmax=2)
BL('HALL','everyday rails',('folding',),(4.2,6.4,5.05,10.0),0,(4.65,6.6),(10.10,4.75),skip='light',zmax=2)
BL('HALL','jeans rail',('folding',),(9.9,6.9,10.75,8.8),0,(10.3,7.0),(10.10,8.05),skip='light',zmax=2)
BL('HALL','jeans table',('folding',),(9.8,8.75,10.8,10.6),0,(10.3,8.8),(12.15,10.15),skip='light',zmax=2)
BL('HALL','smart wall',('pressed',),(0,2.6,1.25,7.35),180,(.08,2.7),(17.94,9.15),skip='light')
BL('HALL','smart front rail',('pickup',),(3.5,5.0,6.9,5.8),90,(3.6,5.37),(15.50,4.50))
BL('HALL','tailor table',('pressed',),(0,9.0,1.0,10.35),0,(.4,9.05),(15.50,9.10),skip='backboard|gmt_rail|shelf|pants|dress|light|iron')
fig('HALL','0E0C0691',15.5,11.3,90,f=True)
for x,r,f in((11.35,'B41B25D9',0),(16.4,'9CA3B7D4',0)): BX('HALL',x-.45,x+.45,1.0,1.9,0,.18,'marblew','plinth'); fig('HALL',r,x,1.45,180,.18,f=bool(f))
for x in(12.75,15.0): P_('HALL','mint_security_antenna_02a',x,.75,0)
P_('HALL','mint_mat_entrance_03a',AX,1.0)
# ================= ACTIVITY =================
BL('ACTIVITY','tank',('wet',),(3.4,12.2,5.4,17.1),0,(4.45,14.3),(2.55,3.95),skip='towel|sign_wet|puddle|decal',zmax=2.4)
BL('ACTIVITY','swim wall',('wet',),(-.1,11.9,.9,14.85),180,(0,11.95),(9.50,7.36),skip='glass_bricks|flag|lifering')
BL('ACTIVITY','team wall',('teamwash',),(5.15,12.1,5.85,16.3),-90,(5.23,12.1),(3.50,7.40),skip='bench|sock|hoop|trophy|glove|cone|basket',zmax=3.0)
P_('ACTIVITY','prop_am_basketball_hoop_03a',1.75,3.95,90,2.45)
BL('ACTIVITY','sneakers',('dryers',),(15.3,15.4,16.0,16.6),-90,(15.94,15.5),(4.35,.25),skip='wash|sign')
BL('ACTIVITY','sneakers',('dryers',),(15.3,12.8,16.0,14.0),-90,(15.94,12.9),(5.37,.25),skip='wash|sign')
BL('ACTIVITY','ball cage',('teamwash',),(5.5,14.9,6.6,15.95),0,(5.98,15.43),(5.7,4.9),skip='hoop|fence|wire|gmt',zmax=1.9)
BL('ACTIVITY','bench',('teamwash',),(5.4,12.0,7.2,12.85),0,(6.28,12.52),(7.6,6.1),skip='wire|gmt')
fig('ACTIVITY','22F598BB',5.0,3.1,-60,f=True)
# ================= WORK =================
BL('WORK','lockers',('city',),(11.3,19.0,12.2,23.5),90,(11.4,23.4),(1.75,7.55),skip='stop')
BL('WORK','duty wall',('city',),(15.2,18.6,16.3,22.75),90,(15.95,22.7),(4.50,12.62),skip='wear|light')
P_('WORK','mint_punchcard_rack_01a',XL+.03,9.55,90,1.1)
P_('WORK','prop_am_bench_int_08a',5.0,9.25,0); fig('WORK','515C8EE0',3.75,9.25,180); fig('WORK','1D572141',6.4,9.25,180)
BX('WORK',7.47,7.53,9.27,9.33,0,4.6,'brass','fire pole'); BX('WORK',7.05,7.95,8.85,9.75,0,.10,'orange','pole foot'); P_('WORK',MAN,7.5,9.17,0,2.35,row='E1F09982',n='comes down the pole')
# ================= RACE =================
BL('RACE','riding gear',('dock',),(6.2,18.6,7.2,23.4),90,(6.35,23.4),(4.45,12.77),skip='concrete')
P_('RACE','prop_am_bike_lift_01b',5.0,14.95,65)
P_('RACE','mint_vehicle_sanchez_01a',5.0,14.95,65,.42,n='motocross bike')
for y,h in((15.55,.40),(16.30,.60),(17.05,.25)): BX('RACE',8.75,9.55,y-.36,y+.36,0,h,'orange','podium')
for r,y,h in(('3DA450EC',15.55,.40),('67A54A8D',16.30,.60),('BAE84B72',17.05,.25)): fig('RACE',r,9.15,y,90,h)
# ================= STOCK =================
for k in range(3): P_('STOCK','prop_am_shelf_metal_10a',6.30,18.9+1.45*k,90); P_('STOCK','prop_am_clutter_boxes_11a',6.32,18.9+1.45*k,0,.1)
for k in range(2):
    for x in(8.35,8.87): P_('STOCK','prop_am_shelf_metal_10a',x,19.9+1.45*k,90)
for x,y,z in((8.35,19.9,.1),(8.87,21.35,.1),(8.6,19.9,.85),(8.6,21.35,1.5),(6.32,20.35,1.5),(6.32,18.9,.85)): P_('STOCK','prop_am_clutter_boxes_12a',x,y,90,z)
P_('STOCK','mint_locker_club_01a',10.78,20.3,-90); P_('STOCK','prop_am_desk_office_02b',10.0,22.5,0); P_('STOCK','prop_am_trolley_cage_01a',7.2,22.4,0)
# ================= VAULT =================
at('VAULT','mint_door_vault_02a_2m5_r',AX,P,0,0,'vault wall',cut=-.1)
at('VAULT','mint_door_vault_02b_2m5_r',AX+1.20,P-.30,0,0,'vault door, open')
BL('VAULT','jewelry east',('pockets',),(15.2,5.0,16.1,8.8),0,(16.03,5.03),(16.54,16.75),skip='cork|light')
BL('VAULT','jewelry west',('pockets',),(15.2,8.8,16.1,11.7),180,(16.03,11.7),(11.20,16.75),skip='light')
BL('VAULT','deposit boxes',('hidden',),(0,22.6,.75,25.8),-90,(-.06,24.25),(AX,VN),only='deposit_boxes|gloves|skull|gauze')
P_('VAULT','mint_rug_fur_02a',AX,18.7,0,.01); BX('VAULT',AX-.75,AX+.75,17.95,19.45,.0,.30,'marblew','plinth')
P_('VAULT','prop_am_alligator_stuffed_01a',AX,18.65,0,.30,n='standing alligator')
P_('VAULT','prop_am_chair_leather_02a',11.9,20.55,140,0,5)
# ================= ROOMS =================
for k in range(1,4):
    for x0,x1 in((16.69,17.95),(20.2,21.5)): BX('ROOMS',x0,x1,YB+1.18*k-.06,YB+1.18*k+.02,0,2.2,'rose','cabin wall')
BL('ROOMS','underwear',('delicates',),(.1,18.7,.9,20.0),0,(.2,18.8),(16.80,16.0),skip='pole|curtain|dd_')
# ================= WESTERN =================
P_('WESTERN','prop_am_statue_horse_01a',25.55,14.15,0,n='white horse')
P_('WESTERN','prefab_am_rodeo_pen_gate_04',24.65,13.60,90); P_('WESTERN','prefab_am_rodeo_pen_gate_05',24.65,15.25,90); P_('WESTERN','prefab_am_rodeo_pen_gate_04',25.33,15.85,0)
P_('WESTERN','prop_am_haybale_seating_01a',21.2,15.9,0); fig('WESTERN','3238814B',24.0,14.0,80)
BL('WESTERN','boots bench',('city',),(12.3,25.75,14.4,26.95),0,(12.4,26.95),(20.85,17.60),skip='log|wear|boiler|washer')
# ================= SHOES =================
for k in range(4): BL('SHOES','shoe wall',('dryers',),(15.3,15.4 if k%2 else 12.8,16.0,16.6 if k%2 else 14.0),180,(15.94,16.5 if k%2 else 13.9),(18.30,4.5+1.12*k),skip='wash|sign')
# ================= FRONT EAST =================
BL('CHECKOUT','checkout',('pickup','pockets'),(10.4,1.5,13.85,4.05),90,(12.1,1.6),(26.40,9.95),skip='light')
P_('SHOES','prop_am_bench_int_08a',20.75,6.3,90)
BL('HATS','hat shelf',('hat',),(10.8,9.95,12.2,10.7),180,(11.5,10.6),(18.95,1.42),skip='light')
BL('HATS','hat bench',('hat',),(10.0,5.8,12.0,6.6),-90,(11.0,6.55),(22.80,5.8),skip='light|mirror_wall|rail')
BL('HATS','bag rail',('hat',),(11.0,6.75,11.7,8.05),90,(11.35,7.4),(22.0,.65))
BX('HATS',18.25,19.62,1.34,1.37,.05,3.1,'winblue','hanging sheet')
# ================= COSTUMES =================
BX('COSTUMES',24.80,26.10,2.35,4.20,0,.28,'redw','stage')
P_('COSTUMES',MAN,25.15,3.1,90,.30,row='773677B8',n='wolf'); P_('COSTUMES',MAN,25.75,3.5,-90,.30,row='9CA3B7D4',n='blue suit')
BL('COSTUMES','masks',('dock',),(10.6,18.9,11.45,21.75),90,(11.4,19.0),(26.4,7.18),skip='decal')
# ================= WINDOWS =================
BX('w1',1.45,3.95,.32,1.10,0,.15,'plat','platform'); BX('w2',6.7,9.3,.32,1.30,0,.15,'plat','platform'); BX('w3',18.3,20.95,.32,1.22,0,.15,'plat','platform')
BX('w6',26.72,XR-.05,5.5,7.1,0,.15,'plat','platform'); BX('w7',26.60,XR,9.3,12.25,0,.25,'plat','platform')
fig('w1','54B034FE',2.2,.72,180,.15,f=True); P_('w1','prop_am_beach_bag_04a',3.1,.7,0,.15); P_('w1','prop_am_rubber_duck_01a',3.55,.65,0,.15)
P_('w2','prop_am_gym_treadmill_01a',7.95,.80,90,.15); P_('w2','gmt_mannequin_m_01b',7.80,.80,-90,.35,row='9E5BFA5B',n='runner')
BL('w3','blue room',('pickup',),(10.3,.2,13.3,1.42),0,(10.9,.9),(18.80,.80),skip='counter_retail|light|proxy|base_01',dz=-.05)
P_('w3',FEM,20.50,.80,180,.62,row='0E0C0691',n='figure')
at('w45','mint_tw2_20_pol1b_mirror_lineup',(BRD[0][0]+BRD[1][0])/2,(BRD[0][1]+BRD[1][1])/2,1.6,0,'line-up board')
BX('w45',23.75,26.5,.45,1.25,0,.12,'black2','platform')
for r,x,f in(('3238814B',24.2,0),('515C8EE0',24.82,0),('41510E40',25.44,1),('67A54A8D',26.06,0)): fig('w45',r,x,.85,180,.12,f=bool(f))
P_('w6','prop_am_table_makeup_01a',26.95,6.65,90,.15); fig('w6','E079AB6D',27.05,5.85,-70,.15,f=True)
BL('w7','laundry day',('pickup',),(.6,.2,3.40,1.42),90,(1.0,1.42),(26.70,9.85),skip='counter_retail|light',dz=.05)

# ---- round 2
BL('COSTUMES','furs on brass rails',('hidden',),(2.9,26.3,4.6,27.0),90,(3.8,26.95),(23.10,5.85),skip='mirror')
BL('COSTUMES','big heads',('hidden',),(0,23.0,.75,25.6),0,(.02,23.1),(23.08,4.55),only='mascot_mask|teddy_large_head|robot_head|proxy_m_head')
BL('WORK','work trousers table',('folding',),(9.9,14.2,10.9,16.0),90,(10.4,15.2),(5.9,10.0),skip='light|mannequin|iron') if 0 else None
P_('WORK','prop_am_gurney_01a',2.35,9.25,90)
for x in(22.6,23.7): P_('WESTERN','prefab_am_saddlerack_01',x,12.74,180,1.2)
P_('WESTERN','prop_am_trophy_deer_skull_02a',21.9,17.42,0,2.55); P_('WESTERN','prop_am_ped_hat_cowboy_01b',21.2,17.35,0,2.2); P_('WESTERN','prop_am_ped_hat_cowboy_01b',21.7,17.35,0,2.2); P_('WESTERN','prop_am_ped_hat_cowboy_01b',22.2,17.35,0,2.2); P_('WESTERN','prop_am_ped_hat_cowboy_01b',22.7,17.35,0,2.2); BX('WESTERN',20.9,23.0,17.2,17.59,2.14,2.2,'board','hat shelf')
P_('WESTERN','prop_am_barrel_wood_01a',21.0,12.8); P_('WESTERN','gmt_rail_stand_high_01a_coated',22.2,13.3+.9,0) if 0 else None
fig('ROOMS','50B185EA',17.9,16.5,-90) if 0 else None
P_('ROOMS','mint_nm19_clb1b_mirror_backstage_01a',21.40,16.0,90) if 0 else None

# ---- round 3
P_('WORK','prop_am_gurney_01a',3.6,10.0,90) if 0 else None
P_('WORK','prop_am_fire_hose_01a',8.6,7.75,180,1.0) if 0 else None
P_('WORK','prop_am_fire_hose_01a',1.55,9.0,90,1.0)
BL('CABIN','log cabin',('city',),(11.8,23.4,16.4,27.4),0,(16.3,27.25),(26.38,22.03),skip='wear|boiler|pipeins',zmax=3.2,only='log|stump|axe|coat|overalls|trucker|shacket|firewood|boot|deer|cap_flat|proxy|base')
P_('RACE','prop_am_tool_cabinet_01a',1.70,13.1,90); P_('RACE','prop_am_flag_rt_thrillbilly_mud_club_02a',4.4,17.55,90,1.7)
P_('ROOMS','gmt_mannequin_base_01a',18.3,16.9) if 0 else None
fig('ROOMS','22F598BB',18.35,16.9,-60,f=True) if 0 else None

n0=len(I)
BX('ALT',13.87-.45,13.87+.45,18.25,19.15,0,.55,'marblew','plinth2'); P_('ALT','prop_am_ld_bk04_bust_tall_emp_yng_l_01a',13.87,18.7,0,.30)
ALT['mid2']=I[n0:]; del I[n0:]
P_('ALT','mint_gun_vault_02b',13.87,18.9,0,.30)
for x,y,z,m in((13.6,18.0,.30,'prop_am_jewel_necklace_01a'),(13.9,17.98,.30,'prop_am_jewel_necklace_01b'),(14.2,18.05,.30,'prop_am_excon_gold_bar_01a'),(14.25,18.12,.30,'prop_am_excon_gold_bar_01a'),(14.2,18.08,.33,'prop_am_excon_gold_bar_01a'),(13.4,18.05,.30,'prop_am_jewel_bust_01a')): P_('ALT',m,x,y,0,z)
ALT['mid3']=I[n0:]; del I[n0:]
