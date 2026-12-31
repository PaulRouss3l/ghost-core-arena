package com.ghostcorearena.rules;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;

/** Builds Bot Fleets by playing the Shop under the same rules as a player. */
public final class BotPlayer {
    private static final String[] PERSONALITIES = {"steady", "aggressive", "aggressive", "reckless", "cautious"};
    private static final int MAX_ACTIONS = 60;

    private final Shop shop;
    private final ShopRules rules;
    private final List<String> skillIds;
    private final Random random;
    /** Share of the DP Limit in use from which this bot pays for the next Tier. */
    private final float tierEagerness;
    /** Above 1, one big ship is worth more to this bot than several small ones of the same total DP. */
    private final double tasteForBigShips;

    public BotPlayer(PoolShip startingShip, ShopRules rules, ShipPool pool, List<String> skillIds, Random random) {
        this.shop = Shop.start(startingShip, rules, pool, random);
        this.rules = rules;
        this.skillIds = skillIds;
        this.random = random;
        this.tierEagerness = 0.6f + 0.35f * random.nextFloat();
        this.tasteForBigShips = 1.0 + 0.4 * random.nextDouble();
    }

    public Shop shop() {
        return shop;
    }

    /** Plays Shop visits up to and including this Cycle's, and leaves the fleet ready to fight. */
    public Shop playTo(int cycle) {
        if (shop.state().cycle == 1) visit();
        while (shop.state().cycle < cycle) {
            shop.nextCycle();
            visit();
        }
        return shop;
    }

    private void visit() {
        for (int i = 0; i < MAX_ACTIONS; i++) {
            arrange();
            if (buyBest()) continue;
            if (wantsTier() && shop.whyNotBuyXp() == null) {
                shop.buyXp();
                continue;
            }
            // Fragments that carry over are not lost, so only the rest goes into Rerolls.
            if (shop.state().fragments <= rules.carryOver || shop.whyNotReroll() != null) break;
            shop.reroll();
        }
        arrange();
    }

    private boolean wantsTier() {
        return shop.activeDp() >= tierEagerness * shop.dpLimit();
    }

    private boolean buyBest() {
        int best = -1;
        float bestScore = 0f;
        for (int i = 0; i < shop.state().offers.size(); i++) {
            if (shop.whyNotBuy(i) != null) continue;
            float score = score(shop.state().offers.get(i));
            if (score > bestScore) {
                best = i;
                bestScore = score;
            }
        }
        if (best < 0) return false;
        shop.buy(best);
        if (shop.pendingMerge() != null) {
            shop.chooseOfficer(PERSONALITIES[random.nextInt(PERSONALITIES.length)], skillIds);
        }
        return true;
    }

    /** Merges first, then ships that fit, then copies and upgrades worth a Bench slot. 0 = not wanted. */
    private float score(Offer o) {
        PoolShip p = shop.info(o.hullId);
        if (shop.completesMerge(o.hullId)) return 1000f + p.dp;
        if (shop.activeDp() + p.dp <= shop.dpLimit()) return 100f + p.dp;
        int free = rules.benchSize - shop.bench().size();
        if (shop.copies(o.hullId, 1) > 0 && free > 0) return 50f + p.dp;
        return free > 1 && toSellFor(p.dp, power(p.dp, 1)) != null ? 10f + p.dp : 0f;
    }

    /** Fills the DP Limit from the Bench, then swaps weak ships for stronger ones waiting there. */
    private void arrange() {
        boolean changed = true;
        while (changed) {
            changed = false;
            for (RunShip s : shop.bench()) {
                if (shop.whyNotActivate(s) == null) {
                    shop.toFleet(s);
                    changed = true;
                    continue;
                }
                List<RunShip> sold = toSellFor(shop.info(s.hullId).dp, power(s));
                if (sold == null) continue;
                for (RunShip old : sold) shop.sell(old);
                shop.toFleet(s);
                changed = true;
            }
        }
    }

    /**
     * The weakest active ships to sell so that a ship of this DP fits. Null when they are worth more to the
     * bot than the new ship. Pairs are kept: they are on their way to a Merge.
     */
    private List<RunShip> toSellFor(int dp, double worth) {
        List<RunShip> active = shop.active();
        List<RunShip> candidates = new ArrayList<>();
        for (RunShip s : active) if (shop.copies(s.hullId, s.stars) == 1) candidates.add(s);
        candidates.sort(Comparator.comparingDouble(this::power));
        List<RunShip> sold = new ArrayList<>();
        int room = shop.dpLimit() - shop.activeDp();
        double lost = 0;
        for (RunShip s : candidates) {
            if (room >= dp) break;
            sold.add(s);
            room += shop.info(s.hullId).dp;
            lost += power(s);
        }
        // Selling every active ship is not allowed.
        return room >= dp && lost < worth && sold.size() < active.size() ? sold : null;
    }

    private double power(RunShip s) {
        return power(shop.info(s.hullId).dp, s.stars);
    }

    private double power(int dp, int stars) {
        return Math.pow(dp, tasteForBigShips) * (1 + 0.5 * (stars - 1));
    }
}
