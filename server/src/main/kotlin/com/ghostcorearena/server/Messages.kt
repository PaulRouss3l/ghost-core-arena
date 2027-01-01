package com.ghostcorearena.server

import com.ghostcorearena.rules.HullFacts
import com.ghostcorearena.rules.Officer
import com.ghostcorearena.rules.Rarity
import com.ghostcorearena.rules.RunShip
import com.ghostcorearena.rules.ShopRules
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** What travels between the mod and the server. Unknown fields are ignored so that either side can add some. */
val JSON = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    encodeDefaults = true
}

/** Answered as {error, message}. The mod acts on [code]; [message] is for people. */
class ApiError(val status: Int, val code: String, message: String) : Exception(message)

@Serializable data class ErrorReply(val error: String, val message: String)

@Serializable data class NameRequest(val name: String)

@Serializable data class NewPlayer(val token: String, val player: Profile)

/** [rank] is missing until a Run has counted for the Rating. */
@Serializable data class Profile(val name: String, val rating: Int, val ratedRuns: Int, val rank: Int? = null)

@Serializable data class GhostWin(val beaten: String, val cycle: Int, val credits: Int, val at: Long)

/** [total] only grows: each save remembers how much of it was collected. */
@Serializable data class Earnings(val total: Long, val recent: List<GhostWin>)

@Serializable data class LadderRow(val rank: Int, val name: String, val rating: Int, val ratedRuns: Int)

@Serializable data class Ladder(val top: List<LadderRow>, val me: Profile)

@Serializable
data class Hull(
    val id: String,
    val baseId: String,
    val fleetPoints: Int,
    val deployPoints: Int,
    val rarity: Float,
    val ship: Boolean,
    val automated: Boolean,
    val tags: List<String> = emptyList(),
    val hints: List<String> = emptyList(),
    val variants: List<String> = emptyList(),
) {
    fun toFacts() = HullFacts(id, baseId, fleetPoints, deployPoints, rarity, ship, automated, tags.toSet(), hints.toSet(), variants)
}

@Serializable data class RulesetRequest(val fingerprint: String, val hulls: List<Hull>)

@Serializable data class PoolHull(val id: String, val variant: String, val rarity: Rarity, val dp: Int)

@Serializable data class Ruleset(val version: String, val shop: ShopNumbers, val hulls: List<PoolHull>)

/** The fields of [ShopRules], under the same names. */
@Serializable
data class ShopNumbers(
    val income: Int,
    val carryOver: Int,
    val rerollCost: Int,
    val benchSize: Int,
    val xpPerCycle: Int,
    val xpBought: Int,
    val xpCost: Int,
    val poolSize: Int,
    val poolFromFaction: Int,
    val price: List<Int>,
    val sell: List<Int>,
    val tierXp: List<Int>,
    val dpLimit: List<Int>,
    val offers: List<Int>,
    val odds: List<List<Int>>,
    /** Missing in the first versions of the numbers. */
    val tierIncome: List<Int> = tierXp.map { 0 },
) {
    fun toRules() = ShopRules(
        income, carryOver, rerollCost, benchSize, xpPerCycle, xpBought, xpCost, poolSize, poolFromFaction,
        price.toIntArray(), sell.toIntArray(), tierXp.toIntArray(), dpLimit.toIntArray(), tierIncome.toIntArray(), offers.toIntArray(),
        odds.map { it.toIntArray() }.toTypedArray(),
    )
}

/** [pool] is the Run Pool the game drew. */
@Serializable
data class RunRequest(
    val fingerprint: String,
    val version: String,
    val faction: String,
    val startingHull: String,
    val pool: List<String>,
)

enum class RunState {
    OPEN,

    /** 10 wins reached: the Rating has moved, and only Endless fights can follow. */
    WON,
    CLOSED,
}

/** [ratingChange] is missing until the Run has counted. */
@Serializable
data class RunReply(
    val id: String,
    val state: RunState,
    val rated: Boolean,
    val wins: Int,
    val losses: Int,
    val rating: Int,
    val ratingChange: Int? = null,
)

@Serializable data class FleetOfficer(val personality: String, val level: Int, val skills: List<String>) {
    fun toOfficer() = Officer().also {
        it.personality = personality
        it.level = level
        it.skills = ArrayList(skills)
    }
}

/** The variant is not sent: it is the ruleset's one for this hull. */
@Serializable data class FleetShip(val hull: String, val stars: Int, val officer: FleetOfficer? = null) {
    fun toRunShip() = RunShip().also {
        it.hullId = hull
        it.stars = stars
        it.active = true
        it.officer = officer?.toOfficer()
    }
}

/** Active ships only. [flagship] is an index in [ships]. */
@Serializable data class Fleet(val ships: List<FleetShip>, val flagship: Int)

@Serializable data class FleetRequest(val tier: Int, val fleet: Fleet)

@Serializable data class Ghost(val name: String, val rating: Int, val faction: String, val fleet: Fleet)

/**
 * Without a [ghost] the game builds a Bot Fleet. [won] is there when this fight is already decided, which happens
 * after a reload. [problems] says why the fleet was refused.
 */
@Serializable
data class FightReply(
    val ghost: Ghost? = null,
    val attempts: Int,
    val won: Boolean? = null,
    val problems: List<String> = emptyList(),
    val run: RunReply,
)

/** [attempt] is a random id made for each attempt, so that sending the same one twice counts once. */
@Serializable data class StartRequest(val attempt: String)

/** [bot]: the game fought a Bot Fleet, maybe because it never got the answer with the opponent drawn here. */
@Serializable data class ResultRequest(val won: Boolean, val bot: Boolean = false, val stats: FightStats? = null)

@Serializable data class Damage(val shield: Int, val armor: Int, val hull: Int, val emp: Int) {
    /** Without EMP, which does not wear a ship down. */
    fun total(): Long = shield.toLong() + armor + hull
}

/** What one ship did, its fighters included. [hardestHit] is the largest single hit it took. */
@Serializable
data class ShipStats(
    val hull: String,
    val stars: Int,
    val lost: Boolean,
    val hitpoints: Int,
    val hardestHit: Int,
    val dealt: Damage,
    val taken: Damage,
)

/** Ships in the order of their fleets. */
@Serializable data class FightStats(val seconds: Int, val timeUp: Boolean, val player: List<ShipStats>, val opponent: List<ShipStats>)
