"""The store at EFFETE as numbers: rooms, their free boxes, solids inside them, openings. Building frame. Used by room.py (faces), solid.py (collision, inside mesh), make_effete.py (definition) and check_effete.py."""
import json,os
AT=(-400.4505,2171.5397,2.30); TURN=5.0
HALL,ACT,WORK,RACE,STOCK,VAULT,ROOMS,WEST,CABIN,COST,DISP,SHOP=range(1,13); PB,PS=102,103      # PB, PS = the little space before the back door and the side door (belongs to the street, room 0)
NAME={HALL:'hall',ACT:'activity',WORK:'work',RACE:'race',STOCK:'stock',VAULT:'vault',ROOMS:'rooms',WEST:'western',CABIN:'cabin',COST:'costumes',DISP:'window7',SHOP:'shop'}
C0,C1=9.42,9.78; E0,E1=17.96,18.32; CY=(1.95,4.45,6.95,9.45,11.95); B0,B1=9.80,17.94; ZB0=ZB1=3.6; U0,U1=9.90,17.84        # columns west, east; over 3.6 the hall is narrower: its upper walls (site lead, change 1)
HTOP=7.9; WELL=(11.45,16.29,4.67,14.25,9.30); BAYS=[(4.67,6.73),(7.17,9.23),(9.67,11.73),(12.17,14.25)]; HOLE=(12.57,15.17,2.55); PLATE=(11.3,18.8,3.10)                  # skylight = the city's four holes in the roof (BAYS, one glass roof each, the cross beams run through between them); wall behind the vault plate
D1=1.22; D2=2.12; DH=2.26                                                                                       # holes for the game's door frames (single, double): stock openings are 3 cm larger all round
def dbl(c,w): return (c-w/2,c+w/2)
STAFF=dbl(10.40,D1); SERV=dbl(18.94,D1); SIDE=dbl(16.67,D1); GOODS=dbl(7.39,D2); BACK=dbl(11.24,D2); GAR=(13.42,17.40,2.75); MAIN=(12.144,15.603,2.914)
WS=[('w1',1.365,3.838,ACT),('w2',6.855,9.328,ACT),('w3',18.375,20.848,SHOP),('w4',23.872,26.345,COST)]; WE=[('w5',1.420,3.893,COST),('w6',5.494,7.968,COST),('w7',9.570,12.043,DISP)]; WZ=(.053,2.914); NICHE=(.47,1.37,.55,4.52,0,2.55); SHAFT=(6.08,7.32,8.82,10.06,3.6,4.9); ROOF=((12.4,3.75),(13.35,4.75),(15.0,5.45),(16.65,4.75),(17.6,3.75))      # frames of the building: holes of its walls
PORCH={'back':(1.149,1.22,9.94,12.54,-.16,2.05),'side':(26.55,26.66,16.12,17.22,-.16,2.04)}
FREE=[(HALL,9.6,18.14,1.95,15.1,0,3.6),(HALL,U0,U1,1.95,15.1,3.6,HTOP),(HALL,9.6,18.14,.25,1.95,0,3.6),(HALL,*WELL[:4],HTOP,WELL[4]),
 (ACT,1.37,9.6,.25,7.4,0,3.6),(ACT,1.37,9.46,.25,7.4,3.6,4.6),(ACT,*NICHE),(WORK,1.37,9.6,7.55,12.62,0,3.6),(WORK,*SHAFT),(RACE,1.37,9.6,12.77,17.6,0,3.6),(RACE,1.37,9.5,12.77,15.0,3.6,4.5),(RACE,1.37,9.6,15.0,17.6,3.6,4.5),
 (STOCK,6.05,11.05,17.75,22.95,0,2.95),(STOCK,9.75,11.05,15.25,17.75,0,2.95),(STOCK,11.05,16.54,21.45,22.95,0,2.95),
 (VAULT,11.2,16.54,15.59,21.3,0,3.4),(ROOMS,16.69,21.5,17.75,22.8,0,2.95),(ROOMS,18.9,20.45,15.25,17.75,0,2.95),(ROOMS,16.69,18.9,15.66,17.75,0,2.95),
 (WEST,20.6,26.4,12.4,17.6,0,3.6),(WEST,20.47,26.4,12.4,17.6,3.6,5.45),(WEST,20.45,21.3,12.25,15.1,0,3.6),(WEST,21.3,22.1,12.25,12.4,0,3.6),(CABIN,21.65,26.4,17.75,22.05,0,2.95),
 (COST,23.05,27.56,.25,7.2,0,3.6),(COST,26.6,27.56,7.2,8.25,0,3.6),(DISP,26.6,27.56,9.3,12.25,0,3.2),
 (SHOP,18.14,22.9,.25,4.45,0,3.6),(SHOP,18.3,21.3,4.45,12.25,0,3.6),(SHOP,18.14,18.3,9.27,15.1,0,3.6),(SHOP,18.3,20.45,12.25,15.1,0,3.6),(SHOP,21.3,22.9,4.45,7.35,0,3.6),(SHOP,21.3,26.45,7.35,12.25,0,3.6),
 # structure taken out again
 (0,9.6,9.75,.25,1.95,0,3.6),(0,17.99,18.14,.25,1.95,0,3.6),(0,B1,18.30,4.63,9.27,0,3.6),(0,9.6,9.75,14.95,15.1,0,3.6),(0,C0,C1,12.13,12.77,0,3.6),
 (0,9.53,9.6,7.4,7.55,0,3.6),
 # ways through walls: half of the wall to each side
 (ACT,7.75,9.15,7.4,7.475,0,2.6),(WORK,7.75,9.15,7.475,7.55,0,2.6),(WORK,1.9,4.1,12.62,12.695,0,2.6),(RACE,1.9,4.1,12.695,12.77,0,2.6),(RACE,*GOODS,17.6,17.675,0,DH),(STOCK,*GOODS,17.675,17.75,0,DH),
 (HALL,*STAFF,15.1,15.175,0,DH),(STOCK,*STAFF,15.175,15.25,0,DH),(SHOP,19.05,20.35,15.1,15.175,0,2.5),(ROOMS,19.05,20.35,15.175,15.25,0,2.5),
 (SHOP,22.9,22.975,2.1,4.25,0,2.7),(COST,22.975,23.05,2.1,4.25,0,2.7),(WEST,23.36,25.64,17.6,17.675,0,2.7),(CABIN,23.36,25.64,17.675,17.75,0,2.7),
 (HALL,PLATE[0],18.14,15.1,15.2,0,PLATE[2]),(SHOP,18.14,PLATE[1],15.1,15.2,0,PLATE[2]),(HALL,HOLE[0],HOLE[1],15.2,15.30,0,HOLE[2]),(VAULT,HOLE[0],HOLE[1],15.30,15.59,0,HOLE[2]),
 # to the street
 (HALL,MAIN[0],MAIN[1],.135,.25,0,MAIN[2]),*[(r,a,b,.133,.25,*WZ) for _,a,b,r in WS],*[(r,27.56,27.614,a,b,*WZ) for _,a,b,r in WE],
 (RACE,1.20,1.37,GAR[0],GAR[1],0,GAR[2]),(WORK,1.295,1.37,*BACK,0,DH),(PB,1.22,1.295,*BACK,0,DH),(PB,*PORCH['back']),(WEST,26.4,26.475,*SIDE,0,DH),(PS,26.475,26.55,*SIDE,0,DH),(PS,*PORCH['side'])]
