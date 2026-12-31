import sys; sys.path.insert(0,'@W@/a/store-desk-1/tool'); sys.dont_write_bytecode=True
from desk_ztyp import name64,joaat
if __name__=='__main__':
    for a in sys.argv[1:]: print('%016x %08x %s'%(name64(a),joaat(a),a))
