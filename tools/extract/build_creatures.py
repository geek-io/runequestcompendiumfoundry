"""Turn parsed stat blocks into rqg character Actors.

    python3 build_creatures.py <blocks.json> <book key> <book title> <pack name> <module dir> [chapters.json]

Items already in the module's packs (skills, weapons, spells, runes, passions) are embedded by
rqid or name; anything unknown (natural weapons, odd skills) is created on the actor.
The pack source is written to <module>/packs/_source/<pack>.json.
"""
import sys, json, re, os, copy, hashlib, glob, html as H

BLOCKS, BOOK, TITLE, PACK, MOD = sys.argv[1:6]
CHAPTERS = json.load(open(sys.argv[6])) if len(sys.argv) > 6 else []
MODULE_ID = 'runequestcompendiumfoundry'
IMG = 'systems/rqg/assets/images'
SRC = os.path.join(MOD, 'packs', '_source')
NOW = 1762560000000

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

def link(r, n):
    return {'rqid': r, 'name': n}

BY_RQID = {}; BY_NAME = {}; PACK_OF = {}
for f in glob.glob(os.path.join(SRC, '*.json')):
    pname = os.path.basename(f)[:-5]
    if pname in ('summary', PACK):
        continue
    try:
        docs = json.load(open(f))
    except Exception:
        continue
    if not isinstance(docs, list):
        continue
    for d in docs:
        if not d.get('_key', '').startswith('!items!'):
            continue
        r = d['flags']['rqg']['documentRqidFlags']['id']
        BY_RQID[r] = d
        BY_NAME.setdefault((d['type'], d['name'].lower()), d)
        PACK_OF[d['_id']] = pname

RUNE_NAMES = {d['system']['rune']: d for d in BY_RQID.values() if d['type'] == 'rune'}
CAT_FROM_LABEL = {'Agility': 'agility', 'Communication': 'communication', 'Knowledge': 'knowledge', 'Magic': 'magic',
                  'Manipulation': 'manipulation', 'Perception': 'perception', 'Stealth': 'stealth'}

def num(v, d=0):
    m = re.search(r'-?\d+', (v or '').replace('–', '-'))
    return int(m.group(0)) if m else d

def embed(aid, it, sort, overrides=None):
    it = copy.deepcopy(it)
    old = it['_id']
    it['_id'] = stable_id('embedded', aid, it['flags']['rqg']['documentRqidFlags']['id'], it['name'])
    it['_key'] = f'!actors.items!{aid}.{it["_id"]}'
    it.pop('folder', None)
    it['sort'] = sort
    it['_stats'] = stats()
    if old in PACK_OF:
        it['_stats']['compendiumSource'] = f'Compendium.{MODULE_ID}.{PACK_OF[old]}.Item.{old}'
    if overrides:
        upd(it, overrides)
    return it

def upd(d, u):
    for k, v in u.items():
        if isinstance(v, dict) and isinstance(d.get(k), dict):
            upd(d[k], v)
        else:
            d[k] = v

def skill_item(name, cat_hint):
    n = name.strip()
    n = re.sub(r'^Speak ([A-Z][\w ]+)$', r'Speak (\1)', n)
    n = re.sub(r'^Read/Write ([A-Z][\w ]+)$', r'Read/Write (\1)', n)
    d = BY_NAME.get(('skill', n.lower()))
    if d:
        return copy.deepcopy(d)
    m = re.match(r'^(.*?)\s*\((.*)\)$', n)
    if m:
        g = BY_NAME.get(('skill', f'{m.group(1)} (...)'.lower())) or BY_NAME.get(('skill', m.group(1).lower()))
        if g:
            g = copy.deepcopy(g)
            g['name'] = n
            g['system']['skillName'], g['system']['specialization'] = m.group(1), m.group(2)
            if g['flags']['rqg']['documentRqidFlags']['id'] != 'i.skill.worship':
                g['flags']['rqg']['documentRqidFlags']['id'] = f'i.skill.{kebab(n)}'
            return g
    sn, sp = (m.group(1), m.group(2)) if m else (n, '')
    system = {'canGetExperience': True, 'hasExperience': False, 'descriptionRqidLink': None, 'category': cat_hint or 'otherSkills',
              'skillName': sn, 'specialization': sp, 'baseChance': 0, 'gainedChance': 0, 'runeRqidLinks': [], 'categoryMod': 0, 'chance': 0}
    return {'_id': stable_id('adhoc-skill', n), 'name': n, 'type': 'skill', 'img': f'{IMG}/items/skill.svg', 'system': system,
            'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.skill.{kebab(n)}')}, '_stats': stats()}

