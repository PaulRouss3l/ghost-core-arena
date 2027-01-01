package com.ghostcorearena.server

import com.ghostcorearena.rules.FleetCheck
import com.ghostcorearena.rules.Rarity
import com.ghostcorearena.rules.RunGoal
import com.ghostcorearena.rules.ShipPool
import com.ghostcorearena.rules.ShopRules
import java.sql.ResultSet
import java.time.Clock
import java.util.random.RandomGenerator
import kotlin.math.pow
import kotlin.math.roundToInt

/**
 * Runs and their fights. Cycles come strictly in order: one is opened by its fleet, or by its result when the game
 * could not reach the server and fought a bot, and must be decided before the next.
 */
class Runs(
    private val db: Db,
    private val clock: Clock,
    private val random: RandomGenerator,
    private val players: Players,
    private val rulesets: Rulesets,
    private val balance: Balance = Balance(db),
) {
    private class Run(
        val id: String, val playerId: Long, val fingerprint: String, val version: String, val faction: String,
        val startingHull: String, val pool: List<String>, val rated: Boolean, val state: RunState, val wins: Int,
        val losses: Int, val ratingChange: Double?,
    )

    private class Fight(
        val cycle: Int, val fleetId: Long?, val ghostId: Long?, val ghostPlayer: Long?, val problems: List<String>, val attempts: Int,
        val lastAttempt: String?, val won: Boolean?,
    )

    fun start(player: Player, request: RunRequest): RunReply = db.tx {
        Rulesets.checkFingerprint(request.fingerprint)
        checkId(request.faction)
        val current = rulesets.current(request.fingerprint) ?: throw unknownRuleset()
        if (request.version != current) throw ApiError(409, "old_ruleset", "The Arena's numbers have changed")
        val version = rulesets.version
        val ships = rulesets.pool(request.fingerprint, version)!!
        if (db.count("SELECT count(*) FROM runs WHERE player_id = ? AND state <> 'CLOSED'", player.id) >= MAX_OPEN_RUNS) {
            throw ApiError(409, "too_many_runs", "Too many Runs in progress")
        }
        // Ids that are not in the pool are not worth storing: the Run is unrated anyway.
        val pool = request.pool.distinct().filter { ships.get(it) != null }
        val problems = startProblems(request, pool, ships, rulesets.shop(version))
        if (problems.isNotEmpty()) players.flag(player.id, "Run refused for Rating: $problems")
        val id = randomId(16)
        db.exec(
            "INSERT INTO runs (id, player_id, fingerprint, version, faction, starting_hull, pool, rated, active_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            id, player.id, request.fingerprint, version, request.faction,
            request.startingHull.take(200), pool.joinToString("\n"), problems.isEmpty(), clock.millis(),
        )
        reply(find(id)!!)
    }

    /** A smaller Run Pool than the real one would give easier Merges. */
    private fun startProblems(request: RunRequest, pool: List<String>, ships: ShipPool, rules: ShopRules): List<String> = buildList {
        val starting = ships.get(request.startingHull)
        if (starting == null || starting.rarity > Rarity.RARE || request.startingHull !in pool) add("BAD_STARTING_SHIP")
        val fullSize = Rarity.entries.all { r ->
            pool.count { ships.get(it).rarity == r } == minOf(rules.poolSize, ships.of(r).size)
        }
        if (!fullSize || pool.size != request.pool.size) add("BAD_RUN_POOL")
    }

    /** Records the fleet as a Ghost Fleet and draws the opponent. Sending it again gives the same answer. */
    fun fleet(player: Player, runId: String, cycle: Int, request: FleetRequest): FightReply = db.tx {
        val run = mine(player, runId)
        fight(run, cycle)?.let { return@tx reply(run, it) }
        checkOpen(run)
        checkNext(run, cycle)
        checkShape(request.fleet)

        val ships = rulesets.pool(run.fingerprint, run.version) ?: throw unknownRuleset()
        val problems = FleetCheck.check(
            request.fleet.ships.map { it.toRunShip() }, cycle, request.tier,
            ships.get(run.startingHull)?.rarity ?: Rarity.COMMON, rulesets.shop(run.version), ships.only(run.pool),
        ).map { it.name }
        val rated = run.rated && problems.isEmpty()
        if (problems.isNotEmpty()) players.flag(player.id, "Fleet refused at Cycle $cycle: $problems")

        val ghost = match(player, run, cycle)
        // Recorded after the draw. A player never meets their own fleets anyway.
        val recorded = if (!rated) null else {
            db.exec(
                "INSERT INTO fleets (player_id, fingerprint, cycle, rating, faction, fleet, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                player.id, run.fingerprint, cycle, player.rating, run.faction, JSON.encodeToString(request.fleet), clock.millis(),
            )
            db.lastId()
        }
        db.exec(
            "INSERT INTO fights (run_id, cycle, fleet_id, ghost_id, ghost_player, ghost_rating, problems) VALUES (?, ?, ?, ?, ?, ?, ?)",
            run.id, cycle, recorded, ghost?.id, ghost?.playerId, ghost?.rating, problems.joinToString(","),
        )
        db.exec("UPDATE runs SET rated = ?, active_at = ? WHERE id = ?", rated, clock.millis(), run.id)
        reply(find(run.id)!!, fight(run, cycle)!!)
    }

    private class Match(val id: Long, val playerId: Long, val rating: Double)

    private fun match(player: Player, run: Run, cycle: Int): Match? {
        for (window in RATING_WINDOWS) {
            val found = db.rows(
                "SELECT id, player_id, rating FROM fleets WHERE fingerprint = ? AND cycle = ? AND player_id <> ? " +
                    "AND rating BETWEEN ? AND ? " +
                    "AND player_id NOT IN (SELECT ghost_player FROM fights WHERE run_id = ? AND ghost_player IS NOT NULL) " +
                    "ORDER BY id DESC LIMIT 20",
                run.fingerprint, cycle, player.id, player.rating - window, player.rating + window, run.id,
            ) { Match(getLong(1), getLong(2), getDouble(3)) }
            if (found.isNotEmpty()) return found[random.nextInt(found.size)]
        }
        return null
    }

    /** A fight begins. It may be started twice; asking a third time loses it. */
    fun attempt(player: Player, runId: String, cycle: Int, attempt: String): FightReply = db.tx {
        if (attempt.length !in 8..64) throw ApiError(400, "bad_request", "Bad attempt id")
        val run = mine(player, runId)
        val fight = fight(run, cycle) ?: throw ApiError(409, "wrong_cycle", "Send the fleet of this Cycle first")
        if (fight.won != null || fight.lastAttempt == attempt) return@tx reply(run, fight)
        checkOpen(run)
        if (fight.attempts >= MAX_ATTEMPTS) {
            decide(run, fight, false)
        } else {
            db.exec("UPDATE fights SET attempts = attempts + 1, last_attempt = ? WHERE run_id = ? AND cycle = ?", attempt, run.id, cycle)
            db.exec("UPDATE runs SET active_at = ? WHERE id = ?", clock.millis(), run.id)
        }
        reply(find(run.id)!!, fight(run, cycle)!!)
    }

    /** The first result received is final; a later one gets that answer back. */
    fun result(player: Player, runId: String, cycle: Int, won: Boolean, bot: Boolean = false, stats: FightStats? = null): FightReply = db.tx {
        val run = mine(player, runId)
        var fight = fight(run, cycle)
        if (fight?.won == null) {
            checkOpen(run)
            if (fight == null) {
                checkNext(run, cycle)
                db.exec("INSERT INTO fights (run_id, cycle) VALUES (?, ?)", run.id, cycle)
                fight = fight(run, cycle)!!
            } else if (bot && fight.ghostPlayer != null) {
                // That player's fleet was never fought: no Rating, and no Ghost Earnings for them.
                db.exec("UPDATE fights SET ghost_id = NULL, ghost_player = NULL, ghost_rating = NULL WHERE run_id = ? AND cycle = ?", run.id, cycle)
                fight = fight(run, cycle)!!
            }
            record(player, run, fight, won, stats)
            decide(run, fight, won)
        }
        reply(find(run.id)!!, fight(run, cycle)!!)
    }

    private class Recorded(val faction: String, val fleet: Fleet)

    private fun recorded(fleetId: Long?): Recorded? = fleetId?.let {
        db.one("SELECT faction, fleet FROM fleets WHERE id = ?", it) { Recorded(getString(1), JSON.decodeFromString(getString(2))) }
    }

    /**
     * Keeps what happened in the fight, and adds it to the totals if nothing looks wrong. Only for fights that were
     * played: one lost to interruptions says nothing about the fleets.
     */
    private fun record(player: Player, run: Run, fight: Fight, won: Boolean, stats: FightStats?) {
        val own = recorded(fight.fleetId)
        val ghost = recorded(fight.ghostId)
        val problems = FightCheck.check(stats, won, own?.fleet, ghost?.fleet)
        if (stats != null && FightCheck.Problem.BAD_STATS !in problems) {
            db.exec("UPDATE fights SET stats = ? WHERE run_id = ? AND cycle = ?", JSON.encodeToString(stats), run.id, fight.cycle)
        }
        if (problems.isNotEmpty()) {
            if (won) {
                val details = stats?.let { " after ${it.seconds} s, hardest hit ${it.opponent.maxOfOrNull(ShipStats::hardestHit)}" }.orEmpty()
                players.flag(player.id, "Odd win at Cycle ${fight.cycle} against a ${if (fight.ghostPlayer == null) "bot" else "ghost"}: $problems$details")
            }
            return
        }
        // Without our own fleet, the Run may be a cheater's.
        if (own == null || stats == null) return
        fun count(fleet: Recorded, side: Balance.Side, won: Boolean, ships: List<ShipStats>) {
            balance.count(run.version, side, fight.cycle, fleet.faction, fleet.fleet, won)
            balance.damage(run.version, side, fight.cycle, stats.seconds, ships)
        }
        count(own, if (fight.ghostPlayer == null) Balance.Side.PLAYER_VS_BOT else Balance.Side.PLAYER_VS_GHOST, won, stats.player)
        if (ghost != null) count(ghost, Balance.Side.GHOST_VS_PLAYER, !won, stats.opponent)
    }

    private fun decide(run: Run, fight: Fight, won: Boolean) {
        val wins = run.wins + if (won) 1 else 0
        val losses = run.losses + if (won) 0 else 1
        db.exec("UPDATE fights SET won = ? WHERE run_id = ? AND cycle = ?", won, run.id, fight.cycle)
        val state = when {
            losses >= RunGoal.LOSSES -> RunState.CLOSED
            wins >= RunGoal.WINS -> RunState.WON
            else -> RunState.OPEN
        }
        db.exec("UPDATE runs SET wins = ?, losses = ?, state = ?, active_at = ? WHERE id = ?", wins, losses, state.name, clock.millis(), run.id)
        if (!won && fight.ghostPlayer != null) players.ghostWon(fight.ghostPlayer, run.playerId, fight.cycle)
        if (run.state == RunState.OPEN && state != RunState.OPEN) rate(run, abandoned = false)
    }

    /** Ends a Run early. Before the 10th win that costs one more loss, as if against an equal. */
    fun end(player: Player, runId: String): RunReply = db.tx {
        close(mine(player, runId), penalty = true)
        reply(find(runId)!!)
    }

    private fun close(run: Run, penalty: Boolean) {
        if (run.state == RunState.CLOSED) return
        db.exec("UPDATE runs SET state = 'CLOSED' WHERE id = ?", run.id)
        if (run.state == RunState.OPEN && penalty) rate(run, abandoned = true)
    }

    /**
     * Closes the Runs left alone for too long. One that never sent anything costs nothing: it is most often a Run
     * started before going back to an older save.
     */
    fun closeIdle(before: Long): Int {
        val idle = db.rows("SELECT id FROM runs WHERE state <> 'CLOSED' AND active_at < ?", before) { getString(1) }
        for (id in idle) db.tx {
            find(id)?.let { run -> close(run, penalty = db.count("SELECT count(*) FROM fights WHERE run_id = ?", id) > 0) }
        }
        return idle.size
    }

    private fun rate(run: Run, abandoned: Boolean) {
        if (!run.rated) return
        val player = players.get(run.playerId)!!
        var change = db.rows("SELECT ghost_rating, won FROM fights WHERE run_id = ? AND ghost_rating IS NOT NULL AND won IS NOT NULL", run.id) {
            (if (getBoolean(2)) 1.0 else 0.0) - expected(player.rating, getDouble(1))
        }
        if (abandoned) change = change + (0.0 - expected(player.rating, player.rating))
        // A Run against bots only says nothing about the player.
        if (change.isEmpty()) return
        val total = change.sum() * if (player.ratedRuns < FAST_RUNS) K_FAST else K
        db.exec("UPDATE players SET rating = rating + ?, rated_runs = rated_runs + 1 WHERE id = ?", total, player.id)
        db.exec("UPDATE runs SET rating_change = ? WHERE id = ?", total, run.id)
    }

    /** Reports the name of the Ghost Fleet's owner. */
    fun report(player: Player, runId: String, cycle: Int) = db.tx {
        val ghost = fight(mine(player, runId), cycle)?.ghostPlayer
            ?: throw ApiError(404, "not_found", "No player to report in this fight")
        players.report(ghost, player.id)
    }

    private fun reply(run: Run) = RunReply(
        run.id, run.state, run.rated, run.wins, run.losses, players.get(run.playerId)!!.rating.roundToInt(), run.ratingChange?.roundToInt(),
    )

    private fun reply(run: Run, fight: Fight): FightReply {
        val ghost = fight.ghostId?.let { id ->
            db.one("SELECT p.name, f.rating, f.faction, f.fleet FROM fleets f JOIN players p ON p.id = f.player_id WHERE f.id = ?", id) {
                Ghost(getString(1), getDouble(2).roundToInt(), getString(3), JSON.decodeFromString(getString(4)))
            }
        }
        return FightReply(ghost, fight.attempts, fight.won, fight.problems, reply(run))
    }

    private fun mine(player: Player, runId: String): Run =
        find(runId)?.takeIf { it.playerId == player.id } ?: throw ApiError(404, "unknown_run", "Unknown Run")

    private fun find(id: String): Run? = db.one("SELECT * FROM runs WHERE id = ?", id) {
        Run(
            getString("id"), getLong("player_id"), getString("fingerprint"), getString("version"), getString("faction"),
            getString("starting_hull"), getString("pool").split("\n"), getBoolean("rated"), RunState.valueOf(getString("state")),
            getInt("wins"), getInt("losses"), nullable { getDouble("rating_change") },
        )
    }

    private fun fight(run: Run, cycle: Int): Fight? =
        db.one("SELECT * FROM fights WHERE run_id = ? AND cycle = ?", run.id, cycle) {
            Fight(
                cycle, nullable { getLong("fleet_id") }, nullable { getLong("ghost_id") }, nullable { getLong("ghost_player") },
                getString("problems").split(",").filter { it.isNotEmpty() }, getInt("attempts"),
                getString("last_attempt"), nullable { getBoolean("won") },
            )
        }

    private fun <T> ResultSet.nullable(read: ResultSet.() -> T): T? = read().takeUnless { wasNull() }

    private fun checkOpen(run: Run) {
        if (run.state == RunState.CLOSED) throw ApiError(409, "run_closed", "This Run is over")
    }

    private fun checkNext(run: Run, cycle: Int) {
        // Undecided fights are not counted, so the next Cycle cannot open before the current one is decided.
        val next = run.wins + run.losses + 1
        if (cycle != next) throw ApiError(409, "wrong_cycle", "This Run is at Cycle $next")
    }

    private fun checkShape(fleet: Fleet) {
        val ok = fleet.ships.size <= MAX_SHIPS && fleet.flagship in fleet.ships.indices && fleet.ships.all { s ->
            s.hull.length <= 200 && (s.officer == null || (s.officer.personality in PERSONALITIES
                && s.officer.skills.distinct().size == s.officer.skills.size && s.officer.skills.all { ID.matches(it) }))
        }
        if (!ok) throw ApiError(400, "bad_request", "Bad fleet")
    }

    private fun checkId(id: String) {
        if (!ID.matches(id)) throw ApiError(400, "bad_request", "Bad id")
    }

    private fun unknownRuleset() = ApiError(409, "unknown_ruleset", "Send the hulls of this mod set first")

    companion object {
        const val MAX_ATTEMPTS = 2
        const val MAX_OPEN_RUNS = 20
        private const val MAX_SHIPS = 200
        private const val FAST_RUNS = 5
        private const val K_FAST = 32
        private const val K = 16
        private val RATING_WINDOWS = listOf(100.0, 200.0, 400.0, 1e9)
        private val PERSONALITIES = setOf("timid", "cautious", "steady", "aggressive", "reckless")
        /** Mods name their factions and skills as they like. */
        private val ID = Regex("[^\\p{Cntrl}]{1,100}")

        fun expected(mine: Double, theirs: Double): Double = 1 / (1 + 10.0.pow((theirs - mine) / 400))
    }
}
