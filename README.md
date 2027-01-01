# Ghost Core Arena

![Ghost Core Arena](docs/assets/logo.gif)

**Build a fleet from nothing, then fight the fleets other players left behind.**

*Beta 0.2.0, for Starsector 0.98a.*

[![Install with TriOS](https://trilink.wispborne.com/badges/install-badge-forthebadge.svg)](https://trilink.wispborne.com/open.html?mod=%7B%22url%22%3A%22https%3A%2F%2Fraw.githubusercontent.com%2FPaulRouss3l%2Fghost-core-arena%2Fmain%2Fghost_core_arena.version%22%2C%22id%22%3A%22ghost_core_arena%22%7D)

**[Download the latest release](https://github.com/PaulRouss3l/ghost-core-arena/releases)** (zip, extract into `mods/`). No dependencies, playable offline.

**[Watch the trailer](https://www.youtube.com/watch?v=SpTf-fLIraM)** | **[Forum thread](https://fractalsoftworks.com/forum/index.php?topic=37060)**

An autobattler with other players' fleets, inside your Starsector campaign. Dock at the Arena, pick a faction and start with a
single ship. Each Cycle, visit the Shop, then take your fleet into battle against a **Ghost Fleet**: the fleet another player had at
the same point of their own Run, now commanded by a **Ghost Core**. Nobody needs to be online at the same time as you, and while
you play, your own fleets become ghosts for everyone else.

Unlike in most autobattlers, you can fly your flagship and command your fleet, as in any Starsector battle. Prefer to watch? Press
**U** during a fight and the AI flies for you.

![The Shop, between two fights](docs/assets/shop.png)

## How it plays

1. **Find the Arena.** Open the Intel screen: *Ghost Core Arena* is there, with **Show on map** and **Lay in course**.
2. **Pick a faction.** It lends you one random ship. A Run is free to start.
3. **Visit the Shop.** Every Cycle gives you 10 Ghost Core Fragments, win or lose, and up to 14 as your Shop Tier rises. Buy and sell
   ships, **Reroll** the Offers, **Freeze** the one you can't afford yet.
4. **Raise the Shop Tier.** Rarer ships show up more often, and your fleet can grow from 15 to 120 DP.
5. **Merge.** Three copies of a ship become a stronger one, led by an officer whose personality you choose. Three of those make a ★3
   ship.
6. **Fight.** Empty space, both fleets fully deployed, no retreat. After 10 minutes, the side with the larger share of its fleet left
   wins.
7. **Go for 10 wins.** Three losses end the Run. At 10 wins, take your reward home, or go on in Endless.

You can leave between two Cycles and come back later: the Run waits for you.

| Merge | Opponent |
|---|---|
| ![A Merge: choose how the officer fights](docs/assets/merge.png) | ![The opponent, before the fight](docs/assets/opponent.png) |
| **Ships of the Run** | **Result** |
| ![Every ship this Run can offer](docs/assets/ships-of-the-run.png) | ![What each ship dealt and took](docs/assets/result.png) |

## Rewards

- **Credits:** 5,000 per win, from 3 wins up.
- **A Ghost Core** for the 10th win: an AI core between Beta and Alpha that can captain an automated ship. It is Reckless.
- **Ghost Earnings:** 500 credits each time one of your Ghost Fleets beats another player, up to 20 wins per day.
- **Rating and Ladder:** online Runs change your Rating, and the Ladder shows where you stand.

Credits and the Ghost Core are the same offline, against Bot Fleets.

## Compatibility

- **Other mods:** ships and factions from other mods can join the Arena. Played with Nexerelin, Random Assortment of Things,
  Second-in-Command, Secrets of the Frontier, Exotica Technologies, Hazard Mining Incorporated, Mayasuran Navy and others, all at
  once. Online, you only meet players who use the same mods and versions as you, utility mods aside.
- **[Slay the Sector](https://github.com/PaulRouss3l/slay_the_sector)** 0.5.5 or later: the Arena opens inside its Descent Relay.
  Without it, the Arena has its own station. Neither mod needs the other.
- **No dependencies.**
- **Existing saves:** safe to add to a game in progress. The Arena appears the next time you load.
- **Your campaign:** your real fleet is set aside for each fight and given back as it was. Only rewards come back with you.
- **Removing the mod:** only after a cleanup, or the save will not load. See [Removing the mod](#removing-the-mod).

## Install

With [TriOS](https://github.com/wispborne/TriOS): click the **Install with TriOS** button above.

Manually:

1. Download the zip from the [Releases](https://github.com/PaulRouss3l/ghost-core-arena/releases) page.
2. Extract it into `Starsector/mods/` (you get `mods/ghost-core-arena/`).
3. Enable **Ghost Core Arena** in the launcher.

Version Checker (bundled with Nexerelin and LunaLib) will tell you when an update is out.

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

Disabled the mod too early, and the save does not load? Enable it again: the save is fine. Then follow these steps.

If you keep the mod for other saves, set `gca_prepareRemoval` back to `false` first.

## Beta notes

This is a beta: balance is a first pass and bugs are possible. At first there are few players, so you will often meet Bot Fleets,
built under the same rules as yours.

Found a problem? Use the [Report a problem page](https://github.com/PaulRouss3l/ghost-core-arena/issues/new/choose) or the [forum thread](https://fractalsoftworks.com/forum/index.php?topic=37060). Please attach
your `starsector.log`; the mod's lines start with `[GhostCoreArena]`.

Changes of each version: [CHANGELOG.md](CHANGELOG.md).

## Credits

Thanks to the people whose work and open source code taught me how Starsector mods are made, and whose mods I love playing:

- **wispborne**, for the Starsector IntelliJ Template, TriOS, and everything they do for the modding community. I learned to make my
  first mod with their tutorials.
- **Lukas22041**, for Second In Command and Random Assortment of Things, a great example of what a Starsector mod can be. I never
  play Starsector without Lukas's mods.
- **Histidine91**, for Nexerelin, a reference for nearly every campaign question.
- **tracesfx**, for the starsector-modding skill: the build, validation and log tools, and the API notes this project relies on.

And to Alex and the Fractal Softworks team for Starsector <3. The ships and weapons in the trailer are 3D models based on
Starsector's sprites, which belong to Fractal Softworks. The logo uses the Oxanium font (SIL Open Font License).

## AI use disclaimer

Some or all assets and code in this mod were created using AI tools:

- **Code:** Claude Opus 5.6 (Anthropic).
- **Code review:** no line of code reaches a release without a human review.
- **Logo and trailer:** the 3D scenes, the animation and the sounds (all synthesized, no recordings) were made in Blender and Python
  with scripts written by Claude. Flux 2 Klein (Black Forest Labs), an open image model run locally in ComfyUI, made concept images
  and enhanced some textures. The ships start from the vanilla sprites.

How it was made: I designed the mod (the Runs, the Shop, the rules and the balance) and directed every change. The full source and the
design notes are public in this repository.

## License

[MIT](LICENSE): use, change, fork or redistribute the mod freely, as long as the copyright notice and the license text stay with it. No
warranty. The scripts in `tools/` are third-party (see `tools/UPSTREAM.md`) and are not covered by this license.

## For developers

Building from source, project layout and release steps: [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md). Design and roadmap:
[`docs/DESIGN.md`](docs/DESIGN.md), [`docs/ROADMAP.md`](docs/ROADMAP.md). The online server: [`server/README.md`](server/README.md).
