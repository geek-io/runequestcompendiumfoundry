import re, html
import xml.etree.ElementTree as ET
from collections import Counter

def load(path):
    tree = ET.parse(path)
    root = tree.getroot()
    fonts = {}
    pages = {}
    for page in root.iter('page'):
        pn = int(page.get('number')); W = int(page.get('width'))
        spans = []
        for el in page:
            if el.tag == 'fontspec':
                fonts[el.get('id')] = dict(size=int(el.get('size')), family=el.get('family').split('+')[-1], color=el.get('color'))
            elif el.tag == 'text':
                txt = ''.join(el.itertext())
                b = el.find('.//b') is not None
                i = el.find('.//i') is not None
                f = fonts[el.get('font')]
                spans.append(dict(page=pn, top=int(el.get('top')), left=int(el.get('left')), width=int(el.get('width')), height=int(el.get('height')),
                                  font=el.get('font'), size=f['size'], family=f['family'], color=f['color'], bold=b, italic=i, text=txt, W=W))
        pages[pn] = spans
    return pages, fonts

def fkey(s):
    return f"{s['family']}|{s['size']}|{s['color']}|{'B' if s['bold'] else ''}{'I' if s['italic'] else ''}"

def column_order(spans, split=None):
    """Return spans sorted by column then top then left."""
    if not spans: return []
    W = spans[0]['W']; split = split or W/2
    def col(s): return 0 if s['left'] < split - 10 else 1
    sp = sorted(spans, key=lambda s: (col(s), s['top'], s['left']))
    out=[]; grp=[]
    for s in sp:
        if grp and col(grp[0])==col(s) and abs(s['top']-grp[0]['top'])<=4: grp.append(s)
        else:
            out += sorted(grp, key=lambda x: x['left']); grp=[s]
    out += sorted(grp, key=lambda x: x['left'])
    return out

def lines(spans, tol=4):
    """Group spans in column order into lines (same column, similar top)."""
    out = []
    for s in spans:
        if out and abs(out[-1]['top'] - s['top']) <= tol and s['left'] >= out[-1]['right'] - 8 and (s['left'] - out[-1]['right']) < 60:
            l = out[-1]; l['spans'].append(s); l['right'] = s['left'] + s['width']
        else:
            out.append(dict(top=s['top'], left=s['left'], right=s['left'] + s['width'], page=s['page'], spans=[s]))
    for l in out:
        l['text'] = re.sub(r'\s+', ' ', ''.join(x['text'] for x in l['spans'])).strip()
        # dominant style = longest span
        d = max(l['spans'], key=lambda x: len(x['text'].strip()))
        l['style'] = fkey(d); l['dom'] = d
    return out
