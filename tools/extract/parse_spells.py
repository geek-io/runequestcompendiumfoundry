import sys, json, re
sys.path.insert(0,'/home/claude/tools')
from sections import *

def parse_spell_block(e, stat_pred, table_pred):
    runes=[]; stats=[]; body=[]
    for l in e['lines']:
        if all(is_rune_font(s) or not s['text'].strip() for s in l['spans']) and not body and len(stats)==0:
            runes += runes_of(''.join(s['text'] for s in l['spans'])); continue
        if stat_pred(l) and not body and len(stats)<3:
            stats.append(l['text']); continue
        body.append(l)
    return runes, stats, paragraphs(body, table_pred)

def interpret_stats(stats):
    j=[]
    for s in stats:
        if j and j[-1].count('(')>j[-1].count(')'): j[-1]+=' '+s
        else: j.append(s)
    stats=j
    pts=None; variable=False; traits=[]
    for s in stats:
        s=re.sub(r'^l ', '1 ', s)
        m2=re.match(r'^(\d+) or (\d+) Points?', s)
        if m2: pts=int(m2.group(1)); variable=True; continue
        m=re.match(r'^(Variable|\d+)(?:[–-](\d+))?\s+Points?', s, re.I)
        if m:
            if m.group(1).lower()=='variable': variable=True; pts=1
            else: pts=int(m.group(1)); variable = 'variable' in s.lower() or bool(m.group(2))
            rest=s[m.end():].strip(' ,')
            if rest: traits += [t.strip() for t in rest.split(',') if t.strip()]
        elif re.match(r'^Variable', s, re.I):
            variable=True; pts=1
        else:
            traits += [t.strip() for t in re.split(r',(?![^()]*\))', s) if t.strip()]
    return pts, variable, traits

if __name__=='__main__':
    book, xmlf, a, b, head_key, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6]
    pages,fonts=load(xmlf)
    bad_fam=('Calluna-Semibold','Atlantis','Pythia','CharcuterieBlock')
    def keep(s):
        if any(f in s['family'] for f in bad_fam): return False
        if s['family'].startswith('CronosPro') and s['color']=='#333c42': return False
        if s['family'].startswith('Calluna-Black'): return False
        return True
    heads=head_key.split(';')
    ls=collect(pages,a,b,keep)
    ents=split_entries(ls, lambda l: l['style'] in heads)
    stat_pred=lambda l: l['dom']['bold'] and l['dom']['family'].startswith('AGaramond') and len(l['text'])<90
    table_pred=lambda l: l['dom']['family'].startswith('CronosPro')
    res=[]
    for e in ents:
        runes,stats,paras=parse_spell_block(e, stat_pred, table_pred)
        pts,var,traits=interpret_stats(stats)
        res.append(dict(book=book,name=e['name'],page=e['page'],runes=list(dict.fromkeys(e.get('hrunes',[])+runes)),stats=stats,points=pts,variable=var,traits=traits,html=''.join(paras)))
    json.dump(res,open(out,'w'),indent=1,ensure_ascii=False)
    print(len(res))
