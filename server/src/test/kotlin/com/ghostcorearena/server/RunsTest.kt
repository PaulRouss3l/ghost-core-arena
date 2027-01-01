package com.ghostcorearena.server

import kotlin.math.roundToInt
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class RunsTest {
    @Test
    fun `honest fleets are never refused`() = test {
        repeat(40) { i ->
            val game = Game(player("Player $i"))
            repeat(12) { n ->
                val reply = game.send()
                assertEquals(emptyList(), reply.problems)
                assertTrue(reply.run.rated)
                game.result(n % 5 != 4)
            }
        }
    }

    @Test
    fun `the first player meets a bot, the second meets the first`() = test {
        val first = Game(player("First"))
        assertNull(first.send().ghost)
        val second = Game(player("Second"))
        val ghost = assertNotNull(second.send().ghost)
        assertEquals("First", ghost.name)
        assertEquals("hegemony", ghost.faction)
        assertEquals(first.fleetFor(1).fleet, ghost.fleet)
    }

    @Test
    fun `sending a fleet again changes nothing`() = test {
        Game(player("First")).send()
        val game = Game(player("Second"))
        val reply = game.send()
        Game(player("Third")).send()
        assertEquals(reply, arena.runs.fleet(game.player, game.id, 1, game.fleetFor(2)))
    }

    @Test
    fun `never the same player twice in a Run, never oneself`() = test {
        val other = Game(player("Other"))
        repeat(3) { other.play(true) }
        val me = player("Mia")
        Game(me, 5).send()
        val game = Game(me, 6)
        assertEquals("Other", game.play(true).ghost?.name)
        assertNull(game.play(true).ghost)
    }

    @Test
    fun `the closest ratings come first`() = test {
        Game(player("Far", 1900)).send()
        Game(player("Near", 1150)).send()
        repeat(25) { Game(player("Farther $it", 1950)).send() }
        assertEquals("Near", Game(player("Mia")).send().ghost?.name)
        // Anyone beats a bot.
        assertNotNull(Game(player("Beginner", 100)).send().ghost)
    }

    @Test
    fun `other mod sets and other Cycles never meet`() = test {
        val other = Game(player("Other"))
        other.send()
        db.exec("UPDATE fleets SET fingerprint = 'x'")
        assertNull(Game(player("Mia")).send().ghost)
        db.exec("UPDATE fleets SET fingerprint = ?, cycle = 2", Fixture.PRINT)
        assertNull(Game(player("Me too")).send().ghost)
    }

    @Test
    fun `Cycles come in order`() = test {
        val game = Game(player("Mia"))
        val fleet = game.fleetFor(1)
        assertRefused("wrong_cycle") { arena.runs.fleet(game.player, game.id, 2, fleet) }
        game.send()
        assertRefused("wrong_cycle") { arena.runs.fleet(game.player, game.id, 2, fleet) }
        assertRefused("wrong_cycle") { arena.runs.result(game.player, game.id, 2, true) }
        game.result(true)
        // Cycle 2 was fought without the server.
        assertEquals(2, arena.runs.result(game.player, game.id, 2, true).run.wins)
    }

    @Test
    fun `the first result is final`() = test {
        val game = Game(player("Mia"))
        game.play(false)
        val again = game.result(true)
        assertEquals(false, again.won)
        assertEquals(1, again.run.losses)
        assertEquals(0, again.run.wins)
    }

    @Test
    fun `a bot fought in the place of a ghost does not count for anyone`() = test {
        val owner = player("Owner")
        Game(owner).send()
        val game = Game(player("Mia"))
        assertNotNull(game.send().ghost)
        val reply = arena.runs.result(game.player, game.id, 1, false, bot = true)
        assertEquals(false, reply.won)
        assertNull(reply.ghost)
        assertEquals(0, arena.players.earnings(owner.id).total)
        repeat(2) { game.play(false) }
        // Only bots at the next Cycles: nobody else sent a fleet for them.
        assertEquals(1000.0, again(game.player).rating)
    }

    @Test
    fun `a fight can be started twice, then it is lost`() = test {
        val game = Game(player("Mia"))
        game.send()
        fun start(id: String) = arena.runs.attempt(game.player, game.id, 1, id)
        assertEquals(1, start("attempt-1").attempts)
        assertEquals(1, start("attempt-1").attempts)
        assertEquals(2, start("attempt-2").attempts)
        val third = start("attempt-3")
        assertEquals(false, third.won)
        assertEquals(1, third.run.losses)
        assertEquals(false, game.result(true).won)
    }

    @Test
    fun `someone else's Run cannot be touched`() = test {
        val game = Game(player("Mia"))
        val other = player("Other")
        assertRefused("unknown_run") { arena.runs.end(other, game.id) }
        assertRefused("unknown_run") { arena.runs.result(other, game.id, 1, true) }
    }

    @Test
    fun `a refused fleet makes no ghost and the Run no longer counts`() = test {
        Game(player("Ghost")).send()
        val game = Game(player("Cheat"))
        val honest = game.fleetFor(1)
        val ship = honest.fleet.ships.first()
        val reply = arena.runs.fleet(game.player, game.id, 1, honest.copy(fleet = Fleet(List(40) { ship }, 0)))
        assertTrue("OVER_DP_LIMIT" in reply.problems && "OVER_BUDGET" in reply.problems)
        assertFalse(reply.run.rated)
        assertEquals(1, db.count("SELECT count(*) FROM fleets"))
        assertEquals(1, db.count("SELECT count(*) FROM flags"))
        arena.runs.result(game.player, game.id, 1, true)
        // Later fleets are not stored either.
        game.cycle = 1
        assertEquals(emptyList(), game.send().problems)
        assertEquals(1, db.count("SELECT count(*) FROM fleets"))
        arena.runs.end(game.player, game.id)
        assertEquals(1000.0, again(game.player).rating)
    }

    @Test
    fun `an invented Run Pool is unrated`() = test {
        val game = Game(player("Cheat"))
        fun rated(r: RunRequest) = arena.runs.start(game.player, r).rated
        assertTrue(rated(game.request))
        assertFalse(rated(game.request.copy(pool = listOf(game.request.startingHull))))
        assertFalse(rated(game.request.copy(pool = Fixture.HULLS.map { it.id })))
        assertFalse(rated(game.request.copy(pool = game.request.pool + "nothing")))
        assertFalse(rated(game.request.copy(startingHull = "nothing")))
    }

    @Test
    fun `Rating moves at the third loss`() = test {
        repeat(3) { i -> Game(player("Ghost $i", 1000)).let { g -> repeat(3) { g.play(true) } } }
        val game = Game(player("Mia"))
        game.play(false)
        game.play(false)
        assertEquals(1000.0, again(game.player).rating)
        val last = game.play(false).run
        assertEquals(RunState.CLOSED, last.state)
        // Three losses against equals: 3 x 32 x (0 - 0.5).
        assertEquals(-48, last.ratingChange)
        assertEquals(952, last.rating)
        assertEquals(1, again(game.player).ratedRuns)
        assertRefused("run_closed") { arena.runs.result(game.player, game.id, 4, true) }
    }

    @Test
    fun `Rating moves at the tenth win and Endless does not count`() = test {
        repeat(12) { i -> Game(player("Ghost $i")).let { g -> repeat(12) { g.play(true) } } }
        val me = player("Mia")
        val change = 10 * 32 * 0.5
        val game = Game(me)
        repeat(9) { assertEquals(RunState.OPEN, game.play(true).run.state) }
        val won = game.play(true).run
        assertEquals(RunState.WON, won.state)
        assertEquals(change.roundToInt(), won.ratingChange)
        assertNotNull(game.play(false).ghost)
        val end = arena.runs.end(me, game.id)
        assertEquals(RunState.CLOSED, end.state)
        assertEquals(1000 + change, again(me).rating)
        assertEquals(1, again(me).ratedRuns)
    }

    @Test
    fun `experienced players move half as fast`() = test {
        val me = player("Mia")
        db.exec("UPDATE players SET rated_runs = 5 WHERE id = ?", me.id)
        val game = Game(again(me))
        assertEquals(-8, arena.runs.end(me, game.id).ratingChange)
    }

    @Test
    fun `beating stronger players pays more`() {
        assertEquals(0.5, Runs.expected(1200.0, 1200.0))
        assertEquals(0.909, Runs.expected(1400.0, 1000.0), 0.001)
        assertEquals(0.091, Runs.expected(1000.0, 1400.0), 0.001)
    }

    @Test
    fun `bots do not count`() = test {
        val game = Game(player("Mia"))
        repeat(3) { game.play(false) }
        assertEquals(1000.0, again(game.player).rating)
        assertEquals(0, again(game.player).ratedRuns)
    }

    @Test
    fun `giving up costs one loss, once`() = test {
        val game = Game(player("Mia"))
        assertEquals(-16, arena.runs.end(game.player, game.id).ratingChange)
        arena.runs.end(game.player, game.id)
        assertEquals(984.0, again(game.player).rating)
    }

    @Test
    fun `the owner of a ghost that wins is paid, up to 20 times a day`() = test {
        val owner = player("Owner")
        Game(owner).send()
        repeat(25) { Game(player("Beaten $it")).let { g -> g.send(); db.exec("UPDATE fights SET ghost_player = ?", owner.id); g.result(false) } }
        val e = arena.players.earnings(owner.id)
        assertEquals(20 * 500L, e.total)
        assertEquals(20, e.recent.size)
        assertEquals(0, e.recent.first().credits)
        assertEquals("Beaten 24", e.recent.first().beaten)
        assertEquals(1000.0, again(owner).rating)
        clock.days(1)
        arena.players.ghostWon(owner.id, owner.id, 1)
        assertEquals(21 * 500L, arena.players.earnings(owner.id).total)
    }

    @Test
    fun `a deleted player leaves nothing behind`() = test {
        val owner = player("Owner")
        Game(owner).play(false)
        val game = Game(player("Mia"))
        assertEquals("Owner", game.send().ghost?.name)
        arena.players.report(owner.id, game.player.id)
        arena.players.ghostWon(game.player.id, owner.id, 1)
        arena.players.delete(owner.id)
        for (t in listOf("reports", "ghost_wins")) assertEquals(0, db.count("SELECT count(*) FROM $t"), t)
        assertEquals(1, db.count("SELECT count(*) FROM fleets"))
        assertEquals(1, db.count("SELECT count(*) FROM runs"))
        // The fight goes on, as one against a bot.
        assertNull(game.result(false).ghost)
        repeat(2) { game.play(false) }
        assertEquals(1000.0, again(game.player).rating)
    }

    @Test
    fun `too many open Runs`() = test {
        val game = Game(player("Mia"))
        repeat(Runs.MAX_OPEN_RUNS - 1) { arena.runs.start(game.player, game.request) }
        assertRefused("too_many_runs") { arena.runs.start(game.player, game.request) }
    }
}
