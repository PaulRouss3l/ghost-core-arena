package com.ghostcorearena.server

import java.time.Instant

/** Moderation from the command line. */
class Admin(private val db: Db, private val players: Players, private val print: (String) -> Unit = ::println) {
    fun run(args: List<String>): Boolean = try {
        db.tx { command(args) }
    } catch (e: ApiError) {
        print(e.message!!)
        false
    }

    private fun command(args: List<String>): Boolean = when (args[0] to args.size) {
        "balance" to 1, "balance" to 2 -> Balance(db).print(args.getOrNull(1), print)
        "stats" to 1 -> {
            for (t in listOf("players", "runs", "fights", "fleets", "rulesets")) print("$t: ${db.count("SELECT count(*) FROM $t")}")
            true
        }
        "find" to 2 -> {
            list("SELECT id, name, seen_at FROM players WHERE instr(lower(name), lower(?)) > 0 ORDER BY seen_at DESC LIMIT 50", args[1])
        }
        "reports" to 1 -> {
            list("SELECT p.id, p.name || ' (' || count(*) || ' reports, as ' || max(r.name) || ')', max(r.at) FROM reports r JOIN players p ON p.id = r.player_id GROUP BY p.id ORDER BY count(*) DESC LIMIT 50")
        }
        "flags" to 1 -> {
            list("SELECT p.id, p.name || ': ' || f.reason, f.at FROM flags f JOIN players p ON p.id = f.player_id ORDER BY f.at DESC LIMIT 50")
        }
        "rename" to 3 -> onPlayer(args[1]) {
            players.rename(it, args[2])
            db.exec("DELETE FROM reports WHERE player_id = ?", it)
        }
        "clear" to 2 -> onPlayer(args[1]) {
            db.exec("DELETE FROM reports WHERE player_id = ?", it)
            db.exec("DELETE FROM flags WHERE player_id = ?", it)
        }
        "delete" to 2 -> onPlayer(args[1]) { players.delete(it) }
        "rulesets" to 1 -> {
            db.rows("SELECT fingerprint, mismatches, used_at FROM rulesets ORDER BY used_at DESC LIMIT 50") {
                print("${getString(1)}  ${getInt(2)} mismatches  ${Instant.ofEpochMilli(getLong(3))}")
            }
            true
        }
        "drop-ruleset" to 2 -> {
            val n = db.exec("DELETE FROM rulesets WHERE fingerprint = ?", args[1])
            print(if (n > 0) "Dropped: the next game with this mod set sends it again" else "Unknown mod set")
            n > 0
        }
        else -> {
            print(USAGE)
            false
        }
    }

    private fun list(sql: String, vararg args: Any?): Boolean {
        // Some of this text comes from players, and control characters can take over a terminal.
        db.rows(sql, *args) { print("${getLong(1)}  ${getString(2).filterNot { it.isISOControl() }}  ${Instant.ofEpochMilli(getLong(3))}") }
        return true
    }

    private fun onPlayer(id: String, action: (Long) -> Unit): Boolean {
        val player = id.toLongOrNull()?.let { players.get(it) }
        if (player == null) {
            print("Unknown player id")
            return false
        }
        action(player.id)
        print("Done: ${player.id} ${player.name}")
        return true
    }

    private companion object {
        val USAGE = """
            stats                  how much of everything there is
            balance [version]      wins per hull, faction and Star Level, and damage per hull, for one version of the numbers
            find <text>            players whose name has this text
            reports                reported names
            flags                  latest refused fleets, odd wins and other oddities
            rename <id> <name>     change a name and clear its reports
            clear <id>             clear a player's reports and flags
            delete <id>            delete a player and everything about them
            rulesets               known mod sets
            drop-ruleset <print>   forget a mod set's hull facts, if the first ones sent were wrong
        """.trimIndent()
    }
}
