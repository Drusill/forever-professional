-- ForeverProfessional. Licensed under the GNU GPL v3 or later.
-- Materials calculator: a panel over the detail pane that plans one recipe with Model.PlanMaterials. The
-- panel holds the header, the quantity row and the scroll area; UI/PlanView.lua draws the plan in it as one
-- tree. The plan is the model's; this file only draws.
local _, ns = ...
local L = ns.L
local M = ns.Model
local UI = ns.UI
local Hex = UI.HexColor

local TOP_H = 100              -- header, quantity and column-heading rows above the scroll area
local QTY_ROW_H = 26           -- the quantity row, left out by sources without one
local QTY_MAX = 999
local BACK_ICON = "Interface\\ChatFrame\\ChatFrameExpandArrow"
local CRAFTER_COLORS = { me = "40c040", alt = "ffd100", nobody = "909090" }

local calc

function UI.CalcVisibleHeight()
    return UI.Height() - UI.HEADER_H - 2 * UI.GAP - ((calc and calc.top) or TOP_H) - 8 - UI.PLAN_FOOTER_H
end

-- Row pools drawn in the panel (the plan view's, a source's root rows): each registers a function that
-- hides all its rows, called before every redraw; the renderers show the ones they use.
local pools = {}

function UI.AddCalcPool(hideAll)
    pools[#pools + 1] = hideAll
end

local function Colored(hex, text) return "|cff" .. hex .. text .. "|r" end

-- "You" (green), an alt's class-coloured name, or "Nobody" (grey).
local function CrafterLabel(known)
    local text, kind = ns.CrafterText(known)
    if kind ~= "alt" then text = Colored(CRAFTER_COLORS[kind], text) end
    return text
end
UI.CrafterLabel = CrafterLabel

-- Panel -----------------------------------------------------------------------------------------------
-- The panel draws a plan source:
--   { kind, key, title, icon, showQuantity, Plan = fn() -> plan|nil,
--     Update = fn(plan) (optional: header and quantity row), Message = fn(plan) -> text|nil (optional),
--     RenderRoot = fn(i, root, y, width, entry) -> y (optional: the source's own root rows, UI/PlanView.lua),
--     Shares = fn(plan) -> Model.PlanShares(plan) (optional: when the source caches them),
--     Export = fn(plan) -> header lines, Auctionator list name (UI/Export.lua) }
-- `key` names the source's expand state for the session. The recipe source below is the materials
-- calculator; UI/Tracked.lua adds the tracked recipes.

local function Summary(rec, root)
    if not rec.creates then return "" end
    if calc.unitKey == "items" then
        local extra = root.makes - calc.quantity
        if root.crafts == 1 then return L.CALC_EXTRA_ONE:format(extra) end
        return L.CALC_EXTRA:format(root.crafts, extra)
    end
    if root.crafts == 1 then return L.CALC_MAKES_ONE:format(root.makes) end
    return L.CALC_MAKES:format(root.crafts, root.makes)
end

-- The materials calculator: one recipe, its quantity in crafts or items.
local function RecipeSource(spellID, line)
    local function Rec() return ns.Data.Recipes[line] and ns.Data.Recipes[line][spellID] end
    return {
        kind = "recipe", key = "recipe:" .. spellID, spellID = spellID, line = line, showQuantity = true,
        Valid = function() return Rec() ~= nil end,
        Plan = function()
            local rec = Rec()
            if not M.MakesSeveral(rec) then calc.unitKey = "crafts" end
            local crafts = calc.unitKey == "items" and M.CraftsFor(rec, calc.quantity) or calc.quantity
            return M.PlanMaterials({ { spellID = spellID, line = line, crafts = crafts } }, ns.PlanContext())
        end,
        Update = function(plan)
            local rec, root = Rec(), plan.roots[1]
            local multi = M.MakesSeveral(rec)
            calc.unit:SetShown(multi)
            calc.icon:SetTexture(M.RecipeIcon(spellID, rec))
            calc.title:SetText(M.RecipeDisplayName(spellID))
            calc.who:SetText(L.CALC_WHO:format(CrafterLabel(root.known)))
            calc.summary:ClearAllPoints()
            calc.summary:SetPoint("LEFT", multi and calc.unit or calc.qty, "RIGHT", 8, 0)
            calc.summary:SetPoint("RIGHT", calc.track, "LEFT", -8, 0)
            calc.summary:SetText(Summary(rec, root))
            -- Track: not tracked yet, tracked with another quantity or unit (Update), or tracked as shown.
            local entry = ns.GetTracked(spellID)
            local same = entry and entry.quantity == calc.quantity and entry.unit == calc.unitKey
            calc.track:SetText(same and L.TRACKED or entry and L.TRACK_UPDATE or L.TRACK)
            calc.track:SetActive(entry ~= nil)
            calc.track:SetEnabled(not same)
        end,
        Message = function(plan)
            if not plan.roots[1].reagents then return L.CALC_NO_REAGENTS end
        end,
        Export = function()
            local name = M.RecipeDisplayName(spellID)
            local qty = ns.TrackedText({ quantity = calc.quantity, unit = calc.unitKey })
            return { L.EXPORT_HEADER:format(name, qty) }, L.EXPORT_LIST_RECIPE:format(name)
        end,
    }
end

-- Show the header rows the source uses; the column headings and the tree move up without a quantity row.
local function LayoutSource(source)
    local q = source.showQuantity
    calc.qtyLabel:SetShown(q)
    calc.qty:SetShown(q)
    if not q then calc.unit:Hide() end   -- the recipe source shows it for multi-output recipes
    calc.summary:SetShown(q)
    calc.track:SetShown(q)
    calc.who:SetShown(q)
    calc.top = q and TOP_H or TOP_H - QTY_ROW_H
    calc.rule:ClearAllPoints()
    calc.rule:SetPoint("TOPLEFT", 1, -(calc.top - 4))
    calc.rule:SetPoint("TOPRIGHT", -1, -(calc.top - 4))
    calc.scroll:ClearAllPoints()
    calc.scroll:SetPoint("TOPLEFT", 8, -calc.top)
    calc.scroll:SetPoint("BOTTOMRIGHT", -28, 8 + UI.PLAN_FOOTER_H)
end

function UI.RefreshCalculator()
    if not (calc and calc:IsShown() and calc.source) then return end
    local source = calc.source
    if source.Valid and not source.Valid() then
        UI.CloseCalculator()
        return
    end
    calc.renders = (calc.renders or 0) + 1

    local plan = source.Plan()
    calc.plan = plan
    if source.Update then source.Update(plan) end
    if not source.Update then
        calc.title:SetText(source.title or "")
        calc.icon:SetTexture(source.icon)
    end

    local width = UI.DetailContentWidth()
    calc.child:SetWidth(width)
    calc.rendered = {}
    local pending, y = {}, 0
    local message = source.Message and source.Message(plan)
    local blocked = message ~= nil or plan == nil
    calc.export:SetEnabled(not blocked)
    UI.LayoutPlanHeader(calc, -(calc.top - 32), width, blocked)
    calc.message:SetShown(message ~= nil)
    if message then
        calc.message:SetWidth(width)
        calc.message:SetText(message)
        y = 4 + math.ceil(calc.message:GetStringHeight()) + 6
    end
    for _, hideAll in ipairs(pools) do hideAll() end
    if not blocked then y = UI.RenderPlanView(plan, y, width, pending) end
    UI.UpdatePlanFooter(plan, blocked, pending)
    calc.child:SetHeight(y + 8)
    UI.UpdateScrollBar(calc.scroll, y + 8, UI.CalcVisibleHeight())

    UI.LoadItems(pending, function() return calc:IsShown() and calc.source == source end, UI.RefreshCalculator)
end

-- Number of crafts or items wanted, 1 to 999; anything else is ignored.
function UI.SetCalcQuantity(n)
    n = tonumber(n)
    if not (calc and n) then return end
    n = math.max(1, math.min(QTY_MAX, math.floor(n)))
    calc.quantity = n
    if calc.qty:GetText() ~= tostring(n) then calc.qty:SetText(tostring(n)) end
    UI.RefreshCalculator()
end

function UI.SetCalcUnit(key)
    if not calc then return end
    calc.unitKey = key == "items" and "items" or "crafts"
    calc.unit:SetSelected(calc.unitKey)
    UI.RefreshCalculator()
end

-- Open the panel on any plan source.
function UI.OpenPlanPanel(source)
    if not (calc and source) then return end
    calc.source = source
    LayoutSource(source)
    calc:Show()
    calc.scroll:SetVerticalScroll(0)
    UI.RefreshCalculator()
    if UI.RefreshTrackedButton then UI.RefreshTrackedButton() end
end

function UI.OpenCalculator(spellID)
    if not (calc and spellID and UI.state.line) then return end
    calc.spellID, calc.line = spellID, UI.state.line
    -- A tracked recipe opens on its tracked quantity and unit.
    local entry = ns.GetTracked(spellID)
    calc.quantity = entry and entry.quantity or 1
    calc.unitKey = entry and entry.unit or "crafts"
    calc.unit:SetSelected(calc.unitKey)
    calc.qty:SetText(tostring(calc.quantity))
    UI.OpenPlanPanel(RecipeSource(spellID, UI.state.line))
end

function UI.CloseCalculator()
    if calc then calc:Hide() end
    if UI.RefreshTrackedButton then UI.RefreshTrackedButton() end
end

function UI.IsCalculatorShown()
    return calc ~= nil and calc:IsShown()
end

-- A 1–999 number box: typing a number calls set(n); empty or invalid text goes back to get() when focus
-- leaves. Shared by the calculator and the tracked recipes rows.
function UI.CreateQuantityBox(parent, get, set)
    local q = CreateFrame("EditBox", nil, parent, "BackdropTemplate")
    q:SetSize(44, 22)
    q:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    q:SetBackdropColor(Hex("090807"))
    q:SetBackdropBorderColor(Hex(UI.COLORS.line2))
    q:SetFontObject(GameFontHighlightSmall)
    q:SetJustifyH("CENTER")
    q:SetAutoFocus(false)
    q:SetNumeric(true)
    q:SetMaxLetters(3)
    q:SetScript("OnTextChanged", function(self)
        local n = tonumber(self:GetText() or "")
        if n and n ~= get(self) then set(self, n) end
    end)
    -- Empty or invalid text goes back to the last valid number.
    local function Restore(self)
        self:ClearFocus()
        local n = tostring(get(self))
        if self:GetText() ~= n then self:SetText(n) end
    end
    q:SetScript("OnEditFocusLost", Restore)
    q:SetScript("OnEnterPressed", Restore)
    q:SetScript("OnEscapePressed", Restore)
    return q
end

function UI.CreateCalculator(parent)
    calc = UI.Panel(parent, 1)
    UI.calc = calc
    calc:SetAllPoints(parent)
    calc:SetFrameLevel(parent:GetFrameLevel() + 20)
    calc:EnableMouse(true)
    calc.rendered = {}
    calc.quantity, calc.unitKey = 1, "crafts"

    calc.back = UI.CreateIconButton(calc, BACK_ICON, L.CALC_BACK, function() UI.CloseCalculator() end)
    calc.back:SetPoint("TOPLEFT", 8, -8)
    calc.back.icon:SetRotation(math.pi)
    calc.icon = calc:CreateTexture(nil, "ARTWORK")
    calc.icon:SetSize(20, 20)
    calc.icon:SetPoint("LEFT", calc.back, "RIGHT", 8, 0)
    calc.who = calc:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    calc.who:SetPoint("TOPRIGHT", -10, -14)
    calc.who:SetJustifyH("RIGHT")
    calc.title = calc:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    calc.title:SetPoint("LEFT", calc.icon, "RIGHT", 6, 0)
    calc.title:SetPoint("RIGHT", calc.who, "LEFT", -8, 0)
    calc.title:SetJustifyH("LEFT")
    calc.title:SetWordWrap(false)

    calc.qtyLabel = calc:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    calc.qtyLabel:SetPoint("TOPLEFT", 10, -45)
    calc.qtyLabel:SetText(L.CALC_QUANTITY)
    calc.qtyLabel:SetTextColor(Hex(UI.COLORS.muted))
    calc.qty = UI.CreateQuantityBox(calc, function() return calc.quantity end,
        function(_, n) UI.SetCalcQuantity(n) end)
    calc.qty:SetPoint("LEFT", calc.qtyLabel, "RIGHT", 6, 0)
    calc.unit = UI.CreateSegmented(calc, {
        { key = "crafts", label = L.CALC_CRAFTS },
        { key = "items", label = L.CALC_ITEMS },
    }, function(key) UI.SetCalcUnit(key) end)
    calc.unit:SetPoint("LEFT", calc.qty, "RIGHT", 8, 0)
    calc.summary = calc:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    calc.summary:SetJustifyH("LEFT")
    calc.summary:SetWordWrap(false)
    calc.summary:SetTextColor(Hex(UI.COLORS.muted))
    calc.track = UI.CreateToggleButton(calc, L.TRACK, function()
        ns.TrackRecipe(calc.line, calc.spellID, calc.quantity, calc.unitKey)
        UI.RefreshCalculator()
    end)
    calc.track:SetHeight(20)
    calc.track:SetPoint("RIGHT", calc, "TOPRIGHT", -8, -45 - 6)

    calc.top = TOP_H
    UI.CreatePlanHeader(calc)
    -- Export sits in the footer, at the right of the "To buy" strip.
    calc.export = UI.CreateToggleButton(calc, L.EXPORT, function()
        if calc.plan and calc.source and calc.source.Export then
            UI.ExportPlan(calc.plan, calc.source.Export(calc.plan))
        end
    end)
    UI.CreatePlanFooter(calc)

    calc.rule = calc:CreateTexture(nil, "BORDER")
    calc.rule:SetPoint("TOPLEFT", 1, -(TOP_H - 4))
    calc.rule:SetPoint("TOPRIGHT", -1, -(TOP_H - 4))
    calc.rule:SetHeight(1)
    calc.rule:SetColorTexture(Hex(UI.COLORS.line))

    local scroll = CreateFrame("ScrollFrame", "ForeverProfessionalCalcScroll", calc, "UIPanelScrollFrameTemplate")
    scroll:SetPoint("TOPLEFT", 8, -TOP_H)
    scroll:SetPoint("BOTTOMRIGHT", -28, 8 + UI.PLAN_FOOTER_H)
    local child = CreateFrame("Frame", "ForeverProfessionalCalcContent", scroll)
    child:SetSize(UI.DetailContentWidth(), 1)
    scroll:SetScrollChild(child)
    UI.StyleScroll(scroll)
    calc.scroll, calc.child = scroll, child
    calc.message = child:CreateFontString(nil, "OVERLAY", "GameFontDisable")
    calc.message:SetPoint("TOPLEFT", 0, -4)
    calc.message:SetJustifyH("LEFT")
    calc.message:SetWordWrap(true)
    calc:Hide()
end

-- After a size change: redraw for the new width.
function UI.LayoutCalculator()
    if calc and calc:IsShown() then UI.RefreshCalculator() end
end

-- Have / need follows the bags and bank while the panel is open.
ns.On("BAG_UPDATE_DELAYED", function() UI.RefreshCalculator() end)
