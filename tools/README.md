# Data pipeline

Builds the addon's baked data in `ForeverProfessional/Data/` from pinned upstream sources. These are the facts the game client won't tell an addon: the full recipe list, skill thresholds, categories, and where each recipe comes from. Names, icons, reagents and learned status are read live in game.

Needs Python 3.9+ and `git` (standard library only, nothing to `pip install`).

## Run

From the repo root:

```
python tools/build_data.py            # download what's missing, then build
python tools/build_data.py update     # move the pins to the newest upstream data, then build
python tools/build_data.py build      # build from tools/.cache only, no network
python -m unittest discover tools/tests
```

Each build writes:
- `ForeverProfessional/Data/*.lua`: the data files (include `Data/Data.xml` from the addon TOC)
- `tools/REPORT.md`: coverage numbers and the list of gaps to fix

`update` also rewrites `tools/sources.lock.json`. Commit the lock, the data and the report together.

Use `--whatstraining "<AddOns>\WhatsTraining\Crafting\Recipes\Camelot"` to build from your installed copy of WhatsTraining instead of the pinned commit.

## Harvest export

The addon records, for every player who leaves its "Data" option on, the vendors, drops and trainers the baked data doesn't have (`ForeverProfessionalDB.harvested`). To turn a SavedVariables file into override proposals:

```
python tools/harvest_export.py "<WoW>\_forever_\WTF\Account\<ACCOUNT>\SavedVariables\ForeverProfessional.lua"
```

`/reload` or log out first: the game writes the file then. The script prints, and never writes anything:

