import sys, json, re
sys.path.insert(0,'/home/claude/tools')
from sections import *
pages,fonts=load('/home/claude/work/xml/core.xml')
bad_fam=('Calluna-Semibold|15','Atlantis','Pythia','UniversLT')
def keep(s):
    k=fkey(s)
    if any(f in k for f in bad_fam): return False
    if s['family'].startswith('CronosPro') and s['color']=='#333c42': return False
    return True
ls=collect(pages,164,191,keep)
CATS={'Agility':'agility','Communication':'communication','Knowledge':'knowledge','Magic':'magic','Manipulation':'manipulation','Perception':'perception','Stealth':'stealth'}
cat=None; ents=[]; cur=None
def is_head(l):
    if l['style']=='Calluna|23|#b4722b|B' and re.search(r'\(([^)]*\d[^)]*|all)\)\s*$', l['text']): return True
    if l['style']=='Calluna-Semibold|17|#b4722b|B' and re.search(r'Lore \(', l['text']): return True
    return False
for l in ls:
    if 'Charcuterie' in l['dom']['family']:
        m=re.match(r'(\w+) Skills', l['text'])
        if m and m.group(1) in CATS: cat=CATS[m.group(1)]
        cur=None; continue
    if is_head(l):
        cur=dict(head=l['text'],cat=cat,page=l['page'],lines=[]); ents.append(cur); continue
    if l['style'].startswith('Calluna|23') or l['style'].startswith('Calluna-Semibold|17'):
        # other subheading inside a skill: keep as bold paragraph
        if cur: cur['lines'].append(l)
        continue
    if cur: cur['lines'].append(l)
out=[]
for e in ents:
    h=e['head']
    m=re.match(r'^(.*?)\s*\(([^()]*)\)\s*$', h)
    name, base = m.group(1).strip(), m.group(2)
    name=re.sub(r'\s*\(all\)','',name)
    out.append(dict(name=name, base=base, category=e['cat'], page=e['page'], html=''.join(paragraphs(e['lines'], lambda l: l['dom']['family'].startswith('CronosPro')))))
json.dump(out,open('/home/claude/work/data/core_skills.json','w'),indent=1,ensure_ascii=False)
for x in out: print(x['page'],x['category'],x['name'],'|',x['base'],len(x['html']))
