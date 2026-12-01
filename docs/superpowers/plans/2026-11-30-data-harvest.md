# In-game Data Harvest Implementation Plan

> Steps use checkbox (`- [ ]`) syntax for tracking. Implement task by task, test first.

**Goal:** The addon quietly records the vendor, drop and trainer sightings the baked data doesn't have, for
every player, behind one default-on option. `/fp debug` shows what was recorded and what it cost. A `tools/`
script reads a SavedVariables file and prints `overrides.json` entries, which the pipeline applies through
new additive fields.

**Architecture:** `Harvest.lua` (new) holds frame-free recording functions plus thin event glue for
`MERCHANT_SHOW`/`MERCHANT_UPDATE`, `LOOT_OPENED` and `TRAINER_SHOW`/`TRAINER_UPDATE`, the login prune, the
cost stats and its `/fp debug` lines. It reuses `ns.RecipeForItem` (`Tooltip.lua`), `ns.On` and
`ns.Setting` (`Core.lua`). `UI/Options.lua` gets one row. On the tools side, `fpdata/merge.py` learns
`addVendors` / `addDrops`, and `tools/harvest_export.py` (new) prints the proposal.

**Tech Stack:** Lua 5.1 (WoW Forever client, interface 16001); Python 3.12 `unittest` + `lupa` against
`tests/wow_mock.lua`; Python stdlib for `tools/`.

