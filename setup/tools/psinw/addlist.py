"""addlist: records json (genrecords output) -> InventoryProbe_add.txt ("<id> <template> <j|l>" per line), the list
the probe's Home key adds to the inventory of the character being played.

    python -I addlist.py <out.txt> [--who=<who.tsv>] <records.json>...

--who: (record set, id) -> j / l table (the setup's recipe has no "_" comments to read the character from).
"""
import json, sys
args = sys.argv[2:]
WHO = {}
if args and args[0].startswith('--who='):
    for l in open(args.pop(0)[6:], encoding='utf-8').read().splitlines()[1:]:
        n, k, v = l.split('\t'); WHO[n, int(k, 16)] = v
out = []
for f in args:
    for i in json.load(open(f, encoding='utf-8'))['items']:
        c = i.get('_', '')
        who = 'j' if ', jason,' in c else 'l' if ', lucia,' in c else WHO.get((f.replace('\\', '/').rsplit('/', 1)[-1][:-5], int(i['id'], 16)), '?')
        out.append(f"{int(i['id'], 16):08X} {int(i['like'], 16):08X} {who}")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
print(len(out), 'lines;', sum(l.endswith('j') for l in out), 'jason,', sum(l.endswith('l') for l in out), 'lucia')
