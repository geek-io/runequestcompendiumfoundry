"""Build Foundry VTT document JSON (pack sources) for the RuneQuest compendium module.

Reads the parsed book data in /home/claude/work/data and writes one JSON file per document
(with its LevelDB `_key`) into <module>/packs/_source/<pack>/.  tools/build-packs.mjs then
compiles those sources into LevelDB packs.
"""
import json, re, hashlib, os, shutil, html as H, sys, copy
from collections import OrderedDict, defaultdict

MODULE_ID = 'runequestcompendiumfoundry'
DATA = '/home/claude/work/data'
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/module'
SRC = os.path.join(OUT, 'packs', '_source')
CORE_VERSION = '14.369'
SYSTEM_VERSION = '6.1.1'
NOW = 1762560000000
PRIORITY = 100  # rqid priority: above 0 (world defaults), below official content packs that use higher values
BOOKS = {'Core': 'RuneQuest: Roleplaying in Glorantha', 'RBM': 'The Red Book of Magic', 'WE': 'Weapons & Equipment'}
IMG = 'systems/rqg/assets/images'

def load(name):
    return json.load(open(os.path.join(DATA, name), encoding='utf-8'))

def stable_id(*parts):
    h = hashlib.sha1('|'.join(str(p) for p in parts).encode()).digest()
    chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    return ''.join(chars[b % 62] for b in h[:16])

def kebab(s):
    s = s.replace('’', '').replace("'", '')
    s = re.sub(r'[^a-zA-Z0-9]+', '-', s)
    s = re.sub(r'([a-z])([A-Z])', r'\1-\2', s)
    return s.strip('-').lower()

def type_kebab(t):
    return re.sub(r'([a-z])([A-Z])', r'\1-\2', t).lower()

def stats():
    return {'coreVersion': CORE_VERSION, 'systemId': 'rqg', 'systemVersion': SYSTEM_VERSION,
            'createdTime': NOW, 'modifiedTime': NOW, 'lastModifiedBy': None,
            'compendiumSource': None, 'duplicateSource': None, 'exportSource': None}

def rqid_flags(rqid):
    return {'documentRqidFlags': {'id': rqid, 'lang': 'en', 'priority': PRIORITY}}

def link(rqid, name):
    return {'rqid': rqid, 'name': name}

def src_note(book, page):
    return f'<p class="rqg-source"><em>Source: {BOOKS[book]}, p. {page}.</em></p>'

def tidy(html):
    html = html.replace('­', '')
    html = re.sub(r'\s+</p>', '</p>', html)
    return html

# ---------------------------------------------------------------------------
# Pack registry
# ---------------------------------------------------------------------------
class Pack:
    def __init__(self, name, label, doc_type, folder_path):
        self.name, self.label, self.type, self.folder_path = name, label, doc_type, folder_path
        self.docs = []
        self.folders = OrderedDict()  # path tuple -> folder doc
        self.names = defaultdict(int)

    def folder(self, *path):
        path = tuple(p for p in path if p)
        if not path:
            return None
        if path not in self.folders:
            parent = self.folder(*path[:-1]) if len(path) > 1 else None
            fid = stable_id(self.name, 'folder', *path)
            self.folders[path] = {
                '_id': fid, '_key': f'!folders!{fid}', 'name': path[-1], 'type': self.type,
                'folder': parent, 'sorting': 'a', 'sort': 0, 'color': None, 'description': '',
                'flags': {}, '_stats': stats()}
        return self.folders[path]['_id']

    def add(self, doc, *folder):
        doc['folder'] = self.folder(*folder)
        self.docs.append(doc)
        return doc

PACKS = OrderedDict()
def pack(name, label, doc_type, folder_path):
    PACKS[name] = Pack(name, label, doc_type, folder_path)
    return PACKS[name]

P_SPIRIT = pack('spirit-magic', 'Spirit Magic', 'Item', ('Magic',))
P_RUNEMAGIC = pack('rune-magic', 'Rune Magic', 'Item', ('Magic',))
P_SORCERY = pack('sorcery', 'Sorcery Spells', 'JournalEntry', ('Magic',))
P_RUNES = pack('runes', 'Runes & Techniques', 'Item', ('Magic',))
P_CULTS = pack('cults', 'Cults', 'Item', ('Magic',))
P_SKILLS = pack('skills', 'Skills', 'Item', ('Adventurers',))
P_PASSIONS = pack('passions', 'Passions', 'Item', ('Adventurers',))
P_WEAPONS = pack('weapons', 'Weapons & Shields', 'Item', ('Equipment',))
P_ARMOR = pack('armor', 'Armor', 'Item', ('Equipment',))
P_GEAR = pack('gear', 'Gear & Goods', 'Item', ('Equipment',))
P_ACTORS = pack('npcs', 'NPCs & Creatures', 'Actor', ('Characters',))
P_DESC = pack('descriptions', 'Rules Descriptions', 'JournalEntry', ('Rules',))

ALL_ITEMS = {}   # rqid -> item doc (for embedding in actors)

def make_item(name, itype, system, img, book, page, rqid=None, description_html=None):
    rqid = rqid or f'i.{type_kebab(itype)}.{kebab(name)}'
    iid = stable_id('item', rqid)
    flags = {'rqg': rqid_flags(rqid), MODULE_ID: {'book': BOOKS[book], 'bookKey': book, 'page': page}}
    if description_html:
        flags[MODULE_ID]['description'] = description_html
    doc = {'_id': iid, '_key': f'!items!{iid}', 'name': name, 'type': itype, 'img': img,
           'system': system, 'effects': [], 'sort': 0, 'ownership': {'default': 0},
           'flags': flags, '_stats': stats()}
    ALL_ITEMS[rqid] = doc
    return doc

def make_journal(name, html, book, page, rqid=None):
    rqid = rqid or f'je..{kebab(name)}'
    jid = stable_id('journal', rqid)
    pid = stable_id('page', rqid)
    content = tidy(html) + src_note(book, page)
    page_doc = {'_id': pid, '_key': f'!journal.pages!{jid}.{pid}', 'name': name, 'type': 'text',
                'title': {'show': True, 'level': 1}, 'image': {}, 'video': {'controls': True, 'volume': 0.5},
                'src': None, 'system': {}, 'sort': 0, 'ownership': {'default': -1},
                'text': {'content': content, 'format': 1, 'markdown': ''},
                'flags': {'rqg': rqid_flags('jp..' + rqid[4:])}, 'category': None, '_stats': stats()}
    doc = {'_id': jid, '_key': f'!journal!{jid}', 'name': name, 'pages': [page_doc], 'sort': 0,
           'ownership': {'default': 0}, 'categories': [],
           'flags': {'rqg': rqid_flags(rqid), MODULE_ID: {'book': BOOKS[book], 'bookKey': book, 'page': page}},
           '_stats': stats()}
    return doc, rqid

# ---------------------------------------------------------------------------
# Runes
# ---------------------------------------------------------------------------
RUNE_DEFS = [
    # name, type, img, opposite, minors
    ('Darkness', 'element', 'darkness', None, ['Earth', 'Air']),
    ('Water', 'element', 'water', None, ['Air', 'Fire/Sky']),
    ('Earth', 'element', 'earth', None, ['Darkness', 'Fire/Sky']),
    ('Fire/Sky', 'element', 'fire_sky', None, ['Water', 'Earth']),
    ('Air', 'element', 'air', None, ['Water', 'Darkness']),
    ('Moon', 'element', 'moon_full', None, []),
    ('Harmony', 'power', 'harmony', 'Disorder', []),
    ('Disorder', 'power', 'disorder', 'Harmony', []),
    ('Stasis', 'power', 'stasis', 'Movement', []),
    ('Movement', 'power', 'movement_change', 'Stasis', []),
    ('Truth', 'power', 'truth', 'Illusion', []),
    ('Illusion', 'power', 'illusion', 'Truth', []),
    ('Fertility', 'power', 'fertility', 'Death', []),
    ('Death', 'power', 'death', 'Fertility', []),
    ('Man', 'form', 'man', 'Beast', []),
    ('Beast', 'form', 'beast', 'Man', []),
    ('Plant', 'form', 'plant', None, []),
    ('Spirit', 'form', 'spirit', None, []),
    ('Chaos', 'form', 'chaos', None, []),
    ('Dragonewt', 'form', 'dragonewt', None, []),
    ('Law', 'condition', 'law', None, []),
    ('Mastery', 'condition', 'mastery', None, []),
    ('Magic', 'condition', 'magic', None, []),
    ('Infinity', 'condition', 'infinity', None, []),
    ('Command', 'technique', 'command', None, []),
    ('Combine', 'technique', 'combine', None, []),
    ('Separate', 'technique', 'separate', None, []),
    ('Summon', 'technique', 'summon', None, []),
    ('Dispel', 'technique', 'dispel', None, []),
    ('Tap', 'technique', 'tap', None, []),
]
RUNE_TYPE = {d[0]: d[1] for d in RUNE_DEFS}
RUNE_IMG_AVAILABLE = set(n[:-4] for n in os.listdir('/home/claude/rqg-src/static/assets/images/runes'))

def rune_name(r):
    return f'{r} ({RUNE_TYPE[r]})'

def rune_rqid(r):
    return f'i.rune.{kebab(rune_name(r))}'

def rune_link(r):
    return link(rune_rqid(r), rune_name(r))

def rune_img(key):
    for k in (key, key.split('_')[0]):
        if k in RUNE_IMG_AVAILABLE:
            return f'{IMG}/runes/{k}.svg'
    return f'{IMG}/items/rune.svg'

