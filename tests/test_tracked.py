"""Tracked recipes: the saved list and its combined plan in Characters.lua, plan shares in Model.lua, the craft
countdown, tooltip lines, the detail action row, tracking from the calculator and the Tracked panel."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from harness import Addon, lua_list, plain  # noqa: E402
from test_calculator import CALC, LINES, MINA, seed  # noqa: E402,F401


def track(a, spell, qty=1, unit="crafts"):
    a.ns.TrackRecipe(LINES[spell], spell, qty, unit)


def tracked(a):
    return [(e.spellID, e.line, e.quantity, e.unit) for e in lua_list(a.ns.TrackedList())]


def item(p, item_id):
    return p["items"][item_id]


def first_enchant_without_output(a):
    recipes = a.ns.Data.Recipes[333]
    return min(spell for spell in recipes.keys() if recipes[spell].creates is None)


class Base(unittest.TestCase):
    setup = CALC

    def setUp(self):
        self.a = Addon(setup=self.setup)
        self.a.login()
        seed(self.a)
        self.ns = self.a.ns
        self.M = self.ns.Model


class TrackedListTest(Base):
    def test_empty_by_default(self):
        self.assertEqual(tracked(self.a), [])
        self.assertEqual(self.a.lua.eval("type")(self.ns.db.tracked), "table")

    def test_track_adds_in_order(self):
        track(self.a, 3932)
        track(self.a, 3938, 2)
        self.assertEqual(tracked(self.a), [(3932, 202, 1, "crafts"), (3938, 202, 2, "crafts")])

    def test_track_existing_updates_in_place(self):
        track(self.a, 3932)
        track(self.a, 3938)
        track(self.a, 3932, 5)
        self.assertEqual(tracked(self.a), [(3932, 202, 5, "crafts"), (3938, 202, 1, "crafts")])

    def test_untrack(self):
        track(self.a, 3932)
        track(self.a, 3938)
        self.ns.UntrackRecipe(3932)
        self.assertEqual(tracked(self.a), [(3938, 202, 1, "crafts")])
        self.ns.UntrackRecipe(3926)
        self.assertEqual(tracked(self.a), [(3938, 202, 1, "crafts")])

    def test_set_quantity(self):
        track(self.a, 3932)
        self.ns.SetTrackedQuantity(3932, 7)
        self.assertEqual(self.ns.GetTracked(3932).quantity, 7)
        self.ns.SetTrackedQuantity(3932, 1000)
        self.assertEqual(self.ns.GetTracked(3932).quantity, 999)
        self.ns.SetTrackedQuantity(3932, 0)
        self.assertIsNone(self.ns.GetTracked(3932))

    def test_units(self):
        track(self.a, 2659, 6, "items")
        track(self.a, 3932, 4, "items")
        track(self.a, 3931, 2, "items")
        self.assertEqual(tracked(self.a), [(2659, 186, 6, "items"), (3932, 202, 4, "crafts"),
                                           (3931, 202, 2, "items")])
        self.ns.SetTrackedUnit(2659, "crafts")
        self.assertEqual((self.ns.GetTracked(2659).quantity, self.ns.GetTracked(2659).unit), (6, "crafts"))

    def test_makes_several(self):
        recipes = self.ns.Data.Recipes
        self.assertFalse(self.M.MakesSeveral(recipes[202][3932]))
        self.assertTrue(self.M.MakesSeveral(recipes[186][2659]))
        self.assertTrue(self.M.MakesSeveral(recipes[202][3931]))
        self.assertFalse(self.M.MakesSeveral(recipes[333][first_enchant_without_output(self.a)]))

    BAD = CALC + """ForeverProfessionalDB.tracked = { "junk", { spellID = 999999, line = 202, quantity = 1 },
        { spellID = 3932, line = 202, quantity = "x" }, { spellID = 3938, line = 202, quantity = 2, unit = "bogus" } }"""

    def test_bad_saved_entries_skipped(self):
        a = Addon(setup=self.BAD)
        a.run('fire("ADDON_LOADED", "ForeverProfessional")')
        self.assertEqual(tracked(a), [(3938, 202, 2, "crafts")])

    def test_pruned_at_login(self):
        a = Addon(setup=self.BAD)
        a.login()
        saved = lua_list(a.ns.db.tracked)
        self.assertEqual(len(saved), 1)
        self.assertEqual((saved[0].spellID, saved[0].quantity), (3938, 2))

    def test_saved_across_reload(self):
        a = Addon(setup=CALC + "ForeverProfessionalDB.tracked = { { spellID = 2659, line = 186, quantity = 6, unit = 'items' } }")
        a.login()
        self.assertEqual(tracked(a), [(2659, 186, 6, "items")])

    def test_tracked_text(self):
        text = self.ns.TrackedText
        t = self.a.lua.eval("function(q, u) return { quantity = q, unit = u } end")
        self.assertEqual([text(t(1, "crafts")), text(t(4, "crafts")), text(t(1, "items")), text(t(10, "items"))],
                         ["1 craft", "4 crafts", "1 item", "10 items"])

    def test_never_blizzard_tracking(self):
        track(self.a, 3932)
        track(self.a, 3932, 3)
        self.ns.SetTrackedQuantity(3932, 2)
        self.ns.UntrackRecipe(3932)
        self.assertIsNone(self.a.mock.blizzardTracked)


# Combined plan of Target Dummy 3932 x1 and Bronze Tube 3938 x1: item -> (kind, spellID, need, crafts, level).
COMBINED = {
    4363: ("craft", 3926, 1, 1, 1), 4359: ("craft", 3922, 4, 4, 2), 2841: ("craft", 2659, 3, 2, 1),
    2840: ("craft", 2657, 7, 7, 3), 3576: ("craft", 3304, 2, 2, 2),
    2589: ("raw", None, 2, None, 2), 2592: ("raw", None, 1, None, 1), 2880: ("raw", None, 1, None, 1),
    2770: ("raw", None, 7, None, 4), 2771: ("raw", None, 2, None, 3),
}
COMBINED_SHOPPING = [(2589, 2), (2592, 1), (2770, 7), (2771, 2), (2880, 1)]
COMBINED_STEPS = [2840, 3576, 4359, 2841, 4363, 4366, 4371]
# Per-root shares before inventory: item -> [(root index, need)].
SHARES = {
    2841: [(1, 1), (2, 2)], 2840: [(1, 6), (2, 1)], 2770: [(1, 6), (2, 1)], 3576: [(1, 1), (2, 1)],
    2771: [(1, 1), (2, 1)], 4363: [(1, 1)], 4359: [(1, 4)], 2589: [(1, 2)], 2592: [(1, 1)], 2880: [(2, 1)],
}


def share_pairs(shares, item_id):
    return [(s.root, s.need) for s in lua_list(shares[item_id])]


class TrackedPlanTest(Base):
    def both(self):
        track(self.a, 3932)
        track(self.a, 3938)

    def plan(self):
        p, _ = self.ns.TrackedPlan()
        return p

    def test_roots(self):
        track(self.a, 3932, 2)
        track(self.a, 2659, 3, "items")
        roots = [(r.spellID, r.line, r.crafts) for r in lua_list(self.ns.TrackedRoots())]
        self.assertEqual(roots, [(3932, 202, 2), (2659, 186, 2)])

    def test_combined_totals(self):
        self.both()
        p = self.plan()
        for item_id, (kind, spell, need, crafts, level) in COMBINED.items():
            n = item(p, item_id)
            self.assertEqual((n.kind, n.spellID, n.need, n.crafts, n.level), (kind, spell, need, crafts, level), item_id)
        self.assertEqual([(e.item, e.need) for e in lua_list(p.shopping)], COMBINED_SHOPPING)
        self.assertEqual([s.item for s in lua_list(p.steps)], COMBINED_STEPS)

    def test_inventory_once(self):
        self.a.run("mock.bags[2770] = 4")
        self.both()
        n = item(self.plan(), 2770)
        self.assertEqual((n.have, n.buy), (4, 3))

    def test_shares(self):
        self.both()
        _, shares = self.ns.TrackedPlan()
        for item_id, expected in SHARES.items():
            self.assertEqual(share_pairs(shares, item_id), expected, item_id)
        self.assertIsNone(shares[4366])
        self.assertIsNone(shares[4371])

    def test_shares_scale(self):
        track(self.a, 3932, 2)
        track(self.a, 3938)
        p, shares = self.ns.TrackedPlan()
        self.assertEqual(share_pairs(shares, 2770), [(1, 11), (2, 1)])
        self.assertEqual(item(p, 2770).need, 12)

    def test_nothing_tracked(self):
        self.assertIsNone(self.ns.TrackedPlan())

    def test_cached(self):
        self.both()
        first = self.plan()
        calls = self.a.mock.schematicCalls
        self.assertTrue(self.a.lua.eval("rawequal")(first, self.plan()))
        self.assertEqual(self.a.mock.schematicCalls, calls)

    def test_dirty_on_list_change(self):
        self.both()
        self.plan()
        self.ns.SetTrackedQuantity(3932, 2)
        self.assertEqual(item(self.plan(), 4363).need, 2)

    def test_dirty_on_craft_mode(self):
        self.both()
        self.plan()
        self.ns.SetCraftMode(2841, "buy")
        self.assertEqual(item(self.plan(), 2841).kind, "buy")
        self.ns.ResetCraftModes()
        self.assertEqual(item(self.plan(), 2841).kind, "craft")

    def test_dirty_on_bags(self):
        self.both()
        self.plan()
        self.a.run('mock.bags[2770] = 7; fire("BAG_UPDATE_DELAYED")')
        self.assertEqual(item(self.plan(), 2770).buy, 0)

    def test_dirty_on_character_update(self):
        self.both()
        self.plan()
        self.a.run("mock.learned[2657] = true")
        self.ns.UpdateCharacter()
        self.assertTrue(item(self.plan(), 2840).known.me)

    def test_dirty_on_learned(self):
        self.both()
        self.plan()
        self.a.run('fire("NEW_RECIPE_LEARNED", 2659)')
        self.assertTrue(item(self.plan(), 2841).known.me)

    def test_dirty_on_forget(self):
        self.both()
        self.plan()
        self.ns.ForgetChar("Mina")
        p = self.plan()
        self.assertEqual((item(p, 2840).kind, item(p, 2841).kind), ("buy", "buy"))
        self.assertIsNone(item(p, 3576))   # only the Bronze Bar used it

    def test_orphan_stays(self):
        track(self.a, 2657)
        self.ns.ForgetChar("Mina")
        self.assertEqual(tracked(self.a), [(2657, 186, 1, "crafts")])
        known = self.plan().roots[1].known
        self.assertFalse(known.me)
        self.assertEqual(len(known.alts), 0)


def cast(a, spell, unit="player"):
    a.run(f'fire("UNIT_SPELLCAST_SUCCEEDED", "{unit}", "Cast-1", {spell})')


class CountdownTest(Base):
    def test_craft_counts_down(self):
        track(self.a, 3932, 2)
        cast(self.a, 3932)
        self.assertEqual(tracked(self.a), [(3932, 202, 1, "crafts")])

    def test_last_craft_untracks(self):
        track(self.a, 3932)
        cast(self.a, 3932)
        self.assertEqual(tracked(self.a), [])

    def test_items_by_yield(self):
        track(self.a, 2659, 5, "items")
        cast(self.a, 2659)
        self.assertEqual(self.ns.GetTracked(2659).quantity, 3)
        cast(self.a, 2659)
        self.assertEqual(self.ns.GetTracked(2659).quantity, 1)
        cast(self.a, 2659)
        self.assertIsNone(self.ns.GetTracked(2659))

    def test_other_unit_ignored(self):
        track(self.a, 3932, 2)
        cast(self.a, 3932, unit="target")
        self.assertEqual(self.ns.GetTracked(3932).quantity, 2)

    def test_untracked_spell_ignored(self):
        track(self.a, 3932, 2)
        cast(self.a, 3926)
        self.assertEqual(tracked(self.a), [(3932, 202, 2, "crafts")])
        self.assertEqual(len(lua_list(self.a.mock.errors)), 0)

    def test_plan_follows_countdown(self):
        track(self.a, 3932, 2)
        self.ns.TrackedPlan()
        cast(self.a, 3932)
        p, _ = self.ns.TrackedPlan()
        self.assertEqual(item(p, 4363).need, 1)


class TrackedTooltipTest(Base):
    def setUp(self):
        super().setUp()
        track(self.a, 3932)
        track(self.a, 3938)

    def hover(self, item_id):
        self.a.run(f"GameTooltip:SetItemByID({item_id})")
        return [plain(line) for line in lua_list(self.a.g.GameTooltip.lines)]

    def test_lines_for_shared_reagent(self):
        self.assertEqual(self.hover(2841), [" ", "Needed for: Spell 3932 (1)", "Needed for: Spell 3938 (2)",
                                            "Tracked total: 0 / 3"])

    def test_raw_through_intermediates(self):
        self.assertEqual(self.hover(2770)[1:], ["Needed for: Spell 3932 (6)", "Needed for: Spell 3938 (1)",
                                                "Tracked total: 0 / 7"])
        self.a.run('mock.bags[2770] = 4; fire("BAG_UPDATE_DELAYED")')
        self.assertEqual(self.hover(2770)[-1], "Tracked total: 4 / 7")

    def test_covered_by_intermediates(self):
        # Bars in the bags cover all the ore: no "Needed for" lines, only the total.
        self.a.run('mock.bags[2840] = 50; mock.bags[2841] = 50; fire("BAG_UPDATE_DELAYED")')
        self.assertEqual(self.hover(2770), [" ", "Tracked total: 0 / 0"])

    def test_one_recipe(self):
        self.assertEqual(self.hover(2880)[1:], ["Needed for: Spell 3938 (1)", "Tracked total: 0 / 1"])

    def test_not_needed(self):
        self.assertEqual(self.hover(2449), [])

    def test_gone_after_untrack(self):
        self.assertIn("Tracked total: 0 / 3", self.hover(2841))
        self.ns.UntrackRecipe(3932)
        self.ns.UntrackRecipe(3938)
        self.assertEqual(self.hover(2841), [])

    def test_cap(self):
        for spell in (3922, 3926, 2659):
            track(self.a, spell)
        self.ns.TRACKED_TOOLTIP_MAX = 2
        self.assertEqual(self.hover(2770)[1:], ["Needed for: Spell 3932 (6)", "Needed for: Spell 3938 (1)",
                                                "and 3 more", "Tracked total: 0 / 12"])

    def test_tracked_error_swallowed(self):
        self.a.g._ns = self.ns
        self.a.run("_ns.TrackedPlan = function() error('boom') end; _after = 0; "
                   "TooltipDataProcessor.AddTooltipPostCall(0, function() _after = _after + 1 end)")
        self.assertEqual(self.hover(2841), [])
        errors = lua_list(self.a.mock.errors)
        self.assertEqual(len(errors), 1)
        self.assertIn("boom", errors[0])
        self.assertEqual(self.a.g._after, 1)


class UIBase(Base):
    """The window open on a recipe, like the calculator's PanelBase."""

    def setUp(self):
        super().setUp()
        self.a.g._ns = self.ns
        self.a.slash("")
        self.UI, self.L = self.ns.UI, self.ns.L

    def select(self, spell):
        self.UI.SelectProfession(LINES[spell])
        self.UI.SelectRecipe(spell)

    def at_minimum_size(self):
        self.a.call(self.UI.frame, "SetSize", 900, 540)


