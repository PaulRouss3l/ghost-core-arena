package com.ghostcorearena.rules;

import java.io.Serializable;
import java.util.ArrayList;

/** Everything the Shop remembers. Plain data, saved with the Run; change it through {@link Shop}. */
public final class ShopState implements Serializable {
    private static final long serialVersionUID = 1L;

    public int cycle;
    public int fragments;
    public int xp;
    public int nextUid = 1;
    /** Uid of the flagship. */
    public int flagship;
    /** Uid of the merged ship waiting for its officer, or 0. */
    public int pendingMerge;
    public ArrayList<RunShip> ships = new ArrayList<>();
    /** One entry per slot; null once sold. */
    public ArrayList<Offer> offers = new ArrayList<>();
}
