# API_NOTES — Ghost Core Arena

Verified Starsector 0.98a API facts and pitfalls relevant to this mod. Verify with
`~/.claude/skills/starsector-modding/scripts/api_lookup.py` before adding an entry.
See also the sister project's notes: `/home/ubik/localhost/perso/starsector/slay-the-sector/docs/API_NOTES.md`.

## Network (0.98a-RC8)

Full research: branch `research/mod-http`, `docs/research/mod-http.md`.

- The script loader also filters our jar. It allows `java.net.http`, threads and `java.util.concurrent`. It blocks by
  name `java.io.*` except a short list (`IOException`, `InputStream`, `Reader`...), `java.nio.file.File*`,
  `java.lang.reflect`, `java.util.prefs`, `javax.script`. Naming a blocked class in a catch clause is enough to fail,
  and only when that code runs. `./test.sh --online` checks the whole jar.
- LunaLib limits `HttpsURLConnection` to TLS 1.2 for the whole game. `HttpClient` with its own `SSLParameters` is not
  affected.
- No game API outside the game's thread: answers go through `net/Mailbox`, read by a transient script and by the
  dialog's `advance`.
- `readTextFileFromCommon` / `writeTextFileToCommon`: 1 MB at most, and the game adds `.data` to the name.
