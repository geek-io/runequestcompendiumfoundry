"""Content for the rqg Adventurer Creation Wizard.

    python3 build_wizard.py <module dir>

The wizard (rqg 6.x) lists
  * species templates: Actors whose rqid contains "template" (Step 0), and
  * homelands: homeland Items (Step 1),
then offers their skills, Runes, Passions and cults by rqid. This builds
  packs/_source/species.json            Human plus the playable elder races (Glorantha Bestiary)
  packs/_source/creation.json           homelands, cultural skills and passions they reference
  packs/_source/creation-journals.json  homeland descriptions
"""
import sys, os, re, json, copy, hashlib, html as H
sys.path.insert(0, '/exd/rqg-tools')
from sections import *

MOD = sys.argv[1]
SRC = os.path.join(MOD, 'packs', '_source')
MODULE_ID = 'runequestcompendiumfoundry'
IMG = 'systems/rqg/assets/images'
NOW = 1762560000000
CORE = 'RuneQuest: Roleplaying in Glorantha'
BEST = 'Glorantha Bestiary'

def stable_id(*parts):
    h = hashlib.sha1('|'.join(str(p) for p in parts).encode()).digest()
    chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    return ''.join(chars[b % 62] for b in h[:16])

def kebab(s):
    s = s.replace('’', '').replace("'", '')
    s = re.sub(r'[^a-zA-Z0-9]+', '-', s)
    s = re.sub(r'([a-z])([A-Z])', r'\1-\2', s)
    return s.strip('-').lower()

def stats():
    return {'coreVersion': '14.369', 'systemId': 'rqg', 'systemVersion': '6.1.1', 'createdTime': NOW, 'modifiedTime': NOW,
            'lastModifiedBy': None, 'compendiumSource': None, 'duplicateSource': None, 'exportSource': None}

def rqid_flags(r):
    return {'documentRqidFlags': {'id': r, 'lang': 'en', 'priority': 100}}

def link(r, n, bonus=None):
    d = {'rqid': r, 'name': n}
    if bonus is not None:
        d['bonus'] = bonus
    return d

def rq(d):
    return d['flags']['rqg']['documentRqidFlags']['id']

# ------------------------------------------------------------------ existing content
BY_RQID = {}; ITEMS = []; ACTORS = {}; PACK_OF = {}
for pn in ('skills', 'weapons', 'runes', 'passions', 'cults', 'rune-magic', 'spirit-magic', 'bestiary'):
    for d in json.load(open(os.path.join(SRC, f'{pn}.json'))):
        if d['_key'].startswith('!items!'):
            BY_RQID[rq(d)] = d; ITEMS.append(d); PACK_OF[d['_id']] = pn
        elif d['_key'].startswith('!actors!'):
            ACTORS[d['name']] = d
SKILLS = [d for d in ITEMS if d['type'] == 'skill']
RUNES = {d['system']['rune']: d for d in ITEMS if d['type'] == 'rune'}
CULTS = {d['system']['deity'].lower(): d for d in ITEMS if d['type'] == 'cult'}
for d in list(CULTS.values()):
    CULTS[d['name'].lower()] = d

FOLDERS = {}
def folder(pack, doc_type, *path):
    path = tuple(path)
    if not path:
        return None
    key = (pack,) + path
    if key not in FOLDERS:
        parent = folder(pack, doc_type, *path[:-1]) if len(path) > 1 else None
        fid = stable_id(pack, 'folder', *path)
        FOLDERS[key] = {'_id': fid, '_key': f'!folders!{fid}', 'name': path[-1], 'type': doc_type, 'folder': parent,
                        'sorting': 'a', 'sort': 0, 'color': None, 'description': '', 'flags': {}, '_stats': stats()}
    return FOLDERS[key]['_id']

CREATION = []   # items for the creation pack
def new_item(name, itype, system, img, rqid, fold, page, book=CORE):
    if rqid in BY_RQID:
        return BY_RQID[rqid]
    iid = stable_id('item', rqid)
    d = {'_id': iid, '_key': f'!items!{iid}', 'name': name, 'type': itype, 'img': img, 'system': system, 'effects': [],
         'folder': folder('creation', 'Item', *fold), 'sort': 0, 'ownership': {'default': 0},
         'flags': {'rqg': rqid_flags(rqid), MODULE_ID: {'book': book, 'bookKey': 'Core' if book == CORE else 'Bestiary', 'page': page}},
         '_stats': stats()}
    BY_RQID[rqid] = d; CREATION.append(d); PACK_OF[iid] = 'creation'
    if itype == 'skill':
        SKILLS.append(d)
    return d

