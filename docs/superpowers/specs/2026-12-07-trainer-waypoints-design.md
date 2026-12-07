# Trainer locations and waypoints for trainer recipes: design

Date: 2026-12-07. Issue: #17. Status: approved 2026-12-07, amended after the final review the same day (see "Changes after the final
review"). Release: 0.3.0, before #25.

## Intent

A player reported that trainer recipes only say "Trainer · cost": nothing tells them which trainer has the
recipe or where it stands. Most trainer recipes are taught by every trainer of the profession up to some
skill, but the ones players get stuck on come from a single trainer: the Artisan Blacksmithing recipes
from Brikk Keencraft in Booty Bay, the late Enchanting recipes from Annora inside Uldaman, and the
specialization recipes from their specialization trainers. A trainer recipe should list the trainers the
shown character can use, each with its zone and a waypoint, the way vendor recipes list vendors.

## Goals, non-goals, anti-goals

- Goals: link trainer recipes to the trainers that teach them, from hand-checked data; one source card per
  trainer the selected character's faction can use, with zone, coordinates and a waypoint; a dungeon
  trainer shows the instance name and a waypoint to the instance entrance; the harvest export proposes
  trainer entries from in-game trainer lists; the harvest stops re-recording pairs the data has; the
  report counts trainer recipes no trainer covers.
- Non-goals: complete coverage in this release (coverage grows through `overrides.json`); Alliance
  trainers beyond what is hand-checked (the maintainer plays Horde); entrance waypoints for dungeon drop
  bosses (easy follow-up, see "Left out"); profession rank spells (Journeyman, Expert...) in `Ranks.lua`;
  the nearest trainer or distance sorting.
- Anti-goals: naming a trainer that doesn't teach the recipe. A missing name costs the player a search, a
  wrong one costs a trip. When the data doesn't know, the card stays "Trainer · cost" as today. Also:
  deriving trainers or tiers from ForeverDB subnames; scraping Wowhead (manual checks only).

## Findings that shaped this

From the maintainer's harvest (SavedVariables, 13 trainers, 2026-11-30 to 2026-12-04) and in-game checks
on 2026-12-06:

- **A trainer's title doesn't predict what it teaches.** Nogg is "Expert Engineer" and teaches recipes up
  to 150; Saru Steelfury is "Artisan Blacksmith" and stops at 190 (Steel Plate Helm, 9935); Kamari
  ("Journeyman Leatherworker") and Thrag Stonehoof ("Journeyman Blacksmith") stop at 50. Wowhead agrees
  for Nogg and Saru (checked by the maintainer). So each trainer gets its own cap, never one per tier.
- **A harvested list is the trainer's complete list.** The trainer window listed recipes above the
  character's skill (Meilosh's Tailoring list goes to 210; the only tailor is at 150) and recipes the
  character already knew (Salvador knows all 80 of Brikk's). Meilosh (11557) really is a Tailoring trainer
  on Forever (1–210) and also sells reputation patterns.
- **Expert and higher trainers only open for characters with the profession.** Thrag (Journeyman) showed
  his list to a level 1 without Blacksmithing; Karn Stonehoof (Expert) refused a level 1 with it; Jaxin
  Chong and Grarnik Goodstitch (Expert, Booty Bay) refused a level 60 without the profession; Zap
  Farflinger asked for a Goblin Engineer. So the harvest only covers professions the maintainer's
  characters have; the rest is checked by hand on Wowhead.
- **Specialization recipes come from specialization trainers.** Brikk teaches Blacksmithing 15–250 except
  the specialization recipes; Borgosh Corebender (11178) teaches the four Weaponsmith recipes (10003,
  10007, 10011, 10015); the Armorsmith pair (9954, 9974) wasn't seen. The three Argent Dawn recipes at 300
  (28242–28244) are on no visited list. Gimmicks per profession (maintainer): Enchanting's last trainer is
  Annora in Uldaman; Tailoring, Blacksmithing (with Swordsmith, Axesmith, Hammersmith under Weaponsmith),
  Leatherworking and Engineering have specializations; Alchemy unknown (ForeverDB names two Master
  Alchemists).
- **Caps aren't exact.** Karolek (cap 150) doesn't teach four Leatherworking recipes under 150 (3774, 7147,
  7151, 9196); Zamja and Ortak Lomgok skip two Cooking recipes at 175.
- **No source marks gimmick recipes or links trainers to recipes.** WhatsTraining has `source = {
  "trainer" }` and `cost` only; the client's SkillLineAbility and the categories have no specialization
  marker; ForeverDB has no trainer table and no trainer flag (searched every table). ForeverDB does have
  every NPC's name, subname, faction (`nfac`) and position, and names the gimmick trainers (Master
  Dragonscale / Elemental / Tribal Leatherworkers, Master Gnome / Goblin Engineers, Master Shadoweave
  Tailors, Okothos Ironrager <Armorsmith>, Annora...). Its subnames mix trainers and merchants
  ("Weaponsmith", "Superior Weaponsmith").
