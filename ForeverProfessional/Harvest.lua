-- ForeverProfessional. Licensed under the GNU GPL v3 or later.
-- In-game data harvest (issue #7): quietly record the vendors, drops and trainers the baked data doesn't
-- have, so the maintainer can bake them (tools/harvest_export.py reads the SavedVariables file).
-- Silent for players: nothing is printed or shown; the "Data" option turns it off.
--
-- ns.db.harvested = {
--     vendors  = { [npcID] = { [itemID] = day } },   recipe items this NPC sells and isn't baked for
--     drops    = { [npcID] = { [itemID] = day } },   recipe items this NPC dropped and isn't baked for
--     trainers = { [npcID] = { [spellID] = day } },  catalog recipes this trainer teaches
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

local function InCatalog(spellID)
    for _, recipes in pairs(ns.Data.Recipes or {}) do
        if recipes[spellID] then return true end
    end
    return false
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
            if not InCatalog(spell) then spells[spell] = nil end
        end
        if next(spells) == nil then h.trainers[npc] = nil end
    end
    local npcs = ns.Data.NPCs or {}
    for npc in pairs(h.npcs) do
        if npcs[npc] or not (h.vendors[npc] or h.drops[npc] or h.trainers[npc]) then h.npcs[npc] = nil end
    end
end

ns.On("PLAYER_LOGIN", function() Harvest.Prune() end)
