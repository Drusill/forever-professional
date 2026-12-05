"""Plan export: the text and search entries in Model.lua, the export popup, the panel's Export button,
/fp export and the Auctionator shopping list (UI/Export.lua)."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from harness import Addon, lua_list, plain, toc_metadata  # noqa: E402
from test_calculator import CALC, REAGENTS, PanelBase, seed  # noqa: E402
from test_tracked import first_enchant_without_output, track  # noqa: E402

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


class ExportPopupTest(ExportBase):
    def setUp(self):
        super().setUp()
        self.UI = self.ns.UI
        self.p3932 = self.plan((3932, 202, 1))

    def export(self, plan=None, header=("H",), list_name="FP: X"):
        self.UI.ExportPlan(plan or self.p3932, self.header(*header), list_name)
        return self.UI.exportPopup

    def resolve_items(self):
        self.a.run("local p = mock.pendingItems; mock.pendingItems = {}; for _, f in ipairs(p) do f() end")

    def run_timers(self):
        self.a.run("local t = mock.timers; mock.timers = {}; for _, f in ipairs(t) do f() end")

    def test_popup_shows_text_selected(self):
        p = self.export()
        self.assertTrue(p.shown)
        self.assertEqual(p.edit.text, p.text)
        self.assertTrue(p.text.startswith("H\n\nShopping\n"))
        self.assertIn("Item 2770: buy 6 (have 0 / need 6)", p.text)
        self.assertTrue(p.edit.focus)
        self.assertIsNotNone(p.edit.highlighted)
        self.assertIn("ForeverProfessionalExport", lua_list(self.a.g.UISpecialFrames))
        self.assertEqual(p.listName, "FP: X")

    def test_alt_crafter_plain(self):
        p = self.export(self.plan((2657, 186, 1)))
        self.assertTrue(p.text.endswith("(Mining, Mina)"), p.text)
        self.assertNotIn("|", p.text)

    def test_loading_until_names_arrive(self):
        self.a.run("mock.asyncItems = { [2770] = true }")
        p = self.export()
        self.assertIsNone(p.text)
        self.assertEqual(p.edit.text, self.L.EXPORT_LOADING)
        self.resolve_items()
        self.assertIn("Item 2770: buy 6", p.text)
        self.assertEqual(p.edit.text, p.text)

    def test_waits_for_item_requested_by_panel(self):
        # The panel already asked for 2770 (UI.LoadItems marks it requested); it is still loading.
        self.a.run("mock.asyncItems = { [2770] = true }; "
                   "_ns.UI.LoadItems({ 2770 }, function() return true end, function() end)")
        p = self.export()
        self.assertIsNone(p.text)
        self.resolve_items()
        self.assertIn("Item 2770: buy 6", p.text)

    def test_fallback_after_timeout(self):
        self.a.run("mock.asyncItems = { [2770] = true }")
        p = self.export()
        self.assertIsNone(p.text)
        self.run_timers()
        self.assertIn("Item #2770: buy 6", p.text)
        self.assertEqual(p.edit.text, p.text)

    def test_newer_export_wins(self):
        self.a.run("mock.asyncItems = { [2770] = true }")
        self.export()
        p = self.export(self.plan((2329, 171, 1)), header=("Second",))
        self.assertTrue(p.text.startswith("Second\n"))
        self.resolve_items()
        self.run_timers()
        self.assertTrue(p.text.startswith("Second\n"))
        self.assertTrue(p.edit.text.startswith("Second\n"))

    def test_edits_are_undone(self):
        p = self.export()
        p.edit.text = "typed"
        p.edit.scripts.OnTextChanged(p.edit, True)
        self.assertEqual(p.edit.text, p.text)

    def test_escape_hides(self):
        p = self.export()
        p.edit.scripts.OnEscapePressed(p.edit)
        self.assertFalse(p.shown)

    def test_box_has_no_length_limit(self):
        # A tracked export runs well past 255 characters; a limit would cut the copy short.
        p = self.export()
        self.assertEqual(p.edit.maxLetters, 0)
        self.assertEqual(p.edit.maxBytes, 0)

    def test_closed_while_loading_takes_no_focus(self):
        self.a.run("mock.asyncItems = { [2770] = true }")
        p = self.export()
        p.edit.focus = False
        p.Hide(p)
        self.resolve_items()
        self.assertIsNotNone(p.text)
        self.assertFalse(p.edit.focus)

    def test_help_spacing(self):
        self.assertIn("characters, /fp forget", plain(self.L.HELP))


class ExportPanelTest(PanelBase):
    def export(self):
        self.a.call(self.c.export, "Click")
        return self.UI.exportPopup

    def test_recipe_export(self):
        self.UI.SetCalcQuantity(3)
        p = self.export()
        self.assertTrue(p.text.startswith("Spell 3932: 3 crafts\n\nShopping\n"), p.text)
        self.assertEqual(p.listName, "FP: Spell 3932")
        self.assertEqual(self.c.export.label.text, "Export")

    def test_items_unit_header(self):
        self.open(2659)
        self.UI.SetCalcUnit("items")
        self.UI.SetCalcQuantity(10)
        self.assertTrue(self.export().text.startswith("Spell 2659: 10 items\n"))

    def test_tracked_export(self):
        track(self.a, 3932, 2)
        track(self.a, 3938)
        self.UI.OpenTracked()
        p = self.export()
        self.assertTrue(p.text.startswith("Tracked recipes\n- Spell 3932: 2 crafts\n- Spell 3938: 1 craft\n\n"),
                        p.text)
        self.assertEqual(p.listName, "FP: Tracked")

    def test_enabled_with_a_plan(self):
        self.assertTrue(self.c.export.IsEnabled(self.c.export))

    def test_disabled_without_reagents(self):
        spell = min(k for k in self.ns.Data.Recipes[202].keys() if k not in REAGENTS)
        self.open(spell, 202)
        self.assertFalse(self.c.export.IsEnabled(self.c.export))

    def test_disabled_when_nothing_tracked(self):
        self.UI.OpenTracked()
        self.assertEqual(self.c.message.text, self.L.TRACKED_EMPTY)
        self.assertFalse(self.c.export.IsEnabled(self.c.export))

    def test_reset_left_of_export(self):
        self.ns.SetCraftMode(2840, "buy")
        self.UI.RefreshCalculator()
        self.assertTrue(self.c.reset.shown)
        point, rel, rel_point = self.c.reset.GetPoint(self.c.reset)[:3]
        self.assertEqual((point, rel_point), ("RIGHT", "LEFT"))
        same = self.a.lua.eval("rawequal")
        self.assertTrue(same(rel, self.c.export))
        self.UI.OpenTracked()
        self.assertTrue(same(self.c.reset.GetPoint(self.c.reset)[1], self.c.export))

    def test_slash_export(self):
        track(self.a, 3932)
        self.a.slash("export")
        self.assertTrue(self.UI.exportPopup.shown)
        self.assertTrue(self.UI.exportPopup.text.startswith("Tracked recipes\n"))

    def test_slash_export_nothing(self):
        self.a.slash("EXPORT")
        self.assertIn(self.L.EXPORT_NOTHING, [plain(s) for s in self.a.printed()][-1])
        self.assertIsNone(self.UI.exportPopup)

    def test_help_mentions_export(self):
        self.assertIn("/fp export", plain(self.L.HELP))


class SlashWithoutWindowTest(ExportBase):
    def test_slash_export_without_window(self):
        track(self.a, 3932)
        self.a.slash("export")
        p = self.ns.UI.exportPopup
        self.assertTrue(p.shown)
        self.assertTrue(p.text.startswith("Tracked recipes\n- Spell 3932: 1 craft\n"))


AUCTIONATOR = """
mock.ah = { converted = {}, lists = {} }
Auctionator = { API = { v1 = {
  ConvertToSearchString = function(caller, t)
    mock.ah.converted[#mock.ah.converted + 1] = { caller = caller, s = t.searchString, exact = t.isExact,
      q = t.quantity }
    return '"' .. t.searchString .. '";' .. t.quantity
  end,
  CreateShoppingList = function(caller, name, list)
    mock.ah.lists[#mock.ah.lists + 1] = { caller = caller, name = name, list = list }
  end,
} } }
"""


class AuctionatorTest(PanelBase):
    def setUp(self):
        super().setUp()
        self.a.run("mock.bags[2589] = 2")
        self.a.run(AUCTIONATOR)

    def export(self):
        self.UI.RefreshCalculator()
        self.a.call(self.c.export, "Click")
        return self.UI.exportPopup

    def click(self, p):
        self.a.call(p.auctionator, "Click")

    def enabled(self, p):
        return p.auctionator.IsEnabled(p.auctionator)

    def test_creates_list_with_left_to_buy(self):
        p = self.export()
        self.assertTrue(p.auctionator.shown)
        self.assertEqual(p.auctionator.label.text, "Create Auctionator list")
        self.click(p)
        conv = lua_list(self.a.mock.ah.converted)
        self.assertNotIn("Item 2589", [c.s for c in conv])
        self.assertIn(("Item 2770", True, 6), [(c.s, c.exact, c.q) for c in conv])
        self.assertTrue(all(c.caller == "ForeverProfessional" for c in conv))
        lists = lua_list(self.a.mock.ah.lists)
        self.assertEqual([(lst.caller, lst.name, len(lua_list(lst.list))) for lst in lists],
                         [("ForeverProfessional", "FP: Spell 3932", len(conv))])
        self.assertEqual(lua_list(lists[0].list)[0], '"%s";%d' % (conv[0].s, conv[0].q))
        self.assertTrue(plain(self.a.printed()[-1]).endswith('Auctionator list "FP: Spell 3932" created.'))

    def test_tracked_list_name(self):
        track(self.a, 3932)
        self.UI.OpenTracked()
        self.click(self.export())
        self.assertEqual([lst.name for lst in lua_list(self.a.mock.ah.lists)], ["FP: Tracked"])

    def test_hint_points_to_the_list(self):
        p = self.export()
        self.assertEqual(p.hint.text,
                         "Ctrl+C copies the text, to share or keep the plan. To shop, create an Auctionator list.")

    def test_hint_without_auctionator(self):
        self.a.run("Auctionator = nil")
        self.assertEqual(self.export().hint.text, "Ctrl+C copies the text, to share or keep the plan.")

    def test_button_hidden_without_auctionator(self):
        self.a.run("Auctionator = nil")
        self.assertFalse(self.export().auctionator.shown)

    def test_button_hidden_with_partial_api(self):
        self.a.run("Auctionator.API.v1.CreateShoppingList = nil")
        self.assertFalse(self.export().auctionator.shown)

    def test_button_follows_auctionator_loading_later(self):
        self.a.run("Auctionator = nil")
        self.export()
        self.a.run(AUCTIONATOR)
        self.assertTrue(self.export().auctionator.shown)

    def test_disabled_with_nothing_to_buy(self):
        self.a.run("mock.bags[2592] = 9; mock.bags[2770] = 99; mock.bags[2771] = 9")
        p = self.export()
        self.assertIsNotNone(p.text)
        self.assertFalse(self.enabled(p))

    def test_disabled_while_loading(self):
        self.a.run("mock.itemNames = {}; mock.asyncItems = { [2770] = true }")
        p = self.export()
        self.assertIsNone(p.text)
        self.assertFalse(self.enabled(p))
        self.a.run("local q = mock.pendingItems; mock.pendingItems = {}; for _, f in ipairs(q) do f() end")
        self.assertTrue(self.enabled(p))

    def test_error_prints_failure(self):
        self.a.run("Auctionator.API.v1.CreateShoppingList = function() error('bad') end")
        p = self.export()
        self.click(p)
        self.assertIn("Auctionator couldn't create the list.", [plain(s) for s in self.a.printed()][-1])
        self.assertTrue(p.shown)

    def test_toc_optional_dep(self):
        self.assertEqual(toc_metadata()["OptionalDeps"], ["Auctionator"])


if __name__ == "__main__":
    unittest.main()