1. a JSON object `{"recipes": {...}, "npcs": {...}, "trainers": {...}}`: `addVendors` / `addDrops` for the sightings neither the baked data nor `overrides.json` has, and for each trainer seen a `teaches` list of the catalog recipes it showed that the data doesn't link to it yet, each with `_evidence`. A trainer window lists the trainer's whole list (recipes above the character's skill and ones already known too), so a fresh `teaches` entry is that trainer's complete list. Review each entry and paste the ones you trust into `overrides.json`; an entry with `_note: "Merge into the existing entry"` belongs inside the existing recipe or trainer entry. Rebuild before exporting again: a trainer covered by a `line` + `upTo` cap counts as covered only once the data is rebuilt. Paste an `npcs` entry only if the rebuilt report still shows that NPC without a position (ForeverDB usually knows it);
2. a summary line.

Rates aren't harvested: drops are proposed as `[npc]` (unknown rate).

## Sources

| Source | What we take | Licence | Pin |
|---|---|---|---|
| [WhatsTraining](https://github.com/fusionpit/WhatsTraining) `Crafting/Recipes/Camelot` | Recipe list, learn skill, source types, trainer cost, vendor NPCs, quests, reputation and Merchant's Favor gates, bound flag, faction side | MIT | commit |
| [ForeverDB](https://github.com/foreverfraddons/forever-db) `forever.json.gz` | Drop NPCs and rates, object and container drops, vendors, quest rewards, recipe item ↔ spell, NPC / object / quest names, factions, map positions, localized names | GPL-3.0; its loot counts include Drop Tables (valcheffnet/DropTables), data CC BY-SA 4.0 | `meta.hash` (only the rolling `latest` release carries the file) |
| [AllTheThings](https://github.com/ATTWoWAddon/AllTheThings) `.contrib/.db/forever/.config/.wago/SkillLineAbility` | Skill thresholds (yellow / grey), category ID, auto-learned flag | MIT; Blizzard game data | commit + client build |
| [wago.tools](https://wago.tools) `TradeSkillCategory` | Category names and tree | Blizzard game data | client build. Optional: if it can't be fetched, the build keeps category IDs and the addon caches names in game |

ForeverDB is GPL-3.0, so the addon is GPL-3.0 (see `LICENSE`).

Open question on ForeverDB's provenance: it doesn't scrape Wowhead itself, but its README says QuestieDB's generated delta-base "was built by the Questie team from Wowhead's Forever pages", and its build can leave that part out (`QUESTIE_GENERATED=off`). The pinned release lists QuestieDB (Forever) in `meta.sourceList` but doesn't record how that switch was set, so some NPC positions and quests may come from Wowhead indirectly. Ask the ForeverDB maintainers before treating its quest and NPC data as Wowhead-free.

## Merge rules

- **Recipe list:** WhatsTraining. Profession rank spells (Journeyman, Expert…) go to `Ranks.lua`, not the recipe list.
- **Thresholds:** orange = WhatsTraining's learn skill; yellow = `TrivialSkillLineRankLow`; grey = `TrivialSkillLineRankHigh`; green = their midpoint.
- **Recipe item:** WhatsTraining's `teach`, plus any recipe item ForeverDB's ItemEffect says teaches the spell.
- **Vendors:** union of WhatsTraining and ForeverDB. An NPC that sells the item is never also listed as a drop (ForeverDB sometimes lists vendors as 0% drops).
- **Drops, objects, containers:** ForeverDB. The 12 best rates are kept, plus a total. Rate `nil` means unknown, which is still true of most new Forever drops. A creature drop rate that ForeverDB worked out from fewer than 5 observed drops (its `seen` counts) is baked as unknown, so it can't outrank measured rates; the NPC stays listed.
- **Quests:** union of WhatsTraining and ForeverDB, with quest givers from ForeverDB.
- **Source types (`src`):** `auto` (learned with the profession: AcquireMethod 1), `trainer`, `vendor`, `quest`, `drop`, `object`, `container`, `crafted`, `worldObject`.
- **`unverified`:** WhatsTraining claims a source type but no NPC or quest is known. The type is kept so the UI can say "Vendor (unknown)".
- **`unknown`:** no source at all.
- **Positions:** the uiMap with the most spawn points, first point, in 0–100 coordinates. On a tie between a capital's map (1453 Stormwind, 1454 Orgrimmar, 1455 Ironforge, 1456 Thunder Bluff, 1457 Darnassus, 1458 Undercity) and another map of the same continent, the capital wins, so Thunder Bluff NPCs aren't placed on Mulgore (a capital spot on another continent is a ForeverDB artifact and never wins). Dungeon bosses with no map point get `instance` (the instance map ID) instead.
- **Overrides:** `tools/overrides.json` is applied last and wins (see its `_readme`). Put hand-verified fixes there, with `_evidence`.
  - A recipe field such as `vendors` or `drops` replaces the baked list, which then stops following upstream. To add to it instead, use `addVendors: [npc]` and `addDrops: [[npc]]` (or `[[npc, chance%]]`): NPCs already listed are skipped, an NPC that sells the item is never added as a drop, and the source type joins `src` and leaves `unverified`. This is what the harvest export proposes.
  - The `trainers` section links trainer recipes to trainer NPCs, one entry per NPC ID. `teaches: [spell...]` lists exactly what that trainer teaches (the harvest export writes these; a listed recipe without a trainer source gains one). `line` + `upTo` (+ `except: [spell...]`) covers every recipe of that profession with a `trainer` source and `learn` ≤ `upTo`: a cap never turns a vendor recipe into a trainer recipe. `exclusive: true` (with `teaches` only) marks a gimmick trainer (a specialization, Annora-like): caps skip its recipes. An entry has exactly one of `teaches` or `upTo`; `upTo` needs `line`; `exclusive` needs `teaches`; a malformed entry stops the build. Spells not in the catalog are skipped and named in the report. Every trainer NPC joins `NPCs.lua`, with name, faction and position from ForeverDB (fix them in `npcs`).
  - A trainer standing in a dungeon gets its entrance in `Instances.lua`: ForeverDB's first entrance of the dungeon whose area is on that instance map (`area` → `dng`). The `instances` section (`"70": { "map": 1418, "x": 65.2, "y": 43.5 }`) picks another one. Only trainer instances are baked.
  - The `npcs` section sets an NPC's `name`, `sub`, `faction`, `map`, `x`, `y`, `instance` or `areas` (partial is fine). An NPC that a recipe override adds gets its name and position from ForeverDB when ForeverDB knows it; use `npcs` only when it doesn't, or places it wrong.

## Data format

See the docstring at the top of `fpdata/emit_lua.py`. A recipe line looks like this:

```lua
[1255143] = { learn = 35, yellow = 40, green = 40, grey = 40, cat = 2560, creates = 252427, teach = 252764,
  bound = false, src = { "trainer", "vendor" }, trainer = 500, vendors = { 258306 }, new = true },
```

and its vendor in `NPCs.lua`:

```lua
[258306] = { name = "Granny Finespindle", sub = "Leatherworking Recipes", faction = "A", map = 1455, x = 39.2, y = 33.6, areas = { 1537 } },
```

## Layout

```
tools/
  build_data.py        CLI
  harvest_export.py    in-game harvest → overrides.json proposals (prints only)
  sources.lock.json    pins
  overrides.json       hand fixes
  REPORT.md            generated
  fpdata/              fetch, parsers (Lua tables, CSV, ForeverDB), merge, Lua emitter, report
  tests/               unit tests (python -m unittest discover tools/tests), fixtures/ (synthetic SavedVariables)
  .cache/              downloads (git-ignored)
```
