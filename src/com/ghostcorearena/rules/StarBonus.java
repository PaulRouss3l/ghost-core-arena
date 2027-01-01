package com.ghostcorearena.rules;

/**
 * What a Star Level adds to the ship itself, besides its officer, in percent. A merged ship costs three times more but
 * counts the same DP, so it must be clearly stronger than one copy.
 */
public final class StarBonus {
    private static final int[] TOUGHNESS = {0, 25, 60};
    private static final int[] DAMAGE = {0, 20, 50};

    private StarBonus() {}

    /** Hull, armor, flux capacity and flux dissipation. */
    public static int toughness(int stars) {
        return TOUGHNESS[stars - 1];
    }

    /** Damage of every weapon. */
    public static int damage(int stars) {
        return DAMAGE[stars - 1];
    }

    /** Rough worth of the ship compared with one copy, without its officer. */
    static double worth(int stars) {
        return (1 + toughness(stars) / 100.0) * (1 + damage(stars) / 100.0);
    }
}
