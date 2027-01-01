package com.ghostcorearena.server

import io.ktor.client.request.header
import io.ktor.client.request.request
import io.ktor.client.request.setBody
import io.ktor.client.statement.bodyAsText
import io.ktor.http.HttpMethod
import io.ktor.server.testing.ApplicationTestBuilder
import io.ktor.server.testing.testApplication
import java.time.Duration
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ApiTest {
    private class Answer(val status: Int, val body: String) {
        inline fun <reified T> read(): T = JSON.decodeFromString(body)
        val error get() = read<ErrorReply>().error
    }

    private fun http(block: suspend ApplicationTestBuilder.(Fixture) -> Unit) = Fixture().use { f ->
        testApplication {
            application { f.arena.install(this) }
            block(f)
        }
    }

    private suspend fun ApplicationTestBuilder.call(
        method: String, path: String, token: String? = null, body: String? = null, version: String? = "0.1.0", ip: String = "1.2.3.4",
    ): Answer {
        val r = client.request("/v1$path") {
            this.method = HttpMethod.parse(method)
            token?.let { header("Authorization", "Bearer $it") }
            version?.let { header("X-GCA-Version", it) }
            header("X-Forwarded-For", ip)
            body?.let { setBody(it) }
        }
        return Answer(r.status.value, r.bodyAsText())
    }

    private suspend fun ApplicationTestBuilder.join(name: String, ip: String = "1.2.3.4"): String =
        call("POST", "/players", body = """{"name":"$name"}""", ip = ip).also { assertEquals(201, it.status) }.read<NewPlayer>().token

    @Test
    fun `a whole Run`() = http { f ->
        val hulls = JSON.encodeToString(RulesetRequest(Fixture.PRINT, Fixture.HULLS))
        for ((i, name) in listOf("First", "Second").withIndex()) {
            val token = join(name)
            val rules = call("POST", "/rulesets", token, hulls).read<Ruleset>()
            assertEquals(f.arena.rulesets.current(Fixture.PRINT), rules.version)
            // The Run the game would have drawn. Its own Run on the server stays unused.
            val game = f.Game(f.arena.players.find(token)!!)
            val run = call("POST", "/runs", token, JSON.encodeToString(game.request)).also { assertEquals(201, it.status) }.read<RunReply>()
            for (n in 1..3) {
                val at = "/runs/${run.id}/cycles/$n"
                val fight = call("POST", "$at/fleet", token, JSON.encodeToString(game.fleetFor(n))).read<FightReply>()
                assertEquals(if (i == 1 && n == 1) "First" else null, fight.ghost?.name)
                assertEquals(1, call("POST", "$at/start", token, """{"attempt":"0123456789"}""").read<FightReply>().attempts)
                if (fight.ghost != null) assertEquals(204, call("POST", "$at/report", token).status)
                else assertEquals("not_found", call("POST", "$at/report", token).error)
                assertEquals(n, call("POST", "$at/result", token, """{"won":false}""").read<FightReply>().run.losses)
            }
            assertEquals("run_closed", call("POST", "/runs/${run.id}/cycles/4/result", token, """{"won":true}""").error)
            if (i == 1) {
                val ladder = call("GET", "/ladder", token).read<Ladder>()
                assertEquals(listOf("Second"), ladder.top.map { it.name })
                assertEquals(984, ladder.me.rating)
                assertEquals(1, ladder.me.rank)
            }
        }
    }

    @Test
    fun `the profile`() = http {
        val token = join("Mia")
        assertEquals(Profile("Mia", 1000, 0), call("GET", "/players/me", token).read<Profile>())
        assertEquals("You", call("PATCH", "/players/me", token, """{"name":"You"}""").read<Profile>().name)
        assertEquals("bad_name", call("PATCH", "/players/me", token, """{"name":"?"}""").error)
        assertEquals(0L, call("GET", "/players/me/earnings", token).read<Earnings>().total)
        assertEquals(204, call("DELETE", "/players/me", token).status)
        assertEquals(401, call("GET", "/players/me", token).status)
    }

    @Test
    fun `old versions are told to update`() = http {
        for (v in listOf("0.0.9", "junk", null)) assertEquals("update_required", call("GET", "/ladder", version = v).error)
        for (v in listOf("0.1.0", "0.10.0", "1.0.0-rc1")) assertEquals("unknown_player", call("GET", "/ladder", version = v).error)
    }

    @Test
    fun `bad requests`() = http {
        val token = join("Mia")
        for (body in listOf("", "{", "[]", "{}", """{"name":3}""", """{"won":"maybe"}""")) {
            assertEquals("bad_request", call("POST", "/runs/x/cycles/1/result", token, body).error, body)
        }
        assertEquals("bad_request", call("POST", "/runs/x/cycles/one/result", token, """{"won":true}""").error)
        assertEquals("unknown_run", call("POST", "/runs/x/cycles/1/result", token, """{"won":true}""").error)
        assertEquals("too_large", call("POST", "/runs", token, "x".repeat(64_001)).error)
        assertEquals("too_large", call("POST", "/rulesets", token, "x".repeat(1_000_001)).error)
        assertEquals("unknown_player", call("GET", "/players/me").error)
    }

    @Test
    fun `limits`() = http { f ->
        val token = join("Mia")
        repeat(4) { join("Mia") }
        assertEquals(429, call("POST", "/players", body = """{"name":"Sixth"}""").status)
        assertEquals("bad_name", call("POST", "/players", body = """{"name":"!"}""").error)
        join("Neighbour", ip = "1.2.3.5")
        // One home, two addresses.
        repeat(5) { join("Six", ip = "2001:db8:1:2::$it") }
        assertEquals(429, call("POST", "/players", body = """{"name":"Six"}""", ip = "2001:db8:1:2:ffff::1").status)

        repeat(60) { assertEquals(200, call("GET", "/players/me", token).status) }
        assertEquals("too_many_requests", call("GET", "/players/me", token).error)
        f.clock.forward(Duration.ofMinutes(1))
        assertEquals(200, call("GET", "/players/me", token).status)
        repeat(60) { assertEquals(401, call("GET", "/players/me", "guess-$it").status) }
        assertEquals(429, call("GET", "/players/me", "guess").status)
        f.clock.forward(Duration.ofHours(1))
        join("Later")
    }

    @Test
    fun `few hull lists per player`() = http { f ->
        val token = join("Mia")
        val hulls = JSON.encodeToString(RulesetRequest(Fixture.PRINT, Fixture.HULLS))
        repeat(10) { assertEquals(200, call("POST", "/rulesets", token, hulls).status) }
        assertEquals("too_many_requests", call("POST", "/rulesets", token, hulls).error)
        f.clock.forward(Duration.ofHours(1))
        assertEquals(200, call("POST", "/rulesets", token, hulls).status)
    }

    @Test
    fun `players of one address share a limit`() = http {
        val tokens = List(6) { i -> join("Player $i", ip = "9.9.9.$i") }
        for (t in tokens.take(5)) repeat(60) { assertEquals(200, call("GET", "/players/me", t).status) }
        assertEquals("too_many_requests", call("GET", "/players/me", tokens.last()).error)
        assertEquals(200, call("GET", "/players/me", tokens.last(), ip = "9.9.9.9").status)
    }

    @Test
    fun `a full mod list fits in the limit`() {
        val many = List(1500) { Hull("some_mod_hull_name_$it", "some_mod_hull_name_$it", 12, 20, 1f, true, false, listOf("base_bp", "rare_bp"), listOf("COMBAT"), List(4) { v -> "some_mod_hull_name_${v}_Standard" }) }
        assertTrue(JSON.encodeToString(RulesetRequest(Fixture.PRINT, many)).length < 1_000_000)
    }
}
