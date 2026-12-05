# Plan Export Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An Export button on the plan panel and `/fp export` open a popup with the plan as plain text
(shopping list with have / need, then the steps), selected for Ctrl+C, and, when Auctionator is loaded, a
button that turns what's left to buy into an Auctionator shopping list.

**Architecture:** `Model.ExportText` / `Model.ExportSearches` turn a plan into text and search entries,
frame-free. `UI/Export.lua` (new) owns the popup, the wait for item names, the export headers, the
Auctionator adapter and `UI.ExportTracked` for the command. `UI/Calculator.lua` gets the Export button and
each plan source an `Export(plan)` function; `Core.lua` routes `/fp export`.

**Tech Stack:** Lua 5.1 (WoW Forever client, interface 16001); Python 3.12 `unittest` + `lupa` against
`tests/wow_mock.lua`.

**Spec:** `docs/superpowers/specs/2026-12-01-plan-export-design.md` (issue #22)

## Global Constraints

- Branch `feat/22-plan-export` (off `develop`), one commit per task, don't push. Conventional Commits, no
  `Co-Authored-By` or AI attribution. The pull request into `develop` says `Closes #22`, opened only when the
  user asks.
- Test first: watch each new test fail, then make it pass.
- After every change: `mise exec -- python -m unittest discover tests`. The whole suite stays green.
- New Lua file `UI/Export.lua`, listed in the TOC right after `UI\Tracked.lua` with
  ` [AllowLoadGameType camelot][ExcludeLoadGameType classic]`. TOC changes need a full client restart.
- Never edit `ForeverProfessional/Data/`, `tools/` or the community addons (Auctionator included).
- Auctionator is optional: `## OptionalDeps: Auctionator`, never bundled; every call to it inside `pcall`.
- Export text is plain: no `|c`, `|r`, `|T` escapes anywhere in it.
- Every user-visible string goes through `Locale.lua`. New strings, verbatim:

```lua
L.EXPORT = "Export"
L.EXPORT_TITLE = "Export"
L.EXPORT_LOADING = "Loading item names…"
L.EXPORT_HINT = "Press Ctrl+C to copy, Esc to close."
L.EXPORT_HEADER = "%s: %s"                       -- recipe name, "6 crafts"
L.EXPORT_TRACKED = "Tracked recipes"
L.EXPORT_TRACKED_LINE = "- %s: %s"
L.EXPORT_BUY = "%s: buy %d (have %d / need %d)"
L.EXPORT_HAVE = "%s: have %d / need %d"
L.EXPORT_STEP = "%d. %s x%d (%s)"                -- number, name, crafts, "Mining, You" or "You"
L.EXPORT_WHO = "%s, %s"                          -- profession, crafter
L.EXPORT_NOTHING = "Nothing is tracked."
L.EXPORT_AUCTIONATOR = "Create Auctionator list"
L.EXPORT_LIST_RECIPE = "FP: %s"
L.EXPORT_LIST_TRACKED = "FP: Tracked"
L.EXPORT_LIST_DONE = "Auctionator list \"%s\" created."
L.EXPORT_LIST_FAILED = "Auctionator couldn't create the list."
```

  Section headings reuse `L.CALC_SHOPPING` ("Shopping") and `L.CALC_STEPS` ("Steps"); the empty shopping
  line reuses `L.CALC_HAVE_ALL`; quantities reuse `ns.TrackedText`.
- Auctionator caller ID: `"ForeverProfessional"`. Name-loading fallback: 5 seconds.

## Review Focus

- `/fp export` before the window was ever opened: the popup is created on demand on `UIParent` and works
  (Task 3 test `test_slash_export_without_window`).
- An item the panel already asked to load, still in flight, when Export is clicked: the popup must still
  wait for it, not print `Item #id` (Task 2 test `test_waits_for_item_requested_by_panel`).
- Export clicked again, or the quantity changed and exported again, while names load: the older export's
  callbacks must not overwrite the newer text (Task 2 test `test_newer_export_wins`).
- Auctionator loaded but an older API without `CreateShoppingList`: no button, no error (Task 4 test
  `test_button_hidden_with_partial_api`).
- Typing into the popup's box: the text snaps back to the export (Task 2 test `test_edits_are_undone`).

---

### Task 1: Export text and search entries in Model

**Files:**
- Modify: `ForeverProfessional/Model.lua` (after `M.PlanTree`)
- Modify: `ForeverProfessional/Locale.lua` (all strings from Global Constraints, in a new `-- Export` block
  after the tracked strings)
- Create: `tests/test_export.py`

**Interfaces:**
- Consumes: a plan from `M.PlanMaterials` (`plan.shopping = {{item, need, have, buy}}`,
  `plan.steps = {{item, spellID, line, crafts, known, root}}`).
- Produces:
  - `M.ExportText(plan, header, names) -> string`. `header`: list of plain lines. `names = { item =
    fn(itemID) -> string, recipe = fn(spellID) -> string, crafter = fn(known) -> string, profession =
    fn(line) -> string }`. Lines joined with `"\n"`, no trailing newline.
  - `M.ExportSearches(plan, names) -> { {name = string, quantity = number}... }`.

Text layout: header lines, `""`, `L.CALC_SHOPPING`, one line per shopping entry (`L.EXPORT_BUY:format(name,
buy, have, need)` when `buy > 0`, else `L.EXPORT_HAVE:format(name, have, need)`), or `L.CALC_HAVE_ALL` when
`plan.shopping` is empty, then `""`, `L.CALC_STEPS`, one line per step `L.EXPORT_STEP:format(i, label,
crafts, who)`. `label` is `names.item(step.item)` or, when `step.item` is nil (enchant),
`names.recipe(step.spellID)`. `who` is `L.EXPORT_WHO:format(profession, crafter)`, or the crafter alone when
the profession name is empty. Searches: shopping entries with `buy > 0`, in shopping order.

- [ ] **Step 1: Write the failing tests** in `tests/test_export.py`, class `ExportTextTest`, reusing
  `CALC`, `seed`, `LINES` from `test_calculator`. A helper builds `names` as a Lua table:
  `item = "Name <id>"`, `recipe = "Recipe <spellID>"`, `crafter = "You"` if `known.me` else `"Nobody"`,
  `profession = ns.Data.Professions[line].name`. The plan is
  `M.PlanMaterials({{spellID = 3932, line = 202, crafts = 1}}, ns.PlanContext())` with
  `mock.bags[2589] = 2` (so Linen Cloth, 2589, needs 2 and has 2).

```python
def test_recipe_plan_text(self):
    text = self.export(3932, header=["Recipe 3932: 1 craft"])
    lines = text.split("\n")
    self.assertEqual(lines[:3], ["Recipe 3932: 1 craft", "", "Shopping"])
    self.assertIn("Name 2589: have 2 / need 2", lines)
    self.assertIn("Name 2770: buy 6 (have 0 / need 6)", lines)
    i = lines.index("Steps")
    self.assertEqual(lines[i - 1], "")
    self.assertTrue(lines[i + 1].startswith("1. "))
    self.assertEqual(lines[-1], "%d. Name 4366 x1 (Engineering, You)" % (len(lines) - i - 1))

def test_shopping_order_follows_plan(self):   # item ID order, as plan.shopping
def test_two_roots(self):                     # roots 3932 and 3938: both roots are the last two steps
def test_everything_in_bags(self):            # all raw items in mock.bags: line after "Shopping" is CALC_HAVE_ALL
def test_enchant_step_uses_recipe_name(self): # first_enchant_without_output (test_tracked): last step "N. Recipe <id> x1 (...)"
def test_empty_profession_name(self):         # names.profession returns "": step ends "(You)"
def test_no_escape_codes(self):               # "|" not in text
def test_searches_skip_bought_out(self):
    s = self.searches(3932)
    self.assertNotIn("Name 2589", [e.name for e in s])
    self.assertIn(("Name 2770", 6), [(e.name, e.quantity) for e in s])
```

- [ ] **Step 2: Run** `mise exec -- python -m unittest tests.test_export -v`. Expected: FAIL
  (`ExportText` is nil).
- [ ] **Step 3: Add the strings to `Locale.lua` and implement `M.ExportText` and `M.ExportSearches`.**
- [ ] **Step 4: Run** `mise exec -- python -m unittest discover tests`. Expected: all pass.
- [ ] **Step 5: Commit** `feat: build plan export text in the model (#22)`.

---

### Task 2: Export popup and waiting for item names

**Files:**
- Create: `ForeverProfessional/UI/Export.lua`
- Modify: `ForeverProfessional/ForeverProfessional_Camelot.toc` (add `UI\Export.lua` after
  `UI\Tracked.lua`, with the load-condition suffix)
- Modify: `ForeverProfessional/Characters.lua:220` (`ns.CrafterText(known, plain)`)
- Modify: `tests/wow_mock.lua` (`Widget:HighlightText(a, b)` records `self.highlighted = {a, b}`)
- Modify: `AGENTS.md` (Layout table: `UI/Export` in the addon code row)
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: `M.ExportText`, `M.ExportSearches` (Task 1).
- Produces:
  - `ns.CrafterText(known, plain) -> text, kind`: with `plain` true an alt is `ns.CharName(key)` (not the
    class-coloured `ns.CharLabel`). Existing callers are unchanged.
  - `UI.ExportNames() -> names` (the live `names` table for `M.ExportText`: `C_Item.GetItemNameByID(id)`
    or `("Item #%d"):format(id)`, `M.RecipeDisplayName`, `ns.CrafterText(known, true)`,
    `ns.Data.Professions[line].name` or `""`).
  - `UI.ExportPlan(plan, header, listName)`: shows the popup for a plan; `listName` is kept for Task 4.
  - `UI.exportPopup`: the frame, named `"ForeverProfessionalExport"`, with fields `edit` (EditBox), `hint`,
    `title`, `close`, `text` (the exported string, nil while loading), `plan` and `listName` (as passed to
    the last `UI.ExportPlan`, for Task 4).

Popup: `UI.Panel(UIParent, 0.97)`, `DIALOG` strata, 420×320, centred, movable by dragging its title,
close button top right, added to `UISpecialFrames`, created on first use. A `UIPanelScrollFrameTemplate`
scroll frame holds a multi-line EditBox (`SetMultiLine(true)`, `SetAutoFocus(false)`, `GameFontHighlightSmall`).
On fill: `SetText(text)`, `SetFocus()`, `HighlightText()`. `OnTextChanged(self, userInput)` with
`userInput` restores `popup.text` and highlights again; `OnMouseUp` highlights again; `OnEscapePressed`
hides the popup.

Waiting: `UI.ExportPlan` increments a generation counter, collects every `item` of `plan.shopping` and
`plan.steps` (skip nil), and for each with no `C_Item.GetItemNameByID` calls
`Item:CreateFromItemID(id):ContinueOnItemLoad(cb)` directly. While any are missing the popup shows
`L.EXPORT_LOADING` in the box, `popup.text = nil`. Each callback, and a `C_Timer.After(5, ...)` fallback,
checks its generation and fills when nothing is missing (the fallback fills regardless). Synchronous
callbacks during the collect loop must not fill twice or before the loop ends.

- [ ] **Step 1: Write the failing tests**, class `ExportPopupTest` (setUp as `ExportTextTest`, plan for
  3932, header `{"H"}`):

```python
def test_popup_shows_text_selected(self):
    self.UI.ExportPlan(self.plan, self.header, "FP: X")
    p = self.UI.exportPopup
    self.assertTrue(p.shown)
    self.assertEqual(p.edit.text, p.text)
    self.assertTrue(p.text.startswith("H\n\nShopping"))
    self.assertTrue(p.edit.focus)
    self.assertIsNotNone(p.edit.highlighted)
    self.assertIn("ForeverProfessionalExport", lua_list(self.a.g.UISpecialFrames))

def test_alt_crafter_plain(self):        # plan for 2657 (Mina knows it): step line ends "(Mining, Mina)", no "|c"
def test_loading_until_names_arrive(self):
    self.a.run("mock.itemNames = {}; mock.asyncItems = { [2770] = true }")
    self.UI.ExportPlan(self.plan, self.header, "FP: X")
    p = self.UI.exportPopup
    self.assertIsNone(p.text)
    self.assertEqual(p.edit.text, self.L.EXPORT_LOADING)
    self.a.run("for _, f in ipairs(mock.pendingItems) do f() end; mock.pendingItems = {}")
    self.assertIn("Item 2770: buy 6", p.text)

def test_waits_for_item_requested_by_panel(self):
    # UI.ItemText marks 2770 requested; it is still loading when the export starts.
    self.a.run("mock.itemNames = {}; mock.asyncItems = { [2770] = true }")
    self.a.run("_ns.UI.ItemText(2770, {})")   # needs self.a.g._ns = self.a.ns in setUp
    self.UI.ExportPlan(self.plan, self.header, "FP: X")
    self.assertIsNone(self.UI.exportPopup.text)

def test_fallback_after_timeout(self):
    # async item never loads: run only mock.timers; text has "Item #2770" and popup.text is set
def test_newer_export_wins(self):
    # first export of 3932 waits on async 2770; second export of 2657 with header {"Second"}, all cached;
    # then resolve pending items and timers: popup.text still starts with "Second"
def test_edits_are_undone(self):
    p = self.export_now()
    p.edit.text = "typed"
    p.edit.scripts.OnTextChanged(p.edit, True)
    self.assertEqual(p.edit.text, p.text)

def test_escape_hides(self):              # p.edit.scripts.OnEscapePressed(p.edit): p.shown is False
```

- [ ] **Step 2: Run** `mise exec -- python -m unittest tests.test_export -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** `ns.CrafterText(known, plain)`, the mock `HighlightText`, `UI/Export.lua`
  (`UI.ExportNames`, `UI.ExportPlan`, the popup), the TOC line and the AGENTS.md layout entry.
- [ ] **Step 4: Run** `mise exec -- python -m unittest discover tests`. Expected: all pass (the TOC test in
  `test_addon.py` sees the new file).
- [ ] **Step 5: Commit** `feat: show a plan export popup that waits for item names (#22)`.

---

### Task 3: Export button on the plan panel and `/fp export`

**Files:**
- Modify: `ForeverProfessional/UI/Calculator.lua` (`RecipeSource`: `Export`; `UI.CreateCalculator`:
  `calc.export`; `LayoutSource`: anchors; `UI.RefreshCalculator`: enable state)
- Modify: `ForeverProfessional/UI/Tracked.lua` (`source.Export`)
- Modify: `ForeverProfessional/UI/Export.lua` (`UI.TrackedExportHeader`, `UI.ExportTracked`)
- Modify: `ForeverProfessional/Core.lua` (slash handler), `ForeverProfessional/Locale.lua` (`L.HELP`)
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: `UI.ExportPlan` (Task 2), `ns.TrackedPlan`, `ns.TrackedList`, `ns.TrackedText`.
- Produces:
  - Plan source field `Export = fn(plan) -> header, listName`.
    - Recipe: `{ L.EXPORT_HEADER:format(M.RecipeDisplayName(spellID), ns.TrackedText({ quantity =
      calc.quantity, unit = calc.unitKey })) }`, `L.EXPORT_LIST_RECIPE:format(M.RecipeDisplayName(spellID))`.
    - Tracked: `UI.TrackedExportHeader()`, `L.EXPORT_LIST_TRACKED`.
  - `UI.TrackedExportHeader() -> { L.EXPORT_TRACKED, L.EXPORT_TRACKED_LINE:format(name, ns.TrackedText(e))... }`
    in `ns.TrackedList()` order.
  - `UI.ExportTracked() -> boolean`: false (and prints `L.EXPORT_NOTHING`) when `ns.TrackedPlan()` is nil,
    else opens the popup and returns true.
  - `calc.export`: a `UI.CreateToggleButton(calc, L.EXPORT, ...)` that calls
    `UI.ExportPlan(calc.plan, calc.source.Export(calc.plan))`.

Layout: `calc.export` at the tab row's right edge (`TOPRIGHT`, `-8`, same `y` as the tabs); `calc.reset`
anchored `RIGHT` to `calc.export`'s `LEFT` with a 6px gap. Enabled when `calc.plan` is non-nil and
`source.Message(plan, tab)` returned nil (the `blocked` flag in `RefreshCalculator`). `/fp export` (case
insensitive) calls `ns.UI.ExportTracked()`. `L.HELP` gains `|cffffd200/fp export|r exports your tracked
recipes, ` before the `chars` entry.

- [ ] **Step 1: Write the failing tests**, class `ExportPanelTest(PanelBase)` from `test_calculator`:

```python
def test_recipe_export(self):
    self.UI.SetCalcQuantity(3)
    self.a.call(self.c.export, "Click")
    p = self.UI.exportPopup
    self.assertTrue(p.text.startswith("Spell 3932: 3 crafts\n"))
    self.assertEqual(p.listName, "FP: Spell 3932")

def test_items_unit_header(self):        # a multi-output recipe (2659) in Items, qty 10: header "Spell 2659: 10 items"
def test_tracked_export(self):
    # track 3932 (2 crafts) and 3938 (1 craft), UI.OpenTracked(), click export:
    # text starts "Tracked recipes\n- Spell 3932: 2 crafts\n- Spell 3938: 1 craft\n"; listName "FP: Tracked"
def test_disabled_without_reagents(self):  # open a recipe with no schematic: export not IsEnabled()
def test_disabled_when_nothing_tracked(self):  # UI.OpenTracked() with an empty list: not IsEnabled()
def test_export_left_of_reset_layout(self):    # reset's point is RIGHT relative to export
def test_slash_export(self):
    # track 3932, slash("export"): popup shown, text starts "Tracked recipes"
def test_slash_export_nothing(self):    # empty list: printed() contains "Nothing is tracked."; no popup
```

  Plus `test_slash_export_without_window` in a plain `unittest.TestCase`: `Addon(setup=CALC)`, `login()`,
  `seed`, track 3932, `slash("export")` without `slash("")` first: popup shown with text.
- [ ] **Step 2: Run** `mise exec -- python -m unittest tests.test_export -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** the source `Export` functions, `calc.export` and its layout and enable state,
  `UI.TrackedExportHeader`, `UI.ExportTracked`, the slash route and `L.HELP`.
- [ ] **Step 4: Run** `mise exec -- python -m unittest discover tests`. Expected: all pass.
- [ ] **Step 5: Commit** `feat: export a plan from the panel and with /fp export (#22)`.

---

### Task 4: Auctionator shopping list

**Files:**
- Modify: `ForeverProfessional/ForeverProfessional_Camelot.toc` (`## OptionalDeps: Auctionator` after
  `## SavedVariables`)
- Modify: `ForeverProfessional/UI/Export.lua` (`UI.AuctionatorAPI`, `UI.CreateAuctionatorList`, the
  popup's `auctionator` button)
- Modify: `README.md` (the export, `/fp export`, the Auctionator button), `AGENTS.md` (Auctionator as an
  optional dependency: its two API calls, never bundled)
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: `M.ExportSearches`, `UI.ExportNames`, `popup.listName` (Tasks 1-3).
- Produces:
  - `UI.AuctionatorAPI() -> table|nil`: `Auctionator.API.v1` when it and both `ConvertToSearchString` and
    `CreateShoppingList` are functions, else nil.
  - `UI.CreateAuctionatorList(plan, listName) -> boolean`: in one `pcall`, a search string per
    `M.ExportSearches(plan, UI.ExportNames())` entry via `api.ConvertToSearchString("ForeverProfessional",
    { searchString = name, isExact = true, quantity = quantity })`, then
    `api.CreateShoppingList("ForeverProfessional", listName, searchStrings)`. Prints
    `L.EXPORT_LIST_DONE:format(listName)` or `L.EXPORT_LIST_FAILED`.
  - `popup.auctionator`: a `UI.CreateToggleButton` labelled `L.EXPORT_AUCTIONATOR`, bottom right of the
    popup; the hint sits bottom left. Shown only when `UI.AuctionatorAPI()` is non-nil (checked on every
    `UI.ExportPlan`, since Auctionator could load later). Enabled only when the text is filled and
    `#M.ExportSearches(plan, ...) > 0`.

- [ ] **Step 1: Write the failing tests**, class `AuctionatorTest`. A mock installed per test:

```lua
mock.ah = { converted = {}, lists = {} }
Auctionator = { API = { v1 = {
  ConvertToSearchString = function(caller, t)
    mock.ah.converted[#mock.ah.converted + 1] = { caller = caller, s = t.searchString, exact = t.isExact, q = t.quantity }
    return '"' .. t.searchString .. '";' .. t.quantity
  end,
  CreateShoppingList = function(caller, name, list)
    mock.ah.lists[#mock.ah.lists + 1] = { caller = caller, name = name, list = list }
  end,
} } }
```

```python
def test_creates_list_with_left_to_buy(self):
    self.export_recipe(3932)   # bags: 2589 x2
    self.a.call(self.UI.exportPopup.auctionator, "Click")
    conv = lua_list(self.a.mock.ah.converted)
    self.assertNotIn("Item 2589", [c.s for c in conv])
    self.assertIn(("Item 2770", True, 6), [(c.s, c.exact, c.q) for c in conv])
    self.assertTrue(all(c.caller == "ForeverProfessional" for c in conv))
    lists = lua_list(self.a.mock.ah.lists)
    self.assertEqual([(l.name, len(l.list)) for l in lists], [("FP: Spell 3932", len(conv))])
    self.assertIn('Auctionator list "FP: Spell 3932" created.', [plain(s) for s in self.a.printed()])

def test_tracked_list_name(self):            # tracked export: list name "FP: Tracked"
def test_button_hidden_without_auctionator(self):   # Auctionator = nil: popup.auctionator not shown
def test_button_hidden_with_partial_api(self):      # CreateShoppingList = nil: not shown, no error
def test_disabled_with_nothing_to_buy(self):        # all items in bags: not IsEnabled()
def test_disabled_while_loading(self):              # async item pending: not IsEnabled(); enabled after it loads
def test_error_prints_failure(self):
    # CreateShoppingList raises error("bad"): printed has "Auctionator couldn't create the list.", popup still shown
def test_toc_optional_dep(self):                    # toc_metadata()["OptionalDeps"] == "Auctionator"
```

- [ ] **Step 2: Run** `mise exec -- python -m unittest tests.test_export -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** the TOC line, `UI.AuctionatorAPI`, `UI.CreateAuctionatorList`, the button, and
  the README / AGENTS.md text.
- [ ] **Step 4: Run** `mise exec -- python -m unittest discover tests`. Expected: all pass.
- [ ] **Step 5: Commit** `feat: create an Auctionator shopping list from a plan export (#22)`.

---

### Task 5: In-game check (the user)

Full client restart (the TOC changed), then report back:

- [ ] Export from a calculated recipe and from the Tracked panel; Ctrl+C, paste into Notepad or Discord:
  the whole text arrives. Into a notes addon too, if one is installed.
- [ ] `/fp export` with the window closed opens the popup.
- [ ] With the tracked panel open, its four tabs, Export and Reset choices fit at the 900×540 minimum.
- [ ] "Create Auctionator list" creates `FP: <recipe>` and `FP: Tracked`; at the auction house the list
  searches; exporting again replaces it.
- [ ] With Auctionator disabled: no button, no BugSack error.
- [ ] Record what was verified in AGENTS.md's client facts, commit `docs: record the plan export checked in
  game`.
