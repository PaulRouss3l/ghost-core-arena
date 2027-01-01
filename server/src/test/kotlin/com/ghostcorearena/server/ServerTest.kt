package com.ghostcorearena.server

import com.ghostcorearena.rules.Rarity
import org.junit.jupiter.api.assertThrows
import kotlin.io.path.listDirectoryEntries
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class ServerTest {
    @Test
    fun `names`() {
        for (ok in listOf("Bob", "Élodie Roy", "Jean-Luc O'Neil", "Captain 7", "Scunthorpe", "Grape", "Raccoon", "X.J. Starr")) {
            assertEquals(ok, Names.clean("  $ok "))
        }
        assertEquals("A b", Names.clean("A   b"))
        for (bad in listOf("", "ab", "x".repeat(21), "100%", "\$name", "a\nb<c", "123", "Admin", "N1gg3r", "f u c k", "Fück", "4dmin", "名前名前")) {
            assertRefused("bad_name") { println("$bad -> " + Names.clean(bad)) }
        }
    }

    @Test
    fun `the token is not stored`() = test {
        val token = arena.players.create("Mia").token
        assertNotNull(arena.players.find(token))
        assertNull(arena.players.find("$token "))
        assertEquals(0, db.count("SELECT count(*) FROM players WHERE token_hash = ?", token))
    }

    @Test
    fun `ladder`() = test {
        val ids = (0 until 105).map { player("Player $it", 1000 + it) }
        val me = player("Newcomer", 3000)
        assertEquals(emptyList(), arena.players.ladder(me.id).top)
        db.exec("UPDATE players SET rated_runs = 1 WHERE id <> ?", me.id)
        val ladder = arena.players.ladder(ids[2].id)
        assertEquals(100, ladder.top.size)
        assertEquals(LadderRow(1, "Player 104", 1104, 1), ladder.top.first())
        assertEquals(103, ladder.me.rank)
        assertNull(arena.players.ladder(me.id).me.rank)
    }

    @Test
    fun `same hulls in another order are the same mod set`() = test {
        val me = player("Mia")
        val a = arena.rulesets.submit(me, RulesetRequest(Fixture.PRINT, Fixture.HULLS.reversed().map { it.copy(tags = it.tags.reversed()) }))
        assertTrue(a.hulls.isNotEmpty())
        assertEquals(0, db.count("SELECT mismatches FROM rulesets"))
    }

    @Test
    fun `other facts for a known mod set are flagged and ignored`() = test {
        val me = player("Mia")
        val right = arena.rulesets.submit(me, RulesetRequest(Fixture.PRINT, Fixture.HULLS))
        val wrong = arena.rulesets.submit(arena.players.find(arena.players.create("Other").token)!!, RulesetRequest(Fixture.PRINT, Fixture.HULLS.map { it.copy(fleetPoints = 1) }))
        assertEquals(right, wrong)
        assertEquals(1, db.count("SELECT mismatches FROM rulesets"))
        assertEquals(1, db.count("SELECT count(*) FROM flags"))
    }

    @Test
    fun `false facts sent first give way to the majority`() = test {
        val print = "cd".repeat(32)
        val facts = RulesetRequest(print, Fixture.HULLS)
        fun newcomer(name: String) = arena.players.find(arena.players.create(name).token)!!
        val liar = newcomer("Liar")
        val lies = arena.rulesets.submit(liar, RulesetRequest(print, Fixture.HULLS.map { it.copy(deployPoints = 1) }))
        // Saying it again does not count twice.
        repeat(3) { arena.rulesets.submit(liar, RulesetRequest(print, Fixture.HULLS.map { it.copy(deployPoints = 1) })) }
        assertEquals(lies, arena.rulesets.submit(newcomer("Mia"), facts))
        val truth = arena.rulesets.submit(newcomer("Zoe"), facts)
        assertTrue(truth.hulls.any { it.dp > 1 })
        assertNotEquals(lies.version, truth.version)
        // The game that still has the false facts must ask again.
        val request = RunRequest(print, lies.version, "hegemony", lies.hulls.first().id, lies.hulls.map { it.id })
        assertRefused("old_ruleset") { arena.runs.start(liar, request) }
        arena.runs.start(liar, request.copy(version = truth.version))
    }

    @Test
    fun `mod sets that nobody plays are forgotten`() = test {
        player("Mia")
        clock.days(15)
        arena.maintenance.run()
        assertEquals(0, db.count("SELECT count(*) FROM rulesets"))
        Game(player("Zoe"))
        clock.days(15)
        arena.maintenance.run()
        assertEquals(1, db.count("SELECT count(*) FROM rulesets"))
    }

    @Test
    fun `mods name their factions as they like`() = test {
        val game = Game(player("Mia"))
        arena.runs.start(game.player, game.request.copy(faction = "Éternal Order (new)"))
        assertRefused("bad_request") { arena.runs.start(game.player, game.request.copy(faction = "a\nb")) }
    }

    @Test
    fun `no control characters reach the admin`() = test {
        val hulls = Fixture.HULLS.map { it.copy(id = it.id + "\u001b[2J") }
        assertRefused("bad_request") { arena.rulesets.submit(player("Mia"), RulesetRequest("cd".repeat(32), hulls)) }
    }

    @Test
    fun `new numbers do not touch the Runs already started`() = test {
        val game = Game(player("Mia"))
        val hull = game.fleetFor(1).fleet.ships.first().hull
        val later = arena(resource("shop.json").replace("\"income\": 10", "\"income\": 1"), "$hull;EXCLUDE;\n")
        assertNotEquals(arena.rulesets.version, later.rulesets.version)
        assertEquals(emptyList(), later.runs.fleet(game.player, game.id, 1, game.fleetFor(1)).problems)
        assertRefused("old_ruleset") { later.runs.start(game.player, game.request) }
        val sent = later.rulesets.submit(game.player, RulesetRequest(Fixture.PRINT, Fixture.HULLS))
        assertEquals(1, sent.shop.income)
        assertFalse(sent.hulls.any { it.id == hull })
    }

    @Test
    fun `a comment does not make a new version`() = test {
        assertEquals(arena.rulesets.version, arena(overrides = "# hello\n\n").rulesets.version)
        val other = arena(overrides = "onslaught;COMMON;\n")
        val sent = other.rulesets.submit(player("Mia"), RulesetRequest(Fixture.PRINT, Fixture.HULLS))
        assertEquals(Rarity.COMMON, sent.hulls.single { it.id == "onslaught" }.rarity)
    }

    @Test
    fun `idle Runs are closed, with a loss only if a fleet was sent`() = test {
        val untouched = Game(player("Reloaded"))
        val left = Game(player("Left"))
        left.send()
        clock.days(14)
        arena.maintenance.run()
        assertEquals(0, db.count("SELECT count(*) FROM runs WHERE state = 'CLOSED'"))
        clock.days(2)
        arena.maintenance.run()
        assertEquals(2, db.count("SELECT count(*) FROM runs WHERE state = 'CLOSED'"))
        assertEquals(1000.0, again(untouched.player).rating)
        assertEquals(984.0, again(left.player).rating)
    }

    @Test
    fun `old data goes away`() = test {
        val gone = Game(player("Gone"))
        gone.send()
        clock.days(91)
        arena.maintenance.run()
        assertEquals(0, db.count("SELECT count(*) FROM fleets"))
        assertEquals(1, db.count("SELECT count(*) FROM players"))
        clock.days(93)
        arena.maintenance.run()
        for (t in listOf("players", "runs", "fights", "rulesets")) assertEquals(0, db.count("SELECT count(*) FROM $t"), t)
    }

    @Test
    fun `one backup per day, 14 kept`() = test {
        player("Mia")
        repeat(16) {
            arena.maintenance.run()
            arena.maintenance.run()
            clock.days(1)
        }
        val files = folder.resolve("backups").listDirectoryEntries().sorted()
        assertEquals(14, files.size)
        Db(files.last()).use { assertEquals(1, it.count("SELECT count(*) FROM players")) }
    }

    @Test
    fun `totals for the balance`() = test {
        fun fights(side: String, kind: String = "ALL") =
            db.count("SELECT coalesce(sum(fights), 0) FROM tallies WHERE side = ? AND kind = ?", side, kind)
        fun wins(side: String) = db.count("SELECT coalesce(sum(wins), 0) FROM tallies WHERE side = ? AND kind = 'ALL'", side)
        val mia = Game(player("Mia"))
        mia.play(true)
        assertEquals(1, fights("PLAYER_VS_BOT"))
        assertEquals(1, wins("PLAYER_VS_BOT"))

        // A lost answer sent again does not count twice, and both fleets of a fight count.
        val zoe = Game(player("Zoe"))
        zoe.play(false)
        zoe.result(false)
        assertEquals(1, fights("PLAYER_VS_GHOST"))
        assertEquals(0, wins("PLAYER_VS_GHOST"))
        assertEquals(1, wins("GHOST_VS_PLAYER"))
        assertEquals(1, fights("GHOST_VS_PLAYER", "FACTION"))

        // Lost to interruptions: nobody fought.
        mia.send()
        repeat(3) { arena.runs.attempt(mia.player, mia.id, 2, "attempt-$it") }
        assertEquals(1, fights("PLAYER_VS_BOT"))

        arena.players.delete(mia.player.id)
        assertEquals(1, fights("PLAYER_VS_BOT"))
    }

    @Test
    fun `damage is kept for the balance, without who did it`() = test {
        val mia = Game(player("Mia"))
        mia.play(true)
        val ships = mia.stats(true).player.size
        assertEquals(ships, db.count("SELECT sum(ships) FROM damage WHERE side = 'PLAYER_VS_BOT'"))
        assertEquals(700 * ships, db.count("SELECT sum(dealt_shield) FROM damage"))
        assertEquals(1, db.count("SELECT count(*) FROM fights WHERE stats IS NOT NULL"))
        Game(player("Zoe")).play(true)
        assertEquals(ships, db.count("SELECT sum(lost) FROM damage WHERE side = 'GHOST_VS_PLAYER'"))
        arena.players.delete(mia.player.id)
        assertEquals(700 * ships, db.count("SELECT sum(dealt_shield) FROM damage WHERE side = 'PLAYER_VS_BOT'"))

        val out = mutableListOf<String>()
        repeat(30) { Balance(db).damage(arena.rulesets.version, Balance.Side.PLAYER_VS_BOT, 1, 60, listOf(mia.stats(false).player.first().copy(hull = "seen"))) }
        assertTrue(Admin(db, arena.players) { out += it }.run(listOf("balance")))
        assertEquals(listOf("seen", "1", "30", "100.0%", "1000", "2900"), out.single { it.startsWith("seen ") }.split(Regex(" +")))
    }

    @Test
    fun `odd wins are noted and stay out of the totals`() = test {
        fun flagOf(change: (FightStats) -> FightStats?): String? {
            db.exec("DELETE FROM flags")
            val before = db.count("SELECT coalesce(sum(fights), 0) FROM tallies")
            val game = Game(player("Player"))
            game.send()
            assertEquals(1, game.result(true, change(game.stats(true))).run.wins)
            return db.one("SELECT reason FROM flags") { getString(1) }.also {
                assertEquals(it != null, db.count("SELECT coalesce(sum(fights), 0) FROM tallies") == before)
            }
        }
        fun FightStats.opponents(change: (ShipStats) -> ShipStats) = copy(opponent = opponent.map(change))
        assertNull(flagOf { it })
        assertTrue("NO_STATS" in flagOf { null }!!)
        assertTrue("BAD_STATS" in flagOf { it.copy(seconds = -1) }!!)
        assertTrue("OTHER_SHIPS" in flagOf { it.copy(player = it.player + it.player) }!!)
        assertTrue("WON_WITHOUT_KILLS" in flagOf { s -> s.opponents { it.copy(lost = false) } }!!)
        assertNull(flagOf { s -> s.opponents { it.copy(lost = false) }.copy(seconds = 600, timeUp = true) })
        assertTrue("LOST_UNDAMAGED" in flagOf { s -> s.opponents { it.copy(taken = Damage(0, 0, 1, 0)) } }!!)
        assertTrue("HUGE_HIT" in flagOf { s -> s.opponents { it.copy(hardestHit = 500_000) } }!!)

        // A lost fight is no reason to suspect anyone.
        db.exec("DELETE FROM flags")
        val loser = Game(player("Loser"))
        loser.send()
        loser.result(false, null)
        assertEquals(0, db.count("SELECT count(*) FROM flags"))
    }

    @Test
    fun `a fleet beaten without a scratch is odd`() = test {
        val game = Game(player("Mia"))
        game.send()
        val stats = game.stats(true)
        val untouched = stats.copy(player = stats.player.map { it.copy(taken = Damage(0, 0, 0, 0)) })
        assertEquals(setOf(FightCheck.Problem.UNTOUCHED), FightCheck.check(untouched, true, null, null))
        assertEquals(emptySet(), FightCheck.check(untouched.copy(opponent = untouched.opponent.take(2)), true, null, null))
    }

    @Test
    fun `balance report`() = test {
        val version = arena.rulesets.version
        val balance = Balance(db)
        fun fleet(hull: String) = Fleet(listOf(FleetShip(hull, 1), FleetShip(hull, 2)), 0)
        // The strong hull only comes late, when everyone loses more: raw wins would hide it.
        repeat(100) { balance.count(version, Balance.Side.PLAYER_VS_BOT, 1, "hegemony", fleet("early"), it < 90) }
        repeat(100) { balance.count(version, Balance.Side.PLAYER_VS_BOT, 9, "hegemony", fleet("weak"), it < 20) }
        repeat(100) { balance.count(version, Balance.Side.PLAYER_VS_BOT, 9, "hegemony", fleet("strong"), it < 60) }
        val out = mutableListOf<String>()
        val admin = Admin(db, arena.players) { out += it }
        assertTrue(admin.run(listOf("balance")))
        fun row(hull: String) = out.single { it.startsWith("$hull ") }.split(Regex(" +"))
        assertEquals(listOf("strong", "100", "33.3%", "60.0%", "+20.0%", "9.8%", "*"), row("strong"))
        assertEquals("+0.0%", row("early")[4])
        assertEquals("-20.0%", row("weak")[4])
        assertTrue(admin.run(listOf("balance", version)))
        assertFalse(admin.run(listOf("balance", "nope")))
    }

    @Test
    fun `admin commands`() = test {
        val out = StringBuilder()
        val admin = Admin(db, arena.players) { out.appendLine(it) }
        val bad = player("Rude Name")
        arena.players.report(bad.id, player("Mia").id)
        assertTrue(admin.run(listOf("reports")))
        assertTrue("Rude Name" in out)
        assertFalse(admin.run(listOf("rename", "${bad.id}", "x")))
        assertTrue(admin.run(listOf("rename", "${bad.id}", "Nice Name")))
        assertEquals("Nice Name", again(bad).name)
        assertEquals(0, db.count("SELECT count(*) FROM reports"))
        assertTrue(admin.run(listOf("flags")) && admin.run(listOf("stats")) && admin.run(listOf("rulesets")) && admin.run(listOf("find", "nice")))
        assertTrue(admin.run(listOf("delete", "${bad.id}")))
        assertNull(arena.players.get(bad.id))
        assertFalse(admin.run(listOf("delete", "${bad.id}")))
        assertFalse(admin.run(listOf("nonsense")))
        assertTrue(admin.run(listOf("drop-ruleset", Fixture.PRINT)))
    }

    @Test
    fun `a failed call saves nothing`() = test {
        player("Mia")
        assertThrows<IllegalStateException> { db.tx { db.exec("DELETE FROM players"); db.tx { error("no") } } }
        assertEquals(1, db.count("SELECT count(*) FROM players"))
    }
}
