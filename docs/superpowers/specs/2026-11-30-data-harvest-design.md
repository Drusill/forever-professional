# In-game data harvest (vendors, drops and trainers): design

Date: 2026-11-30. Issue: #7. Status: draft, waiting for approval.

## Intent

The baked data misses sources the game can show us: `tools/REPORT.md` lists 42 classic vendor recipes with
no vendor on the map, 39 recipes "claimed but no NPC / quest found", and most new Forever drop recipes with
no known NPC. The addon quietly records, for every player, the vendor, drop and trainer sightings the baked
data doesn't have. The maintainer collects a SavedVariables file and runs a `tools/` script that prints
`overrides.json` entries to review and paste. The next build bakes them, and every player gets better
sources.

## Goals, non-goals, anti-goals

- Goals: record vendors selling a recipe item they aren't baked for; record NPCs that dropped a recipe
  item they aren't baked for; record which catalog recipes each trainer teaches (to confirm #17 later);
  record name and position of those NPCs when `NPCs.lua` doesn't have them; one default-on checkbox in the
  options window; `/fp debug` lines with what was recorded and what it cost; an export script that prints
  proposed `overrides.json` entries; additive override fields so a harvested vendor or drop adds to the
  baked list instead of replacing it.
- Non-goals: drop rates (decided: no rates, so no loot or kill counting); vendor prices and reputation (no
  consumer: nothing in the data or UI uses a vendor price, and the merchant API doesn't expose the
  reputation gate); object and container drops (GameObject and Item loot GUIDs are ignored: object
  positions would need a new override section); trainer data in the UI (#17); uploading or sharing data
  from inside the game.
- Anti-goals: any message, popup or UI for players beyond the one checkbox; a measurable cost on vendor,
  loot or trainer events; saved data that grows without bound; editing `overrides.json` from the script;
  calling Blizzard's trainer or merchant filter setters (they change the player's own windows); touching
  the shared `GameTooltip` to read trainer spells.

## Findings that shaped this

Checked in game on client 1.60.1, 2026-11-28 to 2026-11-30, with `/run` snippets:

- Registering `COMBAT_LOG_EVENT_UNFILTERED` is a protected call (`ADDON_ACTION_FORBIDDEN`). Addon code
  can't read the combat log.
- `UnitGUID("target")` returns a *secret* string in tainted code: `CanLootUnit(guid)` rejects it ("Secret
  values are only allowed during untainted execution"). `UnitIsDead("target")` works. So a kill that
  leaves nothing to loot can't be tied to an NPC ID.
- `GetLootSourceInfo(slot)` exists and returns `guid, quantity`; the GUID is not secret
  (`issecretvalue` false) and `select(6, strsplit("-", guid))` gives the NPC ID
  (`Creature-0-25949-1-5496808-5287-BDABBB283A` → 5287). `C_Loot` is a table. There is no AoE loot on
  Forever. `LOOT_OPENED` fired twice for one corpse once.
- At a merchant, `UnitGUID("npc")` is not secret (NPC 3500) and `GetMerchantNumItems()` works (17).
- `C_Map.GetBestMapForUnit("player")` (1444) and `C_Map.GetPlayerMapPosition(map, "player"):GetXY()`
  (0.7469, …) work; `UnitName("npc")` gives the NPC name ("Tarhus").
- At a profession trainer: `GetNumTrainerServices()` returns **0** while 56 services are listed;
  `GetTrainerServiceInfo(i)` returns `name, type, icon, reqLevel, category` until it returns nil past the
  end. `C_Trainer` holds `GetCategorizeTrainerUI` (false), `SetCategorizeTrainerUI` and `GetTrainerType`
  (2). `C_TooltipInfo.GetTrainerService(i).id` is the recipe spell ID (1252309, type 1), the same as
  `GameTooltip:SetTrainerService` + `GetSpell()`. Spells 1252306–1252309 are baked Blacksmithing recipes
  with `src = { "trainer" }`. The trainer GUID isn't secret (NPC 4596, not in `NPCs.lua`: no trainer is
  baked). The list only holds what the trainer window's own filter shows.

In the code:

- `ns.RecipeForItem(itemID)` (`Tooltip.lua:8`) is the item → `{ {line, spellID}... }` index over `teach`,
  built on first use from baked data only. The harvest reuses it.
- `ns.On(event, fn)` (`Core.lua:24`) registers events in `pcall`. `ns.Setting(key)` reads settings with
  defaults; `InitDB` fills missing top-level keys, so new keys need no `db.version` bump.
