# RuneQuest: Glorantha Compendium for Foundry VTT

A Foundry VTT v14 module for the **RuneQuest: Roleplaying in Glorantha** system ([rqg](https://github.com/sun-dragon-cult/fvtt-system-rqg), 6.x). It fills compendium packs from the *RuneQuest Core Rulebook*, *The Red Book of Magic*, and *Weapons & Equipment*, and adds a searchable **Compendium Browser** for dragging spells, skills, gear and NPCs onto sheets.

- Module by: Geek IO Dev Team
- Requires: the **rqg** system 6.0 or later, Foundry VTT v14

[Official Geek IO Discord Link](https://www.geek-io.net/discord)

All my work is always free, but a little bit of help is always appreciated!  
<a href="https://patreon.com/geekioshow"><img src="assets/Patreon-Logo.png" alt="All my work is always free, but a little bit of help is always appreciated" width="240"></a>

**No book text is included.** Every entry has its stats and points to its book and page, for example "See *The Red Book of Magic*, p. 13."

## Installation

In Foundry VTT v14, go to **Add-on Modules → Install Module**, paste this manifest URL into **Manifest URL**, and click **Install**:

```
https://github.com/geek-io/runequestcompendiumfoundry/releases/latest/download/module.json
```

**Full edition from your own books.** `packs/` and `packs/_source/` hold the books' text, which is Chaosium's copyright, so git ignores them: keep them on your own server. Installing from the manifest URL replaces the module folder, so don't do that on a server that runs the full edition.

# v 0.1.5

**First public release.** The module can now be installed and updated from its manifest URL (see *Installation* above).

- **No book text.** Descriptions from the books are replaced by the book and page. Stats, Runes, points, ranges, prices and links are the same as before.
- **Left out:** the *NPCs & Creatures* compendium (the Core Rulebook's pregenerated adventurers and four animals), cult holy days, and the cultural stereotypes and suggested occupations in the homelands.
- **What's in it:** 2,341 entries in 15 compendiums, including the Glorantha Bestiary creatures, the species templates and the homelands.
- **Build tools:** `tools/make-public.mjs` makes this text-free data (`public/_source/`) from a full build, and `npm run build:public` packs it.

# v 0.1.4

- **Fix: the Adventurer Creation Wizard can scroll again.** The rqg 6.1 wizard let its content run past the bottom of the window with no scroll bar, so the species and homeland lists were cut off. The step body now scrolls while the header and step tabs stay in place. This is a workaround for the system's wizard styling (`styles/rqg-fixes.css`) and can go once rqg fixes it.

# v 0.1.3

**The Adventurer Creation Wizard now works with this module.** Before this release its Species list was empty, because the wizard only offers species templates and homelands, and the module had neither.

- **Species Templates** (11 actors): Human (Core) plus the playable elder races from the *Glorantha Bestiary*: Elf, Baboon, Centaur, Duck, Man-and-a-half, Morokanth, Dwarf (Mostali), Dark Troll, Great Troll and Trollkin. Each has its characteristic dice, move, hit locations, full base skill list and species Runes. Step 0 of the wizard lists them.
- **Adventurer Creation** (50 items): the ten Core Homelands (Sartar, Esrolia, Grazelands, the five Praxian tribes, Lunar Tarsh and Old Tarsh). Each has its cultural skill and weapon bonuses, Homeland Lore +30, Rune bonus, three starting Passions at 60% and common cults, plus the cultural stereotype and suggested occupations as wizard instructions. Step 1 of the wizard lists them. The pack also holds the specific skills and Passions they need: Customs (Heortling), Ride (Bison), Loyalty (clan) and others, and the species skills such as Darksense, Earthsense and Elfsense.
- **Homelands** (10 journals): the Core homeland write-ups, linked from each homeland item.
- All three packs sit in the *Adventurers* folder.

**Note:** the rqg wizard itself only has the Species and Homeland steps so far. Occupation, cult and skill bonus steps still happen on the character sheet.

# v 0.1.2

**New compendium: Glorantha Bestiary** (165 creatures), in the Characters folder beside NPCs & Creatures.

- Every stat block in the *Glorantha Bestiary*, from the Elder Races (elves, dwarfs, trolls, dragonewts, centaurs …) through Chaos monsters, monsters, dinosaurs, giant arthropods and animals to spirits and terrors such as the Crimson Bat and Cwim. Folders follow the book's chapters, with a subfolder where a race has several kinds (the troll subraces, Mostali, dragonewt stages, bears by size).
- Each creature has its characteristic dice and averages, hit locations with natural armor and hit points, Runes, Passions, skills, languages and attacks. Weapons in the Weapons & Shields compendium are linked with their skills; natural attacks (bites, claws, kicks) are added as natural weapons. Known spirit and Rune spells are added from the magic compendiums.
- The biography holds the stat block's notes (armor, magic, special abilities) and the page reference.
- The Compendium Browser lists them under NPCs & Creatures.

**Build tools:** `tools/extract/mupdf2xml.py` reads the books without poppler, and `parse_statblocks.py` plus `build_creatures.py` turn any book's stat blocks into actors, ready for the adventure books.

**Known gaps:** a few creatures with unusual tables (wyrms, ice worms, impalas, some spiders and skeletons) have attack lists that need a manual check, and size variants are named "Bears (2)", "Web-Spinning Spiders (3)".

# v 0.1.1

**First release: the compendiums and the Compendium Browser.**

**Compendiums**, in a *RuneQuest Compendium* folder (Magic, Adventurers, Equipment, Characters, Rules):

- **Spirit Magic** (69): every spirit spell from *The Red Book of Magic* and the Core Rulebook, sorted by cost (1 Point, 2 Points … Variable). Range, duration, Passive/Active, ritual and enchantment flags are set for the rqg spell rules.
- **Rune Magic** (449): every Rune spell from *The Red Book of Magic*, plus the Core-only ones, sorted by Rune. Each spell lists its Runes and has points, Stackable and One-use set.
- **Sorcery Spells** (58): the Core sample sorcery spells as journal entries, A–Z. The rqg system has no sorcery item type yet.
- **Runes & Techniques** (30): the Elemental, Power, Form and Condition Runes, with opposing and minor Runes linked, and the six sorcery techniques.
- **Cults** (21): every Core cult with its Runes, holy days and common Rune magic linked, plus the full cult write-up.
- **Skills** (216): every Core skill with its base chance and category, a skill per spoken language and script, and a weapon skill for every weapon (for example *1H Axe (Battle Axe)*). Dodge, Jump, Worship, Move Quietly and Spirit Combat use the rqg system's own IDs, so Dodge and Jump get their DEX-based base chance automatically.
- **Passions** (6): Devotion, Fear, Hate, Honor, Loyalty and Love.
- **Weapons & Shields** (133): every melee, missile and natural weapon and every shield from *Weapons & Equipment*, sorted by group (Axes, Swords, Bows and Crossbows …). Each has its skill link, damage, STR/DEX minimums, strike rank, hit points, ENC, price, maneuvers and rate of fire. Arrows and sling stones are ammunition.
- **Armor** (80): every piece from the armor tables, with hit locations, armor points, ENC, price and Move Quietly penalty, and armor for trolls, trollkin, ducks and elves.
- **Gear & Goods** (401): clothing, jewelry, cosmetics, tools, instruments, food and drink, herbs, adventuring gear, riding gear, vehicles, chariots, boats and minor enchantments, each with price and ENC.
- **NPCs & Creatures** (11): the pregenerated adventurers Vasana, Yanioth, Harmast, Vishi Dunn, Vostor, Sorala and Nathem, and the bison, high llama, Cousin Monkey and shadowcat. Each has characteristics, hit locations, armor, Runes, Passions, skills (category modifiers worked out), weapons, spirit and Rune magic and cult.
- **Rules Descriptions** (642): the full text of each spell, skill, Rune and cult. Items open it through the rqg description link.

**Compendium Browser**

- Open it with **RQG Compendium Browser** in the Compendium sidebar, or set a key under Configure Controls.
- Filter by type, book, folder, Rune, points and category, and search names, folders and Runes. Sort by name, type, points, price or folder.
- **Drag** a row onto a character or NPC sheet, the canvas or the sidebar. Click a row to read its description; double-click or **Open sheet** to open it; **Import to world** copies it into the world.
- **Include other compendiums** also lists other rqg Item, Actor and Journal compendiums.

**Building the packs:** run `npm install` and then `npm run build:packs` to compile `packs/_source/*.json` into the LevelDB packs Foundry loads. The scripts that read the books are in `tools/extract/`.

**Not yet included:** sorcery spells have no Rune or technique symbols (the book prints them as images); homelands and occupations; creature stat blocks from *The Red Book of Magic* and *Weapons & Equipment*.
