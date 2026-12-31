package com.ghostcorearena.run;

import java.io.Serializable;
import java.util.ArrayList;

import com.ghostcorearena.rules.ShopRules;
import com.ghostcorearena.rules.ShopState;

/** The Run in progress: plain data, saved in sector memory. */
public final class ArenaRun implements Serializable {
    private static final long serialVersionUID = 1L;

    public String factionId;
    public String startingHullId;
    public int wins;
    public int losses;
    /** State of the Run's random numbers; saved, so loading a save does not change the next Reroll. */
    public long randomState;
    /** The numbers this Run started with. */
    public ShopRules rules;
    /** Hull ids of the Run Pool, the only ones this Run's Shop sells. */
    public ArrayList<String> pool;
    public ShopState shop;
    /** Set once the fleet is locked, until the fight is over. */
    public Opponent opponent;
    /** The player went on after the 10th win. */
    public boolean endless;
}
