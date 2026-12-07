-- ForeverProfessional. Licensed under the GNU GPL v3 or later.
-- The plan view: draws a plan source in the calculator panel (UI/Calculator.lua) as one tree. Each root
-- (a recipe) has its reagents under it, collapsible at every node, with the item-wide columns Need, Bags,
-- Bank (or Have, when narrow) and Plan (covered, craft N or buy N). Under the tree, the "To buy" strip.
-- The numbers are the model's (Model.PlanMaterials, Model.PlanVerdict); this file only draws.
local _, ns = ...
local L = ns.L
local M = ns.Model
local UI = ns.UI
local Hex = UI.HexColor

local ROW_H, INDENT, ARROW_W, SLOT, PAD = 24, 12, 12, 20, 6
local NUM_W, PLAN_W, CRAFTER_W, SWITCH_W, MARK_W = 34, 50, 60, 84, 8
local FOOTER_H = 28
local COMPACT_NAME_W = 110      -- below this name width at depth 0, Bags and Bank merge into Have
local CHEVRON = "Interface\\ChatFrame\\ChatFrameExpandArrow"
local CHECK_ICON = "Interface\\RaidFrame\\ReadyCheck-Ready"
local CYCLE_COLOR = "ff8040"

UI.PLAN_FOOTER_H = FOOTER_H

-- Column positions of a row at an indent depth, laid out from the right edge: the saved-choice mark,
-- the Craft | Buy switch, the crafter (full only), Plan, then Bank and Bags (full) or Have (compact), then
-- Need. The name takes what's left.
function UI.PlanRowLayout(width, depth, compact)
    local x = (depth or 0) * INDENT
    local lay = { arrowX = x, slotX = x + ARROW_W }
    lay.nameX = lay.slotX + SLOT + PAD
    lay.markX = width - MARK_W
    lay.switchX = lay.markX - PAD - SWITCH_W
    local right = lay.switchX
    if not compact then
        lay.crafterX = right - PAD - CRAFTER_W
        right = lay.crafterX
    end
    lay.planX = right - PAD - PLAN_W
    if compact then
        lay.haveX = lay.planX - PAD - NUM_W
        lay.needX = lay.haveX - PAD - NUM_W
    else
        lay.bankX = lay.planX - PAD - NUM_W
        lay.bagsX = lay.bankX - PAD - NUM_W
        lay.needX = lay.bagsX - PAD - NUM_W
    end
    lay.nameW = lay.needX - PAD - lay.nameX
    return lay
end

function UI.PlanCompact(width)
    return UI.PlanRowLayout(width, 0, false).nameW < COMPACT_NAME_W
end

local function Colored(hex, text) return "|cff" .. hex .. text .. "|r" end

local function Count(n)
    return (n and n > 0) and tostring(n) or "-"
end

