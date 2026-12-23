import sys, json, re
sys.path.insert(0,'/home/claude/tools')
from sections import *
pages,fonts=load('/home/claude/work/xml/we.xml')
def keep(s):
    k=fkey(s)
    if any(f in k for f in ('Calluna-Semibold|15','Atlantis','Pythia')): return False
    if s['family'].startswith('CronosPro') and s['color']=='#333c42': return False
    return True
def run(a,b):
    ls=collect(pages,a,b,keep)
    out=[]; sec=None; sub=None; cur=None
    for l in ls:
        st=l['style']
        if 'CharcuterieBlock' in st: sec=l['text']; sub=None; cur=None; continue
        if st.startswith('Calluna|23') or st.startswith('Calluna|17') or st.startswith('Calluna-Semibold|17'): sub=l['text']; cur=None; continue
        if l['dom']['family'].startswith('CronosPro'): continue
        sp=[s for s in l['spans'] if s['text'].strip()]
        lab=''; i=0
        while i<len(sp) and sp[i]['bold'] and not sp[i]['italic']: lab+=sp[i]['text']; i+=1
        if lab and ':' in lab and len(lab)<70:
            name,_,rb=lab.partition(':')
            cur=dict(name=re.sub(r'\s+',' ',name).strip(),sec=sec,sub=sub,page=l['page'],text=(rb+''.join(s['text'] for s in sp[i:])).strip()); out.append(cur); continue
        if cur is not None and not (l['dom']['bold'] and not l['dom']['italic']): cur['text']+=' '+l['text']
        elif cur is not None: cur=None
    for e in out:
        t=re.sub(r'\s+',' ',e['text']).strip(); t=re.sub(r'(\w)- (\w)', r'\1\2', t); e['text']=t
        m=re.search(r'Price:\s*([^.]*?(?:L|C|B|W|Lunars?|clacks|guilders|bolgs)\b[^.]*)\.?', t)
        e['price_text']=m.group(1).strip() if m else ''
        m=re.search(r'ENC:\s*([\d./()]+)', t); e['enc_text']=m.group(1) if m else ''
    return out
if __name__=='__main__':
    a,b=int(sys.argv[1]),int(sys.argv[2])
    out=run(a,b)
    json.dump(out,open(sys.argv[3],'w'),indent=1,ensure_ascii=False)
    for e in out: print(e['page'],'|',e['sec'],'|',e['sub'],'|',e['name'],'|',e['price_text'],'|',e['enc_text'],'|',e['text'][:60])
