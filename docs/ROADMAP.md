# ROADMAP — Ghost Core Arena

Each milestone is testable in game and ends with `./build.sh --strict` at 0 errors plus a
smoke-test list for the human tester. Design: `DESIGN.md`. Terms: `GLOSSARY.md`.

**Keep this file current**: when a feature lands, tick it and update the milestone status line.

Status legend: ⬜ planned · 🟡 code-complete, needs in-game test · ✅ verified in game.

**Current target: S0** — confirm the scaffold in game, then S1. The v0.1 design is complete.

## S0 — Scaffold

- 🟡 Build/validate/run/release harness copied from Slay the Sector; tools vendored in `tools/`.
- 🟡 Hello world: `[GhostCoreArena] Hello world: application loaded` (launch) and
  `... game loaded (newGame=…)` (new game / load) appear in `starsector.log`.

## S1 — Rules module

- ⬜ Shared Java 17 module, no game API: Rarity, Shop, Merge, budget check, with unit tests.
- ⬜ Bot Fleet generator; a simulation of many Runs to check Merge rates and fleet sizes.

## S2 — Station and Run screen (offline)

- ⬜ Own station `gca_arena`, intel entry, dialog, faction choice, starting ship.
- ⬜ Two-column Run screen: buy, sell, Freeze, Reroll, XP, Bench, Merge, flagship.
- ⬜ Run state saved, paused and resumed.

## S3 — Fight (offline Runs playable end to end)

- ⬜ Fleet swap and skill reset for the fight, restored after it and after a crash.
- ⬜ Battle setup: full deployment, no retreat, 10-minute limit, opponent screen.
- ⬜ Wins, losses, Run end, Endless, abandon.

## S4 — Rewards

- ⬜ Credits at Run end.
- ⬜ Ghost Core item and its automated-ship captain.

## S5 — Server

- ⬜ `server/`: players, rulesets, Runs, matchmaking, checks, Rating, Ladder, limits, retention.
- ⬜ Backups, admin command, deployment to the VPS.

## S6 — Online play

- ⬜ Consent, name, token, rulesets, upload, opponents, results, network messages.
- ⬜ Ghost Earnings, Ladder screen, name reports.

## S7 — Shared station

- ⬜ Common menu in the Descent Relay, station move on load, mutual blocking.
- ⬜ Slay the Sector side (slay_the_sector#32).
- ⬜ `gca_prepareRemoval`.

## S8 — v0.1 release

- ⬜ Balance pass from playtests; privacy note; full smoke test with popular mods.
- ⬜ Manual check of the forum rules; Nexus staff approval before publishing there.
