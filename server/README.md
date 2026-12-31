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
| `POST /runs/{id}/cycles/{n}/result` | The first one is final. Without a fleet before, it counts as a bot fight |
| `POST /runs/{id}/cycles/{n}/report` | Reports the opponent's name |
| `POST /runs/{id}/end` | Gives up, or stops after the 10th win |
| `GET /ladder` | Top 100 and the player's own rank |

Every call can be sent again safely after a lost answer, except `POST /players` and `POST /runs`, which would
make a second player or Run. An unused Run costs nothing.

Error codes the game must act on: `update_required` (426), `unknown_player` (401), `old_ruleset` and
`unknown_ruleset` (409, send the hulls again), `wrong_cycle` (409, an earlier result is missing), `run_closed` (409),
`too_many_requests` (429), `bad_name` (422, show the message).

## Admin

On the server, as the `arena` user and with the service's `GCA_DATA`. It can run next to the server:
`arena-server help` lists the commands (find, reports, flags, rename, delete, drop-ruleset, ...).

## Deploy

Not done yet; the files in `deploy/` have not been tried on a real machine.

1. `./gradle.sh installDist`, then copy `build/install/arena-server` to `/opt/arena/server`, and a Java 25 to
   `/opt/arena/jdk`.
2. Create the `arena` system user, install `deploy/arena-server.service`, start it.
3. Add `deploy/Caddyfile` to Caddy with the real domain, which must point to the machine.
4. Check `https://<domain>/health`, also with `curl --tls-max 1.2`: the game needs TLS 1.2.

The server listens on `127.0.0.1` only and trusts Caddy's `X-Forwarded-For`. Never expose its port directly.

## Backups

The server writes `backups/arena-<date>.db` in its data folder once per day and keeps 14. A second machine must
fetch them, for example with a daily `rsync -a <vps>:/var/lib/arena/backups/ <folder>/`. To restore: stop the
service, remove `arena.db-wal` and `arena.db-shm`, put the backup in place of `arena.db`, start it.

A deleted player stays in the backups until they are 14 days old; the privacy note must say so. Copies on the
second machine must follow the same limit.
