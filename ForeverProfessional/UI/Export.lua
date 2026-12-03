-- ForeverProfessional. Licensed under the GNU GPL v3 or later.
-- Plan export: a popup with a plan as plain text, selected for Ctrl+C (addons can't set the clipboard or
-- write files). The text waits until every item name in the plan has loaded. The text itself is built by
-- Model.ExportText.
local _, ns = ...
local L = ns.L
local M = ns.Model
local UI = ns.UI

local W, H, PAD = 420, 320, 12
local FALLBACK_SECONDS = 5   -- an item that never loads (an invalid ID) can't keep the popup loading

-- Live names for Model.ExportText: plain, no colour codes.
function UI.ExportNames()
    return {
        item = function(itemID)
            local name = C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(itemID)
            return name or ("Item #%d"):format(itemID)
        end,
        recipe = M.RecipeDisplayName,
        crafter = function(known) return (ns.CrafterText(known, true)) end,
        profession = function(line)
            local prof = ns.Data.Professions[line]
            return prof and prof.name or ""
        end,
    }
end

-- Popup ----------------------------------------------------------------------------------------------

local popup

local function Select(edit)
    edit:SetFocus()
    edit:HighlightText()
end

local function Create()
    local p = UI.Panel(UIParent, 0.97)
    p:SetSize(W, H)
    p:SetPoint("CENTER")
    p:SetFrameStrata("DIALOG")
    p:SetToplevel(true)
    p:SetClampedToScreen(true)
    p:SetMovable(true)
    p:EnableMouse(true)
    p:RegisterForDrag("LeftButton")
    p:SetScript("OnDragStart", function(self) self:StartMoving() end)
    p:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
    -- Named so Escape closes it (UISpecialFrames holds frame names).
    _G.ForeverProfessionalExport = p
    tinsert(UISpecialFrames, "ForeverProfessionalExport")

    p.title = p:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    p.title:SetPoint("TOPLEFT", PAD, -PAD)
    p.title:SetText(L.EXPORT_TITLE)
    p.close = CreateFrame("Button", nil, p, "UIPanelCloseButton")
    p.close:SetPoint("TOPRIGHT", -2, -2)

    p.auctionator = UI.CreateToggleButton(p, L.EXPORT_AUCTIONATOR, function()
        if p.text then UI.CreateAuctionatorList(p.plan, p.listName) end
    end)
    p.auctionator:SetPoint("BOTTOMRIGHT", -PAD, PAD)
    p.auctionator:Hide()
    -- What the text is for, beside the button; it wraps to a second line when Auctionator is loaded.
    p.hint = p:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    p.hint:SetPoint("BOTTOMLEFT", PAD, PAD)
    p.hint:SetPoint("BOTTOMRIGHT", p.auctionator, "BOTTOMLEFT", -8, 0)
    p.hint:SetJustifyH("LEFT")
    p.hint:SetWordWrap(true)
    p.hint:SetText(L.EXPORT_HINT)

    local scroll = CreateFrame("ScrollFrame", "ForeverProfessionalExportScroll", p, "UIPanelScrollFrameTemplate")
    scroll:SetPoint("TOPLEFT", PAD, -(PAD + 24))
    scroll:SetPoint("BOTTOMRIGHT", -(PAD + 20), PAD + 34)
    UI.StyleScroll(scroll)
    local edit = CreateFrame("EditBox", nil, scroll)
    edit:SetMultiLine(true)
    edit:SetMaxLetters(0)   -- no limit: an export runs well past 255 characters
    if edit.SetMaxBytes then edit:SetMaxBytes(0) end
    edit:SetAutoFocus(false)
    edit:SetFontObject("GameFontHighlightSmall")
    edit:SetWidth(W - 2 * PAD - 20)
    scroll:SetScrollChild(edit)
    -- The box shows the export as it is: typing puts it back, a click selects it all again.
    edit:SetScript("OnTextChanged", function(self, userInput)
        if userInput then
            self:SetText(p.text or L.EXPORT_LOADING)
            Select(self)
        end
    end)
    edit:SetScript("OnMouseUp", function(self) Select(self) end)
    edit:SetScript("OnEscapePressed", function() p:Hide() end)
    p.scroll, p.edit = scroll, edit
    p:Hide()
    return p
end

local function Popup()
    if not popup then
        popup = Create()
        UI.exportPopup = popup
    end
    return popup
end