def build_runes(misc):
    texts = {}
    for r in misc['runes']:
        names = [x.strip() for x in r['name'].split('|')]
        for n in names:
            texts[n] = (r['html'], r['page'], len(names) > 1)
    # Runes and techniques the parser finds no entry for: short summaries, not the book's wording.
    short = {
        'Plant': 'Plants and plant folk, elves among them.',
        'Spirit': 'Beings without a body.',
        'Chaos': 'Chaos and its corruption.',
        'Dragonewt': 'The dragonewts.',
        'Law': 'Natural law; mostly used by sorcerers.',
        'Mastery': 'Heroes and rulers.',
        'Magic': 'Magic itself. Its spells work with any of your Rune affinities.',
        'Infinity': 'The gods and the time before Time.',
    }
    tech = ('A sorcery technique. Combine opposes Separate and Summon opposes Dispel; '
            'casting with the opposite of a technique you know costs twice the magic points. '
            'Knowing any other technique covers Command and Tap.')
    for name, rtype, img, opp, minors in RUNE_DEFS:
        if name in texts:
            html, page, book = texts[name][0], texts[name][1], 'Core'
        elif rtype == 'technique':
            html, page, book = f'<p>{tech}</p>', 383, 'Core'
        else:
            html, page, book = f'<p>{short[name]}</p>', 51, 'Core'
        jdoc, jrqid = make_journal(rune_name(name), html, book, page, rqid=f'je..{kebab(rune_name(name))}')
        P_DESC.add(jdoc, 'Runes')
        system = {'canGetExperience': True, 'hasExperience': False, 'chance': 0,
                  'descriptionRqidLink': link(jrqid, rune_name(name)), 'rune': name, 'runeType': rtype,
                  'opposingRuneRqidLink': rune_link(opp) if opp else None,
                  'minorRuneRqidLinks': [rune_link(m) for m in minors], 'isMastered': False}
        doc = make_item(rune_name(name), 'rune', system, rune_img(img), book, page, rqid=rune_rqid(name), description_html=html)
        folder = {'element': 'Elemental Runes', 'power': 'Power Runes', 'form': 'Form Runes',
                  'condition': 'Condition Runes', 'technique': 'Sorcery Techniques'}[rtype]
        P_RUNES.add(doc, folder)

# ---------------------------------------------------------------------------
# Spells
# ---------------------------------------------------------------------------
def spell_fields(traits, text):
    t = [x.lower() for x in traits]
    joined = ' '.join(t)
    rng = ''
    for k, v in (('ranged', 'ranged'), ('range', 'special'), ('touch', 'touch'), ('self', 'self')):
        if any(x.startswith(k) for x in t):
            rng = v
            if '(special)' in joined and k.startswith('range'):
                rng = 'special'
            break
    if any(x.startswith('ranged (special)') for x in t):
        rng = 'special'
    dur = ''
    for x in t:
        if x.startswith('temporal'): dur = 'temporal'; break
        if x.startswith('instant'): dur = 'instant'; break
        if x.startswith('focused'): dur = 'focused'; break
        if x.startswith('permanent'): dur = 'permanent'; break
        if x.startswith('duration'): dur = 'special'; break
    conc = 'active' if any(x.startswith('active') for x in t) else 'passive'
    ritual = any(x.startswith('ritual') for x in t)
    ench = 'enchant' in joined
    if not rng:
        rng = 'special' if ritual else ''
    return rng, dur, conc, ritual, ench

def resisted(text):
    tl = text.lower()
    if re.search(r'overcome (?:the )?(?:target|victim)[’\']?s? pow|pow vs\.? pow|resistance roll', tl):
        return 'resistanceRoll'
    return 'none'

def rune_folder(runes):
    if not runes:
        return 'Variable Rune'
    return runes[0]

COMMON_RUNE_SPELLS = ['Command Cult Spirit', 'Dismiss Magic', 'Divination', 'Extension', 'Find (substance)', 'Heal Wound',
                      'Multispell', 'Sanctify', 'Soul Sight', 'Spirit Block', 'Summon Cult Spirit', 'Warding',
                      'Discorporation', 'Far Point', 'Meditate']

def build_spells():
    rbm_rune = load('rbm_rune.json'); core_rune = load('core_rune.json')
    rbm_spirit = load('rbm_spirit.json'); core_spirit = load('core_spirit.json')
    sorc = load('core_sorc.json')
    def ok(x):
        return x['points'] is not None or any(tr.split(' ')[0] in ('Ranged', 'Touch', 'Self', 'Ritual', 'Temporal', 'Instant') for tr in x['traits'])
    def norm(n):
        return kebab(n.replace('[', '(').replace(']', ')'))
    spell_index = {}
    # ---- Rune magic: RBM is the superset; add Core-only entries
    seen = {}
    for src, lst in (('RBM', rbm_rune), ('Core', core_rune)):
        for x in lst:
            if not ok(x):
                continue
            k = norm(x['name'])
            if k in seen:
                continue
            seen[k] = (src, x)
    # duplicate names with different runes (e.g. Know Lineage) -> disambiguate
    for k, (src, x) in sorted(seen.items()):
        name = x['name'].replace('[', '(').replace(']', ')')
        pts = x['points'] or 1
        rng, dur, conc, ritual, ench = spell_fields(x['traits'], x['html'])
        tl = ' '.join(x['traits']).lower()
        stack = 'stackable' in tl and 'nonstackable' not in tl
        oneuse = 'one-use' in tl
        stat_line = ' • '.join(s for s in x['stats'])
        html = f'<p class="rqg-spell-stats"><strong>{H.escape(stat_line)}</strong></p>' + x['html']
        if x['runes']:
            html = f'<p class="rqg-spell-runes"><strong>Runes:</strong> {", ".join(x["runes"])}</p>' + html
        jdoc, jrqid = make_journal(name, html, src, x['page'], rqid=f'je..rune-spell-{k}')
        P_DESC.add(jdoc, 'Rune Spells')
        system = {'points': pts, 'castingRange': rng, 'duration': dur, 'concentration': conc,
                  'isRitual': ritual, 'isEnchantment': ench, 'resistedBy': resisted(x['html']),
                  'resistedWith': 'power', 'targetKind': 'none', 'effectTier': 'none', 'passesSpellBarriers': False,
                  'descriptionRqidLink': link(jrqid, name), 'effectRqidLink': None, 'cultId': '',
                  'runeRqidLinks': [rune_link(r) for r in x['runes'] if r in RUNE_TYPE],
                  'isStackable': stack, 'isOneUse': oneuse, 'chance': 0}
        doc = make_item(name, 'runeMagic', system, f'{IMG}/items/rune-magic.svg', src, x['page'],
                        rqid=f'i.rune-magic.{k}', description_html=html)
        doc['flags'][MODULE_ID]['runes'] = x['runes']
        doc['flags'][MODULE_ID]['points'] = pts
        P_RUNEMAGIC.add(doc, rune_folder(x['runes']))
        spell_index[('rune', k)] = doc
    # ---- Spirit magic
    seen = {}
    for src, lst in (('RBM', rbm_spirit), ('Core', core_spirit)):
        for x in lst:
            if not ok(x):
                continue
            k = norm(x['name'])
            if k not in seen:
                seen[k] = (src, x)
    for k, (src, x) in sorted(seen.items()):
        name = x['name']
        rng, dur, conc, ritual, ench = spell_fields(x['traits'], x['html'])
        stat_line = ' • '.join(x['stats'])
        html = f'<p class="rqg-spell-stats"><strong>{H.escape(stat_line)}</strong></p>' + x['html']
        jdoc, jrqid = make_journal(name, html, src, x['page'], rqid=f'je..spirit-spell-{k}')
        P_DESC.add(jdoc, 'Spirit Spells')
        pts = x['points'] or 1
        system = {'points': pts, 'castingRange': rng, 'duration': dur, 'concentration': conc,
                  'isRitual': ritual, 'isEnchantment': ench, 'resistedBy': resisted(x['html']),
                  'resistedWith': 'power', 'targetKind': 'none', 'effectTier': 'none', 'passesSpellBarriers': False,
                  'descriptionRqidLink': link(jrqid, name), 'effectRqidLink': None,
                  'isVariable': bool(x['variable']), 'spellFocus': '', 'isMatrix': False}
        doc = make_item(name, 'spiritMagic', system, f'{IMG}/items/spirit-magic.svg', src, x['page'],
                        rqid=f'i.spirit-magic.{k}', description_html=html)
        doc['flags'][MODULE_ID]['points'] = pts
        doc['flags'][MODULE_ID]['variable'] = bool(x['variable'])
        folder = 'Variable' if x['variable'] else (f'{pts} Point' + ('s' if pts != 1 else ''))
        P_SPIRIT.add(doc, folder)
        spell_index[('spirit', k)] = doc
    # ---- Sorcery (no item type in the rqg system yet -> journal entries)
    for x in sorc:
        if not ok(x):
            continue
        stat_line = ' • '.join(x['stats'])
        html = f'<p class="rqg-spell-stats"><strong>{H.escape(stat_line)}</strong></p>' + x['html']
        jdoc, jrqid = make_journal(x['name'], html, 'Core', x['page'], rqid=f'je..sorcery-{norm(x["name"])}')
        jdoc['flags'][MODULE_ID]['kind'] = 'sorcery'
        jdoc['flags'][MODULE_ID]['description'] = html
        letter = x['name'][0].upper()
        P_SORCERY.add(jdoc, f'{letter}')
    return spell_index

# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------
SKILL_ICONS = set(n[:-4] for n in os.listdir('/home/claude/rqg-src/static/assets/images/skills'))
def skill_img(name):
    k = kebab(name)
    for cand in (k, k.split('-')[0], k.replace('-lore', '')):
        if cand in SKILL_ICONS:
            return f'{IMG}/skills/{cand}.svg'
    if 'lore' in k and 'lore' in SKILL_ICONS:
        return f'{IMG}/skills/lore.svg'
    return f'{IMG}/items/skill.svg'

SPECIAL_SKILL_RQIDS = {'Dodge': 'i.skill.dodge', 'Jump': 'i.skill.jump', 'Worship': 'i.skill.worship',
                       'Move Quietly': 'i.skill.move-quietly', 'Spirit Combat': 'i.skill.spirit-combat'}
SKILLS = {}  # name -> doc

