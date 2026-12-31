"""Turn the store's light here after a walk in the game. 1.0 = as planned; 1.3 = a third stronger, 0.7 = a third weaker. A lamp gets room x kind. Then build again. A step you can see is about 1.3."""
ROOMS=dict(HALL=1.0,ACTIVITY=1.0,WORK=1.0,RACE=1.0,STOCK=1.0,VAULT=1.0,ROOMS=1.0,WESTERN=1.0,CABIN=1.0,SHOES=1.0,HATS=1.0,CHECKOUT=1.0,COSTUMES=1.0)
KINDS=dict(
 fill=1.0,      # soft light under the globes and hanging lamps, no shadow
 lamp=1.0,      # the hanging lamps, globes, tubes and wall lamps themselves
 spot=1.0,      # round spots in ceilings and under the hall's beams
 head=1.0,      # heads on rails, at shelves and goods
 wash=1.0,      # the six heads on the name wall
 sign=1.0,      # light behind the marble plate of the name, or the picture lamps over it (site/lead/signs.py)
 day=1.0,       # the four day lamps under the skylight, 6 to 19 h
 strip=1.0,     # light strips in shelves, on the cornices, in the shaft of the skylight
 window=1.0,    # lamps and footlights on the figures in the shop windows
 stage=1.0)     # stage lamps inside the costume room
# whole store: which shop's exposure the rooms use. int_clt_6 = planned; int_clt_1_gfa = about a stop darker; tw4_26_str_1_gfa = brighter, as in the store of today
EXPOSURE='int_clt_6'
def factor(sec,kind): return ROOMS.get(sec,1.0)*KINDS.get(kind,1.0)
