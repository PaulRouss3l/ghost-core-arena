package com.ghostcorearena.server

import java.nio.file.Path
import java.sql.Connection
import java.sql.DriverManager
import java.sql.PreparedStatement
import java.sql.ResultSet
import java.util.concurrent.locks.ReentrantLock
import kotlin.concurrent.withLock

/** SQLite through one connection: calls wait for each other, which is plenty for this load. */
class Db(file: Path) : AutoCloseable {
    private val connection: Connection = DriverManager.getConnection("jdbc:sqlite:$file")
    private val lock = ReentrantLock()

    init {
        // The admin command opens the same file while the server runs, hence the timeout.
        for (p in listOf("busy_timeout = 10000", "journal_mode = WAL", "synchronous = NORMAL", "foreign_keys = ON")) {
            connection.createStatement().use { it.execute("PRAGMA $p") }
        }
        tx {
            val version = one("PRAGMA user_version") { getInt(1) }!!
            check(version <= MIGRATIONS.size) { "The database is newer than this server" }
            for (i in version until MIGRATIONS.size) {
                MIGRATIONS[i].split(";").filter { it.isNotBlank() }.forEach { exec(it) }
            }
            exec("PRAGMA user_version = ${MIGRATIONS.size}")
        }
    }

    /** Everything in the block is saved, or nothing when it throws. A nested call joins the outer one. */
    fun <T> tx(block: () -> T): T = lock.withLock {
        if (lock.holdCount > 1) return block()
        exec("BEGIN IMMEDIATE")
        try {
            block().also { exec("COMMIT") }
        } catch (e: Throwable) {
            exec("ROLLBACK")
            throw e
        }
    }

    /** Returns the number of rows changed. */
    fun exec(sql: String, vararg args: Any?): Int = lock.withLock {
        prepare(sql, args).use { if (it.execute()) 0 else it.updateCount }
    }

    fun <T> rows(sql: String, vararg args: Any?, read: ResultSet.() -> T): List<T> = lock.withLock {
        prepare(sql, args).use { s ->
            s.executeQuery().use { r -> buildList { while (r.next()) add(r.read()) } }
        }
    }

    fun <T> one(sql: String, vararg args: Any?, read: ResultSet.() -> T): T? = rows(sql, *args, read = read).firstOrNull()

    fun count(sql: String, vararg args: Any?): Int = one(sql, *args) { getInt(1) } ?: 0

    fun lastId(): Long = one("SELECT last_insert_rowid()") { getLong(1) }!!

    private fun prepare(sql: String, args: Array<out Any?>): PreparedStatement =
        connection.prepareStatement(sql).also { s -> args.forEachIndexed { i, a -> s.setObject(i + 1, a) } }

    override fun close() = lock.withLock { connection.close() }