# where the building's own frames and reveals are already: no faces of ours (x0,x1,y0,y1,z0,z1); True = the floor still is ours
HIDE=[((MAIN[0],MAIN[1],.135,.25,0,MAIN[2]),True),*[((a,b,.133,.25,*WZ),False) for _,a,b,_r in WS],*[((27.56,27.614,a,b,*WZ),False) for _,a,b,_r in WE],((1.20,1.249,GAR[0],GAR[1],0,GAR[2]),True)]
# solids standing in the rooms. tags: 1 plain, 2 clad column, 3 beam round the hall, 4 green cross beam, 5 concrete beam
CLAD=[(a,b,round(y-.18,4),round(y+.18,4)) for y in CY for a,b in((C0,C1),(E0,E1)) if (a,y) not in((C0,11.95),(E0,6.95))]+[(C0,C1,11.77,12.77)]      # the one inside the SMART wall stays hidden, the one at WORK | RACE is a longer pier
_y=[(round(y-.18,4),round(y+.18,4)) for y in CY]
SOLID=[(2,*c,0,ZB0) for c in CLAD]
SOLID+=[(4,U0,U1,round(y-.12,4),round(y+.12,4),7.4,HTOP) for y in CY[1:4]]+[(4,U0,U1,11.83,12.07,7.4,HTOP)]+[(4,U0,U1,1.95,2.07,7.4,HTOP)]      # cross beams of the hall over the pillars
_a,_b,_c,_d,_t=WELL; SOLID+=[(4,round(_a-.1,4),_a,round(_c-.1,4),round(_d+.1,4),7.4,HTOP),(4,_b,round(_b+.1,4),round(_c-.1,4),round(_d+.1,4),7.4,HTOP),(4,_a,_b,round(_c-.1,4),_c,7.4,HTOP),(4,_a,_b,_d,round(_d+.1,4),7.4,HTOP)]+[(1,_a,_b,p[1],q[0],9.28,_t) for p,q in zip(BAYS,BAYS[1:])]                    # frame of the skylight
SOLID+=[(1,26.35,27.56,.25,.41,0,3.6)]                                                                     # corner pier of the house (city agent): stands into COSTUMES beside window 4
SOLID+=[(5,round(x-.09,4),round(x+.09,4),12.77,17.6,4.16,4.5) for x in(3.0,5.6,8.2)]
# openings: name, first room, second (0 = street), axis of the plane, plane, from, to, z0, z1 of the hole, flag. Flags as stock clothes shops: window 0x8, door that stands open or no door 0, closed working door 0x40
GARAGE=os.environ.get('GARAGE') or 'work'      # work = the game's roller door, placed shut (default since round 7) | open = rolled up, own slats
WIN,WAY,DOOR=0x8,0x0,0x40
AJAR={'staff door':80}      # leaves placed open (hinge in the west, leaf into the staff way; site, change 22). The game takes the PLACED turn of a leaf as shut: an opening with 0x40 then stays switched off and the room behind it is not drawn (img 17, 12-26). So: placed open -> flag 0, placed shut -> 0x40
OPEN=[('hall-activity',HALL,ACT,0,9.6,1.95,7.4,0,ZB0,WAY),('hall-work',HALL,WORK,0,9.6,7.55,11.77,0,ZB0,WAY),('hall-race',HALL,RACE,0,9.6,12.77,14.95,0,ZB0,WAY),
 ('hall-hats',HALL,SHOP,0,18.14,1.95,4.63,0,ZB0,WAY),('hall-shoes',HALL,SHOP,0,18.14,9.27,15.2,0,ZB0,WAY),('staff door',HALL,STOCK,1,15.175,*STAFF,0,DH,WAY if 'staff door' in AJAR else DOOR),('vault',HALL,VAULT,1,15.30,HOLE[0],HOLE[1],0,HOLE[2],WAY),
 ('activity-work',ACT,WORK,1,7.475,7.75,9.15,0,2.6,WAY),('work-race',WORK,RACE,1,12.695,1.9,4.1,0,2.6,WAY),('goods door',RACE,STOCK,1,17.675,*GOODS,0,DH,DOOR),('shoes-rooms',SHOP,ROOMS,1,15.175,19.05,20.35,0,2.5,WAY),
 ('hats-costumes',SHOP,COST,0,22.975,2.1,4.25,0,2.7,WAY),('shoes-western',SHOP,WEST,0,20.45,12.25,15.1,0,3.6,WAY),('shoes-western 2',SHOP,WEST,1,12.25,20.45,22.1,0,3.6,WAY),
 ('western-cabin',WEST,CABIN,1,17.675,23.36,25.64,0,2.7,WAY)]
