package com.ghostcorearena.server

import io.ktor.http.ContentType
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.server.application.Application
import io.ktor.server.application.ApplicationCall
import io.ktor.server.request.receiveChannel
import io.ktor.server.response.respondText
import io.ktor.server.routing.Route
import io.ktor.server.routing.delete
import io.ktor.server.routing.get
import io.ktor.server.routing.patch
import io.ktor.server.routing.post
import io.ktor.server.routing.route
import io.ktor.server.routing.routing
import io.ktor.utils.io.readBuffer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.io.readByteArray
import kotlinx.serialization.SerializationException
import org.slf4j.LoggerFactory
import java.net.Inet6Address
import java.net.InetAddress
import java.time.Clock
import java.time.Duration
import java.util.random.RandomGenerator

/** The server's parts, on one database. */
class Arena(
    db: Db,
    backups: java.nio.file.Path,
    private val minVersion: String = "0.0.0",
    clock: Clock = Clock.systemUTC(),
    random: RandomGenerator = java.security.SecureRandom(),
    shop: String = resource("shop.json"),
    overrides: String = resource("overrides.csv"),
) {
    val players = Players(db, clock)
    val rulesets = Rulesets(db, clock, players, shop, overrides)
    val runs = Runs(db, clock, random, players, rulesets)
    val maintenance = Maintenance(db, clock, runs, players, backups)

    private val perPlayer = Limiter(60, Duration.ofMinutes(1), clock)
    private val perAddress = Limiter(60, Duration.ofMinutes(1), clock)
    private val newPlayers = Limiter(5, Duration.ofHours(1), clock)
    private val newPlayersPerDay = Limiter(20, Duration.ofDays(1), clock)

    /** One address can hold many players, each with their own limit. */
    private val playersOfAddress = Limiter(300, Duration.ofMinutes(1), clock)

    /** Far more than anyone can play. Each of these calls leaves something in the database. */
    private val fights = Limiter(1000, Duration.ofDays(1), clock)
    private val newRuns = Limiter(100, Duration.ofDays(1), clock)

    /** The big messages: the game sends one after an update, not at each visit. */
    private val hullLists = Limiter(10, Duration.ofHours(1), clock)
    private val hullListsOfAddress = Limiter(30, Duration.ofHours(1), clock)

    /** Each one takes many times its size in memory while it is read. */
    private val readingHulls = Semaphore(2)

    /** Mod sets take room on the disk, so one address cannot invent many. */
    private val newModSets = Limiter(20, Duration.ofDays(1), clock)

    fun install(app: Application) {
        app.routing {
            get("/health") { call.respondText("ok") }
            route("/v1") {
                post("/players") {
                    call.answer {
                        checkVersion(call)
                        // Counted once the name is right, so that choosing one does not use up the limit.
                        perAddress.check(call.address())
                        val name = Names.clean(call.body<NameRequest>().name)
                        newPlayers.check(call.address())
                        newPlayersPerDay.check(call.address())
                        send(players.create(name), HttpStatusCode.Created)
                    }
                }
                me()
                post("/rulesets") {
                    call.answer {
                        val me = player(call)
                        hullLists.check("${me.id}")
                        hullListsOfAddress.check(call.address())
                        val bytes = call.bytes(1_000_000)
                        readingHulls.withPermit {
                            val request = parse<RulesetRequest>(bytes)
                            if (!rulesets.isKnown(request.fingerprint)) newModSets.check(call.address())
                            send(rulesets.submit(me, request))
                        }
                    }
                }
                get("/ladder") { call.answer { send(players.ladder(player(call).id)) } }
                post("/runs") {
                    call.answer {
                        val me = player(call)
                        newRuns.check("${me.id}")
                        send(runs.start(me, call.body()), HttpStatusCode.Created)
                    }
                }
                post("/runs/{run}/end") { call.answer { send(runs.end(player(call), call.run())) } }
                route("/runs/{run}/cycles/{cycle}") {
                    post("/fleet") { call.answer { send(runs.fleet(fighter(call), call.run(), call.cycle(), call.body())) } }
                    post("/start") {
                        call.answer { send(runs.attempt(player(call), call.run(), call.cycle(), call.body<StartRequest>().attempt)) }
                    }
                    post("/result") {
                        call.answer {
                            val result = call.body<ResultRequest>()
                            send(runs.result(fighter(call), call.run(), call.cycle(), result.won, result.bot, result.stats))
                        }
                    }
                    post("/report") {
                        call.answer {
                            runs.report(player(call), call.run(), call.cycle())
                            Reply(HttpStatusCode.NoContent, "")
                        }
                    }
                }
            }
        }
    }

    private fun Route.me() = route("/players/me") {
        get { call.answer { send(players.profile(player(call).id)) } }
        get("/earnings") { call.answer { send(players.earnings(player(call).id)) } }
        patch {
            call.answer {
                val me = player(call)
                players.rename(me.id, call.body<NameRequest>().name)
                send(players.profile(me.id))
            }
        }
        delete {
            call.answer {
                players.delete(player(call).id)
                Reply(HttpStatusCode.NoContent, "")
            }
        }
    }

    private fun fighter(call: ApplicationCall) = player(call).also { fights.check("${it.id}") }

    private fun player(call: ApplicationCall): Player {
        checkVersion(call)
        val token = call.request.headers[HttpHeaders.Authorization]?.removePrefix("Bearer ")
        val player = token?.let { players.find(it) }
        if (player == null) {
            perAddress.check(call.address())
            throw ApiError(401, "unknown_player", "Unknown player")
        }
        perPlayer.check("${player.id}")
        playersOfAddress.check(call.address())
        return player
    }

    private fun checkVersion(call: ApplicationCall) {
        val sent = parseVersion(call.request.headers["X-GCA-Version"].orEmpty())
        if (sent == null || compareValuesBy(sent, parseVersion(minVersion)!!, { it[0] }, { it[1] }, { it[2] }) < 0) {
            throw ApiError(426, "update_required", "Update Ghost Core Arena to version $minVersion or later to play online")
        }
    }

    private fun parseVersion(s: String): List<Int>? =
        Regex("(\\d{1,6})\\.(\\d{1,6})\\.(\\d{1,6}).*").matchEntire(s)?.groupValues?.drop(1)?.map { it.toInt() }
}