- `/fp debug` prints `UsedIn.DebugLines` only, which returns early ("off") when `tooltipUsedIn` is off.
- The options window lists rows from a table of `{ group, key, label }` (`UI/Options.lua:16`).
- `tools/overrides.json` already has an `npcs` section (`merge.apply_npc_overrides`, `merge.py:214`): name,
  sub, faction, map, x, y, instance, areas, partial is fine. Its `_readme` doesn't mention it. No new
  pipeline section is needed for missing NPCs.
- Recipe overrides *replace* a field. A harvested vendor written as `"vendors": [...]` would freeze the
  baked list: a later upstream vendor would be hidden. `apply_overrides` runs before `build_entities`, so
  any NPC ID added to a recipe gets its name and position from ForeverDB when ForeverDB knows it.
- `tools/fpdata/luaparse.find_assignments` parses `Name = { ... }` assignments, which covers both the
  SavedVariables file and `ns.Data.Recipes[...] = { ... }` / `ns.Data.NPCs = { ... }`.
- The mock has no merchant, loot, trainer, map or `C_TooltipInfo` API, no `date`, and `UnitGUID` only
  answers `"player"`.

## Decisions (made with the user)

1. **No rates.** The addon records "NPC X dropped recipe item Y" only; the export proposes the drop with an
   unknown rate (`[npc]`). No loot or kill counting.
2. **On for everyone**, with a default-on checkbox in the options window: the only UI the feature adds.
3. **The export prints a proposal only.** It never writes to the repo.

## Design

### Saved data

`ForeverProfessionalDB.harvest` (boolean, default `true`) is the setting. The data lives in
`ForeverProfessionalDB.harvested`, account-wide, every value a day string (`"2026-11-30"`, the first
sighting) so the export can cite evidence:

```lua
harvested = {
    vendors  = { [npcID] = { [itemID] = day } },   -- recipe items this NPC sells and isn't baked for
    drops    = { [npcID] = { [itemID] = day } },   -- recipe items this NPC dropped and isn't baked for
    trainers = { [npcID] = { [spellID] = day } },  -- catalog recipes this trainer teaches
    npcs     = { [npcID] = { name, map, x, y, day } },  -- only NPCs missing from ns.Data.NPCs
}
```

- `x`, `y` are 0–100 with one decimal, like `NPCs.lua`: the player's position when the window opened (next
  to the NPC or corpse). `map` and the position are left out when `GetBestMapForUnit` gives nil.
- `name` comes from `UnitName("npc")` at vendors and trainers. Drop NPCs have no name: the target GUID is
  secret, so the target can't be matched to the corpse. The pipeline fills the name from ForeverDB.
- Bounded by construction: keys are catalog recipe items, catalog spells and the NPCs that offer them, and
  each pair is stored once (first day wins). At login, pairs the baked data now has (after an update), spells
  no longer in the catalog, and `npcs` entries that `NPCs.lua` now has or nothing references are pruned.

### Recording (`Harvest.lua`, new)

Each handler returns at once when `ns.Setting("harvest")` is false, and wraps its work in `pcall` +
`geterrorhandler`, so a failure never breaks the vendor, loot or trainer window. Recording logic is
frame-free functions (`Harvest.RecordVendor(npcID, itemIDs)`, `RecordDrop`, `RecordTrainer`, `Prune`); the
event glue reads the client API and calls them.

- **Vendor** (`MERCHANT_SHOW`, and `MERCHANT_UPDATE` in case items arrive late): NPC ID from
  `UnitGUID("npc")`; for each `GetMerchantItemID(i)` with `ns.RecipeForItem` entries, record the pair unless
  every recipe the item teaches already lists the NPC in `vendors`.
