from pdfxml import *
def rows(spans, tol=5):
    sp=sorted(spans,key=lambda s:(s['top'],s['left']))
    out=[]
    for s in sp:
        if out and abs(out[-1]['top']-s['top'])<=tol: out[-1]['cells'].append(s)
        else: out.append(dict(top=s['top'],cells=[s]))
    for r in out: r['cells'].sort(key=lambda s:s['left'])
    return out
