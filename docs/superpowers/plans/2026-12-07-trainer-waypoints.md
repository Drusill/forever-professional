# Trainer locations and waypoints Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trainer recipes list the trainers the shown character can use, each with zone and waypoint (a dungeon trainer: instance name and an entrance waypoint), from hand-checked per-trainer data.

**Architecture:** A `trainers` section in `tools/overrides.json` (exact `teaches` lists or `line` + `upTo` caps, `exclusive` for gimmick trainers) is turned by the pipeline into a recipe field `trainers = { npcID... }`, trainer NPCs in `NPCs.lua` and instance entrances in a new `Data/Instances.lua`. `Model.SourceCards` draws one card per usable trainer; the harvest skips pairs the data has; the export proposes trainer entries.

**Tech Stack:** Python 3.12 stdlib (pipeline, `unittest`), Lua 5.1 (addon), `lupa` (addon tests).

**Spec:** `docs/superpowers/specs/2026-12-07-trainer-waypoints-design.md`

## Global Constraints

- Never hand-edit `ForeverProfessional/Data/`; rebuild with `mise exec -- python tools/build_data.py`.
- `tools/` stays standard library only.
- Run `mise exec -- python -m unittest discover tools/tests` and `mise exec -- python -m unittest discover tests` after each task; both must pass before committing.
- Conventional commits ending in `(#17)`, no AI attribution or `Co-Authored-By` lines. Don't push.
- Never name a trainer that doesn't teach the recipe: with no usable trainer known, the card stays "Trainer · cost".
- Capital maps: 1453 Stormwind, 1454 Orgrimmar, 1455 Ironforge, 1456 Thunder Bluff, 1457 Darnassus, 1458 Undercity.
- UI copy: entrance waypoint name `L.ENTRANCE = "%s entrance"`; row text reuses `L.ROW_TRAINER = "Trainer · %s"`.

## Review Focus

- A trainer NPC in overrides that ForeverDB doesn't know (no name, no position): the card reads "NPC #id", no waypoint, no Lua error. Test in Task 6.
- A character with no faction (`faction == nil`): every trainer shows. Test in Task 6.
- A recipe with `trainers` but no cost (`rec.trainer == nil`): the detail is just the zone, no leading " · ". Test in Task 6.
- A dungeon trainer whose instance has no baked entrance: "Dungeon" badge, no waypoint. Test in Task 6.
- The same NPC listed twice (two `teaches` entries or a `teaches` list and a cap): the recipe lists it once. Test in Task 2.

---

### Task 1: ForeverDB entrances and the capital tie-break

**Files:**
- Modify: `tools/fpdata/foreverdb.py` (`position`, new `entrance`, module docstring: `area` and `dng` tables)
- Test: `tools/tests/test_pipeline.py` (new `ForeverDBTests` class)

**Interfaces:**
- Produces: `CAPITAL_MAPS = {1453, 1454, 1455, 1456, 1457, 1458}`; `ForeverDB.entrance(instance_map: int) -> dict | None` returning `{"map": int, "x": float, "y": float}`.

- [ ] **Step 1: Write the failing tests**

```python
class ForeverDBTests(unittest.TestCase):
    def fdb(self):
        return ForeverDB({
            "spz": {"c10278": {"1412": [386, 369], "1456": [394, 567]},
                    "c1": {"1412": [1, 1, 2, 2], "1456": [3, 3]}},
            "area": {"1337": ["Uldaman", 70, 0, 0, 0, 0], "1517": ["Uldaman", 0, 3, 0, 0, 0],
                     "209": ["Shadowfang Keep", 33, 0, 16, 4, 0]},
            "dng": {"1337": ["Uldaman", 3, [1418, 446, 121, 1418, 652, 435]],
                    "209": ["Shadowfang Keep", 130, None]},
        })

    def test_tie_goes_to_the_capital(self):
        self.assertEqual(self.fdb().position("c", 10278), {"map": 1456, "x": 39.4, "y": 56.7, "spawns": 1})

    def test_more_spawns_still_win(self):
        self.assertEqual(self.fdb().position("c", 1)["map"], 1412)

    def test_entrance_first_of_the_dungeon(self):
        self.assertEqual(self.fdb().entrance(70), {"map": 1418, "x": 44.6, "y": 12.1})

    def test_no_entrance(self):
        self.assertIsNone(self.fdb().entrance(33))   # dng has no point
        self.assertIsNone(self.fdb().entrance(999))  # no area on that map
```