CAT_OF = {}
for s in SKILLS:
    CAT_OF.setdefault(s['system']['skillName'].lower(), s['system']['category'])

def skill_system(sn, spec, cat, base):
    return {'canGetExperience': True, 'hasExperience': False, 'descriptionRqidLink': None, 'category': cat,
            'skillName': sn, 'specialization': spec, 'baseChance': base, 'gainedChance': 0, 'runeRqidLinks': [], 'categoryMod': 0, 'chance': 0}

def find_skill(name, create_cat=None, base=0, page=0, book=CORE):
    """Find a skill item by name (exact, generic '(...)', weapon specialization, skillName); optionally create it."""
    n = re.sub(r'\s+', ' ', name).strip()
    n = {'1H Spear': '1H Spear (Short Spear)', '2H Spear': '2H Spear (Long Spear)'}.get(n, n)
    n = re.sub(r'^Speak Own Language \((.*)\)$', r'Speak (\1)', n)
    n = re.sub(r'^Speak Other Language \((.*)\)$', r'Speak (\1)', n)
    n = re.sub(r'^Speak ([A-Z][\w -]+)$', r'Speak (\1)', n)
    n = re.sub(r'^Read/Write ([A-Z][\w -]+)$', r'Read/Write (\1)', n)
    low = n.lower()
    for s in SKILLS:
        if s['name'].lower() == low:
            return s
    for s in SKILLS:
        if s['system']['specialization'].lower() == low and s['system']['category'] in ('meleeWeapons', 'missileWeapons', 'shields', 'naturalWeapons'):
            return s
    m = re.match(r'^(.*?)\s*\((.*)\)$', n)
    if m and create_cat is None:
        for s in SKILLS:
            if s['name'].lower() == f'{m.group(1)} (...)'.lower():
                return s
    cands = sorted([s for s in SKILLS if s['system']['skillName'].lower() == low], key=lambda s: s['name'])
    if cands:
        return cands[0]
    if create_cat is None and not m:
        return None
    sn, sp = (m.group(1), m.group(2)) if m else (n, '')
    cat = create_cat or CAT_OF.get(sn.lower(), 'otherSkills')
    sub = 'Species Skills' if book == BEST else 'Cultural Skills'
    return new_item(n, 'skill', skill_system(sn, sp, cat, base), f'{IMG}/items/skill.svg', f'i.skill.{kebab(n)}', (sub,), page, book)

def passion_item(passion, subject, page):
    name = f'{passion} ({subject})' if subject else passion
    rqid = f'i.passion.{kebab(name)}'
    if rqid in BY_RQID:
        return BY_RQID[rqid]
    base = BY_RQID.get(f'i.passion.{passion.lower()}')
    system = copy.deepcopy(base['system']) if base else {'canGetExperience': True, 'hasExperience': False, 'description': '', 'gmNotes': ''}
    system.update({'passion': passion, 'subject': subject, 'chance': 60})
    img = base['img'] if base else f'{IMG}/items/passion.svg'
    return new_item(name, 'passion', system, img, rqid, ('Passions',), page)

# ------------------------------------------------------------------ core book text
pages, fonts = load('/exd/rqg-xml/core.xml')
def keep(s):
    return not any(x in s['family'] for x in ('Calluna-Semibold', 'Atlantis', 'Pythia', 'UniversLT')) and not s['family'].startswith('CronosPro')

def homeland_texts():
    ls = collect(pages, 25, 27, keep)  # xml pages = printed + 1
    ents = split_entries(ls, lambda l: 'CharcuterieBlock' in l['style'] or l['style'].startswith('Calluna-Bold|22'), merge_multiline=False)
    out = {}
    for e in ents:
        txt = re.sub(r'\s+', ' ', ' '.join(l['text'] for l in e['lines']))
        txt = re.sub(r'(\w)- (\w)', r'\1\2', txt)
        out[e['name']] = dict(page=e['page'], html=''.join(paragraphs(e['lines'])), text=txt)
    return out

