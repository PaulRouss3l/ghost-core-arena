package com.ghostcorearena.server

import com.ghostcorearena.rules.BotPlayer
import com.ghostcorearena.rules.ShipPool
import org.junit.jupiter.api.assertThrows
import java.nio.file.Files
import java.nio.file.Path
import java.time.Clock
import java.time.Duration
import java.time.Instant
import java.time.ZoneOffset
import java.util.Random
import kotlin.test.assertEquals

class TestClock(var now: Instant = Instant.parse("2027-01-10T12:00:00Z")) : Clock() {
    override fun instant() = now
    override fun getZone() = ZoneOffset.UTC
    override fun withZone(zone: java.time.ZoneId?) = this

    fun forward(d: Duration) {
        now += d
    }

    fun days(n: Long) = forward(Duration.ofDays(n))
}

/** A server on a new database, with the vanilla hulls. */
class Fixture : AutoCloseable {
    val folder: Path = Files.createTempDirectory("arena-test")
    val clock = TestClock()
    val db = Db(folder.resolve("arena.db"))
    val arena = arena()

    fun arena(shop: String = resource("shop.json"), overrides: String = resource("overrides.csv")) =
        Arena(db, folder.resolve("backups"), "0.1.0", clock, Random(1), shop, overrides)

    fun player(name: String, rating: Int = 1000): Player {
        val token = arena.players.create(name).token
        val id = arena.players.find(token)!!.id
        db.exec("UPDATE players SET rating = ? WHERE id = ?", rating, id)
        arena.rulesets.submit(arena.players.get(id)!!, RulesetRequest(PRINT, HULLS))
        return arena.players.get(id)!!
    }

    fun again(p: Player) = arena.players.get(p.id)!!

    /** One Run played by a bot that follows the rules, as the mod would send it. */
    inner class Game(val player: Player, seed: Long = player.id) {
        private val ships = arena.rulesets.pool(PRINT, arena.rulesets.version)!!
        private val rules = arena.rulesets.shop(arena.rulesets.version)
        private val random = Random(seed)
        private val starting = ships.pickStartingShip(ships.hullIds(), random)
        private val pool: ShipPool = ships.drawForRun(starting, listOf(), rules, random)
        private val bot = BotPlayer(starting, rules, pool, listOf("helmsmanship", "target_analysis", "point_defense", "gunnery_implants", "combat_endurance"), random)
        val request = RunRequest(PRINT, arena.rulesets.current(PRINT)!!, "hegemony", starting.hullId, pool.hullIds())
        val id = arena.runs.start(player, request).id
        var cycle = 0

        fun fleetFor(n: Int): FleetRequest {
            val shop = bot.playTo(n)
            return FleetRequest(shop.tier(), Fleet(shop.active().map { s ->
                FleetShip(s.hullId, s.stars, s.officer?.let { FleetOfficer(it.personality, it.level, it.skills) })
            }, 0))
        }

        private var sent = Fleet(listOf(), 0)
        private var met: Fleet? = null

        fun send(): FightReply {
            val request = fleetFor(++cycle)
            return arena.runs.fleet(again(player), id, cycle, request).also {
                sent = request.fleet
                met = it.ghost?.fleet
            }
        }

        /** What an honest game reports: the losers lost everything. */
        fun stats(won: Boolean) = FightStats(120, false, ships(sent, !won), ships(met ?: BOTS, won))

        fun result(won: Boolean, stats: FightStats? = stats(won)): FightReply = arena.runs.result(player, id, cycle, won, stats = stats)

        fun play(won: Boolean): FightReply {
            send()
            return result(won)
        }
    }

    override fun close() {
        db.close()
        folder.toFile().deleteRecursively()
    }

    companion object {
        private val BOTS = Fleet(List(3) { FleetShip("lasher", 1) }, 0)

        private fun ships(fleet: Fleet, lost: Boolean) = fleet.ships.map {
            ShipStats(it.hull, it.stars, lost, 2000, 400, Damage(700, 200, 100, 50), Damage(600, 300, if (lost) 2000 else 100, 0))
        }

        val PRINT = "ab".repeat(32)

        val HULLS: List<Hull> = resource("vanilla_hulls.csv").lines()
            .filter { it.isNotBlank() && !it.startsWith("#") && !it.startsWith("id;") }.map { line ->
                val c = line.split(";")
                fun list(i: Int) = c[i].split(",").filter { it.isNotEmpty() }
                Hull(c[0], c[0], c[1].toInt(), c[2].toInt(), c[3].toFloat(), c[4].toBoolean(), c[5].toBoolean(), list(6), list(7), list(8))
            }
    }
}

fun test(block: Fixture.() -> Unit) = Fixture().use(block)

fun assertRefused(code: String, block: () -> Unit) = assertEquals(code, assertThrows<ApiError> { block() }.code)