- [ ] **Step 2: Run them to see them fail**

Run: `mise exec -- python -m unittest discover tools/tests -k ForeverDBTests`
Expected: FAIL (`map` is 1412; `entrance` doesn't exist).

- [ ] **Step 3: Implement**

In `position`, rank spots by `(len(points), map in CAPITAL_MAPS, -map)`. `entrance(instance_map)`: the area IDs whose record has `[1] == instance_map` and `[2] == 0` (no parent), lowest first; return the first one whose `dng` entry has a point list, as its first triple divided by 10 and rounded to one decimal; else `None`.

- [ ] **Step 4: Run them to see them pass**, then the whole pipeline suite (`test_entities` must still pass).

- [ ] **Step 5: Commit** — `feat: read instance entrances and prefer capital maps on ties (#17)`

---

### Task 2: Pipeline trainer pass, trainer NPCs and instances

**Files:**
- Modify: `tools/fpdata/merge.py` (`merge_recipe`, new `apply_trainers`, `_entity_ids`, new `build_instances`, `build`, module docstring)
- Modify: `tools/README.md` (merge rules: trainers, instances, capital tie-break)
- Test: `tools/tests/test_pipeline.py` (new `TrainerTests` class; extend `fake_fdb`)

**Interfaces:**
- Consumes: `ForeverDB.entrance` (Task 1).
- Produces:
  - recipe dict key `"trainers": [npcID, ...]` (sorted, unique; `[]` when none) set by `merge_recipe`.
  - `apply_trainers(recipes: list, overrides: dict) -> list[tuple[int, str]]`: `(npcID, what)` entries such as `(2836, "teaches 2")`, `(11073, "teaches 1, 1 unknown spells skipped")`, `(4258, "upTo 190: 3")`. Raises `ValueError` whose message starts with `"trainers[<npcID>]: "`.
  - `build_instances(npcs: dict, recipes: list, fdb, overrides: dict) -> dict[int, dict]`: `{instanceMap: {"map", "x", "y"}}` for instances of trainer NPCs only; `overrides["instances"][id]` (`map`, `x`, `y`) wins over `fdb.entrance`.
  - `build(...)` result gains `"trainersApplied"` (the list above) and `"instances"`.

- [ ] **Step 1: Write the failing tests**

Add to `fake_fdb()`: `npc["2836"] = ["Brikk Keencraft", "Master Blacksmith", 54, 54, 0]`, `nfac["2836"] = "AH"`, `spz["c2836"] = {"1434": [290, 756]}`, `npc["11073"] = ["Annora", "Master Enchanter", 54, 54, 0]`, `spw["c11073"] = [[70, -160, 197]]`, and the `area` / `dng` rows for Uldaman from Task 1. Leave WT_SAMPLE alone (`test_split_ranks` counts its recipes): `build` appends two trainer recipes in the shape of `MergeTests`' 1263031 dict, 2153 (learn 15, `sources ["trainer"]`, `trainerCost` 50) and 3753 (learn 25, `trainerCost` 75), both skill line 165. WT_SAMPLE's 1255143 is a trainer + vendor recipe at learn 35.

```python
class TrainerTests(unittest.TestCase):
    def build(self, trainers, instances=None):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "Leatherworking.lua"), "w", encoding="utf-8") as f:
            f.write(WT_SAMPLE)
        recipes, ranks = whatstraining.load(d)
        recipes += [trainer_recipe(2153, 15, 50), trainer_recipe(3753, 25, 75)]  # small helper next to fake_fdb
        ov = {"trainers": trainers}
        if instances:
            ov["instances"] = instances
        cat = merge.build(recipes, ranks, fake_fdb(), sla_rows(), {}, ov)
        return cat, {r["spell"]: r for r in cat["recipes"]}

    def test_teaches(self):
        cat, r = self.build({"2836": {"teaches": [2153, 99999], "_evidence": "x"}})
        self.assertEqual(r[2153]["trainers"], [2836])
        self.assertEqual(r[3753]["trainers"], [])
        self.assertIn((2836, "teaches 1, 1 unknown spells skipped"), cat["trainersApplied"])

    def test_cap_with_except_and_exclusive(self):
        _, r = self.build({"5811": {"line": 165, "upTo": 25, "except": [2153]},
                           "11073": {"teaches": [3753], "exclusive": True}})
        self.assertEqual(r[2153]["trainers"], [])           # except
        self.assertEqual(r[3753]["trainers"], [11073])      # exclusive: the cap skips it
        self.assertEqual(r[1255143]["trainers"], [])        # learn 35 > upTo 25

    def test_cap_only_covers_trainer_recipes(self):
        _, r = self.build({"5811": {"line": 165, "upTo": 300}})
        self.assertEqual(r[1250796]["trainers"], [])        # vendor-only recipe
        self.assertEqual(r[28327]["trainers"], [])          # quest + vendor, no trainer source
        self.assertEqual(r[1255143]["trainers"], [5811])

    def test_teaches_adds_the_trainer_source(self):
        _, r = self.build({"2836": {"teaches": [28327]}})
        self.assertIn("trainer", r[28327]["sources"])

    def test_listed_once(self):
        _, r = self.build({"2836": {"teaches": [2153, 2153]}, "5811": {"line": 165, "upTo": 50},
                           "3365": {"teaches": [2153]}})
        self.assertEqual(r[2153]["trainers"], [2836, 3365, 5811])

    def test_malformed_entries_stop_the_build(self):
        for bad in ({"teaches": [1], "upTo": 5, "line": 165}, {}, {"upTo": 5},
                    {"line": 165, "upTo": 5, "exclusive": True}):
            with self.assertRaisesRegex(ValueError, r"^trainers\[42\]: "):
                self.build({"42": bad})

    def test_trainer_npcs_and_entrances(self):
        cat, _ = self.build({"2836": {"teaches": [2153]}, "11073": {"teaches": [3753]}})
        self.assertEqual(cat["npcs"][2836]["faction"], "AH")
        self.assertEqual(cat["npcs"][2836]["pos"]["map"], 1434)
        self.assertEqual(cat["npcs"][11073]["pos"], {"instance": 70})
        self.assertEqual(cat["instances"], {70: {"map": 1418, "x": 44.6, "y": 12.1}})

    def test_instance_override(self):
        cat, _ = self.build({"11073": {"teaches": [3753]}},
                            {"70": {"map": 1418, "x": 65.2, "y": 43.5, "_note": "x"}})
        self.assertEqual(cat["instances"], {70: {"map": 1418, "x": 65.2, "y": 43.5}})
```

- [ ] **Step 2: Run them to see them fail**

Run: `mise exec -- python -m unittest discover tools/tests -k TrainerTests`
Expected: FAIL (`KeyError: 'trainers'`).

- [ ] **Step 3: Implement**

`merge_recipe` sets `"trainers": []`. `apply_trainers` validates every entry first (exactly one of `teaches` / `upTo`; `upTo` needs `line`; `exclusive` needs `teaches`; keys starting with `_` skipped), then builds the exclusive set, then adds each `teaches` NPC (adding `"trainer"` with `_add_source`) and each cap NPC (recipes of `line` with `"trainer"` in `sources`, `learn <= upTo`, not in `except`, not exclusive). `build` calls it after `apply_overrides`; `_entity_ids` adds `r["trainers"]`; `build_instances` runs after `apply_npc_overrides`. Update the module docstring and `tools/README.md` merge rules (trainers, `instances`, capital tie-break).

- [ ] **Step 4: Run them to see them pass**, then both suites.

- [ ] **Step 5: Commit** — `feat: link trainer recipes to trainers from overrides (#17)`

---

### Task 3: Emit `trainers` and `Instances.lua`

**Files:**
- Modify: `tools/fpdata/emit_lua.py` (`recipe_table`, `emit`, docstring)
- Modify: `AGENTS.md` (Data format: recipe `trainers`; `ns.Data.Instances[instanceMapID] = { map, x, y }`)
- Test: `tools/tests/test_pipeline.py` (`EmitTests`)

**Interfaces:**
- Consumes: catalog `"instances"` and recipe `"trainers"` (Task 2).
- Produces: Lua `ns.Data.Recipes[line][spell].trainers = { npcID... }` (absent when empty); `ns.Data.Instances = { [instanceMap] = { map = , x = , y = } }` in `Data/Instances.lua`, listed in `Data.xml` right after `NPCs.lua`.

- [ ] **Step 1: Write the failing tests** — in `EmitTests`: `recipe_table({... "trainers": [2836, 3355]})["trainers"] == [2836, 3355]`; `"trainers" not in recipe_table({... "trainers": []})`; `test_emit_files` with `catalog["instances"] = {70: {"map": 1418, "x": 44.6, "y": 12.1}}` asserts `Instances.lua` contains `[70] = { map = 1418, x = 44.6, y = 12.1 },` and `Data.xml` lists `Instances.lua`. Existing catalogs in tests without `"instances"` must still emit (an empty table).

- [ ] **Step 2: Run** `mise exec -- python -m unittest discover tools/tests -k Emit` — FAIL.

- [ ] **Step 3: Implement** — `t["trainers"]` after `t["trainer"]`; write `Instances.lua` from `catalog.get("instances", {})`; docstring line for both.

- [ ] **Step 4: Run** both suites — PASS. The baked data (and `Instances.lua`) only changes at the rebuild in Task 8; the addon treats a nil `ns.Data.Instances` as "no entrances".

- [ ] **Step 5: Commit** — `feat: bake recipe trainers and instance entrances (#17)`

---

### Task 4: Report trainer coverage

**Files:**
- Modify: `tools/fpdata/report.py`
- Test: `tools/tests/test_pipeline.py` (`ReportTests`)

**Interfaces:**
- Consumes: recipe `"trainers"`, catalog `"instances"`, `"trainersApplied"` (Task 2).

- [ ] **Step 1: Write the failing test** — build a report from a catalog where one trainer recipe has `trainers [2836]` and one has none, one trainer NPC has no position, and `trainersApplied = [(2836, "teaches 1")]`. Assert:
  - the Coverage table has a row starting `| Trainer recipes: a trainer known |`;
  - a section `## Trainer recipes with no trainer (1)` with a per-profession count line, then the capped list (same `recipe_label` and `list_limit` as the other sections);
  - the NPC line ends with `Trainers: 2 (1 on a map, 0 in an instance with an entrance).` and a `## Trainers without a map position or entrance (1)` list names the other one;
  - `## Trainer entries applied` lists ``- `2836`: teaches 1``.

- [ ] **Step 2: Run** `mise exec -- python -m unittest discover tools/tests -k Report` — FAIL.

- [ ] **Step 3: Implement** in `build_report`.

- [ ] **Step 4: Run** both suites — PASS.

- [ ] **Step 5: Commit** — `feat: report trainer coverage (#17)`

---

### Task 5: Harvest export proposes trainer entries

**Files:**
- Modify: `tools/harvest_export.py` (`propose`, remove `trainer_report`, `main`, docstring)
- Modify: `tools/README.md` (Harvest export section)
- Test: `tools/tests/test_harvest_export.py` (replace `ReportTests`; update `MainTests`)

**Interfaces:**
- Produces: `propose(...)` result gains `"trainers": {str(npc): {"teaches": [...], "_evidence": ..., ["_note"]}}` and `"trainerPairs": int`; `main` prints `{"recipes", "npcs", "trainers"}` and the summary `Proposed %d vendor, %d drop and %d trainer pairs for %d recipes, %d trainers, %d NPCs; skipped %d pairs already covered.`

- [ ] **Step 1: Write the failing tests** (fixture trainer 4596 teaches 1252306 and 1263031, harvested 2026-11-30, at map 1453):

```python
class TrainerProposeTests(CatalogMixin, unittest.TestCase):
    def test_new_trainer_entry(self):
        out = harvest_export.propose(self.harvest, self.recipes, self.npcs, {})
        self.assertEqual(out["trainers"]["4596"], {"teaches": [1252306, 1263031],
                                                   "_evidence": "Harvested in game 2026-11-30"})
        self.assertEqual(out["trainerPairs"], 2)
        self.assertIn("4596", out["npcs"])  # not in NPCs.lua: name and position proposed

    def test_merge_into_existing_entry(self):
        out = harvest_export.propose(self.harvest, self.recipes, self.npcs,
                                     {"trainers": {"4596": {"teaches": [1252306]}}})
        self.assertEqual(out["trainers"]["4596"]["teaches"], [1263031])
        self.assertEqual(out["trainers"]["4596"]["_note"], "Merge into the existing entry")

    def test_covered_pairs_skipped(self):
        recipes = dict(self.recipes)  # the catalog is shared by the class: don't change it
        for s in (1252306, 1263031):
            recipes[s] = dict(recipes[s], trainers=[4596])
        out = harvest_export.propose(self.harvest, recipes, self.npcs, {})
        self.assertNotIn("4596", out["trainers"])
```

When the days differ the evidence reads `Harvested in game 2026-11-30 to 2026-12-04`. `MainTests.test_prints_and_writes_nothing`: drop the "Trainers (for #17, not overrides)" assertion; assert `'"trainers": {'` and `Proposed 1 vendor, 1 drop and 2 trainer pairs for 2 recipes, 1 trainers, 3 NPCs; skipped 3 pairs already covered.` (4596 joins the NPC proposals).

- [ ] **Step 2: Run** `mise exec -- python -m unittest discover tools/tests -k Propose` — FAIL.

- [ ] **Step 3: Implement** — a pair is covered when the baked recipe's `trainers` has the NPC or the override entry's `teaches` has the spell (cap entries are covered once rebuilt; the README says rebuild first). Trainer NPCs with a proposal join `referenced` for `npcs` proposals.

- [ ] **Step 4: Run** both suites — PASS.

- [ ] **Step 5: Commit** — `feat: propose trainer entries from the harvest (#17)`

---

### Task 6: Trainer cards, dungeon entrances and the row text

**Files:**
- Modify: `ForeverProfessional/Model.lua` (new `M.Trainers`, `NPCCard`, `SourceCards`, `PrimaryText`)
- Modify: `ForeverProfessional/Locale.lua` (`L.ENTRANCE = "%s entrance"`)
- Modify: `README.md` ("Where to get it": trainers with their location and waypoint)
- Test: `tests/test_model.py` (new `TrainerCardsTest`), `tests/test_detail.py` (trainer waypoint click)

**Interfaces:**
- Consumes: `ns.Data.Recipes[line][spell].trainers`, `ns.Data.NPCs`, `ns.Data.Instances` (may be nil).
- Produces: `M.Trainers(rec, faction) -> {npcID...}`: the usable trainers (`M.Usable`), sorted by `ZoneName` then `NPCName`. Trainer cards `{ type = "trainer", title = "Name <sub>", detail = JoinSep(cost, ZoneAt(npc) or instance name), waypoint, instance }`.

Tests inject their own data so they don't follow the real overrides:

```python
INJECT = """
local ns = ...
ns.Data.NPCs[900001] = { name = "Horde Smith", sub = "Blacksmith", faction = "H", map = 1454, x = 82.4, y = 23 }
ns.Data.NPCs[900002] = { name = "Ally Smith", faction = "A", map = 1455, x = 52.6, y = 41.5 }
ns.Data.NPCs[900003] = { name = "Neutral Smith", sub = "Master Blacksmith", faction = "AH", map = 1434, x = 29, y = 75.6 }
ns.Data.NPCs[900004] = { name = "Dungeon Smith", sub = "Master Enchanter", faction = "AH", instance = 70 }
ns.Data.NPCs[900005] = { name = "Deep Smith", instance = 4242 }
ns.Data.Instances = { [70] = { map = 1418, x = 44.6, y = 12.1 } }
local r = ns.Data.Recipes[171][2329]            -- trainer recipe, 50 copper
r.trainers = { 900001, 900002, 900003 }
"""
```

(load it with `self.a.lua.eval("function(src, ns) return assert(loadstring(src))(ns) end")(INJECT, self.a.ns)` in `setUpClass`; build other cases by assigning `r.trainers` / `r.trainer` in single tests and restoring them.)

- [ ] **Step 1: Write the failing tests** (mock zone names: `Map <id>`, `Instance <id>`):
  - Horde: titles `["Horde Smith <Blacksmith>", "Neutral Smith <Master Blacksmith>"]` (zone order `Map 1434` before `Map 1454`), details `"50" + COPPER + " · Map 1454 (82.4, 23.0)"`, waypoints `{map = 1454, x = 82.4, y = 23}`; Alliance: Ally Smith and Neutral Smith; `faction = None`: all three.
  - Only other-faction trainers (`r.trainers = { 900002 }`, Horde): one card `("trainer", "Trainer", "50" + COPPER)` with no waypoint.
  - Dungeon trainer (`{ 900004 }`): detail `"50" + COPPER + " · Instance 70"`, waypoint `{map = 1418, x = 44.6, y = 12.1, name = "Instance 70 entrance"}`, `instance == true`.
  - Unknown entrance (`{ 900005 }`): no waypoint, `instance == true` (the Dungeon badge shows).
  - No cost (`r.trainer = nil`, `{ 900003 }`): detail `"Map 1434 (29.0, 75.6)"`.
  - NPC unknown to the data (`{ 900099 }`): title `"NPC #900099"`, no waypoint, no error.
  - Rows (`PrimarySource`): `{ 900003 }` Horde → `("trainer", "Trainer · Neutral Smith (Map 1434)", 0)`; `{ 900001, 900003 }` → `"Trainer · 50" + COPPER`; `{ 900004 }` → `"Trainer · Dungeon Smith (Instance 70)"`.
  - `test_detail.py`: select 2329 with `{ 900003 }`, click the trainer card's waypoint: `mock.waypoints[1].uiMapID == 1434`, a "Waypoint set" line printed; with `{ 900004 }` the printed line contains `Instance 70 entrance (Map 1418 44.6, 12.1)`.

- [ ] **Step 2: Run** `mise exec -- python -m unittest discover tests -k Trainer` — FAIL.

- [ ] **Step 3: Implement** — `M.Trainers` sorts a trainer with no zone (unknown NPC) last. `NPCCard(kind, npcID, lead)` keeps vendors and drops as they are; for `kind == "trainer"` an instance NPC with `ns.Data.Instances[npc.instance]` gets `Waypoint(entrance, L.ENTRANCE:format(M.ZoneName(npc)))`. `SourceCards` replaces the generic trainer card with one `NPCCard("trainer", id, cost)` per `M.Trainers(rec, faction)` entry when there is at least one. `PrimaryText` for `"trainer"` uses `L.ROW_TRAINER:format(NPCWhere(id))` when `M.Trainers` returns exactly one. `Entries(rec, "trainer")` stays 1. README bullet.

- [ ] **Step 4: Run** both suites — PASS (existing `test_cards_trainer`, `test_trainer_with_cost` and `test_cards_without_coordinates_have_no_waypoint_button` unchanged).

- [ ] **Step 5: Commit** — `feat: list trainers with zone and waypoint on trainer recipes (#17)`

---

### Task 7: Harvest skips and prunes trainer pairs the data has

**Files:**
- Modify: `ForeverProfessional/Harvest.lua` (`RecordTrainer`, `Prune`, header comment)
- Modify: `AGENTS.md` (`harvested.trainers` holds pairs the data lacks)
- Test: `tests/test_harvest.py` (`TrainerTest`, `PruneTest`)

**Interfaces:**
- Produces: `Harvest.TrainerCovered(spellID, npcID) -> boolean` (true when the catalog recipe's `trainers` has the NPC).

- [ ] **Step 1: Write the failing tests** — `HarvestCase.setUp` builds the Addon, then logs in (Prune runs at login). Give `HarvestCase` an `inject = ""` class attribute run between the two (the Task 6 loader) and set it to `ns.Data.Recipes[164][1252306].trainers = { 4596 }` in the new cases:
  - `TrainerTest`: `self.trainer([1252306, 1263031])` records only `{4596: {1263031: TODAY}}`.
  - `PruneTest`: with saved `trainers = { [4596] = { [1252306] = "2026-11-04", [1263031] = "2026-11-04" } }`, after login only `1263031` remains.

- [ ] **Step 2: Run** `mise exec -- python -m unittest discover tests -k Harvest` — FAIL.

- [ ] **Step 3: Implement** — `RecordTrainer` skips covered spells; `Prune` drops them, as it does for non-catalog spells.

- [ ] **Step 4: Run** both suites — PASS.

- [ ] **Step 5: Commit** — `feat: skip trainer pairs the data already has in the harvest (#17)`

---

### Task 8: Trainer data, rebuild and docs

**Files:**
- Modify: `tools/overrides.json` (`_readme`, `trainers`, the export's `npcs` proposals that are still needed)
- Regenerate: `ForeverProfessional/Data/`, `tools/REPORT.md`
- Modify: `ForeverProfessional/NOTICES.txt` only if a new source were used (none expected)

- [ ] **Step 1: Export** — run `mise exec -- python tools/harvest_export.py "C:/Program Files (x86)/World of Warcraft/_forever_/WTF/Account/86210569#3/SavedVariables/ForeverProfessional.lua"` and copy its `trainers` entries into `overrides.json` (13 or more trainers; keep their `_evidence`).
- [ ] **Step 2: Hand entries** —
  - `11178` (Borgosh Corebender): add `"exclusive": true, "_note": "Weaponsmith specialization"`.
  - `11073` (Annora): `teaches` = the 61 catalog spells of the maintainer's Wowhead list (the 65 IDs minus 7411, 7412, 7413, 13920), `_evidence: "Wowhead (Forever) Teaches tab, checked by hand 2026-12-07"`, no `exclusive`.
  - `_readme`: describe `trainers` (`teaches`, `line` + `upTo` + `except`, `exclusive`) and `instances`.
- [ ] **Step 3: Rebuild** — `mise exec -- python tools/build_data.py`. Check in `tools/REPORT.md`: Annora, Brikk and the harvested trainers under "Trainer entries applied"; Mithril Coif (9961) has `trainers = { 2836 }` in `Data/Recipes/Blacksmithing.lua`; `Data/Instances.lua` has `[70] = { map = 1418, x = 44.6, y = 12.1 }`; Thrag Stonehoof (if harvested) and other Thunder Bluff NPCs are on map 1456; no trainer without a position except instance ones with an entrance. Bring any `npcs` proposal still needed (rebuilt report shows the NPC without a position) into `overrides.json` and rebuild.
- [ ] **Step 4: Run** both suites — PASS.
- [ ] **Step 5: Commit** — `feat: bake the first trainer data (#17)` (overrides, Data, REPORT.md together).

---

## In-game QA checklist (hand to the maintainer at the end)

Full client restart first (the TOC loads a new data file).

1. Blacksmithing → Mithril Coif (Brikk only): row "Trainer · Brikk Keencraft (Stranglethorn Vale)"; one card "Brikk Keencraft <Master Blacksmith> · 1g 50s · Stranglethorn Vale (29.0, 75.6)"; Waypoint lands on Brikk in Booty Bay.
2. Enchanting → a 155+ recipe, e.g. Enchanted Thorium (17180): row "Trainer · Annora (Uldaman)"; card "Annora <Master Enchanter> · cost · Uldaman"; Waypoint pins the Uldaman entrance in the Badlands and chat says "Uldaman entrance". Check which entrance is nearer Annora; if it's the other (65.2, 43.5), say so for an `instances` override.
3. Blacksmithing → Copper Chain Pants on Salvador: several Horde/neutral cards (Orgrimmar, Stranglethorn Vale, Thunder Bluff if Thrag is in), no Alliance trainer; Thrag reads "Thunder Bluff (39.4, 56.7)".
4. An Alliance character (or switch the shown character to one) on a Horde-only recipe (Handstitched Leather Pants): the plain "Trainer · 50c" card.
5. Talk to a baked trainer (e.g. Saru Steelfury), then `/fp debug`: no new trainer pairs this session.
6. A vendor recipe sold in Thunder Bluff: its vendor now reads "Thunder Bluff" with the right coordinates.
