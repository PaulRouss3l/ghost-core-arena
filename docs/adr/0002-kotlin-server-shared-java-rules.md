# Kotlin server in this repo, sharing a Java rules module with the mod

The mod must be Java 17, the JRE bundled with the game, but the server has no such limit. The server is
Kotlin + Ktor on Java 25 LTS with SQLite, in `server/`. The Shop and Rarity rules live in one small
Java module compiled for Java 17, used by both sides, because the mod needs them offline and the
server needs them to check uploads.

## Considered options

- Java everywhere: one language, but more verbose on the server for no gain in sharing.
- Go or TypeScript server: the rules would be written twice and could drift apart.
- A separate server repo: rules and API changes would need matching releases in two places.

## Consequences

- The shared module may not use Kotlin, the game API, or classes the game's script loader blocks.
- `server/` must stay out of the mod's release zip.
