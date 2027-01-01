package com.ghostcorearena.rules;

import java.util.EnumSet;
import java.util.List;
import java.util.Set;

/** Says whether a fleet could have been built by an honest player. It never rejects one that was. */
public final class FleetCheck {

    public enum Problem {
        EMPTY, NOT_IN_POOL, BAD_STARS, BAD_OFFICER, BAD_CYCLE_OR_TIER, OVER_DP_LIMIT, OVER_BUDGET
    }

    private FleetCheck() {}

    /**
     * @param fleet    the active ships only
     * @param starting Rarity of the Run's starting ship
     */
    public static Set<Problem> check(List<RunShip> fleet, int cycle, int tier, Rarity starting, ShopRules rules,
                                     ShipPool pool) {
        Set<Problem> problems = EnumSet.noneOf(Problem.class);
        if (fleet.isEmpty()) problems.add(Problem.EMPTY);
        if (cycle < 1 || tier < 1 || tier > rules.tiers()) {
            problems.add(Problem.BAD_CYCLE_OR_TIER);
            return problems;
        }
        long dp = 0;
        long spent = xpSpending(cycle, tier, rules);
        for (RunShip s : fleet) {
            if (s.stars < 1 || s.stars > Shop.MAX_STARS) {
                problems.add(Problem.BAD_STARS);
                continue;
            }
            int level = Officer.levelFor(s.stars);
            boolean officerOk = level == 0 ? s.officer == null
                    : s.officer != null && s.officer.level == level && s.officer.skills.size() <= level;
            if (!officerOk) problems.add(Problem.BAD_OFFICER);
            PoolShip p = pool.get(s.hullId);
            if (p == null) {
                problems.add(Problem.NOT_IN_POOL);
                continue;
            }
            dp += p.dp;
            spent += rules.copiesPrice(p.rarity, s.stars);
        }
        if (dp > rules.dpLimit(tier)) problems.add(Problem.OVER_DP_LIMIT);
        if (spent > mostIncome(cycle, tier, rules) + rules.price(starting)) problems.add(Problem.OVER_BUDGET);
        return problems;
    }

    /** Fragments earned by someone who reaches this Tier as early as possible, with everything spent on XP. */
    private static long mostIncome(int cycle, int tier, ShopRules rules) {
        long earned = rules.income(1);
        for (int c = 2; c <= cycle; c++) {
            // Selling ships gives back less than they cost, except for the starting one, which was free.
            long purchases = (earned + rules.price(Rarity.LEGENDARY)) / rules.xpCost;
            long xp = purchases * rules.xpBought + (long) rules.xpPerCycle * (c - 1);
            earned += rules.income(Math.min(tier, rules.tierAt((int) Math.min(xp, Integer.MAX_VALUE))));
        }
        return earned;
    }

    /** Fragments that must have gone into XP to reach this Tier by this Cycle. */
    private static long xpSpending(int cycle, int tier, ShopRules rules) {
        long missing = rules.xpFor(tier) - (long) rules.xpPerCycle * (cycle - 1);
        if (missing <= 0) return 0;
        long purchases = (missing + rules.xpBought - 1) / rules.xpBought;
        return purchases * rules.xpCost;
    }
}
