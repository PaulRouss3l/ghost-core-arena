package com.ghostcorearena.run;

import java.io.Serializable;
import java.util.ArrayList;

import com.ghostcorearena.rules.RunShip;

/** The fleet to fight this Run Cycle: plain data, saved with the Run so that a reload does not change it. */
public final class Opponent implements Serializable {
    private static final long serialVersionUID = 1L;

    public String name;
    public String factionId;
    /** Active ships only. */
    public ArrayList<RunShip> ships = new ArrayList<>();
    /** Uid of the flagship. */
    public int flagship;
}
