package com.ghostcorearena.server

import org.slf4j.LoggerFactory
import java.nio.file.Files
import java.nio.file.Path
import java.time.Clock
import java.time.Duration
import java.time.LocalDate
import java.time.ZoneOffset
import kotlin.io.path.listDirectoryEntries
import kotlin.io.path.name

/** What the server does by itself, every hour. */
class Maintenance(private val db: Db, private val clock: Clock, private val runs: Runs, private val players: Players, private val backups: Path) {
    private val log = LoggerFactory.getLogger("Maintenance")

    fun run() {
        val now = clock.millis()
        fun ago(days: Long) = now - Duration.ofDays(days).toMillis()

        val closed = runs.closeIdle(ago(IDLE_RUN_DAYS))
        val fleets = db.exec("DELETE FROM fleets WHERE created_at < ?", ago(FLEET_DAYS))
        db.exec("DELETE FROM ghost_wins WHERE at < ?", ago(FLEET_DAYS))
        db.exec("DELETE FROM runs WHERE state = 'CLOSED' AND active_at < ?", ago(FLEET_DAYS))
        val gone = db.rows("SELECT id FROM players WHERE seen_at < ?", ago(PLAYER_DAYS)) { getLong(1) }
        gone.forEach { players.delete(it) }
        db.exec("DELETE FROM rulesets WHERE used_at < ?", ago(PLAYER_DAYS))
        db.exec("DELETE FROM rulesets WHERE used_at < ? AND fingerprint NOT IN (SELECT fingerprint FROM runs)", ago(UNUSED_RULESET_DAYS))
        if (closed + fleets + gone.size > 0) {
            log.info("Closed {} idle Runs, deleted {} old Ghost Fleets and {} inactive players", closed, fleets, gone.size)
        }
        backup()
    }

    /** One copy per day, the last 14 kept. */
    private fun backup() {
        val today = LocalDate.ofInstant(clock.instant(), ZoneOffset.UTC)
        val file = backups.resolve("arena-$today.db")
        Files.createDirectories(backups)
        if (Files.exists(file)) return
        // Written under another name first: a crash must not leave half a backup that looks complete.
        val partial = backups.resolve("partial.tmp")
        Files.deleteIfExists(partial)
        db.exec("VACUUM INTO ?", partial.toString())
        Files.move(partial, file)
        backups.listDirectoryEntries("arena-*.db").sortedByDescending { it.name }.drop(BACKUPS).forEach { Files.delete(it) }
        log.info("Backup written: {}", file.name)
    }

    private companion object {
        const val IDLE_RUN_DAYS = 15L
        const val FLEET_DAYS = 90L
        const val PLAYER_DAYS = 183L
        const val UNUSED_RULESET_DAYS = 14L
        const val BACKUPS = 14
    }
}