def skill_doc(skill_name, spec, category, base, html, book, page, folder):
    name = f'{skill_name} ({spec})' if spec else skill_name
    rqid = SPECIAL_SKILL_RQIDS.get(skill_name) if not spec or skill_name == 'Worship' else None
    if skill_name == 'Worship' and spec and spec != '...':
        rqid = None
    rqid = rqid or f'i.skill.{kebab(name)}'
    if rqid in ALL_ITEMS:
        return ALL_ITEMS[rqid]
    jrqid = None
    if html:
        jdoc, jrqid = make_journal(name, html, book, page, rqid=f'je..skill-{kebab(name)}')
        P_DESC.add(jdoc, 'Skills')
    system = {'canGetExperience': True, 'hasExperience': False,
              'descriptionRqidLink': link(jrqid, name) if jrqid else None,
              'category': category, 'skillName': skill_name, 'specialization': spec,
              'baseChance': base, 'gainedChance': 0, 'runeRqidLinks': [], 'categoryMod': 0, 'chance': 0}
    doc = make_item(name, 'skill', system, skill_img(skill_name), book, page, rqid=rqid, description_html=html)
    P_SKILLS.add(doc, *folder)
    SKILLS[name] = doc
    return doc

CAT_LABEL = {'agility': 'Agility', 'communication': 'Communication', 'knowledge': 'Knowledge', 'magic': 'Magic',
             'manipulation': 'Manipulation', 'perception': 'Perception', 'stealth': 'Stealth',
             'meleeWeapons': 'Melee Weapons', 'missileWeapons': 'Missile Weapons', 'shields': 'Shields',
             'naturalWeapons': 'Natural Weapons', 'otherSkills': 'Other'}

LANGUAGES = ['Boatspeech', 'Dara Happan', 'Esrolian', 'Heortling', 'Old Pavic', 'New Pelorian', 'Praxian',
             'Pure Horse Tongue', 'Tarshite', 'Tradetalk', 'Aldryami', 'Auld Wyrmish', 'Beastspeech', 'Darktongue',
             'Earthtongue', 'Firespeech', 'Mostali', 'Seatongue', 'Spiritspeech', 'Stormspeech']
SCRIPTS = ['Theyalan', 'New Pelorian', 'Dara Happan', 'Auld Wyrmish', 'Darktongue', 'Mostali', 'Aldryami']

def base_num(b):
    m = re.match(r'^(\d+)', b)
    return int(m.group(1)) if m else 0

def build_skills():
    skills = load('core_skills.json')
    for s in skills:
        name, base, cat = s['name'], s['base'], s['category']
        if name in ('Melee Weapon', 'Missile Weapon', 'Shield'):
            # generic weapon-skill rules: keep as a journal; weapon skills come from the weapon tables
            jdoc, _ = make_journal(f'{name} (all)', s['html'], 'Core', s['page'], rqid=f'je..skill-{kebab(name)}-all')
            P_DESC.add(jdoc, 'Skills')
            continue
        html = s['html']
        note = ''
        if '/' in base:
            note = f'<p><em>Base chance: {base} (the first value applies to your own homeland/culture, the second to others).</em></p>'
        elif '×' in base:
            note = f'<p><em>Base chance: {base} (calculated by the system from the adventurer’s DEX).</em></p>'
        html = note + html
        m = re.match(r'^(.*?)\s*\(([^)]*)\)$', name)
        spec = ''
        skill_name = name
        if m:
            skill_name, spec = m.group(1), m.group(2)
            spec = {'deity': '...', 'Species': '...', 'Deity': '...'}.get(spec, spec)
        if name in ('Speak Own Language', 'Speak Other Language'):
            skill_doc(name, '', cat, base_num(base), html, 'Core', s['page'], ('Communication', 'Languages'))
            continue
        if skill_name in ('Ride', 'Customs', 'Craft', 'Read/Write', 'Play Instrument', 'Homeland Lore', 'Cult Lore', 'Elder Race Lore'):
            spec = spec or '...'
        if skill_name == 'Worship':
            spec = '...'
        folder = (CAT_LABEL[cat], 'Lore') if 'Lore' in skill_name else (CAT_LABEL[cat],)
        skill_doc(skill_name, spec, cat, base_num(base), html, 'Core', s['page'], folder)
    # languages
    for lang in LANGUAGES:
        skill_doc('Speak', lang, 'communication', 0, None, 'Core', 172, ('Communication', 'Languages'))
    for sc in SCRIPTS:
        skill_doc('Read/Write', sc, 'knowledge', 0, None, 'Core', 182, ('Knowledge', 'Read-Write'))

# ---------------------------------------------------------------------------
# Weapons
# ---------------------------------------------------------------------------
WEAPON_ICONS = set(n[:-4] for n in os.listdir('/home/claude/rqg-src/static/assets/images/weapons'))
def weapon_img(name, hands, kind):
    n = name.lower()
    pick = None
    table = [('crossbow', 'crossbow'), ('arbalest', 'crossbow'), ('bow', 'bowman'), ('sling', 'sling'), ('atlatl', 'atlatl'),
             ('amentum', 'atlatl'), ('javelin', 'javelin'), ('dart', 'dart'), ('lasso', 'lasso'), ('net', 'net'),
             ('quarterstaff', 'quarterstaff'), ('staff', 'quarterstaff'), ('sickle', 'sickle'), ('knife', 'knife'),
             ('dagger', 'knife'), ('cestus', 'cestus'), ('claw', 'claw'), ('fist', 'fist'), ('glove', 'fist'),
             ('knuckle', 'fist'), ('wrist', 'fist'), ('grapple', 'grab'), ('kick', 'kick'), ('boot', 'kick'),
             ('rock', 'rock'), ('axe', '2h-axe' if hands == 2 else '1h-axe'), ('hatchet', '1h-axe'), ('pick', '1h-axe'),
             ('halberd', '2h-axe'), ('falx', '2h-axe'), ('moon blade', '2h-axe'),
             ('maul', '2h-hammer'), ('hammer', '2h-hammer' if hands == 2 else '1h-warhammer'), ('mace', '2h-mace' if hands == 2 else '1h-mace'),
             ('club', '1h-mace'), ('singlestick', '1h-mace'), ('pike', '2h-spear'), ('lance', '1h-spear'),
             ('spear', '2h-spear' if hands == 2 else '1h-spear'), ('trident', '2h-spear'), ('fork', '2h-spear'),
             ('greatsword', '2h-sword'), ('rhomphaia', '2h-sword'), ('sword', '2h-sword' if hands == 2 else '1h-sword'),
             ('kopis', '1h-sword'), ('rapier', '1h-sword'), ('broadsword', '1h-sword'), ('shortsword', '1h-sword'),
             ('shield', 'medium-shield'), ('whip', 'lasso'), ('chain', 'lasso'), ('bola', 'hunting-bolas'), ('boomerang', 'dart'),
             ('star', 'dart'), ('ring', 'dart'), ('spike', 'dart'), ('blowgun', 'dart')]
    for k, v in table:
        if k in n and v in WEAPON_ICONS:
            pick = v
            break
    return f'{IMG}/weapons/{pick}.svg' if pick else f'{IMG}/items/weapon.svg'

TYPE_MANEUVERS = {
    'C': [('Bash', 'crush')], 'S': [('Cut', 'slash')], 'I': [('Thrust', 'impale')],
    'CT': [('Cut', 'slash'), ('Thrust', 'impale')], 'H': [('Hit', 'crush')], 'I or S': [('Thrust', 'impale'), ('Cut', 'slash')],
}

def num(v, default=0):
    m = re.search(r'-?\d+(?:\.\d+)?', (v or '').replace('–', '-'))
    return float(m.group(0)) if m else default

def enc_val(v):
    v = (v or '').strip()
    m = re.match(r'^\((\d+)\)', v)
    if m:
        return round(1 / int(m.group(1)), 3)
    if v in ('—', '', 'Var.'):
        return 0
    return num(v)

def clean_damage(d):
    d = (d or '').replace('–', '-').replace('*', '').replace('†', '').strip()
    if d in ('—', '-', '', 'Special'):
        return ''
    d = d.replace('+½db', '').replace('+db', '').replace('½db', '').strip()
    d = re.sub(r'\s*Arm$', '', d)
    if d.startswith('+'):
        d = d[1:]
    return d

def parse_price(t):
    if not t:
        return 0
    t = t.replace(',', '')
    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:[–-]\s*\d+\s*)?(L|C|W|B)\b', t)
    if not m:
        return 0
    v = float(m.group(1))
    return {'L': v, 'C': v / 10, 'W': v * 20, 'B': v / 10}[m.group(2)]

def weapon_key(name):
    n = name.lower().replace('(1h)', '').replace('(2h)', '')
    n = re.sub(r'[^a-z ]', ' ', n)
    toks = sorted(t for t in n.split() if t not in ('or', 'of', 'the'))
    return ' '.join(toks)

def skill_cat_name(cat):
    c = cat.strip().replace('(2H', '(2H)').replace('(2H))', '(2H)')
    m = re.match(r'^(.*?),\s*(One|Two)-handed\s*\((1H|2H)\)$', c)
    if m:
        return f'{m.group(3)} {m.group(1)}'
    m = re.match(r'^(.*?)\s*\((1H|2H)\)$', c)
    if m:
        return f'{m.group(2)} {m.group(1)}'
    return c

NATURAL = {'Fist', 'Kick', 'Grapple'}