class DetailTrackTest(UIBase):
    def setUp(self):
        super().setUp()
        self.select(3932)
        self.h = self.UI.detail.header

    def test_action_row(self):
        self.assertEqual(self.h.trackButton.label.text, "Track")
        self.assertTrue(self.h.calcButton.shown)
        self.assertIn(self.h.trackedText.text, (None, ""))

    def test_track_toggle(self):
        self.a.call(self.h.trackButton, "Click")
        self.assertEqual(tracked(self.a), [(3932, 202, 1, "crafts")])
        self.assertEqual(self.h.trackButton.label.text, "Untrack")
        self.assertEqual(self.h.trackedText.text, "Tracked: 1 craft")
        self.a.call(self.h.trackButton, "Click")
        self.assertEqual(tracked(self.a), [])
        self.assertEqual(self.h.trackButton.label.text, "Track")
        self.assertEqual(self.h.trackedText.text, "")

    def test_tracked_text_items(self):
        track(self.a, 2659, 6, "items")
        self.select(2659)
        self.assertEqual(self.h.trackedText.text, "Tracked: 6 items")

    def test_follows_countdown(self):
        track(self.a, 3932, 2)
        cast(self.a, 3932)
        self.assertEqual(self.h.trackedText.text, "Tracked: 1 craft")

    def test_action_row_fits(self):
        self.at_minimum_size()
        self.h.trackButton.SetText(self.h.trackButton, "Untrack")
        self.h.trackedText.SetText(self.h.trackedText, "Tracked: 999 crafts")
        used = (4 + self.h.trackButton.width + 6 + self.h.calcButton.width + 12
                + self.h.trackedText.GetStringWidth(self.h.trackedText) + 6)
        self.assertLessEqual(used, self.UI.DetailContentWidth())
        self.assertGreaterEqual(self.UI.DetailVisibleHeight(), 340)


