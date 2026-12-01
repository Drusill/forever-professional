"""Plan export: the text and search entries in Model.lua, the export popup, the panel's Export button,
/fp export and the Auctionator shopping list (UI/Export.lua)."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from harness import Addon, lua_list  # noqa: E402
from test_calculator import CALC, seed  # noqa: E402
from test_tracked import first_enchant_without_output  # noqa: E402

# Plain names for Model.ExportText: "Name <id>", "Recipe <spellID>", "You" / "Nobody", the profession's name.
NAMES = """
return function(professionName)
  return {
    item = function(id) return "Name " .. id end,
    recipe = function(spellID) return "Recipe " .. spellID end,
    crafter = function(known) return (known and known.me) and "You" or "Nobody" end,
    profession = professionName or function(line) return _ns.Data.Professions[line].name end,
  }
end
"""


class ExportBase(unittest.TestCase):
    def setUp(self):
        self.a = Addon(setup=CALC)
        self.a.login()
        seed(self.a)
        self.a.g._ns = self.a.ns
        self.ns = self.a.ns
        self.M = self.ns.Model
        self.L = self.ns.L
        self.a.run("mock.bags[2589] = 2")
        self.names = self.a.run(NAMES)()

    def plan(self, *roots):
        """roots: (spellID, line, crafts)..."""
        t = self.a.lua.table(*[self.a.lua.table_from({"spellID": s, "line": l, "crafts": c}) for s, l, c in roots])
        return self.M.PlanMaterials(t, self.ns.PlanContext())

    def header(self, *lines):
        return self.a.lua.table(*lines)


class ExportTextTest(ExportBase):
    def export(self, *roots, header=("H",), names=None):
        return self.M.ExportText(self.plan(*roots), self.header(*header), names or self.names)

    def test_recipe_plan_text(self):
        lines = self.export((3932, 202, 1), header=("Recipe 3932: 1 craft",)).split("\n")
        self.assertEqual(lines[:3], ["Recipe 3932: 1 craft", "", "Shopping"])
        self.assertIn("Name 2589: have 2 / need 2", lines)
        self.assertIn("Name 2770: buy 6 (have 0 / need 6)", lines)
        i = lines.index("Steps")
        self.assertEqual(lines[i - 1], "")
        self.assertTrue(lines[i + 1].startswith("1. "))
        self.assertEqual(lines[-1], "%d. Name 4366 x1 (Engineering, You)" % (len(lines) - i - 1))

    def test_shopping_order_follows_plan(self):
        plan = self.plan((3932, 202, 1))
        lines = self.M.ExportText(plan, self.header("H"), self.names).split("\n")
        shop = lines[3:3 + len(lua_list(plan.shopping))]
        self.assertEqual([s.split(":")[0] for s in shop], ["Name %d" % e.item for e in lua_list(plan.shopping)])

    def test_two_roots(self):
        lines = self.export((3932, 202, 1), (3938, 202, 1)).split("\n")
        self.assertTrue(lines[-2].endswith(" Name 4366 x1 (Engineering, You)"))
        self.assertTrue(lines[-1].endswith(" Name 4371 x1 (Engineering, Nobody)"))

    def test_everything_in_bags(self):
        self.a.run("mock.bags[2589] = 9; mock.bags[2592] = 9; mock.bags[2770] = 99; mock.bags[2771] = 9")
        lines = self.export((3932, 202, 1)).split("\n")
        # Like the panel: the message above the have / need lines.
        self.assertEqual(lines[3], self.L.CALC_HAVE_ALL)
        self.assertEqual(lines[4], "Name 2589: have 9 / need 2")
        self.assertEqual(lines.count(self.L.CALC_HAVE_ALL), 1)

    def test_buying_something_has_no_have_all(self):
        self.assertNotIn(self.L.CALC_HAVE_ALL, self.export((3932, 202, 1)))

    def test_enchant_step_uses_recipe_name(self):
        spell = first_enchant_without_output(self.a)
        lines = self.export((spell, 333, 1)).split("\n")
        self.assertTrue(lines[-1].startswith("1. Recipe %d x1 (" % spell), lines[-1])

    def test_empty_profession_name(self):
        names = self.a.run(NAMES)(self.a.lua.eval("function() return '' end"))
        lines = self.export((3932, 202, 1), names=names).split("\n")
        self.assertTrue(lines[-1].endswith(" Name 4366 x1 (You)"), lines[-1])

    def test_no_escape_codes(self):
        self.assertNotIn("|", self.export((3932, 202, 1), (3938, 202, 2)))

    def test_searches_skip_bought_out(self):
        s = lua_list(self.M.ExportSearches(self.plan((3932, 202, 1)), self.names))
        self.assertNotIn("Name 2589", [e.name for e in s])
        self.assertIn(("Name 2770", 6), [(e.name, e.quantity) for e in s])


if __name__ == "__main__":
    unittest.main()
