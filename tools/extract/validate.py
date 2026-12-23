import json, os, glob, sys
from collections import Counter, defaultdict
import jsonschema
S='/home/claude/rqg-src/src/data-model/json-schemas/generated'
schemas={}
for f in glob.glob(S+'/item/*.json'): schemas[os.path.basename(f).split('.')[0]]=json.load(open(f))
schemas['character']=json.load(open(S+'/actor/character.schema.json'))
errs=Counter(); ex=defaultdict(list); n=0
def check(doc, where):
    global n
    t=doc['type']; sch=schemas.get(t)
    if not sch: errs[f'no schema {t}']+=1; return
    v=jsonschema.Draft202012Validator(sch)
    n+=1
    for e in v.iter_errors(doc['system']):
        if e.validator=='required': continue
        k=f"{t}: {'/'.join(str(p) for p in e.absolute_path)[:60]} :: {e.message[:120]}"
        errs[k]+=1
        if len(ex[k])<3: ex[k].append(doc['name'])
for f in glob.glob(sys.argv[1]+'/packs/_source/*.json'):
    if f.endswith('summary.json'): continue
    for d in json.load(open(f)):
        if 'type' not in d or not d['_key'].startswith(('!items','!actors')): continue
        check(d,f)
        for it in d.get('items',[]): check(it,f)
print('checked',n)
for k,v in errs.most_common(60): print(v,k,ex[k])
