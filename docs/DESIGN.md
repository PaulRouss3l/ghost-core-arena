# DESIGN — Ghost Core Arena v0.1

Settled design. Terms: `../GLOSSARY.md`. Hard-to-reverse choices: `adr/`. Each section links the
ticket that holds the full reasoning; the overview is [#1](https://github.com/PaulRouss3l/ghost-core-arena/issues/1).

## Concept

An asynchronous PvP autobattler inside the campaign. The player builds a fleet from nothing in a Shop,
then flies it against a Ghost Fleet: another player's fleet, recorded at the same Cycle and commanded
by an AI. The real campaign fleet is never at risk; only rewards come back.

## Run

- Free to start. Pick a faction, get one random **Uncommon** ship from its `knownShips` within the
  Ship Pool (else Common, then Rare). A faction with no pool ship is not offered.
- One Cycle = one Shop visit, then one fight.
- Ends at 3 losses or 10 wins. At 10 wins the player may go Endless.
- **Endless**: same rules, no added difficulty. The DP Limit stays at 120, so growth comes from Merges.
  Ends at the Run's 3rd loss.
- **Pause**: the player may leave the station between Cycles. The Run fleet exists only as data; the
  real fleet is replaced for the fight only ([#8](https://github.com/PaulRouss3l/ghost-core-arena/issues/8)).
- **Abandon**, or 15 days without activity: the Run is closed (see Rating).

## Ships and Rarity ([#6](https://github.com/PaulRouss3l/ghost-core-arena/issues/6), ADR 0001)

- **Ship Pool**: all factions' combat hulls, minus restricted, boss, story, automated and civilian ones
  (`CIVILIAN` without `COMBAT`). No D-hulls and no skins: a faction that only knows a skin counts as
  knowing its base hull.
- **Rarity** from the `fleet pts` column: Common ≤6, Uncommon 7–11, Rare 12–17, Epic 18–24, Legendary ≥25.
  This is not the DP: the DP Limit uses real deployment points (`supplies/rec`). An Aurora has 17 fleet
  points and costs 30 DP. One class up for `rare_bp`, one more for a `rarity` column below 1, capped at Legendary. A server override wins.
- **One standard variant per hull**, the same for everyone, chosen by the server. No refit.

## Shop ([#7](https://github.com/PaulRouss3l/ghost-core-arena/issues/7))

- 10 Fragments per Cycle, win or lose, plus the Tier's bonus; up to 5 unspent carry over. So XP is an investment:
  weaker now, richer later. Nothing extra for wins, which would only help whoever is already ahead.
- **Run Pool**: at the start, the Run draws 6 hulls per Rarity from the Ship Pool, and its Shop sells no others.
  The starting ship is always one of them. In each class the faction's hulls fill 2 of the 6 places first; the
  rest is random among all hulls. The player can see the list. It is saved with the Run. Both numbers come from the server. Without
  it, 208 modded hulls pushed the first Merge from about Cycle 7 to Cycle 14; with it, about Cycle 4 with or
  without mods. More Offers barely helped.
- Each Offer rolls its Rarity, then a uniform hull of that class in the Run Pool. Infinite supply. An empty class falls
  back to the nearest one below, else above.
- Reroll: 1 Fragment, no limit. Freeze: free, per Offer, lasts until bought or released.
- Bench: 5 slots.

| | Common | Uncommon | Rare | Epic | Legendary |
|---|---|---|---|---|---|
| Price | 2 | 3 | 5 | 7 | 10 |
| Sell (★1) | 1 | 1 | 2 | 3 | 5 |

A ★2 sells for 3× that, a ★3 for 9×. The last active ship cannot be sold.

| Tier | Total XP | DP Limit | Income | Offers | Common | Uncommon | Rare | Epic | Legendary |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 15 | 10 | 4 | 70% | 30% | – | – | – |
| 2 | 4 | 25 | 10 | 4 | 50% | 40% | 10% | – | – |
| 3 | 12 | 40 | 11 | 5 | 35% | 40% | 20% | 5% | – |
| 4 | 24 | 60 | 12 | 5 | 20% | 30% | 30% | 17% | 3% |
| 5 | 40 | 85 | 13 | 6 | 10% | 20% | 30% | 28% | 12% |
| 6 | 60 | 120 | 14 | 6 | 5% | 15% | 25% | 30% | 25% |

- +2 XP per Cycle from Cycle 2; 4 Fragments buy 4 XP, any number of times. These thresholds replace the
  ones in #7, with which simulated players reached Tier 6 by Cycle 7 or 8 instead of about Cycle 10.
- A new Tier raises the DP Limit at once; odds and Offer count change at the next roll.
- A ship bought over the DP Limit goes to the Bench. With the Bench full, the purchase is refused unless
  it completes a Merge.
- The server sends all these numbers. A Run keeps the ones it started with.

## Merge

- Three copies of a hull at the same Star Level merge at once, Bench copies included. The result takes an
  active copy's place if there is one, else goes to the Bench. It counts the same DP as one ★1.
- The ship itself gains hull, armor, flux capacity and dissipation: +25% at ★2, +60% at ★3; and weapon damage: +20%,
  then +50%. Its fighters gain as much. Two hullmods, only on the ships of a fight.
- ★2: a level 2 officer. ★3: a new level 5 officer replaces the three previous ones. The player picks
  the personality each time; skills are random.

## Fight

- Empty space, no objectives, no terrain, no retreat. Both fleets deploy in full from the start, whatever
  the player's battle size setting.
- 10 minutes at most, with a visible timer. Then the side with the larger share of its DP still alive
  wins; a tie is a loss.
- Everything is fully repaired each Cycle.
- The player flies the flagship. Their character skills are zeroed during the fight and restored after,
  also on load if the game crashed. The Ghost Fleet's commander has no skills either.
- A flagship that carries an officer keeps the benefit: the player gets that officer's skills for the fight.
- A ship that leaves the map counts as lost. If the player leaves the battle early, the game's verdict stands.
- The opponent is drawn when the fleet is locked, and saved: reloading does not change it.
- Ships without an officer behave as Steady on both sides.

## Opponents ([#9](https://github.com/PaulRouss3l/ghost-core-arena/issues/9))

- **Ghost Fleet**: recorded when leaving the Shop. Same mod-set fingerprint, same Cycle, never yourself,
  never the same player twice in a Run. Rating window ±100, ±200, ±400, then none; random among the 20
  most recent.
- **Fingerprint**: sha256 of game version + sorted `id@version`, ignoring utility mods and this mod itself, whose
  updates would otherwise split the players. The server sets the oldest version allowed.
- **Bot Fleet** when nobody fits: a simulated player shops Cycle by Cycle under the real rules, so its
  fleet always respects the budget. The game always builds it, online or not.
- The opponent is fixed per Run and Cycle. The first result received is final. An interrupted fight may
  be retried once, then counts as a loss.

## Rating

- Elo, starts at 1000, one per player across all mod sets. Applied when the Run ends, or at the 10th win:
  sum over fights of `K × (result − expected)`, K = 32 for the first 5 Runs, then 16.
- Bot fights and Endless do not count. A player's own Ghost Fleets never cost them Rating.
- A closed or abandoned Run counts the fights played plus one loss, scored as if against an equal. A Run closed
  after 15 days that never sent a fleet costs nothing: it mostly comes from going back to an older save.
- A Run against bots only leaves the Rating alone and does not put the player on the Ladder.

## Rewards ([#10](https://github.com/PaulRouss3l/ghost-core-arena/issues/10))

- 0 credits for 0 to 2 wins, then 5,000 per win, Endless wins included.
- One **Ghost Core** at the 10th win: level 6, elite Helmsmanship, Target Analysis, Impact Mitigation,
  Gunnery Implants, Combat Endurance and Field Modulation; Automated Ships ×3.5; Reckless; value 75.
  It captains automated ships and can be handed in to factions. Vanilla fixes the reputation gain per core, and
  gives 1 point for a core it does not know (Beta 2, Alpha 5).
- **Ghost Earnings**: 500 credits per win of the player's Ghost Fleets, 20 paid wins per day at most. Asked
  at most once per real day, on an Arena visit. The server keeps a lifetime total and each save remembers
  what it collected, so a reload loses or doubles nothing.
- Bot-only Runs pay the same credits and Ghost Core.

## Station ([#8](https://github.com/PaulRouss3l/ghost-core-arena/issues/8), ADR 0003)

- With a compatible Slay the Sector: the Arena lives in its Descent Relay, behind a common menu.
  Compatible means 0.5.5 or later.
- Otherwise: own station `gca_arena`. Checked on every load. Older Slay the Sector versions: two stations.
- No Arena fight during a Slay the Sector Run, and the reverse: an Arena fight starts and ends inside the
  Arena's dialog, so Slay the Sector's cannot open and needs no check. A paused Arena Run blocks nothing.
- `gca_prepareRemoval` strips the mod from a save. Ghost Cores become Beta Cores. A Run in progress is closed
  as if abandoned, with its credits, and the real fleet comes back first if a fight had it set aside.
- Slay the Sector side: [slay_the_sector#32](https://github.com/PaulRouss3l/slay_the_sector/issues/32).

## Screen ([#11](https://github.com/PaulRouss3l/ghost-core-arena/issues/11))

One custom panel, two columns: Shop left, fleet and Bench right. Click a ship, then buttons. A Merge
banner asks for the personality and blocks the rest. After "Fight", the opponent is shown (name, Rating,
faction, ships), then "Engage". After the fight, a result screen shows what became of each ship of both fleets, and the damage it dealt and took. The game always explains what the network is doing: connection lost, bot
opponent, unrated fight, result waiting, connection back.

## Server ([#9](https://github.com/PaulRouss3l/ghost-core-arena/issues/9), ADR 0001 and 0002)

- Kotlin + Ktor on Java 25, SQLite, Caddy, in `server/`. Rules in a shared Java 17 module. Must fit in 1 GB
  of RAM. Daily backup on the VPS, 14 kept; no copy elsewhere.
- **Consent** on the first visit; refusing means bot-only, unrated Runs with no upload.
- **Identity**: random token in the game's common folder, hashed on the server. Name prefilled with the
  character's, 3 to 20 characters. The licence key is never read.
- **Calls**: `POST /players`, `GET|PATCH|DELETE /players/me`, `GET /players/me/earnings`, `POST /rulesets`,
  `POST /runs`, `POST /runs/{id}/cycles/{n}/fleet|start|result|report`, `POST /runs/{id}/end`, `GET /ladder`.
  All under `/v1`; details in `../server/README.md`.
- **Unreachable mid-Run**: known opponent, fight on and send the result later; else the player tries again or
  fights a bot. The Run always continues. Results wait in the save, in order, and go by themselves. If the server had
  drawn a ghost that the game never heard of, the result says a bot was fought and the ghost does not count.
- **Unreachable when a Run starts**: try again, or play the whole Run against bots only.
- **Older save**: the server already has the result of a fight, so the game applies it instead of fighting again.
- **Run closed by the server** (idle, or player deleted): it goes on against bots only, unrated.
- **Checks**: Run Pool (right size per Rarity, fixed at the start), DP Limit, reachable Tier, officers matching Star Levels, fleet
  value within the Fragments earned. Variants are never sent, so they cannot be faked. A refused fleet is not stored, its Run is unrated, the player is
  flagged. No automatic ban. Fight results cannot be proven, but each comes with the
  damage every ship dealt and took: odd wins (`FightCheck`) are flagged and stay out of the balance totals.
- **Retention**: Ghost Fleets 90 days, inactive players 6 months. No address is logged. Deletion is immediate,
  but backups keep a copy for up to 14 days.
- **Moderation**: "Report this name" on the opponent screen; an admin command renames or deletes a player.

## Packages (planned)

`com.ghostcorearena`: `run` (Run state), `ui` (panel, menus), `combat` (fleet swap, battle setup), `station`,
`net` (client and message queue, no game API), `online` (account, mod set, online play for the current save), `reward`,
`util`. The shared module is the `rules` package: Shop,
Rarity, Merge, budget check and bots, with no game API. The server compiles the same sources.

## After v0.1

Refits and upgrades in the Shop, Ghost Core as administrator or in industry, translations.
