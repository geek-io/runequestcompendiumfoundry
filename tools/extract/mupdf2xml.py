"""Convert a PDF to pdftohtml-style XML (pdf2xml) with PyMuPDF.
    python3 mupdf2xml.py book.pdf book.xml
"""
import sys, html
import pymupdf

ZOOM = 1.5

def clean_font(name):
    return name.split('+', 1)[1] if '+' in name else name

def main(src, dst):
    doc = pymupdf.open(src)
    fonts = {}
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<!DOCTYPE pdf2xml SYSTEM "pdf2xml.dtd">', '', '<pdf2xml producer="pymupdf" version="1">']
    for pno, page in enumerate(doc, start=1):
        W, Hh = page.rect.width * ZOOM, page.rect.height * ZOOM
        body = []
        newfonts = []
        d = page.get_text('dict', flags=pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_MEDIABOX_CLIP)
        for b in d['blocks']:
            if b.get('type') != 0:
                continue
            for ln in b['lines']:
                merged = []
                for s in ln['spans']:
                    if not s['text']:
                        continue
                    fam = clean_font(s['font'])
                    lname = fam.lower()
                    bold = bool(s['flags'] & 16) or any(k in lname for k in ('bold', 'black', 'semibold', 'heavy'))
                    ital = bool(s['flags'] & 2) or 'italic' in lname or 'oblique' in lname
                    size = int(round(s['size'] * ZOOM))
                    color = '#%06x' % s['color']
                    key = (fam, size, color)
                    if merged and merged[-1]['key'] == key and merged[-1]['b'] == bold and merged[-1]['i'] == ital \
                            and s['bbox'][0] - merged[-1]['x1'] < 3:
                        m = merged[-1]
                        m['text'] += s['text']; m['x1'] = s['bbox'][2]
                        m['y0'] = min(m['y0'], s['bbox'][1]); m['y1'] = max(m['y1'], s['bbox'][3])
                    else:
                        merged.append({'key': key, 'b': bold, 'i': ital, 'text': s['text'], 'x0': s['bbox'][0],
                                       'x1': s['bbox'][2], 'y0': s['bbox'][1], 'y1': s['bbox'][3]})
                for m in merged:
                    if m['key'] not in fonts:
                        fonts[m['key']] = len(fonts)
                        fam, size, color = m['key']
                        newfonts.append(f'\t<fontspec id="{fonts[m["key"]]}" size="{size}" family="{html.escape(fam, True)}" color="{color}"/>')
                    t = html.escape(m['text'])
                    if m['b']:
                        t = f'<b>{t}</b>'
                    if m['i']:
                        t = f'<i>{t}</i>'
                    top = int(round(m['y0'] * ZOOM)); left = int(round(m['x0'] * ZOOM))
                    w = int(round((m['x1'] - m['x0']) * ZOOM)); h = int(round((m['y1'] - m['y0']) * ZOOM))
                    body.append(f'<text top="{top}" left="{left}" width="{w}" height="{h}" font="{fonts[m["key"]]}">{t}</text>')
        out.append(f'<page number="{pno}" position="absolute" top="0" left="0" height="{int(Hh)}" width="{int(W)}">')
        out.extend(newfonts)
        out.extend(body)
        out.append('</page>')
    out.append('</pdf2xml>')
    with open(dst, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(out))
    print(dst, len(doc), 'pages', len(fonts), 'fonts')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
