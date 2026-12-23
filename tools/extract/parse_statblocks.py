"""Generic RuneQuest stat-block extractor.

    python3 parse_statblocks.py <book> <first_page> <last_page> <out.json>

A stat block starts at a characteristics line (``STR 3D6+6 16–17`` or ``STR 16 CON 12 …``).
Its name is the nearest non-italic heading before it (an italic heading is kept as the Latin name).
"Label: value" fields are collected, and Attack / Hit Location tables are attached to the nearest block.
"""
import sys, re, json
from sections import *
from rows import rows

XML = '/exd/rqg-xml'
book, A, B, OUT = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
pages, fonts = load(f'{XML}/{book}.xml')

def is_sidebar_title(s):
    return s['family'].startswith('CronosPro') and s['bold'] and s['color'] != '#ffffff' and s['size'] >= 15

def keep(s):
    f = s['family']
    if 'Calluna-Semibold' in f and s['size'] <= 15:
        return False
    if f.startswith('Atlantis-Regular'):
        return False
    return True

ls = collect(pages, A, B, keep)

HEAD_MIN = 17
def is_heading(l):
    d = l['dom']
    t = l['text']
    if len(t) < 2 or len(t) > 70:
        return False
    if d['family'].startswith('AGaramond') and not d['italic']:
        return False
    if d['family'].startswith('CronosPro') and d['color'] in ('#333c42', '#ffffff'):
        return False
    return d['size'] >= HEAD_MIN and not re.match(r'^\d', t)

CHAR_RE = re.compile(r'^(STR|CON|SIZ|INT|POW|DEX|CHA)\b')
LABELS = ['Hit Points', 'Move', 'Magic Points', 'Base SR', 'DEX SR', 'SIZ SR', 'Armor', 'Skills', 'Languages', 'Runes', 'Rune Points',
          'Rune Spells', 'Rune Magic', 'Spirit Magic', 'Sorcery', 'Sorcery Spells', 'Passions', 'Reputation', 'Damage Bonus', 'Spirit Combat Damage',
          'Healing Rate', 'Magic Items', 'Treasures', 'Treasure', 'Ransom', 'Combat', 'Special', 'Special Abilities', 'Abilities', 'Equipment', 'Notes',
          'Magic', 'Spells', 'Attacks', 'Weapons', 'Shamanic Abilities', 'Fetch', 'Allied Spirit', 'Cult', 'Cults', 'Religion', 'Sense', 'Senses',
          'Poison', 'Venom', 'Breath', 'Chaotic Features', 'Chaotic Feature', 'Typical Armor', 'Typical Weapons', 'Free INT', 'Followers', 'Skill']
LAB_RE = '|'.join(re.escape(x) for x in sorted(LABELS, key=len, reverse=True))

blocks = []
heading = None; heading_idx = -1; heading_hist = []
i = 0
while i < len(ls):
    l = ls[i]
    if is_heading(l):
        heading = l; heading_idx = i; heading_hist.append((i, l))
    if CHAR_RE.match(l['text']) and re.search(r'\b(STR|CON|SIZ)\b\s*\d', l['text'] + ' ' + (ls[i + 1]['text'] if i + 1 < len(ls) else '')):
        j = i
        body = []
        seen_chars = set()
        while j < len(ls):
            lj = ls[j]
            if j > i and is_heading(lj):
                break
            m = CHAR_RE.match(lj['text'])
            if m and j > i and m.group(1) in seen_chars and len(seen_chars) >= 3:
                break
            for c in re.findall(r'\b(STR|CON|SIZ|INT|POW|DEX|CHA)\b', lj['text']):
                seen_chars.add(c)
            if is_sidebar_title(lj['dom']) or lj['dom']['family'].startswith('CronosPro'):
                j += 1
                continue
            body.append(lj)
            j += 1
        hs = [h[1] for h in heading_hist if h[0] <= heading_idx][-4:]
        latin = next((h['text'] for h in reversed(hs) if h['dom']['italic']), '')
        named = [h for h in hs if not h['dom']['italic']]
        name = named[-1]['text'] if named else (heading['text'] if heading else '?')
        ctx = [h['text'] for h in hs]
        blocks.append(dict(name=name, latin=latin, ctx=ctx, page=l['page'], idx=i, end=j, lines=body))
        i = j
        continue
    i += 1

def table_from_header(p, hdr):
    """Rows of a table whose header row starts at span hdr (page p)."""
    x0 = hdr['left'] - 15
    sp = [s for s in pages[p] if s['family'].startswith('CronosPro') and s['size'] <= 15 and s['top'] > hdr['top'] + 5
          and x0 <= s['left'] < x0 + 400]
    out = []; last = hdr['top']
    for r in rows(sp, tol=6):
        if r['top'] - last > 45:
            break
        cells = [c['text'].strip() for c in r['cells'] if c['text'].strip()]
        if not cells:
            continue
        if cells[0].startswith(('*', '†', '‡', 'Note')) or (r['cells'][0]['bold'] and r['cells'][0]['size'] >= 15):
            break
        if r['cells'][0]['bold'] and cells[0] in ('Weapon', 'Location'):
            break
        out.append(cells); last = r['top']
    return out

