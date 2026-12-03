# The sheet (SHEET)
The sheet is drawn straight onto the screen while it is open: the months as tabs, the selected month's expense or
income categories with their totals, and every charge of the selected category. It has its own keys while open, and
works with the mouse.

## Opening and closing
- **SHEET-010** The toggle action (default Left Alt + M) is registered with the player's global actions
  (`PlayerInputComponent.registerGlobalPlayerActionEvents`, on foot and in vehicles); it opens the sheet, and while
  the sheet is open the same action closes it.
- **SHEET-011** Esc (`MENU_BACK`) closes the sheet.
- **SHEET-012** While open, the sheet has its own input context (`MES_SHEET`) holding only its own actions (Esc, the
  toggle, previous / next page, up / down, left / right), so the keys don't drive the vehicle or the player, and the
  mouse cursor shows; closing gives back the previous context and hides the cursor.
- **SHEET-013** The sheet doesn't open while a game menu or dialog is shown, and closes when one comes up.
- **SHEET-014** Opening always shows the current in-game month, the expenses side and its first (biggest) category,
  with both lists scrolled to the top.
- **SHEET-015** The sheet's actions are hidden from the game's key help.
- **SHEET-016** Opening the open sheet or closing the closed sheet changes nothing; nothing is drawn while it is
  closed.

## Header and months
- **SHEET-020** The header says "MONTHLY EXPENSE SHEET" and, on the right, the farm's name and "Year <n>" of the
  selected month ("Farm One   |   Year 13").
- **SHEET-021** The month tabs are the months with records plus the selected month, oldest on the left, at most 6,
  with the selected month always among them, third from the left when there are enough months on both sides; each
  shows the month's short name in capitals (OCT), and the selected tab is highlighted (dark text on the green header
  color).
- **SHEET-022** "<" and ">" beside the tabs step to the previous / next month like Q / E; each is dimmed when no more
  tabs are hidden on its side.
- **SHEET-023** Under the tabs: the selected month's name in capitals with its year ("OCTOBER  -  Year 13") and the
  EXPENSES and INCOME tabs.
- **SHEET-024** Month names come from the game in its language (period 1 is March); without them English names are
  used, the short name being the first 3 letters, and "?" for an unknown month.

## Categories
- **SHEET-030** The category table has the columns Category, Charges, Amount and Last month, and lists the
  categories of the selected side, biggest amount first; equal amounts are in a fixed order (by category key).
- **SHEET-031** A row shows the category's name, its number of charges, its signed amount (expenses in orange, income
  in green) and last month's amount of the same category, without a sign ($0 when it had none).
- **SHEET-032** An arrow at the end of a row compares the amount with last month's: up when it is bigger, down when
  smaller, "=" when they are within 0.5 of each other. It is red when that is bad (more expenses or less income) and
  green when it is good.
- **SHEET-033** At most 14 rows show at a time; the selected row is highlighted and bold; the list scrolls to keep
  the selection in view, with a scroll bar when not every category fits.
- **SHEET-034** A side without categories says "Nothing recorded this month yet."; a farm without any records says
  "Nothing recorded yet. Every money change from now on will show up here."
- **SHEET-035** When the selected row no longer exists (fewer categories after new data), the last category is
  selected.

## Totals
- **SHEET-040** Under the table: TOTAL EXPENSES (orange), TOTAL INCOME (green) and "Net for month" (income plus
  expenses) of the selected month, signed; the net is red when it is negative, green otherwise.

## Details
- **SHEET-050** The details panel says "DETAILS: <category>" and lists the charges of the selected category, newest
  first, each with "<short month> <day>   <hh>:<mm>", then "(x<n>)" when n changes were merged into it, and its
  signed amount; it lists nothing when the side has no categories.
- **SHEET-051** At most 19 charges show at a time; when there are more, the details scroll and have a scroll bar.

## Amounts
- **SHEET-060** Amounts show their absolute value rounded to whole money through the game's money format, with "- "
  in front of expenses and "+ " in front of income and zero; without the game's format, as "1,234 $".

## Keys
- **SHEET-070** Q / E (`MENU_PAGE_PREV` / `MENU_PAGE_NEXT`) step to the previous / next month that has records,
  skipping months without records and stopping at the oldest and the newest; from a month without records they go to
  the nearest recorded month before / after it, or, when there is none on that side, to the nearest one on the other
  side (E in the current month, not recorded yet, goes to the newest recorded month); without any records they do
  nothing.
- **SHEET-071** Up / Down (`MENU_AXIS_UP_DOWN`) move the selection by one category, stopping at the first and the
  last; the details start at the top again.
- **SHEET-072** Left / Right (`MENU_AXIS_LEFT_RIGHT`) show the expenses / the income side.
- **SHEET-073** Changing the month or the side selects the first category and scrolls both lists to the top.
- **SHEET-074** The bottom line shows the keys: ESC Close, Q / E Prev / Next month, UP / DOWN Select category,
  LEFT / RIGHT Expenses / Income.
- **SHEET-075** With a controller, the game's menu buttons for these actions do the same. [manual]

## Mouse
- **SHEET-080** A left click on a month tab, "<" / ">", the EXPENSES / INCOME tab or a category row does what it
  shows; clicks elsewhere, releasing the button and clicks while the sheet is closed do nothing.
- **SHEET-081** The mouse wheel over the details scrolls the charges by 3 per step, stopping at both ends; elsewhere
  it moves the category selection.

## Looks
- **SHEET-090** The sheet's layout is readable and inside the screen at the game's resolutions. [manual]
- **SHEET-091** The sheet is a 1600 x 900 panel centered in 1920 x 1080 reference pixels, over a black backdrop at 55%
  that dims the whole screen, with a 60 pixel high green header across the panel's top.
