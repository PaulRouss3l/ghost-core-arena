# Smoke test

Manual checks in the game, for the current milestone. Start with `./run.sh`, on a save you can lose.
Then triage the log: `python3 tools/log_scan.py --mod .`.

## S0 and S2 — station and Run screen

1. Load an existing save. The log has `application loaded` and `game loaded`. Without Slay the Sector, it also
   has `Arena placed in ...`. With it, see the next section first.
2. Intel: "Ghost Core Arena" is there, with an icon. "Show on map" and "Lay in course" work.
3. Dock at the station. Our own station looks right and is not on top of a planet.
4. Begin a Run. The faction list looks sensible, pirates included. The log has
   `Ship Pool: 59 hulls (10/13/10/13/13)` without ship mods, more with them.
5. The Run screen: two columns, readable text, ship pictures, nothing overlapping. Hover a picture: the
   game's ship tooltip shows weapons and hullmods.
   "Ships of this Run" shows 6 ships per Rarity with today's odds, and leads back to the Shop.
6. Buy, Freeze, Reroll, buy XP. Buttons that are off say why when hovered.
7. Click a ship: To Bench, To fleet, Flagship, Sell.
8. In dev mode, "Next Cycle (dev)" gives Fragments and new Offers; a frozen Offer stays.
9. Get three copies of a ship: the Merge banner asks for an officer and blocks the rest. Then the ship has
   two stars, and hovering its name shows the officer's skills.
10. With many ships, the right column scrolls and keeps its position after a click.
11. Pause with Escape, leave, save, load, come back: same ships, Offers, Fragments. The next Reroll gives the
    same Offers as before the load.
12. Abandon the Run, then begin another.

## S7 — shared station, with Slay the Sector 0.5.5 or later

1. Load a save that already has our own station. It is gone, a message says the Arena moved into the Descent
   Relay, and the log has `Arena moved into the Descent Relay`. Save and load again: no second message.
2. Both intel entries lead to the Descent Relay.
3. Dock there: the menu offers Slay the Sector, Ghost Core Arena and Leave. Each entry opens its mod, and Leave
   closes the dialog.
4. Start a Slay the Sector Run and come back to the Relay: the Arena entry is off and says why, there is no
   Leave, and "Slay the Sector" still resumes the Run.
5. Disable Slay the Sector's mod, start a new game: our own station is there.
6. Disable Ghost Core Arena instead: the Relay opens Slay the Sector directly, as before.
