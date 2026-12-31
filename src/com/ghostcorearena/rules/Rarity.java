package com.ghostcorearena.rules;

/** A hull's class, from the most to the least common. */
public enum Rarity {
    COMMON, UNCOMMON, RARE, EPIC, LEGENDARY;

    /** This class raised by {@code steps}, capped at Legendary. */
    public Rarity up(int steps) {
        return values()[Math.min(LEGENDARY.ordinal(), ordinal() + steps)];
    }
}
