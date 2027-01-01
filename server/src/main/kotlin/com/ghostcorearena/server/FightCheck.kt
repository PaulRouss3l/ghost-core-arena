package com.ghostcorearena.server

/**
 * Looks for fights that were not won by fighting, like with a console command. The numbers come from the player's
 * game, so a careful cheater can invent good ones: this only catches the careless, and decides nothing by itself.
 */
object FightCheck {
    enum class Problem {
        NO_STATS,

        /** Numbers that no game sends. */
        BAD_STATS,

        /** Not the ships that the server knows are in this fight. */
        OTHER_SHIPS,

        /** Won, although ships of the other side were left before the time limit, or none of one's own. */
        WON_WITHOUT_KILLS,

        /** Ships lost with little damage to their hull. */
        LOST_UNDAMAGED,

        /** One hit far above what any weapon does. */
        HUGE_HIT,

        /** A whole fleet beaten without a scratch, not even on a shield. */
        UNTOUCHED,
    }

    /** @param fleet, ghost what the server recorded, or null when it does not know */
    fun check(stats: FightStats?, won: Boolean, fleet: Fleet?, ghost: Fleet?): Set<Problem> {
        if (stats == null) return setOf(Problem.NO_STATS)
        if (!wellFormed(stats)) return setOf(Problem.BAD_STATS)
        return buildSet {
            if (!same(stats.player, fleet) || !same(stats.opponent, ghost)) add(Problem.OTHER_SHIPS)
            if (!won) return@buildSet
            val lost = stats.opponent.filter { it.lost }
            val beaten = lost.size == stats.opponent.size || (stats.timeUp && stats.seconds >= TIME_LIMIT - 5)
            if (!beaten || stats.player.all { it.lost }) add(Problem.WON_WITHOUT_KILLS)
            // Half of them, because a mod can change how one hull dies.
            if (lost.count { it.taken.hull < it.hitpoints / 2 } * 2 > lost.size) add(Problem.LOST_UNDAMAGED)
            if (stats.opponent.any { it.hardestHit >= HUGE_HIT }) add(Problem.HUGE_HIT)
            if (stats.opponent.size >= 3 && stats.player.all { it.taken.total() == 0L }) add(Problem.UNTOUCHED)
        }
    }

    private fun wellFormed(s: FightStats): Boolean {
        fun ok(d: Damage) = minOf(d.shield, d.armor, d.hull, d.emp) >= 0
        return s.seconds in 0..TIME_LIMIT + 5 && listOf(s.player, s.opponent).all { side ->
            side.size in 1..MAX_SHIPS && side.all {
                it.hull.length in 1..200 && it.stars in 1..3 && it.hitpoints >= 0 && it.hardestHit >= 0 && ok(it.dealt) && ok(it.taken)
            }
        }
    }

    private fun same(ships: List<ShipStats>, known: Fleet?): Boolean =
        known == null || ships.map { it.hull to it.stars } == known.ships.map { it.hull to it.stars }

    private const val TIME_LIMIT = 600
    private const val MAX_SHIPS = 200

    /** The strongest torpedoes do a few thousand, and the console's "nuke" 500,000. */
    private const val HUGE_HIT = 100_000
}