class PlanSourceTest(UIBase):
    def setUp(self):
        super().setUp()
        self.select(3932)
        self.a.run("""
            _rootCalls = 0
            _source = {
                kind = "test", key = "test", title = "Test plan", icon = 134400, showQuantity = false,
                Plan = function()
                    return _ns.Model.PlanMaterials({ { spellID = 3932, line = 202, crafts = 1 },
                        { spellID = 3938, line = 202, crafts = 1 } }, _ns.PlanContext())
                end,
            }
            _rootSource = setmetatable({ key = "test-roots", RenderRoot = function(i, root, y, width, entry)
                _rootCalls = _rootCalls + 1
                return y + 10
            end }, { __index = _source })""")
        self.c = self.UI.calc

    def test_open_custom_source(self):
        self.a.run("_ns.UI.OpenPlanPanel(_source)")
        self.assertTrue(self.c.shown)
        self.assertEqual(self.c.title.text, "Test plan")
        self.assertFalse(self.c.qty.shown)
        self.assertFalse(self.c.qtyLabel.shown)
        roots = [r.spellID for r in lua_list(self.c.rendered) if r.kind == "root"]
        self.assertEqual(roots, [3932, 3938])
        items = {r.item for r in lua_list(self.c.rendered) if r.kind == "item"}
        self.assertTrue({i for i, _ in COMBINED_SHOPPING} <= items)

    def test_custom_root_rows(self):
        self.a.run("_ns.UI.OpenPlanPanel(_rootSource); _rootCalls = 0; _ns.UI.RefreshCalculator()")
        self.assertEqual(self.a.g._rootCalls, 2)   # once per root and redraw
        self.assertEqual([r.kind for r in lua_list(self.c.rendered)].count("root"), 2)

    def test_calculator_source_kind(self):
        self.a.call(self.UI.detail.header.calcButton, "Click")
        self.assertEqual(self.c.source.kind, "recipe")
        self.assertTrue(self.c.qty.shown)


