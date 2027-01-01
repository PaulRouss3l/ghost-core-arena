package com.ghostcorearena.rules;

import java.io.Serializable;

/** One hull the Shop can offer, with its standard variant. Saved with the Run. */
public final class PoolShip implements Serializable {
    private static final long serialVersionUID = 1L;

    public final String hullId;
    public final String variantId;
    public final Rarity rarity;
    public final int dp;

    public PoolShip(String hullId, String variantId, Rarity rarity, int dp) {
        this.hullId = hullId;
        this.variantId = variantId;
        this.rarity = rarity;
        this.dp = dp;
    }
}