OPEN+=[('main door',HALL,0,1,.135,MAIN[0],MAIN[1],0,MAIN[2],WAY)]+[('window '+n[1],r,0,1,.133,a,b,*WZ,WIN) for n,a,b,r in WS]+[('window '+n[1],r,0,0,27.614,a,b,*WZ,WIN) for n,a,b,r in WE]
OPEN+=[('garage',RACE,0,0,1.20,GAR[0],GAR[1],0,GAR[2],WAY if GARAGE=='open' else DOOR),('back door',WORK,0,0,1.295,*BACK,0,DH,DOOR),('side door',WEST,0,0,26.475,*SIDE,0,DH,DOOR),('skylight',HALL,0,2,WELL[4],*WELL[:4],WIN)]
ZL=(1.10,1.16,1.2,1.5,2.2,3.10,3.42,3.75)                  # heights where paints change
def corners(o,m=.03):
    """four corners 3 cm over the edge of the hole: up, down, down, up, normal from the first room to the second"""
    n,a,b,ax,pl,u0,u1,z0,z1,fl=o
    if ax==2: x0,x1,y0,y1=u0-m,u1+m,z0-m,z1+m; return [(x0,y0,pl),(x1,y0,pl),(x1,y1,pl),(x0,y1,pl)]
    s=side(o); u=(u0-m,u1+m) if (ax==0)==(s>0) else (u1+m,u0-m); f=lambda u_,z:(pl,u_,z) if ax==0 else (u_,pl,z); return [f(u[0],z1+m),f(u[0],z0-m),f(u[1],z0-m),f(u[1],z1+m)]
def side(o):
    """+1 when the second room lies on the + side of the plane"""
    ax,pl=o[3],o[4]; 
    if ax==2: return 1
    m=(o[5]+o[6])/2; z=(o[7]+o[8])/2; n=[b for b in FREE if b[0]==o[1] and b[1+2*(1-ax)]<=m+1e-6 and b[2+2*(1-ax)]>=m-1e-6 and b[5]<=z<=b[6] and b[1+2*ax]-1e-6<=pl<=b[2+2*ax]+1e-6]
    if not n: n=[b for b in FREE if b[0]==o[1] and b[1+2*ax]-1e-6<=pl<=b[2+2*ax]+1e-6]
    b=n[-1]; return 1 if pl-b[1+2*ax]>b[2+2*ax]-pl else -1
if __name__=='__main__':
    json.dump([dict(name=o[0],rooms=[NAME.get(o[1]),NAME.get(o[2],'street')],axis='xyz'[o[3]],plane=o[4],hole=list(o[5:9]),flag=o[9],corners=corners(o)) for o in OPEN],open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'openings.json'),'w'),indent=1)
    for o in OPEN: print(o[0],NAME.get(o[1]),'->',NAME.get(o[2],'street'),'side',side(o),[tuple(round(v,2) for v in c) for c in corners(o)][:3])
