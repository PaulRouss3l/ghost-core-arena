package com.ghostcorearena.net;

import java.io.Serializable;

/** Something the server must learn: how a fight went, or that the player ended a Run. Saved until it is sent. */
public final class Report implements Serializable {
    private static final long serialVersionUID = 1L;

    public String runId;
    public int cycle;
    public boolean won;
    /** The opponent was a Bot Fleet, which does not count for the Rating. */
    public boolean bot;
    /** What each ship did, or null. */
    public FightStats stats;
    /** The Run ended by the player's choice. The other fields but {@link #runId} mean nothing then. */
    public boolean end;

    public static Report fight(String runId, int cycle, boolean won, boolean bot, FightStats stats) {
        Report r = new Report();
        r.runId = runId;
        r.cycle = cycle;
        r.won = won;
        r.bot = bot;
        r.stats = stats;
        return r;
    }

    public static Report end(String runId) {
        Report r = new Report();
        r.runId = runId;
        r.end = true;
        return r;
    }
}