HL_TEXT = homeland_texts()

# ------------------------------------------------------------------ homelands (Core pp. 24-27, 45, 28, 61-64)
HOMELANDS = [
    dict(name='Sartar', key='Sartar', rune=('Air', 10), page=24,
         passions=[('Love', 'family'), ('Loyalty', 'clan'), ('Loyalty', 'tribe')],
         skills=[('Ride (...)', 5), ('Dance', 5), ('Sing', 10), ('Speak (Heortling)', 50), ('Speak (Tradetalk)', 10),
                 ('Customs (Heortling)', 25), ('Farm', 20), ('Herd', 10), ('Spirit Combat', 15)],
         weapons=[('Dagger', 10), ('Battle Axe', 10), ('1H Spear', 10), ('Broadsword', 15), ('Composite Bow', 10), ('Sling', 10),
                  ('Javelin', 10), ('Medium Shield', 15), ('Large Shield', 10)], lang='Heortling'),
    dict(name='Esrolia', key='Esrolia', rune=('Earth', 10), page=24,
         passions=[('Love', 'family'), ('Loyalty', 'city'), ('Loyalty', 'clan')],
         skills=[('Bargain', 5), ('Dance', 10), ('Intrigue', 5), ('Sing', 5), ('Speak (Esrolian)', 50), ('Speak (Tradetalk)', 20),
                 ('Customs (Esrolian)', 25), ('Farm', 25), ('First Aid', 5), ('Spirit Combat', 15)],
         weapons=[('Battle Axe', 15), ('1H Spear', 10), ('Rapier', 10), ('Self Bow', 10), ('Axe, Throwing', 10), ('Small Shield', 15),
                  ('Medium Shield', 15), ('Large Shield', 10)], lang='Esrolian'),
    dict(name='Grazelands', key='Grazelands', rune=('Fire/Sky', 10), page=24,
         passions=[('Love', 'family'), ('Loyalty', 'clan'), ('Loyalty', 'Feathered Horse Queen')],
         skills=[('Ride (Horse)', 35), ('Speak (Pure Horse Tongue)', 50), ('Speak (Tradetalk)', 10), ('Customs (Grazeland Pony Breeders)', 25),
                 ('Herd', 35), ('Spirit Combat', 15)],
         weapons=[('Dagger', 10), ('Lance', 15), ('Broadsword', 10), ('Composite Bow', 15), ('Small Shield', 15), ('Medium Shield', 10)],
         lang='Pure Horse Tongue'),
    dict(name='Prax (Bison Rider)', key='Bison', rune=('Air', 10), page=25, prax=True,
         passions=[('Hate', 'Chaos'), ('Love', 'family'), ('Loyalty', 'tribe')],
         skills=[('Ride (Bison)', 35), ('Customs (Bison Tribe)', 25), ('Herd', 30), ('Peaceful Cut', 15), ('Spirit Combat', 20)],
         weapons=[('Dagger', 10), ('Lance', 15), ('Broadsword', 10), ('Javelin', 10), ('Medium Shield', 10)]),
    dict(name='Prax (High Llama Rider)', key='High Llama', rune=('Water', 10), page=25, prax=True,
         passions=[('Hate', 'Chaos'), ('Love', 'family'), ('Loyalty', 'tribe')],
         skills=[('Ride (High Llama)', 35), ('Customs (High Llama Tribe)', 25), ('Herd', 30), ('Peaceful Cut', 15), ('Spirit Combat', 20)],
         weapons=[('Dagger', 10), ('Lance', 15), ('Dagger-axe', 10), ('Pole Lasso', 10)]),
    dict(name='Prax (Impala Rider)', key='Impala', rune=('Fire/Sky', 10), page=25, prax=True,
         passions=[('Hate', 'Chaos'), ('Love', 'family'), ('Loyalty', 'tribe')],
         skills=[('Ride (Impala)', 35), ('Customs (Impala Tribe)', 25), ('Herd', 30), ('Peaceful Cut', 15), ('Spirit Combat', 20)],
         weapons=[('Dagger', 5), ('Shortsword', 10), ('Composite Bow', 20), ('Dart', 10), ('Small Shield', 10)]),
    dict(name='Prax (Pol-Joni)', key='Pol-Joni', rune=('Air', 10), page=26, prax=True,
         passions=[('Hate', 'Chaos'), ('Love', 'family'), ('Loyalty', 'tribe')],
         skills=[('Ride (Horse)', 35), ('Customs (Pol-Joni)', 25), ('Herd', 30), ('Peaceful Cut', 15), ('Spirit Combat', 20)],
         weapons=[('Dagger', 10), ('Lance', 10), ('Broadsword', 15), ('Composite Bow', 10), ('Medium Shield', 15)]),
    dict(name='Prax (Sable Rider)', key='Sable Riders', rune=('Moon', 10), page=26, prax=True,
         passions=[('Hate', 'Chaos'), ('Love', 'family'), ('Loyalty', 'tribe')],
         skills=[('Ride (Sable Antelope)', 35), ('Customs (Sable Tribe)', 25), ('Herd', 30), ('Peaceful Cut', 15), ('Spirit Combat', 20)],
         weapons=[('Dagger', 10), ('Kopis', 15), ('1H Axe', 15), ('Lance', 10), ('Short Spear', 10), ('Composite Bow', 10), ('Javelin', 10),
                  ('Medium Shield', 10)]),
    dict(name='Lunar Tarsh', key='Lunar Tarsh', rune=('Moon', 10), page=26,
         passions=[('Love', 'family'), ('Loyalty', 'city'), ('Loyalty', 'Red Emperor')],
         skills=[('Dance', 5), ('Intrigue', 5), ('Speak (New Pelorian)', 50), ('Speak (Tarshite)', 20), ('Speak (Tradetalk)', 10),
                 ('Celestial Lore', 5), ('Customs (Lunar Provincial)', 25), ('Farm', 25), ('Spirit Combat', 15)],
         weapons=[('Dagger', 10), ('1H Spear', 15), ('2H Spear', 15), ('Kopis', 10), ('Composite Bow', 10), ('Sling', 10), ('Javelin', 10),
                  ('Medium Shield', 10), ('Large Shield', 15)], lang='New Pelorian'),
    dict(name='Old Tarsh', key='Old Tarsh', rune=('Earth', 10), page=26,
         passions=[('Love', 'family'), ('Loyalty', 'clan'), ('Loyalty', 'Shaker Temple')],
         skills=[('Dance', 5), ('Ride (...)', 5), ('Sing', 10), ('Speak (Tarshite)', 50), ('Speak (Tradetalk)', 10),
                 ('Customs (Tarshite)', 25), ('Farm', 15), ('Survival', 5), ('Spirit Combat', 15)],
         weapons=[('Dagger', 10), ('Battle Axe', 15), ('1H Spear', 10), ('Broadsword', 10), ('Composite Bow', 10), ('Sling', 10),
                  ('Javelin', 10), ('Medium Shield', 15), ('Large Shield', 10)], lang='Tarshite'),
]