**Spec:** `docs/superpowers/specs/2026-11-30-data-harvest-design.md` (issue #7)

## Global Constraints

- Branch `feat/7-data-harvest` (off `develop`), one commit per task, don't push. Conventional Commits, no
  `Co-Authored-By` or AI attribution. The pull request into `develop` says `Closes #7`, opened only when the
  user asks.
- Test first: watch each new test fail, then make it pass. Pin shared code with tests before changing it
  (Tasks 8 and 9 pin `/fp debug` and the options window first).
- After every addon change: `mise exec -- python -m unittest discover tests`. After every tools change:
  `mise exec -- python -m unittest discover tools/tests`. The whole suite stays green.
- New Lua file `Harvest.lua`, listed in the TOC after `Tooltip.lua` with
  ` [AllowLoadGameType camelot][ExcludeLoadGameType classic]` (Task 4). TOC changes need a full client
  restart in game.
- Never edit `ForeverProfessional/Data/` or the community addons. No new top-level folders (the fixture goes
  in `tools/tests/fixtures/`). The `tools/` changes are those the user approved with this plan.
- The mock behaves like the client: `C_Item` getters throw on nil; registering an unknown event throws (all
  events go through `ns.On`); `GetNumTrainerServices` returns 0 like Forever.
- Fixtures are synthetic: no real account, realm or character names.
- Silent for players: no `ns.Print` from the harvest, no UI beyond the options row. Every user-visible
  string goes through `Locale.lua`.
- Handlers stay cheap: setting check first, recipe-item check before any other API call, each pair stored
  once.

## Tasks

### Task 1: additive recipe overrides (`tools/`)

Files: `tools/fpdata/merge.py`, `tools/tests/test_pipeline.py`, `tools/overrides.json` (`_readme` only),
`tools/README.md`.

- [ ] RED in `MergeTests`: `addVendors: [123]` appends 123 to a recipe's `vendors`, keeps the baked ones,
      doesn't duplicate an existing ID, adds `vendor` to `sources` and removes it from `unverified`.
- [ ] RED: `addDrops: [[456]]` appends `(456, None)` to `drops`, raises `dropTotal`, adds `drop` to
      `sources`, clears `unverified` "drop" and `unknown`; an NPC already in `drops` or in `vendors` is not
      added.
- [ ] RED: the added NPC lands in `build(...)["npcs"]` (entities are built after overrides).
- [ ] Pin: the existing `test_overrides` (replace semantics, `remove`) passes unchanged.
- [ ] GREEN in `apply_overrides`. Document `addVendors`, `addDrops` and the `npcs` section in the `_readme`
      string and in `tools/README.md` (Merge rules → Overrides).
- [ ] Run tools tests. Commit `feat(tools): additive vendor and drop overrides`.

### Task 2: export script (`tools/`)

Files: `tools/harvest_export.py` (new), `tools/tests/test_harvest_export.py` (new),
`tools/tests/fixtures/ForeverProfessional.lua` (new, synthetic), `tools/README.md`.

- [ ] Fixture: a SavedVariables file shaped like the client writes it (`ForeverProfessionalDB = { ["harvested"] = {...}, ... }`,
      with a fake `chars` entry `Player-0-00000001` named "Testchar"), holding: a vendor pair already
      baked, a new vendor pair, a new drop pair, a drop pair whose NPC is a baked vendor of the item, a
      trainer with two catalog spells (one whose `src` lacks `trainer`), an NPC missing from `NPCs.lua`, and
      an NPC already in it. Use real spell / item / NPC IDs from `Data/` so the baked lookups are real; the
      test reads expected values from the data instead of hardcoding where it can.
- [ ] RED: `load_harvest(path)` returns the `harvested` table; a file without it returns empty sections.
- [ ] RED: `propose(harvest, recipes, npcs, overrides)` returns `{"recipes", "npcs"}` with `addVendors` /
      `addDrops` only for uncovered pairs, every spell the item teaches, `_evidence` with NPC, item and day,
      `_note` when `overrides.json` already has the spell; pairs already in the overrides' `addVendors` /
      `addDrops` / `vendors` / `drops` are skipped.
- [ ] RED: `npcs` proposals only for NPCs missing from `NPCs.lua` and the overrides' `npcs`, with the
      rebuild `_note`; no `name` key for drop-only NPCs.
- [ ] RED: `trainer_report(...)` lists each trainer (name, map, position, spell count) and the spells whose
      `src` lacks `trainer`.
- [ ] RED: `main([path])` prints the JSON then the report and a summary line, writes no file (check the
      repo's `overrides.json` bytes are unchanged), and exits non-zero with a clear message for a missing
      file.
- [ ] GREEN with `fpdata.luaparse.find_assignments` for the SavedVariables and the data files. Document
      the command in `tools/README.md`.
- [ ] Run tools tests. Commit `feat(tools): export harvested sources as override proposals`.

### Task 3: mock client APIs

Files: `tests/wow_mock.lua`, `tests/test_mock.py`.

- [ ] RED in `test_mock.py`, then GREEN in the mock, all driven by `mock.*` tables the tests fill:
      `mock.merchant = { npc = "Creature-0-1-1-1-3500-ABC", name = "Vendor", items = {itemID...} }` behind
      `UnitGUID("npc")`, `UnitName("npc")`, `GetMerchantNumItems`, `GetMerchantItemID`;
      `mock.loot = { {item = id, source = guid} ... }` behind `GetNumLootItems`, `GetLootSlotType` (1 item,
      2 money), `GetLootSlotLink`, `GetLootSourceInfo`; `mock.trainer = { npc, name, services = {spellID...} }`
      behind `GetNumTrainerServices` (returns 0), `GetTrainerServiceInfo` (nil past the end),
      `C_TooltipInfo.GetTrainerService(i)` (`{ id = spellID, type = 1 }`); `mock.map = { id = 1444, x = 0.7469, y = 0.3112 }`
      behind `C_Map.GetBestMapForUnit` and `C_Map.GetPlayerMapPosition(...):GetXY()`; `mock.today` behind
      `date("%Y-%m-%d")`. `UnitGUID("player")` keeps working.
- [ ] Run addon tests. Commit `test(mock): merchant, loot, trainer and map APIs`.

### Task 4: harvest skeleton, setting and login prune

Files: `ForeverProfessional/Harvest.lua` (new), TOC, `ForeverProfessional/Core.lua` (defaults),
`tests/test_harvest.py` (new).

- [ ] RED: after login, `ns.db.harvested` has empty `vendors`, `drops`, `trainers`, `npcs`, and
      `ns.Setting("harvest")` is true.
- [ ] RED: `Harvest.Prune()` at login drops a saved vendor pair the baked data now has, a drop pair the
      baked data now has, a trainer spell missing from the catalog, an `npcs` entry `NPCs.lua` now has, and
      an `npcs` entry nothing references; keeps the rest.
- [ ] GREEN: `harvest = true` and `harvested = {}` in `DEFAULTS`; `Harvest.lua` fills the sections and prunes
      on `PLAYER_LOGIN`. List it in the TOC.
- [ ] Run addon tests. Commit `feat(harvest): saved harvest data and login prune`.

### Task 5: vendors

Files: `Harvest.lua`, `tests/test_harvest.py`.

- [ ] RED: `MERCHANT_SHOW` at a vendor selling a recipe item whose recipe doesn't list it records
      `vendors[npc][item] = today` and `npcs[npc] = { name, map = 1444, x = 74.7, y = 31.1, day }` when the
      NPC is missing from `NPCs.lua`.
- [ ] RED: a recipe item already baked for that NPC, a non-recipe item, and a second `MERCHANT_SHOW` /
      `MERCHANT_UPDATE` record nothing new (the first day stays); a baked NPC gets no `npcs` entry; with the
      setting off nothing is recorded; a client error inside the handler goes to `geterrorhandler` and
      doesn't escape.
- [ ] GREEN: `Harvest.RecordVendor(npcID, name, itemIDs)` plus event glue, timed into the stats.
- [ ] Run addon tests. Commit `feat(harvest): record vendors missing from the data`.

### Task 6: drops

Files: `Harvest.lua`, `tests/test_harvest.py`.

- [ ] RED: `LOOT_OPENED` with a recipe item from a `Creature-` GUID whose recipe doesn't list that NPC
      records `drops[npc][item]` and an `npcs` entry without `name`.
- [ ] RED: skipped: NPC already in the recipe's `drops`; NPC in its `vendors`; money and non-recipe slots
      (and `GetLootSourceInfo` is not called for them: the mock counts calls); `GameObject-` and `Item-`
      GUIDs; a second `LOOT_OPENED` for the same corpse records nothing new (no corpse skip: it would need
      `GetLootSourceInfo` on every slot); setting off.
- [ ] GREEN: `Harvest.RecordDrop(npcID, itemID)` plus event glue.
- [ ] Run addon tests. Commit `feat(harvest): record recipe drops missing from the data`.

### Task 7: trainers

Files: `Harvest.lua`, `tests/test_harvest.py`.

- [ ] RED: `TRAINER_SHOW` records `trainers[npc][spell]` for each listed service in `ns.Data.Recipes`,
      walking past `GetNumTrainerServices() == 0` until `GetTrainerServiceInfo` returns nil; spells outside
      the catalog are ignored; the walk stops at 500; `TRAINER_UPDATE` adds newly listed spells only; an
      `npcs` entry with name and position for the trainer; setting off records nothing.
- [ ] GREEN: `Harvest.RecordTrainer(npcID, name, spellIDs)` plus event glue.
- [ ] Run addon tests. Commit `feat(harvest): record the recipes each trainer teaches`.

### Task 8: `/fp debug`

Files: `Harvest.lua`, `Core.lua`, `Locale.lua`, `tests/test_harvest.py`, `tests/test_used_in.py`.

- [ ] Pin: the existing `/fp debug` tests in `tests/test_used_in.py` pass unchanged after the change.
- [ ] RED: `/fp debug` ends with the harvest lines (on/off, saved counts, this session's counts, per-event
      calls / total / slowest ms) after a vendor, a loot and a trainer event in the mock, also when
      `tooltipUsedIn` is off.
- [ ] GREEN: `Harvest.DebugLines()`; the `debug` command prints `UsedIn.DebugLines` then
      `Harvest.DebugLines`. Strings in `Locale.lua`.
- [ ] Run addon tests. Commit `feat(harvest): /fp debug shows what was recorded and its cost`.

### Task 9: options row

Files: `UI/Options.lua`, `Locale.lua`, `tests/test_options.py`.

- [ ] Pin: the existing options tests pass unchanged.
- [ ] RED: the options window has a "Data" group with the harvest row, checked by default; unchecking it
      sets `ns.db.harvest = false` and a following `MERCHANT_SHOW` records nothing.
- [ ] GREEN: one row `{ group = L.OPTIONS_DATA, key = "harvest", label = L.OPTIONS_HARVEST }`.
- [ ] Run addon tests. Commit `feat(options): switch to turn the data harvest off`.

### Task 10: docs

Files: `AGENTS.md`, `README.md`, `tools/README.md` (check), `docs/ideas.md` (check).

- [ ] `AGENTS.md`: client facts from the spec, dated 2026-11-28/30 (protected CLEU, secret target GUID,
      loot source API, merchant and trainer GUIDs readable, `GetNumTrainerServices` 0 and the walk,
      `C_TooltipInfo.GetTrainerService`, map position); layout (`Harvest.lua`, `tools/harvest_export.py`);
      saved variables (`harvest`, `harvested`).
- [ ] `README.md`: what the addon records, that it never leaves the computer unless the player sends the
      file, and how to turn it off.
- [ ] Run both test suites. Commit `docs: describe the data harvest and its client facts`.

## In-game checklist (after Task 10)

Full client restart first (new TOC entry). `/fp debug` after each step.

1. **Vendor:** visit a vendor selling a recipe the addon lacks a vendor for (from `tools/REPORT.md`), or any
   recipe vendor. Expect the vendor counts to rise for a missing one, and stay put at a baked one.
2. **Trainer:** open a profession trainer. Expect "N spells at 1 trainer" with N close to the listed
   services that are recipes. Change the trainer's filter: the count only grows.
3. **Kill with loot:** loot a mob that drops a recipe item (or check that an ordinary corpse adds nothing:
   loot calls rise, drops don't).
4. **Kill without loot:** kill a mob with nothing to loot: loot calls don't move.
5. **Off switch:** untick the option, visit a vendor: nothing new is recorded. Tick it again.
6. **Export:** `/reload` (writes SavedVariables), then run
   `mise exec -- python tools/harvest_export.py "C:\Program Files (x86)\World of Warcraft\_forever_\WTF\Account\<ACCOUNT>\SavedVariables\ForeverProfessional.lua"`.
   Expect JSON with the vendor, trainer report with the trainer, and no file changes (`git status` clean).
7. BugSack stays empty throughout.
