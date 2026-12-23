import sys, re, json; sys.path.insert(0,'/home/claude/tools')
from sections import *
pages,fonts=load('/home/claude/work/xml/core.xml')
def keep(s):
    k=fkey(s)
    if any(f in k for f in ('Calluna-Semibold|15','Atlantis','Pythia','UniversLT')): return False
    if s['family'].startswith('CronosPro') and s['color'] in ('#333c42','#ffffff'): return False
    return True
tbl=lambda l: l['dom']['family'].startswith('CronosPro')
out={}
# ---- runes (p49-52)
ls=collect(pages,49,52,keep)
ents=split_entries(ls, lambda l: l['style'].startswith('Calluna-Semibold|17'), merge_multiline=False)
runes=[]
for e in ents:
    # cut at chargen subsections
    body=[]
    for l in e['lines']:
        if l['style'].startswith(('CharcuterieBlock','Calluna|23')): break
        body.append(l)
    runes.append(dict(name=e['name'], page=e['page'], html=''.join(paragraphs(body,tbl))))
out['runes']=runes
# ---- passions (p234-238)
ls=collect(pages,234,238,keep)
ents=split_entries(ls, lambda l: l['style'].startswith('Calluna|23') or 'CharcuterieBlock' in l['style'], merge_multiline=False)
pas=[]; on=False
for e in ents:
    if e['name']=='Basic Passions': on=True; continue
    if e['name']=='Using Passions': break
    if on: pas.append(dict(name=e['name'], page=e['page'], html=''.join(paragraphs(e['lines'],tbl))))
out['passions']=pas
# ---- cults (p289-313)
ls=collect(pages,289,313,keep)
ents=split_entries(ls, lambda l: l['style'].startswith('Calluna|23'), merge_multiline=False)
cults=[]
for e in ents:
    if e['name'] in ('Cult Format','Temple Defenses') or e['name'].endswith(')'): continue
    # build html with subheadings
    html=[]; buf=[]; fields={}; cursub=None; epithet=None
    def flush():
        global buf
        if buf: html.extend(paragraphs(buf,tbl)); buf.clear()
    for l in e['lines']:
        if l['style'].startswith('Calluna-Semibold|17'):
            flush()
            if epithet is None and not html: epithet=l['text']; continue
            cursub=l['text']; html.append(f'<h3>{H.escape(l["text"])}</h3>'); continue
        if 'CharcuterieBlock' in l['style']: break
        buf.append(l)
        if cursub: fields.setdefault(cursub,[]).append(l['text'])
    flush()
    fields={k:re.sub(r'(\w)- (\w)',r'\1\2',' '.join(v)) for k,v in fields.items()}
    cults.append(dict(name=e['name'], page=e['page'], epithet=epithet, html=''.join(html), fields=fields))
out['cults']=cults
json.dump(out,open('/home/claude/work/data/core_misc.json','w'),indent=1,ensure_ascii=False)
for k,v in out.items(): print(k,[ (x['name'],len(x['html'])) for x in v])
print(json.dumps(cults[0]['fields'],indent=1)[:2500])