JOURNALS = []
def journal(name, html, page, rqid, fold):
    jid = stable_id('journal', rqid); pid = stable_id('page', rqid)
    content = html + f'<p class="rqg-source"><em>Source: {CORE}, p. {page}.</em></p>'
    pg = {'_id': pid, '_key': f'!journal.pages!{jid}.{pid}', 'name': name, 'type': 'text', 'title': {'show': True, 'level': 1},
          'image': {}, 'video': {'controls': True, 'volume': 0.5}, 'src': None, 'system': {}, 'sort': 0, 'ownership': {'default': -1},
          'text': {'content': content, 'format': 1, 'markdown': ''}, 'flags': {'rqg': rqid_flags('jp..' + rqid[4:])}, 'category': None, '_stats': stats()}
    JOURNALS.append({'_id': jid, '_key': f'!journal!{jid}', 'name': name, 'pages': [pg], 'sort': 0, 'ownership': {'default': 0},
                     'categories': [], 'folder': folder('creation-journals', 'JournalEntry', *fold),
                     'flags': {'rqg': rqid_flags(rqid), MODULE_ID: {'book': CORE, 'bookKey': 'Core', 'page': page}}, '_stats': stats()})
    return rqid

def build_homelands():
    prax_all = HL_TEXT.get('Prax', {})
    for h in HOMELANDS:
        t = HL_TEXT.get(h['key'], {})
        html = ''
        if h.get('prax'):
            html += prax_all.get('html', '')
            html += f'<h2>{H.escape(h["key"])}</h2>' + t.get('html', '')
        else:
            html += t.get('html', '')
        text = (prax_all.get('text', '') + ' ' if h.get('prax') else '') + t.get('text', '')
        jrq = journal(h['name'], html, h['page'], f'je..homeland-{kebab(h["name"])}', ('Homelands',))
        # skills
        skill_links = []
        if h.get('prax'):
            h['skills'] = [('Speak (Praxian)', 50)] + h['skills']
        for sname, val in h['skills']:
            s = None
            if '(' in sname and '(...)' not in sname:
                s = next((x for x in SKILLS if x['name'].lower() == sname.lower()), None)
                if s is None:
                    sn = sname.split(' (')[0]
                    cat = CAT_OF.get(sn.lower(), 'knowledge' if sn == 'Customs' else 'communication' if sn == 'Speak' else 'agility')
                    s = find_skill(sname, create_cat=cat, base=5 if sn == 'Ride' else 0, page=60)
            else:
                s = find_skill(sname)
            if s is None:
                cat = 'knowledge' if sname.startswith(('Customs', 'Homeland Lore')) else ('communication' if sname.startswith('Speak') else 'agility')
                s = find_skill(sname, create_cat=cat, base=0, page=60)
            bonus = val
            if sname.startswith(('Speak (', 'Customs (')) and s['system']['baseChance'] == 0 and sname != 'Speak (Tradetalk)':
                bonus = val   # value in parentheses is the base for this culture
            skill_links.append(link(rq(s), s['name'], bonus))
        for wname, val in h['weapons']:
            s = find_skill(wname)
            if s is None:
                print('  weapon skill not found:', h['name'], wname)
                continue
            skill_links.append(link(rq(s), s['name'], val))
        # homeland lore
        hl = find_skill(f'Homeland Lore ({"Prax" if h.get("prax") else h["name"]})', create_cat='knowledge', base=0, page=60)
        skill_links.append(link(rq(hl), hl['name'], 30))
        # cults
        cult_links = []
        m = re.search(r'Common Cults:\s*(.*?)\.(?:\s|$)', text)
        if m:
            for c in re.split(r',\s*|\s+and\s+', m.group(1)):
                c = c.strip().lower()
                d = CULTS.get(c)
                if d:
                    cult_links.append(link(rq(d), d['name']))
        rune_links = [link(rq(RUNES[h['rune'][0]]), RUNES[h['rune'][0]]['name'], h['rune'][1])]
        passion_links = [link(rq(p), p['name'], 0) for p in (passion_item(a, b, 28) for a, b in h['passions'])]
        stereo = re.search(r'Cultural Stereotype:\s*(.*?)(?=Common Cults:|Suggested Occupations:|$)', text)
        occ = re.search(r'Suggested Occupations:\s*(.*?\.)', text)
        instr = ('<p>Add the cultural skill bonuses, the Rune bonus and the base Passions (60%) below. '
                 'Values for Speak and Customs are the base chance for this culture.</p>')
        if stereo:
            instr += f'<p><strong>Cultural Stereotype:</strong> {H.escape(stereo.group(1).strip())}</p>'
        if occ:
            instr += f'<p><strong>Suggested Occupations:</strong> {H.escape(occ.group(1).strip())}</p>'
        system = {'homeland': h['name'], 'homelandJournalRqidLink': link(jrq, h['name']), 'region': 'Dragon Pass' if not h.get('prax') else 'Prax',
                  'regionJournalRqidLink': None, 'cultureJournalRqidLinks': [], 'tribeJournalRqidLinks': [], 'clanJournalRqidLinks': [],
                  'cultRqidLinks': cult_links, 'skillRqidLinks': skill_links, 'runeRqidLinks': rune_links, 'passionRqidLinks': passion_links,
                  'wizardInstructions': instr}
        new_item(h['name'], 'homeland', system, f'{IMG}/items/homeland.svg', f'i.homeland.{kebab(h["name"])}', ('Homelands',), h['page'])