tables = []
for p in range(A, B + 1):
    for s in pages.get(p, []):
        t = s['text'].strip()
        if not (s['family'].startswith('CronosPro') and s['bold']):
            continue
        if t.startswith('Location') or t.startswith('Weapon'):
            kind = 'hitlocs' if t.startswith('Location') else 'attacks'
            title = ''
            for s2 in pages[p]:
                if s2['family'].startswith('CronosPro') and s2['bold'] and s2['size'] >= 15 and 0 < s['top'] - s2['top'] < 45 \
                        and abs(s2['left'] - s['left']) < 40 and not s2['text'].strip().startswith(('Location', 'Weapon')):
                    title = s2['text'].strip()
            cand = [(idx, l) for idx, l in enumerate(ls) if l['page'] == p and abs(l['left'] - s['left']) < 80 and l['top'] <= s['top'] + 2]
            idx = cand[-1][0] if cand else min((i2 for i2, l in enumerate(ls) if l['page'] == p), default=0)
            r = table_from_header(p, s)
            if r:
                tables.append(dict(idx=idx, page=p, kind=kind, title=title, rows=r))

def norm(s):
    return re.sub(r'[^a-z]', '', s.lower())

def similar(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    n = min(len(a), len(b), 6)
    return a[:n] == b[:n] or a in b or b in a

def title_stem(t):
    return re.sub(r'\s*(Attacks|Hit Locations?|Weapons|Characteristics)\s*$', '', t).strip()

hl_tables = [t for t in tables if t['kind'] == 'hitlocs']
for t in tables:
    if t['kind'] != 'attacks':
        continue
    near = [h for h in hl_tables if h['page'] == t['page']]
    if near:
        h = min(near, key=lambda h: abs(h['idx'] - t['idx']))
        if abs(h['idx'] - t['idx']) < 60:
            t['pair'] = h

def name_match(t, b):
    stem = title_stem(t['title'])
    if not stem:
        return 0
    if similar(stem, b['name']) or any(similar(w, b['name']) for w in stem.split()[-1:]) or (b.get('latin') and similar(stem, b['latin'])):
        return 2
    if any(similar(stem, c) for c in b['ctx']):
        return 1
    return 0

def assign(t, need_free):
    best = None; bestscore = None
    for b in blocks:
        if abs(b['page'] - t['page']) > 2:
            continue
        if need_free and b.get(t['kind']):
            continue
        dist = (t['idx'] - b['idx']) if t['idx'] >= b['idx'] else (b['idx'] - t['idx']) * 3
        score = dist - 100000 * name_match(t, b) + (500000 if b.get(t['kind']) else 0)
        if bestscore is None or score < bestscore:
            best, bestscore = b, score
    return best

def put(t, b):
    t['block'] = b
    b[t['kind']] = t['rows']
    if t['title']:
        b.setdefault('titles', []).append(t['title'])
    b.setdefault('tables', []).append(t['title'])

hls = [t for t in tables if t['kind'] == 'hitlocs']
for t in hls:
    cands = [b for b in blocks if abs(b['page'] - t['page']) <= 2 and name_match(t, b) == 2 and not b.get('hitlocs')]
    if cands:
        put(t, min(cands, key=lambda b: abs(b['idx'] - t['idx'])))
for t in hls:
    if 'block' not in t:
        b = assign(t, True)
        if b is not None:
            put(t, b)
for t in tables:
    if t['kind'] != 'attacks':
        continue
    pb = t['pair'].get('block') if t.get('pair') else None
    b = pb if pb is not None and not pb.get('attacks') else assign(t, True)
    if b is not None:
        put(t, b)

for b in blocks:
    for k in ('hitlocs', 'attacks'):
        if not b.get(k):
            sib = [o for o in blocks if o is not b and o['name'] == b['name'] and o.get(k) and abs(o['page'] - b['page']) <= 2]
            if sib:
                b[k] = sib[0][k]

res = []
for b in blocks:
    txt = ' '.join(l['text'] for l in b['lines'])
    txt = re.sub(r'(\w)- (\w)', r'\1\2', txt); txt = re.sub(r'\s+', ' ', txt)
    chars = {}
    for m in re.finditer(r'\b(STR|CON|SIZ|INT|POW|DEX|CHA)\b\s+((?:\d+D\d+(?:[+–-]\d+(?:D\d+)?)*|\d+)(?:\s*(?:\+|×|x)\s*\d+(?:D\d+)?)*)(?:\s+(\d+(?:[–-]\d+)?))?', txt):
        k = m.group(1)
        if k in chars:
            continue
        formula = m.group(2).replace('–', '-')
        avg = m.group(3)
        chars[k] = {'formula': formula if 'D' in formula else None,
                    'value': int(avg.replace('–', '-').split('-')[0]) if avg else (int(formula) if formula.isdigit() else None)}
    fields = {}
    for m in re.finditer(rf'(?:^|(?<=[\s.\d%)]))({LAB_RE}):\s*(.*?)(?=\s(?:{LAB_RE}):|$)', txt):
        fields.setdefault(m.group(1), m.group(2).strip())
    stem = next((title_stem(x) for x in b.get('titles', []) if 'Hit Location' in x), '')
    res.append(dict(name=b['name'], variant=stem, latin=b.get('latin', ''), ctx=b['ctx'], page=b['page'], chars=chars, fields=fields,
                    attacks=b.get('attacks', []), hitlocs=b.get('hitlocs', []), tables=b.get('tables', []), raw=txt[:3000]))
json.dump(res, open(OUT, 'w'), indent=1, ensure_ascii=False)
print(len(res), 'blocks;', sum(1 for r in res if r['hitlocs']), 'with hit locations;', sum(1 for r in res if r['attacks']), 'with attacks;', len(tables), 'tables')
