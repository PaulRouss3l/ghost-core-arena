package com.ghostcorearena.rules;

/** Why the Shop refuses an action. */
public enum Refusal {
    NO_OFFER,
    NO_FRAGMENTS,
    NO_ROOM,
    OVER_DP_LIMIT,
    LAST_ACTIVE_SHIP,
    NOT_ACTIVE,
    ALREADY_THERE,
    MAX_TIER,
    /** A Merge waits for the officer's personality. */
    MERGE_PENDING
}
