"""The store's lamps in one place: new strengths, aims and a few further lamps, applied to the piece list just before the definition is written (make_effete.py calls apply(PL)).
Strengths are the game's own scale. Numbers in stock clothes shops: floor about 4 to 36, heads and spots 28 to 200, big ceiling lamps 500. Installs nothing. Off again: LIGHTS=old."""
import math
WARM=(255,218,187); NEUTRAL=(229,218,206)
# section, model (start of the name), what changes on its main light: i strength, r reach, rgb, cone (inner, outer), glow = strength of the small lights in the bell; pick(p) = only these pieces
RULES=[
 ('ACTIVITY','prop_am_light_highbay_04a',dict(i=190,r=9,glow=350)),                 # was 1500 / 11, taken over from the hall of the first store
 ('WORK','prop_am_light_pendant_barn_01b',dict(i=120,r=6,rgb=NEUTRAL,glow=56)),     # the lamp's own stock setting 02BEAEBF
 ('CABIN','prop_am_light_pendant_barn_01b',dict(i=120,r=6)),
 ('WESTERN','prop_am_light_hanging_lantern_01a',dict(i=110,r=6)),
 ('SHOES','prop_am_light_track_04_head',dict(i=75,r=5)),
 ('HATS','prop_am_light_track_04_head',dict(i=75,r=5)),
 ('COSTUMES','mint_mirror_vanity_01a',dict(i=50,r=3)),                              # both stock places of this mirror have 50 / 3, ours the model's 175 / 4
]
# further ceiling lamps (a stock model that stands in the store already): room number, x, y, height, strength, reach
SPOT='prop_am_light_ceiling_recessed_02a'
NEW=[('HALL',1,x,y,7.396,900,11,(20,48)) for y in(4.45,6.95,9.45,11.95) for x in(12.3,15.4)]                                       # under the cross beams of the high hall
NEW+=[('HATS',12,19.6,2.6,3.596,260,6,(20,60)),('HATS',12,21.4,3.4,3.596,260,6,(20,60))]
NEW+=[('CHECKOUT',12,20.8,5.6,3.596,200,6,(20,60)),('CHECKOUT',12,20.8,7.9,3.596,200,6,(20,60)),('CHECKOUT',12,24.2,8.2,3.596,200,6,(20,60))]
NEW+=[('SHOES',12,20.0,10.4,3.596,260,6,(20,60)),('SHOES',12,22.4,10.4,3.596,260,6,(20,60)),('SHOES',12,19.3,13.2,3.596,260,6,(20,60))]
FILL={(s,x,y) for s,_,x,y,*_ in NEW}
HEAD,BEAM=(0.,-.2,-.02),(0.,-.70711,-.70711)      # prop_am_light_stage_02a: its light and the way it shines, in the lamp's own frame
def rot(q,v):
    x,y,z,w=q; a=(y*v[2]-z*v[1],z*v[0]-x*v[2],x*v[1]-y*v[0]); b=(y*a[2]-z*a[1],z*a[0]-x*a[2],x*a[1]-y*a[0]); return [v[i]+2*w*a[i]+2*b[i] for i in range(3)]
def aim(p,to,**k):
    """turns the stage lamp itself round its head (a beam turned alone would hit the inside of its own housing), then the light goes with it"""
    q=p['quat']; h=[u+v for u,v in zip(p['pos'],rot(q,HEAD))]; a=rot(q,BEAM); w=[u-v for u,v in zip(to,h)]; n=math.sqrt(sum(x*x for x in w)); b=[x/n for x in w]
    r=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0],1+sum(x*y for x,y in zip(a,b))]; n=math.sqrt(sum(x*x for x in r)); X,Y,Z,W=[x/n for x in r]; x,y,z,w_=q
    q=(W*x+X*w_+Y*z-Z*y,W*y-X*z+Y*w_+Z*x,W*z+X*y-Y*x+Z*w_,W*w_-X*x-Y*y-Z*z); p['quat']=q; p['pos']=tuple(round(u-v,4) for u,v in zip(h,rot(q,HEAD))); p['light']=dict(k)
