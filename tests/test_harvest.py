"""In-game data harvest: vendors, drops and trainers the baked data doesn't have (Harvest.lua).

Real baked facts the tests rely on (checked in setUp): spell 1255143 is taught by item 252764 and sold by
NPC 258306; spell 1263031 is taught by item 273096 and dropped by NPC 3886; 1252306 is a trainer recipe.
NPCs 3500, 12418 and 4596 aren't in NPCs.lua."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from harness import Addon  # noqa: E402

TODAY = "2026-11-30"


def guid(npc, kind="Creature"):
    return "%s-0-25949-1-5496808-%d-BDABBB283A" % (kind, npc)


class HarvestCase(unittest.TestCase):
    setup = ""

    def setUp(self):
        self.a = Addon(setup="mock.today = '%s'; mock.map = { id = 1444, x = 0.74687, y = 0.31121 }; %s"
                       % (TODAY, self.setup))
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


if __name__ == "__main__":
    unittest.main()