def build_weapons():
    we = load('we_weapons.json')
    desc = {weapon_key(d['label']): d for d in we['desc']}
    weapons = OrderedDict()   # canonical name -> data
    def canon(name):
        n = name.strip()
        m = re.match(r'^(.*?),\s*(.*)$', n)
        if m and m.group(1) in ('Spear', 'Pick-axe', 'Club', 'Hammer', 'Mace', 'Dagger', 'Knife', 'Bow', 'Crossbow',
                                'Cestus', 'Item', 'Boomerang', 'Dart', 'Rock', 'Spike', 'Star', 'Ring', 'Net', 'Axe'):
            n = f'{m.group(2)} {m.group(1)}'.replace('Throwing Axe', 'Throwing Axe')
        return n.strip()
    for row in we['melee'] + we['missile']:
        nm = canon(row['name'])
        if row['kind'] == 'missile' and nm == 'Combat Net':
            nm = 'Combat Net'
        w = weapons.setdefault(nm, {'name': nm, 'rows': []})
        w['rows'].append(row)
    out = []
    for nm, w in weapons.items():
        usage = {}
        default_usage = None
        hp = enc = 0; length = ''
        system_extra = {}
        type_codes = []
        for row in w['rows']:
            cat = row['cat'].strip()
            skill_base = int(num(row['base'])) if num(row['base']) else 0
            group = row.get('group') or ''
            if row['kind'] == 'melee':
                hands = 2 if '(2H' in cat or cat in ('Quarterstaff', 'Lasso (2H)') or 'Pole' in group or cat in ('Pole-axe', 'Lasso') else 1
                ukey = 'twoHand' if hands == 2 else 'oneHand'
                scat = 'naturalWeapons' if cat in NATURAL else 'meleeWeapons'
            else:
                hands = 2 if any(k in cat for k in ('Bow', 'Crossbow', 'Staff Sling', 'Blowgun')) else 1
                ukey = 'missile'
                scat = 'missileWeapons'
            sk_cat = skill_cat_name(cat)
            sk_spec = nm if weapon_key(nm) != weapon_key(sk_cat) else ''
            sk = skill_doc(sk_cat, sk_spec, scat, skill_base, None, 'WE', row['page'],
                           (CAT_LABEL[scat], sk_cat))
            maneuvers = [{'name': n, 'damageType': dt, 'description': ''} for n, dt in TYPE_MANEUVERS.get(row['type'].strip(), [])]
            if ukey == 'missile':
                maneuvers = [{'name': 'Shoot' if any(k in cat for k in ('Bow', 'Crossbow', 'Sling', 'Blowgun', 'Atlatl')) else 'Throw',
                              'damageType': 'crush' if row['type'].strip() == 'C' else 'impale', 'description': ''}]
            elif row['type'].strip() not in ('—',) and cat not in NATURAL:
                maneuvers.append({'name': 'Parry', 'damageType': 'parry', 'description': ''})
            if cat == 'Grapple':
                maneuvers = [{'name': 'Grapple', 'damageType': 'special', 'description': ''}]
            u = {'skillRqidLink': link(sk['flags']['rqg']['documentRqidFlags']['id'], sk['name']),
                 'combatManeuvers': maneuvers, 'damage': clean_damage(row['damage']),
                 'minStrength': int(num(row['str'])) if num(row['str']) else 0,
                 'minDexterity': int(num(row['dex'])) if num(row['dex']) else 0}
            if ukey != 'missile':
                u['strikeRank'] = int(num(row.get('sr'))) if row.get('sr', '').strip() not in ('', '—') else 0
            else:
                u['strikeRank'] = 0
            if ukey in usage and ukey == 'oneHand':
                ukey = 'offHand'
            usage[ukey] = u
            default_usage = default_usage or ukey
            hp = max(hp, int(num(row['hp']))) if row['hp'].strip() not in ('—', 'Arm', 'Leg', 'SIZ', '') else hp
            enc = enc or enc_val(row['enc'])
            type_codes.append(row['type'].strip())
            if row['kind'] == 'missile':
                rate = row['rate'].replace('‡', '').strip()
                system_extra['rate'] = {'S/MR': 0, '1/MR': 1, '1/2R': 2, '1/3R': 3, '1/4R': 4, '1/5R': 5, '2×S/MR': 0}.get(rate, 0)
                system_extra['range'] = int(num(row['range'])) if row['range'].strip() not in ('—', '') and not row['range'].strip().startswith('+') else 0
                if any(k in cat for k in ('Bow', 'Crossbow', 'Sling', 'Blowgun')):
                    system_extra['isProjectileWeapon'] = True
                elif 'Atlatl' in cat:
                    system_extra['isRangedWeapon'] = True
                else:
                    system_extra['isThrownWeapon'] = True
            else:
                length = row.get('length', '')
        empty_usage = {'skillRqidLink': None, 'combatManeuvers': [], 'damage': '', 'minStrength': 0, 'minDexterity': 0, 'strikeRank': 0}
        full_usage = {k: usage.get(k, copy.deepcopy(empty_usage)) for k in ('oneHand', 'offHand', 'twoHand', 'missile')}
        d = desc.get(weapon_key(nm)) or desc.get(weapon_key(w['rows'][0]['name']))
        dtext = d['text'] if d else ''
        price = parse_price(re.search(r'Price:\s*(.*)$', dtext).group(1)) if 'Price:' in dtext else 0
        rows_html = ''.join(
            f'<tr><td>{H.escape(skill_cat_name(r["cat"]))}</td><td>{H.escape(r["base"])}%</td><td>{H.escape(r["str"])}/{H.escape(r["dex"])}</td>'
            f'<td>{H.escape(r["damage"])}</td><td>{H.escape(r["hp"])}</td><td>{H.escape(r["enc"])}</td>'
            f'<td>{H.escape(r.get("sr") or r.get("rate") or "")}</td><td>{H.escape(r.get("length") or r.get("range") or "")}</td><td>{H.escape(r["type"])}</td></tr>'
            for r in w['rows'])
        table = ('<table class="rqg-table"><tr><th>Skill</th><th>Base</th><th>STR/DEX</th><th>Damage</th><th>HP</th><th>ENC</th>'
                 '<th>SR/Rate</th><th>Length/Range</th><th>Type</th></tr>' + rows_html + '</table>')
        html = (f'<p>{H.escape(dtext)}</p>' if dtext else '') + table
        group = w['rows'][0].get('group') or ''
        kind = w['rows'][0]['kind']
        is_nat = w['rows'][0]['cat'].strip() in NATURAL
        system = {'physicalItemType': 'unique', 'quantity': 1, 'description': html, 'gmNotes': '', 'location': '',
                  'isContainer': False, 'attunedTo': '', 'encumbrance': enc, 'equippedStatus': 'carried',
                  'price': {'real': price, 'estimated': price},
                  'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False}, 'boundSpiritActorUuids': [], 'matrixSpells': [],
                  'usage': full_usage, 'defaultUsage': default_usage,
                  'hitPoints': {'value': hp, 'max': hp}, 'hitPointLocation': '', 'isNatural': is_nat,
                  'rate': 0, 'range': 0, 'isProjectile': False, 'isProjectileWeapon': False, 'isThrownWeapon': False,
                  'isRangedWeapon': False, 'projectileId': ''}
        if is_nat:
            system['hitPointLocation'] = 'Right Leg' if 'Kick' in w['rows'][0]['cat'] or 'Boot' in nm else ('Right Arm' if nm in ('Fist', 'Grapple') else '')
            if system['hitPointLocation']:
                system['hitPoints'] = {'value': None, 'max': None}
        system.update(system_extra)
        hands = 2 if 'twoHand' in usage and 'oneHand' not in usage else 1
        doc = make_item(nm, 'weapon', system, weapon_img(nm, hands, kind), 'WE', w['rows'][0]['page'],
                        description_html=html)
        doc['flags'][MODULE_ID]['damage'] = ', '.join(sorted(set(u['damage'] for u in usage.values() if u['damage'])))
        top = 'Natural Weapons' if is_nat else ('Missile Weapons' if kind == 'missile' and 'oneHand' not in usage and 'twoHand' not in usage else 'Melee Weapons')
        sub = {'Javelins, Spears & Darts': 'Javelins & Darts'}.get(group, group)
        P_WEAPONS.add(doc, top, sub if top != 'Natural Weapons' else None)
        out.append(doc)
    # shields
    for row in we['shields']:
        names = [row['name']]
        m = re.match(r'^(.*?),\s*(.*?),?\s*or\s+(.*)$', row['name'])
        if m:
            names = [m.group(1), m.group(2), m.group(3)]
        elif ' or ' in row['name']:
            names = [x.strip() for x in row['name'].split(' or ')]
        for n in names:
            size = row['size'].strip()
            if size == 'Worn':
                nm = 'Shield Apron'
            else:
                nm = f'{n.strip()} Shield, {size}'
            sk_name = f'{size} Shield' if size not in ('Worn',) else None
            if size == 'Extra-Large':
                sk_name = 'Large Shield'
            usage = {}
            if sk_name:
                sk = skill_doc(sk_name, '', 'shields', int(num(row['base'])), None, 'WE', row['page'], ('Shields',))
                dmg = clean_damage(row['damage'])
                man = [{'name': 'Parry', 'damageType': 'parry', 'description': ''}]
                if dmg:
                    man.insert(0, {'name': 'Bash', 'damageType': {'C': 'crush', 'S': 'slash', 'I': 'impale'}.get(row['type'].strip(), 'crush'), 'description': ''})
                usage['offHand'] = {'skillRqidLink': link(sk['flags']['rqg']['documentRqidFlags']['id'], sk['name']),
                                    'combatManeuvers': man, 'damage': dmg,
                                    'minStrength': int(num(row['str'])) if num(row['str']) > 0 else 0, 'minDexterity': 0,
                                    'strikeRank': int(num(row['sr'])) if row['sr'].strip() not in ('—', '') else 0}
            empty_usage = {'skillRqidLink': None, 'combatManeuvers': [], 'damage': '', 'minStrength': 0, 'minDexterity': 0, 'strikeRank': 0}
            full_usage = {k: usage.get(k, copy.deepcopy(empty_usage)) for k in ('oneHand', 'offHand', 'twoHand', 'missile')}
            label_try = [f'{n.strip()} Shield, {size}', 'Apron' if size == 'Worn' else '']
            d = None
            for lt in label_try:
                d = desc.get(weapon_key(lt)) if lt else None
                if d:
                    break
            dtext = d['text'] if d else ''
            price = parse_price(re.search(r'Price:\s*(.*)$', dtext).group(1)) if 'Price:' in dtext else 0
            hp = int(num(row['hp']))
            table = (f'<table class="rqg-table"><tr><th>Size</th><th>Base</th><th>STR</th><th>HP</th><th>Damage</th><th>ENC</th><th>SR</th><th>Type</th></tr>'
                     f'<tr><td>{H.escape(size)}</td><td>{H.escape(row["base"])}</td><td>{H.escape(row["str"])}</td><td>{H.escape(row["hp"])}</td>'
                     f'<td>{H.escape(row["damage"])}</td><td>{H.escape(row["enc"])}</td><td>{H.escape(row["sr"])}</td><td>{H.escape(row["type"])}</td></tr></table>')
            html = (f'<p>{H.escape(dtext)}</p>' if dtext else '') + table
            system = {'physicalItemType': 'unique', 'quantity': 1, 'description': html, 'gmNotes': '', 'location': '',
                      'isContainer': False, 'attunedTo': '', 'encumbrance': enc_val(row['enc']), 'equippedStatus': 'carried',
                      'price': {'real': price, 'estimated': price},
                      'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False}, 'boundSpiritActorUuids': [], 'matrixSpells': [],
                      'usage': full_usage, 'defaultUsage': 'offHand' if usage else None,
                      'hitPoints': {'value': abs(hp), 'max': abs(hp)}, 'hitPointLocation': '', 'isNatural': False,
                      'rate': 0, 'range': 0, 'isProjectile': False, 'isProjectileWeapon': False, 'isThrownWeapon': False,
                      'isRangedWeapon': False, 'projectileId': ''}
            img = f'{IMG}/weapons/' + {'Small': 'small-shield', 'Hand': 'small-shield', 'Medium': 'medium-shield'}.get(size, 'large-shield') + '.svg'
            doc = make_item(nm, 'weapon', system, img, 'WE', row['page'], description_html=html)
            P_WEAPONS.add(doc, 'Shields')
    # projectiles (arrows, bolts, sling stones) from the labelled entries on p76-77
    for d in we['desc']:
        if d['page'] in (76, 77) and d['label'] in ('Alchemical', 'Barbed', 'Blunt', 'Broadhead', 'Bullet', 'Pitch-covered', 'Stone', 'Target'):
            nm = f'Arrow, {d["label"]}' if d['label'] not in ('Bullet', 'Stone') else f'Sling {d["label"]}'
            price = parse_price(re.search(r'Price:\s*(.*)$', d['text']).group(1)) if 'Price:' in d['text'] else 0
            system = {'physicalItemType': 'consumable', 'quantity': 20 if 'Arrow' in nm else 10, 'description': f'<p>{H.escape(d["text"])}</p>',
                      'gmNotes': '', 'location': '', 'isContainer': False, 'attunedTo': '', 'encumbrance': 0.05,
                      'equippedStatus': 'carried', 'price': {'real': price, 'estimated': price},
                      'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False}, 'boundSpiritActorUuids': [], 'matrixSpells': [],
                      'usage': {k: {'skillRqidLink': None, 'combatManeuvers': [], 'damage': '', 'minStrength': 0, 'minDexterity': 0, 'strikeRank': 0} for k in ('oneHand', 'offHand', 'twoHand', 'missile')},
                      'defaultUsage': None, 'hitPoints': {'value': 0, 'max': 0}, 'hitPointLocation': '', 'isNatural': False,
                      'rate': 0, 'range': 0, 'isProjectile': True, 'isProjectileWeapon': False, 'isThrownWeapon': False,
                      'isRangedWeapon': False, 'projectileId': ''}
            img = f'{IMG}/weapons/' + ('arrows.svg' if 'Arrow' in nm else 'sling-stones.svg')
            doc = make_item(nm, 'weapon', system, img, 'WE', d['page'], description_html=system['description'])
            P_WEAPONS.add(doc, 'Ammunition')
    return out

