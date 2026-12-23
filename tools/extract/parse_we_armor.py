import sys, json, re
sys.path.insert(0,'/home/claude/tools')
from sections import *
from rows import rows
pages,fonts=load('/home/claude/work/xml/we.xml')
def hdr_table(p, first_hdr, colnames, ystop=1060):
    rs=rows([s for s in pages[p] if s['family'].startswith('CronosPro') and 9<s['size']<=15])
    res=[]; group=None; bounds=None
    for r in rs:
        t=' '.join(c['text'].strip() for c in r['cells'])
        if bounds is None:
            if r['cells'][0]['text'].strip()==first_hdr and r['cells'][0]['bold']:
                lefts=[c['left'] for c in r['cells']]
                bounds=[(colnames[i], (lefts[i]-12 if i else 0), (lefts[i+1]-12 if i+1<len(lefts) else 2000)) for i in range(len(lefts))]
            continue
        if r['top']>ystop or t.startswith('*') or t.startswith('†') or t.startswith('‡') or t.startswith('§'): break
        if r['cells'][0]['bold'] and len(r['cells'])<=2: group=r['cells'][0]['text'].strip(); continue
        d={k:'' for k,_,_ in bounds}
        for c in r['cells']:
            for k,a,b in bounds:
                if a<=c['left']<b: d[k]=(d[k]+' '+c['text'].strip()).strip(); break
        d['group']=group; d['page']=p
        res.append(d)
    return res
armor=[]
for p in [83,84]:
    armor+=hdr_table(p,'Material',['material','type','hitloc','absorbs','enc','cost','mq'])
for p in [91]:
    print([ ' || '.join(f"{c['left']}:{c['text']}" for c in r['cells']) for r in rows([s for s in pages[p] if s['family'].startswith('CronosPro') and s['size']<=15])][:6])
    armor+=[dict(x,nonhuman=True) for x in hdr_table(p,'Material',['material','type','hitloc','absorbs','enc','cost','mq'])]
for a in armor: print(a)
json.dump(armor,open('/home/claude/work/data/we_armor.json','w'),indent=1,ensure_ascii=False)