-- Tooltip of a cell: its `lines`, if any.
local function ShowLines(self)
    if not (self.lines and #self.lines > 0 and GameTooltip) then return end
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    for i, line in ipairs(self.lines) do
        if i == 1 then GameTooltip:SetText(line) else GameTooltip:AddLine(line) end
    end
    GameTooltip:Show()
end

local function HideTooltip() if GameTooltip then GameTooltip:Hide() end end

-- A column cell: a frame holding one font string, with a tooltip from `lines`.
local function Cell(parent, width, justify)
    local c = CreateFrame("Frame", nil, parent)
    c:SetSize(width, ROW_H)
    c.text = c:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    c.text:SetAllPoints(c)
    c.text:SetJustifyH(justify or "RIGHT")
    c.text:SetWordWrap(false)
    c:EnableMouse(true)
    c:SetScript("OnEnter", ShowLines)
    c:SetScript("OnLeave", HideTooltip)
    return c
end

-- Rows ------------------------------------------------------------------------------------------------

local rows, used = {}, 0

UI.AddCalcPool(function()
    for _, r in ipairs(rows) do r:Hide() end
end)

-- The expand arrow of a node: pointing right = collapsed, down = expanded. RenderPlanView sets its path.
UI.PLAN_ARROW_W = ARROW_W

function UI.CreatePlanArrow(parent)
    local a = CreateFrame("Button", nil, parent)
    a:SetSize(ARROW_W, ROW_H)
    a.icon = a:CreateTexture(nil, "ARTWORK")
    a.icon:SetSize(10, 10)
    a.icon:SetPoint("CENTER")
    a.icon:SetTexture(CHEVRON)
    a:SetScript("OnClick", function(self) UI.SetPlanExpanded(self.path, not self.expanded) end)
    return a
end

local function CreateRow()
    local r = CreateFrame("Frame", nil, UI.calc.child)
    r:SetHeight(ROW_H)
    r.arrow = UI.CreatePlanArrow(r)
    r.slot = UI.CreateSlot(r, SLOT)
    r.name = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    r.name:SetJustifyH("LEFT")
    r.name:SetWordWrap(false)
    -- Hovering the name shows the item, like its icon.
    r.nameCell = CreateFrame("Frame", nil, r)
    r.nameCell:SetHeight(ROW_H)
    r.nameCell:EnableMouse(true)
    r.nameCell:SetScript("OnEnter", function(self)
        if not (self.item and GameTooltip) then return end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetItemByID(self.item)
        GameTooltip:Show()
    end)
    r.nameCell:SetScript("OnLeave", HideTooltip)
    r.needCell = Cell(r, NUM_W)
    r.need = r.needCell.text
    r.bagsCell = Cell(r, NUM_W)
    r.bags = r.bagsCell.text
    r.bankCell = Cell(r, NUM_W)
    r.bank = r.bankCell.text
    r.haveCell = Cell(r, NUM_W)
    r.have = r.haveCell.text
    r.planCell = Cell(r, PLAN_W, "LEFT")
    r.plan = r.planCell.text
    r.check = r.planCell:CreateTexture(nil, "ARTWORK")
    r.check:SetSize(14, 14)
    r.check:SetPoint("LEFT", r.planCell, "LEFT", 0, 0)
    r.check:SetTexture(CHECK_ICON)
    r.crafter = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    r.crafter:SetJustifyH("LEFT")
    r.crafter:SetWordWrap(false)
    r.crafter:SetWidth(CRAFTER_W)
    -- Craft | Buy shows the item's state. Left-click on the other side saves it; right-click on either side
    -- forgets the saved choice, back to the default.
    r.switch = UI.CreateSegmented(r, {
        { key = "craft", label = L.CALC_CRAFT },
        { key = "buy", label = L.CALC_BUY },
    })
    r.switch:SetHeight(20)
    r.switch:Layout()
    for _, b in ipairs(r.switch.order) do
        b:RegisterForClicks("LeftButtonUp", "RightButtonUp")
        b:SetScript("OnClick", function(self, button)
            local sw = r.switch
            if button == "RightButton" then
                UI.SetPlanChoice(sw.item, nil)
            elseif self.key ~= sw.current then
                UI.SetPlanChoice(sw.item, self.key)
            end
        end)
        b:SetScript("OnEnter", function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(L.PLAN_SWITCH_TIP:format(r.switch.default == "craft" and L.CALC_CRAFT or L.CALC_BUY))
            GameTooltip:Show()
        end)
        b:SetScript("OnLeave", HideTooltip)
    end
    -- The saved-choice mark: hover says what it is, right-click forgets the choice.
    r.mark = CreateFrame("Button", nil, r)
    r.mark:SetSize(MARK_W, ROW_H)
    r.mark.label = r.mark:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    r.mark.label:SetPoint("CENTER")
    r.mark.label:SetText("*")
    r.mark.label:SetTextColor(Hex(UI.COLORS.gold))
    r.mark:RegisterForClicks("RightButtonUp")
    r.mark:SetScript("OnClick", function(self) UI.SetPlanChoice(self.item, nil) end)
    r.mark:SetScript("OnEnter", ShowLines)
    r.mark:SetScript("OnLeave", HideTooltip)
    return r
end

local function Place(frame, r, x)
    frame:ClearAllPoints()
    frame:SetPoint("LEFT", r, "LEFT", x, 0)
end

-- A row at `y`, laid out for its depth and mode, every column hidden until the caller fills it.
local function TakeRow(y, width, depth, compact)
    used = used + 1
    local r = rows[used]
    if not r then
        r = CreateRow()
        rows[used] = r
    end
    r:ClearAllPoints()
    r:SetPoint("TOPLEFT", UI.calc.child, "TOPLEFT", 0, -y)
    r:SetWidth(width)
    r:Show()
    local lay = UI.PlanRowLayout(width, depth, compact)
    r.lay = lay
    Place(r.arrow, r, lay.arrowX)
    Place(r.slot, r, lay.slotX)
    Place(r.name, r, lay.nameX)
    r.name:SetWidth(lay.nameW)
    Place(r.nameCell, r, lay.nameX)
    r.nameCell:SetWidth(lay.nameW)
    r.nameCell.item = nil
    Place(r.needCell, r, lay.needX)
    Place(r.planCell, r, lay.planX)
    if compact then
        Place(r.haveCell, r, lay.haveX)
    else
        Place(r.bagsCell, r, lay.bagsX)
        Place(r.bankCell, r, lay.bankX)
        Place(r.crafter, r, lay.crafterX)
    end
    Place(r.switch, r, lay.switchX)
    Place(r.mark, r, lay.markX)
    r.mark.item, r.mark.lines = nil, nil
    r.switch:Hide()
    r.mark:Hide()
    r.arrow:Hide()
    r.slot:Show()
    r.name:SetText("")
    for _, cell in ipairs({ r.needCell, r.bagsCell, r.bankCell, r.haveCell, r.planCell }) do
        cell:Hide()
        cell.lines = nil
        cell.text:SetText("")
    end
    r.check:Hide()
    r.crafter:Hide()
    r.crafter:SetText("")
    return r
end

-- Expand state -----------------------------------------------------------------------------------------
-- Per source (source.key) and node path ("spellID>item>item..."), for the session. A path gets its default
-- the first time it's drawn; after that only the player's clicks change it.

local function States()
    local calc = UI.calc
    calc.expandState = calc.expandState or {}
    local key = calc.source.key or calc.source.kind
    calc.expandState[key] = calc.expandState[key] or {}
    return calc.expandState[key]
end

local function Expanded(states, path, default)
    if states[path] == nil then states[path] = default end
    return states[path]
end

function UI.SetPlanExpanded(path, expanded)
    if not (UI.calc and UI.calc.source and path) then return end
    States()[path] = expanded and true or false
    UI.RefreshCalculator()
end

local function HasChildren(node)
    return node.children ~= nil and #node.children > 0
end

-- Every path of the current plan's tree, roots included, expanded or collapsed.
function UI.PlanExpandAll(expanded)
    local calc = UI.calc
    if not (calc and calc.source and calc.plan and calc.plan.tree) then return end
    local states = States()
    local function Walk(node, path)
        if node.more then return end
        if HasChildren(node) then states[path] = expanded and true or false end
        for _, child in ipairs(node.children or {}) do
            if not child.more then Walk(child, path .. ">" .. child.item) end
        end
    end
    for _, tree in ipairs(calc.plan.tree) do Walk(tree, tostring(tree.spellID)) end
    UI.RefreshCalculator()
end

-- Drawing ----------------------------------------------------------------------------------------------

local function Add(entry)
    local rendered = UI.calc.rendered
    rendered[#rendered + 1] = entry
end

local function ShowArrow(r, path, expanded)
    r.arrow.path, r.arrow.expanded = path, expanded
    r.arrow.icon:SetRotation(expanded and -math.pi / 2 or 0)
    r.arrow:Show()
end

-- The default root row: icon and recipe name, who crafts it at the right.
local function RenderRoot(root, y, width, entry)
    local r = TakeRow(y, width, 0, true)
    local rec = ns.Data.Recipes[root.line] and ns.Data.Recipes[root.line][root.spellID]
    r.slot:SetItem(nil)
    r.slot.icon:SetTexture(M.RecipeIcon(root.spellID, rec))
    r.name:SetText(M.RecipeDisplayName(root.spellID))
    r.name:SetWidth(r.lay.markX - r.lay.nameX - PAD - CRAFTER_W)
    r.nameCell:SetWidth(r.lay.markX - r.lay.nameX - PAD - CRAFTER_W)
    r.nameCell.item = root.item
    Place(r.crafter, r, r.lay.markX - CRAFTER_W)
    entry.crafter = UI.CrafterLabel(root.known)
    r.crafter:SetText(entry.crafter)
    r.crafter:Show()
    entry.widget = r
    return y + ROW_H
end

local function RenderItem(plan, node, depth, path, y, width, compact, pending, states, shares)
    local n = plan.items[node.item]
    local r = TakeRow(y, width, depth, compact)
    local verdict, count = M.PlanVerdict(n)
    local entry = { kind = "item", item = node.item, depth = depth, path = path, need = n.need, bags = n.bags,
        bank = n.bank, have = n.have, verdict = verdict, count = count, expandable = HasChildren(node),
        switch = false, widget = r }
    if entry.expandable then
        entry.expanded = Expanded(states, path, not (n.kind == "craft" and n.crafts == 0))
        ShowArrow(r, path, entry.expanded)
    end
    r.slot:SetItem(node.item)
    r.nameCell.item = node.item
    local text = UI.ItemText(node.item, pending)
    if n.cycle then
        entry.note = L.CALC_CYCLE
        text = text .. " " .. Colored(CYCLE_COLOR, entry.note)
    end
    r.name:SetText(text)

    r.need:SetText(Count(n.need))
    r.needCell:Show()
    -- An item several roots use: each root's own share, before inventory.
    local share = shares and shares[node.item]
    if share and #share > 1 then
        local lines = { L.PLAN_NEED }
        for _, s in ipairs(share) do
            lines[#lines + 1] = L.PLAN_SHARE_LINE:format(M.RecipeDisplayName(plan.roots[s.root].spellID), s.need)
        end
        r.needCell.lines = lines
    end
    if compact then
        r.have:SetText(Count(n.have))
        r.haveCell.lines = { L.PLAN_HAVE_TIP:format(n.bags, n.bank) }
        r.haveCell:Show()
    else
        r.bags:SetText(Count(n.bags))
        r.bank:SetText(Count(n.bank))
        r.bagsCell:Show()
        r.bankCell:Show()
    end
    if verdict == "covered" then
        r.check:Show()
    else
        r.plan:SetText((verdict == "craft" and L.PLAN_CRAFT_N or L.PLAN_BUY_N):format(count))
    end
    r.planCell:Show()
    if n.kind == "craft" then
        entry.crafter = UI.CrafterLabel(n.known)
        if compact then
            r.planCell.lines = { L.CALC_WHO:format(entry.crafter) }
        else
            r.crafter:SetText(entry.crafter)
            r.crafter:Show()
        end
    end
    entry.mode = n.mode
    if n.switchable and not n.cycle then
        entry.switch = true
        local sw = r.switch
        sw.item, sw.default = node.item, n.default
        sw.current = n.kind == "craft" and "craft" or "buy"
        sw:SetSelected(sw.current)
        sw:Show()
        if n.mode then
            r.mark.lines = { L.PLAN_MARK_TIP:format(n.default == "craft" and L.CALC_CRAFT or L.CALC_BUY) }
        end
    elseif n.mode then
        -- A choice saved in another plan for an item this plan can't craft (it would need itself).
        r.mark.lines = { L.PLAN_MARK_CYCLE_TIP:format(n.mode == "craft" and L.CALC_CRAFT or L.CALC_BUY) }
    end
    if n.mode then
        r.mark.item = node.item
        r.mark:Show()
    end
    Add(entry)
    return y + ROW_H, entry
end

local function RenderMore(depth, y, width)
    local r = TakeRow(y, width, depth, true)
    r.slot:Hide()
    r.name:SetText(L.CALC_MORE)
    Add({ kind = "more", depth = depth, widget = r })
    return y + ROW_H
end

-- Draw the plan's tree from `y`; returns the y below it. Uncached item names go into `pending`.
function UI.RenderPlanView(plan, y, width, pending)
    used = 0
    local calc = UI.calc
    local source = calc.source
    local compact = UI.PlanCompact(width)
    local states = States()
    -- A source that already has its shares (the tracked plan caches them) passes them; others compute.
    local shares = #plan.roots > 1 and ((source.Shares and source.Shares(plan)) or M.PlanShares(plan)) or nil

    local function Children(node, depth, path)
        for _, child in ipairs(node.children or {}) do
            if child.more then
                y = RenderMore(depth, y, width)
            else
                local childPath = path .. ">" .. child.item
                local entry
                y, entry = RenderItem(plan, child, depth, childPath, y, width, compact, pending, states, shares)
                if entry.expanded then Children(child, depth + 1, childPath) end
            end
        end
    end

    for i, tree in ipairs(plan.tree) do
        local root = plan.roots[i]
        local path = tostring(tree.spellID)
        local expanded = Expanded(states, path, true)
        local entry = { kind = "root", spellID = tree.spellID, item = tree.item, path = path, expanded = expanded }
        y = (source.RenderRoot or function(_, ...) return RenderRoot(...) end)(i, root, y, width, entry)
        local arrow = entry.widget and entry.widget.arrow
        if arrow and tree.children and #tree.children > 0 then
            ShowArrow(entry.widget, path, expanded)
        elseif arrow then
            arrow:Hide()   -- no reagents to show (its schematic can't be read)
        end
        Add(entry)
        if expanded then Children(tree, 1, path) end
    end
    return y
end

-- Save an item's craft / buy choice in every plan (nil: back to the default), then redraw.
function UI.SetPlanChoice(itemID, mode)
    if not itemID then return end
    ns.SetCraftMode(itemID, mode)
    UI.RefreshCalculator()
    if UI.RefreshOptions then UI.RefreshOptions() end
end

-- Header columns -----------------------------------------------------------------------------------------

function UI.CreatePlanHeader(calc)
    calc.collapseAll = UI.CreateIconButton(calc, CHEVRON, L.COLLAPSE_ALL, function() UI.PlanExpandAll(false) end)
    calc.collapseAll.icon:SetRotation(0)
    calc.expandAll = UI.CreateIconButton(calc, CHEVRON, L.EXPAND_ALL, function() UI.PlanExpandAll(true) end)
    calc.expandAll.icon:SetRotation(-math.pi / 2)
    calc.expandAll:SetPoint("LEFT", calc.collapseAll, "RIGHT", 4, 0)
    calc.columns = {}
    for key, label in pairs({ need = L.PLAN_NEED, bags = L.PLAN_BAGS, bank = L.PLAN_BANK, have = L.PLAN_HAVE,
                              plan = L.PLAN_PLAN }) do
        local fs = calc:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
        fs:SetText(label)
        fs:SetJustifyH(key == "plan" and "LEFT" or "RIGHT")
        fs:SetWidth(key == "plan" and PLAN_W or NUM_W)
        calc.columns[key] = fs
    end
end

-- Place the header row at `top` (its y in the panel) for the content width; the scroll area starts 8 px in.
-- Hidden while the panel shows a message instead of a tree.
function UI.LayoutPlanHeader(calc, top, width, hidden)
    calc.collapseAll:ClearAllPoints()
    calc.collapseAll:SetPoint("TOPLEFT", calc, "TOPLEFT", 8, top)
    calc.collapseAll:SetShown(not hidden)
    calc.expandAll:SetShown(not hidden)
    local compact = UI.PlanCompact(width)
    local lay = UI.PlanRowLayout(width, 0, compact)
    local x = { need = lay.needX, bags = lay.bagsX, bank = lay.bankX, have = lay.haveX, plan = lay.planX }
    for key, fs in pairs(calc.columns) do
        fs:ClearAllPoints()
        if x[key] and not hidden then
            fs:SetPoint("LEFT", calc, "TOPLEFT", 8 + x[key], top - 12)
            fs:Show()
        else
            fs:Hide()
        end
    end
end

-- Footer: "To buy (n): item xN, ..." and Export ------------------------------------------------------------

local function PlainName(itemID, pending)
    return (UI.ItemText(itemID, pending):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))
end

function UI.CreatePlanFooter(calc)
    calc.footRule = calc:CreateTexture(nil, "BORDER")
    calc.footRule:SetPoint("BOTTOMLEFT", 1, FOOTER_H + 4)
    calc.footRule:SetPoint("BOTTOMRIGHT", -1, FOOTER_H + 4)
    calc.footRule:SetHeight(1)
    calc.footRule:SetColorTexture(Hex(UI.COLORS.line))
    calc.export:ClearAllPoints()
    calc.export:SetPoint("BOTTOMRIGHT", calc, "BOTTOMRIGHT", -8, 8)
    local box = CreateFrame("Frame", nil, calc)
    box:SetPoint("BOTTOMLEFT", calc, "BOTTOMLEFT", 10, 8)
    box:SetPoint("RIGHT", calc.export, "LEFT", -8, 0)
    box:SetHeight(20)
    box:EnableMouse(true)
    box:SetScript("OnEnter", ShowLines)
    box:SetScript("OnLeave", HideTooltip)
    calc.footerBox = box
    calc.footer = box:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    calc.footer:SetAllPoints(box)
    calc.footer:SetJustifyH("LEFT")
    calc.footer:SetWordWrap(false)
    -- The client reports at most a font string's width, so the footer can't measure its own overflow:
    -- a hidden twin without a width does.
    calc.footerMeasure = box:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    calc.footerMeasure:SetPoint("BOTTOMLEFT", box, "TOPLEFT", 0, 0)
    calc.footerMeasure:SetWordWrap(false)
    calc.footerMeasure:Hide()
end

-- The width the footer's text may take: the panel less its margins and the Export button.
function UI.PlanFooterWidth()
    return UI.DetailPanelWidth() - 10 - 8 - UI.calc.export:GetWidth() - 8
end

-- Fill the footer from the plan's shopping list; empty when the plan can't be shown (`blocked`).
function UI.UpdatePlanFooter(plan, blocked, pending)
    local calc = UI.calc
    calc.footerBox.lines = nil
    if blocked or not plan then
        calc.footer:SetText("")
        return
    end
    local items = {}
    for _, e in ipairs(plan.shopping) do
        if e.buy > 0 then items[#items + 1] = L.CALC_TIMES:format(PlainName(e.item, pending), e.buy) end
    end
    if #items == 0 then
        calc.footer:SetText(L.CALC_HAVE_ALL)
        return
    end
    local prefix = L.PLAN_TO_BUY:format(#items)
    local maxW = UI.PlanFooterWidth()
    local function Fits(text)
        calc.footer:SetText(text)
        calc.footerMeasure:SetText(text)
        return calc.footerMeasure:GetStringWidth() <= maxW
    end
    if Fits(prefix .. " " .. table.concat(items, ", ")) then return end
    -- Cut whole items until the rest, with "+N more", fits; the tooltip lists them all.
    calc.footerBox.lines = { L.PLAN_TO_BUY:format(#items) }
    for _, text in ipairs(items) do calc.footerBox.lines[#calc.footerBox.lines + 1] = text end
    for k = #items - 1, 0, -1 do
        local shown = {}
        for i = 1, k do shown[i] = items[i] end
        shown[#shown + 1] = L.PLAN_MORE_N:format(#items - k)
        if Fits(prefix .. " " .. table.concat(shown, ", ")) or k == 0 then return end
    end
end