-- Every item named in the export: the shopping list and the craft steps (enchants make no item).
local function PlanItems(plan)
    local ids, seen = {}, {}
    local function Add(id)
        if id and not seen[id] then
            seen[id] = true
            ids[#ids + 1] = id
        end
    end
    for _, e in ipairs(plan.shopping) do Add(e.item) end
    for _, st in ipairs(plan.steps) do Add(st.item) end
    return ids
end

local function Missing(ids)
    local out = {}
    for _, id in ipairs(ids) do
        if not (C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(id)) then out[#out + 1] = id end
    end
    return out
end

-- Auctionator ----------------------------------------------------------------------------------------
-- An optional dependency (## OptionalDeps), never bundled: its public API, Source/API/v1/ShoppingLists.lua.

local CALLER = "ForeverProfessional"

-- Auctionator.API.v1 when it has both calls the list needs, else nil (not loaded, or an older version).
function UI.AuctionatorAPI()
    local api = Auctionator and Auctionator.API and Auctionator.API.v1
    if type(api) == "table" and type(api.ConvertToSearchString) == "function"
        and type(api.CreateShoppingList) == "function" then
        return api
    end
    return nil
end

-- A shopping list of what's left to buy, by exact name. Replaces a list with the same name; Auctionator
-- searches it at once if the auction house is open. Its API raises errors on input it rejects.
function UI.CreateAuctionatorList(plan, listName)
    local api = UI.AuctionatorAPI()
    if not api then return false end
    local ok = pcall(function()
        local searches = {}
        for _, e in ipairs(M.ExportSearches(plan, UI.ExportNames())) do
            searches[#searches + 1] = api.ConvertToSearchString(CALLER,
                { searchString = e.name, isExact = true, quantity = e.quantity })
        end
        api.CreateShoppingList(CALLER, listName, searches)
    end)
    ns.Print(ok and L.EXPORT_LIST_DONE:format(listName) or L.EXPORT_LIST_FAILED)
    return ok
end

-- Shown while Auctionator is loaded; enabled once the text is filled and something is left to buy.
local function UpdateAuctionator(p)
    local loaded = UI.AuctionatorAPI() ~= nil
    p.auctionator:SetShown(loaded)
    p.hint:SetText(loaded and L.EXPORT_HINT_AUCTIONATOR or L.EXPORT_HINT)
    p.auctionator:SetEnabled(p.text ~= nil and #M.ExportSearches(p.plan, UI.ExportNames()) > 0)
end

local function Fill(p, text)
    p.text = text
    p.edit:SetText(text)
    if p:IsShown() then Select(p.edit) end   -- closed while loading: a hidden box takes no keys
    UpdateAuctionator(p)
end

local generation = 0   -- a newer export makes the callbacks of older ones do nothing

-- Show the popup for a plan: `header` is a list of plain lines, `listName` the Auctionator list's name.
function UI.ExportPlan(plan, header, listName)
    local p = Popup()
    generation = generation + 1
    local gen = generation
    p.plan, p.listName, p.text = plan, listName, nil
    p.edit:SetText(L.EXPORT_LOADING)
    UpdateAuctionator(p)
    p:Show()

    local ids = PlanItems(plan)
    local collecting, filled = true, false
    local function TryFill(force)
        if gen ~= generation or collecting or filled then return end
        if force or #Missing(ids) == 0 then
            filled = true
            Fill(p, M.ExportText(plan, header, UI.ExportNames()))
        end
    end
    local missing = Missing(ids)
    if #missing > 0 and Item and Item.CreateFromItemID then
        -- Asked for directly: UI.LoadItems skips items it already asked for, still loading or not.
        for _, id in ipairs(missing) do
            Item:CreateFromItemID(id):ContinueOnItemLoad(function() TryFill(false) end)
        end
    end
    collecting = false   -- cached items called back during the loop; check once now
    TryFill(false)
    if not filled then C_Timer.After(FALLBACK_SECONDS, function() TryFill(true) end) end
end

-- Tracked recipes ------------------------------------------------------------------------------------

-- "Tracked recipes", then "- <recipe>: <quantity>" per tracked recipe, in list order.
function UI.TrackedExportHeader()
    local lines = { L.EXPORT_TRACKED }
    for _, e in ipairs(ns.TrackedList()) do
        lines[#lines + 1] = L.EXPORT_TRACKED_LINE:format(M.RecipeDisplayName(e.spellID), ns.TrackedText(e))
    end
    return lines
end

-- /fp export: the tracked recipes' plan, without opening the window. False when nothing is tracked.
function UI.ExportTracked()
    local plan = ns.TrackedPlan()
    if not plan then
        ns.Print(L.EXPORT_NOTHING)
        return false
    end
    UI.ExportPlan(plan, UI.TrackedExportHeader(), L.EXPORT_LIST_TRACKED)
    return true
end
