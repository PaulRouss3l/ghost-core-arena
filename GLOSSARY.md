# Ghost Core Arena

Canonical domain terms. Add a term when it first appears in code or design; list synonyms to avoid.

## Language

**Run**
One attempt in the Arena. Starts with an empty fleet: the player picks a faction and receives one
random Uncommon starting ship from it. A Run is a sequence of Cycles.
_Avoid_: game, match, session

**Cycle**
The Run's unit of time: one Shop visit followed by one fight. Players see "Run Cycle N", because the
campaign calendar also has cycles (years).
_Avoid_: turn, round

**Shop**
Where the player spends Ghost Core Fragments on new ships between fights. Its offer is random and
weighted by Rarity.
_Avoid_: market, store

**Offer**
One ship for sale in the Shop, in its own slot.
_Avoid_: card, item, listing

**Reroll**
Paying Fragments to replace every Offer that is not under Freeze.
_Avoid_: refresh, restock

**Freeze**
Holding one Offer so it survives Rerolls and the next Cycle, until bought or released.
_Avoid_: lock, reserve

**Shop Tier**
The Shop's level. It rises a little every Cycle, and the player can pay Fragments to raise it
faster. A higher Tier offers rarer ships more often, raises the DP Limit and, from Tier 3, the income.
_Avoid_: shop level, tavern tier

**Star Level**
A ship's Merge rank: ★1 base ship, ★2 from three ★1 (carries a level-2 officer), ★3 from three ★2
(carries a new level-5 officer). Each one also makes the ship itself tougher and its weapons stronger.
_Avoid_: rank, tier, grade

**Rarity**
A hull's class, the same whichever faction builds it: Common, Uncommon, Rare, Epic or Legendary.
It sets the ship's price and how often the Shop offers it.
_Avoid_: tier (reserved for Shop Tier), quality, rarity within a faction

**Ship Pool**
Every hull the Arena sells: all factions' base combat hulls (no skins), minus restricted, boss, story,
automated and civilian hulls, and minus anything the Rarity overrides exclude.
_Avoid_: deck, catalogue

**Run Pool**
The few hulls per Rarity drawn from the Ship Pool when a Run starts. That Run's Shop sells no others. Shown to
the player as "Ships of this Run".
_Avoid_: deck, draft, selection

**Endless**
Continuing a Run after its 10th win, with no win limit; it ends only on the last loss.
_Avoid_: infinite mode, free play

**Merge**
Combining three copies of the same ship into one stronger ship that carries an officer.
_Avoid_: fuse, combine, triple

**Bench**
Ships the player owns in a Run but keeps out of the fight, mothballed. They don't count against
the DP Limit and are never part of a Ghost Fleet.
_Avoid_: reserve, storage, hangar

**DP Limit**
The total deployment points the player's active (non-Bench) fleet may hold. Grows with Shop Tier.
A merged ship counts the same as one unmerged copy, whatever its Star Level.
_Avoid_: fleet cap, budget

**Ghost Core Fragment**
The Run's currency, spent in the Shop. Only exists inside a Run. Every Cycle grants an amount set by
the Shop Tier, win or lose, and only a few unspent Fragments carry over.
_Avoid_: credits, gold, points

**Ghost Fleet**
A frozen snapshot of another player's Run fleet at a given Cycle, fought under AI control. Never
live: its owner is not playing when you fight it.
_Avoid_: enemy fleet, PvP fleet

**Bot Fleet**
A generated fleet that stands in for a Ghost Fleet when none fits. Fighting one never changes Rating.
_Avoid_: fake ghost, NPC fleet

**Rating**
A player's strength score, one per player, updated when a Run ends.
_Avoid_: rank, MMR, score

**Ladder**
The public list of players ordered by Rating.
_Avoid_: leaderboard, ranking

**Ghost Core**
The in-game AI that commands a Ghost Fleet in battle. Gives the mod its name.
_Avoid_: bot, AI opponent

**Ghost Core** _(item)_
The same core, taken home as the reward for winning a Run. Between an Alpha and a Beta core.
Captains an automated ship.

**Ghost Earnings**
Credits a player's Ghost Fleets earn by beating other players, collected at the Arena.
_Avoid_: offline rewards, passive income

**Arena**
The place in the campaign where the player starts Runs. It is inside Slay the Sector's Descent Relay
when both mods are installed, else on its own station.

## Relationships

- A **Run** is a sequence of **Cycles**; each **Cycle** is one **Shop** visit then one fight.
- The player flies and commands their own fleet; a **Ghost Core** commands the **Ghost Fleet**.
- In Cycle N the player fights a **Ghost Fleet** recorded by another player at Cycle N.
- The player's fleet at each Cycle becomes a **Ghost Fleet** for others.
- When no player's **Ghost Fleet** fits, a **Bot Fleet** takes its place.
- **Rarity** and **Shop Tier** together decide what the **Shop** offers.
- Players only meet **Ghost Fleets** recorded with the same mods and versions, utility mods aside.
- A Run can be paused between **Cycles**: the player leaves the **Arena** and comes back later.
- A Run ends at 3 losses or 10 wins; after 10 wins the player may go **Endless**.
- The **DP Limit** applies to the active fleet only; the **Bench** holds the rest.