# ---------------------------------------------------------------------------
# Armor
# ---------------------------------------------------------------------------
HUMANOID = ['head', 'left-arm', 'right-arm', 'chest', 'abdomen', 'left-leg', 'right-leg']
HL_NAME = {'head': 'Head', 'left-arm': 'Left Arm', 'right-arm': 'Right Arm', 'chest': 'Chest', 'abdomen': 'Abdomen', 'left-leg': 'Left Leg', 'right-leg': 'Right Leg'}
def loc_links(rng):
    rng = rng.replace('-', '–')
    m = {'19–20': ['head'], '13–18': ['left-arm', 'right-arm'], '12': ['chest'], '9–12': ['chest', 'abdomen'],
         '9–11': ['abdomen'], '1–11': ['abdomen', 'left-leg', 'right-leg'], '1–8': ['left-leg', 'right-leg']}.get(rng, [])
    return [link(f'i.hit-location.{k}', HL_NAME[k]) for k in m]

ARMOR_ICONS = set(n[:-4] for n in os.listdir('/home/claude/rqg-src/static/assets/images/armor'))
def armor_img(t):
    t = t.lower()
    for k, v in (('hood', 'hood'), ('hat', 'broad-brimmed-hat'), ('cap', 'open-helmet'), ('composite', 'composite-helmet'),
                 ('open helm', 'open-helmet'), ('closed helm', 'closed-helmet'), ('full helm', 'full-helmet'), ('sleeve', 'vambraces'),
                 ('vambrace', 'vambraces'), ('cuirass', 'cuirass'), ('linothorax', 'jacket'), ('hauberk', 'hauberk'),
                 ('segmented', 'long-hauberk'), ('skirt', 'skirt'), ('pants', 'pants'), ('greaves', 'greaves')):
        if k in t and v in ARMOR_ICONS:
            return f'{IMG}/armor/{v}.svg'
    return f'{IMG}/items/armor.svg'

def build_armor():
    rows = load('we_armor.json')
    we = load('we_weapons.json')
    desc = {weapon_key(d['label']): d for d in we['desc'] if 80 <= d['page'] <= 92}
    for r in rows:
        mat = r['material'].replace('*', '').strip()
        typ = r['type'].strip()
        rest = ' '.join(r.get(k, '') for k in ('hitloc', 'absorbs', 'enc', 'cost', 'mq')).strip()
        m = re.match(r'^(?:(?P<sp>[A-Za-z ,]+?)\s+)?(?P<loc>\d+(?:[–-]\d+)?)\s+(?P<abs>\d+)\s+(?P<enc>\(?\d+\)?\*?)\s+(?P<cost>\d+)\s*(?P<mq>[–+-]?\d+%?)?', rest)
        if not m:
            print('ARMOR?', r)
            continue
        sp = (m.group('sp') or '').strip()
        name = f'{mat} {typ}' if mat.lower() not in typ.lower() else typ
        if r.get('nonhuman'):
            name += f' ({sp})'
        absorbs = int(m.group('abs'))
        enc = enc_val(m.group('enc').replace('*', ''))
        cost = float(m.group('cost'))
        mq = m.group('mq') or '0'
        mqv = int(num(mq.replace('–', '-'))) if mq not in ('0', '') else 0
        d = desc.get(weapon_key(f'{typ}, {mat}')) or desc.get(weapon_key(f'{mat} {typ}')) or desc.get(weapon_key(typ))
        dtext = d['text'] if d else ''
        table = ('<table class="rqg-table"><tr><th>Material</th><th>Type</th><th>Hit Locations</th><th>Absorbs</th><th>ENC</th><th>Cost</th><th>Move Quietly</th></tr>'
                 f'<tr><td>{H.escape(mat)}</td><td>{H.escape(typ)}</td><td>{m.group("loc")}</td><td>{absorbs}</td><td>{H.escape(m.group("enc"))}</td><td>{cost:g} L</td><td>{H.escape(mq)}</td></tr></table>')
        html = (f'<p>{H.escape(dtext)}</p>' if dtext else '') + table + (f'<p><em>Fitted for: {H.escape(sp)}.</em></p>' if sp else '')
        system = {'physicalItemType': 'unique', 'quantity': 1, 'description': html, 'gmNotes': '', 'location': '',
                  'isContainer': False, 'attunedTo': '', 'encumbrance': enc, 'equippedStatus': 'carried',
                  'price': {'real': cost, 'estimated': cost},
                  'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False}, 'boundSpiritActorUuids': [], 'matrixSpells': [],
                  'size': 0, 'hitLocationRqidLinks': loc_links(m.group('loc')), 'namePrefix': '', 'armorType': typ,
                  'material': mat, 'absorbs': absorbs, 'moveQuietlyPenalty': mqv}
        doc = make_item(name, 'armor', system, armor_img(typ), 'WE', r['page'], description_html=html)
        P_ARMOR.add(doc, 'Nonhuman Armor' if r.get('nonhuman') else (r.get('group') or 'Other'))

# ---------------------------------------------------------------------------
# Gear
# ---------------------------------------------------------------------------
GEAR_SECTIONS = {'Clothing', 'Jewelry', 'Cosmetics', 'Tools', 'Instruments', 'Toys & Games', 'Food and Drink', 'Herbs and Plants',
                 'Exotic Raw Materials', 'Household Goods', 'Trinkets', 'Adventuring Gear', 'Riding Gear', 'Mobile Dwellings',
                 'War Gear', 'Vehicles', 'Chariots', 'Watercraft', 'Minor Enchantments', 'Fuels', 'Pottery', 'Masterwork Items'}
GEAR_SKIP = {'Armor', 'Skills', 'Languages', 'Magic', 'Purification', 'Casting', 'Finishing', 'Enchanting', 'Binding a Spirit',
             'POW Storage', 'Beam', 'Capacity', 'Crew', 'Draft', 'Freeboard', 'Hull', 'Hull Quality', 'Length', 'Name',
             'Seaworthiness', 'Structure Points', 'Destitute', 'Poor', 'Free', 'Noble', 'Petty King', 'Example'}