class CalcTrackTest(UIBase):
    def open(self, spell):
        self.select(spell)
        self.a.call(self.UI.detail.header.calcButton, "Click")
        self.c = self.UI.calc

    def click_track(self):
        self.a.call(self.c.track, "Click")

    def test_track_button(self):
        self.open(3932)
        self.assertEqual(self.c.track.label.text, "Track")
        self.UI.SetCalcQuantity(3)
        self.click_track()
        self.assertEqual(tracked(self.a), [(3932, 202, 3, "crafts")])
        self.assertEqual(self.c.track.label.text, "Tracked")
        self.assertFalse(self.a.call(self.c.track, "IsEnabled"))

    def test_update(self):
        self.open(3932)
        self.UI.SetCalcQuantity(3)
        self.click_track()
        self.UI.SetCalcQuantity(5)
        self.assertEqual(self.c.track.label.text, "Update")
        self.assertTrue(self.a.call(self.c.track, "IsEnabled"))
        self.click_track()
        self.assertEqual(self.ns.GetTracked(3932).quantity, 5)

    def test_prefill(self):
        track(self.a, 2659, 6, "items")
        self.open(2659)
        self.assertEqual((self.c.qty.text, self.c.unitKey), ("6", "items"))
        self.assertEqual(self.c.track.label.text, "Tracked")

    def test_items_unit_saved(self):
        self.open(2659)
        self.UI.SetCalcUnit("items")
        self.UI.SetCalcQuantity(3)
        self.click_track()
        self.assertEqual(tracked(self.a), [(2659, 186, 3, "items")])

    def test_detail_follows(self):
        self.open(3932)
        self.click_track()
        self.a.call(self.c.back, "Click")
        self.assertEqual(self.UI.detail.header.trackButton.label.text, "Untrack")

    def test_quantity_row_fits(self):
        self.at_minimum_size()
        self.open(2659)
        self.UI.SetCalcUnit("items")
        self.c.track.SetText(self.c.track, "Update")
        self.c.summary.SetText(self.c.summary, "4 crafts, 2 extra")
        text_w = self.a.call
        row = (10 + text_w(self.c.qtyLabel, "GetStringWidth") + 6 + self.c.qty.width + 8 + self.c.unit.width + 8
               + text_w(self.c.summary, "GetStringWidth") + 8 + self.c.track.width + 8)
        self.assertLessEqual(row, self.UI.DetailPanelWidth() - 16)


