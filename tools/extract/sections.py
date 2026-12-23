import sys, re, html as H
from pdfxml import *

RUNES = {'7':'Darkness','o':'Darkness','w':'Water','e':'Earth','.':'Fire/Sky','g':'Air','/':'Moon','s':'Movement','c':'Stasis','l':'Harmony',
 'j':'Disorder','y':'Truth','i':'Illusion','x':'Fertility','t':'Death','b':'Spirit','p':'Plant','B':'Beast',',':'Man','?':'Chaos',
 'A':'Dragonewt','a':'Law','W':'Mastery','R':'Magic','S':'Infinity'}

def is_rune_font(s): return 'RuneIcons' in s['family'] or 'GloranthaCor' in s['family'] or ('Glorantha' in s['family'] and 'Rune' in s['family'])

def runes_of(text):
    out=[]
    for ch in text:
        if ch in RUNES and RUNES[ch] not in out: out.append(RUNES[ch])
    return out

def inline_html(spans):
    """Render spans of a line as html with b/i, rune glyphs as [Rune]."""
    out=[]
    for s in spans:
        t = s['text']
        if is_rune_font(s):
            rs = runes_of(t)
            if rs: out.append(' '+' '.join(f'<span class="rqg-rune" data-rune="{r}">({r})</span>' for r in rs)+' ')
            continue
        e = H.escape(t)
        if s['bold'] and s['italic']: e=f'<strong><em>{e}</em></strong>'
        elif s['bold']: e=f'<strong>{e}</strong>'
        elif s['italic']: e=f'<em>{e}</em>'
        out.append(e)
    h=''.join(out)
    h=re.sub(r'</strong><strong>','',h); h=re.sub(r'</em><em>','',h)
    return re.sub(r'\s+',' ',h).strip()

def collect(pages, a, b, keep, split=None):
    """Lines in reading order across pages a..b where keep(span) is True for at least the dominant span."""
    out=[]
    for p in range(a,b+1):
        sp=[s for s in pages.get(p,[]) if keep(s)]
        for l in lines(column_order(sp, split)):
            l['col'] = 0 if l['left'] < (split or l['spans'][0]['W']/2)-10 else 1
            out.append(l)
    return out

def split_entries(ls, is_heading, merge_multiline=True):
    entries=[]; cur=None
    for i,l in enumerate(ls):
        if is_heading(l):
            if cur and merge_multiline and not cur['lines'] and l['page']==cur['page'] and abs(l['top']-cur['_lasttop'])<40:
                cur['name'] += ' '+l['text']; cur['_lasttop']=l['top']; continue
            nm=re.sub(r'\s+',' ',''.join(x['text'] for x in l['spans'] if not is_rune_font(x))).strip()
            hr=runes_of(''.join(x['text'] for x in l['spans'] if is_rune_font(x)))
            cur=dict(name=nm, page=l['page'], lines=[], _lasttop=l['top'], hrunes=hr, top=l['top'], col=l['col']); entries.append(cur)
        elif cur is not None:
            cur['lines'].append(l)
    for e in entries: e['name']=re.sub(r'\s+',' ',e['name']).strip()
    return entries

def paragraphs(ls, table_pred=lambda l: False):
    """Turn body lines into HTML paragraphs. New paragraph on indent or vertical gap."""
    out=[]; buf=[]; prev=None; tbl=[]
    def flush():
        nonlocal buf
        if buf:
            txt=' '.join(buf); txt=re.sub(r'(\w)- (\w)', r'\1\2', txt)
            txt=re.sub(r'\s+',' ',txt).strip()
            if txt: out.append(f'<p>{txt}</p>')
        buf=[]
    def flush_tbl():
        nonlocal tbl
        if tbl:
            rows=[]
            for row in tbl:
                rows.append('<tr>'+''.join(f'<td>{H.escape(c)}</td>' for c in row)+'</tr>')
            out.append('<table class="rqg-table">'+''.join(rows)+'</table>'); tbl=[]
    base={}
    for l in ls:
        key=(l['page'],l['col']); base[key]=min(base.get(key,9999), l['left'])
    for l in ls:
        if table_pred(l):
            flush()
            cells=[re.sub(r'\s+',' ',s['text']).strip() for s in l['spans'] if s['text'].strip()]
            if tbl and prev is not None and abs(prev['top']-l['top'])<=4 and prev['page']==l['page']:
                tbl[-1].extend(cells)
            else: tbl.append(cells)
            prev=l; continue
        flush_tbl()
        h=inline_html(l['spans'])
        newp=False
        if prev is None: newp=True
        else:
            bl=base[(l['page'],l['col'])]
            if l['left']-bl > 12 and l['spans'][0]['text'].strip(): newp=True
            if prev['page']==l['page'] and prev['col']==l['col'] and l['top']-prev['top']>28: newp=True
            if all(x['bold'] for x in l['spans'] if x['text'].strip()) and len(l['text'])<60 and (not prev['dom']['bold']): newp=True
        if newp: flush()
        if buf and buf[-1].endswith('-') and not buf[-1].endswith(' -'):
            buf[-1]=buf[-1][:-1]+'\x00'
        buf.append(h); prev=l
    flush(); flush_tbl()
    return [p.replace('\x00 ','').replace('\x00','') for p in out]

def label_entries(ls, label_pred=None):
    """Entries that start with a bold 'Label:' at line start."""
    ents=[]; cur=None
    for l in ls:
        sp=[s for s in l['spans'] if s['text'].strip()]
        first=sp[0] if sp else None
        if first is not None and first['bold'] and not first['italic']:
            lab=''; i=0
            while i<len(sp) and sp[i]['bold'] and not sp[i]['italic']:
                lab+=sp[i]['text']; i+=1
            if ':' in lab and (label_pred is None or label_pred(lab)):
                name, _, rest_b = lab.partition(':')
                rest=''.join(s['text'] for s in sp[i:])
                cur=dict(label=re.sub(r'\s+',' ',name).strip(), page=l['page'], text=(rest_b+rest).strip(), lines=[])
                ents.append(cur); continue
        if cur is not None:
            cur['text'] += ' ' + l['text']
    for e in ents:
        t=re.sub(r'\s+',' ',e['text']).strip()
        t=re.sub(r'(\w)- (\w)', r'\1\2', t)
        e['text']=t
    return ents
