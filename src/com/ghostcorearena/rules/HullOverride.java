package com.ghostcorearena.rules;

/** A server decision about one hull. It beats the formula. Null fields keep the formula's answer. */
public final class HullOverride {
    public final boolean exclude;
    public final Rarity rarity;
    public final String variantId;

    private HullOverride(boolean exclude, Rarity rarity, String variantId) {
        this.exclude = exclude;
        this.rarity = rarity;
        this.variantId = variantId;
    }

    public static HullOverride excluded() {
        return new HullOverride(true, null, null);
    }

    public static HullOverride of(Rarity rarity, String variantId) {
        return new HullOverride(false, rarity, variantId);
    }
}
