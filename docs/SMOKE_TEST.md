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

## S3 — fight

Before the first fight, note the real fleet: ships, combat readiness, credits, officers, and the character's skills.

1. "Fight" closes the Shop and shows the opponent's fleet. Leave, save, load, come back: same opponent, no Shop.
2. "Engage": the deployment screen offers every ship, whatever the battle size setting. Deploy only one: the
   others come in by themselves, on both sides. The player controls the flagship.
3. Empty space: no nebula, asteroids, planet or objective. Full retreat is not possible.
4. The status list shows the time left and both shares. After 10 minutes the larger share wins.
5. After the fight: a result screen (Victory or Defeat, each ship survived or lost with the damage it
   dealt and took on both sides, wins and losses). Hover a ship: shield, armor, hull and EMP. Check that missiles, beams
   and fighters count for their ship, and that "Other damage" stays small. Escape and "Continue" both close it,
   then the next Cycle's Shop, and **the real fleet, credits, readiness, officers,
   abilities and skills exactly as noted**. Fly around, save and load: still true.
   A merged ship shows the "Star Level" hullmod, with more hull, armor and flux than a single copy.
6. Win once, lose once. After three losses the Run is over. After ten wins: "End the Run" or "Go on in Endless".
7. With a merged ship as flagship, the player has its officer's skills during the fight only.
8. The log has `Fight at Run Cycle ...`, `Fight won` or `Fight lost`, and never `still set aside`.

## S4 — rewards

1. End a Run with 0 to 2 wins: no credits. With 3 or more: 5,000 per win, also when abandoning. Paid once.
2. At the 10th win: one Ghost Core in the real cargo, even when going on to Endless, and no second one later.
3. The core has its own icon and description. It can captain an automated ship: level 6, six elite skills, and
   the Automated Ships points show a 3.5 multiplier.
4. A faction contact takes it with the other AI cores. The colony screens do not offer it for an industry or as
   an administrator, or at least do not break.

## S6 — online play

Use a local server (`DEVELOPMENT.md`, "Online play on a local server"). Two accounts are needed to meet a Ghost Fleet.

1. First visit: the Arena asks before anything is sent. "Play against bots only" works as before, and "Play online"
   in the menu asks again.
2. Play online: the name field has the character's name. A name like "x" is refused with a reason.
3. Begin a Run, with a double click on the faction. The Shop's header says "Online, rated". "Fight" finds a Bot Fleet and says why.
4. As the second player, begin a Run and fight at the same Run Cycle: the opponent is the first player's Ghost Fleet,
   with their name and Rating, the same ships and officers. "Report this name" works once.
5. Lose that fight. As the first player, move `gca_local_account.json.data` back: the next visit on another day (or
   after removing `earnings` and `earningsDay` from that file) pays 500 credits and names the second player. Save, load, visit
   again: nothing more is paid.
6. Save before "Fight", fight, then load: "Fight" says the result is already known and goes to the next Run Cycle.
7. Start a fight and kill the game, twice. The third "Engage" counts as a defeat.
8. Stop the server, then: "Begin a Run", "Fight" and "Engage" each say the server cannot be reached, never freeze the
   game, and let the Run go on. Start the server again: the results go by themselves within a few minutes, with a message.
9. End a Run with at least one Ghost Fleet fought: the new Rating is shown. "See the Ladder" lists both players, and
   scrolls. Escape closes it.
10. "Your online profile": change the name, then delete everything. The Run goes on against bots only.
11. The log never has `SecurityException` nor `was not handled`, and never shows the token.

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

## S7 — removal

On a copy of a save that has a Ghost Core in cargo, one in a storage and one on an automated ship.

1. Set `gca_prepareRemoval` to `true` and load with a Run in progress: a message says why it is not removed, and the Arena
   still works. Abandon the Run, save, load again.
2. The message says the Arena was removed. The station and the intel entry are gone, and the three cores are Beta Cores.
3. Save, then `python3 scripts/save_residue.py`: nothing is left.
4. Disable the mod: the save loads. Set the setting back to `false` and enable the mod: the Arena is back.
