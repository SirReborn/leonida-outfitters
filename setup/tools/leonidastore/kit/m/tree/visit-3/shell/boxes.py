"""box of any model of the game, or its flags, from the stock definitions (ingame/build/rec.pkl, read only) -> cached in build/boxes.json.  python boxes.py name ..."""
import sys,os,json,struct; sys.dont_write_bytecode=True; H=os.path.dirname(os.path.abspath(__file__)); F=H+'/build/boxes.json'; _c=json.load(open(F)) if os.path.exists(F) else {}; _B=None
def lib():
    global _B
    if _B is None:
        B='@W@/m/tree/ingame/build'; o=os.getcwd(); os.chdir(B); sys.path[:0]=[B,B+'/lead']
        try: import base_make as M; _B=M
        finally: os.chdir(o)
    return _B
def box(n):
    if n not in _c:
        M=lib(); o=os.getcwd(); os.chdir(os.path.dirname(M.__file__)); s,r,w=M.findrec(n); os.chdir(o); a=s.p.ref(r)[1]; c=M.W(s.sch,M.A); _c[n]=[[round(v,4) for v in struct.unpack_from('<3f',s.d,a+c.off(m))] for m in(0xD9EF8236,0xE78AA618)]; json.dump(_c,open(F,'w'))
    return _c[n]
if __name__=='__main__':
    for n in sys.argv[1:]: print(n,box(n))
