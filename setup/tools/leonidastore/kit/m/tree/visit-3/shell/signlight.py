"""Light of the house signs (site/lead/signs.py), all without shadow. Read by lightplan2.py. KIND as in site/lead/sign.json"""
import json,os
E,N,U=(1.,0.,0.),(0.,1.,0.),(0.,0.,1.); Y=15.065
def ring(u,a,b,i,r): return [((13.87,Y,a),E,2*u,i,r,N,.02,.02),((13.87,Y,b),E,2*u,i,r,N,.02,.02),((13.87-u,Y,(a+b)/2),U,b-a,i*(b-a)/2/u,r,N,.02,.02),((13.87+u,Y,(a+b)/2),U,b-a,i*(b-a)/2/u,r,N,.02,.02)]
# tubes: place, runs along, length, strength, reach, the light goes to this side of its cutting plane, distance, softness. A: behind the marble plate, 9 cm in from its edge, 3.5 cm before the wall; the plane lets only the wall have it
TUBES=dict(A=ring(3.065,4.475,6.665,60.0,1.6))
SPOTS=dict(C=[(13.87+u,14.757,6.80) for u in(-2.25,-.75,.75,2.25)]); PIC=30      # C: the picture lamps
WASH=dict(A=.5,B=1.,C=.5)      # the six washers of the second light plan
def kind():
    f=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','site','lead','sign.json'); return json.load(open(f))['kind'] if os.path.exists(f) else 'now'
