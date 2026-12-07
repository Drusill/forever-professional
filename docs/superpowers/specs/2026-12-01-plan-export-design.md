# Plan export: text and Auctionator shopping list: design

Date: 2026-12-01. Issue: #22. Status: draft, waiting for approval.

## Intent

The plan panel shows what a recipe, or everything tracked, needs: a shopping list with have / need and the
craft steps. Today the only way to take that list anywhere is to copy it out by hand. A player wants to paste
it into chat or a notes addon, or turn it into an Auctionator shopping list and search the auction house for
exactly what's left to buy.

## Goals, non-goals, anti-goals

- Goals: one Export button on the plan panel, for a calculated recipe, a tracked recipe (it opens in the
  calculator) and all tracked recipes; a popup with the plan as plain text, selected, with a Ctrl+C hint;
  a "Create Auctionator list" button in that popup when Auctionator is loaded; `/fp export` for the tracked
  recipes; a frame-free text builder in `Model`.
- Non-goals: the Tree in the text; prices; exporting from other addons' lists; importing; a text format
  meant for machines (CSV, JSON); splitting the text into 255-character chat messages; the popup following
  bag changes after it's filled.
- Anti-goals: bundling or modifying Auctionator, or a hard dependency on it; touching the clipboard or files
  (not possible, and not tried); an export that shows "Item #1234" because a name hadn't loaded; colour or
  texture escape codes in the text (they paste as garbage); a Lua error when Auctionator is missing, older,
  or rejects a call.

## Findings that shaped this

- The panel draws a plan source (`UI/Calculator.lua:229-234`): `{ kind, title, tabs, Plan, Update, Message,
  render, Counts }`. The recipe source (`RecipeSource`, `:264`) builds a one-root plan from `calc.quantity`
  and `calc.unitKey`; the tracked source (`UI/Tracked.lua`, `source`) returns `ns.TrackedPlan()`.
- `ns.TrackedPlan()` (`Characters.lua:336`) is frame-free and cached: `/fp export` can export without the
  window. It returns nil when nothing is tracked. `ns.TrackedList()` gives each entry's quantity and unit,
  `ns.TrackedText(entry)` says "4 crafts" / "10 items".
- A plan (`Model.PlanMaterials`, `Model.lua:937`) holds `shopping = { {item, need, have, buy}... }` sorted by
  item ID, and `steps = { {item, spellID, line, crafts, known, root}... }` in craft order, roots last. An
  enchant step has `item = nil`: its label is the recipe name (`SetSubject`, `UI/Calculator.lua:140`).
- `UI.ItemText` adds an item to `pending` only the first time it's requested in the session
  (`UI/Widgets.lua:127`). An item already requested by the panel but still loading isn't pending again, so
  the export can't rely on `pending` to know a name is missing: it must check `C_Item.GetItemNameByID`.
- `ns.CrafterText(known)` returns `ns.CharLabel(alt)` for alts, which is class-coloured. The text needs the
  plain name: `ns.CharName(key)`.
- `UI.CreatePopup` is a menu panel (rows, `Fit`), not a dialog with an edit box. Blizzard's `StaticPopup`
  edit box is single-line. The popup is our own frame.
- The panel's top rows: back, icon, title, who (row 1); quantity row (recipe source only, ends with Track);
  tabs on the left and Reset choices on the right (row 3, `y = -68`). Row 3 exists for both sources.
- Auctionator 357 (Interface 16001): `Auctionator.API.v1.ConvertToSearchString(callerID, { searchString,
  isExact, quantity })` and `CreateShoppingList(callerID, name, searchStrings)` in
  `Source/API/v1/ShoppingLists.lua`. `CreateShoppingList` replaces a list with the same name and starts
  searching if the auction house is open. It searches by name, so localized names work. The API validates
  its arguments and raises errors on bad input.
- The mock has `mock.asyncItems` / `flush()` for items that load later, `C_Timer.After` into
  `mock.timers`, and `UISpecialFrames`.

## Decisions (made with the user)

1. **Text content: the shopping list with have / need, then the steps. No tree.**
2. **Auctionator list per plan:** `FP: <recipe name>` for a recipe, `FP: Tracked` for the tracked recipes.
   Exporting the same plan again replaces its list.
