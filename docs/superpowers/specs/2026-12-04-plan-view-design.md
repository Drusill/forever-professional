# Plan view: one tree with have columns, and alts' stock from Syndicator: design

Date: 2026-12-04. Issues: #24 (plan view), #25 (alts from Syndicator). Status: approved 2026-12-05.

## Intent

The plan panel (the materials calculator and the tracked recipes) splits one plan across tabs: Recipes,
Shopping, Steps and Tree. In game this is confusing:

- What you already have is only visible in Shopping, and Shopping lists only bought and raw items. A crafted
  intermediate covered by the bank (Solid Grinding Stone, seen 2026-12-03) shows up nowhere except the Tree,
  and the Tree doesn't show inventory, so it looks like the item went missing.
- The craft / buy button is labelled with the action ("Buy" on an item being crafted), so it reads as the
  item's state.
- "Reset choices" wipes every saved craft / buy choice in every plan, from a button that sits in one panel.
- Steps is hard to read on its own.

The player wants one page: each recipe with its reagent tree under it, collapsible at every node, showing
need and what's in bags, bank and on alts, with a craft / buy decision that's obvious. Alts' stock
(Syndicator, Baganator's storage layer) tells them what's worth mailing instead of buying.

## Goals, non-goals, anti-goals

- Goals:
  - One plan view, used by both sources (calculator: one root; tracked: every tracked recipe as a root),
    replacing the Shopping, Steps, Tree and Recipes tabs.
  - Every node collapsible / expandable; expand all / collapse all.
  - Columns per row: Need, Bags, Bank, Alts, Plan (what happens to the item: covered, craft N, buy N).
  - A Craft | Buy switch that shows the current state; a marker on items whose choice the player saved;
    right-click on the switch returns that item to the default.
  - A "To buy" strip at the bottom with the plan-wide totals, next to Export.
  - A button that collapses the recipe list so the right pane gets its width.
  - Alts' counts from Syndicator when it's loaded (optional dependency).
- Non-goals: a separate Steps view (the tree and its crafter column replace it; the export text keeps its
  steps); subtracting alts' stock from what to buy; prices; reading Baganator directly; our own record of
  alts' bags; guild banks counted in the Alts number; undo history for choices.
- Anti-goals: one click silently changing choices in other plans; a Lua error when Syndicator is missing,
  older, not ready, or returns nothing; bundling or modifying Syndicator; the panel moving or collapsing on
  its own when the player didn't ask; losing anything the Recipes tab does today (open recipe, quantity,
  Crafts | Items, crafter, untrack).

## Findings that shaped this

- The plan model needs no new decisions. `Model.PlanMaterials` (`Model.lua:937`) already gives per item
  `kind` (craft / buy / raw), `need`, `have`, `net`, `crafts`, `buy`, `known`, `switchable`, `cycle`, `mode`,
  plus `shopping`, `steps` and `tree`. `Model.PlanTree` gives per-branch counts before inventory, capped at
  `PLAN_TREE_MAX` nodes. `Model.PlanShares` gives each root's own share of an item.
- `have` is one number from `ns.PlanContext().have` = `C_Item.GetItemCount(id, true)` (bags + bank,
  `Characters.lua:193`). Bags alone is `C_Item.GetItemCount(id)`; bank = the difference.
- Craft / buy choices are account-wide per item (`ns.db.craftModes`); `ns.ResetCraftModes` wipes them all;
  the panel's Reset button calls it (`UI/Calculator.lua:525`).
- The panel draws a source `{ kind, title, tabs, Plan, Update, Message, render, Counts, Export }`
  (`UI/Calculator.lua`); the tracked source adds the Recipes tab (`UI/Tracked.lua`). Export (#22) reads
  `plan.shopping` and `plan.steps` and stays as it is.
- The list's width comes from one function, `UI.ListWidth` (`UI/Window.lua:791`, 44% of the width, clamped
  380–520); the detail pane, and the panel over it, take the rest. At the 900 px minimum the right pane is
  about 400 px; with the list collapsed it's about 800.
- **Syndicator** (version 294, Interface 16001, installed): `Syndicator.API.GetInventoryInfoByItemID(itemID,
  sameConnectedRealm, sameFaction)` returns `{ characters = { {character, realmNormalized, className, bags,
  bank, mail, equipped, void, auctions}... }, guilds = { {guild, realmNormalized, bank}... } }`.
  `Syndicator.API.GetCurrentCharacter()` is the logged-in character's full name; `Syndicator.API.IsReady()`;
  `Syndicator.CallbackRegistry` fires `BagCacheUpdate`, `MailCacheUpdate`, `Ready`. On Forever it keys
  characters as `"<Name> <Surname>-<ruleset>"` (`"Dru Silla-PvP"`; `UnitName("player")` returns the surname
  as a second value), and "connected realms" is the regional ruleset, so `sameConnectedRealm = true` works.
- So the Alts column needs no mapping to our GUID-keyed characters: sum every character Syndicator returns
  except the current one (`character .. "-" .. realmNormalized == GetCurrentCharacter()`), and show
  Syndicator's names in the tooltip.