# ------------------------------------------------------------------ species templates
HUMAN_SKILLS = []
def human_skill_list():
    out = []
    # the base-value table is laid out in columns; read span by span
    for p in (62,):
        for s in pages[p]:
            if not (s['family'].startswith('CronosPro') and s['size'] == 14 and s['color'] == '#333c42'):
                continue
            t = s['text'].strip()
            m = re.match(r'^(.+?)\s*\(((?:\d\d)|DEX×\d|local[^)]*|species[^)]*|20/00)\)', t)
            if m and 'Base Value' not in t:
                out.append((m.group(1).strip(), m.group(2)))
    return out

def base_of(v):
    m = re.match(r'^(\d+)', v)
    if m:
        return int(m.group(1))
    if v.startswith('local'):
        return 25
    if v.startswith(('species', '20/')):
        return 20
    return 0

HUMANOID = [('Right Leg', 1, 4, 'right-leg', 'limb', 'Abdomen'), ('Left Leg', 5, 8, 'left-leg', 'limb', 'Abdomen'),
            ('Abdomen', 9, 11, 'abdomen', 'abdomen', ''), ('Chest', 12, 12, 'chest', 'chest', ''),
            ('Right Arm', 13, 15, 'right-arm', 'limb', 'Chest'), ('Left Arm', 16, 18, 'left-arm', 'limb', 'Chest'), ('Head', 19, 20, 'head', 'head', '')]

