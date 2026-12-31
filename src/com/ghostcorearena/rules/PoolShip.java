package com.ghostcorearena.rules;

/** One hull the Shop can offer, with its standard variant. */
public final class PoolShip {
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