## Approaches

1. **One plan view for both panels (picked).** A single renderer draws the tree with columns; the
   calculator is the same view with one root plus its quantity row. The four tabs go away. One interface
   to learn, less code, and choices that are shared look the same everywhere. Bigger change: the
   calculator changes too.
2. **Only the tracked panel changes; the calculator keeps its tabs.** Smaller, but the same plan and the
   same shared choices would look different in two places, which is the confusion this removes.
3. **The new view as a fifth tab.** Dropped: it adds a tab to a panel whose problem is tabs.

The user picked 1.

## Decisions (made with the user)

1. One page per plan: roots with their reagent tree, every node collapsible.
2. Columns **Need | Bags | Bank | Alts | Plan**. Buy and craft are not two columns: an item is one or the
   other, so it's one decision (the switch) and one number (Plan).
3. **Bags + Bank count as yours** and lower what's crafted or bought (today's rule, now visible).
4. **Alts are shown, not subtracted.** Hovering the Alts cell lists who holds how many. Once mailed and
   picked up, the items count as Bags and the plan follows.
5. **Need is plan-wide**, after what's in hand for the parents (option A; the other was each branch's count
   before inventory).
6. The switch shows the **state**. Items with a saved choice get a marker; **right-click restores the
   default** for that item. **No Reset button in the panel**; no undo history.
7. A **button to collapse the recipe list**, saved, toggled only by the player.
8. Approach 1: the calculator uses the same view.
9. **Compact mode when the pane is narrow** (option A; the other was two-line rows at every width).

## Design

### Panel layout

```
[<] [icon] Tracked recipes / Heavy Mithril Axe                      who
Quantity [2] Crafts|Items  makes ...                         [Track]     (calculator only)
[Expand all|Collapse all]         Need  Bags  Bank  Alts  Plan
------------------------------------------------------------------------
▼ Heavy Mithril Axe        [2] Crafts|Items      You           ✕      (tracked root row)
   ▼ Mithril Bar             56    52     –     –    Craft 4  ● [Craft|Buy]
       Mithril Ore            8     –     –    12    Buy 8
     Citrine                  4     2     –     2    Buy 2
   ▶ Solid Grinding Stone     4     –     4     –    ✓          [Craft|Buy]
       Solid Stone            0     –     –     6    ✓
------------------------------------------------------------------------
To buy (2): Mithril Ore ×8 · Citrine ×2                          [Export]
```

- The tab row becomes the column header row: expand / collapse all on the left, column headings aligned
  with the row columns. The quantity row stays as it is for the calculator.
- Footer, outside the scroll area: "To buy (n): item ×count · ..." from `plan.shopping` entries with
  `buy > 0`, in its order, and the Export button. When it doesn't fit: truncate with "+N more" and list them
  all in a tooltip. With nothing to buy: "You have everything for this." (`L.CALC_HAVE_ALL`).
- The `Message` cases stay (nothing tracked, no reagents).

### Rows

- **Root rows.** Tracked: recipe icon and name (click opens the recipe, as the Recipes tab does), quantity
  box, Crafts | Items for multi-output recipes, crafter, untrack. Calculator: icon, name and crafter only (the
  quantity row above holds the rest). Root rows have no number columns.
