import sys; sys.dont_write_bytecode=True; sys.path.insert(0,'@W@/a/store-team-1/kit')
import csv,fetch
NMN={r['name']:r for r in csv.DictReader(open(fetch.H+'/sign_models.tsv',encoding='utf-8'),delimiter='\t',quoting=csv.QUOTE_NONE)}
ix=fetch.index()
def key(n): return NMN[n]['key64'][2:].lower().zfill(16)
def kind(n): return ''.join(sorted({p[-4:] for p in ix.get(key(n),[])}))
if __name__=='__main__':
    ns=[n for f in sys.argv[1:] for n in open(f).read().split()]
    print('NONAME',[n for n in ns if n not in NMN]); ns=[n for n in ns if n in NMN]
    k={key(n):n for n in ns}; m=fetch.fetch(list(k)); print('MISS',[k[x] for x in m])
    print('ZFT',[n+kind(n) for n in ns if '.zdr' not in kind(n)])
