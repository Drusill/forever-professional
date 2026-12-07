-- ForeverProfessional. Licensed under the GNU GPL v3 or later.
-- In-game data harvest (issue #7): quietly record the vendors, drops and trainers the baked data doesn't
-- have, so the maintainer can bake them (tools/harvest_export.py reads the SavedVariables file).
-- Silent for players: nothing is printed or shown; the "Data" option turns it off.
--
-- ns.db.harvested = {
--     vendors  = { [npcID] = { [itemID] = day } },   recipe items this NPC sells and isn't baked for
--     drops    = { [npcID] = { [itemID] = day } },   recipe items this NPC dropped and isn't baked for
--     trainers = { [npcID] = { [spellID] = day } },  catalog recipes this trainer teaches and isn't baked for
--     npcs     = { [npcID] = { name, map, x, y, day } },  NPCs missing from ns.Data.NPCs
-- }
-- day is "YYYY-MM-DD", the first sighting. Each pair is stored once.
local _, ns = ...

local Harvest = {}
ns.Harvest = Harvest

local SECTIONS = { "vendors", "drops", "trainers", "npcs" }

local function Has(list, value) return ns.Model.Has(list, value) end

local function Today() return date("%Y-%m-%d") end

-- The saved harvest, every section present; nil before the saved variables load.
function Harvest.Saved()
    local db = ns.db
    if not db then return nil end
    if type(db.harvested) ~= "table" then db.harvested = {} end
    local h = db.harvested
    for _, sec in ipairs(SECTIONS) do
        if type(h[sec]) ~= "table" then h[sec] = {} end
    end
    return h
end

-- The catalog record of a recipe spell, or nil.
local function CatalogRecipe(spellID)
    for _, recipes in pairs(ns.Data.Recipes or {}) do
        if recipes[spellID] then return recipes[spellID] end
    end
    return nil
end

local function InCatalog(spellID) return CatalogRecipe(spellID) ~= nil end

-- True when the baked data already lists this NPC among the recipe's trainers.
function Harvest.TrainerCovered(spellID, npcID)
    local rec = CatalogRecipe(spellID)
    return rec ~= nil and Has(rec.trainers, npcID)
end

local function DropsHave(rec, npcID)
    for _, d in ipairs(rec.drops or {}) do
        if d[1] == npcID then return true end
    end
    return false
end

-- True when every recipe the item teaches already has this NPC as a vendor (kind "vendors") or as a
-- drop (kind "drops"; an NPC that sells the item counts too, as in the pipeline). False for items that
-- teach nothing.
local function Covered(itemID, npcID, kind)
    local recipes = ns.RecipeForItem(itemID)
    if not recipes then return false end
    for _, e in ipairs(recipes) do
        local rec = ns.Data.Recipes[e[1]][e[2]]
        local has = Has(rec.vendors, npcID) or (kind == "drops" and DropsHave(rec, npcID))
        if not has then return false end
    end
    return true
end
Harvest.Covered = Covered

-- Drop what the baked data now has (after an update), spells that left the catalog, and NPC entries that
-- NPCs.lua now has or nothing references.
function Harvest.Prune()
    local h = Harvest.Saved()
    if not h then return end
    for _, kind in ipairs({ "vendors", "drops" }) do
        for npc, items in pairs(h[kind]) do
            for item in pairs(items) do
                if not ns.RecipeForItem(item) or Covered(item, npc, kind) then items[item] = nil end
            end
            if next(items) == nil then h[kind][npc] = nil end
        end
    end
    for npc, spells in pairs(h.trainers) do
        for spell in pairs(spells) do
            if not InCatalog(spell) or Harvest.TrainerCovered(spell, npc) then spells[spell] = nil end
        end
        if next(spells) == nil then h.trainers[npc] = nil end
    end
    local npcs = ns.Data.NPCs or {}
    for npc in pairs(h.npcs) do
        if npcs[npc] or not (h.vendors[npc] or h.drops[npc] or h.trainers[npc]) then h.npcs[npc] = nil end
    end
end

-- Recording --------------------------------------------------------------------------------

-- Per event kind: handler calls, total and slowest ms, pairs recorded this session.
Harvest.stats = {}
for _, kind in ipairs({ "vendor", "loot", "trainer" }) do
    Harvest.stats[kind] = { calls = 0, ms = 0, slowest = 0, recorded = 0 }
end

-- Where the player stands (next to the NPC or corpse): map, x, y in 0-100 with one decimal.
local function Position()
    local map = C_Map.GetBestMapForUnit and C_Map.GetBestMapForUnit("player")
    if not map then return nil end
    local pos = C_Map.GetPlayerMapPosition(map, "player")
    if not pos then return map end
    local x, y = pos:GetXY()
    if not x or not y then return map end
    return map, math.floor(x * 1000 + 0.5) / 10, math.floor(y * 1000 + 0.5) / 10
end

-- Name and position of an NPC the baked data doesn't know, on its first recorded pair.
local function NoteNPC(h, npcID, name)
    if (ns.Data.NPCs and ns.Data.NPCs[npcID]) or h.npcs[npcID] then return end
    local map, x, y = Position()
    h.npcs[npcID] = { name = name, map = map, x = x, y = y, day = Today() }
end

-- Store h[section][npcID][key] once. Returns true when it's new.
local function Record(section, npcID, key, name, kind)
    local h = Harvest.Saved()
    local t = h[section][npcID]
    if t and t[key] then return false end
    if not t then
        t = {}
        h[section][npcID] = t
    end
    t[key] = Today()
    NoteNPC(h, npcID, name)
    Harvest.stats[kind].recorded = Harvest.stats[kind].recorded + 1
    return true
end

-- Frame-free entry points (the event glue below feeds them). Each returns how many pairs were new.
function Harvest.RecordVendor(npcID, name, itemIDs)
    local n = 0
    for _, item in ipairs(itemIDs) do
        if ns.RecipeForItem(item) and not Covered(item, npcID, "vendors")
            and Record("vendors", npcID, item, name, "vendor") then
            n = n + 1
        end
    end
    return n
end

function Harvest.RecordDrop(npcID, itemID)
    if ns.RecipeForItem(itemID) and not Covered(itemID, npcID, "drops")
        and Record("drops", npcID, itemID, nil, "loot") then
        return 1
    end
    return 0
end

function Harvest.RecordTrainer(npcID, name, spellIDs)
    local n = 0
    for _, spell in ipairs(spellIDs) do
        if InCatalog(spell) and not Harvest.TrainerCovered(spell, npcID)
            and Record("trainers", npcID, spell, name, "trainer") then
            n = n + 1
        end
    end
    return n
end

-- The NPC ID in a creature GUID ("Creature-0-25949-1-5496808-5287-BDABBB283A" -> 5287), or nil.
-- In instances the client can hand back a secret GUID (seen in Dire Maul, 2026-12-02): reading it throws
-- in addon code, so it gives nil and nothing is recorded.
local function CreatureID(guid)
    if type(guid) ~= "string" or (issecretvalue and issecretvalue(guid)) then return nil end
    return tonumber(guid:match("^Creature%-%d+%-%d+%-%d+%-%d+%-(%d+)%-"))
end
Harvest.CreatureID = CreatureID

-- Event glue -------------------------------------------------------------------------------

-- Run a handler when the harvest is on: timed into stats[kind], errors to the error handler so they
-- never break the player's merchant, loot or trainer window.
local function Handle(kind, fn)
    if not ns.db or not ns.Setting("harvest") then return end
    local t0 = debugprofilestop()
    local ok, err = pcall(fn)
    if not ok then geterrorhandler()(err) end
    local ms = debugprofilestop() - t0
    local s = Harvest.stats[kind]
    s.calls, s.ms = s.calls + 1, s.ms + ms
    if ms > s.slowest then s.slowest = ms end
end

local function OnMerchant()
    local npc = CreatureID(UnitGUID("npc"))
    if not npc then return end
    local items = {}
    for i = 1, GetMerchantNumItems() do
        local id = GetMerchantItemID(i)
        if id then items[#items + 1] = id end
    end
    Harvest.RecordVendor(npc, UnitName("npc"), items)
end

-- Only a recipe item's slot asks for its source. A second LOOT_OPENED for the same corpse (seen once in
-- game) rescans a few slots and records nothing new.
local ITEM_SLOT = Enum and Enum.LootSlotType and Enum.LootSlotType.Item or 1

local function OnLoot()
    for i = 1, GetNumLootItems() do
        if GetLootSlotType(i) == ITEM_SLOT then
            local link = GetLootSlotLink(i)
            local item = link and tonumber(link:match("item:(%d+)"))
            if item and ns.RecipeForItem(item) then
                local npc = CreatureID((GetLootSourceInfo(i)))
                if npc then Harvest.RecordDrop(npc, item) end
            end
        end
    end
end

-- Forever's GetNumTrainerServices returns 0 while services are listed (checked 2026-11-30), so walk
-- GetTrainerServiceInfo until it returns nil. The window's own filter decides what's listed; never change
-- it. C_TooltipInfo gives each service's spell ID without touching the shared GameTooltip.
Harvest.MAX_SERVICES = 500

local function OnTrainer()
    local npc = CreatureID(UnitGUID("npc"))
    if not npc or not C_TooltipInfo or not C_TooltipInfo.GetTrainerService then return end
    local spells = {}
    for i = 1, Harvest.MAX_SERVICES do
        if not GetTrainerServiceInfo(i) then break end
        local data = C_TooltipInfo.GetTrainerService(i)
        if data and data.id then spells[#spells + 1] = data.id end
    end
    Harvest.RecordTrainer(npc, UnitName("npc"), spells)
end

ns.On("TRAINER_SHOW", function() Handle("trainer", OnTrainer) end)
ns.On("TRAINER_UPDATE", function() Handle("trainer", OnTrainer) end)
ns.On("LOOT_OPENED", function() Handle("loot", OnLoot) end)
ns.On("MERCHANT_SHOW", function() Handle("vendor", OnMerchant) end)
ns.On("MERCHANT_UPDATE", function() Handle("vendor", OnMerchant) end)

-- /fp debug --------------------------------------------------------------------------------

local function Count(section)
    local pairsN, npcs = 0, 0
    for _, keys in pairs(section) do
        npcs = npcs + 1
        for _ in pairs(keys) do pairsN = pairsN + 1 end
    end
    return pairsN, npcs
end

function Harvest.DebugLines()
    local L, s, out = ns.L, Harvest.stats, {}
    local h = Harvest.Saved() or { vendors = {}, drops = {}, trainers = {}, npcs = {} }
    local vp, vn = Count(h.vendors)
    local dp, dn = Count(h.drops)
    local tp, tn = Count(h.trainers)
    local placed = 0
    for _ in pairs(h.npcs) do placed = placed + 1 end
    out[1] = (ns.Setting("harvest") and L.HARVEST_ON or L.HARVEST_OFF) .. " "
        .. L.HARVEST_SAVED:format(vp, vn, dp, dn, tp, tn, placed)
    out[2] = L.HARVEST_SESSION:format(s.vendor.recorded, s.loot.recorded, s.trainer.recorded)
    out[3] = L.HARVEST_COST:format(s.vendor.calls, s.vendor.ms, s.vendor.slowest, s.loot.calls, s.loot.ms,
        s.loot.slowest, s.trainer.calls, s.trainer.ms, s.trainer.slowest)
    return out
end

ns.On("PLAYER_LOGIN", function() Harvest.Prune() end)
