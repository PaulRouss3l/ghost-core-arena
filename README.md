# Ghost Core Arena

*Work in progress, for Starsector 0.98a.*

## Install

1. Download the zip from the [Releases](https://github.com/PaulRouss3l/ghost-core-arena/releases) page.
2. Extract it into `Starsector/mods/` (you get `mods/ghost-core-arena/`).
3. Enable **Ghost Core Arena** in the launcher.

## Online play and your data

Online play is optional. The Arena asks the first time you dock, and nothing is sent unless you choose "Play online".
Otherwise your Runs are against Bot Fleets, with the same rewards.

**What is sent**, to `arena.paulroussel.fr`, a server run by the mod's author:

- the name you choose, which other players see with your Rating;
- your Runs: faction, ships, officers, and how your fights went: who won, how long it took, and the damage each ship
  dealt and took. This helps to balance the game and to notice cheating;
- the ships of your game, mods included, with the facts that set their Rarity;
- a code computed from your mod list, so that you only meet players who have the same mods.

Nothing else from your campaign or your computer is sent. As with any website, the server sees your internet address when
your game contacts it. It keeps it in memory for a while to limit abuse, and never writes it to a file or the database.

**How long it is kept:** Ghost Fleets for 90 days; your name, Rating and the rest until you delete them, or until you have
not played online for 6 months. Backups keep a copy for up to 14 more days.

**To delete it:** dock at the Arena, then "Your online profile" and "Delete your online data". It takes effect at once,
backups aside. A player who has just met your fleet may still have it in their own save.

What identifies you is in `saves/common/gca_account.json.data`. Don't share that file: whoever has it can play as you. If you
lose it, your data can no longer be deleted from the game, and goes away after the 6 months.

To balance the game, the server also keeps totals, like how often each ship wins and the damage it deals. They hold nothing about who played, so
they are not deleted.

For questions, open an issue on [GitHub](https://github.com/PaulRouss3l/ghost-core-arena/issues).

## Removing the mod

A save that has used the mod needs a cleanup before it loads without it:

1. Keep a backup of the save. A Run in progress will be closed, as if you abandoned it: your own fleet is safe, and you are paid for
   your wins.
2. To delete your online data too, do it now (see above).
3. In `mods/ghost-core-arena/data/config/settings.json`, set `"gca_prepareRemoval": true`, and restart the game.
4. Load the save. A message confirms that the Arena was removed. Your Ghost Cores become Beta Cores.
5. Save, quit, and disable Ghost Core Arena in the launcher.

If you keep the mod for other saves, set `gca_prepareRemoval` back to `false` first.

## Reporting bugs

Please attach your `starsector.log`; the mod's lines start with `[GhostCoreArena]`.

## Development

See [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md).

## License

MIT, see [LICENSE](LICENSE).