3. **Auctionator quantity: what's left to buy** (`buy`). Items with nothing left to buy are left out; with
   nothing to buy at all the button is disabled.
4. **Both a button and `/fp export`.** The command exports the tracked recipes.
5. **The Auctionator button lives in the export popup,** not the panel header. The panel gets one new
   button, Export; `/fp export` opens the same popup, so a macro also reaches the Auctionator list.

## Approaches

- **A. Export popup holds the text and the Auctionator button (chosen).** One new header button; the panel
  and the command offer the same things. An Auctionator list takes two clicks.
- B. Export and Auctionator buttons both in the panel header. One click to a list, but the header rows are
  full (the quantity row already squeezes the summary), and `/fp export` would need its own Auctionator
  form (`/fp export ah`).
- Rejected: building the text from the panel's drawn rows (`calc.rendered`). It ties the export to the UI
  and doesn't exist for `/fp export`.

## Design

### Model: `M.ExportText(plan, header, names)`

Frame-free, in `Model.lua`. Returns the text as one string with `\n` line breaks.

- `header`: a list of plain lines prepared by the caller (below).
- `names`: `{ item = fn(itemID) -> name, recipe = fn(spellID) -> name, crafter = fn(known) -> text,
  profession = fn(line) -> name }`. Tests pass plain functions; the UI passes the live ones: item names
  from `C_Item.GetItemNameByID` (no quality colour), `M.RecipeDisplayName`, `ns.Data.Professions[line].name`,
  and `ns.CrafterText` with a plain alt name (`ns.CharName` instead of the class-coloured `ns.CharLabel`;
  an optional `plain` argument to `ns.CrafterText` is the builder's call).
- Layout (strings from `Locale.lua`):

```
Copper Bar: 6 crafts

Shopping
Copper Ore: buy 10 (have 2 / need 12)
Weak Flux: have 4 / need 4

Steps
1. Copper Bar x6 (Mining, You)
```

  The header lines, a blank line, `Shopping` and one line per `plan.shopping` entry (`buy N (have H /
  need N)` when `buy > 0`, otherwise `have H / need N`), a blank line, `Steps` and one line per
  `plan.steps` entry (`i. <item or recipe name> xN (<profession>, <crafter>)`). An empty shopping list
  writes `You have everything for this.` (`L.CALC_HAVE_ALL`) under `Shopping`.
- Plain text only: no `|c` / `|T` escapes.

`M.ExportSearches(plan, names)` returns `{ {name, quantity}... }` for every shopping entry with `buy > 0`,
in shopping order: the input for Auctionator, kept frame-free so tests check it without the API.

### Headers

- Recipe: `<recipe name>: <quantity>`, the quantity as `ns.TrackedText` writes it ("1 craft", "6 crafts",
  "10 items") from the calculator's quantity and unit.
- Tracked: `Tracked recipes`, then one line per tracked recipe, `- <recipe name>: <quantity>`, in list order.

### Export module: `UI/Export.lua`

New file, listed in the TOC after `UI/Tracked.lua`.

- `UI.ExportPlan(plan, header, listName)`: opens the popup for a plan. The caller gives the header lines and
  the Auctionator list name.
- Each plan source gains `Export = fn(plan) -> header, listName`. The recipe source and the tracked source
  implement it; the panel's Export button calls `UI.ExportPlan(plan, source.Export(plan))` with the plan
  last drawn. The button is disabled when the panel shows no plan or a message instead of one (no reagents,
  nothing tracked).
- `/fp export` (in `Core.lua`'s slash handler): `ns.TrackedPlan()`; nil prints `L.EXPORT_NOTHING`
  ("Nothing is tracked."), otherwise opens the popup with the tracked header and `FP: Tracked`. `L.HELP`
  mentions it.

### Waiting for item names

- Before building the text, collect every item ID in `plan.shopping` and `plan.steps`. Those whose
  `C_Item.GetItemNameByID` is nil get `Item:CreateFromItemID(id):ContinueOnItemLoad(cb)`, called directly
  (not through `UI.LoadItems`, whose `requested` set skips items already asked for).
- While any are missing, the popup shows `L.EXPORT_LOADING` ("Loading item names…") and both buttons are
  disabled. Each callback re-checks; when none are missing, the text is built and shown. Callbacks that
  fire synchronously are handled (all cached means the text is shown at once).
- A newer export (another click, or `/fp export`) supersedes a pending one: old callbacks check a
  generation counter and do nothing.
- Fallback: after 5 seconds (`C_Timer.After`), build the text anyway with `Item #<id>` for names still
  missing, so an invalid item ID can't leave the popup loading forever.

### Popup

- Its own frame on `UIParent` (so it works with the window closed), `DIALOG` strata, `UI.Panel` look,
  about 420×320, centred, movable by its title, closed by its close button or Escape
  (`UISpecialFrames`).
- Title `L.EXPORT_TITLE` ("Export"), a scrolling multi-line `EditBox` with the text, the hint
  `L.EXPORT_HINT` ("Ctrl+C copies the text, to share or keep the plan."; with Auctionator loaded `L.EXPORT_HINT_AUCTIONATOR` adds "To shop, create an Auctionator list.", changed after the in-game check), and, when Auctionator is available, the
  `L.EXPORT_AUCTIONATOR` ("Create Auctionator list") button.
- On show: focus the edit box and select all its text. Edits are undone (`OnTextChanged` with
  `userInput` restores the text), so the text stays what was exported. A click in the box selects all
  again.
- The popup shows a snapshot: it doesn't follow bag changes. Exporting again refreshes it.

### Auctionator

- `## OptionalDeps: Auctionator` in the TOC, so Auctionator loads first when present.
- Available when `Auctionator`, `Auctionator.API`, `Auctionator.API.v1`, and both `ConvertToSearchString`
  and `CreateShoppingList` exist. Otherwise the button is hidden.
- Click: for each `M.ExportSearches` entry, `ConvertToSearchString("ForeverProfessional", { searchString
  = name, isExact = true, quantity = quantity })`, then `CreateShoppingList("ForeverProfessional",
  listName, searchStrings)`, all in one `pcall`. Success prints `L.EXPORT_LIST_DONE` ("Auctionator list
  \"%s\" created."); an error prints `L.EXPORT_LIST_FAILED` ("Auctionator couldn't create the list.")
  and doesn't break the popup.
- Disabled with nothing to buy, or while names are loading.
- List names: `L.EXPORT_LIST_RECIPE` = `"FP: %s"` with the recipe name, `L.EXPORT_LIST_TRACKED` =
  `"FP: Tracked"`.

### Tests

- `test_model.py` (or a new `test_export.py`): `ExportText` for a one-root plan and a two-root plan with
  given names: header, shopping lines with and without `buy`, the empty shopping line, step numbering, an
  enchant step named by its recipe, no `|` escapes. `ExportSearches` skips `buy = 0`.
- UI tests through the harness: the Export button opens the popup with the text for the recipe source and
  the tracked source; disabled with no plan; `/fp export` with and without tracked recipes; an async item
  keeps the popup loading and the buttons disabled until `flush()`, then shows its real name; the
  5-second fallback through `mock.timers`; a superseded export ignores late callbacks.
- Auctionator through a mock `Auctionator.API.v1` table recording calls: names, `isExact = true`,
  quantities left to buy, list name per source, one list call; the button hidden without the mock table;
  a mock that raises an error prints the failure message.

### Docs

`AGENTS.md` (layout row for `UI/Export.lua`, the Auctionator optional dependency) and `README.md` (the
feature and `/fp export`) describe it. `CHANGELOG.md` waits for the release.

## Left to the builder

- Exact sizes and anchors of the Export button and the popup. The plan puts Export at the tab row's right
  edge and Reset choices to its left, since Reset is hidden while no choice is saved. Check that
  the tracked source's four tabs, Export and Reset fit at the 900×540 minimum.
- Whether `ExportText` tests go in `test_model.py` or a new file.
- Mock additions: an `EditBox` with `SetMultiLine`, `HighlightText`, `SetFocus` if missing.

## Checked in game (done when)

- Text from a recipe plan and the tracked plan copied with Ctrl+C and pasted complete outside the game
  (Notepad or Discord), and into a notes addon if one is installed. Chat isn't a target: it takes one line
  of at most 255 characters.
- An Auctionator list created from both, then searched at the auction house; exporting again replaces it.
- Without Auctionator loaded, no button and no error.
