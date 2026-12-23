import sys, re, json; sys.path.insert(0,'/home/claude/tools')
from sections import *
pages,fonts=load('/home/claude/work/xml/core.xml')
res={}
for p in [48,49]:
    sp=pages[p]
    for colx in (118,472):
        names=[s for s in sp if abs(s['left']-colx)<4 and s['family'].startswith('CronosPro') and s['size']==14 and ':' in s['text'] and s['top']>120]
        names.sort(key=lambda s:s['top'])
        for i,n in enumerate(names):
            top=n['top']-5; bot=names[i+1]['top']-5 if i+1<len(names) else 1100
            gl=[s for s in sp if is_rune_font(s) and top<=s['top']<bot and colx<s['left']<colx+200]
            gl.sort(key=lambda s:s['top'])
            rs=[]
            for g in gl:
                for r in runes_of(g['text'].strip()):
                    rs.append(r)
            name=n['text'].split(':')[0].strip()
            res[name]=rs
for k,v in res.items(): print(k,v)
json.dump(res,open('/home/claude/work/data/cult_runes.json','w'),indent=1)
