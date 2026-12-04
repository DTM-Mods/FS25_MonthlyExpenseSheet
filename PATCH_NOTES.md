<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/patch-notes.jpg" alt="Patch notes" width="100%">
</p>

# Patch notes

## 1.0.0.5

- Fix: leaving a savegame now also forgets the last money change, the running sale markers, which mod each script belongs to and the balance check timer, so a popup right after loading another savegame can't move money there.
- Fix: with FS25_ExcessAnimalsSold, loading a savegame again hooked that mod's animal sale once more each time. It is now hooked only once.
- Fix: a savegame folder with an empty name would have saved the records at the top of the drive (`/monthlyExpenseSheet.xml`). Nothing is saved then, as for a new game not saved yet.

## 1.0.0.4

- Fix: in multiplayer, amounts above $16.7 million showed a few dollars off on the players' sheets (they were sent as 32-bit floats). They now arrive exactly, cents included.
- Fix: after switching farms in multiplayer, the sheet kept showing the old farm's records until the server answered. It now shows the new farm's sheet as loading instead.
- Fix: a mod's own popup text could move an older money change of the same type into its category when no new money came with it. A popup now only counts for money recorded within the last second.

## 1.0.0.3

- Fix: pressing E (or the right arrow) in the current month before anything was recorded in it jumped back to the oldest month. It now goes to the newest month that has records.
- Fix: a saved entry whose category is missing from the savegame file now shows under Other instead of disappearing.
- Fix: animal names made of several words show with spaces (Water buffalo, not Water_buffalo).
- Offline tests (`tests/test_offline.py`, 29 tests), run by every build.

## 1.0.0.2

- Description in GIANTS' ModHub layout (category, price, upkeep or hotkeys at the top).

## 1.0.0.1

- Updated for the current game version: modDesc descVersion 116 (the game build of 2026-10-27; GIANTS TestRunner 0.9.24 accepts only 116).

## 1.0.0.0
- Meets the GIANTS ModHub checks (TestRunner): textures, icon and modDesc brought up to date.
- Errors are no longer hidden: they show in the log.

## 0.2.2.1

- The author now shows as **DTM Mods, PropaineX** in the mod list.

## 0.2.2.0
- Money from other mods shows its real name instead of a text key: Player Trading+ lines read "Player trade purchases" and the like, not `uwm_finance_expense`.
- A text key no mod knows shows as words ("Uwm depot expense") instead of the raw key.

## 0.2.1.0
- Vehicle sales show as one "Sold Vehicles" line.

## 0.2.0.0
- No more "Misc" lines: sales show what was sold ("Sold Wheat", "Sold Goats"), including production direct sales.
- Money from other mods shows that mod's name or its own popup text.
- Hourly income from generators, wind turbines, solar and towers is listed per building.

## 0.1.0.0
- First release: every money popup (the green and orange lines under your balance) is kept per month, so you can read back what you earned and spent after sleeping.
