import sys, re, json; sys.path.insert(0,'/home/claude/tools')
from sections import *
from rows import rows
pages,fonts=load('/home/claude/work/xml/core.xml')
A,B=84,99
def keep(s): return not any(f in s['family'] for f in ('Calluna-Semibold','Atlantis','Pythia','UniversLT'))
ls=collect(pages,A,B,keep)
LABELS=['Hit Points','Move','DEX SR','SIZ SR','Base SR','Runes','Rune Points','Rune Spells','Spirit Magic','Magic Points','Passions','Reputation','Damage Bonus','Spirit Combat Damage','Healing Rate','Armor','Skills','Languages','Magic Items','Treasures','Ransom','Combat','Sorcery','Sorcery Spells','Spells','Shamanic Abilities','Fetch','Allied Spirit','Notes','Special','Equipment','Magic Point Storage','Abilities','Senses','Spirit Spells','Known Spells','Rune Magic','Skill','Weapons','Attributes','Free INT']
def table_after(title_line):
    p=title_line['page']; col=title_line['col']; W=title_line['spans'][0]['W']
    sp=[s for s in pages[p] if s['family'].startswith('CronosPro') and s['size']<=15 and s['color']!='#333c42' and s['top']>title_line['top']+5 and ((s['left']<W/2-10)==(col==0))]
    # stop at next title in same col
    titles=[s for s in pages[p] if s['family'].startswith(('CronosPro','Calluna')) and (s['color']=='#333c42' or s['family'].startswith('Calluna')) and s['top']>title_line['top']+5 and ((s['left']<W/2-10)==(col==0)) and s['size']>=15]
    stop=min([t['top'] for t in titles], default=2000)
    sp=[s for s in sp if s['top']<stop]
    rs=rows(sp, tol=8)
    out=[]
    for r in rs:
        cells=[c['text'].strip() for c in r['cells'] if c['text'].strip()]
        if r['cells'][0]['color']=='#ffffff': continue
        out.append(cells)
    return out
blocks=[]; cur=None; intro=None; intro_lines=[]
for i,l in enumerate(ls):
    st=l['style']
    if 'CharcuterieBlock' in st and l['page']>=85:
        intro=dict(title=l['text'], lines=[]); cur=None; continue
    if st.startswith('Calluna|23'):
        nxt=' '.join(x['text'] for x in ls[i+1:i+8] if not x['style'].startswith('Calluna|23'))
        if re.search(r'\bSTR \d', nxt):
            cur=dict(name=l['text'], page=l['page'], text=[], attacks=[], hitlocs=[], intro=intro, desc=[]); blocks.append(cur)
            if intro: intro['used']=True
            intro=None
            continue
        else:
            cur=None
    if cur is None:
        if intro is not None: intro['lines'].append(l)
        continue
    if st.startswith('CronosPro|15|#333c42|B'):
        if l['text'].endswith('Attacks'): cur['attacks']=table_after(l)
        elif 'Hit Locations' in l['text']: cur['hitlocs']=table_after(l)
        continue
    if l['dom']['family'].startswith('CronosPro'): continue
    cur['text'].append(l)
titles={l['text']:l for l in ls if l['style'].startswith('CronosPro|15|#333c42|B')}
res=[]
for b in blocks:
    first=b['name'].split('’')[0].split(',')[0]
    if not b['attacks'] and f'{first} Attacks' in titles: b['attacks']=table_after(titles[f'{first} Attacks'])
    if not b['hitlocs'] and f'{first} Hit Locations' in titles: b['hitlocs']=table_after(titles[f'{first} Hit Locations'])
    txt=' '.join(l['text'] for l in b['text'])
    txt=re.sub(r'(\w)- (\w)', r'\1\2', txt); txt=re.sub(r'\s+',' ',txt)
    chars=dict(re.findall(r'\b(STR|CON|SIZ|INT|DEX|POW|CHA)\s+(\d+)', txt))
    pat='|'.join(re.escape(x) for x in sorted(LABELS,key=len,reverse=True))
    fields={}
    for m in re.finditer(rf'(?:^|(?<=[\s.\d%)]))({pat}):\s*(.*?)(?=\s(?:{pat}):|$)', txt):
        fields.setdefault(m.group(1), m.group(2).strip())
    # description: non-field prose lines before the stats? use lines with regular font not starting with a label
    prose=[l for l in b['text'] if not re.match(r'^(STR|CHA|DEX SR|:)', l['text'])]
    intro_html=''
    if b['intro']:
        intro_html=''.join(paragraphs(b['intro']['lines'], lambda l: False))
    res.append(dict(name=b['name'], page=b['page'], chars=chars, fields=fields, attacks=b['attacks'], hitlocs=b['hitlocs'], intro_title=(b['intro'] or {}).get('title'), intro_html=intro_html, raw=txt))
json.dump(res,open('/home/claude/work/data/core_npcs.json','w'),indent=1,ensure_ascii=False)
for r in res:
    print('=====',r['name'],r['page'],r['chars'], r['intro_title'])
    for k,v in r['fields'].items(): print('   ',k,':',v[:110])
    print('   ATT',r['attacks']); print('   HL',r['hitlocs'])
