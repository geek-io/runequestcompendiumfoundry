import sys, json, re
sys.path.insert(0,'/home/claude/tools')
from sections import *
from rows import rows
pages,fonts=load('/home/claude/work/xml/we.xml')

def cells_to_cols(cells, bounds):
    out={k:'' for k,_,_ in bounds}
    for c in cells:
        x=c['left']
        for k,a,b in bounds:
            if a<=x<b: out[k]=(out[k]+' '+c['text']).strip(); break
    return out

MELEE=[('cat',0,240),('name',240,375),('base',375,430),('str',430,468),('dex',468,500),('damage',500,582),('hp',582,618),('enc',618,655),('length',655,700),('sr',700,750),('type',750,900)]
MISSILE=[('cat',0,240),('name',240,375),('base',375,430),('str',430,466),('dex',466,496),('damage',496,580),('hp',580,615),('enc',615,655),('range',655,697),('rate',697,750),('type',750,900)]
SHIELD=[('size',0,210),('name',210,360),('base',360,430),('str',430,500),('hp',500,565),('damage',565,640),('enc',640,700),('sr',700,750),('type',750,900)]

def table(pnums, bounds, header_word):
    res=[]; group=None
    for p in pnums:
        rs=rows([s for s in pages[p] if s['family'].startswith('CronosPro') and s['size']<=15 and s['color']!='#333c42'])
        started=False; pending_name=[]
        for i,r in enumerate(rs):
            txt=' '.join(c['text'] for c in r['cells'])
            if header_word in txt and r['cells'][0]['bold']: started=True; continue
            if not started: continue
            if r['cells'][0]['bold'] and len(r['cells'])<=2: group=r['cells'][0]['text'].strip(); continue
            if r['top']>1060: break
            # split merged category+name like 'Hammer, One-handed (1H)  Hammer, War'
            cells=[]
            for c in r['cells']:
                m=re.match(r'^(.*?\((?:1H|2H)\))\s+(\S.*)$', c['text'])
                if c['left']<bounds[1][1] and m and bounds[0][0]=='cat':
                    cells.append(dict(c,text=m.group(1))); cells.append(dict(c,text=m.group(2),left=bounds[1][1]+2))
                else: cells.append(c)
            d=cells_to_cols(cells,bounds)
            if len([v for v in d.values() if v])<=2:
                pending_name.append((r['top'], d.get('name','') or txt)); continue
            d['group']=group; d['page']=p; d['_top']=r['top']
            res.append(d)
        # attach multi-line names
        for top,frag in pending_name:
            for d in res:
                if d['page']==p and abs(d['_top']-top)<=14 and (not d['name'] or d.get('_frag')):
                    d['name']=(d['name']+' '+frag).strip() if top>d['_top'] or d.get('_frag') else (frag+' '+d['name']).strip(); d['_frag']=1; break
    for d in res:
        d['name']=re.sub(r'-\s+','-',d['name']).replace('Crescent- headed','Crescent-headed')
        d['name']=re.sub(r'\s+',' ',d['name']).strip()
        d.pop('_frag',None)
    return res

melee=table([63,65],MELEE,'Category')
missile=table([73],MISSILE,'Category')
shields=table([89],SHIELD,'Size')
for d in melee: d['kind']='melee'
for d in missile: d['kind']='missile'
for d in shields: d['kind']='shield'
# descriptions
def keep(s):
    k=fkey(s)
    if any(f in k for f in ('Calluna-Semibold|15','Atlantis','Pythia','CharcuterieBlock')): return False
    if s['family'].startswith('CronosPro'): return False
    return True
ls=collect(pages,61,92,keep)
desc=label_entries(ls)
json.dump(dict(melee=melee,missile=missile,shields=shields,desc=desc),open('/home/claude/work/data/we_weapons.json','w'),indent=1,ensure_ascii=False)
for d in melee+missile+shields: print(d['kind'],'|',d.get('cat') or d.get('size'),'|',d['name'],'|',d['base'],d['str'],d.get('dex'),d['damage'],d['hp'],d['enc'],d.get('length') or d.get('range'),d.get('sr') or d.get('rate'),d['type'])
print(len(desc)); print([ (x['label'],x['page']) for x in desc])
