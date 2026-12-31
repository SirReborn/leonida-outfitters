"""The picture of our name (256 x 256, ws_effete_pic_sign). Top: a white spot (0..128, 0..64), board green under it, brass on the right (one spot each: near sign, sides of the far boards, old white parts of the far model).
Bottom, rows 150 to 235: the south board seen straight on, drawn from the triangles of the near sign, so near and far show the same letters.
In the brass, points 136..248 x 4..70: the sunrise window over the main door as the far model shows it; points 0..30 x 132..149: its black metal (city/sunrise.py)."""
import numpy as np
from PIL import Image,ImageDraw
Y=(150,235); K=8
def draw(tri,green,brass):
    """tri = [(finish, 3 corners)] of the SOUTH sign in the building's frame; green, brass = 0..255"""
    A=np.array([p for _,p in tri],float); m=[f for f,_ in tri]; b=np.array([f=='signgreen' for f in m]); lo,hi=A[b].reshape(-1,3).min(0),A[b].reshape(-1,3).max(0); W,H=256*K,(Y[1]-Y[0])*K; im=Image.new('RGB',(W,H),green); d=ImageDraw.Draw(im)
    for i in np.argsort(-A[...,1].min(1),kind='stable'):
        q=A[i]; n=np.cross(q[1]-q[0],q[2]-q[0])
        if m[i]!='signbrass' or abs(n[1])<1e-9: continue
        d.polygon([((p[0]-lo[0])/(hi[0]-lo[0])*W,(hi[2]-p[2])/(hi[2]-lo[2])*H) for p in q],fill=brass)
    o=Image.new('RGB',(256,256),green); o.paste(brass,(128,0,256,128)); o.paste((255,255,255),(0,0,128,64)); lin=np.asarray(im,float)/255; lin=(lin**2.2).reshape(Y[1]-Y[0],K,256,K,3).mean((1,3))**(1/2.2); o.paste(Image.fromarray(np.rint(lin*255).astype('u1')),(0,Y[0])); import sunrise; return sunrise.farpic(o,brass,(27,27,29))
