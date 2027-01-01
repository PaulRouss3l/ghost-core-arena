/**
 * Talks to the Arena server. No game API here, so that {@code ./test.sh --online} can run it against a real
 * server. The game's script loader blocks most of java.io, even in a catch clause (docs/API_NOTES.md).
 */
package com.ghostcorearena.net;
