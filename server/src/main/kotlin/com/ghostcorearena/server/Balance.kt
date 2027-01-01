package com.ghostcorearena.server

import java.util.Locale
import kotlin.math.sqrt

/**
 * Anonymous totals for balancing: how often each hull, faction and Star Level wins, and the damage of each hull. Kept when the fleets and the
 * players behind them are deleted, so nothing here may ever point to a player.
 */
class Balance(private val db: Db) {
    /** Which fleet is counted, and against whom. A person and an AI do not win as often, so they are never mixed. */
    enum class Side { PLAYER_VS_GHOST, GHOST_VS_PLAYER, PLAYER_VS_BOT }

    private enum class Kind { ALL, HULL, FACTION, STARS }

    fun count(version: String, side: Side, cycle: Int, faction: String, fleet: Fleet, won: Boolean) = db.tx {
        fun add(kind: Kind, id: String) = db.exec(
            "INSERT INTO tallies VALUES (?, ?, ?, ?, ?, 1, ?) " +
                "ON CONFLICT DO UPDATE SET fights = fights + 1, wins = wins + excluded.wins",
            version, side.name, cycle.coerceAtMost(LAST_CYCLE), kind.name, id, if (won) 1 else 0,
        )
        add(Kind.ALL, "")
        add(Kind.FACTION, faction)
        add(Kind.STARS, "${fleet.ships.maxOf { it.stars }}")
        fleet.ships.map { it.hull }.distinct().forEach { add(Kind.HULL, it) }
    }

    /** Adds what the ships of one fleet did in a fight. */
    fun damage(version: String, side: Side, cycle: Int, seconds: Int, ships: List<ShipStats>) = db.tx {
        for (s in ships) db.exec(
            "INSERT INTO damage VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO UPDATE SET ships = ships + 1, " +
                DAMAGE_SUMS.joinToString { "$it = $it + excluded.$it" },
            version, s.hull, s.stars, side.name, cycle.coerceAtMost(LAST_CYCLE), if (s.lost) 1 else 0, seconds,
            s.dealt.shield, s.dealt.armor, s.dealt.hull, s.dealt.emp, s.taken.shield, s.taken.armor, s.taken.hull, s.taken.emp,
        )
    }

    /** @param wanted a version of the numbers, or null for the newest */
    fun print(wanted: String?, out: (String) -> Unit): Boolean = db.tx {
        val versions = db.rows(
            "SELECT n.version, coalesce(sum(t.fights), 0) FROM numbers n LEFT JOIN tallies t ON t.version = n.version AND t.kind = 'ALL' " +
                "GROUP BY n.version ORDER BY n.created_at DESC, n.rowid DESC",
        ) { getString(1) to getInt(2) }
        val version = wanted ?: versions.firstOrNull()?.first
        if (versions.none { it.first == version }) {
            out("Unknown version of the numbers")
            return@tx false
        }
        out("Versions, newest first: " + versions.joinToString { "${it.first} (${it.second} fleets)" })
        out("Showing $version")

        out("\nWins per Cycle ($LAST_CYCLE and later together)")
        db.rows("SELECT side, cycle, fights, wins FROM tallies WHERE version = ? AND kind = 'ALL' ORDER BY side, cycle", version) {
            out(line("%-16s %3d %7d fleets %5.1f%%", getString(1), getInt(2), getInt(3), 100.0 * getInt(4) / getInt(3)))
        }
        for (kind in listOf(Kind.HULL, Kind.FACTION, Kind.STARS)) table(version!!, kind, out)
        out("\nEdge: wins above the average fleet of the same side and Cycle. * = more than chance alone explains.")
        damageTable(version!!, out)
        true
    }

    private fun damageTable(version: String, out: (String) -> Unit) {
        out(line("\n%-34s %5s %7s %6s %8s %8s", "DAMAGE", "Stars", "Ships", "Lost", "Dealt", "Took"))
        val rows = db.rows(
            "SELECT hull, stars, sum(ships) AS n, 100.0 * sum(lost) / sum(ships), " +
                "1.0 * sum(dealt_shield + dealt_armor + dealt_hull) / sum(ships) AS dealt, " +
                "1.0 * sum(taken_shield + taken_armor + taken_hull) / sum(ships) " +
                "FROM damage WHERE version = ? GROUP BY hull, stars HAVING n >= $MIN_FLEETS ORDER BY dealt DESC, hull, stars",
            version,
        ) { line("%-34s %5d %7d %5.1f%% %8.0f %8.0f", getString(1), getInt(2), getInt(3), getDouble(4), getDouble(5), getDouble(6)) }
        rows.forEach(out)
        out(if (rows.isEmpty()) "Nothing seen in $MIN_FLEETS ships yet" else "Averages per ship and fight, without EMP.")
    }

    private fun table(version: String, kind: Kind, out: (String) -> Unit) {
        val all = db.count("SELECT sum(fights) FROM tallies WHERE version = ? AND kind = 'ALL'", version)
        out(line("\n%-34s %7s %6s %6s %7s %6s", kind.name, "Fleets", "Share", "Wins", "Edge", "+/-"))
        val rows = db.rows(
            "SELECT t.id, sum(t.fights), sum(t.wins), sum(t.wins - 1.0 * t.fights * a.wins / a.fights) / sum(t.fights) AS edge " +
                "FROM tallies t JOIN tallies a ON a.version = t.version AND a.side = t.side AND a.cycle = t.cycle AND a.kind = 'ALL' " +
                "WHERE t.version = ? AND t.kind = ? GROUP BY t.id HAVING sum(t.fights) >= $MIN_FLEETS ORDER BY edge DESC, t.id",
            version, kind.name,
        ) {
            val fleets = getInt(2)
            val wins = getInt(3).toDouble() / fleets
            val edge = getDouble(4)
            val margin = 2 * sqrt(wins * (1 - wins) / fleets)
            line("%-34s %7d %5.1f%% %5.1f%% %+6.1f%% %5.1f%%%s", getString(1), fleets, 100.0 * fleets / all, 100 * wins,
                100 * edge, 100 * margin, if (kotlin.math.abs(edge) > margin) " *" else "")
        }
        rows.forEach(out)
        if (rows.isEmpty()) out("Nothing seen in $MIN_FLEETS fleets yet")
    }

    private fun line(format: String, vararg args: Any?) = String.format(Locale.ROOT, format, *args)

    private companion object {
        const val LAST_CYCLE = 20
        const val MIN_FLEETS = 30
        val DAMAGE_SUMS = listOf(
            "lost", "seconds", "dealt_shield", "dealt_armor", "dealt_hull", "dealt_emp", "taken_shield", "taken_armor", "taken_hull", "taken_emp",
        )
    }
}
