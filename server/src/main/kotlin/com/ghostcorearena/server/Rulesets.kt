package com.ghostcorearena.server

import com.ghostcorearena.rules.HullOverride
import com.ghostcorearena.rules.Rarity
import com.ghostcorearena.rules.ShipPool
import com.ghostcorearena.rules.ShopRules
import org.slf4j.LoggerFactory
import java.io.ByteArrayOutputStream
import java.time.Clock
import java.util.zip.GZIPInputStream
import java.util.zip.GZIPOutputStream

/**
 * The hulls of each mod set, and the versions of our own numbers: the Shop's and the override table. A Run is
 * judged by the version it started with.
 */
class Rulesets(private val db: Db, private val clock: Clock, private val players: Players, shop: String, overrides: String) {
    private val log = LoggerFactory.getLogger("Rulesets")

    /** Version of our own numbers, for new Runs. What the game gets and sends back is [current]. */
    val version: String

    /** Both only depend on their key, so they are never stale. */
    private val shops = HashMap<String, ShopNumbers>()
    private val pools = object : LinkedHashMap<String, ShipPool>(16, 0.75f, true) {
        override fun removeEldestEntry(eldest: Map.Entry<String, ShipPool>) = size > 20
    }

    init {
        // Written again from the parsed values, so that a comment or a space does not make a new version.
        val numbers = JSON.encodeToString(JSON.decodeFromString<ShopNumbers>(shop).also { it.toRules() })
        val table = overrides.lines().map { it.trim() }.filter { it.isNotEmpty() && !it.startsWith("#") }.sorted().joinToString("\n")
        parseOverrides(table)
        version = sha256("$numbers\n$table").take(12)
        db.exec("INSERT OR IGNORE INTO numbers VALUES (?, ?, ?, ?)", version, numbers, table, clock.millis())
    }

    fun submit(player: Player, request: RulesetRequest): Ruleset {
        val hulls = checked(request)
        val facts = JSON.encodeToString(hulls)
        val hash = sha256(facts)
        return db.tx {
            val stored = db.one("SELECT facts_hash FROM rulesets WHERE fingerprint = ?", request.fingerprint) { getString(1) }
            if (stored != hash && ShipPool.build(hulls.map { it.toFacts() }, mapOf()).size() == 0) {
                throw ApiError(422, "no_ships", "No hull of this mod set can enter the Arena")
            }
            if (stored == null) {
                if (db.one("SELECT coalesce(sum(length(facts)), 0) FROM rulesets") { getLong(1) }!! > MAX_STORED) {
                    log.warn("No room for new mod sets")
                    throw ApiError(503, "server_full", "The Arena cannot take new mod sets for now")
                }
                db.exec("INSERT INTO rulesets VALUES (?, ?, ?, 0, ?)", request.fingerprint, hash, gzip(facts), clock.millis())
                log.info("New mod set {} with {} hulls", request.fingerprint.take(12), hulls.size)
            }
            db.exec("INSERT OR REPLACE INTO ruleset_votes VALUES (?, ?, ?)", request.fingerprint, player.id, hash)
            if (stored != null && stored != hash) {
                // Anyone can compute the fingerprint of a mod set and send false facts first, so the majority decides.
                fun votes(h: String) = db.count("SELECT count(*) FROM ruleset_votes WHERE fingerprint = ? AND facts_hash = ?", request.fingerprint, h)
                db.exec("UPDATE rulesets SET mismatches = mismatches + 1 WHERE fingerprint = ?", request.fingerprint)
                players.flag(player.id, "Other hull facts for mod set ${request.fingerprint.take(12)}: ${differences(request.fingerprint, hulls)}")
                if (votes(hash) > votes(stored)) {
                    db.exec("UPDATE rulesets SET facts_hash = ?, facts = ? WHERE fingerprint = ?", hash, gzip(facts), request.fingerprint)
                    log.warn("Mod set {} now has the facts that most players sent", request.fingerprint.take(12))
                }
            }
            reply(request.fingerprint)
        }
    }

    fun isKnown(fingerprint: String): Boolean =
        db.count("SELECT count(*) FROM rulesets WHERE fingerprint = ?", fingerprint) > 0

