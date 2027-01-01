# ROADMAP — Ghost Core Arena

Each milestone is testable in game and ends with `./build.sh --strict` at 0 errors plus a
smoke-test list for the human tester. Design: `DESIGN.md`. Terms: `GLOSSARY.md`.

**Keep this file current**: when a feature lands, tick it and update the milestone status line.

Status legend: ⬜ planned · 🟡 code-complete, needs in-game test · ✅ verified in game.

**Current target: the in-game tests of S3, S4 and S6** (`SMOKE_TEST.md`), then S7's removal and S8. S1 is covered
by `./test.sh`.

## S0 — Scaffold

- ✅ Build/validate/run/release harness copied from Slay the Sector; tools vendored in `tools/`.
- ✅ Hello world: `[GhostCoreArena] Hello world: application loaded` (launch) and
  `... game loaded (newGame=…)` (new game / load) appear in `starsector.log`.

## S1 — Rules module

- 🟡 Shared Java 17 rules (`rules` package), no game API: Rarity, Shop, Merge, budget check, unit tests.
- 🟡 Bot Fleet generator; `./test.sh --sim` plays 20,000 bot Runs.

## S2 — Station and Run screen (offline)

- 🟡 Own station `gca_arena`, intel entry, dialog, faction choice, starting ship.
- 🟡 Two-column Run screen: buy, sell, Freeze, Reroll, XP, Bench, Merge, flagship.
- ✅ Run state saved, paused and resumed.
- 🟡 Income grows with the Shop Tier, and Star Levels make the ship itself stronger.
- 🟡 Run Pool: 6 hulls per Rarity for each Run, visible from the Run screen.

## S3 — Fight (offline Runs playable end to end)

- 🟡 Fleet swap and skill reset for the fight, restored after it and after a crash.
  Verified on a full Run (2027-01-01): fleet, officers, skills and credits intact. After a crash: not tested.
- 🟡 Battle setup: full deployment, no retreat, 10-minute limit, opponent screen.
- 🟡 Wins, losses, Run end, Endless, abandon.
- 🟡 Result screen after each fight: each ship's fate and damage on both sides, and the Run's record.

## S4 — Rewards

- 🟡 Credits at Run end. Verified for a won Run; not for a lost or abandoned one.
- 🟡 Ghost Core item and its automated-ship captain.

## S5 — Server

- 🟡 `server/`: players, rulesets, Runs, matchmaking, checks, Rating, Ladder, limits, retention.
  Covered by `server/gradle.sh test`.
- 🟡 Daily backup and admin command.
- ✅ Deployment to the VPS (`server/deploy.sh`): public at `https://arena.paulroussel.fr`.

## S6 — Online play

- 🟡 Consent, name, token, rulesets, upload, opponents, results, network messages. The network code is covered by
  `./test.sh --online`, against a real server.
- 🟡 Fight numbers sent with the result: odd wins flagged, damage per hull kept for the balance.
- 🟡 Ghost Earnings, Ladder screen, name reports.

## S7 — Shared station

Done early, before S3, except the parts marked ⬜.

- 🟡 Common menu in the Descent Relay, station move on load, Arena closed during a Slay the Sector Run.
- 🟡 Slay the Sector side (slay_the_sector#32), in its 0.5.5.
- 🟡 Slay the Sector closed during an Arena fight: always true, the fight never leaves the Arena's dialog.
- 🟡 `gca_prepareRemoval`: the save is stripped of the mod, and Ghost Cores become Beta Cores.

## S8 — v0.1 release

- ✅ Privacy note, in the README.
- 🟡 Leads for the balance: `./test.sh --hulls`, and the server's `balance` command from real fights.
- ⬜ Balance pass from playtests; full smoke test with popular mods.
- ⬜ Manual check of the forum rules; Nexus staff approval before publishing there.
