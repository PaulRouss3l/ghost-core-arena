package com.ghostcorearena.server

import java.text.Normalizer

/** The rules for player names. */
object Names {
    // Latin-1 letters only: the game's fonts have no others, and $ or % mean something in its texts.
    private val ALLOWED = Regex("[A-Za-z0-9\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u00FF ._'-]{3,20}")
    private val SWAPS = mapOf('0' to 'o', '1' to 'i', '3' to 'e', '4' to 'a', '5' to 's', '7' to 't', '8' to 'b')

    private val wholeWords: Set<String>
    private val anywhere: List<String>

    init {
        val lines = resource("blocked_words.txt").lines().filter { it.isNotBlank() && !it.startsWith("#") }
        wholeWords = lines.filter { it.startsWith("=") }.map { it.drop(1) }.toSet()
        anywhere = lines.filter { !it.startsWith("=") }
    }

    /** The name to store, or an error the player can read. */
    fun clean(raw: String): String {
        val name = Normalizer.normalize(raw, Normalizer.Form.NFC).trim().replace(Regex("\\s+"), " ")
        if (!ALLOWED.matches(name) || name.none { it.isLetter() }) {
            throw ApiError(422, "bad_name", "A name has 3 to 20 characters: letters, digits, spaces and . _ ' -")
        }
        if (isBlocked(name)) throw ApiError(422, "bad_name", "This name is not allowed")
        return name
    }

    private fun isBlocked(name: String): Boolean {
        val plain = Normalizer.normalize(name.lowercase(), Normalizer.Form.NFD)
            .map { SWAPS[it] ?: it }.joinToString("").replace(Regex("\\p{M}"), "")
        val words = plain.split(Regex("[^a-z]+"))
        val joined = words.joinToString("")
        return joined in wholeWords || words.any { it in wholeWords } || anywhere.any { it in joined }
    }
}

fun resource(name: String): String =
    checkNotNull(object {}.javaClass.getResource("/$name")) { "Missing resource $name" }.readText()
