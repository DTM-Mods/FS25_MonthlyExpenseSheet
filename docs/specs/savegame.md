# Savegame (SAVE)
The server saves the records of every farm with the savegame, in `monthlyExpenseSheet.xml` in the savegame folder,
and reads them back when the savegame loads. Clients never read or write the file.

## Saving
- **SAVE-010** When the game saves the savegame on the server, the records of every farm are written to
  `monthlyExpenseSheet.xml` in the savegame folder; the game's own save still runs.
- **SAVE-011** The file has, per farm, its id; per month, the year and period; per category, its statistic, title,
  side (`isIncome`), total amount and count; per charge, its category key, day, hour, minute, amount and count
  (`monthlyExpenseSheet.farm(i)#id`, `.month(i)#year/#period`, `.type(i)#statistic/#title/#isIncome/#amount/#count`,
  `.entry(i)#type/#day/#hour/#minute/#amount/#count`).
- **SAVE-012** Without a savegame folder (a new game not saved yet) nothing is written; a client never writes the
  file.
- **SAVE-013** A savegame folder with an empty name counts as no folder: nothing is written (not
  `/monthlyExpenseSheet.xml` at the top of the drive) and nothing is read.

## Loading
- **SAVE-020** When the map loads on the server, the records are read from that file and are the same as when they
  were saved, titles with special characters included; the log says "Loaded records from <file>".
- **SAVE-021** A savegame without the file starts with no records; a client never reads the file.
- **SAVE-022** A missing value loads as its default: farm 1; year 1, period 1; statistic "other", no title, expense,
  amount 0, count 0; a charge without its category key is "other" money with no title on the side of its amount's
  sign (it shows under Other when the month has that category), day 1 at 00:00, amount 0, count 1.
- **SAVE-023** After loading, money in the same hour still merges into the loaded charges.
- **SAVE-024** A file that can't be written or read is reported in the log ("[MonthlyExpenseSheet] Could not write
  <file>" / "Could not read <file>"), and the records in memory stay empty after a failed read.
