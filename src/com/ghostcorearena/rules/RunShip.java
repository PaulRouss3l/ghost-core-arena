package com.ghostcorearena.rules;

import java.io.Serializable;

/** A ship the player owns in a Run. Saved with the Run. */
public final class RunShip implements Serializable {
    private static final long serialVersionUID = 1L;

    public int uid;
    public String hullId;
    public int stars = 1;
    /** False on the Bench. */
    public boolean active;
    public Officer officer;
}
