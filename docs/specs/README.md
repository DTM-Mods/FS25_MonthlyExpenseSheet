# Specs

What Monthly Expense Sheet must do, as numbered requirements. The offline tests in `tests/` name the IDs they check;
`spec_coverage.py` lists the requirements no test covers (DTM-Mods/.github, `ci/README.md`, section "Specs"). Run
the tests with `python tests/test_offline.py` and the check with `python ../.github/ci/spec_coverage.py --strict`
from the mod's folder; the CI build runs both (`spec-check: strict` in `.github/workflows/build.yml`).

New work starts here: change the spec first, then the code and the tests. A requirement that is dropped is
struck through and stays (`~~**REC-012**~~ Retired in 1.2.0.0, replaced by REC-031.`); its number is never used again.

| File | Area | IDs |
|------|------|-----|
| [records.md](records.md) | Recording: which money changes are kept, when, how charges merge, limits, untracked balance changes | `REC-` |
| [categories.md](categories.md) | Categories: which category a money change goes into and the name it shows | `CAT-` |
| [savegame.md](savegame.md) | Saving the records with the savegame and loading them | `SAVE-` |
| [multiplayer.md](multiplayer.md) | Multiplayer: the server keeps the records, clients ask for their farm's | `MP-` |
| [sheet.md](sheet.md) | The sheet: opening and closing, what it shows, keys and mouse | `SHEET-` |
| [package.md](package.md) | modDesc.xml: title, scripts, the key binding, texts | `MOD-` |

Tags at the end of a requirement: `[manual]` only checkable in the game (no test needed), `[todo]` planned, not built.

Written in American English, like everything the player reads (color, center, plow; cover crop, not `catch crop`):
the spec check reports British spellings and terms.
