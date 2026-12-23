import json, sys, os
sys.path.insert(0, '/home/claude/tools')
OUT = sys.argv[1]; VERSION = sys.argv[2]
import importlib.util
spec = importlib.util.spec_from_file_location('bd', '/home/claude/tools/build_docs.py')
bd = importlib.util.module_from_spec(spec); spec.loader.exec_module(bd)
packs = []
folders = {}
for p in bd.PACKS.values():
    entry = {'name': p.name, 'label': p.label, 'path': f'packs/{p.name}', 'type': p.type,
             'ownership': {'PLAYER': 'OBSERVER', 'ASSISTANT': 'OWNER'}, 'flags': {}}
    if p.type in ('Item', 'Actor'):
        entry['system'] = 'rqg'
    packs.append(entry)
    folders.setdefault(p.folder_path[0], []).append(p.name)
manifest = {
    'id': bd.MODULE_ID,
    'title': 'RuneQuest: Glorantha Compendium',
    'description': 'Compendium packs for the RuneQuest: Roleplaying in Glorantha (rqg) system, built from the RuneQuest Core Rulebook, The Red Book of Magic, and Weapons & Equipment: spells, skills, runes, cults, weapons, armor, gear, NPCs and creatures, plus a searchable drag-and-drop Compendium Browser.',
    'version': VERSION,
    'authors': [{'name': 'Geek IO Dev Team'}],
    'compatibility': {'minimum': '14', 'verified': '14'},
    'relationships': {'systems': [{'id': 'rqg', 'type': 'system', 'compatibility': {'minimum': '6.0.0'}}]},
    'esmodules': ['scripts/module.js'],
    'styles': ['styles/compendium-browser.css'],
    'languages': [{'lang': 'en', 'name': 'English', 'path': 'lang/en.json'}],
    'packs': packs,
    'packFolders': [{'name': 'RuneQuest Compendium', 'sorting': 'm', 'color': '#5b1a18',
                     'folders': [{'name': k, 'sorting': 'm', 'color': None, 'packs': v} for k, v in folders.items()], 'packs': []}],
    'flags': {'hotReload': {'extensions': ['css', 'hbs', 'json'], 'paths': ['styles', 'templates', 'lang']}},
}
json.dump(manifest, open(os.path.join(OUT, 'module.json'), 'w'), indent=2, ensure_ascii=False)
print('manifest written', VERSION, len(packs), 'packs')
