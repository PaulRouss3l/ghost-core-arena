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
        val wrong = arena.rulesets.submit(me, RulesetRequest(Fixture.PRINT, Fixture.HULLS.map { it.copy(fleetPoints = 1) }))
        assertEquals(right, wrong)
        assertEquals(1, db.count("SELECT mismatches FROM rulesets"))
        assertEquals(1, db.count("SELECT count(*) FROM flags"))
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
