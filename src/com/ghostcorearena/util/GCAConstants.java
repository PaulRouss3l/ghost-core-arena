package com.ghostcorearena.util;

/** Every id the mod gives to the game. Saved ones must never change after release. */
public final class GCAConstants {
    private GCAConstants() {}

    /** Entity id and tag of our own station. */
    public static final String ARENA = "gca_arena";
    public static final String ARENA_TYPE = "gca_arena_station";
    public static final String CAMPAIGN_PLUGIN = "gca_campaign_plugin";
    /** Commodity: the reward for ten wins. */
    public static final String GHOST_CORE = "gca_ghost_core";
    /** Sector memory: the active Run. */
    public static final String MEM_RUN = "$gca_run";
    /** Sector memory: the real fleet and the player's skills, during a fight only. */
    public static final String MEM_SWAP = "$gca_swap";
    /** Memory of the opponent's fleet, never saved: the fight it belongs to. */
    public static final String MEM_FIGHT = "$gca_fight";
}
