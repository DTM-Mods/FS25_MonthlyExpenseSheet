# Multiplayer (MP)
In multiplayer the records live on the server. A client opening the sheet asks the server for its own farm's
records and gets them back as one event; the host of a game played on its own PC shows the server's records.

## Asking
- **MP-010** A client sends a request with its farm (in `FarmManager.FARM_ID_SEND_NUM_BITS` bits) to the server when
  it opens the sheet and again every 10 seconds while the sheet stays open; never while it is closed. The server
  never asks.
- **MP-011** The server answers only the connection that asked, and only when the requested farm is the requesting
  player's own farm; a request for another farm or from a player without a farm gets no answer.
- **MP-012** A farm without records gets an empty answer.
- **MP-013** A request that arrives on a client is ignored.

## The answer
- **MP-020** The answer carries every month of the farm with its categories and charges, and all their values arrive
  as they were sent (amounts as MP-025 says).
- **MP-021** A charge whose category is missing from its month is left out of the answer instead of breaking it.
- **MP-022** A client takes an answer only from the server and only for its current farm; it replaces the client's
  copy, which the sheet then shows.
- **MP-023** Until the first answer arrives, the client's sheet shows "Loading from server..."; the server's sheet
  never does.
- **MP-024** Loading another map drops the client's copy.
- **MP-025** Amounts (category totals and charges) arrive whole: the dollars exactly, as two 32-bit integers (the
  high and the low 31 bits of the whole dollars), and the cents as a 32-bit float of the part below one dollar. A
  total above $16.7 million (where a 32-bit float starts losing whole dollars) shows the same on a client as on
  the server; the game's network streams have no 64-bit float.
- **MP-026** The client's copy belongs to the farm it was received for. After the player switches to another farm,
  the sheet shows none of the old farm's records: it shows the new farm's as empty, with "Loading from server..."
  while a request is out (MP-023), until the answer for the new farm arrives.

## The host
- **MP-030** On the server (the host of a game on its own PC, or single player), the sheet shows the server's own
  records of the player's farm, never a received copy.
