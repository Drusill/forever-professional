<p align="center"><img src="docs/logo/logo-400.png" alt="ForeverProfessional logo" width="128"></p>

<h1 align="center">ForeverProfessional</h1>

<p align="center"><b>Every profession recipe in World of Warcraft: Forever in one window: which ones your characters already know, and exactly where to get the rest.</b></p>

Blizzard's profession window only lists the recipes you have learned. ForeverProfessional ships a full catalog of over 2,100 recipes, including the 900+ added in Forever, with the trainer, vendor, quest, drop or chest that teaches each one.

## Features

- **Every profession.** Browse all recipes by category, in their difficulty colour for your skill. Filter by All, Learned or Missing, or search by name.
- **Filters.** Narrow the list to recipes that still give you skill, recipes you can learn now, recipes from a trainer, vendor, drop, quest or other source, or recipes new in Forever. Your choices are remembered.
- **Where to get it.** Each recipe you don't know leads with its sources:
  - trainers, with the training cost and, where known, the trainers your faction can use, each with its zone (a trainer inside a dungeon gives the dungeon, and its waypoint goes to the entrance)
  - vendors, with any reputation or Merchant's Favor requirement
  - quests, with their level
  - drops, with the drop rate when it is known
  - chests and other objects
- **Waypoints.** One click puts a map pin on the NPC or object, when its location is known.
- **Materials calculator.** Enter how many of a recipe you want and get its reagent tree on one page: for every reagent, how many you need, how many are in your bags and bank, and whether to craft it (and who can), buy it, or nothing because you have them. Reagents you or an alt can craft are crafted; switch any of them to buy. Everything left to buy is listed at the bottom.
- **Tracked recipes.** Track several recipes, each with a quantity, and get the same tree for all of them, with one shopping list, shared by all your characters. Item tooltips say which tracked recipe needs the item and how many, and each craft counts its recipe down.
- **Export.** Copy a plan's shopping list and steps as text, or turn what's left to buy into an Auctionator shopping list.
- **"Used in" tooltips.** Hover a material (cloth, herbs, ore, a crafted part) to see which professions of your characters use it, how many recipes and how many of those you already know. Hold Shift to list the recipes.
- **Options.** Turn each tooltip addition, the minimap button and the data harvest (below) on or off, and forget your craft / buy choices.
- **All your characters.** Every character you log in with is remembered. Switch character to see its professions, skill and recipes.
- **Recipe tooltips.** Hover a recipe item at a vendor, in the Auction House or in a chat link to see which of your characters know it, which can learn it now and which need more skill.
- **Your language.** Item and recipe names are read live from the game, so they match your client. NPC, quest and object names are translated for German, Spanish, French, Korean, Portuguese, Russian and Chinese clients.

## Install

- **CurseForge app:** find ForeverProfessional under World of Warcraft, Forever, and click Install.
- **By hand:** download the zip from CurseForge or this repository's Releases page, and extract the `ForeverProfessional` folder into `World of Warcraft\_forever_\Interface\AddOns`. If the game is running, restart it fully: `/reload` doesn't pick up new addons.

## How to use

- Type `/fp` to open or close the window, or `/fp <profession>` to jump to one (for example `/fp tailor`).
- Or click the minimap button (drag it around the edge to move it; `/fp minimap` hides it), or the ForeverProfessional entry in the addon compartment.
- Open the options with `/fp options`, the gear in the window header, or a right-click on the minimap button or the compartment entry.
- Click **Calculate** on a recipe to plan materials. Type a quantity (on recipes that make several, choose Crafts or Items). Each reagent shows Need, Bags, Bank and Plan (Craft N, Buy N or a check when you have them); click the arrows to fold a branch, or use expand all / collapse all. Reagents you already have start folded. When the pane is narrow, Bags and Bank merge into Have (hover it for the split) and the crafter moves into the Plan tooltip.
- **Craft | Buy** on a reagent shows what the plan does with it; click the other side to change it. A gold `*` marks a choice you've made: it applies to every plan, and a right-click goes back to the default. **Options → Plans → Forget all craft / buy choices** clears them all (click twice).
- The chevron at the top right of the recipe list hides it, to give the calculator the window's width; the one left on the strip brings it back.
- Click **Track** on a recipe (or in the calculator, to track the quantity shown there). **Tracked** in the window header opens your tracked recipes, each with its reagent tree under it: change quantities or untrack them on their rows, and see what to buy for all of them at the bottom. Hover a reagent's Need to see how many each recipe takes. Crafting a tracked recipe counts it down; it leaves the list when you've made them all.
- Click **Export** in the calculator or the tracked recipes (or type `/fp export` for your tracked recipes) to get the shopping list and the steps as text, selected: press Ctrl+C and paste it wherever you like. With [Auctionator](https://www.curseforge.com/wow/addons/auctionator) installed, **Create Auctionator list** turns what's left to buy into a shopping list named `FP: <recipe>` or `FP: Tracked`; exporting again replaces it.
- Click **Filters** next to All / Learned / Missing to pick filters. Options in the same group (Status, Source) add up; different groups narrow each other down. **Clear filters** turns them all off. Skill-ups and Learnable now need the shown character to have the profession.
- `/fp chars` lists the characters it remembers; `/fp forget <number or name>` removes one you no longer play.
- The "Used in" lines appear a few seconds after login, once the addon has read every recipe's reagents. `/fp debug` shows how far it got and what it cost, then what the data harvest recorded and what it cost; `/fp debug gc` collects the garbage first, to show the memory the addon keeps.
- Drag the bottom-right corner to resize the window. Its size and position are remembered.

## About the data

Recipe sources come from these open projects:

- [WhatsTraining](https://github.com/fusionpit/WhatsTraining) (MIT licence): the recipe list, trainer costs, vendors and requirements
- [ForeverDB](https://github.com/foreverfraddons/forever-db) (GPL-3.0, with Drop Tables loot counts under CC BY-SA 4.0): drops, vendors, quests, NPC names, map positions and translations
- [AllTheThings](https://github.com/ATTWoWAddon/AllTheThings) (MIT licence): skill levels and categories from the Forever game files

Forever is new, so about 100 recipes don't have a known source yet, and most new drops have no known drop rate. Trainers are known for only some trainer recipes, so far all seen by Horde characters: a recipe with none shows only the trainer and its cost, and one with a single known trainer may add that other trainers could teach it too. The data improves with each update.

**Help fill the gaps.** While you play, the addon quietly notes recipe sources its data doesn't have yet: a vendor selling a recipe, a creature that dropped one, the recipes a trainer lists. It shows nothing and sends nothing; the notes stay in your SavedVariables file. If you'd like to contribute them, send `World of Warcraft\_forever_\WTF\Account\<your account>\SavedVariables\ForeverProfessional.lua` through an issue or the CurseForge page (the file also holds your characters' names and professions). To stop it, untick **Data → Record recipe sources the addon lacks** in the options.

## Feedback

Found a bug, or know where a missing recipe comes from? Open an issue here or leave a comment on the CurseForge page.

## Development

The addon is in `ForeverProfessional/`, its tests in `tests/`, and the offline pipeline that builds the recipe data in `tools/` (see [tools/README.md](tools/README.md)). [AGENTS.md](AGENTS.md) has the commands, the conventions and the release process.

## License

GNU General Public License v3.0 or later (see [LICENSE](LICENSE)). Third-party data notices ship with the addon in [NOTICES.txt](ForeverProfessional/NOTICES.txt).