class TrackedPanelTest(UIBase):
    def setUp(self):
        super().setUp()
        self.select(3932)
        self.c = self.UI.calc
        self.button = self.UI.headerTracked

    def open(self):
        self.a.call(self.button, "Click")

    def rows(self, kind="tracked"):
        return [r for r in lua_list(self.c.rendered) if r.kind == kind]

    def row(self, spell):
        return next(r for r in self.rows() if r.spellID == spell)

    def items(self):
        return self.rows("item")

    def tooltip(self):
        return [plain(l) for l in lua_list(self.a.g.GameTooltip.lines)]

    def test_header_button(self):
        self.assertEqual(self.button.label.text, "Tracked")
        track(self.a, 3932)
        track(self.a, 2659, 6, "items")
        self.assertEqual(self.button.label.text, "Tracked 2")

    def test_opens_and_toggles(self):
        self.open()
        self.assertTrue(self.c.shown)
        self.assertEqual(self.c.source.kind, "tracked")
        self.assertEqual(self.c.title.text, "Tracked recipes")
        self.assertFalse(self.c.qty.shown)
        self.open()
        self.assertFalse(self.c.shown)

    def test_recipes_rows(self):
        track(self.a, 3932)
        track(self.a, 2659, 6, "items")
        self.open()
        got = [(r.spellID, r.quantity, r.unit, plain(r.crafter)) for r in self.rows()]
        self.assertEqual(got, [(3932, 1, "crafts", "You"), (2659, 6, "items", "Mina")])
        self.assertFalse(self.row(3932).widget.unit.shown)
        self.assertTrue(self.row(2659).widget.unit.shown)
        self.assertEqual([r.path for r in self.rows()], ["3932", "2659"])
        self.assertTrue(all(r.expanded for r in self.rows()))
        self.assertTrue(self.row(3932).widget.arrow.shown)

    def test_edit_quantity(self):
        track(self.a, 3932)
        self.open()
        box = self.row(3932).widget.qty
        self.a.call(box, "SetText", "3")
        self.assertEqual(self.ns.GetTracked(3932).quantity, 3)
        box = self.row(3932).widget.qty
        self.a.call(box, "SetText", "abc")
        box.scripts.OnEditFocusLost(box)
        self.assertEqual(box.text, "3")
        self.assertEqual(self.ns.GetTracked(3932).quantity, 3)

    def test_unit_switch(self):
        track(self.a, 2659, 6, "items")
        self.open()
        unit = self.row(2659).widget.unit
        self.a.call(unit.buttons["crafts"], "Click")
        self.assertEqual((self.ns.GetTracked(2659).unit, self.ns.GetTracked(2659).quantity), ("crafts", 6))

    def test_untrack_row(self):
        track(self.a, 3932)
        track(self.a, 2659)
        self.open()
        self.a.call(self.row(3932).widget.untrack, "Click")
        self.assertEqual([r.spellID for r in self.rows()], [2659])
        self.assertEqual(self.button.label.text, "Tracked 1")

    def test_opens_on_tree(self):
        track(self.a, 3932)
        track(self.a, 3938)
        self.open()
        kinds = [r.kind for r in lua_list(self.c.rendered)]
        self.assertEqual(kinds.count("tracked"), 2)
        self.assertEqual(kinds[0], "tracked")
        self.assertIn("item", kinds)
        self.assertIsNone(self.c.tabs)
        # Each root's reagents follow its row.
        rendered = lua_list(self.c.rendered)
        second = kinds.index("tracked", 1)
        self.assertEqual(rendered[second].spellID, 3938)
        self.assertEqual({r.item for r in rendered[second + 1:]}, {2841, 2880, 2840, 3576, 2770, 2771})
        self.a.call(self.UI.frame, "SetSize", 1200, 640)   # wide enough for the whole strip
        self.assertEqual(plain(self.c.footer.text),
                         "To buy (5): Item 2589 x2, Item 2592 x1, Item 2770 x7, Item 2771 x2, Item 2880 x1")

    def test_shared_item_same_numbers(self):
        track(self.a, 3932)
        track(self.a, 3938)   # both use Bronze Bar 2841
        self.open()
        bronze = [r for r in self.items() if r.item == 2841]
        self.assertEqual(len(bronze), 2)
        self.assertEqual(len({(r.need, r.bags, r.bank, r.verdict, r.count) for r in bronze}), 1)
        self.a.call(bronze[0].widget.switch.buttons["buy"], "Click")
        bronze = [r for r in self.items() if r.item == 2841]
        self.assertEqual(len(bronze), 2)
        self.assertTrue(all(r.widget.switch.buttons["buy"].selected for r in bronze))
        self.assertTrue(all(r.widget.mark.shown for r in bronze))

    def test_shares_tooltip(self):
        track(self.a, 3932)
        track(self.a, 3938)
        self.open()
        r = next(r for r in self.items() if r.item == 2841)
        self.a.g.enter(r.widget.needCell)
        self.assertEqual([l for l in self.tooltip() if l.startswith("Spell ")], ["Spell 3932: 1", "Spell 3938: 2"])

    def test_no_shares_tooltip_for_one_root(self):
        track(self.a, 3932)
        track(self.a, 3938)
        self.open()
        r = next(r for r in self.items() if r.item == 2880)   # only Bronze Tube uses it
        self.a.g.enter(r.widget.needCell)
        self.assertEqual([l for l in self.tooltip() if l.startswith("Spell ")], [])

    def test_untrack_keeps_other_state(self):
        track(self.a, 3932)
        track(self.a, 3938)
        self.open()
        self.a.call(self.row(3938).widget.arrow, "Click")
        self.assertFalse(self.row(3938).expanded)
        self.a.call(self.row(3932).widget.untrack, "Click")
        self.assertEqual([r.spellID for r in self.rows()], [3938])
        self.assertFalse(self.row(3938).expanded)
        self.assertEqual(self.items(), [])

    def test_collapse_root_hides_tree(self):
        track(self.a, 3932)
        self.open()
        self.a.call(self.row(3932).widget.arrow, "Click")
        self.assertEqual([r.kind for r in lua_list(self.c.rendered)], ["tracked"])

    def test_tracked_rows_hidden_on_calculator(self):
        track(self.a, 3932)
        self.open()
        widget = self.row(3932).widget
        self.a.call(self.UI.detail.header.calcButton, "Click")
        self.assertFalse(widget.shown)

    def test_empty(self):
        track(self.a, 3932)
        self.open()
        self.ns.UntrackRecipe(3932)
        self.assertTrue(self.c.message.shown)
        self.assertEqual(self.c.message.text, self.L.TRACKED_EMPTY)
        self.assertEqual(lua_list(self.c.rendered), [])
        self.assertEqual(self.c.footer.text, "")

    def test_empty_hides_headings_and_expand_buttons(self):
        track(self.a, 3932)
        self.open()
        self.assertTrue(self.c.expandAll.shown)
        self.ns.UntrackRecipe(3932)
        self.assertFalse(self.c.expandAll.shown)
        self.assertFalse(self.c.collapseAll.shown)
        self.assertFalse(any(fs.shown for fs in self.c.columns.values()))
        track(self.a, 3932)
        self.assertTrue(self.c.expandAll.shown)
        self.assertTrue(self.c.columns.need.shown)

    def test_no_arrow_without_readable_reagents(self):
        track(self.a, 3932)
        self.open()
        self.assertTrue(self.row(3932).widget.arrow.shown)
        self.a.run("mock.onlySchematics = true; mock.schematics = {}")
        self.ns.Model.schematics[3932] = None
        self.ns.MarkTrackedDirty()
        self.UI.RefreshCalculator()
        self.assertFalse(self.row(3932).widget.arrow.shown)

    def test_empty_message_wraps_within_the_panel(self):
        track(self.a, 3932)
        self.open()
        self.ns.UntrackRecipe(3932)
        msg, width = self.c.message, self.c.child.width
        self.assertTrue(msg.wordWrap)
        self.assertEqual(msg.width, width)
        lines = -(-len(self.L.TRACKED_EMPTY) * 6 // width)
        self.assertGreaterEqual(self.c.child.height, 4 + 14 * lines)

    def test_row_click_selects_recipe(self):
        track(self.a, 2659)
        self.open()
        self.a.call(self.row(2659).widget.nameButton, "Click")
        self.assertEqual((self.UI.state.line, self.UI.state.selected), (186, 2659))
        self.assertFalse(self.c.shown)

    def test_row_highlights_on_hover(self):
        # The icon and name open the recipe: one highlighted button covers both, the slot lets clicks through.
        track(self.a, 2659)
        self.open()
        w = self.row(2659).widget
        self.assertEqual(w.nameButton.highlightTexture, r"Interface\QuestFrame\UI-QuestTitleHighlight")
        self.assertEqual(w.nameButton.GetPoint(w.nameButton)[3], self.UI.PLAN_ARROW_W)   # right of the arrow
        self.assertIs(w.slot.mouseEnabled, False)

    def test_live_updates(self):
        track(self.a, 3932, 2)
        self.open()
        cast(self.a, 3932)
        self.assertEqual(self.row(3932).quantity, 1)
        self.a.run('mock.bags[2770] = 6; fire("BAG_UPDATE_DELAYED")')
        copper = next(r for r in self.items() if r.item == 2770)
        self.assertEqual((copper.bags, copper.verdict), (6, "covered"))

    def test_closes(self):
        self.open()
        self.UI.SelectRecipe(3926)
        self.assertFalse(self.c.shown)
        self.open()
        self.a.slash("")
        self.assertFalse(self.c.shown)

    def test_never_blizzard_tracking_panel(self):
        track(self.a, 2659, 6, "items")
        self.open()
        self.a.call(self.row(2659).widget.qty, "SetText", "4")
        self.a.call(self.row(2659).widget.unit.buttons["crafts"], "Click")
        self.a.call(self.row(2659).widget.untrack, "Click")
        self.assertIsNone(self.a.mock.blizzardTracked)

    def test_fits_minimum_window(self):
        self.at_minimum_size()
        track(self.a, 3932, 999)
        track(self.a, 2659, 999, "items")
        self.UI.SelectProfession(165)   # Leatherworking: the longest profession name
        text_w = self.a.call
        right = 6 + 32 + 6 + 150 + 14 + 150 + 16 + 150    # close, character menu, Recipes, Skill
        left = 14 + 34 + 10 + text_w(self.UI.header.name, "GetStringWidth")
        self.assertLessEqual(left + 12 + self.button.width + 16 + right, self.UI.Width() - self.UI.RAIL_W)
        self.open()
        unit_w = self.row(2659).widget.unit.width
        lay = self.UI.TrackedRowLayout(self.UI.DetailContentWidth(), unit_w)
        self.assertGreaterEqual(lay.nameW, 120)
        self.assertGreaterEqual(lay.nameX, 12 + 20)   # the arrow, then the icon


if __name__ == "__main__":
    unittest.main()