def weapon_key(name):
    n = re.sub(r'[^a-z ]', ' ', name.lower().replace('(1h)', '').replace('(2h)', ''))
    return ' '.join(sorted(t for t in n.split() if t not in ('or', 'of', 'the')))

WEAPONS = {weapon_key(d['name']): d for d in BY_RQID.values() if d['type'] == 'weapon'}
ALIASES = {'thrown axe': 'throwing axe', 'medium shield': 'wooden shield, medium', 'large shield': 'wooden shield, large',
           'small shield': 'wooden shield, small', 'self bow': 'bow, self', 'club': 'wooden club'}

def find_weapon(n):
    k = re.sub(r'[*†‡]+', '', n).strip().lower()
    k = ALIASES.get(k, k)
    return WEAPONS.get(weapon_key(k))

HUM = {'right leg': ('right-leg', 'limb', 'Abdomen'), 'left leg': ('left-leg', 'limb', 'Abdomen'), 'abdomen': ('abdomen', 'abdomen', ''),
       'chest': ('chest', 'chest', ''), 'right arm': ('right-arm', 'limb', 'Chest'), 'left arm': ('left-arm', 'limb', 'Chest'), 'head': ('head', 'head', ''),
       'right hind leg': ('right-hind-leg', 'limb', 'Hindquarters'), 'left hind leg': ('left-hind-leg', 'limb', 'Hindquarters'),
       'hindquarters': ('hindquarter', 'abdomen', ''), 'forequarters': ('forequarter', 'chest', ''),
       'right foreleg': ('right-foreleg', 'limb', 'Forequarters'), 'left foreleg': ('left-foreleg', 'limb', 'Forequarters'),
       'right fore leg': ('right-foreleg', 'limb', 'Forequarters'), 'left fore leg': ('left-foreleg', 'limb', 'Forequarters'),
       'right front leg': ('right-foreleg', 'limb', 'Forequarters'), 'left front leg': ('left-foreleg', 'limb', 'Forequarters'),
       'tail': ('tail', 'limb', ''), 'body': ('body', 'chest', ''), 'thorax': ('thorax', 'chest', ''), 'right wing': ('right-wing', 'limb', ''),
       'left wing': ('left-wing', 'limb', '')}

def chapter_of(page):
    best = 'Creatures'
    for c in CHAPTERS:
        if page >= c['page']:
            best = c['title']
    return best

def clean_name(n):
    n = re.sub(r'([a-z])([A-Z]+)\b', lambda m: m.group(1) + m.group(2).lower(), n)
    n = n.strip()
    if n.startswith('(') and n.endswith(')'):
        n = n[1:-1]
    if n.count('(') > n.count(')'):
        n += ')'
    return n.strip()