- **Drop** (`LOOT_OPENED`): for each slot of type item, take the item ID from `GetLootSlotLink`; only for a
  recipe item call `GetLootSourceInfo`, keep `Creature-` GUIDs, and record the pair unless every recipe the
  item teaches already lists the NPC in `drops` or `vendors` (the pipeline's vendor-is-never-a-drop rule).
  A second `LOOT_OPENED` for the same corpse rescans its few slots and records nothing new. (Skipping a
  known corpse would need its GUID, which only `GetLootSourceInfo` gives: the very call the recipe-item check
  saves.)
- **Trainer** (`TRAINER_SHOW`, and `TRAINER_UPDATE` for filter changes): walk `GetTrainerServiceInfo(i)`
  from 1 until it returns nil (cap 500, since `GetNumTrainerServices` returns 0), read
  `C_TooltipInfo.GetTrainerService(i).id`, keep spells in `ns.Data.Recipes`, record them.
- **NPC info**: on the first recorded pair of an NPC missing from `ns.Data.NPCs` and from `npcs`, store its
  name (when there is one), map and position.
- **Cost**: each handler times itself with `debugprofilestop`; per event the addon keeps calls, total and
  slowest ms, and pairs recorded this session.

### `/fp debug`

The command prints the existing "Used in" lines, then the harvest lines (whether or not "Used in" is on):

```
Harvest: on. Saved: 3 vendor items at 2 vendors, 5 drops from 4 NPCs, 41 spells at 2 trainers, 4 NPCs.
This session: 1 vendor item, 2 drops, 41 trainer spells.
Cost: vendor 2 calls (0.4 ms, slowest 0.3); loot 12 calls (0.6 ms, slowest 0.2); trainer 3 calls (6.1 ms, slowest 3.0).
```

With the setting off: `Harvest: off.` plus the saved counts.

### Options window

One new row in its own group: **Data** — "Record recipe sources missing from the addon's data (vendors, drops,
trainers)". Turning it off stops recording; saved data stays until the next export or until it's pruned.

### Additive overrides (`tools/`, needs approval)

`apply_overrides` gains two recipe fields that add instead of replace:

- `"addVendors": [npcID, ...]`: appended to `vendors` when missing; `vendor` joins `sources` and leaves
  `unverified`.
- `"addDrops": [[npcID], [npcID, chance%], ...]`: appended to `drops` when the NPC isn't there and isn't a
  vendor of the recipe; `dropTotal` grows; `drop` joins `sources` and leaves `unverified`; `unknown` becomes
  false.

The `_readme` documents them and the existing `npcs` section. `tools/README.md` documents both and the
export.

### Export script (`tools/harvest_export.py`, needs approval)

`python tools/harvest_export.py "<WoW>\_forever_\WTF\Account\<ACCOUNT>\SavedVariables\ForeverProfessional.lua"`

Standard library only. It parses the SavedVariables file and the baked `Data/Recipes/*.lua` and
`Data/NPCs.lua` with `fpdata/luaparse.py`, reads `tools/overrides.json`, and prints to stdout:

1. A JSON object `{"recipes": {...}, "npcs": {...}}` ready to paste:
   - per recipe spell (all spells a harvested item teaches): `addVendors` / `addDrops` with the NPCs the baked
     data and the existing overrides don't already have, plus `"_evidence": "Harvested in game: vendor 3500
     sells item 12345 (2026-11-30); NPC 12418 dropped item 6789 (2026-11-30)"`. When `overrides.json` already
     has an entry for that spell, `"_note": "Merge into the existing entry"`.
   - per NPC that a proposed vendor or drop references, missing from `NPCs.lua` and from the overrides'
     `npcs` (trainers go in the report only, so unused trainer NPCs aren't baked): `name` (when known), `map`, `x`, `y`,
     `_evidence`, and `"_note": "Rebuild first; add only if the report still shows this NPC without a
     position"` (ForeverDB may already know it, and an override would replace its position).
2. A plain-text trainer report (for #17, not overrides): each trainer with name, map, position and how many
   catalog spells it teaches, and the spells whose baked `src` lacks `trainer`.

It never writes a file. Pairs already covered are skipped silently; a summary line counts proposed and
skipped pairs.

## Tests

- Addon (`tests/test_harvest.py`, new; mock extended): recording from a mocked merchant, loot window and
  trainer window; skipping pairs the baked data has (vendor already listed, drop already listed, NPC that
  vendors the item); no second record for the same pair or corpse; non-recipe items and `GameObject-` GUIDs
  ignored; NPC info stored only for NPCs missing from `NPCs.lua`; the setting off records nothing; pruning
  at login; the trainer walk stops at nil and ignores spells outside the catalog; `/fp debug` lines; the
  options row. Existing `/fp debug` and options tests are pinned first.
- Tools (`tools/tests/test_harvest_export.py`, new; `test_pipeline.py` extended): `addVendors` / `addDrops`
  in `apply_overrides`; the export turns a synthetic SavedVariables sample (`tools/tests/fixtures/`, no real
  account, realm or character names) into the expected JSON and trainer report, skipping covered pairs.

## Docs

`AGENTS.md`: client facts above (dated), layout (`Harvest.lua`, the export script), saved variables
(`harvest`, `harvested`). `README.md`: what the addon records and how to turn it off. `tools/README.md`:
the export and the additive overrides.
