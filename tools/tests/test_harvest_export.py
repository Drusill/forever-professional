"""Tests for tools/harvest_export.py. Run from the repo root: python -m unittest discover tools/tests

The fixture is a synthetic SavedVariables file; the recipe and NPC lookups use the real baked data."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

import harvest_export  # noqa: E402

FIXTURE = os.path.join(TOOLS, "tests", "fixtures", "ForeverProfessional.lua")
OVERRIDES = os.path.join(TOOLS, "overrides.json")


class CatalogMixin:
    @classmethod
    def setUpClass(cls):
        cls.recipes, cls.npcs = harvest_export.load_catalog(harvest_export.DATA_DIR)

    def setUp(self):
        self.harvest = harvest_export.load_harvest(FIXTURE)


class LoadTests(CatalogMixin, unittest.TestCase):
    def test_load_harvest(self):
        h = self.harvest
        self.assertEqual(h["vendors"][3500], {252764: "2026-11-30"})
        self.assertEqual(h["npcs"][4596]["name"], "Test Trainer")
        self.assertEqual(sorted(h["trainers"][4596]), [1252306, 1263031])

    def test_missing_sections_are_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "ForeverProfessional.lua")
            with open(p, "w", encoding="utf-8") as f:
                f.write('ForeverProfessionalDB = {\n["harvested"] = {\n["vendors"] = {\n},\n},\n}\n')
            h = harvest_export.load_harvest(p)
            p2 = os.path.join(d, "Other.lua")
            with open(p2, "w", encoding="utf-8") as f:
                f.write('ForeverProfessionalDB = {\n["version"] = 2,\n}\n')
            h2 = harvest_export.load_harvest(p2)
        for sec in ("vendors", "drops", "trainers", "npcs"):
            self.assertEqual(h[sec], {})
            self.assertEqual(h2[sec], {})

    def test_catalog(self):
        # The fixture relies on these baked facts.
        self.assertEqual(self.recipes[1255143]["teach"], 252764)
        self.assertIn(258306, self.recipes[1255143]["vendors"])
        self.assertEqual(self.recipes[1263031]["teach"], 273096)
        self.assertEqual([d[0] for d in self.recipes[1263031]["drops"]], [3886])
        self.assertIn("trainer", self.recipes[1252306]["src"])
        self.assertNotIn("trainer", self.recipes[1263031]["src"])
        self.assertIn(258306, self.npcs)
        for n in (3500, 12418, 4596):
            self.assertNotIn(n, self.npcs)


class ProposeTests(CatalogMixin, unittest.TestCase):
    def propose(self, overrides=None):
        return harvest_export.propose(self.harvest, self.recipes, self.npcs, overrides or {})

    def test_recipes(self):
        out = self.propose()
        self.assertEqual(sorted(out["recipes"]), ["1255143", "1263031"])
        self.assertEqual(out["recipes"]["1255143"]["addVendors"], [3500])  # 258306 is baked
        self.assertNotIn("addDrops", out["recipes"]["1255143"])  # 258306 sells it, so it's no drop
        self.assertEqual(out["recipes"]["1263031"]["addDrops"], [[12418]])  # 3886 is baked
        self.assertEqual(out["recipes"]["1255143"]["_evidence"],
                         "Harvested in game: vendor 3500 sells item 252764 (2026-11-30)")
        self.assertEqual(out["recipes"]["1263031"]["_evidence"],
                         "Harvested in game: NPC 12418 dropped item 273096 (2026-11-30)")
        self.assertNotIn("_note", out["recipes"]["1255143"])
        self.assertEqual(out["skipped"], 3)

    def test_every_spell_the_item_teaches(self):
        rec = dict(self.recipes[1255143], spell=999001)
        recipes = dict(self.recipes)
        recipes[999001] = rec
        out = harvest_export.propose(self.harvest, recipes, self.npcs, {})
        self.assertEqual(out["recipes"]["999001"]["addVendors"], [3500])

    def test_skips_pairs_in_overrides(self):
        out = self.propose({"recipes": {"1263031": {"addDrops": [[12418]]},
                                        "1255143": {"learn": 30}}})
        self.assertNotIn("1263031", out["recipes"])
        self.assertEqual(out["recipes"]["1255143"]["_note"], "Merge into the existing entry")
        out = self.propose({"recipes": {"1255143": {"vendors": [3500]}}})
        self.assertNotIn("1255143", out["recipes"])
        out = self.propose({"recipes": {"1263031": {"drops": [[12418, 5]]}}})
        self.assertNotIn("1263031", out["recipes"])

    def test_npcs(self):
        out = self.propose()
        self.assertEqual(sorted(out["npcs"]), ["12418", "3500", "4596"])
        v = out["npcs"]["3500"]
        self.assertEqual((v["name"], v["map"], v["x"], v["y"]), ("Test Vendor", 1444, 74.7, 31.1))
        self.assertEqual(v["_evidence"], "Harvested in game 2026-11-30")
        self.assertIn("Rebuild first", v["_note"])
        self.assertNotIn("name", out["npcs"]["12418"])  # drop NPCs have no name
        out = self.propose({"npcs": {"3500": {"map": 1}}})
        self.assertEqual(sorted(out["npcs"]), ["12418", "4596"])


class TrainerProposeTests(CatalogMixin, unittest.TestCase):
    def test_new_trainer_entry(self):
        out = harvest_export.propose(self.harvest, self.recipes, self.npcs, {})
        self.assertEqual(out["trainers"]["4596"], {"teaches": [1252306, 1263031],
                                                   "_evidence": "Harvested in game 2026-11-30"})
        self.assertEqual(out["trainerPairs"], 2)
        t = out["npcs"]["4596"]  # not in NPCs.lua: name and position proposed
        self.assertEqual((t["name"], t["map"], t["x"], t["y"]), ("Test Trainer", 1453, 50, 40.5))

    def test_merge_into_existing_entry(self):
        out = harvest_export.propose(self.harvest, self.recipes, self.npcs,
                                     {"trainers": {"4596": {"teaches": [1252306]}}})
        self.assertEqual(out["trainers"]["4596"]["teaches"], [1263031])
        self.assertEqual(out["trainers"]["4596"]["_note"], "Merge into the existing entry")
        self.assertEqual(out["trainerPairs"], 1)
        self.assertEqual(out["skipped"], 4)  # 3 vendor / drop pairs and 1252306

    def test_covered_pairs_skipped(self):
        recipes = dict(self.recipes)  # the catalog is shared by the class: don't change it
        for s in (1252306, 1263031):
            recipes[s] = dict(recipes[s], trainers=[4596])
        out = harvest_export.propose(self.harvest, recipes, self.npcs, {})
        self.assertNotIn("4596", out["trainers"])
        self.assertNotIn("4596", out["npcs"])  # no proposal for it: no NPC proposal either
        self.assertEqual(out["trainerPairs"], 0)

    def test_days_span(self):
        harvest = dict(self.harvest, trainers={4596: {1252306: "2026-12-04", 1263031: "2026-11-30"}})
        out = harvest_export.propose(harvest, self.recipes, self.npcs, {})
        self.assertEqual(out["trainers"]["4596"]["_evidence"], "Harvested in game 2026-11-30 to 2026-12-04")

    def test_spells_outside_the_catalog_ignored(self):
        harvest = dict(self.harvest, trainers={4596: {999999999: "2026-11-30"}})
        out = harvest_export.propose(harvest, self.recipes, self.npcs, {})
        self.assertEqual(out["trainers"], {})
        self.assertEqual(out["trainerPairs"], 0)


class MainTests(unittest.TestCase):
    def run_main(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = harvest_export.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_prints_and_writes_nothing(self):
        with open(OVERRIDES, "rb") as f:
            before = f.read()
        code, out, _ = self.run_main([FIXTURE])
        with open(OVERRIDES, "rb") as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(code, 0)
        self.assertIn('"addVendors": [\n        3500\n      ]', out)
        self.assertIn('"trainers": {', out)
        self.assertNotIn("Trainers (for #17", out)
        self.assertIn("Proposed 1 vendor, 1 drop and 2 trainer pairs for 2 recipes, 1 trainers, 3 NPCs; "
                      "skipped 3 pairs already covered.", out)

    def test_missing_file(self):
        code, _, err = self.run_main([os.path.join(TOOLS, "no-such-file.lua")])
        self.assertEqual(code, 1)
        self.assertIn("not found", err)

    def test_usage(self):
        code, _, err = self.run_main([])
        self.assertEqual(code, 2)
        self.assertIn("usage", err.lower())


if __name__ == "__main__":
    unittest.main()