- **Instance entrances are in ForeverDB.** `dng[areaID] = [name, parentArea, [uiMap, x*10, y*10, ...]]`
  gives entrances for 134 of 232 dungeons; `area[areaID][1]` is the area's map ID, which links an instance
  map ID to its dungeon: area 1337 is `["Uldaman", 70, ...]`, Annora's world position is `spw = [[70,
  -160, 197]]`, and `dng["1337"]` lists two Badlands entrances, (44.6, 12.1) and (65.2, 43.5).
- **City NPCs can land on the zone map.** ForeverDB gives Thrag Stonehoof a spot on both Mulgore (1412:
  38.6, 36.9) and Thunder Bluff (1456: 39.4, 56.7); `ForeverDB.position` breaks the tie toward the lower
  map ID, so Thunder Bluff NPCs (vendors today, trainers soon) read "Mulgore (38.6, 36.9)".
- **In instances `UnitGUID("npc")` can be secret** (Dire Maul vendor, 2026-12-02), so the harvest
  probably can't record Annora's list even with an enchanter. Her list comes from Wowhead.
- In the code: `Model.SourceCards` builds one generic trainer card (`Model.lua:642`); vendor cards come from
  `NPCCard` with zone, coordinates and `Waypoint(npc)`; `M.Usable(npcID, faction)` treats unknown and
  "AH" factions as usable; `ZoneName` falls back to `GetRealZoneText(instance)`; the detail pane shows a
  "Dungeon" badge only when a card has `instance` and no waypoint (`UI/Detail.lua:585`). `NPCs.lua` only
  holds NPCs a recipe references, so trainer NPCs are mostly missing today.

## Approaches

- **A. One entry per trainer in `overrides.json` (chosen).** A `trainers` section keyed by NPC ID: each
  entry is an exact `teaches` list (written by the harvest export, or by hand) or a profession plus an
  `upTo` cap (hand-checked). `exclusive` marks gimmick trainers so caps skip their recipes. Matches how the
  data arrives, one trainer at a time: 13 harvested trainers are 13 entries.
- B. Per-recipe `addTrainers`, like `addVendors`. Reuses an existing override shape, but Brikk alone would
  be 80 entries and a cap can't be expressed.
- C. A with exact lists only, no caps. Never wrong, but nothing for Alliance players or for trainers the
  maintainer's characters can't open until someone sends a harvest.

The maintainer picked A, with one card per trainer.

## Design

### Override data: `trainers` and `instances` sections (`tools/overrides.json`)

```json
"trainers": {
  "2836":  { "teaches": [2662, 2737, 9935, ...], "_evidence": "Harvested in game 2026-12-04" },
  "11178": { "teaches": [10003, 10007, 10011, 10015], "exclusive": true, "_note": "Weaponsmith" },
  "11073": { "teaches": [7420, 7426, ...], "_evidence": "Wowhead (Forever) Teaches tab, checked by hand ..." },
  "4258":  { "line": 164, "upTo": 190, "except": [9954], "_evidence": "Wowhead (Forever), checked by hand ..." }
},
"instances": {
  "70": { "map": 1418, "x": 65.2, "y": 43.5, "_note": "Only to pick another entrance than ForeverDB's first" }
}
```

- `teaches`: the recipe spells this trainer teaches, exactly.
- `line` + `upTo` (+ optional `except`): every catalog recipe of that profession whose `src` has
  `"trainer"` and whose `learn` ≤ `upTo`, minus `except` and minus every recipe an `exclusive` trainer
  teaches. Only recipes with a trainer source qualify: a cap never turns a vendor recipe into a trainer
  recipe.
- `exclusive: true` (with `teaches` only): these recipes come from this trainer (and any other exclusive
  trainer listing them), never from a cap.
- An entry has exactly one of `teaches` or `upTo`; `upTo` needs `line`; `exclusive` needs `teaches`. A
  malformed entry stops the build with a message naming the NPC ID.
- Faction, name, subname and position come from ForeverDB; fix them in the existing `npcs` section.
- `instances[instanceMapID] = { map, x, y }` replaces the entrance the pipeline takes from ForeverDB.

### Pipeline (`tools/fpdata/`)

1. After the recipe overrides (so removed recipes are gone), apply `trainers`: build the exclusive set,
   then give each recipe `trainers = [npcID...]` (sorted by NPC ID) from every `teaches` list containing it
   and every cap covering it. A spell in `teaches` that isn't in the catalog is skipped and named in
   "Overrides applied". A `teaches` recipe without a trainer source gets `"trainer"` added to `src` and
   leaves `unverified` / `unknown`, as `addVendors` does for vendors.
2. Every NPC in a `trainers` entry joins the NPC entities, so `NPCs.lua` gets its name, subname, faction
   and position (ForeverDB, then the `npcs` overrides).
3. For each trainer NPC whose position is an instance, find the entrance: the area whose map ID is that
   instance (`area[a][1] == instance`, no parent area), then `dng[a]`'s first entrance, unless
   `instances` overrides it. Bake `ns.Data.Instances[instanceMapID] = { map, x, y }` in a new
   `Data/Instances.lua` (listed in `Data.xml`). Only trainer instances are baked for now.
4. Emit the recipe field `trainers = { npcID... }` (absent when empty) and update the `emit_lua.py`
   docstring.
5. Positions: when an NPC's spawn points tie between a capital's map (1453 Stormwind, 1454 Orgrimmar, 1455
   Ironforge, 1456 Thunder Bluff, 1457 Darnassus, 1458 Undercity) and another map, take the capital's. This
   moves a few vendors too (they read "Thunder Bluff" instead of "Mulgore"); the report diff shows which.

### Addon

- **Source cards** (`Model.SourceCards`): when `rec.trainers` has trainers that `M.Usable(npc, faction)`
  accepts, the generic trainer card becomes one card per usable trainer: `type = "trainer"`, title `Name
  <sub>` (as vendors), detail `cost · Zone (x, y)`, `waypoint` to the NPC. Trainers of the other faction are
  left out (the maintainer asked for a filter, unlike vendors, which only reorder). With no usable trainer,
  or no `trainers` field, the card stays "Trainer · cost". With no character faction, every trainer shows.
- **Dungeon trainer** (instance position, entrance in `ns.Data.Instances`): detail `cost · Uldaman` (the
  instance name from `ZoneName`), waypoint to the entrance, named "Uldaman entrance" in the "Waypoint set"
  chat line. Without a known entrance it keeps today's "Dungeon" badge and no waypoint.
- **Order**: capital cities' trainers first, then by zone name, then trainer name (localized, at render
  time). Amended: see "Changes after the final review".
- **Recipe list row** (`PrimarySource`): with exactly one usable trainer, "Trainer · Brikk Keencraft
  (Stranglethorn Vale)" instead of "Trainer · cost", so single-trainer recipes stand out in the list.
  Otherwise unchanged. A trainer still counts as one source entry for the "+N" count, so a common recipe
  doesn't read "+9 more".
- **Harvest** (`Harvest.lua`): a trainer pair whose recipe already lists that NPC in `trainers` isn't
  recorded, and `Harvest.Prune` drops such pairs at login, like vendors and drops.

### Harvest export (`tools/harvest_export.py`)

The trainer report ("for #17, not overrides") becomes proposals: the printed JSON gains a `trainers`
object. For each harvested trainer, the catalog spells that neither the baked `trainers` nor the override
entry covers: a new entry `{ "teaches": [...], "_evidence": "Harvested in game <days>" }`, or, when the
trainer already has an entry, the missing spells with `"_note": "Merge into the existing entry"`. Trainer
NPCs missing from the data get `npcs` proposals as vendors do today. The summary line counts trainer
pairs.

### Report (`tools/REPORT.md`)

- Coverage row "Trainer recipes: a trainer known" (New / Classic), over recipes whose `src` has
  `"trainer"`.
- Section "Trainer recipes with no trainer (N)": counts per profession, then the usual capped list.
- The NPC line counts trainers, and a short list names trainers without a map position or entrance.
- "Overrides applied" lists each trainer entry and what it gave (e.g. `trainer 2836: teaches 80`).

### Docs

`AGENTS.md` (data format: recipe `trainers`, `ns.Data.Instances`; the `harvested.trainers` note),
`tools/README.md` (merge rules, the two override sections, the export's new output), the `_readme` of
`overrides.json`, and the README's "Where to get it" bullet (trainers with their location and waypoint).
`CHANGELOG.md` waits for the 0.3.0 release step.

## Initial data in this release

- The maintainer's harvested trainers, through the export (13 so far, plus Thrag if Banco recorded him).
- Borgosh Corebender marked `exclusive` (Weaponsmith).
- Annora (11073): a plain `teaches` list, **not** `exclusive`. Wowhead's "Teaches (65)" tab (checked by the
  maintainer 2026-12-07) holds 61 catalog Enchanting recipes, learn 10–250: every Enchanting trainer recipe
  but 1230643 (new, learn 20). The other four are rank spells (7412 Journeyman, 7413 Expert, 13920 Artisan,
  and 7411, which isn't in `Ranks.lua`) and are left out. She is a full trainer, so `exclusive` would wrongly
  keep every Enchanting recipe from future caps. Among the known trainers, 35 of her recipes (155–250) are
  hers alone, since Godan stops at 150.
- Caps only where the maintainer has checked them; none are required to ship.

## Changes under `tools/` (need approval before work starts)

1. `tools/overrides.json`: the `trainers` and `instances` sections, their `_readme` text, the initial
   entries above.
2. `tools/fpdata/merge.py`: apply `trainers`, bake trainer NPCs, resolve instance entrances.
3. `tools/fpdata/foreverdb.py`: read `area` and `dng` for entrances; the capital tie-break in
   `position`.
4. `tools/fpdata/emit_lua.py`: the recipe `trainers` field, `Instances.lua`, the docstring.
5. `tools/fpdata/report.py`: the trainer coverage row, section and NPC counts.
6. `tools/harvest_export.py`: `trainers` proposals instead of the trainer report.
7. `tools/tests/`: tests for all of the above; `tools/README.md`.
8. Regenerated `ForeverProfessional/Data/` and `tools/REPORT.md` (by `python tools/build_data.py`).

## Testing

- Pipeline: a `teaches` list; a cap with `learn` at and above `upTo`; `except`; an exclusive recipe
  skipped by a cap; a cap never covering a non-trainer recipe; `teaches` adding the trainer source; an
  unknown spell skipped and reported; malformed entries stopping the build; trainer NPCs baked with
  faction; an instance trainer getting its entrance, and the `instances` override; the emitted field and
  `Instances.lua`; the report rows.
- Export: new trainer entry, merge note for an existing entry, covered pairs skipped, NPC proposals.
- Addon: trainer cards for the character's faction only (Horde, Alliance, none); the generic card when no
  trainer is usable or known; detail text with cost and zone; a dungeon trainer with the instance name and
  the entrance waypoint; clicking a trainer card's waypoint sets it; the single-trainer row text; the
  harvest skipping and pruning covered trainer pairs.

## In-game QA (after the build)

- A Booty Bay Blacksmithing recipe: Mithril Coif (9961, learn 205; only Brikk Keencraft, NPC 2836, among
  the harvested trainers): one card, "Stranglethorn Vale (29.0, 75.6)", row reads "Trainer · Brikk
  Keencraft (Stranglethorn Vale)", waypoint lands on Brikk.
- A Thunder Bluff trainer (Thrag Stonehoof): "Thunder Bluff (39.4, 56.7)", waypoint lands on him.
- An Uldaman Enchanting recipe (Annora, NPC 11073): one card, "Uldaman", waypoint at the entrance; check
  which entrance is nearer Annora and set `instances` if it's the other.
- A low recipe on a Horde character: several cards, no Alliance trainer. The same recipe on an Alliance
  character: no Horde trainer, and the generic card when no Alliance trainer is known.
- `/fp debug` after visiting a baked trainer: no new trainer pairs recorded.

## Calls I made (check these)

- Trainers of the other faction are hidden, not listed after (vendors reorder instead).
- Cost on every trainer card, not once.
- The single-trainer row text, and a trainer counting as one source for "+N".
- Cards sorted by zone, then name; no limit on how many cards show.
- `Instances.lua` holds only trainer instances; ForeverDB's first entrance unless overridden.
- Ties between a capital's map and a zone map go to the capital (a small data change for vendors too).
- Mockup of the cards and rows: shown 2026-12-07, not committed.
- A malformed trainer entry stops the build rather than being skipped.
- Recipe `trainers` sorted by NPC ID in the data.

## Left to the builder

- Function names, where the trainer pass sits in `merge.build`, and how addon tests get trainer data
  (rebuilt data or test tables injected into `ns.Data`).
- The exact report wording and list limits.

## Changes after the final review (approved by the maintainer 2026-12-07)

The review counted the rows that named a single trainer with the first data: 181 for Horde and 223 for
Alliance. Most were only the one trainer *known*: all 81 Horde Tailoring recipes, Linen included, read
"Trainer · Meilosh (Felwood)", and Alliance beginners were sent to Brikk or Annora. The maintainer chose:

- **Evidence rule, by span.** The row names the one usable trainer only when the data knows another
  trainer of that profession the character can use whose list covers the recipe's level: the list
  starts at or below it, and reaches it or goes past 125 (an Expert's list; Journeyman lists stop
  around 50). Trainer lists are complete, so that trainer doesn't teach the recipe. Otherwise the row
  stays "Trainer · cost". The span keeps a harvested Journeyman from making Annora or Meilosh "the only
  trainer" again, and a specialization list (Borgosh, 210-235) from proving anything below it. With the
  first data: Horde 49 rows (Brikk 9, Borgosh 4, Annora 35, Karolek 1), Alliance 0.
- **Hint card.** Under the same condition, the detail pane adds a dimmed card after the trainer's:
  "Other trainers", "Other <Profession> trainers may teach it too". It has no waypoint.
- **Capital cities first.** Trainer cards list capital-city trainers first, so a Linen recipe leads with
  the Orgrimmar tailor, not Meilosh, once both are known.
- **Capital tie-break per continent.** A capital's map wins a spawn-point tie only over a map of the same
  continent. Krusk (2229, quest 498) has one stray Orgrimmar point next to two Eastern Kingdoms ones and
  had moved to Orgrimmar.

Data to gather: Horde city trainers for Tailoring (Magar, 3363) and Fishing (Lumak, 3332). New Alliance
characters can only open Journeyman trainers (lists up to about 50).

## Left out

- Entrance waypoints for dungeon drop bosses: the same `Instances.lua` would serve them; widening it is a
  small follow-up for `docs/ideas.md`.
