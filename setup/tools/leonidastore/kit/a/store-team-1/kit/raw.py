"""python raw.py names.. : decoded entry bytes -> raw/<name>.bin"""
import sys,subprocess,os; sys.dont_write_bytecode=True
import getc
def raw(n):
    f=getc.fetch.H+'/raw/'+n+'.bin'
    if not os.path.exists(f) or not os.path.getsize(f):
        p=getc.fetch.index()[getc.key(n)][0]; r=subprocess.run([getc.fetch.V,'cat',getc.fetch.G+p],capture_output=True,creationflags=getc.fetch.PRIO); open(f+'.%d'%os.getpid(),'wb').write(r.stdout); os.replace(f+'.%d'%os.getpid(),f)
        if r.stderr: print(r.stderr[:200])
    return open(f,'rb').read()
if __name__=='__main__':
    for n in sys.argv[1:]: print(n,len(raw(n)))
