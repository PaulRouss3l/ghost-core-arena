package com.ghostcorearena.rules;

import java.io.Serializable;

/**
 * The Shop's numbers. The server sends them; {@link #builtIn()} is the offline copy. Tiers count from 1.
 * Saved with the Run, which keeps the numbers it started with.
 */
public final class ShopRules implements Serializable {
    private static final long serialVersionUID = 1L;

    public final int income;
    public final int carryOver;
    public final int rerollCost;
    public final int benchSize;
    public final int xpPerCycle;
    public final int xpBought;
    public final int xpCost;
    /** Hulls of each Rarity in a Run Pool, and how many of those places the Run's faction fills first. */
    public final int poolSize;
    public final int poolFromFaction;
    /** Per Rarity. */
    private final int[] price;
    private final int[] sell;
    /** Per Tier. */
    private final int[] tierXp;
    private final int[] dpLimit;
    /** Fragments per Cycle on top of {@link #income}. Null in Runs of the first test versions. */
    private final int[] tierIncome;
    private final int[] offers;
    /** Per Tier, then per Rarity, in percent. */
    private final int[][] odds;

    public ShopRules(int income, int carryOver, int rerollCost, int benchSize, int xpPerCycle, int xpBought,
                     int xpCost, int poolSize, int poolFromFaction, int[] price, int[] sell, int[] tierXp,
                     int[] dpLimit, int[] tierIncome, int[] offers, int[][] odds) {
        this.income = income;
        this.carryOver = carryOver;
        this.rerollCost = rerollCost;
        this.benchSize = benchSize;
        this.xpPerCycle = xpPerCycle;
        this.xpBought = xpBought;
        this.xpCost = xpCost;
        this.poolSize = poolSize;
        this.poolFromFaction = poolFromFaction;
        this.price = price.clone();
        this.sell = sell.clone();
        this.tierXp = tierXp.clone();
        this.dpLimit = dpLimit.clone();
        this.tierIncome = tierIncome.clone();
        this.offers = offers.clone();
        this.odds = new int[odds.length][];
        for (int i = 0; i < odds.length; i++) this.odds[i] = odds[i].clone();
        check();
    }

    private void check() {
        int classes = Rarity.values().length;
        int tiers = tierXp.length;
        require(income > 0 && carryOver >= 0 && rerollCost > 0 && benchSize >= 0 && xpPerCycle >= 0
                && xpBought > 0 && xpCost > 0, "amounts must be positive");
        require(poolFromFaction >= 0 && poolSize > 0 && poolFromFaction <= poolSize, "bad Run Pool size");
        require(price.length == classes && sell.length == classes, "one price and one sell value per Rarity");
        require(tiers > 0 && tierXp[0] == 0, "Tier 1 needs no XP");
        require(dpLimit.length == tiers && tierIncome.length == tiers && offers.length == tiers && odds.length == tiers, "one entry per Tier");
        for (int r = 0; r < classes; r++) {
            require(sell[r] >= 0 && sell[r] < price[r], "selling must lose Fragments");
        }
        for (int t = 0; t < tiers; t++) {
            require(tierIncome[t] >= (t == 0 ? 0 : tierIncome[t - 1]), "income must not shrink with the Tier");
            require(t == 0 || (tierXp[t] > tierXp[t - 1] && dpLimit[t] >= dpLimit[t - 1]), "Tiers must grow");
            require(dpLimit[t] > 0 && offers[t] > 0 && odds[t].length == classes, "bad Tier " + (t + 1));
            int sum = 0;
            for (int o : odds[t]) {
                require(o >= 0, "negative odds");
                sum += o;
            }
            require(sum == 100, "odds of Tier " + (t + 1) + " add up to " + sum);
        }
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException("Shop rules: " + message);
    }

    public static ShopRules builtIn() {
        return new ShopRules(10, 5, 1, 5, 2, 4, 4, 6, 2,
                new int[] {2, 3, 5, 7, 10},
                new int[] {1, 1, 2, 3, 5},
                new int[] {0, 4, 12, 24, 40, 60},
                new int[] {15, 25, 40, 60, 85, 120},
                new int[] {0, 0, 1, 2, 3, 4},
                new int[] {4, 4, 5, 5, 6, 6},
                new int[][] {
                    {70, 30, 0, 0, 0},
                    {50, 40, 10, 0, 0},
                    {35, 40, 20, 5, 0},
                    {20, 30, 30, 17, 3},
                    {10, 20, 30, 28, 12},
                    {5, 15, 25, 30, 25},
                });
    }

    public int tiers() {
        return tierXp.length;
    }

    public int tierAt(int xp) {
        int t = 1;
        while (t < tierXp.length && xp >= tierXp[t]) t++;
        return t;
    }

    public int xpFor(int tier) {
        return tierXp[tier - 1];
    }

    public int dpLimit(int tier) {
        return dpLimit[tier - 1];
    }

    /** Fragments at the start of a Cycle that opens at this Tier. */
    public int income(int tier) {
        return income + (tierIncome == null ? 0 : tierIncome[tier - 1]);
    }

    public int offers(int tier) {
        return offers[tier - 1];
    }

    public int odds(int tier, Rarity r) {
        return odds[tier - 1][r.ordinal()];
    }

    public int price(Rarity r) {
        return price[r.ordinal()];
    }

    /** What the copies in a ship of this Star Level cost: three times more per star. */
    public int copiesPrice(Rarity r, int stars) {
        return price(r) * copies(stars);
    }

    public int sellValue(Rarity r, int stars) {
        return sell[r.ordinal()] * copies(stars);
    }

    static int copies(int stars) {
        return stars == 1 ? 1 : stars == 2 ? 3 : 9;
    }
}
