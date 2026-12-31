package com.ghostcorearena.util;

/** Every id the mod gives to the game. Saved ones must never change after release. */
public final class GCAConstants {
    private GCAConstants() {}

    /** Entity id and tag of our own station. */
    public static final String ARENA = "gca_arena";
    public static final String ARENA_TYPE = "gca_arena_station";
    public static final String CAMPAIGN_PLUGIN = "gca_campaign_plugin";
    /** Sector memory: the active Run. */
    public static final String MEM_RUN = "$gca_run";
}
