# Categories (CAT)
Every recorded money change goes into a category, named like the popup under the balance: the game's money type, or,
when the mod can tell, what was sold, which building paid, which mod paid, or the text the paying mod showed in its
own popup.

## The game's money types
- **CAT-010** A change is listed under the game's money type it was paid with (e.g. Wages, Fuel); a change without a
  money type is "other" money with no title.
- **CAT-011** A category's name is the game's text for its money type's title; when the title is a text key of
  another mod (e.g. Player Trading+'s `uwm_finance_expense`), that mod's text; when there is no title or it is a
  `finance_` key the game doesn't know, the game's text `finance_<statistic>`.
- **CAT-012** A title that is plain text shows as it is; an unknown text key made of words and underscores shows as
  words, without the word "finance" ("uwm_finance_depotExpense" shows "Uwm depot expense"); a key with no word left
  shows as it is.
- **CAT-013** "Other" money without a usable title shows the game's Other text, or "Other income" / "Other expenses"
  when the game has none; a change with no statistic and no title shows "Other income" / "Other expenses".
- **CAT-014** A statistic the game has no text for shows as words: "harvestIncome" shows "Harvest Income".
- **CAT-015** The mod's own categories are named "Untracked balance changes", "Sold <what>", "Generator: <name>", and
  a popup's text as it is.

## Sales
- **CAT-020** Income while a selling station sells a fill type is listed as "Sold <fill type>" (e.g. Sold Wheat), one
  category per fill type; when the game doesn't know the fill type, the game's money type is kept.
- **CAT-021** Income while an animal sale runs (the game's animal sell event, and FS25_ExcessAnimalsSold's event when
  that mod is active) is listed as "Sold <animal type>": the type's group title (Goats), else its name in words with
  a capital first letter (Water buffalo, Cow); "?" when it has no name. Young and grown animals share one row.
- **CAT-022** When an animal sell event has no husbandry (FS25_ExcessAnimalsSold's event), the animal type is the
  first type in the game's animal list whose name its message contains, case ignored ("Excess animals sold - 5 goat"
  is goats); none named: the game's money type is kept.
- **CAT-023** Income paid while a production point's code runs (its direct sell) is listed as "Sold <products>": the
  products its active productions sell directly, each once, in order, joined with ", " ("Sold Flour, Bread"); a
  product the game doesn't know shows as its number, and "?" when it sells nothing directly.
- **CAT-024** Costs during a sale (at a selling station, an animal sale or in a production point) keep the game's
  money type.
- **CAT-025** When a production point's code runs inside another's, money goes to the inner one, and to the outer one
  again after the inner one returns.
- **CAT-026** When more than one of these runs at once, income goes to the first that applies: a selling station's
  sale of a fill type the game knows, an animal sale, a production point, a placeable's hourly income (CAT-030).

## Buildings with hourly income
- **CAT-030** Hourly income of a placeable with income per hour (generators, wind turbines, solar panels, towers),
  paid as property income, is listed per placeable as "Generator: <name>" ("Generator: ?" when the placeable has no
  name).
- **CAT-031** When the farm owns more than one placeable of the same kind with income per hour, each is numbered by
  its place in the game's placeable list ("Wind Turbine 2"); other farms' placeables don't count.
- **CAT-032** Money of another type paid while a placeable's hour runs keeps its own type.

## Money from other mods
- **CAT-040** "Other" money with no title or with the game's Other title, paid from another active mod's script, is
  listed under that mod's title (e.g. "Delivery Mod"); money from the game itself or from this mod is not, and money
  with a real money type keeps it.
- **CAT-041** When a mod shows its own popup text for the money just recorded (same money type), the change moves to
  a category named by that text, with numbers left out, spaces merged and leading and trailing dashes and spaces
  removed ("Delivery Costs 12 - 3" becomes "Delivery Costs"); its charge moves with it.
- **CAT-042** A popup of an animal sale that names an animal type moves the change to "Sold <animal type>" instead.
- **CAT-043** Nothing moves when the popup has another money type, no text, a text of only numbers, dashes and
  spaces, or when no money was recorded since the last popup.
- **CAT-044** A popup counts only for money recorded within the last second (1000 ms of the mod's update time): after
  that the recorded change is no longer the popup's, so a later popup of the same money type with no new money
  moves nothing.

## The game's functions
- **CAT-050** The game's functions the mod wraps (a selling station's sale, a placeable's hourly income, the animal
  sell events, the production point's functions) still get all of their arguments and return all of their results.
- **CAT-051** The markers for a running sale, production point or hourly income are reset when the wrapped function
  returns, and once per frame in any case, so a game function that fails can't credit later money to a sale.
- **CAT-052** `ProductionPoint.new`, the production point's values and its functions called without a production
  point work as before.