def hit_location(aid, name, lo, hi, key, ltype, conn, ap=0):
    return {'_id': stable_id('hl', aid, name), 'name': name, 'type': 'hitLocation', 'img': f'{IMG}/items/hit-location.svg',
            'system': {'dieFrom': lo, 'dieTo': hi, 'hitPoints': {'value': None, 'max': None}, 'baseHpDelta': 0, 'naturalAp': ap, 'wounds': [],
                       'hitLocationHealthState': 'healthy', 'actorHealthImpact': 'healthy', 'hitLocationType': ltype, 'connectedTo': conn,
                       'armorPoints': 0},
            'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.hit-location.{key}')}, '_stats': stats()}

def embed(aid, it, sort, ov=None):
    it = copy.deepcopy(it); old = it['_id']
    it['_id'] = stable_id('embedded', aid, rq(it), it['name'])
    it['_key'] = f'!actors.items!{aid}.{it["_id"]}'
    it.pop('folder', None); it['sort'] = sort; it['_stats'] = stats()
    if old in PACK_OF:
        it['_stats']['compendiumSource'] = f'Compendium.{MODULE_ID}.{PACK_OF[old]}.Item.{old}'
    if ov:
        for k, v in ov.items():
            if isinstance(v, dict):
                it[k].update(v)
            else:
                it[k] = v
    return it

SPECIES = []
def template_actor(species, formulas, move, skills, runes, hitlocs, bio, page, book, hp_from=None, size_big=False):
    name = f'{species} (Species Template)'
    rqid = f'a.character.{kebab(species)}-species-template'
    aid = stable_id('template', rqid)
    items = []; seen = set()
    def add(it, ov=None):
        e = embed(aid, it, (len(items) + 1) * 100, ov)
        if e['_id'] in seen:
            return
        seen.add(e['_id']); items.append(e)
    for hl in hitlocs:
        add(hl)
    for sk, base in skills:
        add(sk, {'system': {'baseChance': base, 'gainedChance': 0}})
    for r, v in runes:
        add(RUNES[r], {'system': {'chance': v}})
    keys = ('strength', 'constitution', 'size', 'dexterity', 'intelligence', 'power', 'charisma')
    ch = {k: {'value': None, 'formula': formulas.get(k), 'hasExperience': False} for k in keys}
    system = {'characteristics': ch,
              'background': {'species': species, 'biography': bio + f'<p class="rqg-source"><em>Source: {book}, p. {page}.</em></p>'},
              'attributes': {'move': {'currentLocomotion': 'walk', 'walk': {'value': move, 'carryingFactor': 1},
                                      'swim': {'value': 2, 'carryingFactor': 0.5}, 'fly': {'value': None, 'carryingFactor': None}},
                             'isCreature': False, 'heroPoints': 0},
              'editMode': False}
    SPECIES.append({'_id': aid, '_key': f'!actors!{aid}', 'name': name, 'type': 'character', 'img': 'icons/svg/mystery-man.svg',
                    'system': system, 'items': items, 'effects': [], 'folder': None, 'sort': 0, 'ownership': {'default': 0},
                    'prototypeToken': {'name': species, 'actorLink': True, 'disposition': 1, 'texture': {'src': 'icons/svg/mystery-man.svg'},
                                       'width': 2 if size_big else 1, 'height': 2 if size_big else 1},
                    'flags': {'rqg': rqid_flags(rqid), MODULE_ID: {'book': book, 'bookKey': 'Core' if book == CORE else 'Bestiary', 'page': page}},
                    '_stats': stats()})

