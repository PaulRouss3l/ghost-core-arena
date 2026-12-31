/**
 * The Run's rules, shared by the mod and the server (ADR 0002). Plain Java 17 with no game API, no
 * {@code java.io} beyond {@code Serializable} and no reflection, so the game's script loader accepts it.
 */
package com.ghostcorearena.rules;
