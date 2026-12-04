# Recording (REC)
The server records every money change of every farm that goes through the game's `addMoney` (the changes that pop
up under the balance in the top right corner), with the in-game date and time, sorted by in-game month. A balance
check once a second catches money that changes without going through `addMoney`.

## What is recorded
- **REC-010** On the server, every call of the game's `FSBaseMission.addMoney` is recorded for the farm it pays or
  charges; the game's own `addMoney` still runs with all of its arguments and its result is returned unchanged.
- **REC-011** A positive amount is income, a negative amount an expense.
- **REC-012** Nothing is recorded for an amount under 0.005 either way, a missing amount, a missing farm or the
  spectator farm (farm 0); the game's `addMoney` still runs every time.
- **REC-013** A multiplayer client records nothing: only the server keeps records (see MP).
- **REC-014** Every farm has its own records.

## Months and time
- **REC-020** A money change goes into the month of the in-game date: its year and period (1 to 12); period 12 is
  followed by period 1 of the next year, and each month has its own records.
- **REC-021** Each change has the in-game day of the month, the hour (0 to 23) and the minute.
- **REC-022** When the game gives no date, year 1, period 1, day 1 at 00:00 is used.

## Categories and charges
- **REC-030** Within a month, the changes are added up per category (see CAT): the category's total amount and its
  number of charges. Income and expenses of the same kind are two categories (a refund of wages is income).
- **REC-031** Each change is also kept as a charge with its day, hour, minute, amount and count.
- **REC-032** A change of the same category as a charge already recorded in the same in-game day and hour is added
  to that charge: its amount, its count and the minute of the latest change. The search goes back over the newest
  21 charges at most and stops at the first charge of another day or hour.
- **REC-033** A change in another hour, on another day or of another category starts a new charge.

## Limits
- **REC-040** Each farm keeps the newest 24 months; when another month starts, the oldest is dropped.
- **REC-041** A month keeps its newest 400 charges; older charges drop out, while the totals and counts of the
  categories keep every change.

## Untracked balance changes
- **REC-050** Once a second (1000 ms between checks), the server compares each farm's balance with its balance at the
  last check plus the money recorded since then.
- **REC-051** A difference of 1 or more either way is recorded as "Untracked balance changes" (income or expense by
  its sign) at the current in-game time; a smaller difference is ignored.
- **REC-052** The first check only remembers the balances; money recorded through `addMoney` is not counted twice;
  the spectator farm is not checked, and a client never checks.

## Leaving the savegame
- **REC-060** Leaving the savegame closes the open sheet and clears all records and balances in memory.
- **REC-061** Leaving the savegame also forgets the money last recorded (a popup in the next savegame moves
  nothing), the markers of a running sale, production point or hourly income, and which mod each script belongs to
  (CAT-040); the balance check starts over, so the next savegame's first update only remembers its balances.
