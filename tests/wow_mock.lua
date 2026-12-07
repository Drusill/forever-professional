-- Minimal mock of the WoW Forever client API (Lua 5.1), enough to load and drive the addon.
-- Loaded by tests/harness.py before the addon files. Test state lives in the global `mock`.

mock = {
    printed = {},
    errors = {},
    learned = {},            -- [spellID] = true -> C_SpellBook.IsSpellKnown
    professions = {          -- GetProfessions() / GetProfessionInfo()
        { name = "Alchemy", icon = 136240, skill = 120, max = 150, line = 171 },
        { name = "Herbalism", icon = 136246, skill = 90, max = 150, line = 182 },
    },
    waypoints = {},
    supertracked = 0,
    timers = {},
    asyncItems = {},         -- [itemID] = true -> ContinueOnItemLoad fires on flush()
    pendingItems = {},
    uncachedSpells = {},     -- [spellID] = true -> C_Spell.GetSpellName returns nil
    frames = {},
    missingAtlases = {},     -- [atlas] = true -> C_Texture.GetAtlasInfo returns nil
    atlasInfo = {},          -- [atlas] = { width, height } overrides the default size
}

function print(...)
    local t = {}
    for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end
    mock.printed[#mock.printed + 1] = table.concat(t, " ")
end

-- Secret values: mock.secrets[s] = true makes the string s secret, as the client returns some GUIDs in
-- instances. Like the client, indexing one (s:match...) throws in addon code; issecretvalue tells.
mock.secrets = {}
function issecretvalue(v) return mock.secrets[v] == true end
getmetatable("").__index = function(s, k)
    if mock.secrets[s] then
        error("attempt to index a secret string value, while execution tainted by 'ForeverProfessional'")
    end
    return string[k]
end

-- Lua/WoW globals ---------------------------------------------------------------
function strtrim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
tinsert, tremove = table.insert, table.remove
-- mock.today pins date("%Y-%m-%d"), which the harvest stamps on each sighting.
function date(fmt, ...)
    if fmt == "%Y-%m-%d" and mock.today then return mock.today end
    return os.date(fmt, ...)
end
time = os.time
function debugprofilestop() return os.clock() * 1000 end
function GetBuildInfo() return "1.60.1", "70959", "Nov 17 2026", 16001 end
function GetLocale() return mock.locale or "enUS" end
-- mock.npc = { guid, name }: the merchant or trainer whose window is open.
function UnitName(u)
    if u == "npc" then return mock.npc and mock.npc.name end
    return "Tester"
end
function UnitFullName(u) return "Tester", "" end
mock.guid = "Player-1-0000000A"
function UnitGUID(u)
    if u == "player" then return mock.guid end
    if u == "npc" then return mock.npc and mock.npc.guid end
end
function UnitLevel(u) return mock.level or 60 end
function GetRealmName() return "Realm" end
function UnitFactionGroup() return "Horde", "Horde" end
function UnitClass() return "Mage", "MAGE" end
function GetTime() return os.clock() end
function IsShiftKeyDown() return mock.shift or false end
function geterrorhandler() return function(e) mock.errors[#mock.errors + 1] = e end end
WOW_PROJECT_ID = 18
RAID_CLASS_COLORS = {
    WARRIOR = { colorStr = "ffc69b6d" }, PALADIN = { colorStr = "fff48cba" }, HUNTER = { colorStr = "ffaad372" },
    ROGUE = { colorStr = "fffff468" }, PRIEST = { colorStr = "ffffffff" }, SHAMAN = { colorStr = "ff0070dd" },
    MAGE = { colorStr = "ff3fc7eb" }, WARLOCK = { colorStr = "ff8788ee" }, DRUID = { colorStr = "ffff7c0a" },
}
LOCALIZED_CLASS_NAMES_MALE = {
    WARRIOR = "Warrior", PALADIN = "Paladin", HUNTER = "Hunter", ROGUE = "Rogue", PRIEST = "Priest",
    SHAMAN = "Shaman", MAGE = "Mage", WARLOCK = "Warlock", DRUID = "Druid",
}
UISpecialFrames = {}
SlashCmdList = {}
FACTION_STANDING_LABEL4, FACTION_STANDING_LABEL5 = "Neutral", "Friendly"
FACTION_STANDING_LABEL6, FACTION_STANDING_LABEL7, FACTION_STANDING_LABEL8 = "Honored", "Revered", "Exalted"

-- Timers run when the test calls flush().
C_Timer = {
    After = function(_, fn) mock.timers[#mock.timers + 1] = fn end,
    NewTimer = function(_, fn) mock.timers[#mock.timers + 1] = fn; return { Cancel = function() end } end,
}
function flush()
    for _ = 1, 20 do
        local t, items = mock.timers, mock.pendingItems
        mock.timers, mock.pendingItems = {}, {}
        if #t == 0 and #items == 0 then return end
        for _, f in ipairs(t) do f() end
        for _, f in ipairs(items) do f() end
    end
end

-- Frames ---------------------------------------------------------------------------
local Widget = {}
local WidgetMT = {
    __index = function(self, k)
        local m = Widget[k]
        if m then return m end
        -- Any other API method is a harmless no-op.
        if type(k) == "string" and k:match("^%u") then return function() end end
        return nil
    end,
}

local function newWidget(kind, name, parent)
    local w = setmetatable({ kind = kind, name = name, parent = parent, shown = true,
        children = {}, regions = {}, scripts = {}, points = {}, width = 0, height = 0 }, WidgetMT)
    if parent and parent.children then parent.children[#parent.children + 1] = w end
    if name then _G[name] = w end
    mock.frames[#mock.frames + 1] = w
    return w
end

function Widget:GetName() return self.name end
function Widget:GetParent() return self.parent end
function Widget:SetParent(p) self.parent = p end
function Widget:GetObjectType() return self.kind end
function Widget:Show() self.shown = true; if self.scripts.OnShow then self.scripts.OnShow(self) end end
function Widget:Hide()
    local was = self.shown
    self.shown = false
    if was and self.scripts.OnHide then self.scripts.OnHide(self) end
end
function Widget:SetShown(v) if v then self:Show() else self:Hide() end end
function Widget:IsShown() return self.shown end
function Widget:IsVisible()
    local w = self
    while w do
        if not w.shown then return false end
        w = w.parent
    end
    return true
end
function Widget:SetScript(k, fn) self.scripts[k] = fn end
function Widget:GetScript(k) return self.scripts[k] end
function Widget:HookScript(k, fn)
    local old = self.scripts[k]
    self.scripts[k] = function(...) if old then old(...) end fn(...) end
end
-- Like the client: an unknown event throws (tests list them in mock.unknownEvents), and the combat
-- log is protected on Forever (checked 2026-11-28).
function Widget:RegisterEvent(e)
    if e == "COMBAT_LOG_EVENT_UNFILTERED" then
        error("[ADDON_ACTION_FORBIDDEN] tried to call the protected function 'Frame:RegisterEvent()'.")
    end
    if mock.unknownEvents and mock.unknownEvents[e] then
        error("Frame:RegisterEvent(): Attempt to register unknown event \"" .. e .. "\"")
    end
    self.events = self.events or {}; self.events[e] = true
end
function Widget:UnregisterEvent(e) if self.events then self.events[e] = nil end end
function Widget:SetText(t)
    self.text = t
    if self.kind == "EditBox" and self.scripts.OnTextChanged then self.scripts.OnTextChanged(self, false) end
end
function Widget:GetText() return self.text end
function Widget:SetFormattedText(fmt, ...) self.text = fmt:format(...) end
function Widget:SetTextColor(r, g, b) self.color = { r, g, b } end
function Widget:SetVertexColor(r, g, b, a) self.vertex = { r, g, b, a } end
function Widget:SetTexture(t) self.texture = t; self.atlas = nil; return true end
function Widget:GetTexture() return self.texture end
function Widget:SetAtlas(a) self.atlas = a; self.texture = nil; self.texcoord = { 0.1, 0.2, 0.3, 0.4 }; return true end
function Widget:SetTexCoord(...) self.texcoord = { ... } end
function Widget:SetWordWrap(v) self.wordWrap = v end
function Widget:SetColorTexture(r, g, b, a) self.texture = { r, g, b, a } end
-- Size changes fire OnSizeChanged, like the client.
local function sized(self, w, h)
    local changed = (w ~= self.width) or (h ~= self.height)
    self.width, self.height = w, h
    if changed and self.scripts.OnSizeChanged then self.scripts.OnSizeChanged(self, w, h) end
end
function Widget:SetSize(w, h) sized(self, w, h) end
function Widget:SetWidth(w) sized(self, w, self.height) end
function Widget:SetHeight(h) sized(self, self.width, h) end
function Widget:SetResizable(v) self.resizable = v end
function Widget:SetResizeBounds(...) self.resizeBounds = { ... } end
function Widget:StartSizing(p) self.sizing = p end
function Widget:StopMovingOrSizing() self.sizing = nil end
function Widget:GetWidth() return self.width end
function Widget:GetHeight() return self.height end
function Widget:GetStringHeight()
    if self.wordWrap and (self.width or 0) > 0 then
        return 14 * math.max(1, math.ceil(self:GetStringWidth() / self.width))
    end
    return 14
end
function Widget:GetStringWidth() return #(self.text or "") * 6 end
function Widget:SetPoint(...) self.points[#self.points + 1] = { ... } end
function Widget:ClearAllPoints() self.points = {} end
function Widget:GetPoint() local p = self.points[1]; if p then return unpack(p) end end
function Widget:GetNumPoints() return #self.points end
function Widget:SetHighlightTexture(tex, blend) self.highlightTexture = tex end
function Widget:EnableMouse(v) self.mouseEnabled = v end
function Widget:SetChecked(v) self.checked = v end
function Widget:GetChecked() return self.checked end
function Widget:Enable() self.disabled = false end
function Widget:Disable() self.disabled = true end
function Widget:IsEnabled() return not self.disabled end
function Widget:SetEnabled(v) self.disabled = not v end
function Widget:GetChildren() return unpack(self.children) end
function Widget:GetRegions() return unpack(self.regions) end
function Widget:CreateTexture(name, layer)
    local t = newWidget("Texture", name, nil)
    t.parent, t.layer = self, layer
    self.regions[#self.regions + 1] = t
    return t
end
function Widget:CreateFontString(name, layer, template)
    local t = newWidget("FontString", name, nil)
    t.parent, t.layer, t.template = self, layer, template
    self.regions[#self.regions + 1] = t
    return t
end
function Widget:CreateMaskTexture(name) return self:CreateTexture(name) end
-- Like the client, a button registered for some clicks ignores the others.
function Widget:RegisterForClicks(...) self.clicks = { ... } end
function Widget:Click(button)
    button = button or "LeftButton"
    if self.clicks then
        local ok = false
        for _, c in ipairs(self.clicks) do
            if c == button .. "Up" or c == button .. "Down" or c == "AnyUp" or c == "AnyDown" then ok = true end
        end
        if not ok then return end
    end
    if self.scripts.OnClick then self.scripts.OnClick(self, button, false) end
end
function Widget:SetScrollChild(c) self.scrollChild = c; c.parent = self end
function Widget:GetScrollChild() return self.scrollChild end
-- Like the client, a scroll change fires OnVerticalScroll.
function Widget:SetVerticalScroll(v)
    local changed = v ~= (self.vscroll or 0)
    self.vscroll = v
    if changed and self.scripts.OnVerticalScroll then self.scripts.OnVerticalScroll(self, v) end
end
function Widget:GetVerticalScroll() return self.vscroll or 0 end
function Widget:GetVerticalScrollRange() return 0 end
function Widget:SetThumbTexture(t)
    if type(t) == "string" then
        self.thumb = self.thumb or self:CreateTexture()
        self.thumb:SetTexture(t)
    else
        self.thumb = t
    end
end
function Widget:GetThumbTexture() return self.thumb end
function Widget:SetMinMaxValues(a, b) self.min, self.max = a, b end
function Widget:SetValue(v) self.value = v end
function Widget:GetValue() return self.value or 0 end
function Widget:ClearFocus() self.focus = false end
function Widget:SetFocus() self.focus = true end
function Widget:HighlightText(a, b) self.highlighted = { a or 0, b or -1 } end
function Widget:SetMaxLetters(n) self.maxLetters = n end
function Widget:SetMaxBytes(n) self.maxBytes = n end
function Widget:HasFocus() return self.focus end
function Widget:GetFrameLevel() return self.level or 1 end
function Widget:SetFrameLevel(l) self.level = l end
function Widget:GetEffectiveScale() return self.effectiveScale or 1 end
function Widget:GetCenter()
    if self.center then return self.center[1], self.center[2] end
    return 500, 400
end
function Widget:GetLeft() return 100 end
function Widget:GetTop() return 700 end
function Widget:SetBackdrop(b) self.backdrop = b end
function Widget:GetFontString()
    if not self.fontString then self.fontString = self:CreateFontString() end
    return self.fontString
end
function Widget:SetFontString(fs) self.fontString = fs end
function Widget:SetNormalFontObject() end
function Widget:SetRotation(r) self.rotation = r end
function Widget:SetAlpha(a) self.alpha = a end
function Widget:GetAlpha() return self.alpha or 1 end
function Widget:SetGradient(o, a, b) self.gradient = { o, a, b } end
-- Animation groups: enough for a FlipBook animation to be configured and played.
function Widget:CreateAnimationGroup()
    local group = { playing = false, animations = {} }
    function group:CreateAnimation(kind)
        local anim = setmetatable({ kind = kind }, { __index = function() return function() end end })
        self.animations[#self.animations + 1] = anim
        return anim
    end
    function group:Play() self.playing = true end
    function group:Stop() self.playing = false end
    function group:IsPlaying() return self.playing end
    function group:SetLooping(v) self.looping = v end
    return group
end

local function applyTemplate(f, template)
    if not template then return end
    for t in template:gmatch("[^,%s]+") do
        if t == "UIPanelScrollFrameTemplate" then
            f.ScrollBar = newWidget("Slider", nil, f)
        elseif t == "UIPanelButtonTemplate" or t == "UIPanelCloseButton" then
            f.Text = f:GetFontString()
        elseif t == "InputBoxTemplate" or t == "SearchBoxTemplate" then
            f.text = f.text or ""
        end
    end
end

function CreateFrame(kind, name, parent, template)
    local f = newWidget(kind, name, parent)
    f.template = template
    applyTemplate(f, template)
    if kind == "EditBox" then f.text = "" end
    return f
end

function fire(event, ...)
    for _, f in ipairs(mock.frames) do
        if f.events and f.events[event] and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end
    end
end

UIParent = newWidget("Frame", "UIParent")
UIParent.width, UIParent.height = 1920, 1080
DEFAULT_CHAT_FRAME = { AddMessage = function(_, msg) mock.printed[#mock.printed + 1] = msg end }
-- Tooltips. Setting an item clears the tooltip (OnTooltipCleared) and then runs the item post-calls
-- registered through TooltipDataProcessor, like the retail-style client.
mock.postCalls = {}          -- [Enum.TooltipDataType] = { fn... }
Enum = { TooltipDataType = { Item = 0, Spell = 1 } }
TooltipDataProcessor = {
    AddTooltipPostCall = function(kind, fn)
        mock.postCalls[kind] = mock.postCalls[kind] or {}
        table.insert(mock.postCalls[kind], fn)
    end,
}
local function newTooltip(name)
    local t = newWidget("GameTooltip", name, UIParent)
    t.lines, t.colors = {}, {}
    local function clear(self)
        self.lines, self.colors = {}, {}
        if self.scripts.OnTooltipCleared then self.scripts.OnTooltipCleared(self) end
    end
    function t:SetOwner(o) self.owner = o; clear(self) end
    function t:GetOwner() return self.owner end
    local function runItem(self)
        for _, fn in ipairs(mock.postCalls[Enum.TooltipDataType.Item] or {}) do fn(self, { type = 0, id = self.item }) end
    end
    function t:SetItemByID(id)
        clear(self)
        self.item = id
        runItem(self)
    end
    -- Like the client's: rebuild the current item tooltip, post-calls included. A test sets
    -- `RefreshData = false` to play a client without it.
    function t:RefreshData()
        if not self.item then return end
        clear(self)
        runItem(self)
    end
    function t:GetItem() if self.item then return "Item " .. self.item, "item:" .. self.item end end
    function t:SetSpellByID(id) self.spell = id end
    function t:SetHyperlink(l) self.link = l end
    function t:AddLine(text, r, g, b)
        self.lines[#self.lines + 1] = text
        self.colors[#self.lines] = { r, g, b }
    end
    function t:SetText(text) self.lines, self.colors = { text }, { {} } end
    return t
end
GameTooltip = newTooltip("GameTooltip")
ItemRefTooltip = newTooltip("ItemRefTooltip")
-- Minimap: 198x198 like Forever's round minimap. GetMinimapShape is absent unless a test defines it.
Minimap = newWidget("Frame", "Minimap", UIParent)
Minimap.width, Minimap.height = 198, 198
Minimap.center = { 1700, 900 }
mock.cursor = { 0, 0 }       -- raw cursor position (screen pixels, before UIParent's scale)
function GetCursorPosition() return mock.cursor[1], mock.cursor[2] end

-- Drag frame with the left button and release it with the cursor at x, y.
function drag(frame, x, y)
    if frame.scripts.OnDragStart then frame.scripts.OnDragStart(frame, "LeftButton") end
    mock.cursor = { x, y }
    if frame.scripts.OnUpdate then frame.scripts.OnUpdate(frame, 0.016) end
    if frame.scripts.OnDragStop then frame.scripts.OnDragStop(frame) end
end
function enter(frame) if frame.scripts.OnEnter then frame.scripts.OnEnter(frame, false) end end
function leave(frame) if frame.scripts.OnLeave then frame.scripts.OnLeave(frame, false) end end

for _, n in ipairs({ "GameFontNormal", "GameFontNormalLarge", "GameFontNormalSmall", "GameFontHighlight",
    "GameFontHighlightSmall", "GameFontHighlightLarge", "GameFontDisable", "GameFontNormalHuge", "QuestTitleFont",
    "Fancy22Font", "ChatFontNormal", "GameFontRed", "GameFontGreen" }) do
    _G[n] = {}
end

-- Professions / spells -----------------------------------------------------------------
function GetProfessions()
    local p = mock.professions
    return p[1] and 1 or nil, p[2] and 2 or nil, nil, nil, nil
end
function GetProfessionInfo(i)
    local p = mock.professions[i]
    return p.name, p.icon, p.skill, p.max, 0, 0, p.line
end

C_SpellBook = { IsSpellKnown = function(id) return mock.learned[id] or false end }
C_Spell = {
    GetSpellName = function(id)
        if mock.uncachedSpells[id] then return nil end
        return "Spell " .. id
    end,
    GetSpellInfo = function(id)
        if mock.uncachedSpells[id] then return nil end
        return { name = "Spell " .. id, iconID = 136000 + (id % 100), spellID = id }
    end,
    GetSpellTexture = function(id) return 136000 + (id % 100) end,
}

-- A spell listed in mock.schematics = { [spellID] = { {itemID, count}... } } gets those reagent slots;
-- with mock.onlySchematics, unlisted spells have none. Otherwise every spell gets the fixed schematic below.
mock.schematics = {}
mock.outputs = {}
C_TradeSkillUI = {
    GetRecipeSchematic = function(id, isRecraft)
        mock.schematicCalls = (mock.schematicCalls or 0) + 1
        if mock.noSchematic then return nil end
        local listed = mock.schematics[id]
        if listed then
            -- A slot is {itemID, count, alternative itemIDs...}.
            local slots = {}
            for i, r in ipairs(listed) do
                local reagents = { { itemID = r[1] } }
                for k = 3, #r do reagents[#reagents + 1] = { itemID = r[k] } end
                slots[i] = { reagents = reagents, quantityRequired = r[2] }
            end
            return { recipeID = id, outputItemID = mock.outputs[id], quantityMin = 1, quantityMax = 1,
                reagentSlotSchematics = slots }
        end
        if mock.onlySchematics then return nil end
        return {
            recipeID = id, outputItemID = 2454, quantityMin = 1, quantityMax = 1,
            reagentSlotSchematics = {
                { reagents = { { itemID = 765 } }, quantityRequired = 1 },
                { reagents = { { itemID = 2447 } }, quantityRequired = 2 },
                { reagents = { { itemID = 3371 } }, quantityRequired = 1 },
            },
        }
    end,
    -- Blizzard's own recipe tracking: the addon must never call it.
    SetRecipeTracked = function() mock.blizzardTracked = true end,
    GetRecipesTracked = function() mock.blizzardTracked = true; return {} end,
}

-- Items: ContinueOnItemLoad is synchronous unless mock.asyncItems[id] is set.
-- GetItemCount: mock.bags[id], plus mock.bank[id] when the bank is asked for.
mock.itemNames = {}
mock.bags, mock.bank = {}, {}
C_Item = {
    GetItemCount = function(id, includeBank)
        return (mock.bags[id] or 0) + (includeBank and mock.bank[id] or 0)
    end,
    GetItemNameByID = function(id) return mock.itemNames[id] end,
    GetItemIconByID = function(id) return 134000 + (id % 1000) end,
    -- The client throws on nil ("Usage: local itemQuality = C_Item.GetItemQualityByID(itemInfo)").
    GetItemQualityByID = function(id)
        if id == nil then error("Usage: local itemQuality = C_Item.GetItemQualityByID(itemInfo)") end
        return 1
    end,
    GetItemInfoInstant = function(id) return id, "Trade Goods", "Herb", "", 134000 + (id % 1000), 7, 9 end,
    GetItemInfo = function(id) local n = mock.itemNames[id]; if n then return n, "item:" .. id, 1 end end,
    DoesItemExistByID = function(id) return true end,
    IsItemDataCachedByID = function(id) return mock.itemNames[id] ~= nil end,
}
Item = {
    CreateFromItemID = function(_, id)
        return {
            ContinueOnItemLoad = function(_, cb)
                local function load() mock.itemNames[id] = mock.itemNames[id] or ("Item " .. id); cb() end
                if mock.asyncItems[id] then mock.pendingItems[#mock.pendingItems + 1] = load else load() end
            end,
            GetItemName = function() return mock.itemNames[id] end,
            GetItemID = function() return id end,
        }
    end,
}

-- Maps / reputation --------------------------------------------------------------------------
C_Map = {
    -- mock.map = { id, x, y } (x, y 0-1): where the player stands; nil like an instance.
    GetBestMapForUnit = function(unit) return mock.map and mock.map.id end,
    GetPlayerMapPosition = function(map, unit)
        local m = mock.map
        if not m or m.id ~= map then return nil end
        return { GetXY = function() return m.x, m.y end }
    end,
    GetMapInfo = function(id) return { mapID = id, name = "Map " .. id } end,
    GetAreaInfo = function(id) return "Area " .. id end,
    CanSetUserWaypointOnMap = function(id) return id ~= 0 end,
    SetUserWaypoint = function(point) mock.waypoints[#mock.waypoints + 1] = point end,
    ClearUserWaypoint = function() end,
}
C_SuperTrack = { SetSuperTrackedUserWaypoint = function(v) if v then mock.supertracked = mock.supertracked + 1 end end }
UiMapPoint = {
    CreateFromCoordinates = function(map, x, y) return { uiMapID = map, x = x, y = y } end,
}
C_Reputation = { GetFactionDataByID = function(id) return { factionID = id, name = "Faction " .. id } end }
function GetRealZoneText(id) return "Instance " .. tostring(id) end

C_Texture = {
    GetAtlasInfo = function(n)
        if mock.missingAtlases[n] then return nil end
        if mock.atlasInfo[n] then return mock.atlasInfo[n] end
        return { width = 16, height = 68, file = 1, leftTexCoord = 0, rightTexCoord = 1, topTexCoord = 0, bottomTexCoord = 1 }
    end,
}
function CreateColor(r, g, b, a) return { r = r, g = g, b = b, a = a } end

-- Merchant, loot and trainer windows (the harvest reads them) ----------------------------
-- mock.merchant = { itemID... }: the open merchant's items.
function GetMerchantNumItems() return #(mock.merchant or {}) end
function GetMerchantItemID(i) return (mock.merchant or {})[i] end

-- mock.loot = { { item = itemID, source = guid } or { money = true, source = guid }... }.
-- Slot types: 1 item, 2 money (Enum.LootSlotType). mock.lootSourceCalls counts GetLootSourceInfo.
function GetNumLootItems() return #(mock.loot or {}) end
function GetLootSlotType(i)
    local s = (mock.loot or {})[i]
    if not s then return 0 end
    return s.money and 2 or 1
end
function GetLootSlotLink(i)
    local s = (mock.loot or {})[i]
    if not s or s.money then return nil end
    return "|cffffffff|Hitem:" .. s.item .. "::::::::60:::::|h[Item " .. s.item .. "]|h|r"
end
function GetLootSourceInfo(i)
    mock.lootSourceCalls = (mock.lootSourceCalls or 0) + 1
    local s = (mock.loot or {})[i]
    if s then return s.source, 1 end
end

-- mock.trainer = { spellID... }: the services the trainer window lists. Like Forever (checked
-- 2026-11-30), GetNumTrainerServices returns 0 and GetTrainerServiceInfo returns nil past the end.
function GetNumTrainerServices() return 0 end
function GetTrainerServiceInfo(i)
    local id = (mock.trainer or {})[i]
    if id then return "Service " .. id, "available", 136000, 0, "Category" end
end
C_TooltipInfo = {
    GetTrainerService = function(i)
        mock.trainerTooltipCalls = (mock.trainerTooltipCalls or 0) + 1
        local id = (mock.trainer or {})[i]
        if id then return { type = 1, id = id, lines = {} } end
    end,
}