GEAR_ICONS = set(n.rsplit('.', 1)[0] for n in os.listdir('/home/claude/rqg-src/static/assets/images/gear'))
def gear_img(name, sec):
    n = name.lower()
    for k, v in (('cloak', 'cloak'), ('robe', 'robe'), ('dress', 'dress'), ('tunic', 'clothes'), ('skirt', 'clothes'),
                 ('ring', 'ring'), ('necklace', 'pearl-necklace'), ('torc', 'pearl-necklace'), ('collar', 'pearl-necklace'),
                 ('rope', 'rope-coil'), ('lantern', 'lantern'), ('torch', 'primitive-torch'), ('lamp', 'magic-lamp'),
                 ('blanket', 'blanket'), ('saddle', 'saddle'), ('bridle', 'horse-head'), ('bag', 'gym-bag'), ('pack', 'knapsack'),
                 ('quiver', 'quiver'), ('lyre', 'lyre'), ('kithara', 'lyre'), ('drum', 'djembe'), ('hammer', 'hammer-break'),
                 ('scroll', 'scroll-quill'), ('papyrus', 'folded-paper'), ('parchment', 'folded-paper'), ('writing', 'scroll-quill'),
                 ('bowl', 'bowl'), ('cup', 'jeweled-chalice'), ('horn', 'beer-horn'), ('beer', 'beer-stein'), ('ale', 'beer-stein'),
                 ('mask', 'domino-mask'), ('potion', 'health-capsule'), ('crystal', 'crystal-shine'), ('gem', 'crystal-shine'),
                 ('holy', 'holy-symbol'), ('idol', 'colombian-statue'), ('statue', 'colombian-statue'), ('grapnel', 'grapple'),
                 ('crowbar', 'crowbar'), ('herb', 'pill'), ('pill', 'pill'), ('calendar', 'calendar'), ('bolas', 'hunting-bolas')):
        if k in n and v in GEAR_ICONS:
            ext = 'webp' if v in ('bolg', 'clack', 'lunar') else 'svg'
            return f'{IMG}/gear/{v}.{ext}'
    if sec == 'Clothing' and 'clothes' in GEAR_ICONS:
        return f'{IMG}/gear/clothes.svg'
    return f'{IMG}/items/gear.svg'

def gear_enc(text):
    m = re.search(r'ENC\s*:?\s*\((\d+)\)', text)
    if m:
        return round(1 / int(m.group(1)), 3)
    m = re.search(r'ENC\s*:?\s*(\d+(?:\.\d+)?)', text)
    if m:
        return float(m.group(1))
    return 0

def build_gear():
    gear = load('we_gear.json')
    seen = set()
    for g in gear:
        sec = g['sec'] or ''
        name = g['name'].strip()
        if name in GEAR_SKIP or len(name) > 60:
            continue
        if not (g['price_text'] or sec in GEAR_SECTIONS):
            continue
        if sec in ('Watercraft',) and g['sub'] == 'Explanation of Headings':
            continue
        key = kebab(name)
        if key in seen:
            key = kebab(f'{name} {g["sub"] or sec}')
            name = f'{name} ({g["sub"] or sec})'
        if key in seen:
            continue
        seen.add(key)
        price = parse_price(g['price_text'])
        html = f'<p>{H.escape(g["text"])}</p>'
        consumable = sec in ('Food and Drink', 'Herbs and Plants', 'Cosmetics', 'Fuels')
        system = {'physicalItemType': 'consumable' if consumable else 'unique', 'quantity': 1, 'description': html,
                  'gmNotes': '', 'location': '', 'isContainer': any(k in name.lower() for k in ('bag', 'sack', 'basket', 'pouch', 'purse', 'chest', 'saddlebag', 'pack')),
                  'attunedTo': '', 'encumbrance': gear_enc(g['text']), 'equippedStatus': 'carried',
                  'price': {'real': price, 'estimated': price},
                  'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False}, 'boundSpiritActorUuids': [], 'matrixSpells': []}
        doc = make_item(name, 'gear', system, gear_img(name, sec), 'WE', g['page'], rqid=f'i.gear.{key}', description_html=html)
        doc['flags'][MODULE_ID]['priceText'] = g['price_text']
        sub = g['sub'] if g['sub'] and g['sub'] not in ('Prices', 'Explanation of Headings') else None
        P_GEAR.add(doc, sec or 'Miscellaneous', sub)

# ---------------------------------------------------------------------------
# Passions
# ---------------------------------------------------------------------------
PASSION_IMG = set(n[:-4] for n in os.listdir('/home/claude/rqg-src/static/assets/images/passion'))
def build_passions(misc):
    for p in misc['passions']:
        m = re.match(r'^(\w+)(?:\s*\((.*)\))?$', p['name'])
        passion, subject = m.group(1), m.group(2) or ''
        subject = '' if subject in ('Deity', 'Type or Individual', 'Group or Individual') else subject
        name = f'{passion} ({subject})' if subject else passion
        img = f'{IMG}/passion/{passion.lower()}.svg' if passion.lower() in PASSION_IMG else f'{IMG}/items/passion.svg'
        system = {'canGetExperience': True, 'hasExperience': False, 'chance': 60, 'passion': passion, 'subject': subject,
                  'description': tidy(p['html']), 'gmNotes': ''}
        doc = make_item(name, 'passion', system, img, 'Core', p['page'], rqid=f'i.passion.{kebab(passion)}', description_html=p['html'])
        P_PASSIONS.add(doc)

# ---------------------------------------------------------------------------
# Cults
# ---------------------------------------------------------------------------
def build_cults(misc, spell_index):
    cult_runes = load('cult_runes.json')
    common = [spell_index.get(('rune', kebab(n))) for n in COMMON_RUNE_SPELLS]
    common = [c for c in common if c]
    for c in misc['cults']:
        name = c['name']
        deity = re.sub(r'^The\s+', '', name).replace(' the Butcher', '')
        runes = cult_runes.get(deity) or cult_runes.get(name) or []
        fields = c['fields']
        holy = fields.get('Holy Days', '')
        html = f'<p><strong>{H.escape(c["epithet"] or "")}</strong></p>' + c['html'] if c['epithet'] else c['html']
        jdoc, jrqid = make_journal(name, html, 'Core', c['page'], rqid=f'je..cult-{kebab(name)}')
        P_DESC.add(jdoc, 'Cults')
        # special rune magic list -> links
        special = []
        rm = fields.get('Rune Magic', '')
        mm = re.search(r'Special Rune Magic:\s*(.*?)(?:Enchantments:|$)', rm)
        names = []
        if mm:
            names = [x.strip(' .') for x in re.split(r',|\band\b', re.sub(r'\([^)]*\)', '', mm.group(1))) if x.strip(' .')]
        for n in names:
            d = spell_index.get(('rune', kebab(n)))
            if d:
                special.append(link(d['flags']['rqg']['documentRqidFlags']['id'], d['name']))
        system = {'deity': deity, 'descriptionRqidLink': link(jrqid, name), 'runePoints': {'value': 0, 'max': 0},
                  'holyDays': holy, 'gifts': '', 'geases': '',
                  'runeRqidLinks': [rune_link(r) for r in runes if r in RUNE_TYPE],
                  'commonRuneMagicRqidLinks': [link(d['flags']['rqg']['documentRqidFlags']['id'], d['name']) for d in common] + special,
                  'joinedCults': [{'cultName': name, 'tagline': c['epithet'] or '', 'rank': 'initiate'}]}
        doc = make_item(name, 'cult', system, f'{IMG}/items/cult.svg', 'Core', c['page'], rqid=f'i.cult.{kebab(deity)}', description_html=html)
        doc['flags'][MODULE_ID]['runes'] = runes
        P_CULTS.add(doc)

# ---------------------------------------------------------------------------
# Actors (pregenerated adventurers and their companions)
# ---------------------------------------------------------------------------
QUAD = {'Right Hind Leg': ('right-hind-leg', 'limb', 'Hindquarters'), 'Left Hind Leg': ('left-hind-leg', 'limb', 'Hindquarters'),
        'Hindquarters': ('hindquarter', 'abdomen', ''), 'Forequarters': ('forequarter', 'chest', ''),
        'Right Fore Leg': ('right-foreleg', 'limb', 'Forequarters'), 'Left Fore Leg': ('left-foreleg', 'limb', 'Forequarters'),
        'Right Front Leg': ('right-foreleg', 'limb', 'Forequarters'), 'Left Front Leg': ('left-foreleg', 'limb', 'Forequarters'),
        'Head': ('head', 'head', '')}
HUM = {'Right Leg': ('right-leg', 'limb', 'Abdomen'), 'Left Leg': ('left-leg', 'limb', 'Abdomen'), 'Abdomen': ('abdomen', 'abdomen', ''),
       'Chest': ('chest', 'chest', ''), 'Right Arm': ('right-arm', 'limb', 'Chest'), 'Left Arm': ('left-arm', 'limb', 'Chest'), 'Head': ('head', 'head', '')}
CHAR_KEYS = {'STR': 'strength', 'CON': 'constitution', 'SIZ': 'size', 'DEX': 'dexterity', 'INT': 'intelligence', 'POW': 'power', 'CHA': 'charisma'}
CAT_FROM_LABEL = {'Agility': 'agility', 'Communication': 'communication', 'Knowledge': 'knowledge', 'Magic': 'magic',
                  'Manipulation': 'manipulation', 'Perception': 'perception', 'Stealth': 'stealth'}

def embed(actor_id, item, sort, overrides=None):
    it = copy.deepcopy(item)
    old = it['_id']
    it['_id'] = stable_id('embedded', actor_id, it['flags']['rqg']['documentRqidFlags']['id'], it['name'])
    it['_key'] = f'!actors.items!{actor_id}.{it["_id"]}'
    it.pop('folder', None)
    it['sort'] = sort
    it['_stats'] = stats()
    it['_stats']['compendiumSource'] = f'Compendium.{MODULE_ID}.{PACK_OF.get(old, "")}.Item.{old}' if PACK_OF.get(old) else None
    if overrides:
        deep_update(it, overrides)
    return it

def deep_update(d, u):
    for k, v in u.items():
        if isinstance(v, dict) and isinstance(d.get(k), dict):
            deep_update(d[k], v)
        else:
            d[k] = v

PACK_OF = {}

def pct(s):
    m = re.search(r'(\d+)\s*%', s)
    return int(m.group(1)) if m else None

def find_skill(name):
    n = name.strip()
    n2 = re.sub(r'^Homeland \((.*)\)$', r'Homeland Lore (\1)', n)
    for cand in (n, n2):
        if cand in SKILLS:
            return SKILLS[cand]
    m = re.match(r'^(.*?)\s*\((.*)\)$', n2)
    if m:
        base = m.group(1)
        generic = SKILLS.get(f'{base} (...)') or SKILLS.get(base)
        if generic:
            return generic, m.group(1), m.group(2)
    return None

def make_skill_for_actor(name, cat_hint):
    r = find_skill(name)
    if isinstance(r, dict):
        return copy.deepcopy(r)
    if isinstance(r, tuple):
        doc = copy.deepcopy(r[0])
        doc['name'] = f'{r[1]} ({r[2]})'
        doc['system']['skillName'] = r[1]
        doc['system']['specialization'] = r[2]
        rq = doc['flags']['rqg']['documentRqidFlags']['id']
        if rq != 'i.skill.worship':
            doc['flags']['rqg']['documentRqidFlags']['id'] = f'i.skill.{kebab(doc["name"])}'
        return doc
    # unknown skill -> create a bare one
    m = re.match(r'^(.*?)\s*\((.*)\)$', name)
    sn, sp = (m.group(1), m.group(2)) if m else (name, '')
    system = {'canGetExperience': True, 'hasExperience': False, 'descriptionRqidLink': None, 'category': cat_hint or 'otherSkills',
              'skillName': sn, 'specialization': sp, 'baseChance': 0, 'gainedChance': 0, 'runeRqidLinks': [], 'categoryMod': 0, 'chance': 0}
    return {'_id': stable_id('adhoc', name), 'name': name, 'type': 'skill', 'img': skill_img(sn), 'system': system, 'effects': [],
            'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.skill.{kebab(name)}')}, '_stats': stats()}

