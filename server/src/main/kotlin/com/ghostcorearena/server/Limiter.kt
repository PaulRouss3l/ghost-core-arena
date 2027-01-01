package com.ghostcorearena.server

import java.time.Clock
import java.time.Duration

/** At most [max] calls per key in each window of time. Kept in memory: a restart forgets it. */
class Limiter(private val max: Int, window: Duration, private val clock: Clock) {
    private val windowMillis = window.toMillis()
    private val used = HashMap<String, Int>()
    private var current = 0L

    @Synchronized
    fun check(key: String) {
        val now = clock.millis() / windowMillis
        if (now != current) {
            used.clear()
            current = now
        }
        val n = used.merge(key, 1, Int::plus)!!
        if (n > max) throw ApiError(429, "too_many_requests", "Too many requests, try again later")
    }
}