def human_template():
    skills = []
    for nm, v in human_skill_list():
        nm2 = {'Ride (mount type)': 'Ride (...)', 'Worship (deity)': 'Worship (...)', 'Craft (specific craft)': 'Craft (...)',
               'Cult Lore (specific cult)': 'Cult Lore (...)', 'Elder Race Lore (race)': 'Elder Race Lore (...)',
               'Read/Write (language)': 'Read/Write (...)', 'Homeland Lore': 'Homeland Lore (...)', 'Customs': 'Customs (...)',
               'Insight': 'Insight (Human)', 'Thrown Axe': 'Axe, Throwing'}.get(nm, nm)
        if nm.startswith(('Speak', 'Crossbow', 'Customs', 'Homeland Lore')):
            continue
        if nm.startswith('Homeland Lore'):
            if 'other' in nm or v == '00':
                continue
            nm2, v = 'Homeland Lore (...)', '30'
        s = find_skill(nm2)
        if s is None and nm2.startswith('Insight'):
            s = find_skill('Insight (Human)', create_cat='perception', base=20, page=61)
        if s is None:
            print('  human skill not found:', nm)
            continue
        skills.append((s, s['system']['baseChance'] if v.startswith('DEX') else base_of(v)))
    formulas = {'strength': '3D6', 'constitution': '3D6', 'size': '2D6+6', 'dexterity': '3D6', 'intelligence': '2D6+6', 'power': '3D6', 'charisma': '3D6'}
    hls = [hit_location('human', *h) for h in HUMANOID]
    bio = '<p>Humans are the most numerous intelligent species of Glorantha. Use this template for any human adventurer, then pick a Homeland.</p>'
    template_actor('Human', formulas, 8, skills, [], hls, bio, 61, CORE)
    return skills

ELDER = [  # species, bestiary actor, page of the "Creating a ..." sidebar, base skills inherited from
    ('Elf (Brown or Green)', 'Brown Elf', 26, 'Human'), ('Baboon', 'Baboon', 30, 'Human'), ('Centaur', 'Centaur', 31, 'Human'),
    ('Duck', 'Duck', 33, 'Human'), ('Man-and-a-half', 'Man-and-a-Half', 51, 'Human'), ('Morokanth', 'Morokanth', 52, 'Human'),
    ('Dwarf (Mostali)', 'Iron Dwarf', 59, 'Human'), ('Dark Troll', 'Dark Troll', 75, 'Human'), ('Great Troll', 'Great Troll', 77, 'Dark Troll'),
    ('Trollkin', 'Trollkin', 79, 'Dark Troll')]

