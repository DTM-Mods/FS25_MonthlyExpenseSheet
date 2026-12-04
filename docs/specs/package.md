# The mod package (MOD)
What `modDesc.xml` declares: the mod's name and author, its scripts, its one key binding and the texts the scripts
use. The mod loads with the game parts it hooks into, and also without the optional ones.

## modDesc.xml
- **MOD-010** The mod is "Monthly Expense Sheet Pro Edition" by "DTM Mods, PropaineX", supports multiplayer, has the
  icon `icon_MonthlyExpenseSheet.dds` and a description in English and German.
- **MOD-011** The scripts load in this order: `scripts/MonthlyExpenseSheet.lua`, `scripts/MonthlyExpenseSheetEvents.lua`,
  `scripts/MonthlyExpenseSheetDisplay.lua`. They register one mod event listener (with loadMap, deleteMap, update,
  draw and mouseEvent) and the two multiplayer events.
- **MOD-012** There is one action, `MES_TOGGLE_SHEET`, named "Open / close Monthly Expense Sheet" in the controls, with
  the default Left Alt + M on the keyboard and no default on a controller.
- **MOD-013** Every text the scripts use is in modDesc.xml's l10n with an English text, and every action has its
  `input_` text and a binding.

## Loading
- **MOD-020** The mod loads and works without a Lua error when optional game parts are missing: the animal sell
  event, the mod manager, the HUD, the animal system, the mission info, the game's money and month formats and other
  mods' texts.
- **MOD-021** FS25_ExcessAnimalsSold's event is hooked when the map loads, if that mod is active by then.
- **MOD-022** Loading a map again doesn't hook FS25_ExcessAnimalsSold's event a second time: its `run` stays the
  same function, and a sale runs that mod's code once.