private class Reply(val status: HttpStatusCode, val body: String)

private inline fun <reified T> send(value: T, status: HttpStatusCode = HttpStatusCode.OK) = Reply(status, JSON.encodeToString(value))

private fun send(e: ApiError) = send(ErrorReply(e.code, e.message!!), HttpStatusCode.fromValue(e.status))

private const val BODY_MILLIS = 20_000L

private val log = LoggerFactory.getLogger("Api")

private suspend fun ApplicationCall.answer(block: suspend () -> Reply) {
    val reply = try {
        // The database blocks.
        withContext(Dispatchers.IO) { block() }
    } catch (e: ApiError) {
        send(e)
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        log.error("Request failed", e)
        send(ApiError(500, "server_error", "The Arena server failed"))
    }
    if (reply.body.isEmpty()) respondText("", status = reply.status)
    else respondText(reply.body, ContentType.Application.Json, reply.status)
}

private suspend fun ApplicationCall.bytes(max: Int): ByteArray {
    // Someone who sends one byte at a time must not keep the call open.
    val bytes = withTimeoutOrNull(BODY_MILLIS) { receiveChannel().readBuffer(max + 1L).readByteArray() }
        ?: throw ApiError(503, "too_slow", "The request took too long to arrive")
    if (bytes.size > max) throw ApiError(413, "too_large", "Request too large")
    return bytes
}

private inline fun <reified T> parse(bytes: ByteArray): T = try {
    JSON.decodeFromString(bytes.decodeToString())
} catch (_: SerializationException) {
    throw ApiError(400, "bad_request", "Bad request")
}

private suspend inline fun <reified T> ApplicationCall.body(): T = parse(bytes(64_000))

private fun ApplicationCall.run(): String = parameters["run"]!!

private fun ApplicationCall.cycle(): Int =
    parameters["cycle"]!!.toIntOrNull() ?: throw ApiError(400, "bad_request", "Bad Cycle")

/** Who to count a call against. Caddy is the only client, and sets the header itself. */
private fun ApplicationCall.address(): String {
    val ip = request.headers["X-Forwarded-For"]?.substringAfterLast(',')?.trim() ?: request.local.remoteAddress
    val address = try {
        InetAddress.ofLiteral(ip)
    } catch (_: IllegalArgumentException) {
        return ip
    }
    // One home gets a whole /64 in IPv6.
    return if (address is Inet6Address) address.address.copyOf(8).toHexString() else ip
}