WEAPON_ALIASES = {'Thrown Axe': 'Throwing Axe', 'Dagger-Axe (2H)': 'Dagger-axe', 'Long Spear': 'Long Spear', 'Short Spear': 'Short Spear'}

def build_actors():
    npcs = load('core_npcs.json')
    weapons_by_name = {d['name'].lower(): d for d in ALL_ITEMS.values() if d['type'] == 'weapon'}
    for n in npcs:
        name = n['name'].replace('’', "'") if False else n['name']
        aid = stable_id('actor', name)
        f = n['fields']
        ch = {CHAR_KEYS[k]: {'value': int(v), 'formula': None, 'hasExperience': False} for k, v in n['chars'].items()}
        for k in CHAR_KEYS.values():
            ch.setdefault(k, {'value': None, 'formula': None, 'hasExperience': False})
        is_creature = not n.get('intro_title') and 'Skills' not in f or name in ('Shadowcat',) or 'Bison' in name or 'Llama' in name
        quad = any(h[0] in QUAD and h[0] not in HUM for h in n['hitlocs'])
        items = []
        sort = 0
        def add(it, overrides=None):
            nonlocal sort
            sort += 100
            items.append(embed(aid, it, sort, overrides))
        # hit locations
        locmap = QUAD if quad else HUM
        for row in n['hitlocs']:
            if len(row) < 3:
                continue
            ln = row[0]
            key, ltype, conn = locmap.get(ln, (kebab(ln), 'limb', ''))
            rng = row[1].replace('–', '-').split('-')
            lo, hi = int(rng[0]), int(rng[-1])
            ap, hp = [int(x) if x.isdigit() else 0 for x in row[2].split('/')]
            rqid = f'i.hit-location.{key}'
            system = {'dieFrom': lo, 'dieTo': hi, 'hitPoints': {'value': hp, 'max': hp}, 'baseHpDelta': 0, 'naturalAp': 0,
                      'wounds': [], 'hitLocationHealthState': 'healthy', 'actorHealthImpact': 'healthy',
                      'hitLocationType': ltype, 'connectedTo': conn, 'armorPoints': 0}
            if is_creature or name.startswith('Cousin'):
                system['naturalAp'] = ap
            hl = {'_id': stable_id('hl', aid, ln), 'name': ln, 'type': 'hitLocation', 'img': f'{IMG}/items/hit-location.svg',
                  'system': system, 'effects': [], 'sort': 0, 'ownership': {'default': 0},
                  'flags': {'rqg': rqid_flags(rqid)}, '_stats': stats()}
            add(hl)
        # runes
        runes = {}
        for rm in re.finditer(r'([A-Z][a-z/]+)\s+(\d+)%', f.get('Runes', '')):
            rn = {'Fire': 'Fire/Sky', 'Sky': 'Fire/Sky'}.get(rm.group(1), rm.group(1))
            if rn in RUNE_TYPE:
                runes[rn] = int(rm.group(2))
        for rn, v in list(runes.items()):
            opp = next((d[3] for d in RUNE_DEFS if d[0] == rn), None)
            if opp and opp not in runes:
                runes[opp] = 100 - v
        for rn, v in runes.items():
            add(ALL_ITEMS[rune_rqid(rn)], {'system': {'chance': v}})
        # passions
        for pm in re.finditer(r'(Devotion|Fear|Hate|Honor|Love|Loyalty)(?:\s*\(([^)]*)\))?\s+(\d+)%', f.get('Passions', '')):
            pas, subj, v = pm.group(1), pm.group(2) or '', int(pm.group(3))
            base = ALL_ITEMS.get(f'i.passion.{kebab(pas)}')
            if base:
                add(base, {'name': f'{pas} ({subj})' if subj else pas, 'system': {'chance': v, 'subject': subj}})
        # skills
        skills_txt = f.get('Skills', '') + ' ' + f.get('Languages', '')
        catmods = {CAT_FROM_LABEL[m.group(1)]: int(m.group(2)) for m in re.finditer(r'(Agility|Communication|Knowledge|Magic|Manipulation|Perception|Stealth)\s*([+-–]?\d+)%?', skills_txt.replace('–', '-'))}
        cur_cat = None
        used = set()
        for part in re.split(r'(?:,|\.(?=\s+[A-Z]))\s*', skills_txt):
            part = part.strip(' .')
            mcat = re.match(r'^(Agility|Communication|Knowledge|Magic|Manipulation|Perception|Stealth)\s*[+-–]?\d+%?:?\s*(.*)$', part)
            if mcat:
                cur_cat = CAT_FROM_LABEL[mcat.group(1)]
                part = mcat.group(2).strip()
                if not part:
                    continue
            ms = re.match(r'^(.*?)\s+(\d+)%$', part)
            if not ms:
                continue
            sname = ms.group(1).strip()
            sname = re.sub(r'^Speak ([A-Z][\w ]+)$', r'Speak (\1)', sname)
            sname = re.sub(r'^Read/Write ([A-Z][\w ]+)$', r'Read/Write (\1)', sname)
            sname = re.sub(r'^Read ([A-Z][\w ]+)$', r'Read/Write (\1)', sname)
            if sname in used:
                continue
            used.add(sname)
            val = int(ms.group(2))
            sk = make_skill_for_actor(sname, cur_cat)
            cmod = catmods.get(sk['system']['category'], 0)
            gained = max(0, val - sk['system']['baseChance'] - cmod)
            sk['system']['gainedChance'] = gained
            add(sk)
        # weapons from the attack table
        for row in n['attacks']:
            if len(row) < 3:
                continue
            wname = WEAPON_ALIASES.get(row[0], row[0])
            wname_l = wname.lower()
            val = int(row[1]) if row[1].isdigit() else 0
            w = weapons_by_name.get(wname_l)
            if not w:
                # try "Medium Shield" -> "Wooden Shield, Medium", "Battle Axe"
                if 'shield' in wname_l:
                    size = wname.split()[0]
                    w = weapons_by_name.get(f'wooden shield, {size.lower()}') or weapons_by_name.get(f'hide shield, {size.lower()}')
                else:
                    cands = [d for k, d in weapons_by_name.items() if weapon_key(k) == weapon_key(wname)]
                    w = cands[0] if cands else None
            if w:
                add(w, {'system': {'equippedStatus': 'equipped'}})
                # matching skill with the listed chance
                for ukey in ('oneHand', 'twoHand', 'offHand', 'missile'):
                    sl = w['system']['usage'][ukey].get('skillRqidLink')
                    if sl and sl.get('rqid'):
                        sk_doc = ALL_ITEMS.get(sl['rqid'])
                        if sk_doc and sk_doc['name'] not in used:
                            used.add(sk_doc['name'])
                            cmod = catmods.get('manipulation', 0)
                            add(sk_doc, {'system': {'gainedChance': max(0, val - sk_doc['system']['baseChance'] - cmod)}})
                        break
            else:
                # natural or unknown weapon -> bespoke natural weapon item + skill
                dmg = clean_damage(re.sub(r'\+\d+D\d+$', '', row[2]) if not is_creature else row[2])
                skill_name = wname
                sk = make_skill_for_actor(skill_name, 'naturalWeapons')
                sk['system']['category'] = 'naturalWeapons'
                sk['system']['gainedChance'] = val
                add(sk)
                srv = row[3] if len(row) > 3 else ''
                usage = {k: {'skillRqidLink': None, 'combatManeuvers': [], 'damage': '', 'minStrength': 0, 'minDexterity': 0, 'strikeRank': 0} for k in ('oneHand', 'offHand', 'twoHand', 'missile')}
                usage['oneHand'] = {'skillRqidLink': link(sk['flags']['rqg']['documentRqidFlags']['id'], sk['name']),
                                    'combatManeuvers': [{'name': 'Hit', 'damageType': 'crush', 'description': row[2]}],
                                    'damage': dmg, 'minStrength': 0, 'minDexterity': 0,
                                    'strikeRank': int(srv) if srv.isdigit() else 0}
                nat = {'_id': stable_id('natw', aid, wname), 'name': wname, 'type': 'weapon', 'img': weapon_img(wname, 1, 'melee'),
                       'system': {'physicalItemType': 'unique', 'quantity': 1, 'description': f'<p>{H.escape(" / ".join(row))}</p>', 'gmNotes': '',
                                  'location': '', 'isContainer': False, 'attunedTo': '', 'encumbrance': 0, 'equippedStatus': 'equipped',
                                  'price': {'real': 0, 'estimated': 0}, 'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False},
                                  'boundSpiritActorUuids': [], 'matrixSpells': [], 'usage': usage, 'defaultUsage': 'oneHand',
                                  'hitPoints': {'value': None, 'max': None}, 'hitPointLocation': '', 'isNatural': True, 'rate': 0, 'range': 0,
                                  'isProjectile': False, 'isProjectileWeapon': False, 'isThrownWeapon': False, 'isRangedWeapon': False, 'projectileId': ''},
                       'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.weapon.{kebab(wname)}')}, '_stats': stats()}
                add(nat)
        # spirit magic
        for sm in re.finditer(r'([A-Z][A-Za-z’\' ()]+?)\s*(?:\((\d+)\s*pts?\.?\)|(\d+))?(?:,|\.|$)', f.get('Spirit Magic', '')):
            sname = sm.group(1).strip()
            pts = int(sm.group(2) or sm.group(3) or 0)
            d = ALL_ITEMS.get(f'i.spirit-magic.{kebab(sname)}')
            if d:
                add(d, {'system': {'points': pts or d['system']['points']}})
        # rune magic
        rs = f.get('Rune Spells', '')
        if 'common Rune spells' in rs:
            for cn in COMMON_RUNE_SPELLS:
                d = ALL_ITEMS.get(f'i.rune-magic.{kebab(cn)}')
                if d:
                    add(d)
        mm = re.search(r'plus (.*?)(?:\.\s*Sorcery|\.?$)', rs)
        if mm:
            for sname in re.split(r',\s*(?:and\s+)?|\s+and\s+', mm.group(1)):
                sname = re.sub(r'\s*\(.*?\)\s*$', '', sname.strip(' .'))
                d = ALL_ITEMS.get(f'i.rune-magic.{kebab(sname)}')
                if d:
                    add(d)
        # cult
        rp = f.get('Rune Points', '')
        mcult = re.search(r'(\d+)\s*\(([^)]+)\)', rp)
        if mcult:
            cname = mcult.group(2)
            cname = {'Vinga Adventurous': 'Orlanth', 'Vinga': 'Orlanth'}.get(cname, cname)
            cdoc = next((d for d in ALL_ITEMS.values() if d['type'] == 'cult' and (d['system']['deity'] in cname or cname in d['name'])), None)
            if cdoc:
                add(cdoc, {'system': {'runePoints': {'value': int(mcult.group(1)), 'max': int(mcult.group(1))}}})
        # armor worn by humanoids: one armor item per listed piece, covering the locations the listing names
        if not quad and not (is_creature or name.startswith('Cousin')):
            ap_by_loc = {}
            for row in n['hitlocs']:
                if len(row) >= 3 and row[0] in HUM:
                    ap_by_loc[HUM[row[0]][0]] = int(row[2].split('/')[0]) if row[2].split('/')[0].isdigit() else 0
            covered = set()
            KW = [('helm', ['head']), ('hat', ['head']), ('hood', ['head']), ('cap', ['head']), ('greaves', ['left-leg', 'right-leg']),
                  ('vambraces', ['left-arm', 'right-arm']), ('sleeves', ['left-arm', 'right-arm']), ('skirt', ['abdomen']),
                  ('hauberk', ['chest', 'abdomen']), ('linothorax', ['chest', 'abdomen']), ('cuirass', ['chest']), ('trews', ['abdomen', 'left-leg', 'right-leg']),
                  ('pants', ['abdomen', 'left-leg', 'right-leg'])]
            for seg in re.findall(r'([^,()]+?)\s*\((\d+)\s*pts?\.?\)', f.get('Armor', '')):
                piece, pts = seg[0].strip().strip('.').strip(), int(seg[1])
                piece = re.sub(r'^and\s+', '', piece)
                if pts <= 0:
                    continue
                locs = []
                for kw, ll in KW:
                    if kw in piece.lower():
                        locs += [x for x in ll if x not in locs]
                locs = [x for x in locs if x not in covered]
                if not locs:
                    continue
                covered.update(locs)
                pname = piece[0].upper() + piece[1:]
                arm = {'_id': stable_id('npcarmor', aid, pname), 'name': pname, 'type': 'armor', 'img': armor_img(pname),
                       'system': {'physicalItemType': 'unique', 'quantity': 1, 'description': f'<p>{H.escape(piece)} ({pts} pts.)</p>', 'gmNotes': '',
                                  'location': '', 'isContainer': False, 'attunedTo': '', 'encumbrance': 0, 'equippedStatus': 'equipped',
                                  'price': {'real': 0, 'estimated': 0}, 'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False},
                                  'boundSpiritActorUuids': [], 'matrixSpells': [], 'size': 0,
                                  'hitLocationRqidLinks': [link(f'i.hit-location.{x}', HL_NAME[x]) for x in locs],
                                  'namePrefix': '', 'armorType': pname, 'material': '', 'absorbs': pts, 'moveQuietlyPenalty': 0},
                       'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.armor.{kebab(pname)}')}, '_stats': stats()}
                add(arm)
            rest = defaultdict(list)
            for loc, ap in ap_by_loc.items():
                if ap > 0 and loc not in covered:
                    rest[ap].append(loc)
            for ap, locs in rest.items():
                pname = f'Armor ({ap} pts.)'
                arm = {'_id': stable_id('npcarmor', aid, pname), 'name': pname, 'type': 'armor', 'img': f'{IMG}/items/armor.svg',
                       'system': {'physicalItemType': 'unique', 'quantity': 1, 'description': f'<p>{H.escape(f.get("Armor", ""))}</p>', 'gmNotes': '',
                                  'location': '', 'isContainer': False, 'attunedTo': '', 'encumbrance': 0, 'equippedStatus': 'equipped',
                                  'price': {'real': 0, 'estimated': 0}, 'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False},
                                  'boundSpiritActorUuids': [], 'matrixSpells': [], 'size': 0,
                                  'hitLocationRqidLinks': [link(f'i.hit-location.{x}', HL_NAME[x]) for x in locs],
                                  'namePrefix': '', 'armorType': 'Armor', 'material': '', 'absorbs': ap, 'moveQuietlyPenalty': 0},
                       'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.armor.npc-{ap}')}, '_stats': stats()}
                add(arm)
        # biography
        bio = n.get('intro_html') or ''
        notes = ''.join(f'<p><strong>{H.escape(k)}:</strong> {H.escape(v)}</p>' for k, v in f.items()
                        if k in ('Armor', 'Magic Items', 'Treasures', 'Ransom', 'Combat', 'Magic Points', 'Rune Points', 'Rune Spells', 'Spirit Magic', 'Sorcery Spells', 'Reputation'))
        if n.get('intro_title'):
            bio = f'<h2>{H.escape(n["intro_title"].title())}</h2>' + bio
        hp = int(re.search(r'\d+', f.get('Hit Points', '0')).group(0)) if re.search(r'\d+', f.get('Hit Points', '')) else 0
        mv = int(re.search(r'\d+', f.get('Move', '8')).group(0)) if re.search(r'\d+', f.get('Move', '')) else 8
        system = {
            'characteristics': ch,
            'background': {'species': 'Human' if not is_creature else re.sub(r'^.*’s\s+', '', name).split(',')[-1].strip(),
                           'biography': tidy(bio + notes), 'reputation': pct(f.get('Reputation', '')),
                           'ransom': num(f.get('Ransom', '').replace(',', '')) or None},
            'attributes': {'move': {'currentLocomotion': 'walk', 'walk': {'value': mv, 'carryingFactor': 1},
                                    'swim': {'value': 2, 'carryingFactor': 0.5}, 'fly': {'value': None, 'carryingFactor': None}},
                           'isCreature': bool(is_creature), 'heroPoints': 0},
            'editMode': False,
        }
        token_img = 'icons/svg/mystery-man.svg'
        doc = {'_id': aid, '_key': f'!actors!{aid}', 'name': name, 'type': 'character', 'img': token_img,
               'system': system, 'items': items, 'effects': [], 'sort': 0, 'ownership': {'default': 0},
               'prototypeToken': {'name': name, 'actorLink': False, 'disposition': 0, 'texture': {'src': token_img},
                                  'width': 2 if quad and ch['size']['value'] and ch['size']['value'] > 25 else 1,
                                  'height': 2 if quad and ch['size']['value'] and ch['size']['value'] > 25 else 1},
               'flags': {'rqg': rqid_flags(f'a.character.{kebab(name)}'), MODULE_ID: {'book': BOOKS['Core'], 'bookKey': 'Core', 'page': n['page'], 'hitPoints': hp}},
               '_stats': stats()}
        P_ACTORS.add(doc, 'Creatures & Mounts' if is_creature or name.startswith('Cousin') else 'Pregenerated Adventurers')

