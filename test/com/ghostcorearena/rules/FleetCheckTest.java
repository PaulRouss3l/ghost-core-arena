package com.ghostcorearena.rules;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.Set;
import org.junit.jupiter.api.Test;

class FleetCheckTest {
    private final ShopRules rules = ShopRules.builtIn();

    private static RunShip ship(String hullId, int stars) {
        RunShip s = new RunShip();
        s.hullId = hullId;
        s.stars = stars;
        s.active = true;
        if (stars > 1) s.officer = Officer.roll(stars, "steady", Vanilla.SKILLS, new Random(1));
        return s;
    }

    private Set<FleetCheck.Problem> check(int cycle, int tier, RunShip... ships) {
        return FleetCheck.check(List.of(ships), cycle, tier, Rarity.UNCOMMON, rules, Vanilla.POOL);
    }

    @Test
    void budgetIsExactAtTheEdge() {
        // Cycle 1: 10 Fragments + an Uncommon start worth 3 = 13. Tier 2 needs one XP purchase (4).
        assertEquals(Set.of(), check(1, 2, ship("wolf", 2), ship("omen", 1)));
        assertEquals(Set.of(FleetCheck.Problem.OVER_BUDGET),
                check(1, 2, ship("wolf", 2), ship("omen", 1), ship("kite", 1)));
    }

    @Test
    void findsEachProblem() {
        assertEquals(Set.of(FleetCheck.Problem.EMPTY), check(1, 1));
        assertEquals(Set.of(FleetCheck.Problem.NOT_IN_POOL), check(9, 1, ship("radiant", 1)));
        assertEquals(Set.of(FleetCheck.Problem.BAD_STARS), check(9, 1, ship("wolf", 4)));
        assertEquals(Set.of(FleetCheck.Problem.BAD_CYCLE_OR_TIER), check(1, 7, ship("wolf", 1)));
        assertEquals(Set.of(FleetCheck.Problem.OVER_DP_LIMIT), check(9, 1, ship("aurora", 1)));
        assertEquals(Set.of(FleetCheck.Problem.OVER_BUDGET), check(1, 6, ship("wolf", 1)));
        RunShip noOfficer = ship("wolf", 2);
        noOfficer.officer = null;
        assertEquals(Set.of(FleetCheck.Problem.BAD_OFFICER), check(9, 1, noOfficer));
        RunShip extraOfficer = ship("wolf", 1);
        extraOfficer.officer = ship("wolf", 2).officer;
        assertEquals(Set.of(FleetCheck.Problem.BAD_OFFICER), check(9, 1, extraOfficer));
    }

    @Test
    void neverRejectsABotFleet() {
        for (int seed = 0; seed < 1000; seed++) {
            BotPlayer bot = bot(seed);
            for (int cycle = 1; cycle <= 15; cycle++) {
                Shop shop = bot.playTo(cycle);
                assertEquals(Set.of(), FleetCheck.check(shop.active(), cycle, shop.tier(), Rarity.UNCOMMON, rules,
                        Vanilla.POOL), "seed " + seed + ", Cycle " + cycle);
            }
        }
    }

    /** Random legal clicks: looks for broken states and for honest fleets the check would reject. */
    @Test
    void neverRejectsARandomPlayer() {
        for (int seed = 0; seed < 2000; seed++) {
            Random random = new Random(seed);
            Shop shop = Shop.start(start(random), rules, Vanilla.POOL, random);
            for (int step = 0; step < 300; step++) {
                click(shop, random);
                ShopState st = shop.state();
                assertTrue(shop.bench().size() <= rules.benchSize);
                assertTrue(shop.activeDp() <= shop.dpLimit());
                assertTrue(st.fragments >= 0);
                assertTrue(shop.active().stream().anyMatch(s -> s.uid == st.flagship));
                if (st.pendingMerge != 0) continue;
                assertEquals(Set.of(), FleetCheck.check(shop.active(), st.cycle, shop.tier(), Rarity.UNCOMMON, rules,
                        Vanilla.POOL), "seed " + seed + ", step " + step);
            }
        }
    }

    private static void click(Shop shop, Random random) {
        if (shop.pendingMerge() != null) {
            shop.chooseOfficer("steady", Vanilla.SKILLS);
            return;
        }
        List<RunShip> ships = new ArrayList<>(shop.state().ships);
        RunShip s = ships.get(random.nextInt(ships.size()));
        int slot = random.nextInt(shop.state().offers.size());
        switch (random.nextInt(12)) {
            case 0 -> { if (shop.whyNotSell(s) == null) shop.sell(s); }
            case 1 -> { if (shop.whyNotBench(s) == null) shop.toBench(s); }
            case 2, 3 -> { if (shop.whyNotActivate(s) == null) shop.toFleet(s); }
            case 4 -> { if (shop.whyNotBuyXp() == null) shop.buyXp(); }
            case 5 -> { if (shop.whyNotReroll() == null) shop.reroll(); }
            case 6 -> { if (shop.whyNotFreeze(slot) == null) shop.setFrozen(slot, random.nextBoolean()); }
            case 7 -> { if (shop.whyNotFlagship(s) == null) shop.setFlagship(s); }
            case 8 -> shop.nextCycle();
            default -> { if (shop.whyNotBuy(slot) == null) shop.buy(slot); }
        }
    }

    static PoolShip start(Random random) {
        List<PoolShip> l = Vanilla.POOL.of(Rarity.UNCOMMON);
        return l.get(random.nextInt(l.size()));
    }

    static BotPlayer bot(int seed) {
        return bot(seed, ShopRules.builtIn());
    }

    static BotPlayer bot(int seed, ShopRules rules) {
        Random random = new Random(seed);
        PoolShip start = start(random);
        ShipPool pool = Vanilla.POOL.drawForRun(start, Set.of(), rules, random);
        return new BotPlayer(start, rules, pool, Vanilla.SKILLS, random);
    }

    @Test
    void sameSeedGivesTheSameBot() {
        for (int seed = 0; seed < 20; seed++) assertEquals(describe(bot(seed)), describe(bot(seed)));
    }

    private static String describe(BotPlayer bot) {
        StringBuilder b = new StringBuilder();
        for (RunShip s : bot.playTo(8).active()) {
            b.append(s.hullId).append(s.stars).append(s.officer == null ? "" : s.officer.skills).append(' ');
        }
        return b.toString();
    }
}