    /** Changes with our numbers and with the mod set's facts. Null when the server does not know this mod set. */
    fun current(fingerprint: String): String? =
        db.one("SELECT facts_hash FROM rulesets WHERE fingerprint = ?", fingerprint) { "$version-${getString(1).take(8)}" }

    private fun reply(fingerprint: String): Ruleset {
        val pool = pool(fingerprint, version)!!
        return Ruleset(current(fingerprint)!!, numbers(version), pool.hullIds().map { id ->
            pool.get(id).let { PoolHull(it.hullId, it.variantId, it.rarity, it.dp) }
        })
    }

    private fun numbers(version: String): ShopNumbers = shops.getOrPut(version) {
        JSON.decodeFromString(db.one("SELECT shop FROM numbers WHERE version = ?", version) { getString(1) }!!)
    }

    fun shop(version: String): ShopRules = db.tx { numbers(version).toRules() }

    /** The Ship Pool of a mod set, or null when the server does not know this mod set. */
    fun pool(fingerprint: String, version: String): ShipPool? = db.tx {
        val hash = db.one("SELECT facts_hash FROM rulesets WHERE fingerprint = ?", fingerprint) { getString(1) } ?: return@tx null
        db.exec("UPDATE rulesets SET used_at = ? WHERE fingerprint = ? AND used_at < ?", clock.millis(), fingerprint, clock.millis() - Players.DAY)
        pools.getOrPut("$hash $version") {
            val overrides = db.one("SELECT overrides FROM numbers WHERE version = ?", version) { getString(1) }!!
            ShipPool.build(facts(fingerprint).map { it.toFacts() }, parseOverrides(overrides))
        }
    }

    private fun facts(fingerprint: String): List<Hull> =
        JSON.decodeFromString(gunzip(db.one("SELECT facts FROM rulesets WHERE fingerprint = ?", fingerprint) { getBytes(1) }!!))

    private fun differences(fingerprint: String, sent: List<Hull>): String {
        val stored = facts(fingerprint).associateBy { it.id }
        val ids = sent.filter { stored[it.id] != it }.map { it.id } + (stored.keys - sent.map { it.id }.toSet())
        return "${ids.size} hulls, like ${ids.take(5)}"
    }

    /** The hulls in one order whatever order the game listed them in, so that equal mod sets give equal hashes. */
    private fun checked(request: RulesetRequest): List<Hull> {
        checkFingerprint(request.fingerprint)
        val hulls = request.hulls
        val ok = hulls.size in 1..MAX_HULLS && hulls.map { it.id }.toSet().size == hulls.size && hulls.all { h ->
            h.rarity.isFinite() && (listOf(h.id, h.baseId) + h.tags + h.hints + h.variants).all { t -> t.length in 1..MAX_TEXT && t.none { it.isISOControl() } }
        }
        if (!ok) throw ApiError(400, "bad_request", "Bad hull list")
        return hulls.map { it.copy(tags = it.tags.distinct().sorted(), hints = it.hints.distinct().sorted()) }.sortedBy { it.id }
    }

    private fun parseOverrides(table: String): Map<String, HullOverride> = table.lines().filter { it.isNotEmpty() }.associate { line ->
        val c = line.split(";")
        require(c.size == 3) { "Bad override: $line" }
        c[0] to if (c[1] == "EXCLUDE") HullOverride.excluded()
        else HullOverride.of(c[1].ifEmpty { null }?.let { Rarity.valueOf(it) }, c[2].ifEmpty { null })
    }

    companion object {
        /** Big mod lists have about 800. */
        private const val MAX_HULLS = 4_000
        /** Bytes of hull facts in the database: about 10,000 mod sets. */
        private const val MAX_STORED = 500_000_000L
        private const val MAX_TEXT = 200
        private val FINGERPRINT = Regex("[0-9a-f]{64}")

        fun checkFingerprint(s: String) {
            if (!FINGERPRINT.matches(s)) throw ApiError(400, "bad_request", "Bad fingerprint")
        }

        private fun gzip(s: String): ByteArray =
            ByteArrayOutputStream().also { out -> GZIPOutputStream(out).use { it.write(s.toByteArray()) } }.toByteArray()

        private fun gunzip(b: ByteArray): String = GZIPInputStream(b.inputStream()).use { it.readBytes().decodeToString() }
    }
}