- **Reagent rows**, indented by depth: expand arrow (only when the item is crafted and has children), icon,
  name, then the columns:
  - **Need**: the item's plan-wide need after what's already in hand for its parents (`plan.items[id].need`,
    which `PlanMaterials` already computes from the parents' `crafts`). Every number column is item-wide,
    so Need − Bags − Bank = what's left, and Plan says what happens to it. An item used under more than
    one root shows the same numbers on each of its rows; its row tooltip lists each root's share
    (`Model.PlanShares`). The branch counts from `PlanTree` are no longer shown.
  - **Bags / Bank / Alts**: the item's counts, the same on every row of that item. "–" for 0.
  - **Plan**, item-wide (from `plan.items`): "✓" (green) when inventory covers the plan's need; "Craft N" /
    "Buy N" otherwise (`crafts` / `buy`); raw items show "Buy N" or "✓"; plus the crafter for crafted items
    (today's `CrafterLabel`).
  - The **Craft | Buy switch** on switchable, non-cycle items: a two-segment control with the current kind
    selected. Click picks a side and saves it (`ns.SetCraftMode`). A marker ("●", builder's choice of glyph)
    shows when `craftModes[item]` is set. Right-click clears it (`ns.SetCraftMode(item, nil)`). Tooltip:
    "Click to choose. Right-click: back to the default (Craft)." with the default it would return to.
  - Cycle notes stay ("needs itself", `L.CALC_CYCLE`).
- **Compact mode.** When the content width is below a threshold (builder's value, set so names get at least
  about 110 px at depth 0; at the 900 px minimum with the list open the content is about 364 px, which is
  compact), Bags and Bank merge into one **Have** column (bags + bank; the split in its tooltip) and the
  crafter leaves the Plan cell for the Plan cell's tooltip. Wider (list collapsed or a wider window): every
  column. The header row follows the same mode. The mode is recomputed on every layout, so resizing or
  collapsing the list switches it at once.
- Hover on the name: the item tooltip (as today's slots). Hover on Alts: one line per character, "Dru Silla
  4 (bags 3, bank 1)", class-coloured, then guild banks, if any, marked as not counted.

### Expand and collapse

- State is per node path (root index + item IDs down the branch), kept for the session in the panel,
  not saved.
- Default: everything expanded, except crafted items that need no crafts (inventory covers them): their
  reagents aren't needed, so they start collapsed. (My call.)
- The default applies once, when a node path first appears while the panel is open. After that only the
  player's clicks change it: a bag update or a craft never collapses or expands a row. The session state
  stores the state of each path seen. (My call, after the builder check.)
- Expand all / collapse all act on the current plan. A collapsed root hides its whole tree.
- The `PLAN_TREE_MAX` cap and its "more" row stay.

### Craft / buy choices

- Choices stay account-wide per item: the same item shows the same choice in every plan, which is now
  visible.
- The panel's "Reset choices" button is removed. The options window gets "Forget all craft / buy choices"
  (calls `ns.ResetCraftModes`) behind a confirmation. (Proposed to the user as optional; included as the
  builder's call.)

### Collapsing the recipe list

- A chevron button collapses the list panel to a narrow strip (about 24 px) that holds only the expand
  chevron; the rail stays. `UI.ListWidth` returns the strip's width while collapsed, so `UI.Layout` gives
  the rest to the detail pane and the plan panel.
- Saved account-wide (`ns.db.listCollapsed`, default false). Toggled only by the player; selecting a recipe
  elsewhere (Tracked rows, tooltips) doesn't expand it. The detail pane works without the list.
- Button placement and art: builder's call, in the style of the existing toolbar buttons.

### Alts from Syndicator

- `## OptionalDeps: Auctionator, Syndicator` in the TOC.
- A small adapter, e.g. `ns.AltStock(itemID)` in `Characters.lua` (or a new file, builder's call), returns
  `total, entries` (entries: `{ name, className, bags, bank, mail }` per other character with any, plus
  the current character's mail only, as "You (mailbox)"; guild banks separate). Own mail counts in the
  Alts number so items mailed from an alt don't vanish from the view until picked up. (My call, after the
  builder check.) It only runs when `Syndicator`, `Syndicator.API.GetInventoryInfoByItemID`,
  `GetCurrentCharacter` and `IsReady()` are all present and true, inside `pcall`; otherwise it returns 0 and
  the **Alts column is hidden**.
- Arguments: `sameConnectedRealm = true`, `sameFaction = true` (mail doesn't cross factions). Counted:
  bags + bank + mail of other characters, and the current character's mail; not equipped, void, auctions,
  guild banks.
- The plan context gets `bags(itemID)`, `bank(itemID)` and `alts(itemID)`; `PlanMaterials` copies them to
  each item node (`bags`, `bank`, `alts`) without changing `have` = bags + bank or any decision.
- Refresh: the panel already redraws on `BAG_UPDATE_DELAYED`; also redraw on Syndicator's `Ready`,
  `BagCacheUpdate` and `MailCacheUpdate` while the panel is shown (registered through
  `Syndicator.CallbackRegistry:RegisterCallback`, in `pcall`).

### What stays

- `Model.PlanMaterials` decisions, `plan.shopping`, `plan.steps`, `Model.PlanShares`, the tracked plan cache,
  the craft countdown, "Needed for" tooltips, and Export (#22: text and Auctionator list) are unchanged.
- The Track button and quantity row of the calculator.

### Tests

- Model: node `bags` / `bank` / `alts` from the context; decisions unchanged when they're given.
- The adapter: no Syndicator, not ready, API error, current character excluded, guild banks not counted,
  faction / realm arguments passed. Add a Syndicator stub to `tests/wow_mock.lua` (or per test).
- UI, through `calc.rendered` (rewritten for the new rows): root rows for both sources; columns; Plan text;
  switch state and marker; right-click restore; expand / collapse and its defaults; the "To buy" strip and
  its overflow; Alts column hidden without Syndicator; list collapse changes `UI.ListWidth` and is saved.
  Compact mode at the minimum width (Have column, crafter in the tooltip) and full columns when wider.
- Remove tests for the four tabs and the panel's Reset button; keep Export's.

## Issues and order

- Two issues, in this order: **#24, the plan view** (one tree with Need / Bags / Bank columns, the switch,
  the To buy strip, list collapse, Reset moved to Options); **#25, alts' stock from Syndicator** (the Alts
  column, which #24 leaves room for). #25 depends on #24.
- #24 builds on #22's Export button and popup, already merged into `develop` (PR #23).

## Left to the builder

- Glyphs, colours, column widths and the exact strip and chevron art, within the existing panel style.
- How the root-row widgets are pooled (reuse `UI/Tracked.lua`'s row or move it into the shared renderer).
- Where the adapter lives and how its results are cached per redraw (one Syndicator call per item per
  redraw is fine; don't call it per row for repeated items).
- Locale strings for every new label.
