"""In-game data harvest: vendors, drops and trainers the baked data doesn't have (Harvest.lua).

Real baked facts the tests rely on (checked in setUp): spell 1255143 is taught by item 252764 and sold by
NPC 258306; spell 1263031 is taught by item 273096 and dropped by NPC 3886; 1252306 is a trainer recipe.
NPCs 3500, 12418 and 4596 aren't in NPCs.lua."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from harness import Addon, plain  # noqa: E402

TODAY = "2026-11-30"


def guid(npc, kind="Creature"):
    return "%s-0-25949-1-5496808-%d-BDABBB283A" % (kind, npc)


class HarvestCase(unittest.TestCase):
    setup = ""
    inject = ""  # Lua run with the addon namespace as `...` after the data loads, before login

    def setUp(self):
        self.a = Addon(setup="mock.today = '%s'; mock.map = { id = 1444, x = 0.74687, y = 0.31121 }; %s"
                       % (TODAY, self.setup))
        if self.inject:
            self.a.inject(self.inject)
        self.a.login()

    def h(self):
        return self.a.ns.db.harvested

    def section(self, name):
        """A harvested section as plain dicts: {npc: {key: day}}."""
        t = self.h()[name]
        return {k: dict(v) for k, v in t.items()}

    def npc_entry(self, npc):
        e = self.h().npcs[npc]
        return dict(e) if e is not None else None


class SavedDataTest(HarvestCase):
    def test_baked_facts(self):
        g = self.a.lua.eval
        self.a.g.ns = self.a.ns
        self.assertEqual(g("ns.Data.Recipes[165][1255143].teach"), 252764)
        self.assertEqual(g("ns.Data.Recipes[165][1255143].vendors[1]"), 258306)
        self.assertEqual(g("ns.Data.Recipes[165][1263031].teach"), 273096)
        self.assertEqual(g("ns.Data.Recipes[165][1263031].drops[1][1]"), 3886)
        self.assertEqual(g("ns.Data.Recipes[164][1252306].src[1]"), "trainer")
        for n in (3500, 12418, 4596):
            self.assertIsNone(g("ns.Data.NPCs[%d]" % n))
        self.assertIsNotNone(g("ns.Data.NPCs[258306]"))

    def test_sections_and_setting(self):
        for sec in ("vendors", "drops", "trainers", "npcs"):
            self.assertEqual(dict(self.h()[sec]), {})
        self.assertTrue(self.a.lua.eval("function(ns) return ns.Setting('harvest') end")(self.a.ns))


class PruneTest(HarvestCase):
    setup = """ForeverProfessionalDB = { version = 2, harvested = {
        vendors = { [258306] = { [252764] = "2026-11-01" }, [3500] = { [252764] = "2026-11-02", [2589] = "2026-11-02" } },
        drops = { [3886] = { [273096] = "2026-11-01" }, [258306] = { [252764] = "2026-11-01" },
                  [12418] = { [273096] = "2026-11-03" } },
        trainers = { [4596] = { [1252306] = "2026-11-04", [99999999] = "2026-11-04" } },
        npcs = { [258306] = { name = "Baked", day = "2026-11-01" }, [3500] = { name = "Vendor", day = "2026-11-02" },
                 [12418] = { map = 1, x = 1, y = 1, day = "2026-11-03" }, [4596] = { name = "Trainer", day = "2026-11-04" },
                 [777] = { name = "Orphan", day = "2026-11-05" } },
    } }"""

    def test_prune_at_login(self):
        # Baked now: the vendor 258306, the drop 3886 and 258306 (a vendor of the item) go; 2589 teaches nothing.
        self.assertEqual(self.section("vendors"), {3500: {252764: "2026-11-02"}})
        self.assertEqual(self.section("drops"), {12418: {273096: "2026-11-03"}})
        self.assertEqual(self.section("trainers"), {4596: {1252306: "2026-11-04"}})  # not a catalog spell
        self.assertEqual(sorted(self.h().npcs.keys()), [3500, 4596, 12418])  # baked and orphan NPCs go


class VendorTest(HarvestCase):
    def merchant(self, npc, items, name="Test Vendor", event="MERCHANT_SHOW"):
        self.a.run("mock.npc = { guid = '%s', name = '%s' }; mock.merchant = { %s }; fire('%s')"
                   % (guid(npc), name, ", ".join(map(str, items)), event))

    def test_records_a_vendor_the_data_lacks(self):
        self.merchant(3500, [2589, 252764])  # 2589 (Linen Cloth) teaches nothing
        self.assertEqual(self.section("vendors"), {3500: {252764: TODAY}})
        self.assertEqual(self.npc_entry(3500),
                         {"name": "Test Vendor", "map": 1444, "x": 74.7, "y": 31.1, "day": TODAY})

    def test_skips_a_baked_vendor(self):
        self.merchant(258306, [252764])
        self.assertEqual(self.section("vendors"), {})
        self.assertIsNone(self.npc_entry(258306))

    def test_first_sighting_wins(self):
        self.merchant(3500, [252764])
        self.a.run("mock.today = '2026-12-01'; mock.npc.name = 'Renamed'")
        self.merchant(3500, [252764], event="MERCHANT_UPDATE")
        self.merchant(3500, [252764])
        self.assertEqual(self.section("vendors"), {3500: {252764: TODAY}})
        self.assertEqual(self.npc_entry(3500)["name"], "Test Vendor")

    def test_no_position_without_a_map(self):
        self.a.run("mock.map = nil")
        self.merchant(3500, [252764])
        self.assertEqual(self.npc_entry(3500), {"name": "Test Vendor", "day": TODAY})

    def test_off(self):
        self.a.ns.db.harvest = False
        self.merchant(3500, [252764])
        self.assertEqual(self.section("vendors"), {})
        self.assertEqual(dict(self.h().npcs), {})

    def test_errors_stay_inside(self):
        self.a.run("mock.npc = { guid = '%s' }; GetMerchantNumItems = function() error('boom') end" % guid(3500))
        self.a.run("fire('MERCHANT_SHOW')")  # must not raise
        self.assertEqual(len(self.a.mock.errors), 1)
        self.assertIn("boom", self.a.mock.errors[1])

    def test_no_npc(self):
        self.a.run("mock.npc = nil; mock.merchant = { 252764 }; fire('MERCHANT_SHOW')")
        self.assertEqual(self.section("vendors"), {})

    def test_secret_guid_in_an_instance(self):
        # Seen in Dire Maul (2026-12-02): UnitGUID("npc") is a secret string there. Nothing to record, no error.
        self.a.run("mock.secrets['%s'] = true" % guid(3500))
        self.merchant(3500, [252764])
        self.assertEqual(list(self.a.mock.errors.values()), [])
        self.assertEqual(self.section("vendors"), {})


class DropTest(HarvestCase):
    def loot(self, slots):
        """slots: [(itemID or "money", guid)]."""
        parts = []
        for item, source in slots:
            if item == "money":
                parts.append("{ money = true, source = '%s' }" % source)
            else:
                parts.append("{ item = %d, source = '%s' }" % (item, source))
        self.a.run("mock.lootSourceCalls = 0; mock.loot = { %s }; fire('LOOT_OPENED', false)" % ", ".join(parts))

    def test_records_a_drop_the_data_lacks(self):
        self.loot([("money", guid(12418)), (2589, guid(12418)), (273096, guid(12418))])
        self.assertEqual(self.section("drops"), {12418: {273096: TODAY}})
        self.assertEqual(self.npc_entry(12418), {"map": 1444, "x": 74.7, "y": 31.1, "day": TODAY})  # no name
        self.assertEqual(self.a.mock.lootSourceCalls, 1)  # only the recipe item's slot

    def test_skips_baked_drops_and_vendors(self):
        self.loot([(273096, guid(3886))])      # baked drop
        self.loot([(252764, guid(258306))])    # 258306 sells it: never a drop
        self.assertEqual(self.section("drops"), {})

    def test_ignores_objects_and_items(self):
        self.loot([(273096, guid(12418, "GameObject"))])
        self.loot([(273096, "Item-0-0-0-0-0-0000ABCD")])
        self.assertEqual(self.section("drops"), {})

    def test_same_corpse_twice(self):
        self.loot([(273096, guid(12418))])
        self.a.run("mock.today = '2026-12-01'")
        self.loot([(273096, guid(12418))])
        self.assertEqual(self.section("drops"), {12418: {273096: TODAY}})
        self.assertEqual(self.a.lua.eval("function(ns) return ns.Harvest.stats.loot.recorded end")(self.a.ns), 1)

    def test_secret_source_guid(self):
        self.a.run("mock.secrets['%s'] = true" % guid(12418))
        self.loot([(273096, guid(12418))])
        self.assertEqual(list(self.a.mock.errors.values()), [])
        self.assertEqual(self.section("drops"), {})

    def test_off(self):
        self.a.ns.db.harvest = False
        self.loot([(273096, guid(12418))])
        self.assertEqual(self.section("drops"), {})
        self.assertEqual(self.a.mock.lootSourceCalls, 0)


class TrainerTest(HarvestCase):
    def trainer(self, spells, event="TRAINER_SHOW"):
        self.a.run("mock.trainerTooltipCalls = 0; mock.npc = { guid = '%s', name = 'Test Trainer' }; "
                   "mock.trainer = { %s }; fire('%s')" % (guid(4596), ", ".join(map(str, spells)), event))

    def test_records_catalog_spells(self):
        self.trainer([1252306, 1263031, 99999999])  # the last isn't a recipe
        self.assertEqual(self.section("trainers"), {4596: {1252306: TODAY, 1263031: TODAY}})
        self.assertEqual(self.npc_entry(4596),
                         {"name": "Test Trainer", "map": 1444, "x": 74.7, "y": 31.1, "day": TODAY})

    def test_secret_guid_in_an_instance(self):
        self.a.run("mock.secrets['%s'] = true" % guid(4596))
        self.trainer([1252306])
        self.assertEqual(list(self.a.mock.errors.values()), [])
        self.assertEqual(self.section("trainers"), {})

    def test_walk_is_capped(self):
        self.trainer([1252306] * 600)
        self.assertEqual(self.a.mock.trainerTooltipCalls, 500)

    def test_update_adds_new_spells_only(self):
        self.trainer([1252306])
        self.a.run("mock.today = '2026-12-01'")
        self.trainer([1252306, 1263031], event="TRAINER_UPDATE")
        self.assertEqual(self.section("trainers"), {4596: {1252306: TODAY, 1263031: "2026-12-01"}})

    def test_off(self):
        self.a.ns.db.harvest = False
        self.trainer([1252306])
        self.assertEqual(self.section("trainers"), {})
        self.assertEqual(self.a.mock.trainerTooltipCalls, 0)


# The data links trainer 4596 to 1252306 (#17): that pair is no longer harvested.
TRAINER_COVERED = "local ns = ...; ns.Data.Recipes[164][1252306].trainers = { 4596 }"


class TrainerCoveredTest(HarvestCase):
    inject = TRAINER_COVERED
    trainer = TrainerTest.trainer

    def test_skips_pairs_the_data_has(self):
        self.trainer([1252306, 1263031])
        self.assertEqual(self.section("trainers"), {4596: {1263031: TODAY}})

    def test_trainer_covered(self):
        covered = self.a.ns.Harvest.TrainerCovered
        self.assertTrue(covered(1252306, 4596))
        self.assertFalse(covered(1263031, 4596))   # no trainers listed for it
        self.assertFalse(covered(1252306, 3355))   # another trainer
        self.assertFalse(covered(99999999, 4596))  # not a catalog spell


class TrainerPruneTest(HarvestCase):
    inject = TRAINER_COVERED
    setup = """ForeverProfessionalDB = { version = 2, harvested = {
        trainers = { [4596] = { [1252306] = "2026-11-04", [1263031] = "2026-11-04" } },
        npcs = { [4596] = { name = "Trainer", day = "2026-11-04" } },
    } }"""

    def test_prunes_pairs_the_data_has(self):
        self.assertEqual(self.section("trainers"), {4596: {1263031: "2026-11-04"}})
        self.assertEqual(list(self.h().npcs.keys()), [4596])


class TrainerPruneAllTest(HarvestCase):
    inject = "local ns = ...; ns.Data.Recipes[164][1252306].trainers = { 4596 }; ns.Data.Recipes[165][1263031].trainers = { 4596 }"
    setup = TrainerPruneTest.setup

    def test_trainer_and_its_npc_go(self):
        self.assertEqual(self.section("trainers"), {})
        self.assertEqual(list(self.h().npcs.keys()), [])


class DebugTest(HarvestCase):
    setup = "_t = 0; debugprofilestop = function() _t = _t + 1; return _t end"  # every handler takes 1 ms

    def debug(self):
        before = len(self.a.printed())
        self.a.slash("debug")
        out = [plain(p).removeprefix("ForeverProfessional ") for p in self.a.printed()[before:]]
        start = next(i for i, line in enumerate(out) if line.startswith("Harvest:"))
        return out[start:]

    def test_counts_and_cost(self):
        self.a.run("mock.npc = { guid = '%s', name = 'V' }; mock.merchant = { 252764 }; fire('MERCHANT_SHOW')"
                   % guid(3500))
        self.a.run("mock.loot = { { item = 273096, source = '%s' } }; fire('LOOT_OPENED')" % guid(12418))
        self.a.run("mock.npc = { guid = '%s', name = 'T' }; mock.trainer = { 1252306, 1263031 }; "
                   "fire('TRAINER_SHOW'); fire('TRAINER_UPDATE')" % guid(4596))
        self.assertEqual(self.debug(), [
            "Harvest: on. Saved pairs (NPCs): vendors 1 (1), drops 1 (1), trainers 2 (1); 3 new NPCs placed.",
            "This session: vendors 1, drops 1, trainers 2.",
            "Cost: vendor 1 calls, 1.0 ms (slowest 1.00); loot 1 calls, 1.0 ms (slowest 1.00); "
            "trainer 2 calls, 2.0 ms (slowest 1.00).",
        ])

    def test_off_and_used_in_off(self):
        self.a.ns.db.harvest = False
        self.a.ns.db.tooltipUsedIn = False
        out = self.debug()
        self.assertEqual(out[0], "Harvest: off (turn it on in /fp options). "
                                 "Saved pairs (NPCs): vendors 0 (0), drops 0 (0), trainers 0 (0); 0 new NPCs placed.")
        self.assertEqual(len(out), 3)


class UnknownEventTest(HarvestCase):
    setup = "mock.unknownEvents = { TRAINER_UPDATE = true, MERCHANT_UPDATE = true }"

    def test_still_records(self):
        self.a.run("mock.npc = { guid = '%s', name = 'T' }; mock.trainer = { 1252306 }; fire('TRAINER_SHOW')"
                   % guid(4596))
        self.assertEqual(self.section("trainers"), {4596: {1252306: TODAY}})


if __name__ == "__main__":
    unittest.main()