def quat(yaw): a=math.radians(yaw)/2; return (0.,0.,math.sin(a),math.cos(a))
def apply(PL):
    """changes PL (list of pieces) and returns what was done"""
    done=dict(changed=0,new=0,aimed=0)
    for p in PL:
        for s,m,w in RULES:
            if p.get('sec')==s and p['model'].startswith(m): p['light']=dict(w); done['changed']+=1
        # COSTUMES (arrangement B2-3): the two lamps before the stage onto the wolf
        if p.get('sec')=='COSTUMES' and p['model']=='prop_am_light_stage_02a' and p['pos'][0]<26.5 and abs(p['pos'][1]-4.9)<.01: aim(p,(25.11,6.40,1.55),i=170,r=6); done['aimed']+=1
        # COSTUMES, windows 5 and 6: the lamps over the masked hero and the blue suit onto their street side
        if p.get('sec')=='COSTUMES' and p['model']=='prop_am_light_stage_02a' and p['pos'][0]>27.3:
            y=p['pos'][1]; aim(p,(27.02,2.655,1.45) if y<4 else (27.02,5.90,1.2),i=180 if y<4 else 190,r=5,cone=(25,50)); done['aimed']+=1
        # COSTUMES, window 4: the lamps over and under the five figures shone past them into the room; now on chest and head, from the street side
        if p.get('sec')=='COSTUMES' and p['model']=='prop_am_light_stage_02a' and p['pos'][1]<.7 and p['pos'][0]<26.4 and not p.get('light'):
            x=p['pos'][0]; up=p['pos'][2]>1.5; aim(p,(x,.70,1.55 if up else 1.75),i=170 if up else 45,r=5,cone=(25,50)); done['aimed']+=1
    for s,room,x,y,z,i,r,cone in NEW:
        PL.append(dict(model=SPOT,pos=(x,y,z),yaw=0,quat=quat(0),list=room,sec=s,why='ceiling spot, light plan of 12-26',light=dict(i=i,r=r,cone=cone,rgb=WARM))); done['new']+=1
    for s,room,x,y,z,to,i,r in WINDOW:
        PL.append(dict(model=SPOT,pos=(x,y,z),yaw=0,quat=quat(0),list=room,sec=s,why='window spot, light plan of 12-26',light=dict(i=i,r=r,cone=(20,45),rgb=WARM,to=to))); done['new']+=1
    for s,room,x,y,z,yaw,to,i,r in FOOT:
        q=next(p for p in PL if p['model']=='prop_am_light_stage_02a' and p['why']=='footlight'); a=quat(yaw-q['yaw']); c,w=a[2],a[3]; x1,y1,z1,w1=q['quat']; q=(w*x1-c*y1,w*y1+c*x1,w*z1+c*w1,w*w1-c*z1)      # a footlight that stands, turned to this yaw
        PL.append(dict(model='prop_am_light_stage_02a',pos=(x,y,z),yaw=yaw,quat=q,list=room,sec=s,why='footlight, light plan of 12-26',light=None)); aim(PL[-1],to,i=i,r=r,cone=(25,50),rgb=WARM); done['new']+=1
    return done
# one spot between glass and figure for every window figure without a lamp of its own: section, room, place, aim, strength, reach
WINDOW=[('ACTIVITY',2,1.81,.42,4.596,(1.81,.78,1.5),420,7),('ACTIVITY',2,8.17,.42,4.596,(8.17,.83,1.5),420,7),('HATS',12,19.87,.40,3.596,(19.87,.70,1.5),260,6),('CHECKOUT',11,27.38,10.1,3.19,(27.0,10.1,1.4),110,5),('CHECKOUT',11,27.38,11.4,3.19,(27.0,11.4,1.0),110,5)]
# and one footlight, as window 4 has them: section, room, place, yaw (180 = on the south windows, -90 = on the east ones), aim, strength, reach
FOOT=[('ACTIVITY',2,2.40,.47,.07,180,(1.85,.78,1.45),130,4),('ACTIVITY',2,8.17,.45,.05,180,(8.17,.83,1.45),100,4),('HATS',12,19.60,.45,.23,180,(19.86,.70,1.5),90,4),('COSTUMES',10,27.40,2.05,.34,-90,(27.05,2.60,1.65),230,4),('COSTUMES',10,27.40,5.30,.06,-90,(27.05,5.85,1.5),130,4)]
