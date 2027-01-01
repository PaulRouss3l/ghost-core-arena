# Ghost Core Arena server

Kotlin + Ktor on Java 25, SQLite, behind Caddy. Design: `../docs/DESIGN.md` (Server, Opponents, Rating) and
ADR 0001 and 0002. The Shop and Rarity rules are the mod's own sources, compiled again in `rules/`.

## Work on it

- `./gradle.sh test`: all tests, on real database files. The first run downloads the JDK and Gradle into `../.cache`.
- `./gradle.sh run`: a local server on `http://127.0.0.1:8080`, data in `server/data`.
- Balance: edit `src/main/resources/shop.json` or `overrides.csv`, then deploy. This makes a new version of the
  numbers; Runs already started keep theirs. Also change `ShopRules.builtIn()` for the mod's offline copy.
- Database changes: add a migration at the end of the list in `Db.kt`, never edit one that has shipped.

## API

JSON, under `/v1`. Messages are in `Messages.kt`. Headers: `X-GCA-Version` (always) and
`Authorization: Bearer <token>` (all calls but the first). Errors are `{error, message}`.

| Call | Does |
|---|---|
| `POST /players` | Creates the player and returns the token, only this once |
| `GET`, `PATCH`, `DELETE /players/me` | Profile and rank, rename, delete everything |
| `GET /players/me/earnings` | Ghost Earnings: lifetime total and the last 20 wins |
| `POST /rulesets` | Takes the mod set's hull facts; returns the Ship Pool, the Shop's numbers and their version |
| `POST /runs` | Starts a Run with the Run Pool the game drew |
| `POST /runs/{id}/cycles/{n}/fleet` | Checks and records the fleet, returns the opponent. No `ghost`: the game builds a Bot Fleet |
| `POST /runs/{id}/cycles/{n}/start` | Counts an attempt; the third one loses the fight |
| `POST /runs/{id}/cycles/{n}/result` | The first one is final. Without a fleet before, or with `bot`, it counts as a bot fight. `stats` has what each ship did |
| `POST /runs/{id}/cycles/{n}/report` | Reports the opponent's name |
| `POST /runs/{id}/end` | Gives up, or stops after the 10th win |
| `GET /ladder` | Top 100 and the player's own rank |

Every call can be sent again safely after a lost answer, except `POST /players` and `POST /runs`, which would
make a second player or Run. An unused Run costs nothing.

The facts that most players sent for a mod set are the ones in use, because anyone can send false ones first. When
they change, games that have the old ones get `old_ruleset`.

Error codes the game must act on: `update_required` (426), `unknown_player` (401), `old_ruleset` and
`unknown_ruleset` (409, send the hulls again), `wrong_cycle` (409, an earlier result is missing), `run_closed` (409),
`too_many_requests` (429), `bad_name` (422, show the message).

## Admin

On the server: `docker exec ghost-core-arena-arena-1 /app/bin/arena-server help` lists the commands (balance, find,
reports, flags, rename, delete, drop-ruleset, ...). They work while the server runs.

### Balance

`balance` shows, for the newest version of the numbers or the one given, how often each hull, faction and highest Star
Level of a fleet wins. **Edge** is the one to read: it compares with the average fleet of the same side (player or Ghost
Fleet) and Cycle, because raw wins mostly tell when a hull shows up. Only trust the lines with a `*`, and remember
that many lines give a few false ones. All mod sets count together, and a few busy players can weigh a lot.

The last table has the average damage that each hull dealt and took per fight, by Star Level, and how often it was lost.
It mixes all Cycles, so compare hulls of the same size and price.

Each fight also keeps its own numbers (`fights.stats`, JSON) until its Run is deleted.

Only accepted fleets and fights that were played, with numbers that look right, count. The totals hold nothing about players, so they outlive the
fleets. Changing the numbers starts new totals.

### Cheating

`flags` lists wins that look odd: no numbers sent, other ships than the recorded fleets, enemies left alive before the time
limit, ships lost without damage, one hit of 100,000 or more (the console's `nuke` deals 500,000), or a whole fleet beaten
without a scratch. They stay out of the totals, but still count for the Rating: a mod could cause one, so a person decides.
The numbers come from the player's game, so this cannot catch someone who forges them.

## Deploy

`server/deploy.sh` runs the tests, builds here, sends the result and restarts the Arena only. Then it checks
`https://arena.paulroussel.fr/health` with TLS 1.2, which the game needs. `GCA_SSH_KEY` picks the ssh key.

The machine is Parresia's (`parresia.info`), with 2 GB of RAM: never build there.

- `/srv/ghost-core-arena`: `compose.yaml`, the build in `app/`, the database and backups in `data/`.
- HTTPS comes from Parresia's Caddy, which reads `/srv/caddy-sites/*.caddy` and reaches the Arena through the Docker
  network `edge`. Parresia's compose file creates that network. If Parresia is taken down, the Arena goes with it.
- The DNS zone `paulroussel.fr` is at Scaleway: `arena` is an `A` record to that machine. Do not add an `AAAA`: Docker
  hides IPv6 addresses there, so all those players would share one call limit.
- The container publishes no port and trusts Caddy's `X-Forwarded-For`. Never expose it directly.
- Logs: `docker logs ghost-core-arena-arena-1`. They hold no player address.

## Backups

The server writes `data/backups/arena-<date>.db` once per day and keeps 14. They stay on the machine: losing it
loses the Ladder, which is accepted for a game. To restore: `docker compose stop`, remove `arena.db-wal` and
`arena.db-shm`, put the backup in place of `arena.db`, `docker compose start`.

A deleted player stays in the backups until they are 14 days old; the privacy note must say so.
