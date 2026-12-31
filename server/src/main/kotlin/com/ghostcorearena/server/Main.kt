package com.ghostcorearena.server

import io.ktor.server.engine.embeddedServer
import io.ktor.server.netty.Netty
import org.slf4j.LoggerFactory
import java.nio.file.Files
import java.nio.file.Path
import java.time.Clock
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.system.exitProcess

/**
 * Without arguments: the server. With some: an admin command (see [Admin]), which may run next to the server.
 *
 * Settings, from the environment: GCA_DATA (folder, default "data"), GCA_PORT (8080), GCA_MIN_VERSION (oldest mod
 * version allowed).
 */
fun main(args: Array<String>) {
    val data = Path.of(System.getenv("GCA_DATA") ?: "data")
    Files.createDirectories(data)
    val db = Db(data.resolve("arena.db"))
    if (args.isNotEmpty()) {
        val ok = db.use { Admin(it, Players(it, Clock.systemUTC())).run(args.toList()) }
        exitProcess(if (ok) 0 else 1)
    }

    val log = LoggerFactory.getLogger("Main")
    val arena = Arena(db, data.resolve("backups"), System.getenv("GCA_MIN_VERSION") ?: "0.0.0")
    val timer = Executors.newSingleThreadScheduledExecutor { Thread(it, "maintenance").apply { isDaemon = true } }
    timer.scheduleWithFixedDelay({
        // An exception would stop the timer for good.
        try {
            arena.maintenance.run()
        } catch (e: Exception) {
            log.error("Maintenance failed", e)
        }
    }, 0, 1, TimeUnit.HOURS)

    val port = System.getenv("GCA_PORT")?.toInt() ?: 8080
    // Local only: Caddy adds HTTPS in front.
    val server = embeddedServer(Netty, port, "127.0.0.1") { arena.install(this) }
    log.info("Listening on 127.0.0.1:{}, numbers version {}", port, arena.rulesets.version)
    server.start(wait = true)
}
