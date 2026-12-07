"""The mock client itself: features the addon tests rely on."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from harness import Addon, lua_list  # noqa: E402


class MockTest(unittest.TestCase):
    def setUp(self):
        self.a = Addon()
        self.a.login()

    def test_schematic_slot_alternatives(self):
        self.a.run("mock.schematics[2963] = { {2589, 2, 2592, 4306} }; "
                   "_s = C_TradeSkillUI.GetRecipeSchematic(2963, false)")
        slot = self.a.g._s.reagentSlotSchematics[1]
        self.assertEqual([r.itemID for r in lua_list(slot.reagents)], [2589, 2592, 4306])
        self.assertEqual(slot.quantityRequired, 2)

    def test_shift(self):
        self.assertFalse(self.a.lua.eval("IsShiftKeyDown()"))
        self.a.run("mock.shift = true")
        self.assertTrue(self.a.lua.eval("IsShiftKeyDown()"))

    def test_tooltip_owner(self):
        self.a.run("_o = CreateFrame('Frame'); GameTooltip:SetOwner(_o, 'ANCHOR_RIGHT')")
        self.assertTrue(self.a.lua.eval("rawequal(GameTooltip:GetOwner(), _o)"))

    def test_tooltip_line_colors(self):
        self.a.run("GameTooltip:SetOwner(UIParent); GameTooltip:AddLine('x', 0.5, 0.6, 0.7, true); "
                   "GameTooltip:AddLine('y')")
        colors = lua_list(self.a.g.GameTooltip.colors)
        self.assertEqual(list(colors[0].values()), [0.5, 0.6, 0.7])
        self.assertEqual(list(colors[1].values()), [])

    def test_refresh_data_reruns_post_calls(self):
        self.a.run("_n = 0; TooltipDataProcessor.AddTooltipPostCall(0, function() _n = _n + 1 end); "
                   "GameTooltip:SetItemByID(2589); GameTooltip:AddLine('extra'); GameTooltip:RefreshData()")
        self.assertEqual(self.a.g._n, 2)
        self.assertNotIn("extra", lua_list(self.a.g.GameTooltip.lines))

    def test_unknown_and_protected_events_throw(self):
        self.a.run("mock.unknownEvents = { NOT_AN_EVENT = true }; _f = CreateFrame('Frame')")
        ok = self.a.lua.eval("pcall(_f.RegisterEvent, _f, 'NOT_AN_EVENT')")
        self.assertFalse(ok[0])
        ok = self.a.lua.eval("pcall(_f.RegisterEvent, _f, 'COMBAT_LOG_EVENT_UNFILTERED')")
        self.assertFalse(ok[0])
        self.assertIn("ADDON_ACTION_FORBIDDEN", ok[1])
        self.assertTrue(self.a.lua.eval("pcall(_f.RegisterEvent, _f, 'MERCHANT_SHOW')"))

    def test_npc_unit(self):
        self.assertIsNone(self.a.lua.eval("UnitGUID('npc')"))
        self.a.run("mock.npc = { guid = 'Creature-0-1-1-1-3500-ABC', name = 'Vendor' }")
        self.assertEqual(self.a.lua.eval("UnitGUID('npc')"), "Creature-0-1-1-1-3500-ABC")
        self.assertEqual(self.a.lua.eval("UnitName('npc')"), "Vendor")
        self.assertEqual(self.a.lua.eval("UnitGUID('player')"), self.a.mock.guid)
        self.assertEqual(self.a.lua.eval("UnitName('player')"), "Tester")

    def test_merchant(self):
        self.a.run("mock.merchant = { 2589, 252764 }")
        self.assertEqual(self.a.lua.eval("GetMerchantNumItems()"), 2)
        self.assertEqual(self.a.lua.eval("GetMerchantItemID(2)"), 252764)
        self.assertIsNone(self.a.lua.eval("GetMerchantItemID(3)"))

    def test_loot(self):
        self.a.run("mock.loot = { { money = true, source = 'Creature-0-1-1-1-5287-AB' }, "
                   "{ item = 273096, source = 'Creature-0-1-1-1-5287-AB' } }")
        self.assertEqual(self.a.lua.eval("GetNumLootItems()"), 2)
        self.assertEqual(self.a.lua.eval("GetLootSlotType(1)"), 2)
        self.assertEqual(self.a.lua.eval("GetLootSlotType(2)"), 1)
        self.assertIsNone(self.a.lua.eval("GetLootSlotLink(1)"))
        self.assertEqual(self.a.lua.eval("GetLootSlotLink(2):match('item:(%d+)')"), "273096")
        self.assertEqual(self.a.lua.eval("GetLootSourceInfo(2)"), ("Creature-0-1-1-1-5287-AB", 1))
        self.assertEqual(self.a.mock.lootSourceCalls, 1)

    def test_trainer(self):
        self.a.run("mock.trainer = { 1252306, 99999 }")
        self.assertEqual(self.a.lua.eval("GetNumTrainerServices()"), 0)  # like Forever
        self.assertEqual(self.a.lua.eval("GetTrainerServiceInfo(2)")[1], "available")
        self.assertIsNone(self.a.lua.eval("GetTrainerServiceInfo(3)"))
        self.assertEqual(self.a.lua.eval("C_TooltipInfo.GetTrainerService(1).id"), 1252306)
        self.assertIsNone(self.a.lua.eval("C_TooltipInfo.GetTrainerService(3)"))

    def test_map_position(self):
        self.assertIsNone(self.a.lua.eval("C_Map.GetBestMapForUnit('player')"))
        self.a.run("mock.map = { id = 1444, x = 0.7469, y = 0.3112 }")
        self.assertEqual(self.a.lua.eval("C_Map.GetBestMapForUnit('player')"), 1444)
        self.assertEqual(self.a.lua.eval("C_Map.GetPlayerMapPosition(1444, 'player'):GetXY()"), (0.7469, 0.3112))

    def test_today(self):
        self.a.run("mock.today = '2026-11-30'")
        self.assertEqual(self.a.lua.eval("date('%Y-%m-%d')"), "2026-11-30")
        self.assertEqual(self.a.lua.eval("date('%Y')"), self.a.lua.eval("os.date('%Y')"))


if __name__ == "__main__":
    unittest.main()