# ---------------------------------------------------------------------------
def main():
    misc = load('core_misc.json')
    build_runes(misc)
    spells = build_spells()
    build_skills()
    build_weapons()
    build_armor()
    build_gear()
    build_passions(misc)
    build_cults(misc, spells)
    # index pack membership before actors so embedded items carry compendiumSource
    for p in PACKS.values():
        for d in p.docs:
            PACK_OF[d['_id']] = p.name
    build_actors()
    if os.path.isdir(SRC):
        shutil.rmtree(SRC)
    os.makedirs(SRC, exist_ok=True)
    summary = {}
    for p in PACKS.values():
        seen = set(); docs = []
        for i, doc in enumerate(sorted(p.docs, key=lambda x: x['name'].lower())):
            if doc['_id'] in seen:
                continue
            seen.add(doc['_id'])
            doc['sort'] = (i + 1) * 100
            docs.append(doc)
        allf = list(p.folders.values()) + docs
        with open(os.path.join(SRC, f'{p.name}.json'), 'w', encoding='utf-8') as fh:
            json.dump(allf, fh, ensure_ascii=False, separators=(',', ':'))
        summary[p.name] = (len(docs), len(p.folders))
    json.dump({k: {'documents': v[0], 'folders': v[1]} for k, v in summary.items()},
              open(os.path.join(SRC, 'summary.json'), 'w'), indent=1)
    for k, v in summary.items():
        print(f'{k:16s} {v[0]:5d} docs {v[1]:4d} folders')

if __name__ == '__main__':
    main()