def build():
    blocks = json.load(open(BLOCKS))
    folders = {}; docs = []
    names_seen = {}
    for b in blocks:
        if not b['chars'] or (not b['hitlocs'] and not b['attacks'] and len(b['fields']) < 3):
            continue
        base = clean_name(b['name'])
        if base[:1].islower() and b['ctx']:
            base = clean_name(' '.join(c for c in b['ctx'][-2:] if not c[:1].islower()) or base)
        name = clean_name(b['variant']) if b['variant'] and len(b['variant']) > 2 else base
        n0 = name
        k = 2
        while name in names_seen:
            name = f'{n0} ({k})'; k += 1
        names_seen[name] = 1
        aid = stable_id('actor', BOOK, name)
        f = b['fields']
        items = []; sort = [0]
        def add(it, ov=None):
            sort[0] += 100
            e = embed(aid, it, sort[0], ov)
            if any(x['_id'] == e['_id'] for x in items):
                return
            items.append(e)
        for row in b['hitlocs']:
            if len(row) < 3:
                continue
            ln = re.sub(r'[*†]+', '', row[0]).strip()
            m = re.match(r'^(\d+)(?:\s*[–-]\s*(\d+))?$', row[1].replace('—', '').strip())
            mm = re.match(r'^(\d+)\s*/\s*(\d+)', row[-1])
            if not m or not mm:
                continue
            lo = int(m.group(1)); hi = int(m.group(2) or m.group(1))
            key, ltype, conn = HUM.get(ln.lower(), (kebab(ln), 'limb', ''))
            ap, hp = int(mm.group(1)), int(mm.group(2))
            system = {'dieFrom': lo, 'dieTo': hi, 'hitPoints': {'value': hp, 'max': hp}, 'baseHpDelta': 0, 'naturalAp': ap, 'wounds': [],
                      'hitLocationHealthState': 'healthy', 'actorHealthImpact': 'healthy', 'hitLocationType': ltype, 'connectedTo': conn, 'armorPoints': 0}
            add({'_id': stable_id('hl', aid, ln), 'name': ln, 'type': 'hitLocation', 'img': f'{IMG}/items/hit-location.svg', 'system': system,
                 'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.hit-location.{key}')}, '_stats': stats()})
        for rm in re.finditer(r'([A-Z][a-z/]+)\s+(\d+)%', f.get('Runes', '')):
            rn = {'Fire': 'Fire/Sky', 'Sky': 'Fire/Sky', 'Life': 'Fertility'}.get(rm.group(1), rm.group(1))
            if rn in RUNE_NAMES:
                add(RUNE_NAMES[rn], {'system': {'chance': int(rm.group(2))}})
        for pm in re.finditer(r'(Devotion|Fear|Hate|Honor|Love|Loyalty)(?:\s*\(([^)]*)\))?\s+(\d+)%', f.get('Passions', '')):
            base_p = BY_RQID.get(f'i.passion.{pm.group(1).lower()}')
            if base_p:
                subj = pm.group(2) or ''
                add(base_p, {'name': f'{pm.group(1)} ({subj})' if subj else pm.group(1), 'system': {'chance': int(pm.group(3)), 'subject': subj}})
        stxt = (f.get('Skills', '') + ', ' + f.get('Languages', '')).replace('–', '-')
        used = set()
        cur = None
        for part in re.split(r'(?:,|;|\.(?=\s+[A-Z]))\s*', stxt):
            part = part.strip(' .')
            mc = re.match(r'^(Agility|Communication|Knowledge|Magic|Manipulation|Perception|Stealth)\s*[+-]?\d*%?:?\s*(.*)$', part)
            if mc:
                cur = CAT_FROM_LABEL[mc.group(1)]; part = mc.group(2).strip()
            ms = re.match(r'^(.*?)\s+(\d+)%', part)
            if not ms:
                continue
            sname = ms.group(1).strip()
            if not sname or sname in used or len(sname) > 40:
                continue
            used.add(sname)
            sk = skill_item(sname, cur)
            sk['system']['gainedChance'] = max(0, int(ms.group(2)) - sk['system']['baseChance'])
            add(sk)
        for row in b['attacks']:
            if len(row) < 3 or (not re.search(r'\d', row[1]) and row[1].lower() not in ('auto',)):
                continue
            wname = re.sub(r'[*†‡]+', '', row[0]).strip()
            pct = num(row[1])
            dmg = row[2]
            sr = row[3] if len(row) > 3 else ''
            w = find_weapon(wname)
            if w:
                add(w, {'system': {'equippedStatus': 'equipped'}})
                for uk in ('oneHand', 'twoHand', 'offHand', 'missile'):
                    sl = w['system']['usage'][uk].get('skillRqidLink')
                    if sl and sl.get('rqid') and sl['rqid'] in BY_RQID:
                        sk = BY_RQID[sl['rqid']]
                        if sk['name'] not in used:
                            used.add(sk['name'])
                            add(sk, {'system': {'gainedChance': max(0, pct - sk['system']['baseChance'])}})
                        break
                continue
            sk = skill_item(wname, 'naturalWeapons')
            sk['system']['category'] = 'naturalWeapons'
            sk['system']['gainedChance'] = pct
            add(sk)
            m = re.match(r'^\s*(\d*D\d+(?:\s*[+-]\s*\d*D?\d+)*)', dmg.replace('–', '-'))
            clean = m.group(1).replace(' ', '') if m else ''
            usage = {k: {'skillRqidLink': None, 'combatManeuvers': [], 'damage': '', 'minStrength': 0, 'minDexterity': 0, 'strikeRank': 0}
                     for k in ('oneHand', 'offHand', 'twoHand', 'missile')}
            usage['oneHand'] = {'skillRqidLink': link(sk['flags']['rqg']['documentRqidFlags']['id'], sk['name']),
                                'combatManeuvers': [{'name': 'Hit', 'damageType': 'crush', 'description': dmg}],
                                'damage': clean, 'minStrength': 0, 'minDexterity': 0, 'strikeRank': num(sr) if re.match(r'^\d+$', sr.strip()) else 0}
            add({'_id': stable_id('natw', aid, wname), 'name': wname, 'type': 'weapon', 'img': f'{IMG}/items/weapon.svg',
                 'system': {'physicalItemType': 'unique', 'quantity': 1, 'description': f'<p>{H.escape(" / ".join(row))}</p>', 'gmNotes': '',
                            'location': '', 'isContainer': False, 'attunedTo': '', 'encumbrance': 0, 'equippedStatus': 'equipped',
                            'price': {'real': 0, 'estimated': 0}, 'storedMagicPoints': {'value': 0, 'max': 0, 'identified': False},
                            'boundSpiritActorUuids': [], 'matrixSpells': [], 'usage': usage, 'defaultUsage': 'oneHand',
                            'hitPoints': {'value': None, 'max': None}, 'hitPointLocation': '', 'isNatural': True, 'rate': 0, 'range': 0,
                            'isProjectile': False, 'isProjectileWeapon': False, 'isThrownWeapon': False, 'isRangedWeapon': False, 'projectileId': ''},
                 'effects': [], 'sort': 0, 'ownership': {'default': 0}, 'flags': {'rqg': rqid_flags(f'i.weapon.{kebab(wname)}')}, '_stats': stats()})
        mag = ' '.join(f.get(k, '') for k in ('Spirit Magic', 'Magic', 'Spells', 'Rune Spells', 'Rune Magic'))
        for sm in re.finditer(r'([A-Z][A-Za-z’\' ]+?(?:\([a-z ]+\))?)\s*(?:\((\d+)\s*pts?\.?\)|(\d+))?(?=,|\.|;|$| and )', mag):
            sname = sm.group(1).strip()
            pts = int(sm.group(2) or sm.group(3) or 0)
            d = BY_RQID.get(f'i.spirit-magic.{kebab(sname)}')
            if d:
                add(d, {'system': {'points': pts or d['system']['points']}})
                continue
            d = BY_RQID.get(f'i.rune-magic.{kebab(sname)}')
            if d:
                add(d)
        ch = {}
        for k, key in (('STR', 'strength'), ('CON', 'constitution'), ('SIZ', 'size'), ('DEX', 'dexterity'), ('INT', 'intelligence'), ('POW', 'power'), ('CHA', 'charisma')):
            c = b['chars'].get(k)
            ch[key] = {'value': c['value'] if c else None, 'formula': (c['formula'] if c and c['formula'] else None), 'hasExperience': False}
        notes = ''.join(f'<p><strong>{H.escape(k)}:</strong> {H.escape(v)}</p>' for k, v in f.items() if k not in ('Skills', 'Languages', 'Runes', 'Passions'))
        latin = f'<p><em>{H.escape(b["latin"])}</em></p>' if b.get('latin') else ''
        bio = latin + notes + f'<p class="rqg-source"><em>Source: {H.escape(TITLE)}, p. {b["page"]}.</em></p>'
        mv = num(f.get('Move', '8'), 8)
        big = (ch['size']['value'] or 0) > 25
        system = {'characteristics': ch,
                  'background': {'species': clean_name(b['name']), 'biography': bio},
                  'attributes': {'move': {'currentLocomotion': 'walk', 'walk': {'value': mv, 'carryingFactor': 1},
                                          'swim': {'value': 2, 'carryingFactor': 0.5}, 'fly': {'value': None, 'carryingFactor': None}},
                                 'isCreature': True, 'heroPoints': 0},
                  'editMode': False}
        chap = chapter_of(b['page'])
        sub = clean_name(b['name']) if name != clean_name(b['name']) else None
        folder_path = tuple(x for x in (chap, sub) if x)
        for i in range(1, len(folder_path) + 1):
            fp = folder_path[:i]
            if fp not in folders:
                fid = stable_id(PACK, 'folder', *fp)
                folders[fp] = {'_id': fid, '_key': f'!folders!{fid}', 'name': fp[-1], 'type': 'Actor',
                               'folder': folders[fp[:-1]]['_id'] if len(fp) > 1 else None, 'sorting': 'a', 'sort': 0,
                               'color': None, 'description': '', 'flags': {}, '_stats': stats()}
        img = 'icons/svg/mystery-man.svg'
        docs.append({'_id': aid, '_key': f'!actors!{aid}', 'name': name, 'type': 'character', 'img': img, 'system': system,
                     'items': items, 'effects': [], 'folder': folders[folder_path]['_id'] if folder_path else None, 'sort': 0,
                     'ownership': {'default': 0},
                     'prototypeToken': {'name': name, 'actorLink': False, 'disposition': -1, 'texture': {'src': img},
                                        'width': 2 if big else 1, 'height': 2 if big else 1},
                     'flags': {'rqg': rqid_flags(f'a.character.{kebab(BOOK + "-" + name)}'),
                               MODULE_ID: {'book': TITLE, 'bookKey': BOOK, 'page': b['page'], 'hitPoints': num(f.get('Hit Points', ''))}},
                     '_stats': stats()})
    docs.sort(key=lambda d: d['name'].lower())
    for i, d in enumerate(docs):
        d['sort'] = (i + 1) * 100
    out = list(folders.values()) + docs
    json.dump(out, open(os.path.join(SRC, f'{PACK}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(PACK, len(docs), 'actors', len(folders), 'folders', sum(len(d['items']) for d in docs), 'embedded items')

build()