def elder_templates(human_skills):
    bpages, _ = load('/exd/rqg-xml/bestiary.xml')
    bases = {'Human': human_skills}
    for species, src, page, inherit in ELDER:
        sp = [s for s in bpages[page] if s['family'].startswith('CronosPro') and s['color'] == '#333c42']
        txt = ' '.join(l['text'] for l in lines(column_order(sp)))
        txt = re.sub(r'(\w)- (\w)', r'\1\2', txt)
        i = txt.find('Creating')
        side = txt[i:i + 1500]
        runes = []
        rtxt = re.search(r'Runes:\s*(.*?)(?:Base Skills:|Special Rune|Subtype:|$)', side)
        if rtxt:
            for m in re.finditer(r'(Darkness|Water|Earth|Fire/Sky|Air|Moon|Harmony|Disorder|Stasis|Movement|Truth|Illusion|Fertility|Death|Man|Beast|Plant|Spirit|Chaos)\s+Rune(?:\s+(?:at|of at least|at least at|at least)\s+(\d+)%)?', rtxt.group(1)):
                v = int(m.group(2)) if m.group(2) else (60 if RUNES[m.group(1)]['system']['runeType'] == 'element' else 75)
                if m.group(1) not in [r for r, _ in runes]:
                    runes.append((m.group(1), v))
            for m in re.finditer(r'(?:take|start with)\s+(Stasis|Movement|Fertility|Death|Harmony|Disorder|Truth|Illusion)\s+(?:at least at|at least|at)\s+(\d+)%', rtxt.group(1)):
                if m.group(1) not in [r for r, _ in runes]:
                    runes.append((m.group(1), int(m.group(2))))
        btxt = re.search(r'Base Skills:\s*(.*?)(?:\.\s*(?:Occupation|Specific|Equipment)|$)', side)
        inherit_from = inherit
        if btxt and 'dark troll' in btxt.group(1).lower():
            inherit_from = 'Dark Troll'
        sk = {rq(s): (s, b) for s, b in bases.get(inherit_from, human_skills)}
        if btxt:
            for m in re.finditer(r'([A-Z][A-Za-z/ \-]+?(?:\s*\([a-z][^)]*\))?)\s*\((\d\d)\)', btxt.group(1)):
                nm = m.group(1).strip()
                if nm.lower().startswith(('except', 'as per')):
                    nm = re.sub(r'^(?:except(?: for)?|as per [a-z ]+ except(?: for)?)\s+', '', nm, flags=re.I)
                base = int(m.group(2))
                nm = {'Spear': '1H Spear', 'Elf Bow': 'Elf Bow'}.get(nm, nm)
                s = find_skill(nm)
                if s is None:
                    cat = 'naturalWeapons' if nm in ('Bite', 'Claw', 'Hoof', 'Martial Arts') else CAT_OF.get(nm.split(' (')[0].lower(), 'knowledge' if 'Lore' in nm else 'perception' if 'sense' in nm.lower() else 'otherSkills')
                    s = find_skill(nm, create_cat=cat, base=base, page=page, book=BEST)
                sk[rq(s)] = (s, base)
        skills = list(sk.values())
        bases[species.split(' (')[0]] = skills
        if species.startswith('Dark Troll'):
            bases['Dark Troll'] = skills
        a = ACTORS.get(src)
        formulas = {}; move = 8; hls = []
        if a:
            for k, v in a['system']['characteristics'].items():
                formulas[k] = v.get('formula')
            move = a['system']['attributes']['move']['walk']['value'] or 8
            for it in a['items']:
                if it['type'] == 'hitLocation':
                    hl = copy.deepcopy(it); hl['system']['hitPoints'] = {'value': None, 'max': None}
                    hls.append(hl)
        bio = f'<p>{H.escape(side)}</p>'
        template_actor(species, formulas, move, skills, runes, hls or [hit_location(species, *h) for h in HUMANOID], bio, page, BEST,
                       size_big=(src in ('Centaur', 'Great Troll')))

build_homelands()
hs = human_template()
elder_templates(hs)

def write(pack, docs, doc_type):
    fl = [f for k, f in FOLDERS.items() if k[0] == pack]
    docs = sorted(docs, key=lambda d: d['name'].lower())
    for i, d in enumerate(docs):
        d['sort'] = (i + 1) * 100
    json.dump(fl + docs, open(os.path.join(SRC, f'{pack}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'{pack:18s} {len(docs):4d} {doc_type} {len(fl)} folders')

write('species', SPECIES, 'Actor')
write('creation', CREATION, 'Item')
write('creation-journals', JOURNALS, 'JournalEntry')
for a in SPECIES:
    print('  ', a['name'], len(a['items']), 'items;', sum(1 for i in a['items'] if i['type'] == 'skill'), 'skills;',
          [f"{i['name']} {i['system']['chance']}" for i in a['items'] if i['type'] == 'rune'])
for d in CREATION:
    if d['type'] == 'homeland':
        s = d['system']
        print('  ', d['name'], len(s['skillRqidLinks']), 'skills', [c['name'] for c in s['cultRqidLinks']], [r['name'] for r in s['runeRqidLinks']], [p['name'] for p in s['passionRqidLinks']])
