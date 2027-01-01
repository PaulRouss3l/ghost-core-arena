package com.ghostcorearena.server

import java.security.MessageDigest
import java.security.SecureRandom
import java.sql.ResultSet
import java.time.Clock
import java.time.Duration
import java.util.Base64
import kotlin.math.roundToInt

class Player(val id: Long, val name: String, val rating: Double, val ratedRuns: Int)

/** Identity, Ladder, Ghost Earnings and moderation. */
class Players(private val db: Db, private val clock: Clock) {
    fun create(rawName: String): NewPlayer {
        val name = Names.clean(rawName)
        val token = randomId(32)
        val now = clock.millis()
        db.exec("INSERT INTO players (token_hash, name, created_at, seen_at) VALUES (?, ?, ?, ?)", sha256(token), name, now, now)
        return NewPlayer(token, Profile(name, START_RATING, 0))
    }

    /** The player with this token, or null. */
    fun find(token: String): Player? = db.tx {
        val now = clock.millis()
        val player = db.one("SELECT * FROM players WHERE token_hash = ?", sha256(token)) { player() } ?: return@tx null
        // Only used for retention, so there is no need to write at each call.
        db.exec("UPDATE players SET seen_at = ? WHERE id = ? AND seen_at < ?", now, player.id, now - HOUR)
        player
    }

    fun get(id: Long): Player? = db.one("SELECT * FROM players WHERE id = ?", id) { player() }

    private fun ResultSet.player() = Player(getLong("id"), getString("name"), getDouble("rating"), getInt("rated_runs"))

    fun profile(id: Long): Profile = db.tx {
        val p = get(id)!!
        val rank = if (p.ratedRuns == 0) null else 1 + db.count(
            "SELECT count(*) FROM players WHERE rated_runs > 0 AND (rating > ? OR (rating = ? AND id < ?))",
            p.rating, p.rating, p.id,
        )
        Profile(p.name, p.rating.roundToInt(), p.ratedRuns, rank)
    }

    fun rename(id: Long, rawName: String) {
        db.exec("UPDATE players SET name = ? WHERE id = ?", Names.clean(rawName), id)
    }

    /** Removes the player and everything that names them. Fights against their ghosts go on as bot fights. */
    fun delete(id: Long): Boolean = db.tx {
        db.exec("UPDATE fights SET ghost_rating = NULL WHERE ghost_player = ? AND won IS NULL", id)
        db.exec("DELETE FROM players WHERE id = ?", id) > 0
    }

    fun ladder(id: Long): Ladder = db.tx {
        val top = db.rows("SELECT * FROM players WHERE rated_runs > 0 ORDER BY rating DESC, id LIMIT 100") { player() }
        Ladder(top.mapIndexed { i, p -> LadderRow(i + 1, p.name, p.rating.roundToInt(), p.ratedRuns) }, profile(id))
    }

    /** One of this player's Ghost Fleets beat someone. */
    fun ghostWon(id: Long, beaten: Long, cycle: Int) = db.tx {
        val now = clock.millis()
        val day = now / DAY
        val paidToday = db.count("SELECT paid_wins FROM players WHERE id = ? AND paid_day = ?", id, day)
        val credits = if (paidToday < PAID_WINS_PER_DAY) CREDITS_PER_GHOST_WIN else 0
        if (credits > 0) {
            db.exec("UPDATE players SET earned = earned + ?, paid_day = ?, paid_wins = ? WHERE id = ?", credits, day, paidToday + 1, id)
        }
        db.exec("INSERT INTO ghost_wins VALUES (?, ?, ?, ?, ?)", id, beaten, cycle, credits, now)
    }

    fun earnings(id: Long): Earnings = db.tx {
        val recent = db.rows(
            "SELECT p.name, w.cycle, w.credits, w.at FROM ghost_wins w JOIN players p ON p.id = w.beaten_id " +
                "WHERE w.player_id = ? ORDER BY w.at DESC, w.rowid DESC LIMIT 20", id,
        ) { GhostWin(getString(1), getInt(2), getInt(3), getLong(4)) }
        Earnings(db.one("SELECT earned FROM players WHERE id = ?", id) { getLong(1) }!!, recent)
    }

    /** Leaves a note for the admin. It has no effect on the player. */
    fun flag(id: Long, reason: String) = db.tx {
        if (db.count("SELECT count(*) FROM flags WHERE player_id = ?", id) < MAX_FLAGS) {
            db.exec("INSERT INTO flags VALUES (?, ?, ?)", id, clock.millis(), reason.take(500))
        }
    }

    fun report(id: Long, reporter: Long) = db.tx {
        db.exec(
            "INSERT INTO reports SELECT id, ?, name, ? FROM players WHERE id = ? " +
                "ON CONFLICT DO UPDATE SET name = excluded.name, at = excluded.at",
            reporter, clock.millis(), id,
        )
    }

    companion object {
        const val START_RATING = 1000
        const val CREDITS_PER_GHOST_WIN = 500
        const val PAID_WINS_PER_DAY = 20
        private const val MAX_FLAGS = 50
        private val HOUR = Duration.ofHours(1).toMillis()
        val DAY = Duration.ofDays(1).toMillis()
    }
}

private val random = SecureRandom()

fun randomId(bytes: Int): String =
    Base64.getUrlEncoder().withoutPadding().encodeToString(ByteArray(bytes).also { random.nextBytes(it) })

fun sha256(s: String): String =
    MessageDigest.getInstance("SHA-256").digest(s.toByteArray()).toHexString()