    private companion object {
        /** Never edit one that has shipped: add another. */
        val MIGRATIONS = listOf(
            """
            CREATE TABLE players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_hash TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                rating REAL NOT NULL DEFAULT 1000,
                rated_runs INTEGER NOT NULL DEFAULT 0,
                earned INTEGER NOT NULL DEFAULT 0,
                paid_day INTEGER NOT NULL DEFAULT 0,
                paid_wins INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                seen_at INTEGER NOT NULL
            );
            CREATE INDEX players_ladder ON players (rating DESC, id) WHERE rated_runs > 0;

            CREATE TABLE flags (
                player_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                at INTEGER NOT NULL,
                reason TEXT NOT NULL
            );
            CREATE INDEX flags_player ON flags (player_id);

            CREATE TABLE reports (
                player_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                reporter_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                name TEXT NOT NULL,
                at INTEGER NOT NULL,
                PRIMARY KEY (player_id, reporter_id)
            );
            CREATE INDEX reports_reporter ON reports (reporter_id);

            CREATE TABLE numbers (
                version TEXT PRIMARY KEY,
                shop TEXT NOT NULL,
                overrides TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );

            CREATE TABLE rulesets (
                fingerprint TEXT PRIMARY KEY,
                facts_hash TEXT NOT NULL,
                facts BLOB NOT NULL,
                mismatches INTEGER NOT NULL DEFAULT 0,
                used_at INTEGER NOT NULL
            );

            CREATE TABLE runs (
                id TEXT PRIMARY KEY,
                player_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                fingerprint TEXT NOT NULL,
                version TEXT NOT NULL REFERENCES numbers,
                faction TEXT NOT NULL,
                starting_hull TEXT NOT NULL,
                pool TEXT NOT NULL,
                rated INTEGER NOT NULL,
                state TEXT NOT NULL DEFAULT 'OPEN',
                wins INTEGER NOT NULL DEFAULT 0,
                losses INTEGER NOT NULL DEFAULT 0,
                rating_change REAL,
                active_at INTEGER NOT NULL
            );
            CREATE INDEX runs_player ON runs (player_id);
            CREATE INDEX runs_active ON runs (active_at);

            CREATE TABLE fleets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                fingerprint TEXT NOT NULL,
                cycle INTEGER NOT NULL,
                rating REAL NOT NULL,
                faction TEXT NOT NULL,
                fleet TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX fleets_match ON fleets (fingerprint, cycle, id);
            CREATE INDEX fleets_player ON fleets (player_id);

            CREATE TABLE fights (
                run_id TEXT NOT NULL REFERENCES runs ON DELETE CASCADE,
                cycle INTEGER NOT NULL,
                ghost_id INTEGER REFERENCES fleets ON DELETE SET NULL,
                ghost_player INTEGER REFERENCES players ON DELETE SET NULL,
                ghost_rating REAL,
                problems TEXT NOT NULL DEFAULT '',
                attempts INTEGER NOT NULL DEFAULT 0,
                last_attempt TEXT,
                won INTEGER,
                PRIMARY KEY (run_id, cycle)
            );
            CREATE INDEX fights_ghost ON fights (ghost_id);
            CREATE INDEX fights_ghost_player ON fights (ghost_player);

            CREATE TABLE ghost_wins (
                player_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                beaten_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                cycle INTEGER NOT NULL,
                credits INTEGER NOT NULL,
                at INTEGER NOT NULL
            );
            CREATE INDEX ghost_wins_player ON ghost_wins (player_id, at);
            CREATE INDEX ghost_wins_beaten ON ghost_wins (beaten_id)
            """,
            """
            CREATE TABLE ruleset_votes (
                fingerprint TEXT NOT NULL REFERENCES rulesets ON DELETE CASCADE,
                player_id INTEGER NOT NULL REFERENCES players ON DELETE CASCADE,
                facts_hash TEXT NOT NULL,
                PRIMARY KEY (fingerprint, player_id)
            );
            CREATE INDEX ruleset_votes_player ON ruleset_votes (player_id)
            """,
            """
            ALTER TABLE fights ADD COLUMN fleet_id INTEGER REFERENCES fleets ON DELETE SET NULL;
            CREATE INDEX fights_fleet ON fights (fleet_id);
            CREATE TABLE tallies (
                version TEXT NOT NULL REFERENCES numbers,
                side TEXT NOT NULL,
                cycle INTEGER NOT NULL,
                kind TEXT NOT NULL,
                id TEXT NOT NULL,
                fights INTEGER NOT NULL,
                wins INTEGER NOT NULL,
                PRIMARY KEY (version, kind, id, side, cycle)
            ) WITHOUT ROWID
            """,
            """
            ALTER TABLE fights ADD COLUMN stats TEXT;
            CREATE TABLE damage (
                version TEXT NOT NULL REFERENCES numbers,
                hull TEXT NOT NULL,
                stars INTEGER NOT NULL,
                side TEXT NOT NULL,
                cycle INTEGER NOT NULL,
                ships INTEGER NOT NULL,
                lost INTEGER NOT NULL,
                seconds INTEGER NOT NULL,
                dealt_shield INTEGER NOT NULL,
                dealt_armor INTEGER NOT NULL,
                dealt_hull INTEGER NOT NULL,
                dealt_emp INTEGER NOT NULL,
                taken_shield INTEGER NOT NULL,
                taken_armor INTEGER NOT NULL,
                taken_hull INTEGER NOT NULL,
                taken_emp INTEGER NOT NULL,
                PRIMARY KEY (version, hull, stars, side, cycle)
            ) WITHOUT ROWID
            """,
        )
    }
}
