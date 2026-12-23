"""Inspection helpers for a converted book.
  python3 inspect.py dump  <book> <a> <b>      # column-ordered lines with font tags
  python3 inspect.py fonts <book> <a> <b>      # font usage by character count
  python3 inspect.py find  <book> <text>       # where a string occurs
  python3 inspect.py outline <book>            # PDF bookmarks
  python3 inspect.py heads <book> <a> <b> [minsize]  # likely headings (large / coloured fonts)
"""
import sys, re
from collections import Counter
from pdfxml import *
XML = '/exd/rqg-xml'
cmd, book = sys.argv[1], sys.argv[2]
if cmd == 'outline':
    import pymupdf
    for lvl, title, page in pymupdf.open(f'/exd/rqg-pdfs/{book}.pdf').get_toc():
        if lvl <= 2: print('  ' * (lvl - 1) + f'{title} [{page}]')
    sys.exit()
pages, fonts = load(f'{XML}/{book}.xml')
if cmd == 'dump':
    for p in range(int(sys.argv[3]), int(sys.argv[4]) + 1):
        print(f'======== PAGE {p}')
        for l in lines(column_order(pages.get(p, []))):
            st = ' '.join(sorted(set(fkey(s).split('|')[0][:10] + str(s['size']) + fkey(s).split('|')[3] for s in l['spans'])))
            print(f"{l['top']:4d} {l['left']:3d} [{st}] {l['text']}")
elif cmd == 'fonts':
    c = Counter(); ex = {}
    for p in range(int(sys.argv[3]), int(sys.argv[4]) + 1):
        for s in pages.get(p, []):
            k = fkey(s); c[k] += len(s['text'])
            if len(ex.setdefault(k, [])) < 4: ex[k].append(s['text'][:40])
    for k, v in c.most_common(40): print(v, k, ex[k])
elif cmd == 'find':
    for p, sp in pages.items():
        for s in sp:
            if sys.argv[3] in s['text']: print(p, s['top'], s['left'], fkey(s), s['text'][:70])
elif cmd == 'heads':
    mn = int(sys.argv[5]) if len(sys.argv) > 5 else 17
    for p in range(int(sys.argv[3]), int(sys.argv[4]) + 1):
        for l in lines(column_order(pages.get(p, []))):
            if l['dom']['size'] >= mn and len(l['text']) > 1:
                print(p, l['style'][:40].ljust(40), l['text'][:70])
